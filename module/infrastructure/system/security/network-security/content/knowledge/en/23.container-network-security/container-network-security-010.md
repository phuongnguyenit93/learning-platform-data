# DNS Resolution Inside Containers

**DNS resolution inside containers** is the process by which an application running in a container translates a domain name or service name into network addresses or other DNS records to establish connections. In containerized environments, this workflow is not simply "the container uses the host's DNS": **network namespaces, resolver config files, the container runtime, Docker networks, Kubernetes DNS, cloud resolver services, and network policies** all shape where DNS queries go and what answers return.

For example, an application in Kubernetes calls **`orders-api.payments.svc.cluster.local`**. The Pod sends a query to the cluster DNS Service backed by CoreDNS, receives a Service IP, and connects to the backend across networking managed by the CNI and `kube-proxy` (or equivalent dataplane). If DNS returns the right address yet a NetworkPolicy blocks the application port, the connection still fails. If the network reaches the API yet the client skips TLS verification, a valid DNS answer **still does not authenticate the server**.

In the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, understanding DNS underpins **network segmentation, egress control, TLS/mTLS, DNS protection, IDS/IPS monitoring, cloud policy, and secure service access architecture**. This lesson focuses on name resolution mechanics, trust points, security risks, and evidence-based verification.

> **Core principle:** DNS **locates an address for a name**; it does not **authenticate the server**, **grant access privileges**, or ensure packets pass firewalls. A secure system verifies **DNS answers, network paths, TLS/service identity, and application authorization** independently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the resolution chain from **application resolver → `/etc/hosts`, NSS, and `/etc/resolv.conf` → DNS server → IP/records** at the OS level.
2. Distinguish **host DNS**, **Docker runtime** DNS configuration, **Docker embedded DNS**, **Kubernetes CoreDNS**, and cloud VPC/VNet resolvers.
3. Understand network namespace scoping: **`127.0.0.1` inside a container** does not inherently reach the host or a node-local DNS daemon.
4. Explain **Docker Compose service names**, Kubernetes **Service DNS**, **Pod DNS**, headless Services, and why logical names outperform dynamic IPs.
5. Analyze **`dnsPolicy`, `dnsConfig`, search domains, and `ndots`**, including consequences of short-name resolution.
6. Distinguish **ClusterIP, DNS resolution, endpoint discovery, routing, and TCP/UDP connectivity**.
7. Design **NetworkPolicies for DNS egress**, govern external DNS, curb resolver bypass, and understand FQDN filtering limits.
8. Identify defensive risks such as **DNS spoofing/poisoning, search-domain leakage, DNS tunneling, rebinding, and service-discovery tampering**.
9. Triage failures using **`getent`, `nslookup`, `dig`, `resolv.conf`, logs, metrics, and flow logs** in authorized environments.
10. Build positive/negative test matrices, operational policies, observability, and DNS incident runbooks.

## 2. DNS and Network Connectivity Are Two Separate Steps

Suppose a container needs to reach **`https://billing.internal.example.test`**. At minimum, the logical steps are:

1. The application reads the hostname from a URL or verified configuration.
2. The resolver looks up the IP address via `/etc/hosts`, caches, and DNS.
3. The resolver returns **A (IPv4)** or **AAAA (IPv6)** records per request and availability.
4. The client selects an IP and opens a network connection to the service port.
5. Firewalls, NetworkPolicies, and routes must permit the flow.
6. With TLS, the client verifies **certificate and server identity** against the intended service name.
7. The API checks **authentication and authorization** for the requested operation and data.

~~~mermaid
flowchart TD
    APP["Application in container"] --> NAME["Name: billing.internal.example.test"]
    NAME --> RES["Name resolution: hosts/NSS/cache/DNS"]
    RES --> ADDR["A/AAAA or DNS error"]
    ADDR --> NET["Route, CNI, NAT, NetworkPolicy, firewall"]
    NET --> TLS["TLS server identity / mTLS if applicable"]
    TLS --> AUTH["API authentication and authorization"]
    AUTH --> DONE{"Request accepted?"}
    DONE -->|Yes| OK["Execute business logic"]
    DONE -->|No| DENY["Reject and log reason"]
~~~

**Successful DNS lookup does not prove TCP connectivity works.** Conversely, calling an IP directly may connect at L3/L4 while bypassing hostname-based identity checks or breaking TLS/SNI expectations.

### 2.1. Core Concepts

| Concept | Role | Do Not Misunderstand As |
| --- | --- | --- |
| **Resolver** | Library/system component finding domain data for an app | Not necessarily a dedicated DNS server |
| **Stub resolver** | Client-side component forwarding requests to a recursive resolver | Not an authoritative DNS server |
| **Recursive resolver** | Resolves or forwards queries to find answers, often caching | Not trusted by apps as server authentication |
| **Authoritative DNS** | Authoritative source of records for a DNS zone | Does not determine API access rights |
| **A / AAAA** | Maps hostnames to IPv4 / IPv6 addresses | Not a server certificate |
| **CNAME** | Alias pointing one name to another | Does not automatically open access to the target |
| **SRV** | Hints service, protocol, hostname, and port by record structure | Not API authorization |
| **NXDOMAIN** | Queried name does not exist per DNS response | Different from timeout or SERVFAIL |
| **SERVFAIL** | DNS server failed to complete processing | Does not mean the name does not exist |
| **TTL** | Cache lifetime for DNS records per resolver policy | Does not guarantee containers switch endpoints instantly |

### 2.2. Why Calling IPs Directly Can Be Risky

A client configured for **`api.example.test`** expects a valid certificate matching that name. Swapping the URL to a static IP can trigger **TLS hostname mismatch**; if an engineer disables certificate verification "to make it work," server authentication is lost. Fix DNS/endpoints and TLS configuration for the approved identity instead.

## 3. DNS Inside the Linux Application Resolution Stack

Not all applications resolve names identically. Some call **`getaddrinfo()`** via libc; others embed custom runtime resolvers, HTTP clients, caching libraries, or direct DNS sockets.

### 3.1. `/etc/hosts`

**`/etc/hosts`** provides static or runtime/node-managed name-to-address mappings. Example in a simulated container:

~~~text
127.0.0.1       localhost
::1             localhost
10.60.10.11     legacy-api.internal.example.test
~~~

Lookup precedence between **hosts** and DNS depends on **NSS (`nsswitch.conf`)**, resolver libraries, and runtime behavior. Never assume every language runtime follows the exact same order.

**Avoid `/etc/hosts` as dynamic service discovery for workloads that scale or change IPs.** Static entries grow stale and do not follow EndpointSlices or Docker network membership automatically.

### 3.2. `/etc/nsswitch.conf`

On glibc/NSS systems, a configuration such as:

~~~text
hosts: files dns
~~~

generally directs lookup through local files then DNS per NSS rules. Minimal containers built on **musl**, Go runtimes, or custom resolvers may behave differently. **Never deduce full app resolution behavior from a single `nsswitch.conf` line** unless you verify the app uses that resolver path.

### 3.3. `/etc/resolv.conf`

This is the standard Linux resolver config file. Illustrative example:

~~~text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5 timeout:2 attempts:2
~~~

| Field | Meaning |
| --- | --- |
| **`nameserver`** | DNS server IP configured for the stub resolver |
| **`search`** | Suffix list appended to relative names per resolver rules |
| **`options ndots:n`** | Dot threshold deciding whether a name is tried with search suffixes before absolute lookup |
| **`options timeout:n`** | Resolver per-query wait parameter; not the entire app's timeout |
| **`options attempts:n`** | Resolver retry count; total emitted queries can vary |

**`10.96.0.10`** and **`cluster.local`** are common illustrative values, not universal cluster settings. Kubelet, cluster DNS domains, and NodeLocal DNS alter them per cluster.

### 3.4. Where Does `/etc/resolv.conf` Come From?

The container runtime creates, mounts, or populates this file at container startup. In Kubernetes, **kubelet** constructs Pod DNS settings from **`dnsPolicy`/`dnsConfig`** and cluster configuration. The file inside the container is runtime-managed; manual edits inside a Pod **do not persist** across restarts or rollouts.

**Never hand-edit `/etc/resolv.conf` inside a production Pod as a fix.** Change the managed Pod/cluster configuration and verify across Pod recreation.

### 3.5. Network Namespaces and Loopback

A container with its own network namespace has an isolated **loopback** interface. When such a container lists **`nameserver 127.0.0.1`**, it targets loopback **inside that namespace**, not `systemd-resolved` on the node or host.

Meaningful exceptions—such as **`hostNetwork`**, **Docker embedded DNS**, or a resolver sidecar inside the same namespace—must be verified against the exact runtime. Never assume loopback equals host DNS.

## 4. Docker DNS: Default Bridge vs. User-Defined Networks

### 4.1. Which DNS Does a Docker Container Use?

Docker configures container DNS based on the attached network and daemon/host DNS settings, with important differences:

- On the **default bridge network**, containers receive DNS servers selected or derived by Docker from host settings (adjusting for host loopback resolvers).
- On **user-defined Docker networks**, Docker typically exposes **embedded DNS** at **`127.0.0.11`** inside the container's network namespace for container/service name discovery, forwarding external names upstream.
- Docker offers flags like **`--dns`**, **`--dns-search`**, daemon config, and network/service settings to tune resolution.

**`127.0.0.11` is Docker's embedded DNS address in supported modes, not Kubernetes' default DNS nor universal across all container runtimes.**

### 4.2. Why Container Names Sometimes Fail to Resolve

Docker's **default bridge** does not provide the same automatic container-name resolution as **user-defined networks**. Before assuming DNS is broken, verify both containers **share a network supporting service discovery** with properly registered names/aliases.

