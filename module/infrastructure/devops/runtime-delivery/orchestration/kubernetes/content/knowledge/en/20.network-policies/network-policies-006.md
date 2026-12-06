# Allowing DNS and Connections to Dependent Services

## Lesson objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing workload deployment, updates, monitoring, and troubleshooting based on **desired state** and **safe operational** principles.

Belonging to the **NetworkPolicy** chapter, this lesson solves a familiar problem when implementing **least privilege**: after blocking egress by default, applications still need permission to **query DNS** and connect to **approved dependent services**, without opening the entire network just to fix connectivity errors.

After this lesson, you can:

1. Explain why an **egress-isolated** Pod may fail to resolve Service names or reach backends even while Services/Pods remain Ready.
2. Write rules allowing DNS over **UDP and TCP port 53**, scoped by DNS Pod namespace/labels when supported by the infrastructure.
3. Distinguish **allowing DNS resolution** from **allowing TCP/UDP connections to dependent Services**.
4. Use `namespaceSelector`, `podSelector`, `ipBlock`, and `ports` accurately; avoid misreading **AND/OR** operators.
5. Understand when both **client egress** and **backend ingress** must be configured.
6. Identify standard NetworkPolicy limitations regarding **FQDN, Service ClusterIP, external APIs, NodeLocal DNSCache**, and cases requiring CNI policies.
7. Practice step by step across two dedicated namespaces: baseline connectivity → default deny → DNS only → one backend only → optional backend ingress isolation.
8. Use Events, Pod labels, EndpointSlices, DNS tests, and connection tests to troubleshoot without breaking security policies.

> **Important condition:** NetworkPolicy takes effect only when **the cluster's CNI/network policy engine enforces that type of policy**. The API server can store valid NetworkPolicies even when the CNI does not enforce. Run labs only on authorized clusters with confirmed NetworkPolicy enforcement; **do not apply default-deny to production namespaces**.

## 1. Real-world scenario: add default deny and the application loses connectivity

A `frontend` application calls the `catalog` API by DNS name:

```text
http://catalog.np-demo-deps.svc.cluster.local:8080/
```

Before policies, DNS queries and HTTP connections succeed. After applying an egress-blocking policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Selected Pods become **egress-isolated**: under the standard NetworkPolicy model, **no new egress connections are allowed** unless another NetworkPolicy also selects that Pod and allows the matching traffic.

Symptoms you may see:

- `nslookup catalog.np-demo-deps` times out because DNS queries are blocked.
- `wget http://catalog.np-demo-deps:8080` reports host not found.
- Even after DNS recovers, `wget` still times out because HTTP/TCP to the backend is not open yet.
- Other app connections such as databases, object storage, identity providers, or metrics exporters also stop working without corresponding allow rules.

Key takeaway: **opening DNS is a necessary condition for apps calling by name, but insufficient to allow connections to backends**.

### 1.1. Three distinct traffic paths

```mermaid
flowchart TD
    C["Client Pod\nnamespace: np-demo-client"]
    R["DNS resolver\nCoreDNS / NodeLocal DNSCache"]
    SV["Service catalog:8080\nnamespace: np-demo-deps"]
    E["EndpointSlice\nbackend Pod IP:8080"]
    P["Pod catalog\napp=catalog"]
    C -->|"1. UDP/TCP 53\nresolve hostname"| R
    C -->|"2. TCP 8080\nto Service"| SV
    SV --> E --> P
    R -. "DNS returns name/IP\ndoes not open traffic" .-> C
```

If the application also calls an external API:

```text
Client Pod -- DNS 53 --> DNS resolver
Client Pod -- TCP 8080 --> catalog Pod in cluster
Client Pod -- TLS 443 --> external API outside cluster
```

These three targets have different selection mechanisms and trust levels. A rule allowing one type **does not automatically grant** the others.

## 2. Which Pods does NetworkPolicy affect, and where?

`NetworkPolicy` is a **namespaced** resource of the `networking.k8s.io/v1` API. `spec.podSelector` determines **which Pods in the NetworkPolicy's namespace** are subject to the policy; `policyTypes` and `ingress`/`egress` determine allowed traffic directions.

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-client-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Explanation:

- `metadata.namespace: np-demo-client`: policy exists in the client namespace.
- `podSelector.role: policy-client`: only Pods **in this namespace** carrying `role=policy-client` are selected by the policy.
- `policyTypes: [Egress]`: isolates **outbound traffic** of selected Pods.
- `egress: []`: this policy provides no egress allow rules.

**Not the whole namespace will be blocked** if `podSelector` selects only a subset of Pods. Another Pod without `role=policy-client` will not be selected by this policy, though it could still be subject to another policy.

### 2.1. Default deny egress does not mean deny ingress

| Configuration | Effect |
| --- | --- |
| `policyTypes: [Egress]` with `egress: []` | Blocks egress of selected Pods, unless allowed by another policy |
| `policyTypes: [Ingress]` with `ingress: []` | Blocks ingress to selected Pods, unless allowed by another policy |
| `policyTypes: [Ingress, Egress]` with both lists empty | Isolates both directions for selected Pods |
| `podSelector: {}` | Selects **all Pods in the same namespace** as the policy |

If you have an egress-blocking policy yet can still `kubectl exec` into the container, **do not** infer the policy isn't working. `exec` traffic goes through the API server/kubelet and runtime mechanisms; it is not an arbitrary application TCP request from a Pod to a Service.

### 2.2. Policies follow an **additive allowlist** model

Standard NetworkPolicy is **additive**. When a Pod is isolated in one direction, traffic is allowed if **at least one** NetworkPolicy selects the Pod and allows the corresponding flow in that direction.

Example:

```text
NetworkPolicy A: default-deny egress, no allow rules.
NetworkPolicy B: allow DNS to CoreDNS UDP/TCP 53.
NetworkPolicy C: allow TCP 8080 to catalog Pods.

Actual egress outcome:
  Matching DNS    -> allowed via B
  Catalog TCP8080 -> allowed via C
  Other targets   -> remain blocked unless allowed by another policy
```

**Adding a new policy has no “deny beats allow” mechanism** in the standard NetworkPolicy API. An `egress: []` policy has no power to veto another policy that already allows traffic. If traffic is unexpectedly allowed, review **all** policies selecting the Pod, not just the policy named `default-deny`.

### 2.3. Pod-to-Pod traffic must be allowed on both ends if isolated

For a **new connection** from Pod A to Pod B:

1. If **A is egress-isolated**, an egress policy selecting A must allow destination B/protocol/port.
2. If **B is ingress-isolated**, an ingress policy selecting B must allow source A/protocol/port.
3. If A is not egress-isolated, no egress rule is needed just to reach B; similarly if B is not ingress-isolated.

In other words, allowing on the client side **is not enough** if the backend simultaneously has default-deny ingress.

