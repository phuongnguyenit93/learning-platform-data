# Responsibilities of CNI, DNS, Network Policies, and Path Observability Tools

> **Chapter: Cluster Networking.** This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practice deploying, updating, monitoring, and troubleshooting workloads on clusters based on **desired state** and safe operating principles. The focus is **clearly dividing responsibilities** among Pod network connectivity, name resolution, allowing/blocking traffic flows, and observing root causes. One layer working does not mean the whole path works.

## Learning Objectives

After this lesson, you can:

1. Explain how **CNI/IPAM and the network dataplane** allocate and connect Pod IPs, forward same-node/cross-node traffic, and differ from Service load balancing.
2. Describe **cluster DNS**, CoreDNS, and the common `kube-dns` Service; distinguish name-resolution errors from TCP/UDP/HTTP errors.
3. Explain that **NetworkPolicy** is declared via the Kubernetes API yet requires CNI/dataplane support to enforce; read `podSelector`, `namespaceSelector`, `ingress`, `egress`, protocols, and ports accurately.
4. Recognize common traps: **DNS is not access permission**, **RBAC does not replace NetworkPolicy**, `kubectl port-forward` does not verify the full Service path, and not all CNIs expose identical observability tools.
5. Apply a diagnostic workflow from **Pod/Node → DNS → Service/EndpointSlice → policy → TCP/HTTP → CNI/dataplane** backed by concrete evidence.
6. Practice a Deployment, Service, tester Pods, and a source-restricting NetworkPolicy on a lab cluster; separate safe observation from write actions impacting the environment.

## 1. Big Picture: Which Question Does Each Component Solve?

When a `client` Pod calls `http://web.network-observe-lab.svc:8080/`, a single request can traverse several layers:

- The Pod needs an **IP, interface, and network path** to send packets.
- The Pod needs a **DNS resolver** to translate `web.network-observe-lab.svc` into a Service address.
- The Service needs **backend endpoints** determined by selectors and readiness.
- The **Service dataplane** chooses an endpoint and forwards per its implementation.
- **CNI/network dataplane** carries packets to the target Pod on the same node or another node.
- **NetworkPolicy** (if applied and enforced) may restrict source/destination/protocol/port.
- The target application must **actually listen on the port and reply**; earlier layers succeeding does not guarantee HTTP 200.

```mermaid
flowchart LR
    CLIENT["Client Pod"] -->|"Name web.namespace.svc"| DNS["DNS server/CoreDNS"]
    DNS -->|"Service address"| CLIENT
    CLIENT -->|"TCP to ClusterIP:8080"| DP["Service dataplane<br/>kube-proxy or alternative"]
    API["Service + EndpointSlice<br/>(state via Kubernetes API)"] -.->|"Configures endpoints"| DP
    DP -->|"Forwards to PodIP:80"| NET["CNI / Pod network"]
    NET --> POLICY["Network policy enforcement<br/>if plugin supports"]
    POLICY --> BACKEND["Backend Pod<br/>app listening TCP/80"]
```

This diagram is a **logical flow**: DNS, API, and EndpointSlice are not necessarily "network hops" in every HTTP request. Node dataplanes normally hold synchronized Service/backend state locally; EndpointSlice is **data describing endpoints**, not an intermediate proxy.

### 1.1 Responsibility and Boundary Table

| Component | Primary Responsibility | Does Not Guarantee by Itself |
|---|---|---|
| **CNI plugin and related network components** | Sets up Pod networking, IPAM/routes/interfaces or system equivalents; provides Pod-to-Pod paths. | DNS resolution, app listening sockets, TLS, or allowing traffic blocked by policies. |
| **In-cluster DNS** | Answers Service/Pod name queries per configuration; commonly CoreDNS. | TCP connectivity to backends, Ready Pods behind Services, or opening firewalls. |
| **Service + EndpointSlice controller** | Declares logical address/ports, backend sets, and endpoint conditions. | Running the app, configuring cluster-wide CNI, or fixing DNS faults. |
| **Service dataplane** | Forwards requests to an eligible backend when clients call Service IP/port. | HTTP path/host routing, application retries, or authorization. |
| **NetworkPolicy API** | Describes which Pods are isolated and which traffic is permitted. | Blocking packets if the plugin lacks enforcement; replacing auth/TLS. |
| **Observability tools** | Supplies logs, metrics, events, DNS answers, TCP/HTTP results, and optional flow traces. | Fixing broken configs or proving root cause from a single signal alone. |

**Operational principle:** when an error appears, ask **"At which layer did the request stop?"** before editing YAML. Deleting a NetworkPolicy will not fix an app bound to localhost; restarting CoreDNS will not fix a wrong `targetPort`.

## 2. CNI: Providing Pod Networking and Inter-Node Packet Delivery

### 2.1 CNI Is an Integration Standard and Plugin Ecosystem

**Container Network Interface (CNI)** defines how runtime/kubelet work with network plugins to set up and tear down Pod network namespaces. A Kubernetes deployment may include CNI/IPAM plugins alongside node agents and network-provider control-plane components.

Common tasks:

1. **IPAM:** allocate Pod addresses from an appropriate range or cloud network infrastructure.
2. **Interface attachment:** create interface/route configurations for the Pod network namespace and connect it to the node dataplane.
3. **Same-node connectivity:** forward packets from Pod A to Pod B on the same node via bridges, virtual Ethernet, eBPF, or another design.
4. **Cross-node connectivity:** provide routes, overlay encapsulation, or native/cloud VPC paths to Pod IPs on other nodes.
5. **Resource cleanup:** reclaim network configuration when Pods terminate, preventing IP/route leaks.

**Do not equate CNI with a single daemon.** Implementations can span multiple components: plugins running add/del, agents installing routes, controllers assigning IP ranges, and dataplanes enforcing policies. Names like Cilium, Calico, Flannel, or cloud CNIs represent architectural choices; **never** assume all plugins offer identical NetworkPolicy, flow visibility, or eBPF features.

### 2.2 What Must the Pod-to-Pod Path Establish?

Under the standard Kubernetes network model:

- Both Pods have their own IP addresses, even across two different nodes.
- Pods can communicate via Pod IPs without manually NATting source addresses to Node IPs on **basic Pod-to-Pod** paths when policies permit.
- Inter-node packets may be **overlay-encapsulated** on the underlay; that does not conflict with Pod addresses visible at the application layer.
- `hostNetwork: true` carries different semantics from regular Pods and may alter policy/dataplane rules.

```mermaid
flowchart LR
    subgraph A["Node A — 192.168.50.11 (example)"]
        PA["Client Pod<br/>10.244.1.10"] --> NA["CNI / node A route"]
    end
    subgraph B["Node B — 192.168.50.12 (example)"]
        NB["CNI / node B route"] --> PB["Web Pod<br/>10.244.2.20"]
    end
    NA -->|"Native underlay route<br/>or overlay tunnel"| NB
```

All addresses in the diagram are **illustrative only**, never real subnets. Node IP is an infrastructure address; Pod IP comes from the cluster's network model. Not every cloud CNI separates Pod ranges from node subnets; some allocate Pod IPs directly from the VPC.

### 2.3 Are CNI, Service Dataplane, and `kube-proxy` the Same?

Not necessarily.

- **CNI/Pod networking** handles connectivity to **Pod IPs**.
- **Service dataplane** handles virtual **ClusterIP:port** addresses and selects backends from Service/EndpointSlice data.
- Within a cluster, the Service dataplane may be run by **`kube-proxy`** (iptables, nftables, or version-appropriate modes) or replaced/handled by a **CNI/eBPF implementation**.
- **NetworkPolicy enforcement** may be handled by CNI, an eBPF dataplane, a cloud controller, or an integrated policy plugin if supported.

A call **directly to a Pod IP** normally bypasses Service VIP mapping. A call to a **ClusterIP** requires the Service dataplane even when Pod A and Pod B sit on the same node. Hence **PodIP works while ServiceIP fails** points to a different layer than **cross-node PodIP times out**.

### 2.4 IP Ranges and MTU

Distinguish:

| Address / Setting | Meaning | Where to Observe |
|---|---|---|
| `Node.status.addresses` | Node InternalIP/ExternalIP per infrastructure. | `kubectl get nodes -o wide`, `describe node`. |
| `Pod.status.podIP/podIPs` | Pod addresses, IPv4 and/or IPv6. | `kubectl get pods -o wide`, `get pod -o yaml`. |
| `Service.spec.clusterIP/clusterIPs` | Virtual Service IP; not a backend Pod. | `kubectl get service -o yaml`. |
| Pod CIDR/IP pool | IP range assigned to Pods per CNI/IPAM. | CNI design, node info if allocated, infrastructure config. |
| MTU | Maximum packet size per network segment. | Network metrics, routes/interfaces via authorized infra tools. |

Overlays add encapsulation overhead; **mismatched MTUs** cause small packets to succeed while large requests time out or crawl due to fragmentation or broken PMTU discovery. Never edit production node MTUs just because a large `ping` failed; verify CNI mode, underlay, and actual traffic paths.

## 3. DNS in Kubernetes: Resolving Names, Not Proxying HTTP

### 3.1 CoreDNS and the `kube-dns` Service

In many clusters, **CoreDNS** serves Pod DNS queries. The Service fronting DNS often retains the name `kube-dns` in namespace `kube-system` for historical compatibility, even when backend Pods run CoreDNS.

Typical flow:

```text
Client Pod
  → resolver reads /etc/resolv.conf
  → DNS query to DNS Service IP or NodeLocal DNSCache
  → CoreDNS / DNS implementation replies
  → client uses returned IP to open separate TCP/UDP connection to target
```

**Not every cluster uses identical default CoreDNS names/labels.** Providers may run node-local DNS caches, other DNS servers, custom cluster domains, or control-plane-isolated networks. Verify actual config rather than hard-coding DNS IPs in applications.

### 3.2 How Is Service DNS Structured?

For a regular Service:

```text
<service>.<namespace>.svc.<cluster-domain>
```

For example, `web.network-observe-lab.svc.cluster.local` if the cluster domain is `cluster.local`.

| Queried Name Inside Pod | Condition | Things to Remember |
|---|---|---|
| `web` | Client in same namespace with matching DNS search path. | Short names are **namespace-dependent**. |
| `web.network-observe-lab` | Client in another namespace when search path permits. | Including namespace clarifies target. |
| `web.network-observe-lab.svc.cluster.local` | Matching cluster domain. | FQDN is generally reliable when actual config matches. |
| External name `api.partner.example` | DNS server has upstream/forwarding to external domains. | Can be affected by egress policy, upstream DNS, firewalls, or split-horizon DNS. |

For a **ClusterIP Service**, A/AAAA records typically point to `clusterIP`/`clusterIPs`. For a **headless Service** (`clusterIP: None`), DNS returns eligible endpoint/Pod addresses instead of a virtual IP. **ExternalName** returns a CNAME to an external DNS name without creating a Kubernetes proxy.

Creating/changing Services or backends can take DNS TTL or API sync time to update records; **a DNS answer does not guarantee backend connectivity works**.

### 3.3 `dnsPolicy`, `dnsConfig`, and `/etc/resolv.conf`

Regular Pods normally use `dnsPolicy: ClusterFirst`, where kubelet sets cluster resolver settings. Other options include:

- `Default`: inherits resolver settings from the node per Kubernetes semantics.
- `None`: user explicitly defines DNS settings via `dnsConfig`.
- `ClusterFirstWithHostNet`: commonly used when `hostNetwork: true` Pods still need cluster DNS resolution.

Inside a container, `/etc/resolv.conf` displays `nameserver`, `search`, and `options`. An option like `ndots:5` causes resolvers to try search-suffix expansions before/alongside the literal name; this can multiply DNS queries, latency, and DNS traffic, especially for external names lacking a trailing dot.

Never "fix" DNS errors by overwriting `/etc/resolv.conf` inside production Pods without understanding kubelet/`dnsPolicy` settings. During debugging, separate **wrong DNS name**, **unreachable DNS server**, **unexpected DNS answer**, and **TCP failing to the returned IP**.