### 4.3. Docker User-Defined Network Lab Example

~~~bash
# Run only in an authorized Docker lab environment.
# Create a dedicated network to demonstrate service discovery.
docker network create lab-private

# Launch two containers on the lab network using org-approved images.
# Image names below are placeholders, not ready-to-run public images.
docker run -d --name lab-orders --network lab-private approved-orders-image
docker run -d --name lab-client --network lab-private approved-client-image

# Depending on the image, getent or nslookup may be available.
docker exec lab-client getent hosts lab-orders
docker exec lab-client cat /etc/resolv.conf
~~~

Replace **`approved-orders-image`** and **`approved-client-image`** with real images in a governed lab registry; they are not guaranteed public images. **Resolving `lab-orders` does not prove the app port is listening or that the client has business authorization.**

### 4.4. Docker Network Aliases

Containers can receive **network aliases** where supported by Docker. An alias is scoped to that network, not an enterprise-wide DNS record. If multiple containers share one alias, resolution order/load behavior varies by runtime; **do not assume full health-checked, session-sticky load balancing**.

### 4.5. Docker Host Networking

Under **host network mode** on supported systems, a container shares the host's network stack instead of a separate bridge namespace. Loopback, firewall, and DNS behavior differ accordingly. **Never apply bridge-network assumptions verbatim to host-network containers.**

## 5. Docker Compose: Service Names and Network Scope

Docker Compose typically creates a project network and registers service names so containers on the same network resolve one another by logical name.

Lab illustration (not production configuration):

~~~yaml
services:
  web:
    image: approved-web-image
    networks: [backend]
    environment:
      ORDERS_API_URL: http://orders:8080
  orders:
    image: approved-orders-image
    networks: [backend]
    expose:
      - "8080"
networks:
  backend:
    internal: true
~~~

Inside Compose's managed **`backend`** network, service **`web`** resolves **`orders`** via service discovery. Target container IPs may change across recreates or scaling; applications should handle **connection errors, bounded retries, and refreshed lookups**, never hardcoding container IPs.

### 5.1. `expose` vs. Published `ports`

- **`expose`** documents/exposes ports to peers on the Compose network; it is **not a firewall blocking all other paths**.
- **`ports`** publishes a port onto host interfaces per configuration, potentially creating external exposure.
- **`internal: true`** restricts external network connectivity per Docker's driver model, yet **does not guarantee zero egress** if containers attach additional networks or carry host privileges.

### 5.2. `extra_hosts` and `dns` Options

Compose supports **`dns`**, **`dns_search`**, **`dns_opt`**, **`extra_hosts`**, and aliases. **`extra_hosts`** injects static entries into `/etc/hosts`—handy in certain labs or compatibility fixes, yet brittle when IPs change.

Never use ad-hoc DNS overrides to mask **a service placed on the wrong Docker network** or to reach internal domains without explicit TLS and routing policies.

## 6. Kubernetes DNS: Core Components

In Kubernetes, **DNS-based service discovery** is typically handled by a cluster DNS service, most commonly **CoreDNS**. Kubelet configures Pod resolvers to reach cluster DNS, which builds records from Services and endpoints per the cluster/CNI implementation.

~~~mermaid
flowchart LR
    P["Pod: checkout, namespace shop"] -->|"DNS query: orders.payments.svc.cluster.local"| NS["Pod resolv.conf / stub resolver"]
    NS -->|"UDP/TCP 53"| DNS["Cluster DNS Service / NodeLocal DNS if present"]
    DNS -->|"CoreDNS kubernetes plugin"| K["Kubernetes Service/Endpoint data"]
    K --> DNS
    DNS -->|"A/AAAA, NXDOMAIN, or error"| P
    P -->|"Connect to Service IP/endpoint via dataplane"| SVC["Orders Service"]
    SVC --> EP["Ready endpoints / Pods"]
~~~

**DNS returning a Service IP does not carry packets to backend Pods.** Service dataplane routing, CNIs, firewalls, and NetworkPolicies govern post-DNS connectivity, while backends still need TLS/app authorization.

### 6.1. CoreDNS Is Not a Per-Pod Daemon

CoreDNS usually runs as a shared cluster workload/Deployment behind a Service with caching and plugins. Pods query the DNS IP configured by kubelet; **never assume every Pod runs its own CoreDNS container**.

### 6.2. Standard Service Name Structure

With the common cluster domain **`cluster.local`**, a Service named **`orders`** in namespace **`payments`** is commonly addressed as:

~~~text
orders.payments.svc.cluster.local
~~~

This is the **standard Kubernetes naming convention**, though the cluster domain itself is cluster-configurable. Pods in the same namespace can use short name **`orders`**, while cross-namespace callers usually use **`orders.payments`** or the full FQDN.

### 6.3. Kubernetes Service DNS Is Not Arbitrary Container Hostnames

A container's **`name`** field in a Pod spec does not become a cluster-wide DNS record. Kubernetes DNS centers on **Service names**, supported Pod-specific records, and `hostname`/`subdomain` specs. Use **Services** as logical entry points instead of tying clients to ephemeral Pod IPs.

## 7. ClusterIP, Headless Services, and Service Discovery

### 7.1. Regular Service (`ClusterIP`)

A **`ClusterIP`** Service usually receives one virtual cluster IP. DNS returns that **A/AAAA** record, while the dataplane distributes connections to healthy endpoints. **DNS does not normally return individual Pod IPs** for a regular ClusterIP Service.

### 7.2. Headless Service

A Service with **`clusterIP: None`** is a **headless Service**. When eligible endpoints exist, DNS can return individual endpoint/Pod IP records instead of one virtual ClusterIP, subject to readiness and `publishNotReadyAddresses` settings.

Illustrative YAML:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-headless
  namespace: payments
spec:
  clusterIP: None
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

This illustrative Kubernetes resource **creates no NetworkPolicy, authentication, or certificate validation**. Workloads matching **`app: orders`** must already exist and listen on port 8080.

### 7.3. StatefulSets and Stable Identities

Pairing **StatefulSet + headless Service** gives member Pods predictable DNS names under Kubernetes rules, such as:

~~~text
db-0.db-headless.data.svc.cluster.local
db-1.db-headless.data.svc.cluster.local
~~~

Stable logical names **do not mean immutable Pod IPs**; apps must handle endpoint changes, readiness, failovers, and DNS caches.

### 7.4. EndpointSlice and Readiness

Kubernetes tracks Service backends via **EndpointSlice**. Whether a Pod appears in DNS—especially for headless Services—depends on **readiness probes** and `publishNotReadyAddresses`.

**A resolved IP whose backend is unready** still produces connection failures. Never solve this by opening NetworkPolicies; inspect health checks, endpoints, and propagation lag.

### 7.5. SRV Records

Kubernetes DNS can emit **SRV** records for named Service ports under supported conventions. SRV identifies target hosts and ports, yet **grants no access permission**, and most HTTP client libraries ignore SRV in favor of A/AAAA lookups. Confirm client library support before relying on SRV.

## 8. Kubernetes Pod `dnsPolicy` and `dnsConfig`

**`dnsPolicy`** tells kubelet how to configure Pod DNS. Common values include:

| `dnsPolicy` | Primary Behavior | Key Caveat |
| --- | --- | --- |
| **`ClusterFirst`** | Prefers cluster DNS for cluster/Service names, forwards external names | Common default for non-`hostNetwork` Pods |
| **`Default`** | Inherits node DNS configuration per kubelet | Does not guarantee cluster Service DNS works like `ClusterFirst` |
| **`None`** | Ignores cluster/node defaults; uses explicit `dnsConfig` | Must supply valid nameservers, search domains, and options |
| **`ClusterFirstWithHostNet`** | Like `ClusterFirst` for Pods running `hostNetwork: true` | Does not preserve isolated-Pod network namespace assumptions |

A Pod running **`hostNetwork: true`** without `ClusterFirstWithHostNet` may miss cluster DNS resolution. Check both the Pod spec and live resolver config.

### 8.1. `dnsConfig`

Example lab Pod manifest demonstrating **`dnsConfig`**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-check
  namespace: payments
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
  containers:
    - name: client
      image: approved-dns-toolbox-image
      command: ["sleep", "3600"]
~~~

This manifest merely illustrates **`dnsConfig.options`**; substitute an approved toolbox image for the placeholder. **Do not blindly change `ndots` from 5 to 2 across all Pods**: altering it changes short-name lookup behavior and query volume depending on the workload. Measure and test with real names first.

### 8.2. Custom Nameservers Can Break Service Discovery

Setting **`dnsPolicy: None`** and pointing at a public resolver allows Internet lookups while **breaking `*.svc.cluster.local`** because public resolvers know nothing about internal cluster Services.

Conversely, pointing at an internal resolver that refuses external forwarding breaks vendor API lookups. **Choosing nameservers is an architectural decision about trust, privacy, and availability**, not an arbitrary IP setting.

## 9. Search Domains, `ndots`, and Short-Name Lookups

A Pod in namespace **`payments`** typically receives search domains such as:

~~~text
payments.svc.cluster.local
svc.cluster.local
cluster.local
~~~

When an app requests **`orders`**, the resolver tries appending search suffixes. While convenient within the same namespace, short names create **ambiguity** and generate extra DNS lookups.

### 9.1. What Does `ndots:5` Mean?

Depending on the resolver, **`ndots:5`** means any queried name containing **fewer than 5 dots** is first queried with search suffixes appended before attempting the bare name as an absolute FQDN. Names with 5 or more dots are queried as absolute names first.

For example, **`api.partner.example.test`** contains three dots. With that search list and `ndots:5`, a resolver may attempt:

~~~text
api.partner.example.test.payments.svc.cluster.local
api.partner.example.test.svc.cluster.local
api.partner.example.test.cluster.local
api.partner.example.test
~~~

This illustrates common resolver logic, **not a mandatory exact transcript**: exact ordering, parallel A/AAAA lookups, early exits, timeouts, and extra suffixes depend on the resolver implementation.

### 9.2. Trailing-Dot Absolute Names

Under DNS syntax, **`api.partner.example.test.`** with a trailing dot signals an **absolute domain name**, skipping search suffixes in many resolvers. However, **URL parsing and TLS hostname matching** follow their own normalization rules; never append trailing dots to app URLs without verifying client and TLS behavior.

### 9.3. Performance and Information-Leak Risks

- Appending search suffixes multiplies DNS queries and adds latency on misses.
- Misconfigured names generate noisy lookup storms.
- Internal names or host fragments may leak toward upstream resolvers if search/forwarding boundaries are loose.
- Duplicate short Service names across namespaces can route callers to the wrong service.
- Some language runtimes implement custom DNS caches/clients that behave differently from libc `ndots`.

### 9.4. When to Use FQDNs

For **cross-namespace** calls and sensitive dependencies, specify the **explicit Service FQDN** to avoid namespace confusion. For external services, use governed official names and test resolver behavior.

**Never assume a Service FQDN matches a valid TLS certificate automatically.** Clients must verify certificates matching the actual server/service identity; many mTLS architectures rely on **SPIFFE/service IDs** or dedicated certificate SANs.

## 10. Caching, TTL, and Stale DNS Records

**Caching** speeds up DNS lookups while introducing a lag between endpoint changes and clients picking up new addresses.

### 10.1. Multi-Layer Caching

A DNS answer may be cached by:

1. **Application/runtime:** Java, Go, Node.js, or custom HTTP/DNS libraries.
2. **Local resolver/cache** inside the container or node, if installed.
3. **Kubernetes NodeLocal DNSCache**, when deployed.
4. **CoreDNS cache plugin** or cluster DNS cache.
5. **Upstream recursive resolvers** in the VPC/VNet or enterprise DNS.

Never assume that because CoreDNS updated a record, **all applications switch to the new IP instantaneously**. DNS TTLs and runtime connection/DNS behavior can keep clients on older addresses.

### 10.2. Positive and Negative Caching

- **Positive caching:** stores valid A/AAAA/CNAME/SRV answers.
- **Negative caching:** stores NXDOMAIN or certain error states per resolver/cache rules.

Negative caching can prevent clients from resolving a newly created Service right away even though the API object already exists. **Do not assume every lingering NXDOMAIN is a firewall drop**; inspect caches, namespaces, and propagation delays.

### 10.3. Connection Pooling and DNS

An HTTP client using a connection pool reuses existing TCP sockets to an old IP **without re-resolving DNS** on every request. Failover behavior therefore hinges on:

- Runtime DNS TTL/caching.
- Max connection lifetime / idle timeouts.
- Connection reset/timeout handling and bounded retries.
- Endpoint readiness updates.
- A/AAAA selection and multi-IP rotation.

**Lowering DNS TTL alone will not fix an HTTP pool pinning stale TCP connections.**

### 10.4. TTL Is Not a Hard Synchronization Guarantee

Resolvers, language runtimes, and caches handle TTLs differently within implementation limits. Measure against **real workloads** in production-like conditions rather than trusting one `dig` check.

## 11. NodeLocal DNSCache and Cluster DNS High Availability

In Kubernetes, **NodeLocal DNSCache** (when deployed) runs a caching agent on each node close to Pods to cut lookup latency and reduce load on central CoreDNS.

### 11.1. Why Use NodeLocal?

- Eliminates repeated cross-node queries to CoreDNS.
- Reduces `conntrack` pressure under high-volume UDP/Service NAT models.
- Lowers lookup latency and distributes load per node.
- Improves availability for cached entries during central glitches.

**NodeLocal DNSCache is not enabled by default on all clusters.** Exactly how kubelet sets nameservers, local listen IPs, and CoreDNS interactions varies by deployment mode.

### 11.2. NodeLocal Addresses

Many setups use a link-local address such as **`169.254.20.10`**, yet that is **only a common illustrative value**. Always check **live Pod `/etc/resolv.conf`, DNS ConfigMaps/DaemonSets**, and cluster docs before writing firewall rules. Never hardcode a textbook NodeLocal IP into production policies blindly.

### 11.3. Caching Agents Do Not Replace Upstream DNS

NodeLocal caches and forwards; authoritative and recursive upstream servers must still stay healthy. When CoreDNS or upstreams fail, local caches serve only previously cached records and **cannot resolve brand-new names or expired records indefinitely**.

### 11.4. Availability Checks

- CoreDNS replica count, node/zone spread, and readiness.
- DNS Service reachability from Pods across every network zone.
- NodeLocal DNSCache daemon health per node.
- CoreDNS/upstream latency, SERVFAIL, timeout, error rates, and cache hit metrics.
- CPU throttling and capacity on DNS Pods and cache agents.
- Recent CoreDNS ConfigMap or forwarding rollouts.

## 12. External DNS, Split-Horizon, and Private DNS

Pods often need both **Kubernetes Service DNS** and **private cloud/on-prem names**. This bridges cluster DNS, VPC/VNet resolvers, conditional forwarding, and private DNS zones.

### 12.1. Split-Horizon DNS

**Split-horizon DNS** returns different answers or uses different resolution paths for the same name depending on caller network/location. For example:

- Pods inside a VPC resolve **`db.internal.example.test`** to a private endpoint.
- Internet clients cannot resolve it or receive a different public record per design.
- On-premises clients over VPN use hybrid forwarding to reach internal endpoints.

**Never trust split-horizon DNS as a sole access control.** A private IP might still be reachable from another attached network if routes/firewalls allow; enforce API/DB authentication and authorization independently.

### 12.2. Conditional Forwarding

CoreDNS or enterprise resolvers can **forward specific zones** to designated authoritative or recursive resolvers—for example, forwarding **`corp.internal.example.test`** to corporate DNS while public domains resolve via cloud upstreams.

Govern carefully:

- Permissions to modify CoreDNS ConfigMaps or forwarding rules.
- Approved upstream server lists and network paths to them.
- TCP/UDP DNS reachability per protocol needs.
- Timeouts, failover behavior, caching, and loop avoidance.
- Logging, privacy, and confidentiality of internal domain names.

### 12.3. Forwarding Loops

If cluster DNS forwards a zone to DNS Server A, and A forwards that same zone back to cluster DNS, queries can loop or fail. While some DNS software detects loops under certain conditions, **never rely on automatic loop detection to prevent misconfiguration outages**.

### 12.4. Cloud DNS and Managed Private Endpoints

When a container calls a PaaS API via a **private endpoint**, cloud DNS resolves the public-looking hostname to a private IP. Keep the layers clear:

1. **Accurate DNS** locates the private endpoint.
2. **NetworkPolicy/firewalls** decide whether the container can reach that IP/port.
3. **TLS** validates the server's hostname/certificate.
4. **IAM / resource policies** govern which actions and data the workload can touch.

Specifically, **private endpoint resolution never grants access to every object storage bucket or database table**.

## 13. DNS Records, IPv4/IPv6, and Service Routing

### 13.1. A and AAAA

Containers can receive **A** and **AAAA** records when services and networks support dual-stack. Clients choose IPv4 or IPv6 per runtime and address-selection rules (such as Happy Eyeballs). Dual-stack clusters involve both IP families across Services, Pods, and dataplanes.

**Never check only `A` records and declare DNS healthy.** Broken AAAA routes or asymmetric IPv6 firewall policies still cause timeouts or fallback delays.

### 13.2. DNS Does Not Replace the Service Dataplane

In Kubernetes:

- DNS returns the **ClusterIP** or endpoint records per Service type.
- Actual routing/load balancing happens in **`kube-proxy`, eBPF dataplanes, or CNI/cloud components**.
- NetworkPolicies, firewalls, TLS, and app checks apply at their respective layers.

A `kube-proxy`, eBPF, or endpoint sync failure will still break TCP connections **even when `nslookup` returns the right Service IP**.

### 13.3. CNAME and `ExternalName`

A Kubernetes **`ExternalName` Service** acts as a DNS alias redirecting to another name without provisioning ClusterIP proxying.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reporting-external
  namespace: payments
spec:
  type: ExternalName
  externalName: reports.partner.example.test
~~~

**Important warning:** a DNS alias does not move an external endpoint inside your cluster, does not create firewall rules, and does not make the certificate of **`reports.partner.example.test`** match **`reporting-external.payments.svc.cluster.local`**. If a client sends the Service alias in HTTP `Host` or TLS `SNI`, verify **hostname matching** and routing rather than disabling TLS validation to hide mismatches.

### 13.4. DNS SRV Is Not HTTP Load Balancing

Apps written to query SRV records can discover hostnames and ports via DNS. Most HTTP clients, however, expect URLs with hostnames and ports and **do not resolve SRV records automatically**. Choose service discovery mechanisms that your client libraries actually support.

## 14. Kubernetes NetworkPolicy and DNS Egress

Enabling default-deny **egress** on a Pod often blocks DNS queries immediately, causing apps to fail with **name resolution timeouts** even while target Services and databases are healthy.

### 14.1. DNS Often Needs Both UDP and TCP 53

Standard DNS lookups use **UDP 53**, while **TCP 53** is needed for truncated/large responses, retries, zone operations where applicable, or specific resolver modes. **Never hardcode "DNS is UDP-only."**

### 14.2. Example NetworkPolicy Allowing DNS to CoreDNS

