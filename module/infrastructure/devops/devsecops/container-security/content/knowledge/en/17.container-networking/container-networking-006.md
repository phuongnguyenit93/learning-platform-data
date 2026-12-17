# Securing DNS and Name Resolution Paths in Containers

## 1. Why Is DNS Part of Container Security?

Containers commonly communicate with APIs, databases, registries, Kubernetes services, and Internet services by **name** rather than fixed IP addresses. When an application calls **https://payments.example.com**, the system must determine which IP corresponds to that name. If the name resolution flow is hijacked, misconfigured, or sent to an unauthorized resolver, containers can connect to the wrong target, leak internal names, download forged dependencies, or lose connectivity.

A seemingly minor network setting can cause major incidents:

- Production Pods use a public resolver, leaking internal names like **db.prod.svc.cluster.local** externally.
- Containers trust IPs returned by DNS without verifying TLS server identity.
- A NetworkPolicy allows only UDP/53 DNS while an application connects to another DNS over TCP/53 or DNS-over-HTTPS (DoH) on port 443.
- CoreDNS goes down; new Pods fail to locate Services even though apps and Services are still running.
- Search domains and **ndots** cause external names to be tried as multiple internal names, increasing latency and query volume.

The lesson **Securing DNS and Name Resolution Paths in Containers** belongs to the **Container Networking** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. DNS controls tie directly into other defensive layers: signed and scanned images, least-privilege secrets, trusted registries, Pod NetworkPolicies, runtime privilege restrictions, monitoring, and incident response.

**After this lesson, you can:**

1. Describe the name resolution chain from an application through **/etc/hosts**, **/etc/nsswitch.conf**, **/etc/resolv.conf**, DNS stubs, Docker embedded DNS, or Kubernetes CoreDNS.
2. Configure and inspect DNS in Docker user-defined networks and Kubernetes **dnsPolicy**/**dnsConfig** modes.
3. Identify risks of spoofing, poisoning, exfiltration, DNS tunneling, search-domain leakage, DoH bypasses, and upstream failures.
4. Select layered defenses: trusted resolvers, egress controls, TLS/service identity, workload policies, logs, and metrics.
5. Author a NetworkPolicy blocking egress by default while allowing UDP/TCP 53 to CoreDNS matching the actual CNI.
6. Complete two labs with positive/negative tests, collect evidence, and build runbooks for DNS anomalies.

**Scope:** Exact configurations depend on Docker Engine/BuildKit, containerd, Kubernetes version, CNI, CoreDNS, and how NodeLocal DNSCache is deployed. Always verify real configurations in a test environment before applying to production clusters.

## 2. How Does DNS Work Inside a Container?

### 2.1. From Service Name to Network Connection

An application does not necessarily query DNS directly. For many Linux programs, the system library uses a Name Service Switch (NSS) chain. Configurations may check **/etc/hosts** first before calling DNS. Ordering depends on OS, libc, and **/etc/nsswitch.conf**; Alpine/musl, BusyBox, and programs with custom resolvers may behave differently from glibc.

~~~mermaid
flowchart TD
    A["Application: connect to db.service"] --> B["Name resolution API / libc / in-app resolver"]
    B --> C["/etc/hosts or other NSS source"]
    C -->|"Not found"| D["/etc/resolv.conf: nameserver, search, options"]
    D --> E["Resolver in container network"]
    E --> F["Docker embedded DNS / CoreDNS / NodeLocal cache"]
    F --> G["Internal DNS or authorized upstream"]
    G --> H["A/AAAA/CNAME/SRV and returned data"]
    H --> I["Application connects to IP and verifies service identity"]
~~~

**DNS resolves only names and address info.** DNS does not automatically prove the target server is a trusted service. For HTTPS, the app must still verify the certificate chain, hostname/SNI, and TLS constraints; for mTLS, it must verify server/client identities. Never skip TLS checks just because "internal DNS was used".

### 2.2. Three Commonly Seen Files

| File | Role | What to Check |
| --- | --- | --- |
| **/etc/hosts** | Direct name-to-IP mappings for certain resolution APIs | No conflicting entries or aliases pointing to wrong sources |
| **/etc/nsswitch.conf** | Defines hosts lookup order on NSS-supporting systems | Account for glibc/musl differences and apps with custom resolvers |
| **/etc/resolv.conf** | Declares DNS nameservers, search domains, options | Is the resolver authorized? Do search paths leak internal names? |

Example resolver configuration inside a Kubernetes Pod (illustrative only; IPs and cluster domains vary by cluster):

~~~text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

**10.96.0.10 is not the default DNS IP on every cluster.** Read the live configuration. Containers may use **127.0.0.11** on a Docker user-defined network, or the local address of NodeLocal DNSCache if the cluster enables it.

### 2.3. Common DNS Records

| Record | Function | Scenario |
| --- | --- | --- |
| **A** | Name to IPv4 | API Service, registry |
| **AAAA** | Name to IPv6 | Dual-stack cluster |
| **CNAME** | Alias name to another name | Endpoint via DNS alias |
| **SRV** | Service name plus port/protocol in some discovery schemes | Headless Service or SRV-aware app |
| **PTR** | Reverse DNS IP to name | Observation/logging, not proof of identity |
| **TXT** | DNS metadata, application/protocol dependent | Domain verification, other auth policies |

Applications may use A/AAAA with Happy Eyeballs, or custom discovery mechanisms; never assume a name returns only one IP. In Kubernetes, a Service can have multiple endpoints; a headless Service can return multiple Pod addresses. Security solutions must account for IPv4, IPv6, and all returned addresses.

