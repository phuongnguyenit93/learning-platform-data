# Cluster DNS and CoreDNS: Service Discovery, Name Resolution Paths, and Kubernetes Network Security

## 1. Why Is DNS in Kubernetes a Critical Security Component?

In Kubernetes, Pods can be recreated, moved across nodes, or assigned different IP addresses after a rollout or autoscale event. An API should not be forced to store static IPs for each database, queue, or backend Pod. Instead, applications typically connect using the **Service DNS name**:

```text
orders-api.payments.svc.cluster.local
postgres.data.svc.cluster.local
kubernetes.default.svc.cluster.local
```

Here, `cluster.local` is a **common cluster domain example**, not a mandatory value for every Kubernetes cluster. Labels like `payments`, `data`, and Service names are also illustrative. With Kubernetes DNS, a client resolves names into appropriate addresses via **CoreDNS or an equivalent cluster DNS implementation**. After resolution, the **network dataplane and access policies** determine whether a connection to the destination is permitted.

If DNS is misconfigured or manipulated without authorization:

- APIs fail to locate databases or call the wrong service.
- Queries expose namespace names, workloads, sensitive services, or application behavior.
- Applications suffer periodic disconnects due to stale caches or changing EndpointSlices.
- DNS forwarding enters loops, times out, or becomes overloaded.
- A compromised Pod uses DNS for internal reconnaissance, probing sensitive names, or exfiltrating data against policy.
- An `ExternalName`/service discovery change can steer clients to an unintended hostname if the application does not validate TLS identity.

Therefore, in the **SECURITY_NETWORK_SECURITY** module, cluster DNS is an essential layer alongside **network segmentation, firewalls, VPNs, Kubernetes NetworkPolicy, IDS/IPS, mTLS, IAM/RBAC, and traffic monitoring**.

> **Principle:** DNS answers **"which destination can this name map to?"**, not **"who is allowed to access the destination?"**. Never treat the existence of a DNS record or a private address as proof that an application is authenticated or authorized.

### Learning Objectives

After this lesson, you can:

1. Describe Pod DNS resolution, the `kube-dns` Service, and the flow CoreDNS → Kubernetes API/cache → upstream.
2. Explain DNS names for **ClusterIP, headless Service, EndpointSlices, SRV, and ExternalName**.
3. Analyze `/etc/resolv.conf`, search domains, `ndots`, `dnsPolicy`, `dnsConfig`, and `hostNetwork`.
4. Read and understand key plugins in **Corefile**, distinguishing authoritative cluster lookups from DNS forwarding.
5. Mitigate risks from **DNS spoofing, unauthorized service changes, upstream misrouting, DNS tunneling, exfiltration, and denial of service**.
6. Design **NetworkPolicy, RBAC, egress rules, TLS/mTLS, caching, and observability** for DNS paths.
7. Troubleshoot using **low-intrusiveness inspection commands**, test matrices, and evidence-backed playbooks.

## 2. Which Components Make Up Cluster DNS?

| Component | Role | Risk Surface |
|---|---|---|
| **Pod application** | uses resolver to query Service names or external hostnames | altering `dnsPolicy`, app skipping TLS verification, unrestricted egress |
| **Pod `/etc/resolv.conf`** | contains nameservers, search domains, and options per DNS policy | unexpected nameservers/search paths, query amplification |
| **Service `kube-dns`** | Service name commonly used to direct Pods to cluster DNS endpoints | ClusterIP/service routing, unready endpoints |
| **CoreDNS** | DNS server commonly deployed by Kubernetes to answer cluster zones and forward other queries | Corefile, plugins, resource exhaustion, RBAC, upstream |
| **Kubernetes API** | data source for Services, EndpointSlices, Namespaces, and related resources | permissions to alter Service/Endpoints/EndpointSlices, CoreDNS read permissions |
| **kubelet** | configures DNS for Pods based on cluster DNS/domain and Pod DNS policy | misconfigured kubelet/node resolver |
| **CNI/dataplane** | forwards Pod→DNS Service/endpoint traffic | NetworkPolicy/NAT/Service routing differing from expectations |
| **NodeLocal DNSCache** | caches DNS near Pods/nodes when deployed | node-local listener addresses and bypass assumptions |
| **Upstream DNS resolvers** | answers names outside zones managed by CoreDNS | trust, transport, latency, query data leaving the cluster |
| **Client DNS library** | caches and processes responses inside the application | negative/positive TTL caching, search/timeout, runtime differences |

**CoreDNS is not necessarily the only DNS engine.** A cluster may run a different DNS implementation, provider-managed DNS, NodeLocal caching, or a mesh/application resolver; many guides default to the name `kube-dns`, so you must inspect the actual cluster.

### 2.1. Typical Path

```mermaid
flowchart LR
    APP["Pod application<br/>resolver"] -->|"UDP/TCP 53"| SVC["Cluster DNS Service<br/>(typically kube-dns)"]
    SVC -->|"Service routing"| COREDNS["CoreDNS Pods"]
    COREDNS -->|"Kubernetes plugin cache/watch"| API["Kubernetes API<br/>Services + EndpointSlices"]
    COREDNS -->|"Forward non-cluster name"| UP["Approved upstream DNS"]
    APP -->|"After obtaining address"| BACK["Destination Service / Pod"]
```

The diagram separates the **DNS query path** from the **application data path**. Clients do not send entire HTTP requests through CoreDNS. CoreDNS handles name resolution queries; HTTPS/gRPC/DB connections follow separate network routing and security controls.

### 2.2. Who Answers Internal Records?

In common configurations, the **CoreDNS `kubernetes` plugin** holds Service/Pod-related record data by watching Kubernetes resources within its granted permissions. It does not necessarily **call the API server directly for every DNS query**; in-memory caching and watch mechanisms are used to serve queries.

For hostnames outside the zones handled by the `kubernetes` plugin, queries may proceed to the **forward plugin or another resolver** according to Corefile configuration order. Do not assume every DNS query is sent out to the Internet: forwarding depends on zones, the plugin chain, and upstream settings.

## 3. Kubernetes Service DNS: Stable Names, Changeable Addresses

A Service named `orders-api` in the `payments` namespace is typically queried as:

```text
orders-api.payments.svc.cluster.local
```

Typical naming pattern:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

**The actual cluster domain may differ from `cluster.local`.** Inspect the DNS configuration of the cluster and Pod rather than hard-coding assumptions in application libraries if the platform allows choosing the domain.

### 3.1. Short Names Within the Same Namespace

A Pod in the `payments` namespace can call:

```text
http://orders-api:8080
```

A Pod's resolver typically includes a search domain for its current namespace, so `orders-api` can expand to the Service name in the same namespace. However, a Pod in `reporting` calling the same short name might resolve a **different Service** or fail to find it.

**Use appropriate FQDNs for cross-namespace or security-sensitive dependencies**, rather than relying on ambiguous short names.

### 3.2. A Service DNS Answer Is Not a Pod List

For a standard **ClusterIP** Service, DNS returns the Service virtual IP (IPv4 `A`, IPv6 `AAAA` in supporting environments); **kube-proxy, eBPF, or another dataplane** handles forwarding traffic to backend endpoints.

Therefore:

```text
getent hosts orders-api.payments.svc.cluster.local
  -> 10.96.18.42  (example Service VIP)

Client TCP to 10.96.18.42:8080
  -> Service routing selects an eligible backend Pod
```

The example address uses a private range; **this does not mean every cluster uses `10.96.0.0/12`**. DNS is not an L7 load balancer and does not enforce application authorization.

### 3.3. Services Without Ready Endpoints

A Service can continue existing and its DNS name can still resolve to a **ClusterIP**, yet have **no healthy/ready backend endpoints**. Result: DNS lookup succeeds while connection requests fail or time out.

**You must distinguish name resolution failures from failures forwarding traffic to Pods.**

## 4. Headless Services: DNS Returns Endpoints Instead of a Virtual IP

With `clusterIP: None`, a **headless** Service is commonly used to directly discover eligible endpoint IPs. This pattern is common for StatefulSets, databases/replication, and systems needing to know individual members.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger-headless
  namespace: data
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: grpc
      port: 9090
      targetPort: 9090
      protocol: TCP
```

When eligible endpoints exist, querying:

```text
ledger-headless.data.svc.cluster.local
```

can return **multiple A/AAAA records** corresponding to endpoint addresses. The number and exact addresses depend on endpoint states, address families, DNS/cache behavior, and configuration.

### 4.1. Key Differences

| Property | Standard ClusterIP Service | Headless Service |
|---|---|---|
| DNS returns | virtual IP of the Service per address families | eligible endpoint addresses |
| Backend selection | dataplane/service load balancing | client/library typically handles the IP list |
| Impact of Pod IP changes | Service VIP generally remains stable | response addresses may change when endpoints change |
| Used for | most application-to-service calls | StatefulSets or peer discovery needing individual member addresses |
| Network controls | policy on Pods/Service path per dataplane | policy to endpoint/Pod IPs per platform mechanism |

**Headless does not mean "skipping security".** It changes service discovery, while still requiring **NetworkPolicy, authentication, TLS identity validation, and client resilience**. Operators must manage cache/re-resolution intervals since DNS answers can change rapidly.

### 4.2. Readiness and Publish-Not-Ready

CoreDNS/Kubernetes normally relies on ready endpoints to publish DNS data. A Service with `publishNotReadyAddresses: true` can be used for discovery when members are not yet ready (for example, certain bootstrap protocols), but **should not be enabled by default**.

If a client uses an unready Pod's address, connections may fail or send requests to an instance not yet serving safely. You must understand **EndpointSlice conditions** and client logic.

## 5. EndpointSlices, Selectors, and Permissions to Alter Destinations

**EndpointSlice** is a Kubernetes resource representing a group of network endpoints bound to a Service along with related conditions/metadata. In modern environments, CoreDNS and the dataplane can use EndpointSlices to determine addresses for records requiring endpoint data.

Logical flow:

```mermaid
flowchart TD
    S["Service orders-api<br/>selector: app=orders-api"]
    P1["Pod A<br/>app=orders-api, ready"]
    P2["Pod B<br/>app=orders-api, ready"]
    EP["EndpointSlices<br/>addresses + conditions"]
    C["CoreDNS kubernetes plugin"]
    S --> EP
    P1 --> EP
    P2 --> EP
    EP --> C
    C -->|"Service/headless DNS answers"| RES["Client resolver"]