### 3.4 Isolating DNS Errors by Output

| Observation | Possible Interpretation | Next Check |
|---|---|---|
| `NXDOMAIN` for `web.namespace.svc` | Wrong name/namespace/domain, Service missing, or record unpublished. | Real name, `kubectl get svc -n namespace`, suffix, and CoreDNS. |
| Query timeout | Cannot reach DNS server, blocked UDP/TCP 53, broken DNS Pod/cache, overload/route. | Resolver config, DNS Service/endpoints, egress policies, network path. |
| `SERVFAIL` | DNS server processing/forwarding failure or upstream error; not merely missing Service. | CoreDNS metrics/logs and upstream access under permissions. |
| Right ClusterIP returned, `curl` still times out | DNS finished its job; fault likely in Service/backends/policies/TCP. | EndpointSlice, Service `targetPort`, listeners, CNI, NetworkPolicy. |
| Internal names work, Internet names fail | Upstream DNS, forward config, egress policy, or external DNS. | Compare domains, DNS metrics, upstream path. |
| Exact FQDN works, short name fails | Search domains, namespace, or resolver options. | `/etc/resolv.conf`, `dnsPolicy`, and queried name. |

**Watch caching:** TTLs and NodeLocal DNSCache (if present) can cause Pods to see slightly different answers briefly. Before restarting CoreDNS, verify queries across multiple Pods/nodes, Service change timing, and active caches.

## 4. Service and EndpointSlice: The Bridge Between Names/Addresses and Backends

A typical Service has a selector, ports, and a ClusterIP. Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: network-observe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

Backend Pod declares:

```yaml
ports:
  - name: http
    containerPort: 80
```

The connection path is **client → DNS → ClusterIP:8080 → dataplane selects endpoint → PodIP:80**. `containerPort` is only metadata / named port declaration; the app must open TCP/80 and bind an interface reachable by clients from other Pods.

### 4.1 Three Commonly Confused Backend States

1. **Pod has an IP:** networking has been set up at some level; does not prove the app is ready.
2. **Pod Ready:** kubelet/probe readiness passed; reflects readiness as defined by the probe.
3. **EndpointSlice Ready:** controller publishes backends and readiness state for dataplane selection. Exceptions exist like `publishNotReadyAddresses: true`; terminating endpoints also carry `serving/terminating`.

**EndpointSlice is not an HTTP proxy.** It describes addresses, ports, `targetRef`, and conditions. The Service dataplane updates asynchronously; check EndpointSlice and sync state when "Service has an IP yet zero backends."

### 4.2 Conclusions You Should and Should Not Draw from Tests

| Test | What Was Verified | What Was Not Proven |
|---|---|---|
| `nslookup web` | Resolver returns DNS record. | Service has Ready endpoints or working HTTP listener. |
| `curl http://<PodIP>:80/` from another Pod | Pod-to-Pod path, policies, TCP, and HTTP to one instance. | Service selector/ClusterIP/dataplane works. |
| `curl http://web:8080/` from a Pod | DNS, Service mapping, Pod route, policies, and overall HTTP app. | Every backend is healthy or external LB/Ingress works. |
| `kubectl port-forward svc/web 8080:8080` | API/kubelet tunnel to one Pod chosen via the Service. | In-cluster clients traverse DNS/ClusterIP/`kube-proxy`/eBPF normally. |
| `kubectl get pod -o wide` | API reports Pod IP/node/status at read time. | Any actual connectivity between two Pods. |
| `kubectl rollout status deployment/web` | Controller reports rollout progress per conditions. | DNS, policies, egress, or business requests succeeding. |

Some CNI Service dataplanes use eBPF and show no rules in `iptables`. Thus, **seeing no `iptables` rules** is insufficient to claim Services are broken; identify the dataplane type before picking tools.

## 5. NetworkPolicy: Who Is Permitted to Talk to Whom?

### 5.1 Purpose and Enforcement Scope

NetworkPolicy is the Kubernetes `networking.k8s.io/v1` resource using selectors and rules to specify permitted traffic to/from Pods. The Kubernetes API server **stores the policy**, while a NetworkPolicy-capable CNI/dataplane **enforces it**.

Key rules:

- **No NetworkPolicy selecting a Pod** in a given direction generally means traffic in that direction is **allowed under standard policy**, though cloud firewalls, host firewalls, or extended policies can still block it.
- Once **at least one NetworkPolicy with `Ingress` selects a Pod**, the Pod becomes **ingress-isolated**, and allowed sources/ports equal the **union of ingress rules** across policies selecting it.
- Similarly, when a policy selects a Pod with `Egress`: egress is isolated, allowing only declared destinations/ports.
- A Pod A → Pod B connection must satisfy **A's egress** and **B's ingress** whenever those respective directions are isolated.
- Standard rules operate primarily at **L3/L4** (IPs/labels, protocol, port), **not** authenticating users, JWTs, URL paths, or TLS certificates.
- Policies apply to Pods by labels and namespaces; they are **not uniformly guaranteed** for `hostNetwork` or node traffic across all implementations.

### 5.2 Default Allow vs. Default Deny

"Default deny" happens only when **an isolating policy is present**, not simply because Pods sit in a new namespace. For example, this policy isolates **ingress for every Pod in the namespace** because `podSelector: {}`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: network-observe-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

With no `ingress` allow rules, connections to selected Pods are blocked under standard policy. **Never apply this policy to namespaces holding uninventoried workloads**; DNS, probes, monitoring, cross-service traffic, or unprepared Pods can break.

To isolate egress, add a corresponding `Egress` policy. **Default deny ingress does not imply default deny egress**, and vice versa.

### 5.3 Selectors in `from/to`: AND vs. OR

This syntax mistake causes major network misconfigurations:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
        podSelector:
          matchLabels:
            role: caller
```

Inside a **single list item** of `from` containing both `namespaceSelector` and `podSelector`, the two conditions combine with **AND**: only Pods with `role=caller` inside namespaces labeled `team=payments` are allowed.

Contrast with:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
      - podSelector:
          matchLabels:
            role: caller
```