**Return** traffic for an already allowed connection is usually permitted by the policy engine via state/connection tracking. You do not need to write a reverse rule opening ephemeral ports for every HTTP response. Enforcement details, node/host traffic, and edge cases still depend on the CNI.

## 3. Where do DNS queries actually go?

A typical Pod has `/etc/resolv.conf`, for example:

```text
nameserver 10.96.0.10
search np-demo-client.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

This is **illustrative output**, not a DNS IP applicable to every cluster. The nameserver IP can be:

- The ClusterIP of the DNS Service (usually pointing to **CoreDNS Pods**).
- A **NodeLocal DNSCache** address on the node.
- A custom resolver configured by the workload's `dnsPolicy`/`dnsConfig`.

### 3.1. DNS primarily uses UDP 53 yet still needs TCP 53

Many DNS queries use **UDP/53**, but DNS clients/servers can use **TCP/53**, such as for large responses, protocol retries, or truncation. If you allow only UDP 53:

- Simple queries may succeed.
- Some large/special queries may fail.
- Errors appear only for certain hostnames or record types, making diagnosis difficult.

For traditional DNS serving Pods, an egress allow configuration typically needs **both UDP and TCP port 53** to the **governed and approved resolver**.

This does **not** mean opening port 53 to **all Internet IPs**. Limit destinations to match your cluster's DNS architecture.

### 3.2. CoreDNS Pods typically run in namespace `kube-system`

On many clusters, a DNS Service named `kube-dns` in `kube-system` selects CoreDNS Pods. A commonly seen label pattern on DNS Pods is:

```text
k8s-app=kube-dns
```

However, **do not treat this as an immutable standard label**. Provider-managed clusters may use different labels, different Service names, different resolvers, or NodeLocal DNSCache.

Before writing NetworkPolicy, inspect **real metadata**:

```bash
kubectl config current-context
kubectl get service -n kube-system
kubectl get pods -n kube-system -o wide --show-labels
kubectl get namespaces --show-labels
```

On the client Pod to protect:

```bash
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- cat /etc/resolv.conf
```

The goal is identifying the **real DNS server and endpoints**, not guessing from a tutorial.

### 3.3. Common rule pattern allowing DNS to CoreDNS Pods

Suppose you have verified:

- DNS Pods receiving traffic reside in namespace `kube-system`.
- DNS Pods have label `k8s-app=kube-dns`.
- The CNI enforces NetworkPolicy for Pod → DNS Service → DNS Pod traffic in the current setup.

Sample policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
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

Within **the same element** of `to`, `namespaceSelector` and `podSelector` combine with **AND**: selecting only Pods with the matching DNS label **inside namespace `kube-system`**. This is a tighter model than opening UDP/TCP 53 egress to all destinations.

The namespace label `kubernetes.io/metadata.name` is automatically attached to namespaces by Kubernetes in modern versions. Before using it on a specific cluster, **verify it actually exists** with `kubectl get ns kube-system --show-labels`.

**Deployment warning:** this manifest is a pattern that works on **many** CoreDNS clusters, **not universally**. If the actual resolver is NodeLocal DNSCache on a node/link-local address or CoreDNS runs via `hostNetwork`, Pod/namespace selectors may **not match** the real DNS path depending on the CNI. In that case, use an allow method per **CNI/platform** official docs; do not blindly open `0.0.0.0/0` to test.

### 3.4. Why not simply open DNS ClusterIP `10.96.0.10/32`?

Standard NetworkPolicy selects target Pods using selectors or IP ranges via `ipBlock`. When a client sends traffic to a **Service ClusterIP**, the service proxy/dataplane may perform DNAT to the **Pod IP** before or after the policy enforcement point depending on the CNI/implementation.

Therefore:

- Allowing via `ipBlock: cidr: 10.96.0.10/32` may **not match** after traffic is DNATted to the DNS Pod.
- Some plugins provide special Service IP/ClusterIP handling; others do not offer those semantics.
- DNS Service ClusterIPs vary across clusters, so hardcoding this IP also makes manifests less portable.
- If a NodeLocal resolver uses a link-local/host-network address, the policy path differs again.

For DNS served by regular Pods, **selectors on DNS Pods** are the clearer approach on many systems. Still, **test on the real dataplane**, especially with kube-proxy replacements and NodeLocal DNSCache.

### 3.5. Case where DNS Pods themselves block ingress

An egress allow policy on the client **does not grant ingress** to DNS Pods if DNS Pods are also ingress-isolated by another NetworkPolicy.

In environments with strict isolation policies in `kube-system`:

1. The platform team must identify accepted DNS client sources.
2. Appropriate ingress rules to the resolver must exist if NetworkPolicies on DNS Pods require them.
3. This configuration must be done by **the DNS platform owner**, not by a developer removing ingress deny in `kube-system`.

**Do not modify system NetworkPolicies** in the lab.

## 4. AND/OR operators: common source of errors and vulnerabilities

`to`/`from` items and selector fields have distinct semantics; careless YAML line breaks can widen network access unexpectedly.

### 4.1. Same element: namespaceSelector **AND** podSelector

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: np-demo-deps
        podSelector:
          matchLabels:
            app: catalog
    ports:
      - protocol: TCP
        port: 8080
```

Meaning: allows TCP/8080 to `app=catalog` Pods **in namespace `np-demo-deps`**.

### 4.2. Two different elements: **OR**

```yaml
# INCORRECT if intent is only app=catalog in np-demo-deps.
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: np-demo-deps
      - podSelector:
          matchLabels:
            app: catalog
    ports:
      - protocol: TCP
        port: 8080
```

Here:

- The first element selects **all Pods in namespace `np-demo-deps`**.
- The second element selects `app=catalog` Pods **in the same namespace as the NetworkPolicy**, i.e., `np-demo-client`.
- The `to` list is an **OR** between the two elements.

A minor indentation error opened TCP/8080 to **every Pod in the dependency namespace**, rather than just catalog. That is why manifests must be inspected as a YAML parse tree rather than relying on visual proximity of two labels.

### 4.3. Multiple `matchLabels` pairs in one selector are AND

```yaml
podSelector:
  matchLabels:
    app: catalog
    tier: backend
```

The Pod must have **both** `app=catalog` **and** `tier=backend`. If the Pod template uses `tier=api`, the rule does not match and the policy can block traffic despite the right hostname.

### 4.4. Multiple NetworkPolicies add together, not override

For example, policy A allows TCP 8080 to `app=catalog`, and policy B allows TCP 5432 to `app=database`. If both select the same client Pod, the client is allowed both paths; policy B **does not replace** policy A.

Therefore, when debugging an **unexpectedly allowed** connection, use:

```bash
kubectl get networkpolicies -n CLIENT_NAMESPACE
kubectl describe networkpolicy POLICY_NAME -n CLIENT_NAMESPACE
kubectl get networkpolicies -n CLIENT_NAMESPACE -o yaml
```