```

**Selector-based Services** and **selectorless Services** may manage endpoints differently. Editing a **Service selector, Pod labels, EndpointSlices, or corresponding management objects** can cause clients to connect to unintended workloads.

### 5.1. Control-Plane Attacks and Risks

For example, an over-privileged principal can:

- Change a Service's `spec.selector` to pick different Pods.
- Create a Pod with the label allowed by the Service; the endpoint controller may add that Pod to the endpoint set.
- Alter EndpointSlices of a selectorless Service or edit related objects if permitted.
- Create a Service with a colliding short name in another namespace, causing short-name clients to hit the wrong target.

**Mitigations:** least-privilege Kubernetes RBAC, admission controls for selectors/labels, GitOps review, workload identity, audit logging, and TLS/mTLS on the application hop. DNS merely reflects cluster-managed state; **DNS data matching the API while a Service selector is tampered with still creates risk**.

## 6. DNS Record Types: A, AAAA, SRV, and Real-World Behavior

| Record | Use Case | Illustrative Example | What to Understand |
|---|---|---|---|
| **A** | IPv4 address | `orders-api.payments.svc.cluster.local` | ClusterIP VIP or endpoint IP depending on Service type |
| **AAAA** | IPv6 address | same hostname in a dual-stack cluster | present only when address-family/service mechanisms align |
| **SRV** | hostname + port discovery for a **named Service port** | `_grpc._tcp.orders-api.payments.svc.cluster.local` | Service must declare a named port/protocol; outcome depends on Service type |
| **CNAME** | alias to another name, typically with ExternalName | `billing-proxy.payments.svc.cluster.local` | does not open a tunnel or verify TLS by itself |
| **PTR** | reverse DNS in supported/configured zones | reverse address lookup | must not be treated as proof of identity |

### 6.1. Why Does SRV Require a Port Name?

If a Service defines:

```yaml
ports:
  - name: grpc
    port: 9090
    targetPort: 9090
    protocol: TCP
```

then a compatible client can query a record of the form:

```text
_grpc._tcp.ledger-headless.data.svc.cluster.local
```

Not every gRPC client automatically uses SRV discovery. Java HTTP/gRPC SDKs often have their own resolver/service discovery behavior. **Having an SRV record does not mean the application will automatically read it.**

### 6.2. Dual-Stack: IPv4 and IPv6

A dual-stack Service can have addresses in both families depending on `ipFamilies`/`ipFamilyPolicy` configuration and cluster capabilities. DNS libraries may prefer IPv4 or IPv6 differently. NetworkPolicy, cloud firewalls, TLS SNI, and routing must be consistent across both paths.

Do not assume "an A query succeeded" guarantees IPv6-only/dual-stack Pods can reach the Service.

## 7. Pod DNS Names: Do Not Rely on Unguaranteed Records

Kubernetes supports several ways to configure hostnames/subdomains for Pods, but **you should not assume DNS names exist for every Pod IP**.

### 7.1. Hostname/Subdomain with a Governing Headless Service

Where applicable, a Pod with `hostname` and `subdomain` backed by a corresponding headless Service in the same namespace can have a name like:

```text
<hostname>.<subdomain>.<namespace>.svc.<cluster-domain>
```

For example, a StatefulSet Pod `ledger-0` governed by headless Service `ledger-headless` in namespace `data`:

```text
ledger-0.ledger-headless.data.svc.cluster.local
```

Whether the record appears also depends on **pod readiness, Service configuration, EndpointSlice conditions, and DNS implementation**. Do not assume a Pod FQDN without a governing service/contract will always exist.

### 7.2. Legacy Pod-IP-Style DNS

The CoreDNS `kubernetes` plugin has `pods`-related options, such as modes generating records based on Pod IPs. **Do not enable unverified modes casually**: certain record generation modes can synthesize aliases for addresses not genuinely owned by Pods in that namespace. Review current plugin policies and only enable features with a clear use case.

**Recommendation:** applications should typically connect via **Service DNS** or managed workload identity rather than self-constructed Pod-IP-style names. When StatefulSet peer identities are needed, use a governing headless Service and verify appropriate TLS identity.

## 8. Namespaces and Short-Name DNS Scope

Namespaces scope Services into distinct name spaces:

```text
orders-api.team-a.svc.cluster.local
orders-api.team-b.svc.cluster.local
```

Two Services sharing the same short name in different namespaces do not necessarily point to the same workload.

### 8.1. A Namespace Is a Naming Scope, Not a Firewall

A Pod in `team-a` can still query DNS for `orders-api.team-b.svc.cluster.local` if the resolver/service serves that lookup. Resolving a name to an IP **does not prove** the Pod is permitted to connect:

- NetworkPolicy/CNI may block the traffic path.
- A service mesh or mTLS server may reject the peer.
- Backend authorization may reject the user/tenant.

Conversely, **"hiding DNS names" is not network isolation**: a client might learn the IP via other means or discover it through metadata if control-plane permissions are overly broad.

### 8.2. Cross-Namespace Confusion Risks

An application running in `dev` calls the short name `payments` and unexpectedly hits a `payments.dev` service instead of `payments.prod`. This can cause data corruption, especially if the application trusts any response matching the same HTTP path.

Use **accurate cross-namespace FQDNs**, TLS hostname verification or workload identity, and **explicit authorization**. When Services share short names across namespaces, CI/tests should detect unintended target changes.

## 9. A Pod's `/etc/resolv.conf`: nameserver, search, ndots

In many Pods using `dnsPolicy: ClusterFirst`, the contents may resemble:

```text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

**This is an example** and does not guarantee every cluster uses the same IP, search suffixes, `ndots`, or resolver. Clusters with custom domains, node-local DNS caches, IPv6, or pod-specific `dnsConfig` can differ.

### 9.1. `nameserver`

The `nameserver` address is where the Pod's resolver sends DNS queries per configuration. In standard Kubernetes, this may be the **ClusterIP of the DNS Service**; when using NodeLocal DNSCache, the address queried by the Pod may be a **node-local listener** depending on deployment mode.

### 9.2. `search`

Search domains enable short-name lookups:

```text
Input: orders-api
Possible expanded names in a payments Pod:
  orders-api.payments.svc.cluster.local
  orders-api.svc.cluster.local
  orders-api.cluster.local
  orders-api
```

Actual ordering and number of attempts depend on the resolver implementation, `ndots`, caching, and policy. The example does not describe every exact packet of every glibc, musl, Go, Java, or Windows container.

### 9.3. `ndots:5` and DNS Overhead

`ndots` is a parameter affecting whether the resolver tries the **literal name** before **names with search suffixes**. When a hostname has fewer dots than the threshold, resolvers typically try search variants first; consequently:

- Applications calling many external hostnames may generate **far more DNS queries** than anticipated.
- DNS latency/negative responses increase when upstreams are degraded.
- Portions of hostname metadata may traverse unintended DNS zones depending on forwarding/search behavior.
- CoreDNS/NodeLocal DNSCache load spikes, especially when applications retry aggressively.

**There is no single globally optimal `ndots` value.** Lowering it to 1 can reduce queries for public FQDNs while altering how applications resolve short names. Measure and test per application client/resolver.

### 9.4. Trailing Dot in FQDNs

In DNS, a trailing dot denotes an **absolute name**:

```text
orders-api.payments.svc.cluster.local.
```

Some resolver tools use it to bypass search expansion. However, **do not blindly append a trailing dot to every HTTPS URL**, as client TLS hostname validation, HTTP `Host`, cookies, or applications may handle trailing-dot hostnames differently. Test both **resolver and application semantics**.

## 10. `dnsPolicy` and `dnsConfig` on Pods

`PodSpec` lets you select how kubelet configures DNS. Commonly supported values include:

| `dnsPolicy` | Intended Use | What to Check |
|---|---|---|
| **ClusterFirst** | uses cluster DNS for cluster names, forwards others per config | common default for non-hostNetwork Pods |
| **Default** | inherits node DNS settings per kubelet/runtime | may fail to resolve Service names like ClusterFirst if the node resolver lacks support |
| **None** | custom DNS settings via `dnsConfig` | must supply valid nameservers/search/options and govern upstream destinations |
| **ClusterFirstWithHostNet** | cluster DNS for Pods using `hostNetwork: true` | evaluate host network exposure and node-level policies |

With `hostNetwork: true`, use `ClusterFirstWithHostNet` when you want designed cluster DNS resolution; otherwise, the Pod may follow unexpected DNS behavior depending on kubelet/runtime.

### 10.1. Bounded Custom DNS Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-client-demo
  namespace: lab
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
      - name: timeout
        value: "2"
      - name: attempts
        value: "2"
  containers:
    - name: app
      image: registry.example.com/lab/dns-client@sha256:<approved-digest>
      command: ["sleep", "3600"]