Here there are **two list items**, combined with **OR**: Pods from any `team=payments` namespace **or** `role=caller` Pods in the policy's own namespace. That scope is substantially broader.

**Note:** a `podSelector` without a `namespaceSelector` inside a peer selects Pods in the **same namespace** as the policy. A namespace is only a naming/selector boundary, **not an automatic traffic barrier**.

### 5.4 `ipBlock`, Protocol/Port, and Important Exceptions

- `ipBlock.cidr` targets IP CIDRs; useful for certain IP endpoints, yet interaction with NAT before/after NetworkPolicy **depends on the dataplane**, so do not default to it over Pod/namespace selectors for internal traffic.
- `ports[].port` can be a number or named port per policy semantics and backend type; never copy Service port 8080 into a target policy if the policy enforces on **Pod port 80** without understanding the DNAT path.
- Common protocol values are `TCP`, `UDP`, and `SCTP` where supported by cluster/CNI; do not assume a TCP/53 rule suffices for all DNS queries, since DNS typically uses UDP/53 and can fall back to TCP/53.
- Standard policies **do not resolve DNS names** as allowlist targets. Some CNIs add FQDN policy extensions, though those are **outside the standard NetworkPolicy API**; record plugin/version when using them.
- Never assume default-deny NetworkPolicies always block Pod ↔ node/kubelet/hostNetwork traffic uniformly; host/loopback paths and CNI specifics require separate evaluation.

### 5.5 DNS When Enabling Default-Deny Egress

A classic mistake is **Pods losing Service DNS resolution** after enabling default-deny egress. Pods must reach the actual resolver, typically over UDP/TCP port 53. However, the resolver's address/Pod depends on deployment:

1. Inspect `/etc/resolv.conf` **inside the failing Pod** to identify the nameserver.
2. Inspect the DNS Service/Pods in the system namespace if permitted, e.g., `kube-dns`/CoreDNS.
3. Check whether the cluster uses **NodeLocal DNSCache** or another DNS proxy; Pods may query a node-local IP rather than going straight to DNS Pods.
4. Choose egress rules with the right source/destination/ports **matching how the CNI enforces NAT/Services**, testing both UDP and TCP.
5. Check ingress NetworkPolicies on DNS Pods if DNS Pods themselves are policy-isolated.

**Illustrative** example rule, usable only after confirming DNS Pods in `kube-system` carry `k8s-app=kube-dns` and the namespace carries `kubernetes.io/metadata.name=kube-system`:

```yaml
# Egress policy snippet for selected Pods:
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

**Do not copy verbatim into production** if your cluster uses different labels, NodeLocal resolvers, or policy plugins handling DNS Service IPs differently. This snippet also omits other required application egress beyond DNS; design the full allow set before isolating.

## 6. Path Observability: Which Tool Answers Which Question?

Network faults usually require combining **multiple pieces of evidence**. The wrong tool or testing from the wrong location can invert your conclusions.

### 6.1 Declarative and Controller Layer: `kubectl`

Read-only commands:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get svc -A
kubectl get endpointslices -A
kubectl get networkpolicies -A
```

`-A` commands require cross-namespace list permissions; if unauthorized, scope to the target namespace. These commands show **what the Kubernetes API records**, not proof that packets traverse the network cleanly.

Once you know the namespace:

```bash
kubectl get pod -n network-observe-lab -o wide
kubectl get svc -n network-observe-lab -o yaml
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web -o yaml
kubectl get networkpolicy -n network-observe-lab -o yaml
kubectl get events -n network-observe-lab --sort-by=.metadata.creationTimestamp
```

- **Service selector differs from Pod labels:** Service finds no matching backends.
- **EndpointSlice shows `ready: false`:** inspect Pod readiness rather than tweaking DNS.
- **Pod Pending:** networking may not be configured yet due to scheduling/admission/image/PVC errors; read Events and `describe pod`.
- **Pod has PodIP:** does not yet guarantee listeners, policies, or cross-node routes work.

### 6.2 DNS Layer: `nslookup`, `dig`, `getent`, Resolver

Test from the **exact failing namespace and node/client context**, where tools exist:

```bash
# Run inside a lab Pod with BusyBox/nslookup:
kubectl exec -n network-observe-lab net-probe -- cat /etc/resolv.conf
kubectl exec -n network-observe-lab net-probe -- nslookup web
kubectl exec -n network-observe-lab net-probe -- nslookup web.network-observe-lab.svc.cluster.local
```

Examine response codes, answer IPs, query latency, and queried servers. Avoid printing env vars or credentials. If DNS succeeds while HTTP fails, do not restart CoreDNS right away: test TCP/HTTP and inspect EndpointSlices.

`dig` inspects A/AAAA/SRV records, TTLs, and detailed status, though **not every container image includes `dig`**. Never install tools directly into production containers if immutability/security rules forbid it; use a test Pod or an approved debug image.

### 6.3 TCP/UDP/HTTP Layer: `curl`, `wget`, `nc`, and Listeners

Error interpretation table:

| Test Result | Initial Hint | Not Yet Ruled Out |
|---|---|---|
| DNS succeeds, TCP connects, HTTP 200 | Path to the **chosen backend** is working. | Other Pods may be broken, or other business routes may fail. |
| `Connection refused` | No listener on IP:port or packets actively rejected/reset. | Wrong `targetPort`, app bound to localhost, policy/proxy reset. |
| TCP timeout | Packets dropped, wrong routes, firewall/policy, node/CNI/dataplane, or unresponsive backend. | A single timeout cannot pinpoint which hop dropped it. |
| TLS handshake/certificate error | TCP path exists, yet TLS/cert/hostname/SNI fails. | DNS may still return the right IP; do not fix CNI first. |
| HTTP 404/503 | Reached an HTTP server/proxy; wrong route or no healthy backends. | Check `Server`/response headers and app/Ingress logs. |
| Only large payloads time out | MTU/fragmentation, proxy buffering, app, or link path. | Need packet sizes, traces, and tests along exact path. |

Direct verification:

```bash
# HTTP via Service from tester Pod:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/

# Direct Pod IP: substitute address read from kubectl get pods.
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://<pod-ip>:80/
```

Calling Pod IP bypasses Service mapping, yet remains subject to policies and CNI paths. If Pod IP works while Service fails, prioritize Service selector/`targetPort`/EndpointSlice/dataplane. If both fail, focus on Pod listeners, policies, or CNI routes first.

### 6.4 Cluster DNS and Dataplane Metrics Layer

With appropriate platform visibility:

- **CoreDNS metrics:** request counts, response codes (NOERROR/NXDOMAIN/SERVFAIL), latency, cache hit/miss, upstream errors; correlate with failure timestamps.
- **DNS Service/endpoints:** are DNS Pods Ready, and do Service IP and EndpointSlices match?
- **CNI metrics:** packet drops, policy denies, inter-node tunnel health, interface/route errors, endpoint identities, and dataplane agent health per implementation.
- **Service dataplane:** Service/EndpointSlice sync errors, connection/conntrack counts, and load-balancing routes per active system.
- **Node/network:** interface drops, MTU, DNS caches, route/conntrack saturation, firewalls, or cloud security groups where authorized.

Some platforms offer flow observability tools (like Hubble in Cilium environments or plugin/cloud flow logs). These differ in **schemas, permissions, and granularity**; never assume every cluster already has them.

**Drop metrics alone do not reveal full root cause.** A network policy deny may be intended behavior, whereas an MTU/route drop is a technical fault; inspect exact rules, source/destination, and timestamps.

### 6.5 Packet Capture/Tracing Is the Last Step, Not the First

Tools like `tcpdump`, `ss`, `ip route`, `traceroute`, `conntrack`, `iptables`/`nft`, and eBPF tracing are valuable when inspecting packet paths. However:

- Minimal app containers typically **lack** these tools.
- Capturing inside Pods may require `NET_RAW` or `NET_ADMIN`, and on nodes even stronger privileges; never grant `privileged` or mount host filesystems casually for debugging.
- `traceroute`/ICMP does not always reflect real TCP paths or infrastructure policies.
- Packet captures can expose **payloads, tokens, cookies, and sensitive data**; enforce strict scope, retention limits, approvals, and secure storage.
- eBPF dataplanes do not necessarily appear cleanly in `iptables` listings like traditional `kube-proxy` clusters.

When this step is needed, follow platform/SRE procedures: authorized debug Pods/ephemeral containers, targeted namespaces/nodes, short capture windows, and data filtering. **Never edit `iptables`, CNI DaemonSets, or eBPF maps in production just to experiment.**

## 7. Integrated Lab: DNS, Service, and NetworkPolicy

**Objective:** verify the difference between a **resolved service**, a **reachable service**, and a **policy-restricted service**. This lab uses namespace `network-observe-lab` and distinctly labeled objects without touching CNI/`kube-proxy`/CoreDNS.

**Prerequisites:** Lab cluster allowing namespace, Deployment, Pod, Service, and NetworkPolicy creation. For policy results to be meaningful, the network plugin must **enforce NetworkPolicies**. Otherwise, NetworkPolicy objects are stored by the API without blocking packets. Never use a namespace hosting other workloads.

### 7.1 Step 1 — Check Context and Components

```bash
kubectl config current-context
kubectl get namespace network-observe-lab
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get svc -n kube-system
```

Some managed clusters deny read access to system namespaces; if so, skip those commands and use platform-published documentation. Never flip feature flags or install a new CNI just to run a lesson.

If the lab namespace does not exist and you have creation rights:

```bash
# WRITE COMMAND: run only on an authorized lab cluster.
kubectl create namespace network-observe-lab
```

### 7.2 Step 2 — Deploy Web and Service

Save manifest `network-observe-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: network-observe-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: network-observe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
```

Nginx in this example typically listens on TCP/80 and serves a default page; image/tag is for practice only. Production requires approved images, pinned digests, Pod Security, non-root strategies, and matching policies. If a restricted cluster rejects this Nginx image, substitute an approved test web image and update ports/probes accordingly; **do not relax production security policies**.

Validate then apply:

```bash
kubectl apply --dry-run=server -f network-observe-web.yaml
kubectl diff -f network-observe-web.yaml

# WRITE COMMAND, after confirming lab cluster:
kubectl apply -f network-observe-web.yaml
kubectl rollout status deployment/web -n network-observe-lab --timeout=180s

# Observe:
kubectl get deployment,pods,svc -n network-observe-lab -o wide
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web
```

Server-side dry-run depends on RBAC/admission/schema and does not guarantee Pods will schedule; `kubectl diff` may return exit code 1 when expected changes exist.

### 7.3 Step 3 — Two Client Pods with Different Roles

Save `network-observe-clients.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: net-probe
  namespace: network-observe-lab
  labels:
    role: probe
spec:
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
  name: net-guest
  namespace: network-observe-lab
  labels:
    role: guest
spec:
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
```

Apply to the **lab** after dry-run:

```bash
kubectl apply --dry-run=server -f network-observe-clients.yaml

# WRITE COMMAND:
kubectl apply -f network-observe-clients.yaml
kubectl get pods -n network-observe-lab -o wide
```

Wait until both client Pods are Running. If BusyBox lacks `nslookup` or `wget` in a particular image build, use an organization-approved debug image; no `privileged` permissions are required.

### 7.4 Step 4 — Baseline Checks Before NetworkPolicy

```bash
# DNS from Pod probe:
kubectl exec -n network-observe-lab net-probe -- cat /etc/resolv.conf
kubectl exec -n network-observe-lab net-probe -- nslookup web

# HTTP via Service from both clients (before blocking policies exist):
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://web:8080/
```

Expected outcome in a clean lab namespace with healthy CNI: both clients resolve DNS and reach `web`. If broader platform NetworkPolicies/CNI policies already apply or the web image is not ready, the baseline will differ. **Do not stack more policies** hoping to get lucky when the baseline fails; diagnose first.

### 7.5 Step 5 — Apply Ingress Policy Restricting Clients