### 2.4. Search Domains, `ndots`, and Leakage Risks

Suppose the resolver file contains:

~~~text
search frontend.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

The name **api.vendor.example** has only two dots, fewer than **ndots:5**; common resolvers may try combinations appending search suffixes before querying the external name. This generates extra queries, adds latency, and can leak service names or external domains into internal DNS infrastructure. Behavior depends on resolver, cache, libraries, and application; do not infer absolute ordering from a single **nslookup** command.

When an absolute FQDN is needed, a trailing dot **api.vendor.example.** prevents search-suffix expansion in many resolvers. Tune **ndots** only after measuring impact on short Service names and existing applications.

**Distinguishing tests:** **getent hosts** traverses NSS on supporting systems, whereas **dig/nslookup** typically invokes DNS directly and may not reflect **/etc/hosts** ordering. Differing outputs do not necessarily mean CoreDNS is broken.

## 3. Threat Model: How Attackers Can Abuse DNS

| Threat | Scenario | Impact | Controls |
| --- | --- | --- | --- |
| Unauthorized resolver | Pod sets a public nameserver | Internal name leakage, logging bypass | Restrict nameservers, egress policies, Pod policies |
| DNS spoofing/cache poisoning | Returns forged IPs or records | Connects to rogue service, pulls untrusted code | Trusted resolvers, appropriate DNSSEC, TLS/service identity |
| DNS tunneling/exfiltration | Encodes data in subdomains sent to attacker domain | Data exfiltration over DNS channel | Egress restrictions, anomalous query detection, domain analysis |
| Search-domain leakage | External names get internal suffixes appended or vice versa | Internal name disclosure, extra requests | Review search/`ndots` and forward zones |
| DoH/DoT bypass | App queries 443/853 directly | Bypasses port-53-only monitoring/policies | Egress proxy, endpoint allowlist, managed apps |
| DNS rebinding or internal IP pointing | External domain switches from public IP to private IP | SSRF and internal service access | Egress IP/range policy, HTTP/TLS policy, in-app SSRF defense |
| CoreDNS compromise | Attacker modifies Corefile/image/permissions | Affects resolution across entire cluster | RBAC, config review, image signing, NetworkPolicy, audit |
| Resolver unavailability | CoreDNS overloaded, upstream errors, loops | Timeouts, degraded connectivity | HA, caching, resource limits, metrics, runbooks |
| Name collision/alias hijack | Service name or Docker network alias misassigned | Connects to wrong workload | Permissions for creating Services/Pods/aliases and namespace isolation |
| Data leak via DNS logs | Logs full queries and client identities | Leaks internal names/sensitive data | Restrict view access, filter, retention, avoid logging sensitive payloads |

**Never treat a DNS name as an authorization mechanism.** A Service named **database** in Docker or **db.prod.svc.cluster.local** in Kubernetes is solely a discovery address. Which processes can connect and access data must rely on NetworkPolicy, ServiceAccount/RBAC where appropriate, TLS/mTLS, tokens, or application controls.

## 4. Docker: Internal DNS and Upstream Forwarding Paths

### 4.1. Default Bridge vs. User-Defined Network

In Docker Engine:

- **Default bridge** uses different resolution mechanisms and generally does not provide automatic name-based discovery between containers like a user-defined bridge; legacy links are deprecated and should not be used as a modern service discovery model.
- **User-defined bridge** typically provides **Docker embedded DNS** at **127.0.0.11** inside the container. It resolves container names/network aliases on the same network, then forwards external names according to the Docker host/daemon DNS configuration.
- **Docker Compose** on a project's private network lets services find each other by service name, valid only within that network's scope.
- **--network host** (where runtime supports it) removes the separate network namespace, altering DNS boundaries and visibility; never use it as a default fix for DNS failures.

**127.0.0.11** is an embedded resolver address **inside the container's network namespace**, not a public resolver requiring outbound egress or guaranteed to exist in every network mode.

Verification example:

~~~bash
docker run --rm --network bridge busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'

# After creating the user-defined network:
docker run --rm --network dns-sec-net-006 busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'
~~~

These commands are illustrative; the second requires creating **dns-sec-net-006** first in Lab section 8. Do not draw conclusions solely from the nameserver file: Docker can manage its own upstreams behind the embedded DNS.

### 4.2. Docker DNS Options

Docker supports per-container options:

~~~bash
# Syntax illustration: use only approved internal resolver IPs.
docker run --rm \
  --dns 10.20.0.53 \
  --dns-search corp.example \
  --dns-opt ndots:2 \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'
~~~

**10.20.0.53** and **corp.example** are examples, not real DNS servers. On a user-defined network, **/etc/resolv.conf** may still show **127.0.0.11** because Docker's embedded resolver forwards to the configured upstream. Passing public resolver IPs to **--dns** can bypass split-horizon/internal DNS and organizational audit policies.

At the daemon level, Docker Engine can also receive default DNS settings via daemon configuration, yet changes affect many containers; test in staging and consult docs for your Docker version.

### 4.3. Network and Alias Management Permissions

Container names/network aliases can be resolved by any container on the same user-defined network. If users or CI systems hold permission to create and attach containers to application networks, they can inject confusing endpoints or aliases. Therefore:

1. Never grant untrusted tasks control over the Docker daemon or the host Docker socket.
2. Segregate networks by application, environment, and trust level.
3. Restrict container creation, network attachment, alias modification, and port publishing permissions.
4. Verify service endpoints with TLS/mTLS and application identity, even when DNS resolves cleanly.
5. Keep base images, registries, and dependency downloads within the module's supply chain policies.