```

**Illustrative only**: the digest is a placeholder and Pod name/namespace must fit policy; do not apply verbatim. These `ndots:2` or timeout/attempts values **are not universal production recommendations**. They must fit the image's resolver, cluster DNS, and application retry budget.

### 10.2. Risks of `dnsPolicy: None`

A Pod pointing `nameservers` outside the organization can:

- Bypass CoreDNS/cluster monitoring.
- Fail to resolve internal Service names.
- Leak internal service names to external DNS servers.
- Create an unauthorized egress channel if NetworkPolicy/cloud firewalls allow it.

**Use custom DNS only when there is an owner and policy**, backed by admission/IaC review and network egress enforcement. Do not infer from a Kubernetes `PodSpec` alone that an external nameserver will actually be reachable.

## 11. Where Does CoreDNS Run? Service kube-dns, Deployment, and Config Data

In typical clusters, CoreDNS runs in the `kube-system` namespace and is accessed via a Service named `kube-dns`. Deployment/Pod/label names can vary by version and managed provider.

```text
Namespace: kube-system
Service: kube-dns (ClusterIP, UDP/TCP 53)
Deployment: coredns (multiple replicas per configuration)
ConfigMap: coredns (contains Corefile entry in many clusters)
Pod -> DNS Service -> ready CoreDNS endpoint
```

Do not assume production uses these exact names. On an authorized cluster, **inventory via API**, inspecting the actual Service, endpoints, deployment, and ConfigMap names.

### 11.1. Why Is the DNS Service Named `kube-dns` Even When Running CoreDNS?

Many clusters preserve the Service name `kube-dns` so **Pods and other components use a single standard endpoint**, while the backing implementation is CoreDNS. The Service name is for compatibility; it **does not prove the implementation is legacy kube-dns**.

### 11.2. Separating DNS Availability from App Services

If CoreDNS Pods are not ready, the Service has no endpoints, or DNS service routing fails, many workloads may stay running yet **fail to establish new connections by hostname**. This is a **shared dependency with a large blast radius**: never run a single unmonitored non-HA replica when cluster availability requirements demand higher resilience.

### 11.3. DNS Ports and Protocols

Traditional DNS uses **UDP/53 and TCP/53**. TCP can be required when responses do not fit UDP or for other protocol behaviors. Allowing only UDP/53 can cause intermittent resolution failures when answers are large or resolvers fall back to TCP.

**Port 53 does not mean "all DNS"**: DNS over HTTPS (DoH) typically uses HTTPS, and DNS over TLS (DoT) uses another transport and can bypass policies based solely on port 53.

## 12. What Is a Corefile? Plugin Chains Govern Query Processing

CoreDNS is configured via a **Corefile**, defining server blocks, zones, ports, and plugins. An academic example:

```caddyfile
.:53 {
    errors
    health {
        lameduck 5s
    }
    ready
    kubernetes cluster.local in-addr.arpa ip6.arpa {
        fallthrough in-addr.arpa ip6.arpa
        ttl 30
    }
    prometheus :9153
    forward . /etc/resolv.conf {
        max_concurrent 1000
    }
    cache 30
    loop
    reload
    loadbalance
}
```

**This example is not a mandatory configuration** for every Kubernetes version or CoreDNS build and should not be applied without review. Plugin availability, syntax, and defaults depend on CoreDNS version and provider.

### 12.1. Role of Each Plugin

| Plugin/Directive | Typical Role | Security/Operational Notes |
|---|---|---|
| **`kubernetes`** | serves Service/Pod DNS zones from cluster resources | API permissions, zone/sync, service/endpoint integrity |
| **`forward`** | forwards unhandled queries to upstream | upstream trust, timeouts, DNS loops, and metadata leakage |
| **`cache`** | stores positive/negative answers per config | TTL/staleness, cache poisoning, and post-rollout behavior |
| **`errors`** | logs DNS server errors per plugin | prevent log flooding, protect sensitive data |
| **`health`** | exposes endpoint for health checks | check listener/port and allowed sources |
| **`ready`** | reports readiness status per supporting plugins | distinguish Pod ready vs. real upstream dependency |
| **`prometheus`** | exposes metrics | protect metrics endpoint and collector identity |
| **`loop`** | detects certain forwarding loop scenarios | does not guarantee detection of every loop variant |
| **`reload`** | reloads Corefile on supported changes | must monitor reload success/failure |
| **`loadbalance`** | reorders A/AAAA records in responses per plugin logic | not an L7 load balancer or DB failover manager |

### 12.2. Plugin Order and Zones

**Processing order in CoreDNS is not simply the order lines appear in the file.** Plugins follow a chain order defined by the CoreDNS build/runtime. When troubleshooting, consult documentation and effective configuration for your build rather than assuming "a `forward` line written first always executes first".

`kubernetes cluster.local in-addr.arpa ip6.arpa` enables the plugin for those defined zones; `fallthrough` in the example applies to reverse zones and **does not mean every nonexistent name in `cluster.local` gets forwarded to public DNS**.

### 12.3. The `pods` Directive

Some older or cluster-specific Corefile examples include `pods insecure` or `pods verified` inside the `kubernetes` plugin. **Do not enable `pods insecure` just to fix an app using Pod-IP-style names** without understanding record generation; it can synthesize answers without verifying an actual Pod within that mode's constraints.

Prefer **managed Service discovery**, enabling optional Pod records only when the use case, RBAC, and trust model are clear.

## 13. CoreDNS and the Kubernetes API: A Data Source Modifiable via RBAC

CoreDNS needs **read access to relevant Kubernetes objects** to serve service discovery. Read permissions are typically granted via a ServiceAccount and ClusterRole/RoleBinding for the deployment; exact permissions depend on version and plugin features.

### 13.1. Least-Privilege RBAC

Common read scopes to evaluate include:

- `services`.
- `endpointslices.discovery.k8s.io` or `endpoints` depending on version/mode.
- `namespaces`.
- `pods` when required by configuration/plugin features.

**Do not grant `*:*` or write permissions to CoreDNS** just to make DNS work. Align required permissions with the actual Kubernetes/CoreDNS version and managed-provider policy.

### 13.2. Mutation Permission Risks

An attacker does not need to exploit the CoreDNS daemon if they already have permission to:

- Change a Service's `ExternalName` to an attacker-controlled name.
- Modify Pod labels/Service selectors to point to their own workload.
- Create/edit EndpointSlices for a selectorless Service within granted scope.
- Edit the `Corefile` ConfigMap to add an unapproved forward zone or resolver.
- Patch the CoreDNS deployment/Service, swap its image, or alter DNS Service endpoints.

Mitigations are **Kubernetes RBAC, admission policies, GitOps review, image provenance, audit events, and segregation of duties**; CoreDNS cannot independently tell whether an authorized API change violating business intent is malicious.

## 14. Forwarding to Upstream: Where DNS Leaves the Cluster

CoreDNS typically answers Kubernetes zones internally and **forwards other hostnames** to a resolver per `forward` (for example, the node resolver or an approved internal DNS).

```mermaid
flowchart TD
    POD["Application Pod"] --> DNS["CoreDNS"]
    DNS --> LOCAL{"Cluster DNS zone?"}
    LOCAL -->|Yes| K8S["kubernetes plugin / indexed objects"]
    LOCAL -->|No| FOR["forward plugin"]
    FOR --> CORP["Approved corporate/cloud resolver"]
    CORP --> PUB["Authoritative DNS path as needed"]
```

### 14.1. Risks to Analyze

1. **Wrong upstream source:** the organization expects a private resolver, yet CoreDNS uses an unapproved public resolver.
2. **DNS query leakage:** internal service names or metadata-bearing hostnames escape the intended boundary via forwarding/search.
3. **Recursive loop:** upstream points back to cluster DNS, triggering SERVFAIL loops/crashes.
4. **Timeout/latency:** upstream is unreachable from CoreDNS egress, slowing all external lookups.
5. **Untrusted responses:** forged/poisoned answers under the threat model affecting post-resolution connections.
6. **Single upstream dependency:** widespread DNS outage if a single internal upstream/resolver fails.

### 14.2. `/etc/resolv.conf` Inside the CoreDNS Pod

If the Corefile uses `forward . /etc/resolv.conf`, the resolver file **inside the CoreDNS Pod** determines the forwarding target. Depending on the cluster, kubelet sets a specific `dnsPolicy` for CoreDNS to avoid loops. Never randomly edit `dnsPolicy`/Corefile without understanding the upstream path.

The `loop` plugin can detect some simple forwarding loops and cause CoreDNS to refuse to run or crash to prevent worse damage; **never treat removing `loop` as a root-cause fix**. Fix the underlying DNS/upstream loop.

### 14.3. Split-Horizon and Private Zones

An enterprise may want:

```text
*.svc.cluster.local    → CoreDNS kubernetes plugin
*.corp.example.com     → approved internal recursive resolver
other public domains   → approved recursive upstream path
```

These zones and hostnames are illustrative samples. CoreDNS can use **per-zone server blocks/forwarding** or integrate appropriate resolvers to achieve this. When deploying, test **evaluation order, DNS search paths, split horizon, TTL, and failover**, especially when multiple upstreams serve different views.

**Never forward all queries for Kubernetes zones to an external resolver to "fix NXDOMAIN"**; doing so leaks internal names, masks Service configuration errors, and produces unpredictable behavior.

## 15. NodeLocal DNSCache: Boosting Performance While Adding a Control Point

**NodeLocal DNSCache** is a deployment option providing DNS caching close to workloads/nodes, reducing latency, conntrack pressure, and repeated queries hitting the cluster DNS Service. Implementation varies by **kube-proxy/IPVS/iptables/eBPF mode, CNI, and managed provider**.

```mermaid
flowchart LR
    A["Pod A"] --> NL["NodeLocal DNSCache on node"]
    B["Pod B"] --> NL
    NL -->|"Cluster names as configured"| DNS["CoreDNS Service / Pods"]
    NL -->|"External resolution path"| UP["Approved upstream DNS"]
```

### 15.1. What NodeLocal Changes

- Pods may see `nameserver` set to a **node-local IP** instead of ClusterIP; some modes use addresses/services with different intercept behavior.
- Queries may be answered from the **on-node cache**.
- A NetworkPolicy rule saying "allow Pod egress only to CoreDNS Pod labels" may **fail to match** the real DNS path.
- A failure in a node-local cache can affect Pods on that node even while cluster-wide CoreDNS remains healthy.
- Logs/metrics collected centrally at CoreDNS may **miss individual queries** due to node-level cache hits.

### 15.2. NodeLocal Security

Govern the DNS cache daemon's image/privileges, node networking, ConfigMaps, RBAC, upstream destinations, and network policies. A DaemonSet using host networking or allowed to manipulate packet routing has a **large blast radius**; never grant such privileges to ordinary application containers.

### 15.3. Do Not Hardcode Example IPs in Policies

Some documentation illustrates node-local DNS at `169.254.x.x`, but **example addresses must not be hardcoded**. Read the actual cluster and provider configuration; the node-local address may be link-local or from another range.

## 16. DNS Is Not Service Routing, Load Balancing, or Health Checking

API call path:

```text
App resolves orders-api.payments.svc.cluster.local
  ↓
DNS returns Service ClusterIP
  ↓
App opens TCP to ClusterIP:8080
  ↓
Service dataplane routes to a selected endpoint
  ↓
Backend TLS/application authenticates and authorizes
```

Distinct failure modes:

| Symptom | Possible Cause | What Not to Conclude Hastily |
|---|---|---|
| `NXDOMAIN` for a Service name | wrong namespace/name/domain, Service missing, cache/zone config | firewall is blocking backend |
| DNS returns ClusterIP but TCP times out | no endpoints, CNI/NetworkPolicy, upstream app, node path | CoreDNS is returning wrong data |
| DNS returns stale headless endpoint | TTL/client cache/EndpointSlice readiness/drift | always a CoreDNS bug |
| TLS hostname mismatch | client uses name not matching SAN, wrong cert/rogue endpoint | DNS record does not exist |
| HTTP 403 after successful DNS | service received request but authorization denied | DNS or routing is blocked |
| gRPC `UNAVAILABLE` | multiple causes: DNS, connect, TLS, deadline, server unavailable | definitely DNS |

**Analyze in order:** name resolution → address/endpoints → network reachability → TLS identity → application protocol → authorization.

## 17. DNS Metadata Is Insufficient for Workload Identity

CoreDNS can return the right address for a Service, yet **a DNS response does not itself prove the workload at that destination is authorized to receive the data**. This is especially important in multi-tenant, shared clusters, or where Kubernetes RBAC/admission is permissive.

### 17.1. Server Authentication

When a client calls `https://orders-api.payments.svc.cluster.local` over TLS:

- The client must verify an appropriate **certificate chain or trust anchor**.
- Identities in **SAN** must satisfy application policy, not merely "an IP inside the cluster".
- Some service meshes use **URI-based workload identity (such as SPIFFE ID)** with an appropriate verifier.
- The application still enforces **authorization per principal/tenant/action**.

### 17.2. Service DNS and mTLS

```mermaid
sequenceDiagram
    participant A as App client
    participant D as CoreDNS
    participant S as Service routing
    participant B as Backend workload
    A->>D: DNS query: orders-api.payments.svc.cluster.local
    D-->>A: ClusterIP or endpoints
    A->>S: TCP/TLS to service endpoint
    S->>B: Forward traffic
    A->>B: Verify TLS/mTLS identity as designed
    B->>B: Application authorization
```

This is a **conceptual diagram**, not individual TLS/Envoy handshake messages or a mandatory data path. In a service mesh, a proxy may handle TLS and service identity on the application's behalf; policies must be verified along the **actual path**.

### 17.3. DNSSEC Does Not Replace mTLS

**DNSSEC** authenticates the integrity/origin of DNS data within an appropriate DNSSEC trust chain, **not user or workload identity**. Do not assume the CoreDNS `kubernetes` plugin signs/validates all private cluster zones with DNSSEC. For internal Service names, **RBAC/cluster API integrity, network controls, and TLS/mTLS** remain essential.

## 18. Kubernetes NetworkPolicy for Application Pod DNS Egress

When applying **default-deny egress**, Pods can suddenly lose name resolution because UDP/TCP 53 to DNS resolvers is blocked. Conversely, opening `0.0.0.0/0:53` or `::/0:53` for every Pod lets them query **unapproved resolvers** if the dataplane/routes permit.

A policy typically needs to:

1. Identify the **actual DNS endpoint the Pod uses**—ClusterIP, NodeLocal, or a custom resolver.
2. Determine whether the **target assessed by NetworkPolicy/CNI** is before or after Service DNAT/NAT.
3. Allow UDP/TCP 53 **only to approved resolvers** via supported selectors/IPs/policies.
4. Separate **allow DNS egress** from other application flows.
5. Verify the DNS resolver genuinely serving queries and ensure no DoH/DoT bypass paths exist if required by the threat model.

### 18.1. Example NetworkPolicy Allowing One Pod Group to Query CoreDNS

```yaml
# For staging/lab use only; depends on actual labels, CNI, and topology.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-dns-egress
  namespace: payments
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

Here, **`namespaceSelector` and `podSelector` sit inside the same peer entry**, so it selects only Pods labeled `k8s-app=kube-dns` in the `kube-system` namespace. Splitting them into two separate peers widens the rule to **two target sets** instead of their intersection.

**Important:**

- CoreDNS labels are not always `k8s-app=kube-dns`. Inspect actual DNS Pod labels before authoring.
- Paths from apps to a **Service ClusterIP** may undergo address translation before/after enforcement depending on CNI. Pod-selector rules must be tested on the real dataplane.
- With **NodeLocal DNSCache**, the DNS destination may be a **node-local IP/host-network daemon** outside the Pods selected in this example. This policy could break legitimate DNS.
- The policy **allows only DNS** on Egress for selected Pods if no other policy adds allows. For apps to call a DB/IdP, corresponding rules or policies are required.
- Kubernetes NetworkPolicies **additively unite allow rules**; a broad egress rule in another policy can still open unintended paths.

### 18.2. Limitations of Standard NetworkPolicy

Standard NetworkPolicy **cannot directly express** rules like "Pod may query `*.svc.cluster.local` but not other names". It controls L3/L4 connectivity to resolvers rather than inspecting individual DNS questions/answers. Enforcing **FQDN/domain** policies requires a DNS security gateway/proxy, CNI extensions, or equivalent tools with verified enforcement and governance.

### 18.3. DNS Queries Must Not Become Service Authorization

Allowing a Pod to query DNS for `database.prod` does not mean the Pod is permitted to access the database. You still need **ingress NetworkPolicy on the DB, egress policy on the caller, TLS/mTLS identity, database credentials, and per-object authorization**.

## 19. Protecting CoreDNS Pods Themselves and the DNS Service Path

CoreDNS is a **shared network service**; if overloaded or misconfigured, many namespaces can be affected. Hardening must balance security and availability.

### 19.1. Layers to Evaluate

| Layer | Controls | Notes |
|---|---|---|
| Image/supply chain | approved registry/digest, SBOM/CVE scanning, artifact signing if used | managed clusters have their own update mechanisms; do not edit images ad hoc |
| Container runtime | non-root where appropriate, drop capabilities, seccomp, read-only FS if supported | must verify port-53 bind permissions, writable paths, and networking |
| Kubernetes RBAC | read only required API resources | avoid unnecessary write/admin permissions |
| Corefile ConfigMap | GitOps/review/audit; disallow unapproved forwarding or query logging | changing one field can impact every Pod |
| Service/EndpointSlice | protect selectors/metadata, readiness, health checks | do not let namespace users arbitrarily control the DNS Service |
| Network ingress | allow UDP/TCP 53 from required sources; restrict health/metrics/admin ports | cluster DNS must serve broadly per topology; avoid blocking node-local |
| Network egress | API server/approved upstream resolvers and approved dependencies | do not open unrestricted egress unnecessarily |
| Availability | replicas, resource limits, topology spread/anti-affinity, scaling, and PDB per requirements | check provider constraints, HPA, admission |
| Observability | metrics, errors, saturation, cache/forward health | DNS query logs can be sensitive |

### 19.2. Do Not Blindly Apply a Sample NetworkPolicy to CoreDNS

If CoreDNS Pods are also placed under **ingress/egress isolation**, you must permit:

- DNS queries from **Pod/node/network sources** that the DNS Service genuinely serves.
- Connections to the **Kubernetes API server** if plugins need API/watch data.
- DNS forwarding to approved resolvers.
- Health/readiness probes matching the cluster's kubelet/probe mechanism.
- Authorized metrics scraping and management, if applicable.

A policy allowing only UDP/53 on CoreDNS egress while **blocking TCP/443 to the API server** can prevent the `kubernetes` plugin from syncing Service/EndpointSlice state. Conversely, opening all `kube-system` egress can be overly broad. **Inspect the platform's effective routes/policies** rather than guessing by port name.

### 19.3. Protecting Metrics/Admin Endpoints

CoreDNS may expose health/ready/Prometheus listeners **distinct from UDP/TCP 53**. These serve operations/observability and are not public APIs for every tenant. Enforce source restrictions, authentication where supported by the platform, and bounded information/log retention. Never expose metrics endpoints to the Internet for a "quick test".

## 20. ExternalName Services: CNAMEs Can Redirect Connections

An **`ExternalName`** Service declares an alias to another hostname:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: partner-api
  namespace: payments
spec:
  type: ExternalName
  externalName: api.partner.example.com
```

DNS queries for the Service name can return a **CNAME** pointing to `api.partner.example.com`, rather than a ClusterIP/EndpointSlice like regular Services.

### 20.1. Why ExternalName Requires Security Review

- Anyone authorized to modify the Service can change `externalName`, causing clients to resolve a different name.
- Clients may issue requests using the **internal hostname** while the real endpoint belongs to a partner; TLS certificate identity/SNI/HTTP `Host` must fit the application contract.
- `ExternalName` **does not proxy traffic**, does not rewrite HTTP `Host` or TLS SNI, and does not restrict egress.
- Some software treats CNAMEs and redirects differently; verify where the client actually connects.
- If the alias points to an expired/unowned domain, **dangling hostname/domain takeover** risks must be tracked in inventory.

### 20.2. Never Fix TLS Errors by Disabling Verification

Suppose a client opens `https://partner-api.payments.svc.cluster.local`, while the external endpoint presents a cert for `api.partner.example.com`. Depending on client and configuration, **hostname verification may fail** because the peer certificate does not match the hostname expected by the client.

The solution must define the **canonical origin/service identity** and corresponding gateway/TLS model—never enable `insecureSkipVerify` or `verify=False` to ignore a name mismatch.

### 20.3. Service Creation Permissions Can Introduce Cross-Boundary Risk

A namespace user allowed to create `ExternalName` Services might not have permission to edit Production Services, yet they can cause applications in their namespace to contact an unintended external hostname. In multi-tenant environments, assess **RBAC, admission policies, allowed external destinations, and egress enforcement**.

## 21. DNS Spoofing, Poisoning, and Answer Provenance Control

DNS answers can become wrong due to **config drift, upstream compromise, unauthorized record changes, resolver hijacking, cache issues, or attacks**. To evaluate them, identify the answer's source:

1. Service records derived by the `kubernetes` plugin from **Kubernetes API objects**.
2. Records from **headless endpoints** per EndpointSlice state.
3. `ExternalName` records carrying a CNAME declared by the Service author.
4. Public/internal domain records returned by a **forwarded recursive resolver**.
5. Records served from **NodeLocal/CoreDNS/application caches** from earlier lookups.

### 21.1. Defense in Depth

- Lock down permissions to modify **Service selectors, EndpointSlices, Corefile, DNS Service, and forwarders**.
- Manage **upstream resolver trust**, network paths, and DNSSEC validation **where supported and appropriate**.
- Restrict Pods from switching DNS endpoints and egressing to unknown resolvers.
- Use TLS hostname verification/mTLS for sensitive data; never trust a DNS answer as identity.
- Monitor anomalies: sudden record changes, outbound-pointing CNAMEs, NXDOMAIN/SERVFAIL spikes, queries to uncontracted domains.
- Pair alerts and reviews with **change approval** to avoid mistaking every autoscale IP change for an attack.

### 21.2. Cache Poisoning Does Not Mean Every Cache Hit Is Dangerous

Caching is necessary for performance. Risk arises when data is **stale beyond policy, altered outside authorized channels, or resolvers trust improper upstreams**. Cache TTL/negative-cache parameters must balance latency against endpoint-change detection speed; disabling cluster-wide caching is not needed to improve security.

## 22. DNS Tunneling, Exfiltration, and Egress Filtering

A compromised Pod may attempt to use DNS queries as a covert channel by embedding data inside **crafted hostname labels**, or sending high query volumes to an attacker-controlled domain.

This is a **DNS-based exfiltration** threat; do not equate every long or unusual DNS query with exfiltration, as CDNs/telemetry/verification workflows can also produce complex names.

### 22.1. Investigation Indicators

- Unusually high query volume from a Pod/namespace compared to baseline.
- Many **unique, high-length** subdomains under the same registered domain.
- Label entropy/frequency anomalies, high NXDOMAIN/NOERROR counts with low reuse.
- Workloads that normally call only internal services suddenly generating many new public queries.
- DNS queries reaching resolvers outside approved paths or uncontracted DoH/DoT endpoints.
- Correlation with new processes, credential access, HTTP egress, or Kubernetes RBAC events.