Then compare selectors across **all policies selecting the Pod**. Do not treat a resource named `default-deny-egress` as an absolute deny rule overriding everything else.

## 5. Allowing an internal dependent Service

Suppose:

- Client Pod: namespace `np-demo-client`, label `role=policy-client`.
- Backend Service: `catalog` in namespace `np-demo-deps`, port TCP 8080.
- Backend Pod: label `app=catalog`, actually listening on TCP 8080.

Policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-catalog-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-deps
          podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
```

When the policy engine processes traffic to backend Pods as expected under standard NetworkPolicy, this rule allows the client to send TCP/8080 to **matching target Pods**.

### 5.1. Why does the selector pick **Pods**, not Services?

NetworkPolicy `podSelector` checks **labels on Pods**; it does not look up `Service.metadata.labels` or `Service.spec.selector` to match by Service name.

Suppose:

```yaml
# Service metadata
metadata:
  name: catalog
  labels:
    app: catalog-service
spec:
  selector:
    app: catalog
```

NetworkPolicy `podSelector.app=catalog` selects backend Pods labeled `app=catalog`, not the Service object labeled `app=catalog-service`.

**There is no `serviceName` field in standard NetworkPolicy** to write:

```yaml
# WRONG: this is not standard NetworkPolicy schema.
egress:
  - to:
      - serviceName: catalog
```

For solutions supporting Service-aware policies, those are **CNI/vendor extensions**, and should not be assumed to exist on every cluster.

### 5.2. Service ClusterIP can hide Pod addresses without changing selector meaning

Client connects:

```text
catalog.np-demo-deps.svc.cluster.local:8080
             |
             v
ClusterIP Service:8080
             |
             v
EndpointSlice → Pod IP:8080
```

NetworkPolicy is typically applied at an appropriate point in the dataplane to inspect target Pods. However, **the timing of DNAT/SNAT and where enforcement occurs can differ by CNI**, so a Pod-selector policy must be **tested via the real Service/network path**.

If calling `PodIP:8080` directly works while calling `Service:8080` fails:

- Check EndpointSlice and Pod readiness.
- Check Service `port`, `targetPort`, `protocol`, and topology/traffic policy.
- Check kube-proxy/eBPF service routing, NetworkPolicy dataplane, and CNI behavior.
- Do not rush to open `ipBlock` for the whole cluster CIDR or disable policies.

### 5.3. Backend Pods must also allow ingress when isolated

In `np-demo-deps`, there may be:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-catalog-ingress
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress: []
```

If this policy selects the backend, a client with full DNS + egress rules **still cannot reach** the catalog Pod until the backend side opens matching ingress.

Allow policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-catalog
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-client
          podSelector:
            matchLabels:
              role: policy-client
      ports:
        - protocol: TCP
          port: 8080
```

In a single `from` item, both source namespace and Pod label must match. This is **AND**, restricting access more tightly than opening the entire client namespace.

### 5.4. Do TCP/HTTP responses need “ephemeral ports opened”?

You do not need a reverse rule like:

```text
backend egress: allow all ports 32768-65535 to client
```

just to receive responses for an allowed TCP connection. NetworkPolicy is designed to permit return traffic of valid connections; engines normally perform stateful connection tracking. Do not open wide port ranges by confusing response traffic with **a new connection initiated by the backend itself**.

If the backend actively calls the client back over a new TCP connection, that is **another flow** and must be evaluated against the actual egress/ingress of both Pods.

## 6. Allowing multiple dependent services while preserving least privilege

A backend service often needs:

- **DNS** to resolve Services/hostnames.
- **Database** in namespace `data` over TCP 5432.
- **Identity service** in namespace `security` over HTTPS/TCP 443.
- **Message broker** in namespace `messaging` over TCP 5672 or its deployed port.
- **External object storage/APIs outside the cluster** per real hostname/IP, usually over HTTPS/TCP 443.

Not every app needs all of these; **inventory real dependencies** before adding allow rules.

### 6.1. Diagram of desired flows

```mermaid
flowchart TB
    App["Application Pod\nnamespace app"]
    DNS["DNS resolver\nUDP/TCP 53"]
    DB["Database Pod\nnamespace data, TCP 5432"]
    Auth["Identity Pod\nnamespace security, TCP 443"]
    Broker["Broker Pod\nnamespace messaging, TCP 5672"]
    External["External API\nTLS 443, outside cluster"]
    App --> DNS
    App --> DB
    App --> Auth
    App --> Broker
    App -. "requires separate external egress policy" .-> External
```

### 6.2. Separating rules by purpose

Example **illustrating egress entries only**, not a full NetworkPolicy:

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: data
        podSelector:
          matchLabels:
            app: postgres
    ports:
      - protocol: TCP
        port: 5432
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: security
        podSelector:
          matchLabels:
            app: identity
    ports:
      - protocol: TCP
        port: 443
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: messaging
        podSelector:
          matchLabels:
            app: broker
    ports:
      - protocol: TCP
        port: 5672
```

Before applying, confirm that **namespaces, Pod labels, application ports, and protocols** are accurate. These are not default labels Kubernetes automatically creates for every database/identity/broker.

Do not merge into:

```yaml
# Too broad if only a few backends are needed.
egress:
  - to:
      - namespaceSelector: {}
    ports:
      - protocol: TCP
        port: 443
```

An unconstrained `namespaceSelector: {}` selects **all namespaces** under empty-selector semantics; without restricting Pods, the rule opens TCP 443 to many more Pods than intended.

### 6.3. A Service with multiple container/backend ports

Check:

```bash
kubectl get service SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
kubectl get pods -n TARGET_NAMESPACE --show-labels -o wide
```

If a Service exposes `port: 443` while `targetPort: 8443` and the controller/proxy DNATs to Pod port 8443, the port observed by NetworkPolicy usually corresponds to the **backend target** after address translation, though exact enforcement depends on the CNI. Do not look only at the Service port and assume the policy allows the exact backend port in every dataplane.

### 6.4. Do not open an entire dependency namespace unless genuinely necessary

A rule with only `namespaceSelector`:

```yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: data
```

selects **all Pods** in namespace `data`. If multiple apps in the same namespace use port 5432/443, the rule lets the client connect to Pods other than the intended database.

When possible, **combine with a stable Pod label**. If the platform changes labels during a rollout, update policies and workloads together as planned to avoid losing connectivity.

## 7. Services outside the cluster: FQDN is not standard NetworkPolicy

An application may need to call:

```text
https://api.partner.example/
```

`networking.k8s.io/v1` NetworkPolicy **has no FQDN/URL/HTTP Host selector**:

```yaml
# WRONG: dnsName field is not a standard NetworkPolicyPeer.
egress:
  - to:
      - dnsName: api.partner.example
    ports:
      - protocol: TCP
        port: 443
```

Options depending on infrastructure model:

1. **`ipBlock`** to a **stable** target CIDR/IP, confirmed and updated when infrastructure changes.
2. Centralized **egress proxy/gateway** to control host/TLS/identity, logging, DLP, or application-layer policies.
3. **FQDN-based policies** of the CNI/egress platform if supported; this is a **non-portable extension**, requiring verification of DNS TTL, caching, policy refresh, and security implications.
4. Connecting over a managed **private endpoint/network**, with controls like firewalls/Security Groups.

### 7.1. `ipBlock` works only with IP ranges

Illustrative snippet:

```yaml
# ILLUSTRATION ONLY: TEST-NET-3 203.0.113.0/24 is not a real endpoint.
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

This is a syntax example; **do not apply it for production connectivity**. For real out-of-cluster backends:

- Only use CIDRs committed/controlled appropriately by the destination operator.
- Evaluate NAT, proxies, load balancers, and IP rotation.
- If the partner uses dynamic IPs/CDNs, a static IP allowlist may break after changes.
- Do not open `0.0.0.0/0:443` just because “the app needs HTTPS,” unless organizational policy permits it with compensating controls.

### 7.2. `ipBlock.except` and avoiding broad ranges

```yaml
to:
  - ipBlock:
      cidr: 203.0.113.0/24
      except:
        - 203.0.113.128/25
```

This snippet illustrates `except` excluding part of a CIDR, yet the remaining IP range must still be evaluated. `except` does not accept DNS names and is not an HTTP path or TLS certificate filter.

For **Pod IPs and Service ClusterIPs**, how `ipBlock` is handled before/after network address translation can depend on implementation; do not use a CIDR to “select all Pods” when namespace/pod selectors can be used.

### 7.3. DNS returning the right IP does not mean egress permission is granted

A request to an external API usually involves two flows:

```text
1. Pod -> resolver:53         to fetch A/AAAA records
2. Pod -> external-IP:443     to open TLS connection
```

Allowing DNS permits flow 1 only. Flow 2 still needs its own policy. Conversely, allowing external IP 443 while blocking DNS can keep the app from finding the IP by hostname, even if a previously cached IP still connects.

For services using **dual-stack IPv4/IPv6**, evaluate both address families and CNI policy support; an IPv4 allowlist does not automatically grant IPv6.

## 8. NodeLocal DNSCache, hostNetwork, and exceptions to understand

### 8.1. NodeLocal DNSCache differs architecturally from pure CoreDNS Service

Some clusters deploy **NodeLocal DNSCache** to reduce latency/cache DNS on nodes. Pods may send DNS to a local IP such as a link-local/host-network address. In that case:

- The initial traffic destination **is not necessarily a CoreDNS Pod** selectable by `k8s-app=kube-dns`.
- Depending on CNI config, Pod → node/local DNS policy traffic may be handled differently from Pod → Pod.
- A `namespaceSelector=kube-system + podSelector=k8s-app=kube-dns` rule may be insufficient.
- Verify the path from `/etc/resolv.conf` to the real resolver using **platform-specific** tools and docs.

Do not conclude “NetworkPolicy does not enforce” just because DNS still works after default deny; the CNI may allow certain host/node traffic differently from Pod network traffic.

### 8.2. Host traffic and `hostNetwork` are not identical to Pod-to-Pod

Standard NetworkPolicy primarily describes Pod-scoped traffic. Control over:

- Traffic between Pods and **node IPs**.
- Containers running `hostNetwork: true`.
- Localhost/loopback and node-local services.
- Control-plane network services.

may not be handled uniformly across CNIs. Do not advertise default-deny egress as a **complete host firewall**. If your threat model requires blocking access to metadata endpoints or node services, verify cloud/network firewalls, CNI host policies, and dedicated platform controls.

### 8.3. DNS-over-HTTPS / DNS-over-TLS

An application might use DoH (HTTPS/TCP 443) or DoT (TCP 853) instead of traditional UDP/TCP 53. Then:

- A rule allowing CoreDNS UDP/TCP 53 does not necessarily allow the app's resolver.
- Enabling TCP 443 egress everywhere “to allow DoH” can **bypass** the platform's DNS inspection/policy.
- DNS egress controls must account for the application runtime and DNS security policies.

For workloads needing cluster-infrastructure DNS, configure the approved resolver; do not switch to a public DoH endpoint to evade default-deny policies.

## 9. Lab: default deny → DNS → catalog Service → backend ingress

This lab uses only **dummy values, dedicated namespaces, and internal HTTP**. The goal is not to test how every CNI vendor implements every edge case, but to observe the principle of granting each flow incrementally.

### 9.1. Prerequisites before running

Requirements:

- Lab cluster with a **CNI supporting and enforcing NetworkPolicy**, confirmed by the platform team. Otherwise, policies may be stored successfully while traffic still passes.
- Permission to create/delete namespaces, Deployments, Services, Pods, and NetworkPolicies **in the two lab namespaces**.
- Two nodes are not required; enough resources to run one BusyBox client Pod and one BusyBox HTTP server Pod.
- Working cluster DNS; Pod image `busybox:1.36` pullable from an approved registry.
- `kubectl exec` into lab Pods permitted; no ServiceAccount tokens, privileged mode, or hostPath required.

Check context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=networking.k8s.io
```

**Having the NetworkPolicy API resource does not prove a policy engine enforces it!** Ask the platform/check CNI policy docs or verify empirically with before/after traffic in an authorized environment.

Check namespace names:

```bash
kubectl get namespace np-demo-client
kubectl get namespace np-demo-deps
```

Only if neither namespace belongs to anyone else and you have permission:

```bash
kubectl create namespace np-demo-client
kubectl create namespace np-demo-deps
```

If names already exist, **do not reuse** or delete them. Pick two other dedicated lab namespaces and update names **consistently** across all manifests/commands below, including `namespaceSelector` values.

### 9.2. Check real DNS before applying policies

```bash
kubectl get namespace kube-system --show-labels
kubectl get pods -n kube-system -o wide --show-labels
kubectl get services -n kube-system
```

For the sample lab below, **proceed with the pre-written DNS allow file only when** the resolver is accessed via CoreDNS Pods in `kube-system`, those Pods carry `k8s-app=kube-dns`, and the CNI supports NetworkPolicy on the Pod → DNS Service → Pod path.

If using NodeLocal DNSCache, different labels, or lacking permission to inspect system DNS, stop at reading the model and ask an administrator for a **platform-compatible** DNS allow rule. There is no single standard Kubernetes NetworkPolicy rule that solves every host/network DNS deployment.

### 9.3. Create server and client Pods