## 5. Kubernetes: From Pod to CoreDNS and Upstream

Kubernetes typically runs a DNS service in **kube-system** powered by **CoreDNS**; the Service may be named **kube-dns** for compatibility with older tooling. Kubelet configures Pod resolvers based on **dnsPolicy**, **dnsConfig**, node settings, and cluster domain.

~~~mermaid
flowchart LR
    APP["Application Pod"] --> RES["/etc/resolv.conf"]
    RES -->|DNS/53| CDNS["kube-dns Service / CoreDNS Pods"]
    CDNS -->|"*.svc.cluster.local names"| API["Kubernetes Service / Endpoint records"]
    CDNS -->|External names| UP["Managed upstream resolver"]
    APP -->|When NodeLocal DNSCache enabled| NL["NodeLocal cache"]
    NL --> CDNS
    NL --> UP
~~~

This diagram shows common paths, not the only configuration. NodeLocal DNSCache, if enabled, can change the Pod nameserver, local address, and forwarding behavior. CoreDNS may forward queries to node resolvers or corporate resolvers depending on its Corefile.

### 5.1. Service Names

If the cluster uses the default **cluster.local** domain, Service **payments** in namespace **shop** can be addressed as:

~~~text
payments
payments.shop
payments.shop.svc
payments.shop.svc.cluster.local
payments.shop.svc.cluster.local.
~~~

Not every form works identically across namespaces: short names rely on the Pod's search list. The full form **payments.shop.svc.cluster.local.** (with trailing dot) is typically an absolute FQDN. Cluster domains can be configured to values other than **cluster.local**, so verify live settings instead of hardcoding across clusters.

**Headless Services** can return multiple Pod addresses instead of a ClusterIP. Application resolvers and retry logic must handle changing IPs, multiple records, and TTLs.

### 5.2. `dnsPolicy` and `dnsConfig`

| `dnsPolicy` | General Effect | When Appropriate |
| --- | --- | --- |
| **ClusterFirst** | Prefers cluster DNS for in-cluster names; forwards external names per config | Standard default for normal Pods |
| **Default** | Inherits node DNS configuration via kubelet | Evaluated exceptions; may not resolve Kubernetes Services |
| **ClusterFirstWithHostNet** | Enables cluster DNS for Pods with **hostNetwork: true** | Reviewed `hostNetwork` workloads genuinely needing it |
| **None** | Supplies custom DNS config via **dnsConfig** | Specialized workloads controlling custom resolvers |

A **None** configuration requires valid **dnsConfig.nameservers** and properly designed search/options. Specifying public DNS can break internal Service resolution or leak internal names.

Example reducing search-suffix lookups while keeping `ClusterFirst`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-config-example
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "3600"]
~~~

This snippet is a standalone example, not a recommendation to alter every Pod. **ndots:2** can cut queries for external names yet affects short internal names and resolver-specific behavior. Measure in a test environment before standardizing. Production needs resource requests/limits, `securityContext`, image digests, and other policies.

### 5.3. `hostNetwork` and DNS

Pods using **hostNetwork: true** have different network boundaries from normal Pods. If such a Pod needs in-cluster Service DNS, **ClusterFirstWithHostNet** is the appropriate policy where supported. Never enable **hostNetwork** just to troubleshoot DNS errors; it opens access to the node's network namespace and complicates isolation.

### 5.4. NodeLocal DNSCache

NodeLocal DNSCache runs a resolver/cache close to Pods/nodes, reducing latency and load on centralized CoreDNS. However:

- The DNS address may be link-local (for example, deployments using **169.254.20.10**) or another cluster-defined address.
- A NetworkPolicy allowing egress only to CoreDNS Pods may **fail to match** the path to NodeLocal DNSCache.
- DNS capture mechanisms, iptables/IPVS, CNI, and link-local address handling vary by infrastructure.
- NodeLocal cache requires health, resource, and forwarding monitoring; it is also a potential failure point.

Always inspect the live Pod's **/etc/resolv.conf**, DNS Service IP, node runtime, and metrics before writing DNS egress rules.

## 6. Layered DNS Defense Principles

### 6.1. Trusted Resolvers and Trust Zones

Explicitly define which resolvers Pods/runners may use, where those resolvers forward public domains, and where internal zones resolve. With split-horizon DNS, the same name can return different answers depending on environment; verify applications do not accidentally query public DNS for internal zones.

**Separation of duties is required:**

- Developers should not have default permission to edit the CoreDNS ConfigMap in `kube-system`.
- Only the DNS/platform team should modify upstreams, Corefile, cluster-wide namespace labels, and cluster-wide policies.
- Application Pods do not need permission to control nodes, modify the DNS Service, or alter iptables.
- Restrict CI and admission controller privileges so a small DNS change cannot turn into an unreviewed cluster-wide change.

### 6.2. Integrity and Service Identity

A successful DNS query does not prove the destination is safe. When connecting to registries, APIs, or databases, require applications to verify TLS server certificates/hostnames. With mTLS or a service mesh, tie access policies to service identity; DNS merely supplies an address to initiate the connection.

**DNSSEC** protects the authenticity of certain DNS records when zones are signed and the resolver validates the trust chain. It **does not encrypt DNS queries**, does not automatically cover every Kubernetes internal record, and does not prove the server at the returned IP is application-trusted. Never say "we have DNSSEC so we don't need TLS".