Save `network-observe-policy.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-only-probes
  namespace: network-observe-lab
spec:
  podSelector:
    matchLabels:
      app: lab-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: probe
      ports:
        - protocol: TCP
          port: 80
```

**Read the policy precisely:** it selects **`web` Pods** as targets and allows **Pods with `role=probe` in the same namespace** on TCP/80. It does not change Service port 8080; the Service dataplane forwards to port 80 on backends. The policy isolates **only `web`'s ingress**; it does not block DNS or egress on either client by default.

Run:

```bash
kubectl apply --dry-run=server -f network-observe-policy.yaml
kubectl diff -f network-observe-policy.yaml

# WRITE COMMAND, strictly on your managed lab namespace:
kubectl apply -f network-observe-policy.yaml

kubectl get networkpolicy web-only-probes -n network-observe-lab -o yaml
```

Repeat the tests:

```bash
# Allowed by ingress policy:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://web:8080/

# Expected to be blocked if CNI enforces policy and no other allow policy exists:
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://web:8080/

# DNS can still resolve unless another policy blocks DNS:
kubectl exec -n network-observe-lab net-guest -- nslookup web
```

**Account for asynchronous convergence:** policy enforcement may take a brief moment to program the dataplane. If `net-guest` can still call `web`, check whether the CNI supports NetworkPolicy, whether another allow policy selects `web`, and whether selectors/namespaces match. **NetworkPolicies have additive allow semantics**: applying a new policy does not revoke permissions granted by other active policies.

Never assume a failed HTTP response on the very first attempt proves policy enforcement works; inspect CNI logs/status/flows if available.

### 7.6 Step 6 — Cross-Check with Direct Pod IP Path

Get `web` Pod IPs via:

```bash
kubectl get pods -n network-observe-lab -l app=lab-web -o wide
kubectl get endpointslices -n network-observe-lab -l kubernetes.io/service-name=web -o yaml
```

Substitute `<web-pod-ip>` with a real Pod IP:

```bash
# Authorized client:
kubectl exec -n network-observe-lab net-probe -- wget -qO- http://<web-pod-ip>:80/

# Other client: expected to be blocked by the same ingress policy in supporting environments.
kubectl exec -n network-observe-lab net-guest -- wget -qO- http://<web-pod-ip>:80/
```

NetworkPolicy selects **target Pods**, so when enforced, it governs both direct PodIP calls and calls routed through Services to those Pods. For Service traffic, NAT/policy evaluation order and CNI mode can introduce nuances; inspect live behavior and dataplane docs if results diverge.

### 7.7 Step 7 — Clean Up Only Created Resources

Ensure no other team is using these lab objects, then:

```bash
# WRITE COMMAND: delete only resources belonging to this lab.
kubectl delete networkpolicy web-only-probes -n network-observe-lab --ignore-not-found
kubectl delete pod net-probe net-guest -n network-observe-lab --ignore-not-found
kubectl delete deployment web -n network-observe-lab --ignore-not-found
kubectl delete service web -n network-observe-lab --ignore-not-found
```

Do not delete shared namespaces. Never delete CNI plugins, CoreDNS, or unrelated cluster NetworkPolicies. Deleting a policy reopens traffic according to remaining allow rules; policy deletion itself is an impactful network change.

## 8. Diagnosing by Symptom to Avoid Fixing the Wrong Layer

| Symptom | Layer to Prioritize | Evidence to Collect |
|---|---|---|
| Pod gets no Pod IP, event `FailedCreatePodSandBox` | CNI/IPAM/node networking, sometimes runtime. | `describe pod`, events, CNI agent health per permissions. |
| Pod-to-Pod works same-node, times out cross-node | CNI routing/tunnels/underlay firewall/MTU. | PodIP–node mapping, node conditions, network flows, matching routes. |
| `nslookup web` returns NXDOMAIN | DNS naming/namespace/Service existence. | `resolv.conf`, Service name, CoreDNS responses. |
| `nslookup web` times out | DNS path, egress/ingress policy, DNS server/cache, CNI. | Nameserver, UDP/TCP 53, DNS Service/endpoints/metrics. |
| DNS returns ClusterIP yet HTTP to Service fails | Service selector/EndpointSlice/dataplane, NetworkPolicy, or app listener. | Compare direct PodIP vs. Service, `targetPort`, readiness. |
| `PodIP:80` works yet `ClusterIP:8080` fails | Service dataplane/ports/selector/endpoints. | Service YAML, EndpointSlice, node dataplane policies. |
| `ClusterIP:8080` works yet Service name fails | DNS resolver/config/records. | `nslookup` FQDN vs. short name, `resolv.conf`. |
| Applied policy yet traffic still flows | CNI lacks enforcement, another allow policy, wrong selector. | All NetworkPolicies selecting Pod, CNI capabilities, flow logs. |
| Applied default-deny egress then DNS broke | Missing egress to the actual DNS resolver. | `resolv.conf`, NodeLocal DNSCache/CoreDNS, UDP/TCP 53. |
| Only one namespace is blocked | Policy selector or different namespace labels. | Pod/namespace labels and per-namespace policies. |
| `kubectl exec` works, HTTP service fails | API/kubelet path differs from Pod-to-Service path. | Test from client Pod via DNS/ClusterIP; do not infer from exec. |
| HTTP 200 returned yet business logic fails | App dependencies, auth, database, retries, TLS, or logic. | Application logs, tracing, business metrics. |
| Pod Internet egress times out | DNS, policies, NAT/routes, proxies, firewalls, external service. | Compare DNS response, TCP, cloud egress path, provider errors. |
| Only large payload requests fail | MTU/fragmentation, proxy/timeout, or app. | Packet sizes, request traces, routes, dataplane metrics. |

### 8.1 "Start with Yes/No Questions" Workflow