Create `np-apps.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: np-demo-deps
  labels:
    app: catalog
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
        tier: backend
    spec:
      automountServiceAccountToken: false
      containers:
        - name: server
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'catalog=reachable\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: np-demo-deps
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-client
  namespace: np-demo-client
  labels:
    role: policy-client
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Design notes:

- Service `catalog` and backend Pod belong to namespace `np-demo-deps`.
- Client belongs to namespace `np-demo-client`, so it must call `catalog.np-demo-deps` or the namespaced FQDN.
- Backend Pod carries `app=catalog`, matching the Service selector and the egress/ingress policies we will write.
- Client has `role=policy-client` so policies apply **only** to this Pod.
- Actual HTTP port on the backend is **8080**, with no TLS/real credentials.

Verify/apply:

```bash
kubectl apply --dry-run=server -f np-apps.yaml
kubectl apply -f np-apps.yaml

kubectl rollout status deployment/catalog \
  -n np-demo-deps --timeout=180s
kubectl wait --for=condition=Ready pod/policy-client \
  -n np-demo-client --timeout=120s

kubectl get pods,services -n np-demo-deps -o wide
kubectl get pods -n np-demo-client -o wide
```

If Pods/Service are not Ready, **fix this stage before adding NetworkPolicy**. Initial image pull, scheduler, CNI, or DNS errors will make policy labs hard to interpret.

### 9.4. Baseline: before policy, DNS and HTTP work

```bash
kubectl exec -n np-demo-client policy-client -- \
  cat /etc/resolv.conf

kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Expected HTTP output:

```text
catalog=reachable
```

If unsuccessful, verify the real cluster domain (`cluster.local` is just an example), DNS, pre-existing NetworkPolicies, CNI, and backend. **Do not assume lab namespaces are completely policy-free by default**, as platforms may apply baseline policies/admission controls.

### 9.5. Step 1: default-deny client egress

Create `np-deny-client-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Apply policy:

```bash
kubectl apply --dry-run=server -f np-deny-client-egress.yaml
kubectl apply -f np-deny-client-egress.yaml
kubectl describe networkpolicy default-deny-egress -n np-demo-client
```

After the policy engine updates, test **new connections**:

```bash
kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Expected on an enforcing CNI: DNS queries and HTTP **no longer complete as in the baseline**, unless another policy allows them or DNS traverses a host/NodeLocal exception. Specific error output may be timeout, `bad address`, or blocked connection, with **no single fixed Kubernetes error code**.

If HTTP still succeeds:

1. Confirm the selector actually selects the client Pod (`role=policy-client`).
2. Check if another NetworkPolicy allows egress.
3. Verify whether the CNI supports/enforces egress policies.
4. Consider connection reuse/caching or special handling of host/node traffic.

**Do not open all egress just to “prove the policy doesn't work.”**

### 9.6. Step 2: allow DNS specifically

Create `np-allow-dns.yaml`, **using this only if you verified DNS Pod/labels in preflight**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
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

Apply:

```bash
kubectl apply -f np-allow-dns.yaml
kubectl get networkpolicies -n np-demo-client

kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local
```

Expect DNS to recover when the rule matches the resolver. Then test HTTP:

```bash
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

**Expect HTTP to still fail** because DNS was opened while **TCP/8080 egress to the backend Pod has not yet been opened**. This is the key distinction of this lesson.

If DNS still times out even though `podSelector` appears to match, do not proceed to the next step until identifying **where DNS packets actually go** (CoreDNS Pod, DNS Service, NodeLocal DNSCache, `hostNetwork`) and where the CNI enforces.

### 9.7. Step 3: allow one dependent Service via Pod selector

Create `np-allow-catalog.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-catalog-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-deps
          podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
```

Apply:

```bash
kubectl apply -f np-allow-catalog.yaml
kubectl get networkpolicies -n np-demo-client -o wide

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Expected:

```text
catalog=reachable
```

At this point, three policies select the client:

| Policy | Function |
| --- | --- |
| `default-deny-egress` | Isolates egress, allows nothing by itself |
| `allow-cluster-dns` | Allows UDP/TCP 53 DNS to matching DNS Pods |
| `allow-catalog-egress` | Allows TCP 8080 to `app=catalog` Pods in the dependency namespace |

Due to the **additive** mechanism, the client can resolve names and call `catalog`, while other connections **remain restricted** under all active policies.

### 9.8. Step 4 (optional): isolate backend ingress then open selectively

**Perform in the lab only** after the previous steps work and you want to see bidirectional policies. Create `np-deny-catalog-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-catalog-ingress
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress: []
```

Apply:

```bash
kubectl apply -f np-deny-catalog-ingress.yaml
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Expect new requests to be blocked at **catalog's ingress**, even though the client already opened DNS and egress.

Restore with least privilege using `np-allow-client-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-catalog
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-client
          podSelector:
            matchLabels:
              role: policy-client
      ports:
        - protocol: TCP
          port: 8080
```

```bash
kubectl apply -f np-allow-client-ingress.yaml
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Expect connectivity to be restored.

**Important warning:** Health probes performed by kubelet/node take a path different from Pod-to-Pod; policy behavior for node traffic depends on the CNI. If the backend suddenly becomes NotReady after applying an ingress policy, inspect Pod readiness and the CNI implementation; do not assume every Kubernetes cluster behaves identically.

### 9.9. Step 5: prove policies select only matching Pods

Inspect Pod labels:

```bash
kubectl get pod policy-client -n np-demo-client --show-labels
kubectl get pods -n np-demo-deps -l app=catalog --show-labels

kubectl get networkpolicies -n np-demo-client -o yaml
kubectl get networkpolicies -n np-demo-deps -o yaml
```

Read in both directions:

- Egress policy lives in **the source namespace `np-demo-client`** and selects `policy-client`.
- Ingress policy lives in **the target namespace `np-demo-deps`** and selects `catalog`.
- `namespaceSelector` fields sit inside **`to`/`from` peers** to select the peer's namespace, **not changing the namespace containing the policy itself**.

This distinction is especially important when the security team manages policies separately from application teams.

### 9.10. Step 6: observe EndpointSlice and Pod readiness

```bash
kubectl get service catalog -n np-demo-deps -o yaml
kubectl get endpointslices -n np-demo-deps \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n np-demo-deps -o wide
```

EndpointSlice can still show Pod `ready=true` **while NetworkPolicy blocks the client**. Readiness and policy enforcement are two separate mechanisms. That explains a common situation: **Service/Pods are all Healthy, yet requests from a specific namespace time out**.

### 9.11. Clean up lab in safe order

If you also ran the optional ingress step:

```bash
kubectl delete -f np-allow-client-ingress.yaml
kubectl delete -f np-deny-catalog-ingress.yaml
```

Delete remaining egress policies:

```bash
kubectl delete -f np-allow-catalog.yaml
kubectl delete -f np-allow-dns.yaml
kubectl delete -f np-deny-client-egress.yaml
```

Then clean up applications:

```bash
kubectl delete -f np-apps.yaml

# Delete namespaces only if you genuinely created them separately and they contain no other resources.
kubectl delete namespace np-demo-client
kubectl delete namespace np-demo-deps
```

If namespaces are shared, **do not delete the namespaces**; delete only the exact lab resources you created. On clusters with GitOps/admission policies that automatically add resources, check owners before deleting; do not alter system policies.