**DNS-over-TLS (DoT)** and **DNS-over-HTTPS (DoH)** encrypt traffic between clients and supporting resolvers. However, they can also become bypass channels if apps pick external resolvers on their own. Using DoT/DoH requires trust policies, egress proxies, certificate validation, logging, and authorization.

### 6.3. Egress Policy Controlling the DNS Path

A secure egress policy typically includes:

1. Default-deny for Pods requiring protection.
2. Allow DNS only to **the exact** managed resolver (both UDP and TCP port 53, or another channel if required by architecture).
3. Allow application traffic only to explicit business endpoints—never open all ports just to make DNS "work".
4. Restrict TCP/443, UDP/443, and TCP/853 to unauthorized external endpoints if your threat model includes DoH/DoT/QUIC bypasses.
5. Combine with firewalls/VPC/egress gateways, since standard Kubernetes NetworkPolicy handles only L3/L4 and **has no native FQDN conditions**.
6. Verify with real traffic and logs, not YAML inspection alone.

**DNS uses both UDP/53 and TCP/53.** TCP is used for large or truncated responses or per resolver preference. Opening UDP alone can cause intermittent query failures.

### 6.4. Protecting CoreDNS as a Critical Workload

- Run CoreDNS from an approved image, pin version/digest per policy, scan vulnerabilities, and track advisories.
- Restrict its ServiceAccount RBAC strictly to the read permissions needed to serve DNS; audit permissions to edit Corefile and Deployment.
- Restrict Pod `securityContext`, capabilities, node privileges, syscalls, and mounts.
- Run multiple replicas sized for load/availability, using anti-affinity/topology spreading where supported.
- Enable readiness/liveness probes and metrics as supported, monitoring timeouts, SERVFAIL, NXDOMAIN, and upstream latency.
- Enforce Corefile review and rollback procedures; avoid recursion/forwarding loops with node DNS stubs.
- Scope query logging carefully because domain names can contain sensitive data.
- Constrain upstream connections via egress allowlists and monitoring.

## 7. Inspecting Kubernetes State Before Modifying DNS

The commands below are for administrators with read access. Never edit `kube-system` or CoreDNS directly in production without change control.

~~~bash
# Check the DNS Service; many clusters name it kube-dns.
kubectl -n kube-system get svc kube-dns -o wide

# Inspect CoreDNS Pods/Deployment and actual labels.
kubectl -n kube-system get pods --show-labels
kubectl -n kube-system get deployments

# Check DNS Service endpoints on clusters supporting EndpointSlice.
kubectl -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns

# Read configuration only when authorized for auditing.
kubectl -n kube-system get configmap coredns -o yaml
~~~

**Interpret outputs for your specific cluster.** Some clusters rename the Service, use an alternative to default CoreDNS, or use platform-managed DNS. If **kube-dns** does not exist, identify the actual DNS component rather than hastily deleting/recreating Services.

Inside a sample Pod:

~~~bash
kubectl -n default exec POD_NAME -- cat /etc/resolv.conf
kubectl -n default exec POD_NAME -- cat /etc/hosts
~~~

Replace **POD_NAME** with a running Pod you are authorized to `exec` into. If a distroless image lacks **cat**, use an authorized debug Pod in the same namespace/network policy or a reviewed ephemeral debug container. Never swap production images or grant `privileged` just to inspect files.

### 7.1. Reading Corefile with a Security Mindset

A CoreDNS snippet for an internal zone might look like:

~~~text
corp.example:53 {
    errors
    cache 30
    forward . 10.20.0.53
}
~~~

This is a **conceptual illustration**, not a complete Corefile to replace a cluster ConfigMap. **10.20.0.53** must be a verified internal resolver; **forward**, **cache**, **kubernetes** plugin settings, and server block ordering must be consistent. If node DNS points back to CoreDNS while CoreDNS forwards to the node's resolver file, a **DNS loop** and widespread failures can occur.

Increasing cache TTL reduces upstream queries yet prolongs stale responses after record changes. Balance TTLs by service, SLO, and record behavior rather than picking an arbitrary cluster-wide TTL.

## 8. Lab A — Docker: DNS Scoped to Authorized Networks

**Goal:** Prove Docker embedded DNS resolves names within the same user-defined network, and that those names are not automatically discovered from another isolated network. No real data or internal registries are used.

**Prerequisites:** Running Docker Engine, permissions to create/delete private networks and pull **busybox:1.36**. Names **dns-sec-net-006**, **dns-sec-other-006**, and **api-dns-006** are reserved for this lab. If these names already exist and you are unsure they belong to your lab, pick different names—never delete someone else's resources.

### 8.1. Create Two Independent Networks

~~~bash
docker network create dns-sec-net-006
docker network create dns-sec-other-006

# A dummy container acting as a service; attached only to the first network.
docker run -d \
  --name api-dns-006 \
  --network dns-sec-net-006 \
  busybox:1.36 \
  sh -c 'sleep 3600'
~~~

These are user-defined bridge networks. **Do not publish ports** to the host, do not mount the Docker socket, and do not grant `privileged`.

### 8.2. Positive Test: Same Network

~~~bash
docker run --rm \
  --network dns-sec-net-006 \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf; nslookup api-dns-006'
~~~

**Expected:** On many Linux Docker Engines, **nameserver 127.0.0.11** is shown and **api-dns-006** resolves to the container's IP on that network. This tests internal service discovery, **not** application peer authentication.

Inspect from the Docker Engine side:

~~~bash
docker network inspect dns-sec-net-006
docker inspect api-dns-006
~~~

Review network names, container endpoints, IPs, and aliases. Match the IP from **nslookup** with the Docker-assigned endpoint.