**Never rely on a single heuristic to conclude exfiltration.** Check asset owner, release history, application behavior, destination/domain, and actual traffic.

### 22.2. Control Layers

1. **Network egress** permitting DNS only to controlled resolvers where supported by topology.
2. **DNS security gateway** capable of domain logging/policy enforcement if required by the enterprise.
3. **Cloud IAM/resource restrictions** limiting what data a compromised Pod can read.
4. **Runtime monitoring** of process/connect activity.
5. **Outbound HTTPS policy** addressing DoH/DoT to prevent bypassing DNS controls; blocking port 53 alone is insufficient.
6. **Rate limits/quotas** on resolvers/tenants or detection controls if platform-supported without excessive false positives.
7. **DLP/secret protection** at application and storage layers.

### 22.3. DNS Query Privacy

Internal names can disclose **service names, project codes, namespaces, environments, and system existence**. Do not leave full DNS query logging enabled indefinitely in Production without a **clear purpose, authorization, redaction, retention limits, privacy review, and load bounds**.

## 23. DNS Performance: Caching, TTL, and Repeated Queries

Running many Pods, request retries, and autoscaling in Kubernetes can dramatically elevate DNS QPS. CoreDNS must not only function accurately, it must also handle **predictable load**.

### 23.1. Sources of Load

- Applications resolve FQDNs per request instead of reusing connection pools.
- `ndots` and search paths multiply one logical lookup into many queries.
- Client libraries have very short or absent **negative caching**.
- DNS timeouts trigger retries across apps, proxies, and runtimes, **multiplying load**.
- Frequent Pod restarts/rollouts keep caches cold.
- Headless Services churn endpoints often, prompting frequent client re-resolution.
- Slow upstream resolvers cause **concurrency pile-ups** in the `forward` plugin.

### 23.2. Caching Layers

```text
Application/JVM/OS resolver cache
     ↓
NodeLocal DNSCache (if present)
     ↓
CoreDNS cache
     ↓
Upstream recursive resolver cache
     ↓
Authoritative DNS servers
```

**Effective TTL is not simply the origin DNS response TTL.** Each cache layer has its own configuration, negative caching, expiry/retry, and behavior. When Service endpoints shift quickly, a long JVM cache can cling to stale headless addresses even after CoreDNS updates.

### 23.3. Java DNS Caching Specifics

Java maintains its own DNS address caching controlled by Java runtime/security properties and networking libraries in use. A Java service using an HTTP client connection pool also keeps **long-lived socket connections** independent of periodic DNS re-resolution.

When troubleshooting, ask:

- What are the actual JVM/JDK version and DNS cache policy?
- What are the HTTP/gRPC/DB client resolver, connection pooling, TTL, and reconnect behaviors?
- How does the live DNS answer inside the Pod compare to the address the app uses?
- Is it using **headless endpoint IPs** or a **stable ClusterIP**?

**Do not blindly alter global JVM DNS TTL** to "fix DNS", as this can cause QPS spikes or make clients hold stale endpoints longer in certain flows.

### 23.4. Caching and Availability

Caching reduces load but alters how fast new/stale endpoints are discovered. Enabling `serve_stale` or similar features in CoreDNS/upstreams—if used—requires understanding stale-record behavior during upstream outages; it is **not suitable for all security-sensitive workloads**.

## 24. Observability: What to Watch in CoreDNS and Other Resolvers

Combine **CoreDNS metrics, kube-dns Service status, Kubernetes API events, CNI flows, NodeLocal metrics, and application telemetry**.

| Signal Group | Question |
|---|---|
| DNS request rate/QPS | Is load rising due to autoscaling, search paths, or abuse? |
| RCODE distribution: NOERROR/NXDOMAIN/SERVFAIL/REFUSED | Nonexistent names, upstream errors, or policy refusals? |
| Query latency histogram | Is CoreDNS slow locally, or is upstream forwarding slow? |
| Forward plugin health/latency/failures | Which upstream is timing out? |
| Cache hits/misses/evictions | Is caching absorbing load or undersized? |
| CoreDNS Pod restarts/OOM/CPU | Is the server unstable or overloaded? |
| DNS Service endpoints/ready replicas | Does the Service point to ready DNS Pods? |
| Kubernetes API sync/read errors | Can CoreDNS watch Service/EndpointSlice state? |
| NodeLocal cache per-node errors | Local failure on one node or cluster-wide? |
| Application DNS lookup duration/failures | Is real user experience impacted? |
| NetworkPolicy/firewall deny events | Are Pods blocked on UDP/TCP 53 or upstream/API? |
| Control-plane audit | Who edited Corefile, Services, EndpointSlices, or RBAC? |

### 24.1. Metric Names Can Vary Across Versions

The CoreDNS `prometheus` plugin exposes counters/histograms for DNS requests/responses, cache, forward, and errors per plugin/build. **Do not hardcode every dashboard to a metric name seen in an old blog post**: inspect the live metrics endpoint and documentation for your CoreDNS version. Some plugins only emit metrics when enabled.

### 24.2. Caution with Full Query Logging

The `log` plugin helps during investigations but generates **high log volume** carrying sensitive domain metadata. Prefer:

- Aggregate statistics on RCODE, latency, and source/workload where possible.
- Time-bounded query logs **within a fixed window**, with approval and privacy controls.
- Redacting/masking required fields; never embed secrets in DNS labels.
- Alerts tagged with **namespace/Pod identity** correlated via CNI/cluster telemetry rather than NATted source IPs alone.

### 24.3. DNS Availability SLO

An SLO is more than "CoreDNS Deployment has Ready replicas". Require **synthetic lookups from representative workloads/namespaces**, resolver latency, internal/external success rates, egress paths, and application impact. CoreDNS Pods can report Healthy while **upstream DNS fails** or NodeLocal cache breaks on a few nodes.

## 25. Cluster Inspection Commands: Checking Without Modifying Resources

Run only against **authorized clusters/contexts and namespaces**. `get`/`describe` commands read Kubernetes API state and **do not modify objects**; output may contain internal names/IPs/annotations and must be protected per policy.

### 25.1. Identify the DNS Service and CoreDNS Deployment

```bash
# Only on authorized clusters.
kubectl config current-context
kubectl -n kube-system get services
kubectl -n kube-system get deployments
kubectl -n kube-system get pods -o wide

# Commonly named kube-dns/coredns; check existence first.
kubectl -n kube-system get service kube-dns -o wide
kubectl -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns
```

If `kube-dns` does not exist, **do not assume the cluster lacks DNS**. Managed providers or custom setups may use different names or namespaces.

### 25.2. Inspect Corefile and Rollout Status

```bash
# For clusters using a ConfigMap/Deployment named coredns.
kubectl -n kube-system get configmap coredns -o yaml
kubectl -n kube-system describe deployment coredns
kubectl -n kube-system get deployment coredns -o yaml

# Inspect logs within authorized bounds; may contain internal details.
kubectl -n kube-system logs deployment/coredns --tail=150
```

Deployments often have multiple containers/replicas; `kubectl logs deployment/coredns` does not necessarily show **all Pods/nodes**. Single-replica issues require per-Pod/node investigation.

### 25.3. Inspect Application Service and EndpointSlices

```bash
kubectl -n payments get service orders-api -o wide
kubectl -n payments get service orders-api -o yaml
kubectl -n payments get endpointslices \
  -l kubernetes.io/service-name=orders-api
kubectl -n payments get pods -o wide
kubectl -n payments get networkpolicy
```

Cross-check **Service selector, Pod labels, EndpointSlice addresses/ready conditions, and Pod readiness**. Do not stop at `ClusterIP`.

### 25.4. Inspect Pod DNS Policy via the Kubernetes API

```bash
kubectl -n payments get pod <approved-pod-name> -o yaml
```

`<approved-pod-name>` is a placeholder. In `PodSpec`, inspect `dnsPolicy`, `dnsConfig`, `hostNetwork`, containers/sidecars, and deployment labels. Field names should match the Kubernetes API version running on the cluster.

### 25.5. When Resolver Inspection Inside a Running Container Is Needed

```bash
# Only after obtaining authorization to exec into the target workload.
kubectl -n payments exec <approved-pod-name> -c app -- cat /etc/resolv.conf
```

`kubectl exec` **spawns a new process inside the container**, so it is **not purely read-only at runtime** even though `cat` only reads a file. For production forensics or distroless images lacking a shell/`cat`, prefer platform telemetry, `PodSpec`/kubelet configs, and approved debug workflows.

## 26. Using `dig`/`nslookup` to Triage Failures in an Authorized Lab

Examples below use resolver tools **already present in an approved debug/lab Pod**, without adding packages to production application images.

### 26.1. Comparing Short Names and FQDNs

```bash
# From a lab Pod in the payments namespace:
nslookup orders-api
nslookup orders-api.payments.svc.cluster.local
nslookup kubernetes.default.svc.cluster.local

# If dig is available:
dig orders-api.payments.svc.cluster.local. A +time=2 +tries=1
dig orders-api.payments.svc.cluster.local. AAAA +time=2 +tries=1
```

**Do not expect AAAA to always exist**; that depends on Service IP families and cluster IPv6 support. If a short name succeeds while an FQDN fails, examine **search paths, the actual cluster domain, and how the resolver tool processes input**.

### 26.2. Querying a Specific Resolver

```bash
# DNS_SERVER_IP is the verified IP from the Pod's /etc/resolv.conf.
# Do not guess IPs or send queries to out-of-scope third-party DNS.
dig @DNS_SERVER_IP orders-api.payments.svc.cluster.local. A \
  +time=2 +tries=1

# Test TCP if permitted by resolver and policy.
dig @DNS_SERVER_IP orders-api.payments.svc.cluster.local. A \
  +tcp +time=2 +tries=1
```

Here `DNS_SERVER_IP` is a placeholder, not a literal hostname to execute. Target the cluster's actual resolver; compare UDP vs. TCP using evidence to surface firewall/MTU/framing/buffering differences.

### 26.3. Observing SRV Records for a Named Service Port

```bash
dig _grpc._tcp.ledger-headless.data.svc.cluster.local. SRV \
  +time=2 +tries=1
```

Interpret results against the **actual existing Service, named ports, headless/ClusterIP mode, and EndpointSlices**. Do not create Services or alter production merely to test a lookup.

### 26.4. Interpreting RCODEs Correctly