## 10. Troubleshooting: DNS works yet backend cannot connect

### 10.1. Decision tree

```mermaid
flowchart TD
    A["Pod cannot call dependent Service"]
    B{"Pod Ready,\nService/EndpointSlice has backends?"}
    C["Check Pod, Service selector,\nEndpointSlice, targetPort"]
    D{"Does DNS query from Pod\nreturn right address?"}
    E["Check resolver, CoreDNS/NodeLocal,\nUDP + TCP 53, and DNS policy"]
    F{"Is client egress-isolated?"}
    G["Find all egress policies,\nto peer + ports"]
    H{"Is backend ingress-isolated?"}
    I["Find all ingress policies,\nfrom peer + ports"]
    J["Check CNI, NAT, NetworkPolicy enforcement,\ntraffic policy, and app logs"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"Yes"| G
    F -->|"No"| H
    G --> H
    H -->|"Yes"| I
    H -->|"No"| J
    I --> J
```

A Pod does not always fail at a single layer. For instance, missing DNS egress and backend ingress deny can happen together; opening DNS merely makes the HTTP error clearer.

### 10.2. Separating DNS from TCP

From the client Pod:

```bash
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- cat /etc/resolv.conf
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  nslookup SERVICE_NAME.TARGET_NAMESPACE.svc.cluster.local

kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  wget -T 5 -qO- http://SERVICE_NAME.TARGET_NAMESPACE:PORT/
```

**Replace all placeholders** with real values and replace `cluster.local` if the cluster uses a different domain. `wget` is just an HTTP client example; for a TCP database, use an appropriate connection test tool rather than sending HTTP to PostgreSQL's port.

If `nslookup` times out, check the DNS path/policy first. If lookup returns the ClusterIP while HTTP times out, move to checking TCP flow, policies on both ends, Service endpoints, and the app.

### 10.3. Checking selectors and all policies

```bash
kubectl get pod CLIENT_POD -n CLIENT_NAMESPACE --show-labels
kubectl get pod BACKEND_POD -n TARGET_NAMESPACE --show-labels
kubectl get namespace CLIENT_NAMESPACE --show-labels
kubectl get namespace TARGET_NAMESPACE --show-labels

kubectl get networkpolicies -n CLIENT_NAMESPACE -o yaml
kubectl get networkpolicies -n TARGET_NAMESPACE -o yaml
```

Answer:

1. Is the client Pod **Egress-isolated**?
2. Which rules select that exact client Pod?
3. Does `to` match the exact **destination namespace + Pod labels**?
4. Do `ports[].port/protocol` match the real TCP/UDP flow?
5. Is the backend **Ingress-isolated**?
6. Does `from` match the **source namespace + Pod labels**?
7. Is another broad allow policy accidentally applying to the Pod?

**There is no deny override feature in the standard NetworkPolicy API.** An allow from another policy can let connections pass regardless of a `default-deny` policy still existing.

### 10.4. Checking Service and EndpointSlice

```bash
kubectl get service SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
kubectl describe pod BACKEND_POD -n TARGET_NAMESPACE
```

If EndpointSlice has no Ready backends, the error may be the Service selector, readiness probe, or app. **NetworkPolicy is not a mechanism that generates EndpointSlices** and usually does not flip a Pod's readiness condition to false just because one client is blocked; exceptions depend on the probe/traffic path.

### 10.5. If traffic still bypasses default deny

Possible causes:

- CNI does not support NetworkPolicy or does not enforce **Egress**.
- Pod does not match `NetworkPolicy.spec.podSelector`.
- Another NetworkPolicy allows the same flow.
- The flow is **return traffic of an already allowed connection**, or the connection was established before applying the policy.
- DNS travels over a special NodeLocal/host-network path.
- The system has an exception policy at another layer.

To test rigorously, use a **new connection** and inspect CNI policy counters/logs if supported by the platform; do not conclude from a single `wget` session.

### 10.6. If the rule looks right yet still times out

Check:

1. Whether the CNI/dataplane enforces NetworkPolicy before or after Service NAT.
2. Service/Pod ports; whether `targetPort` differs from the port you wrote in the policy.
3. The real DNS server per `/etc/resolv.conf`.
4. Whether Namespace/Pod labels are accurate **at test time**.
5. Backend readiness, ingress NetworkPolicy, application listener, and firewalls outside the Pod.
6. Return path or network routing when traversing an ingress gateway, proxy, mesh sidecar, or node.

Do not fix by using:

```yaml
# DANGEROUS: opens every address/every port to regain connectivity.
egress:
  - {}
```

If a Pod is egress-isolated, an empty egress rule `{}` is **allow all egress** under NetworkPolicy semantics. Temporarily opening everything can mask bugs and break least privilege.

## 11. Real-world edge cases causing confusion

### 11.1. DNS Pod label differs from documentation samples

**Symptom:** `allow-cluster-dns` is applied yet `nslookup` still times out.

**Possibility:** CoreDNS Pods do not carry `k8s-app=kube-dns`, or real traffic goes through NodeLocal DNSCache/`hostNetwork`.

**Resolution:** Inspect DNS Pod labels/Service selectors and `/etc/resolv.conf`, read platform/CNI docs; fix the selector accurately or add an approved engine-specific rule. Do not delete the default egress policy because the cause may simply be a **wrong DNS selector**.

### 11.2. DNS query reaches CoreDNS yet returns SERVFAIL

**Symptom:** `nslookup` receives SERVFAIL instead of timing out.

**Possibility:** The DNS server received the request but encountered an upstream/plugin/cache/record error, not necessarily blocked by NetworkPolicy.

**Resolution:** Compare internal names with external names, check DNS pods/Service per permissions, CoreDNS logs, and upstream behavior. An egress policy allowing UDP/TCP 53 cannot fix DNS answer content.

### 11.3. Database dependency via Service name

**Symptom:** App calls `postgres.data.svc.cluster.local:5432` and times out, while DNS works.

**Possibility:** Client lacks TCP 5432 egress, database lacks ingress from client, wrong Pod label, different Service `targetPort`, database not listening, or PVC/Pod NotReady.

**Resolution:** Check policies in both directions and real endpoints/ports. Do not grant `namespaceSelector: {}` just because the database is in another namespace.

### 11.4. Only one Pod replica loses connectivity

**Symptom:** One Pod reaches `catalog`, another Pod does not.

**Possibility:** Different Pod labels during rollout, Pod on a node with broken NodeLocal DNSCache/CNI, topology/Service traffic policy, or app caching stale addresses.

**Resolution:** Compare Pod labels, nodes, `/etc/resolv.conf`, EndpointSlices, and NetworkPolicies **on the exact failing replica**. Do not assume policies apply identically if replicas belong to two different template revisions.

### 11.5. Dynamic external FQDN after allowing CIDR

**Symptom:** External API worked yesterday; today DNS returns a different IP and TCP 443 times out.