### 8.3. Negative Test: Different Network

~~~bash
docker run --rm \
  --network dns-sec-other-006 \
  busybox:1.36 \
  sh -c 'nslookup api-dns-006'
~~~

**Expected:** Internal name **api-dns-006** is not resolved automatically by the second network's DNS, typically returning NXDOMAIN or a not-found error. Exact output can depend on upstream DNS and accidental name collisions. If it resolves, check aliases, attached networks, upstream DNS sources, and Docker configuration privileges.

**Lesson:** Network separation limits discovery/connectivity, yet "cannot resolve name" should not be your sole proof of blocked access. Verify actual IP reachability and matching network policies/firewalls.

### 8.4. Complete Egress Isolation

~~~bash
# Network 'none' has no standard network communication path.
docker run --rm \
  --network none \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf; nslookup example.com'
~~~

**Expected:** External DNS lookup fails to complete (timing out or reporting no available nameservers). This is a reference negative test: real apps typically need controlled egress and cannot always use `--network none`.

### 8.5. Cleanup

~~~bash
docker rm -f api-dns-006
docker network rm dns-sec-net-006
docker network rm dns-sec-other-006
~~~

Clean up only if these resources belong to your lab and no shared containers remain. If initial creation failed, do not run cleanup against unverified names. Never run **docker network prune** on a shared host to clean up a small lab.

## 9. Lab B — Kubernetes: Default-Deny Egress and Allow DNS Only

This lab demonstrates two distinct facts:

1. From a Pod, DNS can be blocked by NetworkPolicy.
2. Allowing UDP/TCP 53 to a valid DNS endpoint restores DNS, **while connections to other TCP services remain blocked**.

**Prerequisites before starting:**

- Test/staging cluster with a CNI enforcing **Kubernetes egress NetworkPolicy**; otherwise YAML may be accepted without blocking traffic.
- Permissions to create namespaces, Pods, Deployments, Services, and NetworkPolicies in the lab environment.
- Confirmed **DNS Service** in **kube-system** and CoreDNS Pod labels; the example uses **k8s-app: kube-dns**, which may differ on your cluster.
- Confirmed whether Pods use the cluster DNS Service IP or **NodeLocal DNSCache**, since this affects the policy.
- Operate only in the **dns-sec-lab-006** namespace you created. Never modify CoreDNS, `kube-system`, CNI, or production policies.

### 9.1. Prepare the Namespace and Client Pod

~~~bash
kubectl create namespace dns-sec-lab-006
~~~

Save the following example manifest as **dns-client.yml** in your own lab directory:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: dns-sec-lab-006
  labels:
    app: dns-client
spec:
  automountServiceAccountToken: false
  dnsPolicy: ClusterFirst
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Preparation note:** This example uses a public image tag for brevity; production must pin digests and enforce image verification. If cluster admission blocks the Pod, inspect the admission/scheduling reason before altering permissions. Never enable `privileged`.

~~~bash
kubectl apply -f dns-client.yml
kubectl -n dns-sec-lab-006 wait --for=condition=Ready \
  pod/dns-client --timeout=90s

kubectl -n dns-sec-lab-006 exec dns-client -- cat /etc/resolv.conf

# Before applying policies, internal Kubernetes names typically resolve.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local
~~~

**Record** the nameserver and search list inside the Pod. If NodeLocal DNSCache is present, pause and design the policy for that architecture; the rule selecting CoreDNS Pods below may not match live traffic.

### 9.2. Create a TCP Connection Test Endpoint in the Same Namespace

Use a secretless test service. Service **egress-target** provides an HTTP endpoint to separate DNS lookups from application connections.

~~~bash
kubectl -n dns-sec-lab-006 create deployment egress-target \
  --image=nginx:1.27-alpine

kubectl -n dns-sec-lab-006 expose deployment egress-target \
  --port=80 --target-port=80

kubectl -n dns-sec-lab-006 rollout status \
  deployment/egress-target --timeout=90s

# Before NetworkPolicy, both DNS and HTTP to the target should succeed.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup egress-target.dns-sec-lab-006.svc.cluster.local

kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

**Compare only if this baseline PASSes.** If nginx fails to run or cluster DNS was already broken, egress tests cannot prove NetworkPolicy caused a failure.

### 9.3. Apply Default-Deny Egress

Save as **deny-egress.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: dns-sec-lab-006
spec:
  podSelector:
    matchLabels:
      app: dns-client
  policyTypes:
    - Egress
  egress: []
~~~

~~~bash
kubectl apply -f deny-egress.yml
kubectl -n dns-sec-lab-006 get networkpolicy
~~~

Retest:

~~~bash
# Expect DNS lookup to fail or time out because egress is blocked.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local

# Connection to the HTTP target must also fail.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

Non-zero exit codes here are the **expected negative test result**. If DNS still works, check whether the CNI enforces egress NetworkPolicy, whether DNS traffic bypasses policy via host/node paths, or whether NodeLocal DNSCache handles it differently; do not prematurely claim the policy protects the Pod.

### 9.4. Allow Only DNS UDP/TCP 53

Proceed only after confirming DNS Pod and namespace labels match. On many clusters, CoreDNS Pods carry **k8s-app=kube-dns** and **kube-system** carries **kubernetes.io/metadata.name=kube-system**.

Save as **allow-dns.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-only
  namespace: dns-sec-lab-006
spec:
  podSelector:
    matchLabels:
      app: dns-client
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

~~~bash
kubectl apply -f allow-dns.yml

# DNS via the authorized resolver should work again if CNI and DNS endpoint match.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local

kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup egress-target.dns-sec-lab-006.svc.cluster.local

# HTTP egress to the target must remain blocked.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

Expected result: **DNS PASS, HTTP connection FAIL**. Multiple NetworkPolicies selecting the same Pod is normal: egress rules combine additively, so **allow-dns-only** opens UDP/TCP 53 while **deny-egress** keeps all other destinations/ports blocked.

**Important:** This configuration assumes CoreDNS Pods match the labels above. In some CNIs, Service ClusterIP DNAT ordering relative to NetworkPolicy affects matching the DNS Pod address; with NodeLocal DNSCache, traffic goes to a node-local address instead of CoreDNS Pods. If DNS still fails despite matching labels, check DNS packet paths/CNI docs and craft the appropriate rule—**never** open **0.0.0.0/0:53** as a default workaround.

### 9.5. Verify and Clean Up

~~~bash
kubectl -n dns-sec-lab-006 describe networkpolicy deny-egress
kubectl -n dns-sec-lab-006 describe networkpolicy allow-dns-only
kubectl -n dns-sec-lab-006 get pod,svc,deploy,networkpolicy
~~~

Record baseline, default-deny, DNS allow, and HTTP denial results. You may supplement with CNI packet/flow logs to confirm the actual DNS destination; avoid broad production packet captures or collecting DNS payloads containing sensitive data.

Once confirmed that **dns-sec-lab-006** was created by you and holds no other teams' resources:

~~~bash
kubectl delete namespace dns-sec-lab-006
~~~

Deleting a namespace deletes everything inside it, so do this only for a dedicated lab namespace after checking ownership. Never use wildcard cleanup scripts across multiple namespaces.

## 10. Common DNS NetworkPolicy Pitfalls

### 10.1. Opening UDP Only While Omitting TCP

DNS over UDP is common, yet large or truncated responses require TCP/53. Allowing UDP alone lets simple **nslookup** queries succeed while real applications time out. Check both UDP and TCP per operational requirements.

### 10.2. Selecting the Wrong Label or Namespace

A Service named **kube-dns** does not guarantee CoreDNS Pods carry identical labels on every cluster. NetworkPolicy placing **namespaceSelector** and **podSelector** inside *the same `to` item* selects **those Pods inside that namespace**. Splitting them into two separate items turns it into **OR**, dangerously widening permissions.

### 10.3. Selecting Pods When the Real Resolver Is a Node-Local IP

NodeLocal DNSCache can use `hostNetwork`/link-local addresses; a `podSelector` targeting CoreDNS will not match the initial hop. Inspect the Pod's **resolv.conf**, NodeLocal DNSCache deployment, and how the CNI enforces egress to node-local addresses. Some architectures require controlled CIDR/host endpoint policies rather than the lab template.

### 10.4. Blocking DNS Then Opening All TCP/443

Opening unrestricted outbound 443 to the Internet lets apps use DoH to arbitrary resolvers, defeating "CoreDNS-only" controls. Standard Kubernetes NetworkPolicy cannot filter by FQDN/SNI or DoH payloads. Use egress gateways/firewalls, HTTP/TLS proxies, and application policies; if your CNI offers FQDN policy extensions, evaluate their implementation limits.

### 10.5. Trusting NetworkPolicy Without CNI Support

The Kubernetes API can accept a valid NetworkPolicy even when the dataplane does not enforce it. Run **negative tests** and inspect flow logs. If negative tests still connect, "policy applied" carries no security meaning.

### 10.6. Confusing DNS Failures with TCP Failures

An app reporting **connection timeout** could have failed name resolution, received a wrong DNS IP, hit a Service without endpoints, hit blocked egress, or failed TCP/TLS. Diagnose layer by layer:

~~~text
Did DNS query succeed?
  ├─ No  → resolver, search domains, CoreDNS, upstream, NetworkPolicy/port 53
  └─ Yes → Is returned IP accurate and from a trusted source?
       ├─ No  → records, split-horizon, aliases, cache, service/endpoints
       └─ Yes → TCP/UDP egress, destination readiness, TLS identity, auth
~~~

## 11. DNS in CI/Builds and the Image Supply Chain

Pod runtimes are not the only consumers of DNS. Docker builds and CI runners resolve Git servers, package registries, container registries, and SBOM/scanning services. If **registry.example.com** resolves to a rogue endpoint, supply chain risk increases even if the final image runs under strong runtime policies.

**Controls:**

- Configure runners/BuildKit to use approved internal resolvers; inspect builder-specific DNS policies (**docker**, **docker-container**, and remote BuildKit drivers may differ from the Docker daemon).
- Enforce TLS/mTLS when fetching source, dependencies, and pushing images. Pin digests, checksums, and signatures where supported.
- Never switch to public DNS just to "fix broken builds" during internal upstream outages; fix the underlying network/zone issue.
- Restrict runner egress to approved Git/registry/pipeline endpoints; isolate untrusted builds.
- When signing images and generating SBOMs, record digests and real registry sources to mitigate tag-swapping or resolver tampering.
- When using mirrors/pull-through caches, track which mirror clients hit; DNS aliases never replace signature verification or registry policies.

Docker **--network** in **docker build** or BuildKit **RUN --network** can change build-step network scope depending on driver/frontend. Use offline/`none` modes for steps needing no downloads, verifying dependencies came from trusted sources.

## 12. DNS Monitoring, Alerting, and Investigation

### 12.1. Signals to Track