| Outcome | Typical Meaning | Investigation Direction |
|---|---|---|
| **NOERROR + answer** | resolver returned data | inspect record type, address, TTL, actual service/endpoints |
| **NOERROR without the queried record type** | may be NODATA or equivalent behavior | query exact A/AAAA/SRV, check dual-stack and records |
| **NXDOMAIN** | queried name does not exist per resolver/zone at that time | namespace, name, search suffixes, negative cache |
| **SERVFAIL** | server hit a processing/forwarding/validation error | CoreDNS logs, upstream, API sync, loop |
| **REFUSED** | DNS server refused the query per policy/context | DNS ACL, query source, plugin behavior |
| **timeout** | no timely response within test window | network path, UDP/TCP, DNS Pod health, upstream latency |

**Timeout differs from NXDOMAIN; NXDOMAIN differs from TCP connection refused by an application.** Never lump all errors into "DNS is down".

## 27. Layered Troubleshooting: From Pod to DNS and Backend

### 27.1. Ordered Checklist

1. **Identify the failing client Pod/namespace/node**, timestamp, and exact queried hostname.
2. **Inspect `dnsPolicy`/`dnsConfig`**, nameservers/search/`ndots`, and `hostNetwork`/NodeLocal mode.
3. Verify **DNS Service ClusterIP, DNS endpoints, and CoreDNS/NodeLocal readiness**.
4. Verify **UDP/TCP 53 reachability** across CNI/NetworkPolicy/cloud firewalls.
5. Separate **cluster zone** queries from **external forwarded zone** queries.
6. Check the **target name's** Service/EndpointSlices/selectors/readiness.
7. Compare **DNS answers from the resolver** with **the hostname/IP actually used by the application**.
8. Check TLS hostname, SNI, service mesh authorization, and application errors.
9. Review DNS retries/caches/timeouts and recent deployments.
10. Pinpoint the blocker in **DNS, routing, TLS, API authorization, or application availability** before modifying configuration.

### 27.2. Common Root-Cause Table

| Symptom | Likely Causes | How to Check |
|---|---|---|
| All namespaces get SERVFAIL on external names | upstream/forward/CoreDNS egress failure | Corefile, forward health, CNI egress, and upstream status |
| Internal Service NXDOMAIN after rollout | wrong namespace/name/cluster domain, missing Service, cache | Service inventory, FQDN query, TTL |
| Only Pods on one node time out | NodeLocal cache, node DNS route, or CNI issue | compare nodes, daemon, local cache metrics |
| Only one namespace fails | NetworkPolicy, `dnsConfig` override, or name collision | namespace `PodSpec` and policies |
| DNS succeeds, HTTP request fails | endpoint/route/TLS/app or RBAC/AuthZ | curl/gRPC logs, EndpointSlice, auth logs |
| CoreDNS CrashLoop with loop detection | CoreDNS forwarding loops back to itself | `resolv.conf`/upstream, Corefile, kubelet DNS settings |
| Some Java clients stick to stale IPs | JVM DNS cache or connection pool | app runtime config, headless endpoints, restart/reconnect evidence |
| CORS/UI fails after DNS change | HTTP/TLS/Host/Origin mismatch, not just DNS | browser/app/proxy logs |
| Missing SRV while A exists | missing named port or plugin/record conditions | Service ports and target record type |
| UDP works, TCP DNS fails | TCP/53 policy, resolver listen/route mismatch | TCP test + effective firewall |
| External hostname lookups are slow | `ndots`/search expansion, forward/upstream latency | `dig` timing, resolver logs, CoreDNS metrics |
| Metrics look healthy while user DNS fails | NodeLocal, namespace policy, app cache, or alternate path | synthetic tests from exact affected Pod |

### 27.3. Never Fix Outages by Switching Arbitrarily to Public DNS

When CoreDNS stops responding, pointing Pods to a random public resolver can:

- Break internal Service name resolution.
- Leak internal names externally.
- Bypass DNS monitoring/security policies.
- Mask the underlying upstream/NetworkPolicy root cause.

Fixes must restore the **approved cluster DNS chain**, not create ownerless temporary bypasses.

## 28. Multi-Cluster, Hybrid DNS, and Cross-Boundary Service Discovery

An enterprise may run multiple Kubernetes clusters, multiple VPCs/VNets, and on-premises services. A name like `orders-api.payments.svc.cluster.local` **is only meaningful within its deployed DNS scope**, and does not automatically denote the same Service on another cluster.

### 28.1. Common Models

- **Independent cluster domains:** each cluster resolves its own Services; cross-cluster calls traverse an API gateway or ingress/egress gateway.
- **Multi-Cluster Services (MCS):** APIs/implementations supporting cross-cluster service discovery via specific mechanisms and domains, such as `clusterset.local` in compliant MCS deployments.
- **Multi-cluster service mesh:** platform-managed workload identity, DNS capture, service registries, or gateway routing.
- **Private DNS zones/split-horizon:** CoreDNS forwards specific suffixes to corporate or cross-network resolvers.
- **Hybrid DNS:** Pods must resolve both in-cluster Services and on-premises/database hostnames.

### 28.2. Security Risks

1. Two clusters share identical short names while belonging to **different trust domains**.
2. A forwarding zone points to the wrong network or public DNS, leaking internal metadata.
3. Cross-cluster routing lets an unapproved Service reach a sensitive backend.
4. Client TLS validation relies on names that do not match actual backend service identity.
5. NetworkPolicy in **cluster A** does not automatically enforce policies in **cluster B**.
6. Permissions to edit a cluster's DNS ConfigMap are not protected as tightly as permissions to edit cross-cluster routes.

### 28.3. Clear Contract Required for Every Link

| Component | Contract Items to Document |
|---|---|
| Name source | which zone is authoritative, who owns records/services |
| Resolver path | Pod → CoreDNS/NodeLocal → which resolver/upstream/gateway |
| Network | VPN/peering/transit/gateway path, firewalls, and egress |
| Identity | TLS/mTLS server/client identities, trust anchors, and authorization |
| Data classification | whether data/service names are permitted across cluster boundaries |
| Availability | fallback/timeout/cache behavior, dependency impact if one cluster drops |
| Change governance | owner, cross-team approval, logging, and rollback |

**DNS service discovery does not make an inter-cluster connection secure.** Connectivity, identity, and data access still require the same controls as any other trust boundary.

## 29. STRIDE Threat Modeling for Kubernetes DNS

### 29.1. Assets and Trust Boundaries

**Assets:** Kubernetes API Service/EndpointSlice records, CoreDNS Corefile, DNS Service, CoreDNS/NodeLocal images, upstream resolvers, DNS query metadata, workload TLS identities, DNS-related logs, and dependent applications.

**Trust boundaries:**

```mermaid
flowchart LR
    DEV["CI/CD / Operator"]
    API["Kubernetes control plane"]
    POD["Application Pod"]
    DNS["CoreDNS / NodeLocal"]
    UP["Trusted recursive upstream"]
    SVC["Target Service"]
    DEV -->|"RBAC + admission + audit"| API
    API -->|"Service/EndpointSlice state"| DNS
    POD -->|"DNS query"| DNS
    DNS -->|"Approved forward"| UP
    POD -->|"Data path after resolve"| SVC
    SVC -. "AuthN/AuthZ independent of DNS" .-> POD
```

### 29.2. STRIDE Matrix

| Category | Scenario | Risk-Enabling Condition | Controls |
|---|---|---|---|
| **Spoofing** | client connects to spoofed endpoint after DNS lookup | altered upstream/record, app skips hostname verification | resolver trust, TLS/mTLS, service identity |
| **Spoofing** | rogue Pod picked up by Service selector | overly broad Pod/label creation permissions | RBAC, admission, workload attestation |
| **Tampering** | Corefile forward changed to untrusted resolver | unreviewed ConfigMap edits | GitOps, immutable policy, audit, approval |
| **Tampering** | `ExternalName` modified to external domain | unrestricted Service mutation permissions | admission/allowed external domains, ownership |
| **Repudiation** | unknown who edited DNS Service or EndpointSlice | missing API audit/CI identity | cloud/Kubernetes audit logs, request IDs, policy version |
| **Information Disclosure** | internal query names leave cluster | misconfigured upstream/search paths | split DNS, restricted forwarding, privacy-aware logs |
| **Information Disclosure** | DNS tunneling exfiltrates unauthorized data | unrestricted DNS/DoH egress, workload compromise | egress controls, detection, IAM/DLP |
| **Denial of Service** | CoreDNS overloaded by search-path amplification | `ndots`, retries, missing cache/limits | caching, QPS metrics, scaling, retry budgets |
| **Denial of Service** | CoreDNS crash/loop from forwarding | upstream loops back to same resolver | review Corefile/`resolv.conf`, loop detection, fallback design |
| **Denial of Service** | NetworkPolicy blocks UDP/TCP 53 | default deny deployed without DNS allow | dependency inventory, canary, positive DNS tests |
| **Elevation of Privilege** | dev modifies selector to reach sensitive backend | missing resource-mutation controls | RBAC/admission, NetworkPolicy, mTLS/AuthZ |
| **Elevation of Privilege** | trusting a DNS name as user identity | app omits AuthN/AuthZ | workload/user identity, per-object authorization |

### 29.3. Residual Risk

Even when DNS responses are accurate and the resolver is uncompromised, attackers can exploit **applications, credentials, network policies, service meshes, or cloud IAM**. CoreDNS is just one layer in the system. **Do not treat DNS security as a replacement for request and data security.**

## 30. Case Study: Only Some Pods Lose DNS After Default-Deny Rollout

### 30.1. Simulated Context

An operations team deployed:

```text
orders-api namespace payments
  dnsPolicy: ClusterFirst
  NetworkPolicy: default-deny egress
  NetworkPolicy: allow UDP/TCP 53 to Pods labeled k8s-app=kube-dns

Cluster:
  CoreDNS has multiple replicas, kube-dns Service is active
  Some nodes run NodeLocal DNSCache
```

After a canary rollout, Pods on one group of nodes suffer **DNS timeouts**, while other Pods resolve normally. The cluster-wide CoreDNS dashboard shows few errors and the `kube-dns` Service remains Ready.

### 30.2. Hypotheses to Test

1. Failing Pods have `nameserver` pointing to a **node-local IP**, not the DNS Service path allowed by policy.
2. The CNI evaluates egress policy against destination addresses **before/after NAT** differently than assumed.
3. The DNSCache daemon is failing or unready on those specific nodes.
4. Healthy Pods are covered by another allow rule in NetworkPolicy, causing inconsistent behavior.
5. `dnsPolicy`/`dnsConfig` or Pod labels differ across replicas.
6. UDP/53 is permitted along one path while TCP/53 is blocked under certain conditions.
7. Pod DNS resolvers or Java application caches cause differences between new lookups and existing connections.