**Possibility:** API behind load balancer/CDN changed IP; static `ipBlock` does not cover the new address.

**Resolution:** Check the provider's address contract, egress proxy, or version-appropriate CNI FQDN-aware policy. Do not widen to `0.0.0.0/0` by default to stop the outage.

### 11.6. Sidecar/service mesh alters traffic path

**Symptom:** Pod selector policies look right, yet mesh sidecar calls another gateway or changes port/hop.

**Possibility:** Outbound is redirected via sidecar/egress gateway, or inbound goes through a proxy container; enforcement points may see different Pods/gateways/IPs/ports.

**Resolution:** Diagram the actual path from client to backend and egress gateway, cross-checking CNI policies with mesh policies; do not assume service mesh policies are standard NetworkPolicies.

### 11.7. NetworkPolicy is right yet backend app returns HTTP 403

**Symptom:** HTTP returns explicit 401/403 instead of timing out.

**Possibility:** TCP reached the app or proxy, but HTTP-layer authentication/authorization failed.

**Resolution:** Check tokens, app RBAC, mTLS, headers, API gateway; L3/L4 NetworkPolicy does not understand or fix HTTP 403 logic. Do not widen egress to fix an app permission error.

### 11.8. DNS works for `kubernetes.default` yet external names fail

**Possibility:** CoreDNS returns internal records, while the DNS component's upstream DNS/egress is failing or external names need a split-horizon resolver.

**Resolution:** Separate internal DNS from out-of-cluster DNS; check forwarders, proxies, and platform policies. Allowing DNS to CoreDNS for clients does not guarantee CoreDNS itself has working egress or upstream configs.

## 12. Quick error reference table

| Symptom | What to inspect | What NOT to do |
| --- | --- | --- |
| After default deny, `nslookup` times out | UDP/TCP 53, nameserver, CoreDNS/NodeLocal, CNI enforcement | Open all egress |
| `nslookup` works, HTTP times out | Egress to backend, backend ingress, Service/Pod port | Conclude DNS is still broken |
| NamespaceSelector doesn't select Pod | Namespace labels, selector logic, and right namespace | Guess `metadata.name` instead of label selector |
| PodSelector doesn't select backend | Backend Pod labels, not Service labels | Edit Service label and wait for policy match |
| Policy with two `to` items widens access | OR across items, AND within one item | Equate the two YAML syntaxes |
| TCP 53 blocked, UDP 53 works | DNS TCP fallback, large responses | Test `nslookup kubernetes` only once |
| CoreDNS labels right yet DNS still times out | NodeLocal DNSCache, NAT/CNI enforcement, DNS ingress | Hardcode DNS ClusterIP CIDR |
| Backend has default-deny ingress | `from` rule selecting namespace + client Pod | Edit only client egress |
| Service Ready yet times out from one tenant | NetworkPolicy/traffic policy by source | Scale replicas infinitely |
| No Ready backends | EndpointSlice/Pod readiness, selector, app | Open policy to arbitrary IPs |
| Policy creation succeeds yet doesn't block | CNI plugin support/enforcement, other allows | Rely on API create to certify firewall |
| Old connections keep running after policy | Stateful flows/caching, convergence timing | Assume new rules are definitely ineffective |
| External API IP changes | DNS/CDN IPs and `ipBlock`, egress gateway | Open `0.0.0.0/0` by default |
| HTTP 401/403 | App auth, gateway, mTLS/identity | Treat it as a NetworkPolicy block |
| Only Node A fails | NodeLocal DNS/CNI, node policy, routing | Restart all production DNS Pods |

## 13. Controlled least-privilege rollout process

### 13.1. Build a dependency inventory first

For each application, record:

| Info | Example |
| --- | --- |
| Source Pod selector | `app=checkout,component=worker` |
| Source namespace | `commerce` |
| Destination type | Internal Pod/Service, external API, node service |
| Destination namespace/Pod labels | `data` + `app=postgres` |
| Real port/protocol | TCP 5432, UDP/TCP 53 |
| Needs DNS? | Yes, resolver per `/etc/resolv.conf` |
| Backend ingress-isolated? | Yes/no |
| NAT/proxy/mesh path? | Service IP, sidecar, egress gateway |
| Owner/approver | Data/security/platform team |
| Test method | DNS query, TCP connect, app smoke test |

If you do not know which dependencies a source Pod uses, applying default deny directly in production can **break health checks, database calls, message queues, and telemetry**. Measure/test in staging, observe flows in CNI/metrics, and prepare a rollback first.

### 13.2. Prefer small, clear policies

One policy allowing DNS, one allowing database, and one allowing identity is usually easier to review/audit than a giant egress list with broad selectors and confusing CIDRs.

This does not mean more objects is always better: too many policies also increases management overhead. Group by **purpose/owner/change lifecycle** and evaluate the overall additive effect.

### 13.3. Choose labels with stable lifecycles

A policy referencing `app=checkout` should use a label stable across rolling updates. If a version label changes (`version=v1` → `version=v2`) while the policy pins the old version, new Pods can lose access to dependencies.

Before rollout:

```bash
kubectl get deployments -n APP_NAMESPACE --show-labels
kubectl get pods -n APP_NAMESPACE --show-labels
kubectl get networkpolicies -n APP_NAMESPACE -o yaml
```

Compare **Pod template labels** against policy selectors. A seemingly harmless label change is a connectivity change.

### 13.4. DNS, ingress, and egress have different owners

In multi-team systems:

- **Platform team** manages DNS services, NodeLocal cache, CNI policy engine, host networking.
- **Application team** declares Pod labels and dependency needs.
- **Service owner** in target namespace manages ingress allows if the backend is isolated.
- **Security team** sets guardrails/admission and policy reviews, restricting policy edit permissions.

Agree on an approval flow so one team cannot unilaterally open network ingress to a backend managed by another team.

### 13.5. Test at multiple levels

Each policy change needs at minimum:

1. **API check:** `kubectl apply --dry-run=server` and schema checks.
2. **Selector check:** verify real namespace and Pod labels.
3. **DNS check:** query required Service and external names from the exact Pod.
4. **TCP/UDP check:** test real dependency ports.
5. **App check:** business smoke tests, auth, and mTLS if present.
6. **Negative test:** try an unapproved destination/port and verify it is blocked in a safe environment.
7. **Monitoring:** failed connections, DNS latency, service health, CNI policy drops, HPA, and post-rollout error rates.

**Do not treat `kubectl apply` success as an enforcement test.** Also do not test only “allowed paths”; negative tests catch overly broad allow rules.

### 13.6. Rollback plan

When rolling out gradual default deny:

- Keep the previous policy manifest version in Git/Helm/Kustomize.
- Designate an incident coordinator across app/platform/security.
- Prefer **adding the missing allow rule** after identifying the exact destination/protocol.
- If policy rollback is needed, follow an approved workflow and record blast radius; avoid editing policies impulsively in production.
- Check workload/Service readiness and the app after policy changes, as some connections must retry or restart depending on app logic.