| Metric / Signal | Meaning | Alert Scenario |
| --- | --- | --- |
| DNS query rate | Queries over time by source or zone | Sudden spike above baseline |
| Latency p95/p99 | Resolver and upstream latency | App slowdown caused by resolver or upstream |
| SERVFAIL / timeout | Resolver failed to answer validly | CoreDNS/upstream outage, broken network policy |
| NXDOMAIN ratio | Non-existent domains | Bad search suffixes, domain generation, DNS tunneling |
| Cache hit/miss | Cache effectiveness and upstream load | Cache churn, new records, or GC |
| Domain length/entropy | Unusual domain shapes | Suspected data encoded in subdomains |
| Egress to 53/853/443 | Verify authorized resolvers and bypasses | Queries to unapproved resolvers |
| CoreDNS restarts / CPU / memory | DNS server health | Overload, OOM, config loop |
| Corefile and DNS Service changes | Configuration control | Unauthorized edits or out-of-change-request updates |

Exact Prometheus metric names in CoreDNS depend on version/plugins; common groups cover DNS requests, responses, duration, and forwarding. Never hardcode unverified metric names on a live cluster.

### 12.2. Incident Inspection Commands

~~~bash
# Check DNS component health.
kubectl -n kube-system get pod,svc,deploy

# If the cluster's Deployment is actually named coredns:
kubectl -n kube-system logs deployment/coredns --since=10m --tail=200

# Inspect Corefile for unexpected changes (read-only).
kubectl -n kube-system get configmap coredns -o yaml

# Check Pod events in the namespace under investigation.
kubectl -n dns-sec-lab-006 get events --sort-by=.lastTimestamp
~~~

The last command applies only while the lab namespace exists. Production uses actual namespaces/workload names. Do not turn on unrestricted cluster-wide CoreDNS query logging: DNS queries can contain hostnames, tenants, internal systems, or DNS tunneling payloads.

### 12.3. Distinguishing DNS Checks from Application Checks

| Tool | What Evidence It Gives | What It Does Not Prove |
| --- | --- | --- |
| **cat /etc/resolv.conf** | Nameserver and search/options as seen by Pod | That DNS server is running or egress policy is right |
| **nslookup/dig** | DNS answer from query tool | NSS ordering across all apps, TLS identity |
| **getent hosts** | Resolution via NSS where supported | That TCP/TLS connections succeed |
| **kubectl get svc/endpointslice** | Kubernetes-managed Services and endpoints | That nodes/dataplanes permit traffic |
| **kubectl describe networkpolicy** | Declared rules | That the CNI is actively enforcing |
| **CNI flow logs / egress logs** | Observed traffic paths | That the app verified TLS hostnames |
| **TLS client check** | Chain, hostname/SNI, identity per policy | That DNS records cluster-wide are unspoofed |

Always record timestamp, Pod ID, node, resolver IP, queried domain, answer/rcode, and relevant policies. Never log raw `Authorization` headers, tokens, or secrets into tickets.

## 13. Runbooks for DNS Poisoning, Bypass, or Disruption

### Scenario A — Suspected DNS Spoofing / Redirection

1. Identify queried name, returned IP, timestamp, Pod/node, resolver, where the app connected, and the TLS certificate received.
2. Check DNS responses via trusted internal resolvers and compare authoritative records; do not switch to unauthorized public resolvers.
3. Block workload access to suspicious destinations via egress policy/proxy and preserve evidence per incident procedures.
4. Audit **/etc/hosts**, **resolv.conf**, Docker network aliases, CoreDNS ConfigMap, Service/EndpointSlices, and DNS infrastructure changes.
5. If credentials were sent to a rogue server, revoke/rotate within exposure scope; audit app logs and secrets.
6. Restore trusted records/configs, restart/reschedule affected components via change management, and test TLS and DNS on a test node.
7. Document root cause, bypass path, and add detections for recurrence prevention.

### Scenario B — Widespread CoreDNS Timeouts / SERVFAIL

1. Inspect **kube-dns Service**, CoreDNS Pods, readiness, restarts, CPU/memory, and Deployment rollouts.
2. Determine whether failures affect only **.svc** names or external names too; if external-only, check upstreams, egress, forwarding, and DNS loops.
3. Inspect Pod resolver entries, NodeLocal DNSCache if present, and Pod-to-DNS network paths.
4. Correlate timing with NetworkPolicy, Corefile, node `resolv.conf`, CNI, or firewall changes.
5. Restore stable config or scale/reschedule CoreDNS per runbook; avoid blind rollbacks before identifying the cause.
6. Verify across multiple namespaces/nodes, covering internal and external queries, UDP and TCP where tools permit.
7. Review SLOs, capacity, caching, and alerts; avoid leaving DNS as a single point of failure under node load spikes.

### Scenario C — Detected DNS Tunneling

1. Identify the Pod/service account/namespace emitting long, high-entropy domains or unusual query rates.
2. Restrict egress to target resolvers/domains per policy, isolate the suspect workload, and preserve necessary logs.
3. Inspect in-container processes, image digest, recent changes, accessible tokens/secrets, and runtime events.
4. Determine potentially exfiltrated data; revoke credentials if compromise is indicated.
5. Add baseline-driven egress rules, FQDN/proxy policies, and detections; avoid blindly breaking DNS for the entire cluster.
6. Rebuild/redeploy from a verified image, strengthen runtime security, and monitor for recurrence.

**Distinguish carefully:** Unusual queries or high NXDOMAIN counts alone do not prove tunneling; dynamic app-generated IDs, bad search configs, or health checks can look similar. Correlate network flows, process lineage, and audits.

## 14. Secure DNS Implementation Checklist

### Resolver Design and Naming