The YAML below is a **lab example with explicit assumptions**:

- Protected Pods carry **`app=checkout`** in namespace **`shop`**.
- DNS Pods carry **`k8s-app=kube-dns`** in namespace **`kube-system`**.
- The CNI enforces Kubernetes NetworkPolicy with expected semantics.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-checkout-to-cluster-dns
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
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

**Critical detail:** placing both selectors inside **one `to` item** means **matching Pods AND matching namespace**, not "any Pod or any namespace." Splitting them into two list items switches logic to **OR** and widens egress dangerously.

### 14.3. Verify Before Applying

1. **Actual DNS Pod namespace and labels:** may differ from `k8s-app=kube-dns`.
2. **Cluster DNS Service IP** and dataplane NAT behavior across your CNI.
3. **NodeLocal DNSCache:** queries going to a node agent or link-local IP may miss policies targeting CoreDNS Pods.
4. Existing NetworkPolicies or vendor global policies that union permissions.
5. Whether the active CNI enforces **egress policies** accurately.
6. Whether workloads genuinely require any external resolvers.

**Never copy-paste this manifest and assume DNS is secured or fully restored.** Validate with positive and negative tests.

### 14.4. Built-In NetworkPolicy Is Not an FQDN Firewall

Standard Kubernetes **NetworkPolicy** operates on Pod/namespace selectors, CIDRs, and protocols/ports; it **provides no portable FQDN allowlist across CNIs**. Some CNIs add **FQDN-aware policies**, bringing product-specific caching, TTL tracking, DNS proxies, and bypass edge cases.

**Allowing DNS queries for a domain does not restrict TCP connections strictly to IPs returned for that domain.** Enforce destination egress rules plus TLS/service authentication separately.

## 15. DNS as a Security Boundary

### 15.1. DNS Answers Are Data Inputs, Not Authorization

If a resolver is misconfigured or compromised, a name can resolve to an unapproved IP. Upon connecting, the client must enforce **TLS hostname/service identity**, network policies, and app authorization. Never treat "an IP returned by internal DNS" as strong identity proof.

### 15.2. DNS Edit Privileges Matter Like Firewall Privileges

Anyone permitted to alter:

- **CoreDNS Corefile/ConfigMap** and forwarding rules.
- Kubernetes **Services, EndpointSlices, `ExternalName`**, or discovery records.
- **Namespaces, labels, Service selectors**, or workload endpoints.
- **Docker network aliases** and Compose network settings.
- **Cloud private DNS zones, records, and resolver rules**.

can redirect where applications send sensitive traffic. Treat these as **control-plane privileges** gated by RBAC/IAM, audit logs, peer review, and policy-as-code.

### 15.3. DNS Spoofing and Cache Poisoning

**DNS spoofing** or **cache poisoning** feeds applications false answers. Defenses include:

- Using **approved resolvers** over protected network paths.
- Locking down admin rights over DNS servers, zones, and caches.
- Restricting who can modify cluster Services and EndpointSlices.
- Enabling **DNSSEC validation where appropriate for supported zones**, understanding actual trust chains.
- Enforcing **TLS server identity/certificates** or service identities after lookup.
- Monitoring anomalous responses, record changes, and resolver modifications.

**DNSSEC does not authorize API calls or prove an endpoint is safe.** For internal Kubernetes Service names, **do not assume DNSSEC validation exists** simply because public DNS uses DNSSEC.

### 15.4. DNS Rebinding and App-Initiated URL Fetches

Applications fetching caller-supplied URLs resolve external hostnames before connecting. If returned records change over time or point to internal ranges, flawed logic can route requests to unintended internal targets—a classic **SSRF / DNS rebinding** pattern.

Architectural defenses:

1. Restrict arbitrary caller-supplied URL fetching.
2. Enforce governed destination allowlists aligned with business needs.
3. Validate **both resolved IPs and final connected IPs** across IPv4/IPv6 and redirects inside the client or egress proxy.
4. Block network paths to metadata, admin, and internal control endpoints.
5. Never skip TLS hostname verification across redirects or dynamic targets.

These are **defensive design principles**—do not craft exploits or probe real metadata endpoints during exercises.

## 16. DNS Tunneling and Sensitive Data in Queries

DNS can become a covert channel when workloads freely query arbitrary names via resolvers. Conceptually, **DNS tunneling** encodes data inside query names/responses along a channel intended solely for name resolution.

### 16.1. Why Containers Often Leave Gaps Here

- Outbound **TCP/443** is locked down while **UDP/TCP 53** egress remains broad.
- DNS forwards out to external upstreams without zone filtering.
- Network flow logs show traffic to the local resolver without recording **query names**.
- DNS logging is disabled or misses alternate resolvers, DoH, or direct IPs.
- A compromised container probes DNS among available outbound paths.

### 16.2. Signals Worth Investigating

| Indicator | Possible Meaning | Caveat |
| --- | --- | --- |
| Long, high-entropy random subdomains | Unusual dynamic naming | Legitimate CDNs/telemetry can also look random |
| Sharp spike in NXDOMAIN | Missing records or misconfiguration | Does not prove tunneling alone |
| Sudden spike in queries per Pod | Retry loops, resolver faults, or abuse | Rule out `ndots`/search expansion first |
| Queries straight to unapproved resolvers | DNS bypass or misconfiguration | Check routing and egress policy |
| Query names carrying sensitive data | Accidental/deliberate leakage via DNS | Apply log redaction and retention rules |
| DoH/DoT flows to unlisted endpoints | Bypassing centralized DNS inspection | Inspect egress and app config |

**Never conclude tunneling solely from "long subdomains."** Correlate workload behavior, recent releases, DNS baselines, and network flows first.

### 16.3. Defenses

- Designate **approved resolvers** per trust zone.
- Restrict **DNS egress** strictly to CoreDNS or governed resolvers.
- Restrict direct Internet egress and unapproved DoH/DoT destinations where appropriate.
- Enable scoped **DNS query/response telemetry** respecting privacy policies.
- Use detections combining baselines, query rates, and trusted threat intel.
- Correlate DNS telemetry with EDR, container runtime, process identity, and app logs.

DoH/DoT can be valid privacy controls in enterprise architectures. **Do not automatically flag all DoH/DoT as malicious**; publish explicit policies naming approved encrypted resolvers.

## 17. DNS over HTTPS, DNS over TLS, and Bypass

**DNS over HTTPS (DoH)** tunnels queries inside HTTPS; **DNS over TLS (DoT)** wraps them in TLS. If an application embeds a DoH client/SDK, lookups **bypass UDP 53 and CoreDNS**, even while `/etc/resolv.conf` points to cluster DNS.

### 17.1. Defensive Impact

| Component | Traditional DNS | App-Chosen DoH / DoT |
| --- | --- | --- |
| `/etc/resolv.conf` | Honored by standard OS resolvers | May be ignored by app SDK |
| NetworkPolicy for UDP/TCP 53 | Governs port-53 lookups | Misses DoH on HTTPS or DoT on port 853 |
| CoreDNS query logs | Captures queries sent to CoreDNS | Blind to direct external resolvers |
| Egress firewall / proxy | Restricts DNS server endpoints | Requires policy covering encrypted resolvers and HTTPS egress |
| TLS certificate validation | Does not replace DNS integrity | Validates DoH/DoT server identity; still not app auth |

### 17.2. Do Not "Block All TCP 443" to Stop DNS Bypass

TCP/443 carries countless legitimate APIs, package registries, and cloud endpoints. Effective governance combines **destination allowlists, egress proxies, managed resolvers, workload policies, and app-level controls**. Blocking all 443 breaks production without stopping every alternate path.

## 18. Container Images, Runtimes, and DNS Privileges

A Dockerfile alone never fixes the final `/etc/resolv.conf`, since the runtime/orchestrator injects resolver config at launch.

### 18.1. Minimal / Distroless Images

**Distroless** or stripped images often lack **`sh`, `nslookup`, `dig`, `getent`, `ping`, and `curl`**. Failing to exec `nslookup` does not prove DNS is broken.

For safe diagnostics:

- Use platform-level control-plane observability where authorized.
- Attach an **ephemeral debug container** or approved security-compliant toolbox.
- Compare using a **lab** workload sharing the same namespace and network policies.
- Inspect resolver outcomes via app logs or synthetic health checks.

**Never install debug packages into running production containers**, especially if it widens networking, privileges, or secret exposure.

### 18.2. Runtime Privileges Affecting DNS

Over-privileged containers (`hostNetwork`, `CAP_NET_ADMIN`, `privileged`) can alter networking or evade CNI assumptions. **Never grant elevated privileges just to "work around DNS"** when the real issue sits in `dnsPolicy`, Services, or NetworkPolicies.

### 18.3. Governing Image Sources and Resolver Config

Because SDKs can bypass OS DNS settings, govern:

- Runtime and client library DNS options.
- **`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`** variables and proxy hostnames.
- Base images, runtime updates, and resolver patches.
- Workload identities and RBAC on DNS ConfigMaps/Services.
- Whether containers can reach host networks or unapproved resolvers directly.

**A container can have a clean `/etc/resolv.conf` while its application still uses an external resolver** via embedded libraries or DoH.

## 19. Distinguishing DNS Outages from Network, TLS, or App Failures

An app logging **"connection failed"** is not necessarily a DNS problem. Separate the layers carefully:

| Symptom | Likely Failing Layer | First Checks |
| --- | --- | --- |
| **`getaddrinfo: Name or service not known`** | Hostname, search domains, NXDOMAIN, hosts/NSS | FQDN, namespace, DNS answer, app config |
| **`Temporary failure in name resolution`** | DNS timeout/SERVFAIL or transient resolver error | Nameserver, CoreDNS/upstream health, egress firewall |
| **`nslookup` returns `NXDOMAIN`** | Name absent on queried DNS or wrong search suffix | Service name, namespace, zone, authoritative data |
| **`nslookup` returns `SERVFAIL`** | Resolver failed completing lookup | CoreDNS forwarding/config, upstream health |
| **`nslookup` times out** | Unreachable DNS server or blocked packets | DNS IP, UDP/TCP 53, routes, NetworkPolicy, CNI |
| **A/AAAA returned yet TCP times out** | DNS succeeded; network/service connectivity issue | Service/Endpoints, NetworkPolicy, routes, firewalls, listener |
| **TCP connects yet TLS fails** | Certificate, SNI, trust chain, hostname | TLS verification, target endpoint, cert inventory |
| **HTTPS returns 401/403** | API authentication or authorization | Access tokens, scopes, audience, object policy |
| **Only one Pod fails** | Pod DNS override, node CNI/cache, image/runtime | Pod spec, node placement, `/etc/resolv.conf` |
| **Only one namespace fails** | Short names, search domains, NetworkPolicy, namespace objects | FQDN usage, policy selectors, namespace labels |
| **Only external DNS fails** | CoreDNS forwarding, upstream resolver, or private zone | Compare internal Service query vs. external FQDN |
| **Only newly created Service fails** | Negative cache, unready resources, EndpointSlice lag | Query FQDN, Service readiness, TTL/cache |
| **Only IPv6 fails** | AAAA records, IPv6 routing/policy/listeners | Check A vs. AAAA and test each IP family |

### 19.1. Do Not Blame DNS for Every Failure

If CoreDNS returns **`10.60.20.80`** for **`orders.payments.svc.cluster.local`**, DNS succeeded. If the caller then hits **Connection refused**, inspect **Service `port`, `targetPort`, Pod listeners, readiness, and policies**—do not edit DNS simply because the URL contains a hostname.

### 19.2. Do Not Blame NetworkPolicy for Everything

If a Pod cannot resolve a Service because **the Service was never created**, opening UDP/53 wider creates no DNS record. Conversely, when CoreDNS and the Service are healthy yet an **egress-isolated** Pod times out on DNS, NetworkPolicy is blocking the lookup.

### 19.3. Per-Node and Per-Zone Failures

Workloads on one node may resolve fine while another node fails due to **NodeLocal DNSCache, routing, CNI state, kubelet DNS settings, packet drops, or node pressure**. Always record **node name, zone, namespace, and time window** before comparing.

## 20. Step-by-Step Kubernetes DNS Diagnostic Workflow

Follow this workflow strictly in clusters where you have **authorized read/test permissions**. Substitute real namespaces, Pods, images, and cluster domains. Some steps require appropriate **RBAC** or container utilities.

### Step 1 — Record Exact Name, Source, and Timestamp

Capture:

~~~text
Application:      checkout
Pod namespace:    shop
Pod:              checkout-abc123
Node:             node-lab-02
Requested name:   orders.payments.svc.cluster.local
Requested port:   8080
First observed:   2026-11-28T19:30:00+07:00
Error type:       DNS timeout / NXDOMAIN / SERVFAIL / connect timeout
Scope:            Only authorized training environment
~~~

Preserve the **exact requested name**. If the app called short name **`orders`**, record **`orders`** rather than rewriting it into an FQDN in notes.

### Step 2 — Inspect Resolver Config Inside the Pod

~~~bash
# Run only in authorized clusters; requires cat inside the container.
kubectl -n shop exec checkout-abc123 -- cat /etc/resolv.conf

# Inspect Pod spec including dnsPolicy, dnsConfig, hostNetwork, and nodeName.
kubectl -n shop get pod checkout-abc123 -o yaml
~~~

For multi-container Pods, target the right container; **resolver files and network namespaces are normally Pod-shared**, though apps may still embed independent resolvers.

### Step 3 — Check Target Service and Endpoints

~~~bash
# Read-only check of Service and EndpointSlices in namespace payments.
kubectl -n payments get service orders -o wide
kubectl -n payments get endpointslice -l kubernetes.io/service-name=orders
~~~

Verify:

- Does the Service exist with the **exact name and namespace**?
- Is it **ClusterIP** or **headless**?
- Are ClusterIP, `ports`/`targetPorts`, and endpoint entries valid?
- Are backend Pods ready and endpoints current?

**Never alter selectors or Services before confirming the fault**, as other consumers may break.

### Step 4 — Query Both Short Name and FQDN Inside the Lab Pod

If approved tools are present:

~~~bash
# Run inside a lab container or approved debug container.
getent hosts orders
getent hosts orders.payments.svc.cluster.local

# nslookup syntax may vary between BusyBox and BIND.
nslookup orders.payments.svc.cluster.local
~~~

**`getent`** uses the system name-service stack (including `/etc/hosts` and NSS), whereas **`nslookup`/`dig`** generally query DNS directly. Their outputs can diverge when **`/etc/hosts`, local caches, or runtime libraries** differ.

### Step 5 — Verify Cluster DNS Health

Depending on cluster setup, inspect DNS Pods and Services under real names:

~~~bash
# Common labels/names; verify in your cluster first.
kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
kubectl -n kube-system get service kube-dns
~~~

Not every distribution uses Service **`kube-dns`** or label **`k8s-app=kube-dns`**; CoreDNS may be named differently. Empty output **does not mean cluster DNS is absent**.

### Step 6 — Separate Cluster DNS from Upstream

Test two query categories in the lab:

1. **Internal Service**, e.g., `orders.payments.svc.cluster.local`.
2. **External or private domain**, e.g., `api.partner.example.test`.

If internal Services resolve while external domains fail, check **CoreDNS forwarding/upstream, routes, and hybrid resolvers**. If both fail, inspect **Pod-to-resolver reachability, DNS Service/NodeLocal health, and DNS egress**.

### Step 7 — Inspect NetworkPolicies and CNI Enforcement

~~~bash
# Read-only: inspect declared NetworkPolicies in namespace shop.
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy
~~~

Verify **`podSelector`, `policyTypes`, egress rules, real DNS endpoints, namespace selectors**, and CNI support. Since NetworkPolicies **union allow rules**, never read just one policy and assume it overrides others.

Vendor global policies or cloud firewalls may impose extra constraints; verify against live behavior.

### Step 8 — Separate DNS from TCP Connectivity

Once DNS resolves reliably, verify the backend is **listening and reachable** on the allowed port using controlled probes. Correlate app logs, Service endpoints, flow logs, and policy verdicts. If TCP connects yet HTTPS fails, inspect **TLS certificates/SNI** instead of opening firewalls.

### Step 9 — Correlate Recent Changes

Review recent edits to:

- Pod deployments, base images, runtime resolvers, or `dnsPolicy`.
- CoreDNS ConfigMaps/Deployments or NodeLocal DNSCache.
- NetworkPolicies, CNIs, cloud firewalls, or routes.
- Namespaces, Service names, labels, or EndpointSlices.
- Cloud private DNS forwarding or VPN/hybrid resolvers.
- Node upgrades, autoscaling, or cluster domain changes.

### Step 10 — Remediate Narrowly and Re-Verify

Fix the **exact root cause**; never inject public resolvers or wipe all NetworkPolicies in production. Afterward, run both a **negative test** (unauthorized Pod still blocked from restricted endpoints) and a **positive test** (authorized app resolves and connects cleanly).

## 21. Docker and Compose: Checking Service Names

Docker and Compose workflows have specific troubleshooting steps.

### 21.1. Inspecting Networks and DNS

~~~bash
# Inspect only authorized lab containers and networks.
docker inspect lab-client
docker network inspect lab-private
docker exec lab-client cat /etc/resolv.conf
~~~

Check:

- Is the container attached to the right **user-defined network**?
- Are network aliases and container names valid and within the same scope?
- Does `/etc/resolv.conf` point to **`127.0.0.11`** or the expected runtime nameserver?
- Are `dns` overrides, `extra_hosts`, proxy env vars, or custom app resolvers present?
- Are external DNS queries blocked by host firewalls, VPNs, or cloud rules?

### 21.2. Compose Service Recreation

If **`orders`** is recreated with a new IP, an app holding a cached IP or pooled TCP socket may fail even while **`nslookup orders`** already returns the new IP. Inspect **DNS caching and connection pools** rather than hardcoding the new IP in Compose.

### 21.3. Cross-Project Name Collisions

Two Compose projects normally use distinct default networks. **Matching service names across projects cannot automatically resolve or call each other** without an explicitly shared, governed network. Joining them widens trust boundaries and requires clear policy justification.

## 22. Logging, Metrics, and DNS Observability

A DNS path can span **app → Pod/node → cluster DNS → cloud/on-prem upstream DNS**. Diagnosing failures requires visibility across layers, not solely container stdout.

| Telemetry Source | Available Signals | Limitations |
| --- | --- | --- |
| Application logs | Queried names, `getaddrinfo` errors, timeouts, connect failures | Often omits resolver IP or cache state |
| CoreDNS queries / metrics | RCODEs, latency, cache hits/misses, forward errors (when enabled) | Misses DoH or custom resolvers bypassing CoreDNS |
| NodeLocal DNSCache logs/metrics | Per-node cache, errors, upstream drops | Available only if deployed and scraped |
| Network flow / CNI policy logs | Source/destination IPs, port 53, allow/deny, byte counts | Usually omits DNS query names and payloads |
| Cloud DNS resolver logs | Queries handled by managed cloud resolvers | Misses external resolvers / DoH |
| Cloud control-plane audit | Edits to DNS zones, firewalls, subnets, routes | Does not verify live query/connection behavior |
| Kubernetes audit | Edits to Services, EndpointSlices, ConfigMaps, NetworkPolicies | Subject to audit policy and retention |
| IDS/IPS / EDR telemetry | DNS anomalies or container process actions | Coverage varies by placement and encryption |