### 30.3. Evidence-Based Analysis

Perform in **authorized staging/cluster**:

- Compare `PodSpec`, `/etc/resolv.conf`, and effective policies of failing vs. working Pods.
- Cross-check NodeLocal DaemonSet/network mode, CoreDNS endpoints, CNI logs, and node metrics.
- Test a cluster FQDN via UDP/TCP against the **actually configured resolver**.
- Use Service/EndpointSlice state to rule out missing target Services.
- Compare per-node DNS query latency/errors against application request IDs.

### 30.4. Proper Remediation

Adjust the **DNS egress contract** to match the supported active dataplane—for example, permitting the actual path to NodeLocal DNSCache and CoreDNS/upstream as needed; verify host-level policies and CNI behavior. Do not open full egress `0.0.0.0/0` to cure timeouts when exact endpoints can be identified.

After remediation, verify:

1. Cluster-internal names resolve reliably across all node groups.
2. External names forward according to policy, never to unapproved resolvers.
3. TCP/UDP DNS both work when needed.
4. API connections and TLS/auth continue meeting SLOs.
5. Out-of-policy Pods **have no DNS egress bypass** or unauthorized outbound paths.

### 30.5. Takeaway

**A syntactically valid sample NetworkPolicy does not prove compatibility with NodeLocal DNSCache and the actual CNI.** DNS failures can occur on the Pod→node-local path even when central CoreDNS is completely healthy.

## 31. Case Study: ExternalName Redirected and Application Reports TLS Errors

### 31.1. Context

A namespace contains the Service:

```text
partner-api.payments.svc.cluster.local
    CNAME api.partner.example.com
```

Following an unreviewed change, `externalName` was switched to another hostname. Applications begin throwing TLS hostname mismatches and HTTP errors.

### 31.2. Do Not Blame TLS

TLS rejecting the endpoint **may be a working security control**. If an operator "fixes" it with `verify=False`, the application disables server authentication boundaries and can exchange data with an unauthorized destination.

### 31.3. Response Steps

1. Confirm Service spec, last-modifying actor, and Kubernetes audit events.
2. Verify ownership/allowlist status of the `ExternalName`.
3. Query the CNAME through the cluster resolver and inspect cached answers.
4. Cross-check the target against **egress network policies, proxy policies, and expected TLS identity**.
5. Restore the approved Service definition via GitOps/IaC and lock down edit permissions.
6. Check whether secrets/data may have been transmitted externally using authorized logs and telemetry.
7. Add admission/CI rules alerting when Service `ExternalName` targets domains outside policy.

**Do not stop at fixing the CNAME:** determine how an actor was able to change the hostname and whether other routes or secrets were impacted.

## 32. Incident Response Playbook: CoreDNS Outage or DNS Exfiltration

### Phase A — Triage

1. Identify **cluster, namespace, affected Pods/nodes, time window, error pattern, and FQDN**.
2. Distinguish **availability incidents** (timeout/SERVFAIL/loop) from **security incidents** (rogue forwarding, Service mutation, suspected exfiltration); both can occur together.
3. Map the query path: Pod resolver → NodeLocal (if present) → CoreDNS Service/Pods → Kubernetes plugin/upstream.
4. Collect **Corefile/deployment revisions, endpoints, Service/EndpointSlice changes, NodeLocal config, CNI verdicts, and API audit logs**.
5. Inspect application TLS/network/auth logs to determine if **unauthorized destinations were contacted or data was read**.

### Phase B — Containment

- If a ConfigMap/Service/EndpointSlice was altered without authorization, revoke mutation access and restore config under incident authority.
- If an upstream resolver is suspected compromised, redirect DNS forwarding and egress along an **approved fallback path**, avoiding arbitrary public resolvers.
- If DNS tunneling is evidenced, restrict workload/namespace egress, protect secrets/IAM, and preserve investigative logs.
- If CoreDNS is overloaded, throttle retry/query load at appropriate sources and scale/restore service per SLO instead of blindly loop-restarting Pods.
- If a bad network policy broke resolution, perform a narrow rollback/canary sufficient to restore DNS without opening all Production egress.

### Phase C — Recovery

1. Verify **kubernetes plugin sync**, cluster DNS resolution, and upstream forwarding.
2. Test external/internal names from representative namespaces/nodes.
3. Verify HTTP/gRPC/DB endpoints and TLS identity on business flows.
4. Check cache/TTL/JVM client behavior after Service/endpoint changes.
5. Audit NetworkPolicy, RBAC/admission, ConfigMap access, and GitOps drift.
6. Monitor NXDOMAIN/SERVFAIL/timeouts/QPS, NodeLocal errors, and application SLOs post-recovery.

### Phase D — Post-Incident Review

- Document timeline, change owner, impacted workloads, and data scope.
- Add DNS checks to CI/CD/staging, policy test suites, and alerting.
- Tune resource limits, scaling, backoff, and forwarding to real load.
- Set expiry dates on any temporary DNS egress exceptions.
- Run drills covering node DNS cache failures, upstream timeouts, or misconfigured Service selectors.

**Never declare "DNS is healthy" solely because CoreDNS Pods are Ready**: prove real clients resolve names and applications complete tasks.

## 33. Designing Safe CoreDNS and NetworkPolicy Changes

### 33.1. Before Change

- Inventory CoreDNS/NodeLocal versions, Service/EndpointSlice paths, upstreams, zones, Corefile, DNS policies, and owners.
- Map dependencies across **kube-system controllers, admission webhooks, identity services, observability, CI/CD, and business workloads**.
- Measure baseline metrics: QPS, latency, RCODEs, cache hit ratio, CPU/memory, restart counts, and application DNS failures.
- Prepare **rollback artifacts/ConfigMaps** and authorized responders; test the plan in staging.

### 33.2. Controlled Rollout

1. Modify Corefile/NodeLocal settings via **versioned IaC/GitOps or provider-supported mechanisms**.
2. Review zone/plugin order and forwarding targets to avoid loops/accidental external leakage.
3. Validate CoreDNS/plugin config syntax with version-appropriate tools.
4. Update NetworkPolicy/CNI egress according to dependencies.
5. Run a canary if cluster architecture permits; do not push a single global ConfigMap across all environments without rollback capability.
6. Watch rollout/reload health, readiness, errors, cache behavior, and user-facing SLOs.

### 33.3. After Change

- Query Service FQDNs across **multiple namespaces**, headless Services, and external zones.
- Test **UDP and TCP 53**, NodeLocal/cluster DNS paths, and IPv4/IPv6 where enabled.
- Verify TLS/mTLS in applications, not just DNS answers.
- Verify network denies and blocked unauthorized egress.
- Confirm logs/metrics/audits remain intact and do not capture sensitive data beyond policy.

### 33.4. Do Not Modify Managed Provider DNS in Unsupported Ways

Some managed Kubernetes services manage CoreDNS deployments/add-ons via their own control plane. Directly editing a managed Deployment/ConfigMap may be overwritten during upgrades or void support. Use the **official configuration path** of your actual environment, save diffs/audits, and check version compatibility.

## 34. DNS Security Acceptance Test Matrix

| Test Case | Expectation | Evidence |
|---|---|---|
| Same-namespace Pod calls short Service name | resolves intended Service via search path | Pod resolver info + DNS query |
| Cross-namespace Pod uses FQDN | resolves specified Service | answer, namespace, Service spec |
| Query `kubernetes.default.svc` under real domain | succeeds when cluster DNS operates | DNS response and Service |
| ClusterIP Service with Ready backend | DNS returns VIP, app connection succeeds | A/AAAA + CNI + app health |
| ClusterIP Service with zero endpoints | DNS VIP may exist but app connection fails | Service/EndpointSlice/ready checks |
| Headless Service with multiple endpoints | returns eligible addresses | EndpointSlice conditions + DNS A/AAAA |
| Headless Service unready member | answered per readiness/publishNotReady policy | Service settings + records |
| Named port SRV lookup | returns SRV when properly configured | Service ports + `dig` SRV |
| ExternalName pointing to allowed domain | valid CNAME, TLS identity passes | Service spec, DNS/TLS checks |
| ExternalName pointing outside policy | rejected or alerted by admission/review | policy/audit evidence |
| Pod `dnsPolicy: Default` | matches node DNS policy behavior | `PodSpec`/resolver + known names |
| Disallowed Pod `dnsPolicy: None` | caught by admission/review | `PodSpec` + admission log |
| `hostNetwork` Pod using cluster DNS | uses proper DNS policy and clear path | `PodSpec` + resolver test |
| CoreDNS forwarding external zone | queries sent only to approved upstream | Corefile, egress logs, response |
| CoreDNS upstream unreachable | failure observed, fallback follows policy | forward errors + synthetic DNS |
| CoreDNS recursive loop in staging | detected without taking down cluster | isolated lab test + logs |
| DNS `UDP/53` blocked in lab | DNS client fails as expected | NetworkPolicy/CNI verdict |
| DNS `TCP/53` allowed where needed | TCP queries succeed | `dig +tcp` + firewall logs |
| Default-denied application Pod | DNS continues via approved policy | positive app+DNS test |
| App restricted to approved resolvers | unknown resolver denied at network layer | negative egress test |
| NodeLocal cache fails on one node | detected per node, policy fallback/recovery works | NodeLocal metrics + Pod tests |
| CoreDNS deployment has zero ready endpoints | alerts fire and impact is tracked | Service endpoints + SLO |
| Unauthorized CoreDNS ConfigMap edit | detected/denied with rollback mechanism | API audit, GitOps drift |
| Unprivileged RBAC user alters Service selector | Kubernetes API denies | RBAC decision/audit |
| IPv6-only/dual-stack DNS query | records/transport match address families | AAAA, IPv6 route/policy |
| Valid DNS name but wrong TLS identity | client rejects peer | TLS validation logs |
| High DNS NXDOMAIN from search path | detected with optimization plan | RCODE metrics + `ndots` evidence |
| DNS query logs containing sensitive info | proper redaction/retention/access | log access review |
| Exfil-like queries in lab | alert triaged without false conclusions | detection rule + analyst review |
| Java client caching stale endpoints | detected/recovered per cache policy | JVM/client + EndpointSlice records |
| Multi-cluster name resolution | valid only for intended trust domain and path | DNS route + mTLS/service identity |

### 34.1. Auditable Test Record Template

```yaml
# Illustrative test record, not a Kubernetes API object.
test_id: K8S-DNS-011-RESOLUTION-PATH
environment: authorized-staging
source:
  namespace: payments
  workload: orders-api
  node_group: canary
query:
  name: orders-api.payments.svc.cluster.local
  type: A
expected:
  resolver: approved-cluster-dns
  query_succeeds: true
  endpoint_identity_verified_by_tls: true
  unapproved_dns_egress_blocked: true
evidence:
  - pod_dns_policy_snapshot
  - core_dns_service_and_endpoint_snapshot
  - DNS_query_result
  - network_policy_verdict
  - application_tls_and_health_log
result: PENDING
owner: platform-security
```