1. **Right context/namespace?** Many phantom incidents come from reading the wrong cluster.
2. **Do client and backend Pods have IPs and Ready status?** If not, check scheduling, CNI sandbox, images, and readiness.
3. **Is the target DNS, ClusterIP, or PodIP?** Record exact target address and port.
4. **Does DNS resolve?** If not, check resolver/server/DNS policies.
5. **Does the Service have Ready endpoints?** If not, check selectors/probes/Pod labels.
6. **Does calling `PodIP:targetPort` directly work?** If not, check listeners/CNI/ingress-egress policies.
7. **Does calling `ClusterIP:port` work?** If not despite working PodIP, check Service dataplane and NAT/policies.
8. **Does it fail only cross-node or from one client namespace?** Isolate inter-node CNI or NetworkPolicy selectors.
9. **TCP succeeds yet HTTP fails?** Inspect Host headers, TLS/SNI, Ingress/Gateway, and app logs.
10. **Do you have before/after change evidence?** Avoid concluding from one `curl` and one log line.

### 8.2 Diagnostic Flowchart

```mermaid
flowchart TD
    A["Client reports cannot call web"] --> B{"Does DNS return the right IP?"}
    B -->|"No"| C["Check resolv.conf, DNS cache, CoreDNS, egress 53"]
    B -->|"Yes"| D{"Does EndpointSlice have Ready endpoints?"}
    D -->|"No"| E["Selector, Pod labels, readiness, and targetPort"]
    D -->|"Yes"| F{"Does direct PodIP:port work?"}
    F -->|"No"| G["Listener, Pod CNI route, ingress/egress policy, node"]
    F -->|"Yes"| H{"Does Service ClusterIP:port work?"}
    H -->|"No"| I["Service dataplane, NAT/endpoint sync, and policies"]
    H -->|"Yes"| J["Check HTTP/TLS/application and dependencies"]
```

This condensed diagram does not cover every special case such as headless Services, ExternalName, sidecar proxies, service meshes, split-horizon DNS, or topology-filtered endpoints. Extend the path accordingly for those cases.

## 9. Critical Operational Pitfalls

### 9.1 Never Infer Root Cause from a Single Signal

- **"DNS answered so networking is fine":** False. DNS only proves query/resolver worked at that level, not backend TCP.
- **"PodIP is reachable so the Service is fine":** False. PodIP bypasses Service VIP translation.
- **"`port-forward` works so Ingress works":** False. `port-forward` uses an API/kubelet path separate from LoadBalancer/Ingress/Gateway.
- **"No NetworkPolicy means traffic definitely isn't blocked":** False. CNI-specific policies, cloud firewalls, meshes, host firewalls, or other policies may apply.
- **"Applying NetworkPolicy succeeded so traffic is blocked":** False. The API only stores it; enforcement requires a supporting plugin.
- **"CNI is healthy so CoreDNS is healthy":** False. DNS has its own Service, Deployment, caches/upstreams, and load.
- **"NetworkPolicy blocks HTTP by URL":** Inaccurate for standard NetworkPolicy; requires appropriate L7/proxy policies.
- **"Scaling up replicas fixes packet drops":** Not if the fault is routing, MTU, firewalls, or DNS.

### 9.2 Always Ensure Post-Change Observability

In production, every network change should document:

- **Source/destination:** namespaces, workload labels, Pod/Service identities—not just ephemeral IPs.
- **Protocol/port:** TCP/UDP and DNS if affected.
- **Before/after evidence:** DNS answer/latency, TCP connect, HTTP status, EndpointSlice, CNI flow/drop, or CoreDNS metrics.
- **Blast radius:** which environments/namespaces/nodes could be impacted.
- **Rollback:** exact manifests/policies/routes to revert and how to verify traffic recovery.
- **Owners:** application, platform, security, and network providers if underlay/cloud paths are involved.

"Rolling back the Deployment image" does not revert a broken NetworkPolicy/Service/Ingress if those are separate resources. Nor should you hand-edit `iptables`/eBPF maps on nodes when dataplanes/controllers will overwrite them.

### 9.3 Observability Also Requires Authorization and Security

Read access (`kubectl get`) differs from `pods/exec`, `pods/ephemeralcontainers`, and packet capture privileges. Debug shells inside Pods can access Secrets, config files, credentials, and sensitive traffic. Enforce least privilege, use approved images, scope tightly, store logs securely, and never paste packet captures or Authorization headers into public tickets.

## 10. Scenario Exercises

### Scenario A — DNS Works, Service Unreachable

A Pod runs `nslookup web.network-observe-lab.svc` and gets the right ClusterIP. Yet `wget http://web:8080/` times out. List at least six sequential checks.

**Hint:** check Service ports/selectors, EndpointSlice Ready state, test `PodIP:80`, inspect listener bind address, ingress/egress NetworkPolicies, and Service dataplane/CNI. Do not restart DNS when name resolution already returned the right IP.

### Scenario B — Only Same-Node Connections Succeed

Two Pods on the same node exchange TCP cleanly, yet placing one Pod on another node causes timeouts. Which layers will you inspect, and what will you avoid doing?

**Hint:** compare PodIP/nodeIP, CNI routes/overlays, underlay firewalls, MTU, node health, and policies. Avoid disabling production firewalls or enabling `hostNetwork` uncontrolled just to "test."

### Scenario C — Enabling Default-Deny Egress Breaks All Name Resolution

The app can no longer resolve internal Services or external domains. `/etc/resolv.conf` points to a cluster DNS IP. How should the policy be adjusted?

**Hint:** identify the real DNS server (CoreDNS Service vs. NodeLocal DNSCache), open flows to that exact resolver on UDP/TCP 53 alongside other necessary egress, and check CNI NAT/Service policy ordering. Never open unrestricted Internet egress unnecessarily.

### Scenario D — Two Different Policies Allow Different Sources

A `web` Pod has NetworkPolicy A allowing only `role=probe` and policy B allowing `role=monitor`. A `role=monitor` client still connects even though A omits it. Is this a bug?

**Hint:** no; allow rules across all policies selecting a Pod are **unioned**. To tighten access accurately, inventory every active policy.

### Scenario E — Policy Test Blocks Nothing

You apply `default-deny-ingress` in a lab, the API accepts it, yet traffic still passes. List conditions to verify before concluding anything.