### 22.1. Valuable Metrics

- **DNS query rate by Pod/namespace/node** where reliable source identity exists.
- **NXDOMAIN/SERVFAIL** and error/timeout rates by zone and upstream.
- Query latency (**p50/p95/p99**) and cache hit ratio.
- CoreDNS replica readiness, CPU/memory usage, restarts, and throttling.
- NodeLocal DNSCache health per node.
- Queries hitting **unapproved external resolvers**.
- DNS egress denials across NetworkPolicy, CNI, and firewalls.
- Unusual spikes in new endpoints/Services or zone changes.
- Correlation between DNS latency spikes and TLS/API errors.

### 22.2. Metrics Alone Do Not Prove Root Cause

A spike in NXDOMAIN can stem from **`ndots`/search expansion, an uncreated Service, expired caches, or normal app quirks**. Never declare a "DNS attack" before checking source workloads and recent changes.

### 22.3. Simulated Log: Blocked DNS Egress

~~~json
{
  "timestamp": "2026-11-28T19:45:00+07:00",
  "dataset": "synthetic-training-event",
  "namespace": "shop",
  "pod": "checkout-abc123",
  "node": "node-lab-02",
  "dns_query_name": "orders.payments.svc.cluster.local",
  "dns_query_type": "A",
  "resolver_destination": "10.96.0.10",
  "protocol": "UDP",
  "destination_port": 53,
  "network_policy_decision": "deny",
  "dns_answer_received": false,
  "error_category": "dns-timeout",
  "policy_version": "lab-default-deny-egress-03",
  "note": "Dia chi va tai nguyen deu la du lieu gia lap"
}
~~~

This log records a **network deny on UDP/53**, not CoreDNS returning NXDOMAIN. Always separate **query blocked in transit** from **DNS server answering that a name does not exist**.

### 22.4. Simulated Log: DNS Succeeded Yet Connection Was Denied

~~~json
{
  "timestamp": "2026-11-28T19:46:00+07:00",
  "dataset": "synthetic-training-event",
  "namespace": "shop",
  "pod": "checkout-abc123",
  "requested_service": "orders.payments.svc.cluster.local",
  "dns_result": "10.60.20.80",
  "dns_status": "NOERROR",
  "application_destination_port": 8080,
  "service_network_policy": "deny",
  "application_connection": "timeout",
  "diagnosis": "dns-success-but-network-policy-blocked",
  "request_sent_to_backend": false
}
~~~

Here **DNS succeeded**, while the subsequent connection to the application port was blocked. Systems should never tag this broadly as **`dns-failure`**.

### 22.5. Minimizing Sensitive Data

DNS query names can leak **internal hostnames, device IDs, tenants, usernames, or business metadata** if encoded in hostnames. Enforce log RBAC, retention limits, and redaction, and keep tokens, keys, or payloads out of logs. Full query logging on large clusters raises cost and privacy exposure—scope logging thoughtfully.

## 23. Vendor-Neutral DNS and Service Discovery Policy Model

The YAML below represents a **security/operations intent model**; it is not runnable configuration for Kubernetes CoreDNS, Docker daemon, CNI policies, cloud DNS, or firewalls:

~~~yaml
containerDnsSecurityPolicy:
  name: controlled-container-dns
  environment: isolated-training
  ownership:
    networkTeam: cloud-platform
    dnsTeam: infrastructure-dns
    workloadOwner: application-team
  trustedResolution:
    clusterDomain: configured-per-cluster
    kubernetesResolver: managed-cluster-dns
    nodeLocalDns: use-only-when-provisioned-and-verified
    dockerEmbeddedDns: use-for-supported-user-defined-networks
    allowedUpstreamResolvers: approved-cloud-or-enterprise
    privateZones: approved-conditional-forwarding
  workloadDnsConfiguration:
    preferQualifiedServiceNamesAcrossNamespaces: true
    requireApprovedDnsPolicy: true
    dnsConfigOverridesRequireReview: true
    testSearchDomainAndNdotsChanges: true
    avoidHardcodedPodAndContainerIps: true
    honorRuntimeDnsCacheBehavior: true
  networkControls:
    restrictDnsEgressToApprovedDestinations: true
    supportUdpAndTcpDnsWhenRequired: true
    protectNodeLocalDnsPath: according-to-cni-and-node-mode
    testDirectIpAndEncryptedDnsBypass: true
    protectIpv4AndIpv6: true
    restrictCrossZoneApplicationTraffic: true
  serviceIdentity:
    requireTlsServerValidationForSensitiveCalls: true
    requireApplicationAuthorization: true
    preventUntrustedServiceAndEndpointChanges: true
    protectPrivateEndpointIamAndResourcePolicy: true
  operations:
    manageCoreDnsAsReviewedConfiguration: true
    monitorCoreDnsAndNodeLocalHealth: true
    observeNxdomainServfailTimeoutRates: true
    correlateDnsErrorsWithNetworkAndTls: true
    redactSensitiveQueryNames: true
    detectUnexpectedResolverUsage: true
  governance:
    protectDnsAndServiceDiscoveryRbac: true
    auditChangesToServicesAndDnsConfig: true
    testPositiveAndNegativeFlows: true
    expireTemporaryExceptions: true
    maintainRollbackAndIncidentRunbook: true
~~~

**Never treat `restrictDnsEgressToApprovedDestinations: true` on paper as proof that DoH or NodeLocal paths are blocked.** Map each control to live configuration, assign owners, and test at the actual enforcement points.

## 24. Secure DNS Design Across Workload Profiles

| Workload Group | DNS Requirements | Boundaries to Protect |
| --- | --- | --- |
| Public frontend | Cluster Services + approved external API names | Block direct access to data zones or rogue resolvers |
| Internal backend API | Internal service discovery, IdP/DB private names | TLS/mTLS identity, namespace policies, IAM |
| Stateful database client | Stable DB names, headless/StatefulSet where appropriate | Readiness, failover, avoid hardcoded Pod IPs |
| Batch / CI jobs | Artifact registries, Git/package endpoints, service DNS | Egress allowlists, secret protection, DoH bypass checks |
| Security monitoring | DNS telemetry, service discovery, network events | Log RBAC/retention, avoid granting broad network reach |
| System / CoreDNS | Kubernetes service records and upstream DNS | HA, resource limits, protected ConfigMaps/RBAC |
| Hybrid connector | Cloud/private zones, on-prem DNS | Conditional forwarding, VPN routes, split DNS, trust zones |
| Management tools | Internal admin hostnames | MFA/PAM, namespace isolation, service authorization |

### 24.1. Architectural Review Criteria

A sound design answers:

1. **Which resolver does each workload actually query?** When does it use libc, NodeLocal, CoreDNS, or DoH?
2. **Who can modify names and addresses?** CoreDNS, Services, EndpointSlices, cloud private zones, Docker aliases?
3. **Which network controls govern DNS queries?** Any IPv6, NAT, or sidecar bypasses?
4. **Is the resolved endpoint checked with TLS/service identity?**
5. **When DNS fails, how do apps retry, cache, and fail over?** Could they cause retry storms?
6. **Can logs distinguish blocked queries, NXDOMAIN responses, and TCP connection failures?**

## 25. Container DNS Test Matrix in an Authorized Lab

These tests target **authorized Docker labs, Kubernetes namespaces, CoreDNS, or cloud lab networks**. Never flood DNS, hammer third-party domains, or disrupt production DNS. Run narrow **positive** and **negative** checks.

| Code | Scenario | Expected Result |
| --- | --- | --- |
| T-01 | Docker containers A/B on same user-defined network lookup valid name/alias | Resolves accurately within network scope |
| T-02 | Docker containers on two separate networks lacking shared discovery | Do not resolve each other's internal names automatically |
| T-03 | Inspect `/etc/resolv.conf` inside Docker user-defined network container | Matches runtime resolver (often `127.0.0.11`) |
| T-04 | Docker Compose service recreated with new IP | Logical name updates accurately; app handles cache/reconnect |
| T-05 | Pod in `payments` queries `orders` by short name | Resolves via search domains if config matches |
| T-06 | Pod in `shop` queries `orders.payments.svc.cluster.local` | Resolves exact cross-namespace Service |
| T-07 | Pod in `shop` queries short `orders` with no local Service | Does not accidentally route to `payments` |
| T-08 | Custom cluster DNS domain besides `cluster.local` | Matches real cluster FQDN without hardcoded assumptions |
| T-09 | `ClusterIP` Service with ready endpoints | DNS returns Service IP; TCP path tested separately |
| T-10 | Headless Service with multiple ready endpoints | DNS returns endpoints accurately; no hardcoded Pod IP |
| T-11 | Headless Service with unready endpoint | Record presence obeys readiness / `publishNotReadyAddresses` |
| T-12 | Nonexistent Service name | Returns NXDOMAIN per DNS semantics, not mistaken for timeout |
| T-13 | Cluster DNS healthy while lab upstream offline | Internal names still resolve; external lookups fail cleanly |
| T-14 | Different search domains/`ndots` across two lab Pods | Query counts and answers logged separately without extrapolation |
| T-15 | New Service created after negative response cached | Recovery matches actual TTL/negative cache timing |
| T-16 | Egress-isolated Pod lacking DNS rule | DNS queries visibly blocked by policy |
| T-17 | Add exact Pod/namespace/UDP+TCP 53 DNS egress rule in lab | DNS passes while unapproved targets remain blocked |
| T-18 | NetworkPolicy matches wrong CoreDNS label | Test fails cleanly; selector fixed from live resources |
| T-19 | NodeLocal DNSCache enabled in lab | Pod hits real resolver and policy matches dataplane |
| T-20 | Pod queries unlisted resolver in lab | Blocked or detected per live policy |
| T-21 | Lab app attempts unapproved DoH | Caught/blocked by egress governance beyond UDP 53 |
| T-22 | Name resolves yet Service port has no listener | DNS passes, connection fails; logs distinguish causes |
| T-23 | DNS/route works yet TLS server cert mismatches hostname | TLS client rejects; verification stays enabled |
| T-24 | Dual-stack returns both A and AAAA | Address family choice, route/policy, and connect tested per family |
| T-25 | `ExternalName` targets external service with different cert SAN | Client enforces SNI/hostname without accepting mismatch |
| T-26 | Cloud private endpoint uses internal DNS | Resolves private IP while still needing IAM/resource policy |
| T-27 | On-prem hybrid resolver unavailable in lab | Clear timeout/SERVFAIL attribution and planned fallback |
| T-28 | Pod on node with broken NodeLocal DNSCache (isolated lab) | Fault localized by node with recovery runbook |
| T-29 | Unauthorized DNS Service/EndpointSlice/ConfigMap change in lab | Caught by Kubernetes audit / IaC guardrails |
| T-30 | DNS telemetry receives synthetic sensitive hostname | Log redaction and access controls verified |