**Do not misread results:** a valid DNS record does not prove endpoint TLS was verified; verify `endpoint_identity_verified_by_tls` separately at the application/service mesh layer.

## 35. Common Misconceptions

1. **"CoreDNS is a proxy receiving all HTTP traffic."** It handles DNS; application data travels a separate network path.
2. **"Every Kubernetes cluster uses `cluster.local`."** The cluster domain is configurable.
3. **"Pod DNS always returns Pod IPs for a Service."** ClusterIP Services normally return a virtual IP; headless Services return endpoints.
4. **"A Service DNS record existing means backends are ready."** ClusterIP records can exist even with zero ready endpoints.
5. **"Headless Services bypass authorization."** They change service discovery; network/TLS/AuthZ controls remain required.
6. **"Every Pod IP gets a DNS record following the same formula."** Depends on plugins, Services, hostnames, and subdomains.
7. **"DNS namespaces equal network isolation."** DNS namespacing does not block cross-namespace connections.
8. **"Short names always point to the same Service in every namespace."** Search paths change resolved names.
9. **"`/etc/resolv.conf` is identical in every Pod."** `dnsPolicy`, `dnsConfig`, node-local caching, and `hostNetwork` change it.
10. **"`ndots:5` is always optimal."** Search amplification and compatibility must be measured.
11. **"Appending a trailing dot to every HTTPS URL is harmless."** Resolver and TLS/HTTP semantics must be tested.
12. **"`dnsPolicy: None` is safe because the cluster still runs CoreDNS."** Pods can point to external resolvers, bypassing internal DNS zones.
13. **"A Service named `kube-dns` means the cluster still runs legacy kube-dns."** The Service name is often a compatibility layer for CoreDNS.
14. **"CoreDNS queries the Kubernetes API for every lookup."** The plugin watches and caches object state.
15. **"Corefile runs plugins in exact line order."** CoreDNS plugin ordering depends on the compiled build/chain.
16. **"`forward . /etc/resolv.conf` always uses a trusted resolver."** You must inspect the actual underlying file and upstreams.
17. **"Deleting the `loop` plugin fixes recursive DNS loops."** You must fix the forwarding loop root cause.
18. **"NodeLocal DNSCache is just a second CoreDNS so the network path is unchanged."** Addresses, caching, and policy enforcement points can differ.
19. **"Allowing UDP/53 alone is enough."** Some DNS workloads require TCP/53.
20. **"NetworkPolicy allowing DNS by CoreDNS Pod labels works on every CNI."** Service NAT and NodeLocal behavior must be checked.
21. **"Standard NetworkPolicy restricts queried hostnames."** It does not filter DNS QNAME/FQDN by default.
22. **"Getting a DNS answer means the user is authorized to call the service."** AuthN/AuthZ and network policy are still required.
23. **"DNSSEC replaces mTLS inside the cluster."** They protect completely different security properties.
24. **"ExternalName works like a reverse proxy and swaps TLS certificates."** It is a DNS alias/CNAME, not a proxy.
25. **"DNS only uses port 53 so blocking outbound port 53 stops all exfil."** DoH/DoT and other egress channels exist.
26. **"Every NXDOMAIN spike is an attack."** Search paths or SDK changes can also generate heavy NXDOMAIN traffic.
27. **"CoreDNS Pods Ready means DNS always works."** Upstreams, NodeLocal, or CNI paths can fail.
28. **"No query in CoreDNS logs means the Pod did not do DNS."** NodeLocal/app caches and sampling/log settings can hide queries.
29. **"DNS timeout and NXDOMAIN are the same thing."** One is a transport/timing failure; the other is a negative response stating the name does not exist.
30. **"If Service DNS is right and the API fails, CoreDNS must be broken."** Inspect endpoints, routes, TLS, and authorization.
31. **"Kubernetes namespace users cannot affect anyone's DNS."** Permissions to alter Services/EndpointSlices/`ExternalName` can affect clients.
32. **"A cloud network policy automatically blocks custom resolvers in Pods."** Egress paths and platform enforcement must be verified.

## 36. Self-Check Questions and Exercises

**Question 1.** Trace a DNS query from Pod `orders-api` to CoreDNS and a public-hostname query forwarded to upstream. Distinguish DNS traffic from backend data traffic.

**Question 2.** Compare DNS records returned by a **ClusterIP Service** vs. a **headless Service**. How do EndpointSlices/readiness affect each?

**Question 3.** When is an SRV record needed? Why might a Service exposing TCP/9090 still lack an `_grpc._tcp` SRV record?

**Question 4.** How do namespaces affect short-name resolution? Why does that not replace network isolation?

**Question 5.** Analyze `nameserver`, `search`, and `options ndots:5` in a Pod's `/etc/resolv.conf`. Why can external hostnames generate many queries?

**Question 6.** Compare `ClusterFirst`, `Default`, `None`, and `ClusterFirstWithHostNet`. What risks arise if a Pod chooses its own public nameserver?

**Question 7.** What are the roles of the `kubernetes`, `forward`, `cache`, `loop`, `ready`, and `prometheus` CoreDNS plugins?

**Question 8.** A CoreDNS Deployment reports Ready, yet applications fail only when resolving external domains. Analyze potential sources of failure.

**Question 9.** Explain why creating a NetworkPolicy allowing DNS only to Pod label `k8s-app=kube-dns` may fail in a cluster using NodeLocal DNSCache.

**Question 10.** Why cannot Standard Kubernetes NetworkPolicy directly restrict queried names like `*.corp.example.com`?

**Question 11.** An `ExternalName` Service has a CNAME pointing to an external hostname. Which items must be checked regarding TLS SNI, hostname verification, network egress, and IAM?

**Question 12.** What can happen if an actor has permission to modify Service selectors/Pod labels without direct DB access?

**Question 13.** Why does a successful DNS `A` response not prove TCP connectivity and application authorization will succeed?

**Question 14.** When observing a surge in NXDOMAINs, how do you distinguish search-path amplification from DNS tunneling across multiple signals?

**Question 15.** A Java gRPC client keeps hitting an old endpoint after Pods are replaced. Describe how to distinguish JVM caching, connection pooling, CoreDNS caching, and EndpointSlices.

**Question 16.** Distinguish DNSSEC from TLS/mTLS in protecting a Service's identity.

**Question 17.** If a cluster uses multi-cluster services, why must you not assume `cluster.local` means the same thing across every cluster?

**Exercise A — Resolution diagram:** design namespaces `payments` and `data` with a ClusterIP Service, a headless Service, and an external hostname. Draw DNS query/data paths, RBAC, and NetworkPolicy boundaries.

**Exercise B — Corefile review:** analyze a sample Corefile, listing authoritative zones, upstream forwarding, caching/loop/metrics, and items to verify before deploying; do not alter production CoreDNS.

**Exercise C — Pod resolver lab:** launch a debug Pod in an **authorized staging cluster**, compare short names/FQDNs, `ndots`, `dnsPolicy`, A/AAAA/SRV queries, and egress permissions. Record expected vs. actual results.

**Exercise D — NodeLocal migration:** plan deploying NodeLocal DNSCache on a canary node group; determine real resolver addresses, CNI policies, metrics, failover, and negative tests. Do not open all-egress as a workaround.

**Exercise E — Security controls:** design RBAC/admission preventing unauthorized edits to Corefile, `ExternalName`, and Service selectors; pair TLS/mTLS and NetworkPolicy to protect sensitive data APIs.

**Exercise F — Incident simulation:** simulate upstream DNS loss in a lab; capture RCODEs, latency, CoreDNS/NodeLocal errors, and impact on Java clients. Validate retry/timeout budgets and recovery.

**Exercise G — DNS exfil threat model:** build a STRIDE table covering a compromised Pod, DNS gateway, DoH egress, cloud IAM, and DLP. Provide observable indicators and false-positive scenarios without transmitting real sensitive data.

**Exercise H — Migration/test matrix:** author at least 15 checks covering internal Service DNS, headless Services, `ExternalName`, TCP/UDP 53, IPv6, TLS verification, default-deny egress, and audit trails; require **network policy enforcement evidence**, not just ping/lookup.

## 37. Summary

**Cluster DNS in Kubernetes and CoreDNS** underpins service discovery while Pod IPs and workloads churn continuously. **ClusterIP Services** typically resolve to virtual IPs, while **headless Services** return eligible endpoint addresses; SRV/`ExternalName`, EndpointSlices, namespaces, and Pod DNS policies shape how clients find destinations. Understanding **`/etc/resolv.conf`, `ndots`, search paths, Corefile plugins, forwarding, caching, and NodeLocal DNSCache** is essential for both stable operations and recognizing trust boundaries.

On the security side, organizations must protect **Kubernetes RBAC/admission, CoreDNS Corefile, the DNS Service/EndpointSlices, upstream resolvers, egress paths, and logs**, while verifying **effective NetworkPolicy/CNI enforcement**, containing DNS tunneling/exfiltration, and monitoring QPS/RCODE/latency by namespace and node. **DNS never grants access authorization**: TLS/mTLS, firewalls/segmentation, service identity, IAM, and application authorization must still protect post-resolution connections.

A properly evaluated system does not merely return `NOERROR` for a few sample names; it proves **the right names resolve through approved resolvers, true endpoints are verified, applications work, unauthorized paths stay blocked, and incidents can be traced and recovered**. That integrates cluster DNS into multi-layered network defense.

**Further Reading:** Kubernetes documentation (*DNS for Services and Pods*, *Customizing DNS Service*, *Debugging DNS Resolution*, *NetworkPolicy*, *Service*, *EndpointSlice*, *Pod DNS Policy*, *Multi-Cluster Services* where supported); CoreDNS documentation (*Corefile*, *kubernetes*, *forward*, *cache*, *loop*, *health*, *ready*, *prometheus*, *reload*, *loadbalance*, *errors* plugins); Kubernetes NodeLocal DNSCache documentation; RFC 1034/1035 (*Domain Names*); RFC 2308 (*Negative Caching of DNS Queries*); RFC 2782 (*DNS SRV*); RFC 4033–4035 (*DNSSEC*); RFC 8446 (*TLS 1.3*); RFC 9525 (*Service Identity in TLS*); NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-190 (*Application Container Security Guide*); CNI/CoreDNS/Kubernetes documentation for your cluster provider; OWASP guidance on SSRF, service authentication, and logging.