- [ ] Mapped actual DNS paths across Docker, BuildKit, and every Kubernetes node/CNI.
- [ ] Inspected **/etc/resolv.conf**, search domains, **ndots**, and DNS IPs on live Pods.
- [ ] Internal resolvers and upstreams are allowlisted; split-horizon zones have clear owners.
- [ ] Production Pods cannot arbitrarily use public DNS or unreviewed `dnsPolicy` overrides.
- [ ] Short Service names/FQDNs, headless Services, and both IPv4/IPv6 are evaluated.

### Egress and Identity

- [ ] Default-deny NetworkPolicy verified with live negative tests.
- [ ] DNS rules target exact endpoints, opening both UDP/TCP 53 where required by architecture.
- [ ] Evaluated NodeLocal DNSCache, DNAT/Service IPs, and CNI behavior.
- [ ] Arbitrary DoH/DoT egress handled via proxies/firewalls/additional policies.
- [ ] Apps still verify TLS/mTLS and tokens; DNS answers are never treated as identity.
- [ ] Permissions to modify Docker network aliases, CoreDNS ConfigMap, and DNS Services are restricted.

### Availability and Observability

- [ ] CoreDNS/NodeLocal have appropriate capacity, replicas, and health checks.
- [ ] Metrics cover requests, SERVFAIL, NXDOMAIN, latency, cache, and saturation.
- [ ] Query logs have restricted access, retention limits, and sensitive-data filtering.
- [ ] SLOs and runbooks exist for outages, poisoning, misconfiguration, and tunneling.
- [ ] Resolver/Corefile/NetworkPolicy changes undergo review, staged rollout, and rollback planning.
- [ ] Positive/negative tests run across multiple namespaces/nodes rather than relying on YAML checks alone.

## 15. Case Study Exercise and Acceptance Rubric

**Context:** An application with API, PostgreSQL, and a payment service runs on Kubernetes. CoreDNS is healthy, yet the API intermittently times out calling **payments.example.net**. One developer proposes switching the Pod resolver to **8.8.8.8**; another proposes opening egress **0.0.0.0/0:53** for all Pods. The cluster runs NodeLocal DNSCache and production Pods have **ndots:5**.

**Tasks:**

1. Diagram the DNS path from API Pod → NodeLocal DNSCache → CoreDNS/upstream.
2. Gather **resolv.conf**, `kube-dns` Service IP, NodeLocal IP, CoreDNS ConfigMap, and timeout-window logs.
3. Isolate DNS lookup errors, TCP/TLS egress errors, and app timeouts using independent measurements.
4. Assess the impact of **ndots:5** on external FQDNs and internal Service names; propose tested adjustments.
5. Design a NetworkPolicy allowing only the actual resolver and app egress to the valid payment endpoint.
6. Propose controls against DoH/DoT bypasses; explain why L3/L4 NetworkPolicy is insufficient.
7. Propose DNS tunneling detection and incident handling if anomalous queries appear.
8. Present a staged rollout, positive/negative tests, and rollback plan in case the new DNS config breaks workloads.

### Acceptance Rubric

| Criterion | Required Evidence |
| --- | --- |
| Accurate diagram | Includes Pod DNS source and NodeLocal/CoreDNS path |
| Layer isolation | Table of DNS answers, TCP reachability, TLS identity, and app latency |
| Scoped policy | Exact DNS rules, UDP/TCP, and separate app egress |
| No accidental bypass | Tests unauthorized resolvers and DoH/DoT per threat model |
| Preserves service discovery | Internal Service/FQDN tests PASS |
| Minimizes name leakage | Reviews search domains, `ndots`, split-horizon forwarding |
| Operable | Clear SLOs/metrics/logging, rollback, and ownership |

### Self-Check Questions

1. Why does **127.0.0.11** commonly appear in Docker user-defined networks, and does it mean all queries go straight to the Internet?
2. How do **dnsPolicy: ClusterFirst**, **Default**, **None**, and **ClusterFirstWithHostNet** differ?
3. Why can allowing only UDP/53 cause some DNS queries to fail?
4. Why can a NetworkPolicy selecting CoreDNS Pods fail to fix DNS if the cluster runs NodeLocal DNSCache?
5. Why can **nslookup** and **getent hosts** produce different results?
6. How do DNSSEC and TLS address different trust layers?
7. If NetworkPolicy blocks public DNS resolvers on port 53 while permitting unrestricted outbound HTTPS, is DoH blocked?
8. Why does a successful DNS resolution not prove an application is allowed to access a database?
9. During a CoreDNS outage, why can a Pod still reach some IP addresses while failing to open hostname connections?
10. In Lab B, why must a **default-deny negative test** be run before concluding `allow-dns` policy took effect?

## 16. Key Takeaways

- **DNS is a routing and service discovery component, not proof of identity or authorization.** Applications still need TLS/mTLS and separate authorization controls.
- Docker user-defined networks commonly use embedded DNS **127.0.0.11**; Kubernetes commonly uses CoreDNS, optionally paired with NodeLocal DNSCache. **Always inspect the actual resolver address from inside the container/Pod.**
- Protect DNS with **trusted resolvers, search/`ndots` review, egress policies, scoped UDP/TCP 53, DoH/DoT controls, and auditing**.
- Standard Kubernetes NetworkPolicy has no built-in FQDN/DoH filtering and will not enforce without CNI support; **negative tests and flow evidence are mandatory**.
- A DNS change can affect builds, registries, secret access, and runtime across many nodes. Monitor availability, investigate spoofing/tunneling, and maintain clear rollback procedures.