### 25.1. How to Measure and Record Evidence

For every test, capture at least:

1. **Environment, testing authorization, and timestamp**.
2. **Container/Pod, namespace, node, image/runtime**, and network attachments.
3. **Requested hostname, record type (A/AAAA/SRV), search domains, `ndots`, and nameserver**.
4. **DNS response:** RCODE, answer, TTL if available, queried resolver, and timeouts.
5. **Network outcome:** allow/deny verdict at exact layer, IPv4/IPv6, and firewall rules.
6. **Application/TLS outcome:** connection, cert validation, and authorization where applicable.
7. **Policy version**, log correlation, edits applied, and rollback readiness.

### 25.2. T-17: Why Allowing DNS Alone Is Not Enough

A Pod granted **UDP/TCP 53** egress to cluster DNS can resolve **`db.data.svc.cluster.local`**, yet **NetworkPolicy to database port 5432** must still be governed independently. T-17 passes only when:

- Authorized Pods resolve needed names.
- Authorized Pods reach only **approved application endpoints**.
- Unauthorized Pods cannot connect merely by knowing DNS names.
- The database enforces authentication and access permissions.

### 25.3. T-20/T-21: Never Use Offensive Techniques

To test DNS bypass restrictions, use only **lab test resolvers** and bounded requests. Never send real secrets or execute live tunneling across third-party domains; rely on **policy decision logs or synthetic events**.

### 25.4. Evidence from DNS Tools

Using an approved toolbox:

~~~bash
# Inspect A and AAAA answers via configured resolver.
dig orders.payments.svc.cluster.local A
dig orders.payments.svc.cluster.local AAAA

# Request DNS over TCP from a lab client; never scan or flood.
dig +tcp orders.payments.svc.cluster.local A

# Query a specific DNS IP only when it is an authorized lab resolver.
dig @10.96.0.10 orders.payments.svc.cluster.local A
~~~

**`dig` does not behave like an app calling `getaddrinfo()`**: it bypasses `/etc/hosts`, NSS, and app-level caches. Always compare **DNS tool outputs against application runtime behavior**.

## 26. Runbook: Pods Lose DNS After Enabling Default-Deny Egress

**Scenario:** Security rolls out default-deny egress for namespace **`shop`**. Immediately afterward, `checkout` Pods log **`Temporary failure in name resolution`**, while other namespaces remain healthy and CoreDNS Pods are green.

### Phase 1 — Isolate and Measure Impact

1. Record **deployment/policy timestamp**, namespace, Pod labels, nodes, and impacted services.
2. Identify the exact DNS error: **timeout, NXDOMAIN, SERVFAIL**, or resolved IP with failed TCP.
3. Read **`/etc/resolv.conf`**, `dnsPolicy`, and `dnsConfig` on impacted Pods.
4. Confirm the live cluster DNS IP / NodeLocal address in use.
5. Check whether NetworkPolicies/CNI rules select the Pods and include matching **DNS Egress**.
6. Inspect flow logs at the enforcement point for **UDP/TCP 53 denies** toward the resolver.
7. Check whether other namespaces/Pods share the same DNS datapath.

### Phase 2 — Controlled Mitigation

- If DNS egress is genuinely blocked, add **a narrow rule for exact namespace/Pod/resolver targets** instead of dropping default deny.
- Account for **NodeLocal DNSCache** or cloud resolvers if Pods do not hit CoreDNS Pods directly.
- Keep denials to data zones and management endpoints active.
- Modify config strictly under change/incident authority; use canary or controlled rollback in production.

**Never "quick-fix" by opening `0.0.0.0/0:any` or permitting every Internet DNS server.** That destroys egress segmentation and opens bypass paths.

### Phase 3 — Verify Recovery

1. Checkout Pods resolve **`orders.payments.svc.cluster.local`**.
2. Application connects to Orders Service on the expected port with proper authorization.
3. Unauthorized Pods remain **blocked** from database and management endpoints.
4. Approved external names resolve if required by business flows.
5. Verify across nodes, AZs, and IPv4/IPv6 matching cluster topology.
6. Confirm flow/DNS/app logs return to baseline error rates **without widening policy scope**.

### Phase 4 — Root Cause and Prevention

- Determine whether the DNS rule was omitted or matched wrong DNS Pod/namespace labels.
- Bundle architecture-verified baseline DNS egress rules **before activating deny-all** in future rollouts.
- Enforce CI/policy-as-code checks and negative tests covering both DNS reachability and service isolation.
- Attach owners and versions to DNS policies; update runbooks whenever deploying NodeLocal or switching CNIs.
- Alert on namespace timeout/SERVFAIL spikes immediately post-change.

### 26.1. Conclusion

**Healthy CoreDNS Pods never guarantee Pods can reach CoreDNS.** Pod DNS paths depend on NetworkPolicy, routing, CNIs, node DNS agents, and per-namespace differences; always test **from the affected source**.

## 27. Integrated Scenario: A Service Name Routes to the Wrong Backend After Namespace Migration

A team migrates Orders API from namespace **`shop`** to **`payments`** to isolate permissions. Checkout keeps calling **`http://orders:8080`** using the short name. Inside `shop`, an old **`orders`** Service was never deleted and still points to an experimental backend. Checkout resolves **`orders`** cleanly and silently sends live requests to the wrong backend.

### 27.1. Layer-by-Layer Breakdown

1. **Name resolution:** because `checkout` runs in namespace `shop` with `shop.svc.cluster.local` in its search list, **`orders`** resolves to the legacy local Service.
2. **Service discovery:** the migrated Service in **`payments`** has a different FQDN; Kubernetes cannot guess intent while config keeps a short name.
3. **NetworkPolicy:** if cross-namespace/local rules are loose, traffic reaches the unintended backend.
4. **TLS:** plaintext HTTP gives clients no TLS server-identity check; strict HTTPS/mTLS mismatches would help catch the wrong endpoint.
5. **Application authorization:** even the intended backend must verify caller workload identity and permissions.

### 27.2. Diagram

~~~mermaid
flowchart TD
    P["checkout Pod / namespace shop"] --> SHORT["Query: orders"]
    SHORT --> SEARCH["Search domain: shop.svc.cluster.local"]
    SEARCH --> OLD["Service orders.shop.svc.cluster.local (legacy)"]
    P -. "App intended to reach" .-> NEW["Service orders.payments.svc.cluster.local (migrated)"]
    OLD --> WRONG["Experimental / unintended backend"]
    NEW --> RIGHT["Approved Orders backend"]
    P -. "Update URL to FQDN + policy + identity" .-> NEW
~~~

### 27.3. Remediation

- Update client config to **`orders.payments.svc.cluster.local`** or an explicitly governed hostname.
- Audit the legacy Service: decommission under change control once verified no other clients depend on it.
- Tighten **cross-namespace network access** and RBAC over Service/EndpointSlice edits.
- Enforce **TLS/mTLS with strict service identities** on sensitive flows.
- Verify post-change requests hit the right backend via access logs, distributed traces, and DNS records.
- Add release tests verifying **the legacy Service receives no checkout traffic**.

### 27.4. Why Fixing DNS Alone Is Not Enough

An explicit FQDN clarifies target intent, yet does not stop:

- Untrusted workloads reaching the new Service if network policies are overly broad.
- Compromised backends or misconfigured TLS.
- Under-privileged callers succeeding if the API omits authorization checks.
- Runtimes holding stale DNS caches or pooled sockets post-rollout.

**Secure connectivity requires the right target name, an approved network path, verified server identity, and valid app authorization.**