**Hint:** do namespace and `podSelector` match the target Pods? Does the CNI support enforcement? Are host/mesh paths involved? Is traffic tested in the right direction/Pod? Could an existing connection in the dataplane need testing with a fresh connection? Never equate API acceptance with packet enforcement.

### Scenario F — `port-forward` Succeeds, In-Cluster Clients Time Out

`kubectl port-forward svc/web 8080:8080` works, while client Pods calling `web:8080` fail. Which layers do you diagnose?

**Hint:** `port-forward` does not verify the DNS/ClusterIP path. Check client Pod resolver, Service/EndpointSlice, network policies, CNI routes, dataplane, and backend app.

### Scenario G — Need to Trace Why a Packet Was Dropped

A cluster runs a CNI with built-in flow visibility, and an SRE wants to find the denied source. Propose the exact metadata to capture and safety boundaries.

**Hint:** timestamp, namespace, source/dest Pod labels/IPs, protocol/port, policy name/verdict, node, and trace ID; never capture payloads/credentials without approval. Verify actual tool/version commands rather than guessing flags from a different plugin.

## 11. Self-Check Questions

1. What is CNI typically responsible for when a Pod is created?
2. Why should Pod IPs and Node IPs not be used interchangeably?
3. How do direct Pod IP connections differ from ClusterIP connections?
4. When might `kube-proxy` not be the primary Service-forwarding component?
5. How do CoreDNS and the Service commonly named `kube-dns` relate?
6. Why can DNS return the right ClusterIP while HTTP still times out?
7. How do `dnsPolicy: ClusterFirst` and `/etc/resolv.conf` shape in-Pod resolution?
8. How do `NXDOMAIN`, `SERVFAIL`, and query timeouts differ?
9. Does the Kubernetes API server block packets on its own if CNI lacks NetworkPolicy support?
10. Does "no policies" mean a namespace is automatically isolated?
11. What does a policy with `podSelector: {}` and `policyTypes: [Ingress]` and no ingress rules mean?
12. Must an A → B connection satisfy both A's egress and B's ingress when those directions are isolated?
13. Are two separate `from` entries AND or OR? What about two selectors inside a single peer item?
14. Why can standard Pod-level NetworkPolicies not inspect HTTP URL paths or authorization headers on their own?
15. Why does enabling default-deny egress easily break DNS?
16. With NodeLocal DNSCache, how can DNS egress rules differ from targeting CoreDNS Pods directly?
17. What information does `kubectl get endpointslices` show?
18. How do you distinguish selector/EndpointSlice errors from cross-node CNI errors?
19. Why does `kubectl port-forward` not substitute for testing a Service from a client Pod?
20. Can `kubectl top pod` prove packet drops or network-policy denies?
21. When should you use CNI flow logs/metrics instead of packet captures?
22. Why should you not grant `privileged` or broad node privileges to a container just to run `tcpdump`?
23. Why should an observability workflow record timestamps, namespaces, protocols/ports, and before/after states?
24. When a policy is deleted, is that an impactful network change requiring change control?
25. How do you distinguish symptoms across DNS, Service dataplane, CNI, and applications?

**Summary answers:** (1) IPs/interfaces/routes and Pod networking per plugin. (2) Node belongs to the host; Pod belongs to the workload instance. (3) ClusterIP requires service mapping/backend selection; PodIP goes straight to the instance via CNI. (4) When an eBPF/CNI/provider dataplane replaces it. (5) DNS Service `kube-dns` commonly fronts CoreDNS Pods. (6) DNS only resolves names; backends/routes/policies/listeners can fail. (7) Kubelet configures DNS servers/search paths per Pod policy. (8) Name has no record, server hit a processing error, or no reply arrived. (9) No. (10) No automatic network isolation. (11) Default-deny ingress for selected Pods. (12) Yes. (13) OR across entries; AND inside one peer combining `namespaceSelector` + `podSelector`. (14) Standard L3/L4 only, does not parse HTTP payloads. (15) Missing permission to query resolver on UDP/TCP 53. (16) Pods may query a node-local cache IP distinct from DNS Pod IPs. (17) Backend addresses/ports/conditions/targets. (18) Compare direct PodIP, ClusterIP, endpoints, and node placement. (19) API/kubelet tunnel differs from client dataplane paths. (20) No, it mainly reports CPU/RAM metrics. (21) When you need source/dest/verdict without capturing payloads, if supported. (22) Widens blast radius and risks exposing sensitive data. (23) Supports tracing paths and evaluating change impact. (24) Yes, opening traffic permissions affects security posture. (25) Layer tests: DNS → endpoints → direct PodIP → ServiceIP → listeners/policies and per-layer metrics.

## Official References

- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — overview of cluster network model and components.
- [Kubernetes: Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Services, DNS, NetworkPolicies, and routing.
- [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, selectors, `port`/`targetPort`, Service dataplane.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend addresses, ports, and conditions.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS names and resolver settings.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod/namespace selection and ingress/egress rules.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — workflow to isolate Service and DNS faults.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/debug containers, required permissions, and tools.
- [CoreDNS Documentation](https://coredns.io/manual/toc/) — DNS configuration and plugins per deployment.
- [CNI Specification](https://www.cni.dev/docs/spec/) — container network integration interface.
- [Cilium Documentation](https://docs.cilium.io/) and [Calico Documentation](https://docs.tigera.io/calico/latest/about/) — examples of specific CNI/dataplane docs; **use only for your cluster's actual plugin**.

## Conclusion

**CNI connects Pods to the network, DNS resolves names, NetworkPolicy defines permitted traffic, and observability tools supply evidence at each hop along the path.** None substitutes for another: a Pod can have an IP while DNS fails; DNS can return the right ClusterIP while the Service lacks Ready endpoints; a policy can be accepted by the API without CNI enforcement; and `kubectl port-forward` succeeding does not prove Pod-to-Service paths work. When incidents occur, inspect **right context → Pod/Node IPs → DNS → Service/EndpointSlice → TCP/HTTP to PodIP and ClusterIP → NetworkPolicy → CNI/dataplane/flow metrics → application**, prioritizing non-invasive observation and modifying production networking only with clear scope, evidence, and rollback plans.