Do not create a “temporary allow all” without a revocation date and owner; that is a long-term security exception disguised as an incident fix.

## 14. Checklist before applying DNS/dependency NetworkPolicies

- [ ] Verified the cluster **has real CNI NetworkPolicy enforcement**, including Egress/Ingress directions to be used.
- [ ] Confirmed exact kubeconfig context, namespace, and scope.
- [ ] Policy `podSelector` selects the right client/target Pods, not accidentally the whole namespace.
- [ ] Know the difference between `policyTypes: Egress` and `policyTypes: Ingress`; not blocking the wrong direction.
- [ ] Understand NetworkPolicy is an **additive allowlist**, with no standard deny override.
- [ ] Read **all other policies** selecting the same Pod to know actual allowed flows.
- [ ] Identified the real resolver from `/etc/resolv.conf`, not hardcoding `10.96.0.10`.
- [ ] Verified DNS Service, DNS Pod labels, and namespace on the actual cluster.
- [ ] DNS egress allows **UDP and TCP 53** to the platform-supported resolver/path.
- [ ] If using NodeLocal DNSCache/`hostNetwork` resolvers, used a CNI-compatible allow approach rather than assuming CoreDNS Pod selectors suffice.
- [ ] Checked ingress isolation on DNS Pods per ownership policy if needed.
- [ ] Dependency egress uses `namespaceSelector` **AND** `podSelector` in the same peer item.
- [ ] Did not confuse two `to`/`from` elements as an AND condition.
- [ ] `namespaceSelector` uses real labels, e.g., `kubernetes.io/metadata.name` when present.
- [ ] Rules select **Pod labels**, not confused with Service metadata/selectors.
- [ ] Ports/protocols match **the real backend path** and `targetPort`/NAT semantics were checked.
- [ ] If backend is ingress-isolated, matching `from` allow rules are in place.
- [ ] Not opening egress to all namespaces or `0.0.0.0/0` when only a few dependencies are needed.
- [ ] External dependencies have separate egress policies, managed IP ranges/FQDN extensions/egress gateways.
- [ ] Evaluated TLS/authorization/mesh policies as **layers separate from NetworkPolicy**.
- [ ] Have positive + negative tests verifying DNS/TCP/app from the real Pods.
- [ ] Have monitoring and rollback plan, with hotfixes synced to the GitOps/Helm source of truth.

## 15. Self-check questions

1. Which traffic direction does a NetworkPolicy with `policyTypes: [Egress]` and `egress: []` affect?
2. If a Pod is egress-isolated, is a second NetworkPolicy allowing DNS “denied” by the first policy?
3. Why can allowing UDP 53 without allowing TCP 53 cause hard-to-spot DNS errors?
4. Do `namespaceSelector` and `podSelector` in **the same** `to` element combine with AND or OR?
5. Do two separate elements under `to` combine with AND or OR?
6. Does `podSelector` in NetworkPolicy select Service labels or Pod labels?
7. Why might a client `nslookup` succeed while `wget` to a dependent Service still times out?
8. Why is the DNS Service ClusterIP not a CIDR always safe to put in `ipBlock` across every CNI?
9. If Pods in `kube-system` do not carry `k8s-app=kube-dns`, is the sample DNS rule guaranteed to match?
10. What exception does NodeLocal DNSCache introduce when using a DNS allow rule based on the CoreDNS Pod selector?
11. If a backend has default-deny ingress, is an egress allow on the client enough to open a new connection?
12. Do you need to open all ephemeral ports in reverse to allow replies for an accepted HTTP TCP connection?
13. What does `namespaceSelector: {}` mean, and why can it be too broad?
14. Does standard NetworkPolicy have `serviceName`, `dnsName`, or `url` fields to filter HTTP requests?
15. When an external API changes CDN addresses, what issue can a static `ipBlock` policy hit?
16. Why might a policy be accepted by the API server while network traffic still goes unblocked?
17. When a Pod is selected by multiple policies, how many policies must you inspect to understand the outcome?
18. Can `EndpointSlice.conditions.ready=true` be used as proof that NetworkPolicy allows a client to connect?
19. When a service mesh sidecar or egress gateway is used, what can change along the traffic path?
20. Why is an HTTP 401/403 usually different from a NetworkPolicy TCP timeout?
21. When default deny causes an app to lose both DNS and database access, where should the fix order begin?
22. If a Service changes to `targetPort: 8443` while the policy only allows TCP 443, what needs checking?
23. What risk does a `version=v1` label used as a policy selector pose when a Deployment rolls out to v2?
24. What is the purpose of negative tests in policy review?
25. When a CNI supports FQDN-based egress allows via a custom CRD, is that policy portable to every Kubernetes cluster?

**Suggested answers:** (1) Egress of selected Pods; (2) no, policies are additive; (3) DNS has TCP fallback/queries; (4) AND; (5) OR; (6) Pods; (7) DNS and backend TCP are two separate flows; (8) DNAT/enforcement ordering varies; (9) no; (10) traffic may go to node/link-local instead of CoreDNS Pods; (11) no; (12) not for replies of valid connections; (13) all namespaces, easily opens too wide; (14) no; (15) new IPs fall outside the CIDR; (16) CNI does not enforce or traffic hits an exception/another policy; (17) every policy selecting the Pod; (18) no; (19) addresses, ports, endpoints, enforcement hops may change; (20) HTTP response shows traffic reached an HTTP component, unlike L3/L4 timeout; (21) verify DNS path first then open each exact dependency in both directions; (22) real backend port and CNI NAT semantics; (23) new Pods may stop matching the rule; (24) proves traffic outside the allowlist is genuinely blocked; (25) no, it is a CNI/platform-dependent extension.

## Summary

When applying **default-deny egress**, an application wanting to call a dependent service typically needs **two independent connection types** allowed: **DNS UDP/TCP 53** to the real resolver and **TCP/UDP to the backend** on the right port/protocol. If the backend is also ingress-isolated, **destination ingress** must be allowed as well. Service DNS, ClusterIP, and Ready Pods do not automatically create network permissions blocked by NetworkPolicy.

With standard NetworkPolicy, select targets using **`namespaceSelector` + `podSelector` in the same peer item** to apply AND; separate `to`/`from` items and separate policies combine additively via OR. Selectors match **Pod labels**, not Service names or FQDNs. External APIs require CIDR policies, egress gateways, or CNI-specific extensions; NodeLocal DNSCache, `hostNetwork`, and NAT may require verification per dataplane.

The safe workflow is **verify CNI enforcement → inventory dependencies → check DNS path/Pod labels → apply default deny in lab → open DNS → open exact backend and ingress direction if needed → positive/negative tests → monitor and sync desired state**. This approach keeps workloads running while avoiding turning a small DNS issue into a network-wide egress exception.