## 28. Common Pitfalls

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| "Containers always inherit host DNS" | Wrong diagnosis of resolver and routing | Read in-container config and runtime behavior |
| "Pod `127.0.0.1` hits host DNS" | Queries hit wrong loopback namespace | Check live nameservers, `hostNetwork`, NodeLocal |
| "`127.0.0.11` is Kubernetes default DNS" | Confuses Docker embedded DNS with CoreDNS | Distinguish runtime and network modes |
| "Docker default bridge resolves all container names" | Names aren't registered as expected | Use user-defined networks or governed discovery |
| "Same-named containers across two Docker networks see each other" | Wrong discovery and trust boundary | Check attached networks and aliases |
| "Pod IP rotated so update configs with new IP" | Breaks repeatedly across scaling/restarts | Use Service DNS with bounded retries/caching |
| "Short name `orders` always hits intended Service" | Routes to wrong same-namespace Service | Use explicit FQDNs and test per namespace |
| "`cluster.local` is mandatory in every Kubernetes cluster" | Fails in clusters with custom domains | Verify actual cluster domain |
| "`dnsPolicy: Default` equals `ClusterFirst`" | Cluster Service DNS can break | Pick policy matching needs and `hostNetwork` |
| "Tuning `ndots` carries zero security impact" | Raises query load, misroutes, or leaks names | Measure query patterns and test FQDNs |
| "A record exists so HTTP/TCP must work" | Masks routing, Service, and firewall faults | Separate DNS lookup from connection checks |
| "Headless Services load-balance like ClusterIP" | Clients hit endpoints directly with different semantics | Understand endpoint records, readiness, client selection |
| "`ExternalName` creates matching TLS certs for alias" | Hostname mismatches or weak trust checks | Verify TLS hostname against real endpoint |
| "Allowing UDP/53 is always enough for DNS" | TCP fallback or NodeLocal paths break | Check UDP/TCP, dataplane, and CNI behavior |
| "NetworkPolicy YAML present means traffic is blocked" | Unsupported CNI or wrong Pod selectors | Run negative tests and verify live enforcement |
| "Kubernetes NetworkPolicy blocks unlisted FQDNs natively" | Built-in API is not an FQDN firewall | Use supported egress controls/proxies |
| "Allowing DNS for host A allows connecting to A's IP" | App traffic ignores DNS rules | Add explicit IP/service egress and TLS policies |
| "CoreDNS logs capture all container DNS" | Blind to DoH, caches, or alternate resolvers | Audit resolver coverage and paths |
| "`NXDOMAIN` equals timeout" | Fixes the wrong component | Separate RCODEs from network drops |
| "CoreDNS healthy means Pods can't have DNS errors" | NetworkPolicy, node, or CNI blocks queries | Test from the affected Pod and node |
| "Private endpoints need no IAM or TLS" | Cloud data remains exposed to abuse | Combine networking, service identity, and IAM |
| "DNSSEC secures the whole API" | Confuses DNS integrity with TLS/authZ | Combine DNS integrity, TLS, and IAM |
| "Checking IPv4 only is enough" | AAAA/IPv6 routes and policies diverge | Test dual-stack end-to-end |
| "Open DNS to the Internet to fix errors" | Bypasses governance and leaks internal names | Pick governed resolvers and fix the exact rule |
| "DNS logs hold no personal/sensitive data" | Query names can encode sensitive strings | Enforce log RBAC, retention, and redaction |

## 29. Review Questions and Exercises

### Question 1

Why does **`127.0.0.1`** inside a container rarely reach the host's DNS daemon?

**Hint:** isolated network namespaces and loopbacks; verify `hostNetwork`, Docker embedded DNS, or in-namespace resolvers.

### Question 2

What is the key difference between **Docker embedded DNS at `127.0.0.11`** and **Kubernetes CoreDNS**?

**Hint:** Docker serves container/service discovery on user-defined networks; Kubernetes runs a cluster-level DNS Service backed by Service/Endpoint records.

### Question 3

Why can two containers on Docker's default bridge fail to resolve each other by name unlike two services in a Compose user-defined network?

**Hint:** DNS and service discovery scopes differ across Docker network drivers/modes.

### Question 4

Can a Pod calling short name **`orders`** resolve to the wrong namespace? How do you prevent that?

**Hint:** search domains prioritize the local namespace; use explicit FQDNs for cross-namespace dependencies.

### Question 5

How do **`dnsPolicy: Default`** and **`dnsPolicy: ClusterFirst`** differ? What matters for `hostNetwork`?

**Hint:** one inherits node DNS while the other prioritizes cluster DNS; `hostNetwork` requires `ClusterFirstWithHostNet` to use cluster Service DNS.

### Question 6

Why can changing **`ndots:5`** shift DNS query volume and latency?

**Hint:** dot count determines whether search suffixes get appended before querying the name as an absolute FQDN.

### Question 7

A Pod resolves the right Service IP via DNS yet cannot establish TCP. Which layers should you inspect?

**Hint:** Service/EndpointSlice, `port`/`targetPort`, listeners, routes, CNI, NetworkPolicy, firewalls, and application readiness.

### Question 8

Why might a NetworkPolicy allowing DNS egress to CoreDNS Pods fail when **NodeLocal DNSCache** is enabled?

**Hint:** queries hit a node/link-local resolver instead of CoreDNS Pods; CNI handling and selectors differ.

### Question 9

A container is permitted DNS only through CoreDNS, yet the app uses its own DoH library. What must be governed?

**Hint:** SDKs can ignore `/etc/resolv.conf`; govern egress and resolvers beyond UDP 53.

### Question 10

Does an **`ExternalName` Service** automatically issue a valid TLS certificate for the cluster alias?

**Hint:** no; a DNS alias does not change certificate identities or SNI matching on the target endpoint.

### Question 11

Why do an **`NXDOMAIN`** answer and a **DNS timeout** call for different triage steps?

**Hint:** NXDOMAIN means the DNS server answered that the name does not exist; timeouts mean queries failed to reach the server or replies never returned.

### Question 12

Containers can use a **headless Service** to obtain individual Pod IPs. Why verify readiness and avoid hardcoding IPs?

**Hint:** endpoints shift across scaling and restarts; DNS records and connection pools update asynchronously.

### Question 13

Why does a private DNS returning an internal IP not prove a workload can read object storage or databases?

**Hint:** DNS only resolves locations; networks allow transport; TLS proves server identity; IAM and app authorization grant data access.

### Question 14

DNS query volume jumps after adjusting `ndots` without signs of compromise. Why shouldn't that be labeled DNS tunneling automatically?

**Hint:** search suffix expansion, retries, negative caches, and misconfigurations also inflate query volume.

### Design Exercise

An organization runs **Docker Compose** locally and **Kubernetes in production** across namespaces **`shop`**, **`payments`**, and **`data`**, with CoreDNS, NodeLocal DNSCache, a private database, an external payment partner API, a cloud private endpoint, and an API gateway.

Complete the following:

1. Diagram distinct **resolver paths** for a Docker user-defined network and a Kubernetes `ClusterFirst` Pod.
2. Define standard Service names/FQDNs, search domains, and the effect of **`ndots`**.
3. Build a matrix: **workload → approved resolver → service name → protocol/port → service identity**.
4. Design egress NetworkPolicies enabling `checkout` Pods to reach the right DNS resolver and Orders API.
5. Explain why a policy selecting CoreDNS Pods fails when **NodeLocal DNSCache** intercepts lookups.
6. Compare ClusterIP and headless Services, covering readiness, caching, and client connection pooling.
7. Design connectivity across **private DNS → cloud private endpoint → IAM/resource policy** for object storage.
8. Propose egress governance to detect or block unapproved DoH/DoT without breaking legitimate HTTPS APIs.
9. Write at least **ten positive/negative tests**, covering wrong namespaces, NXDOMAIN, DNS timeouts, NetworkPolicy denies, external forwarding failures, stale caches, IPv6, `ExternalName`/TLS mismatches, and Docker network isolation.
10. Design log correlation linking **application, CoreDNS, NodeLocal, CNI, cloud firewalls, Kubernetes audit, and API logs**.
11. Write a runbook for Pods losing Service name resolution right after enabling default-deny egress.
12. List conditions proving **DNS resolved cleanly while application authorization can still deny the request**.

**Completion criteria:** accurately account for **who resolves what name, via which resolver, over which network path, how far DNS answers are trusted, and what connection/action permissions apply afterward**.

## 30. Key Takeaways

- **Container DNS resolution depends on runtime, network namespaces, resolver config, and application libraries**—never assume parity with host DNS.
- **Docker embedded DNS (`127.0.0.11`)** serves supported Docker networks, whereas **Kubernetes CoreDNS** powers cluster Service/Endpoint discovery through distinct mechanics.
- **`/etc/hosts`, `/etc/resolv.conf`, NSS, runtime resolvers, and caches** all shape answers; inspect live container config and test real application runtimes.
- **Kubernetes Service DNS is namespace/domain-scoped:** short names depend on search domains and `ndots`; prefer explicit FQDNs across namespaces.
- **ClusterIP, headless Services, EndpointSlices, and StatefulSets** carry distinct endpoint-discovery semantics; DNS does not replace health-aware load balancing or client retry handling.
- **`dnsPolicy`, `dnsConfig`, NodeLocal DNSCache, and CoreDNS forwarding** dictate resolver paths; never inject public DNS to hide internal resolution errors.
- **DNS uses both UDP and TCP 53**, while app-embedded resolvers or DoH/DoT can bypass traditional port-53 controls.
- **NetworkPolicy DNS egress must target actual DNS endpoints and verified CNI enforcement**; native NetworkPolicy is not an FQDN firewall.
- **DNS answers neither authenticate servers nor authorize data access**; pair them with TLS/mTLS identity, network segmentation, IAM, and app AuthZ.
- **Distinguish NXDOMAIN, SERVFAIL, timeouts, TCP failures, TLS mismatches, and HTTP 401/403** so fixes hit the right layer.
- **Guard privileges to edit DNS/Service/Endpoint records and forwarding rules**, monitor anomalies holistically, and correlate changes rather than judging from one metric.
- **Run positive and negative lab tests** proving authorized services resolve/connect cleanly while unauthorized callers stay blocked even when they know DNS names.
