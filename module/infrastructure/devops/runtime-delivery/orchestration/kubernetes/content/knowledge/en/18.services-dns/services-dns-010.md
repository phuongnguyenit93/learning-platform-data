# In-Cluster DNS, Fully Qualified Names, and Namespace Search Scope

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling—practicing safe deployment, updating, monitoring, and troubleshooting under **desired state** and **safe operations**.

In the **Services and DNS** chapter, this lesson answers three common questions when a Pod needs to call another service:

1. Why does calling `http://api:8080` succeed in one namespace yet fail—or hit **a different Service**—in another namespace?
2. How does `api.orders.svc.cluster.local` differ from `api` and `api.orders`?
3. When DNS resolves an address successfully, why can HTTP/TCP still fail?

After this lesson, you will be able to:

- Explain the roles of **cluster DNS**, **Services**, **namespaces**, and DNS search paths in service lookup.
- Correctly use short Service names, namespaced names, and **fully qualified domain names (FQDNs)**.
- Read a Pod's `/etc/resolv.conf` to understand `nameserver`, `search`, and `options ndots`.
- Distinguish DNS behavior across **ClusterIP Services**, **headless Services**, **ExternalName Services**, and Pod hostname/subdomain names.
- Understand the effects of `dnsPolicy`, `dnsConfig`, `hostNetwork`, caching, and TTLs.
- Create two namespaces with same-named Services to test and verify name resolution scope in practice.
- Accurately diagnose domain name issues, DNS resolvers, EndpointSlices, backend ports, NetworkPolicies, and the dataplane without editing the wrong layer.

> **Practice Scope:** Examples assume a Linux Pod cluster with working DNS/CNI/service dataplane and `kubectl`. `cluster.local` is a **common default domain**, not a hard-coded constant across every cluster. Modifying commands run only in **dedicated authorized lab namespaces**—never alter CoreDNS, kube-proxy, CNI, or production node configs just to experiment.

## 1. What Problem Does DNS Solve in Kubernetes?

Pod IPs are not durable identities. Deployments create new Pods during rollouts, kubelet replaces failed Pods, or the scheduler moves workloads to different nodes; new Pods receive **different IPs**. Hardcoding Pod IPs in client config would force manual updates on every Pod churn event.

A `Service` gives a backend group a more stable network identity, typically with a **name and ClusterIP**. **Cluster DNS** lets applications call services by name instead of relying on Pod IPs.

```mermaid
flowchart LR
    A["Client Pod\nnamespace: frontend"]
    B["Pod resolver\n/etc/resolv.conf"]
    C["Cluster DNS\ntypically CoreDNS"]
    D["Service api\nnamespace: backend"]
    E["Service dataplane\nkube-proxy / eBPF equivalent"]
    F["EndpointSlice\nReady backend Pods"]
    G["Backend Pod 1\nIP may change"]
    H["Backend Pod 2\nIP may change"]
    A -->|"api.backend.svc.cluster.local"| B
    B -->|"DNS query"| C
    C -->|"A/AAAA or matching record"| A
    A -->|"TCP/HTTP to ClusterIP:port"| D
    D --> E --> F
    F --> G
    F --> H
```

The diagram separates **DNS lookup** from **traffic path**:

1. The client queries DNS for an address associated with a Service.
2. For a **ClusterIP Service**, DNS normally returns the Service's virtual IP.
3. The client connects to the Service IP and port.
4. The Service dataplane uses EndpointSlice backend state to forward traffic to an eligible Pod.
5. The application inside the backend Pod actually handles the request.

**Successful DNS does not prove the Service has Ready backends**, does not prove NetworkPolicies allow the connection, and does not prove the app returns HTTP 200. Always check all layers when debugging.

### 1.1. Namespaces Are Naming Scopes, Not Complete Network Isolation

Every Service is a namespaced object. Two namespaces can each have a Service named `api`:

```text
Service api in namespace frontend
Service api in namespace backend

Two separate objects with potentially different selectors, ClusterIPs, and backends.
```

Namespaces isolate names and resource management. They **do not automatically block network traffic**: a Pod in one namespace can still call a Service in another namespace if network routing and policies allow it.

### 1.2. What DNS **Does Not** Do

- DNS does not create Pods, Deployments, or EndpointSlices.
- DNS does not grant RBAC API permissions; a DNS lookup is not application authentication or authorization.
- DNS does not probe an application's HTTP port before returning a ClusterIP Service record.
- DNS is not a 90/10 traffic-splitting, retry, or circuit-breaking mechanism per request.
- DNS does not guarantee a Pod can only talk to Services inside its own namespace.
- DNS cannot fix a Service selector matching the wrong Pods.

## 2. Structure of a Service Name in the Cluster

For standard Service types, the full naming template is:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Example when the cluster domain is `cluster.local`:

```text
catalog-api.shop.svc.cluster.local
└───────┘ └──┘ └─┘ └───────────┘
 Service   NS  fixed  internal domain
```

Meaning of each component:

| Component | Example | Meaning |
| --- | --- | --- |
| Service name | `catalog-api` | `metadata.name` of the Service |
| Namespace | `shop` | `metadata.namespace` of the Service |
| `svc` | `svc` | DNS subdomain reserved for Services |
| Cluster domain | `cluster.local` | DNS suffix configured for the cluster |

The full name identifies **a specific Service** in the cluster within its domain. It **does not** pick a specific Pod, because backend Pods change over time.

### 2.1. Four Common Name Forms

From a Pod running in namespace `shop` when the cluster domain is `cluster.local`:

| Name Written by User | Typical Resolver Behavior | When Appropriate |
| --- | --- | --- |
| `catalog-api` | Searches same namespace `shop` via search path | Internal calls within the same namespace |
| `catalog-api.shop` | Expands to Service in namespace `shop` via search path | Explicitly specifying namespace while still relying on search path |
| `catalog-api.shop.svc` | Expands further with cluster domain | Explicitly qualifying the `svc` branch |
| `catalog-api.shop.svc.cluster.local` | Full Service name labels in default domain | Explicit target configuration |
| `catalog-api.shop.svc.cluster.local.` | **Absolute DNS name** with trailing dot | Bypassing all search suffix expansion |

**Distinguishing "looks full" from "absolute":** `catalog-api.shop.svc.cluster.local` includes all Service labels, yet many resolver libraries still try search suffixes first depending on `ndots` and how they are invoked. A **trailing dot `.`** marks an absolute (root-terminated) DNS name.

Never treat `cluster.local` as guaranteed across every cluster. With a custom domain such as `corp.internal`, the template becomes `catalog-api.shop.svc.corp.internal`.

### 2.2. Why Doesn't a Short Name Carry the Service's Namespace?

The short name `catalog-api` has only one label. The Pod's resolver appends search domains to turn it into a name inside the current namespace:

```text
catalog-api
    |
    v
catalog-api.shop.svc.cluster.local
```

It **does not search every namespace in the cluster** and never picks a random Service cluster-wide. The caller's current namespace, search domains, and DNS client behavior decide which name is tried first.

### 2.3. Calling Across Namespaces

Suppose the client runs in namespace `frontend` and the backend runs in namespace `payments`:

```text
# Normally looks up a payments Service inside frontend if one exists:
payments

# Explicitly targets the payments namespace:
payments.payments

# Full name under default domain:
payments.payments.svc.cluster.local

# Absolute DNS name, no further suffix expansion:
payments.payments.svc.cluster.local.
```

`payments.payments` works if a Service named `payments` truly exists in namespace `payments`. In practice, choose clearer names if matching two-part names creates confusion.

**Design rule:** for cross-namespace calls, specify at minimum the **target namespace**. For multi-cluster/multi-domain systems or where ambiguity must be eliminated, use an appropriate FQDN and manage the cluster domain consistently.

## 3. Namespace Search Scope in `/etc/resolv.conf`

Kubernetes and kubelet configure Pod DNS via `dnsPolicy`, cluster/node settings, and `dnsConfig`. Inside a container, a key file to inspect is:

```bash
cat /etc/resolv.conf
```

A **typical example**, not fixed output:

```text
nameserver 10.96.0.10
search shop.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

In this example:

- `nameserver 10.96.0.10`: DNS server IP where the Pod resolver sends queries—usually the cluster DNS Service IP, or a local NodeLocal DNSCache IP if the platform uses node-level caching.
- `search shop.svc.cluster.local ...`: ordered list of domain suffixes tried when resolving relative names.
- `options ndots:5`: common resolver option controlling the **order** of trying search suffixes vs. querying a dotted name directly.

Never assume `nameserver` on your cluster equals the example IP. Always inspect the file inside an actual Pod.

### 3.1. Search Path with a Single-Label Name

If a client Pod in namespace `shop` queries `catalog-api`, the resolver typically tries:

```text
catalog-api.shop.svc.cluster.local
catalog-api.svc.cluster.local
catalog-api.cluster.local
catalog-api                     (as-is if previous lookups yield nothing)
```

Exact ordering and handling of intermediate DNS responses depend on the resolver, libc, application, `ndots`, record type, and DNS policy. This is a **typical logical sequence**, not a guarantee that every implementation emits exactly these four queries in order.

If Service `catalog-api` exists in `shop`, the first lookup succeeds. If it does not exist in `shop`, the resolver **never iterates through all other namespaces** to "find the right Service."

### 3.2. Search Path with a Namespaced Name

Suppose a client in `frontend` queries `catalog-api.shop`. Under `ndots:5`, because the string has fewer than five dots, the resolver typically tries search suffixes first:

```text
catalog-api.shop.frontend.svc.cluster.local
catalog-api.shop.svc.cluster.local        (desired match)
... additional suffixes if still unresolved
```

Thus `catalog-api.shop` works across namespaces **via the DNS search path**, not because Kubernetes invented special non-DNS syntax.

**Implication:** two-label names remain dependent on resolver search config. When collisions or custom search domains exist, prefer FQDNs.

### 3.3. Meaning of `ndots:5`

In many Pods, `options ndots:5` tells the resolver that any name with **fewer than five dots** should be queried with each search suffix before trying the name as-is. For example:

```text
example.com                  # 1 dot
api.shop.svc.cluster.local   # 4 dots
```

Both are expanded through the search domains before querying directly. This is why workloads making heavy external DNS calls can generate extra DNS queries and latency.

For:

```text
api.shop.svc.cluster.local.
```

the trailing dot tells standard resolvers to treat it as an **absolute name**, skipping search expansion.

Never blindly drop `ndots` to 1 across all Pods just because you see extra DNS queries: doing so can alter resolution order for short Service names, partial internal names, or discovery tools. Measure query volume/latency and test in staging first.

### 3.4. FQDNs and DNS in URLs

Both URLs below can be valid when the cluster domain is `cluster.local`:

```text
http://catalog-api.shop.svc.cluster.local:8080/
http://catalog-api.shop.svc.cluster.local.:8080/
```

In the second URL, the trailing dot belongs to the **DNS hostname**, not the port. Some HTTP clients, TLS certificate matchers, proxies, and apps handle trailing dots in `Host`/SNI differently; therefore:

- Use an FQDN without a trailing dot when compatibility with existing hostnames and certificates is required, keeping in mind search suffixes may still run.
- If using a trailing dot to suppress search expansion, test it **against your exact client/runtime** rather than assuming every HTTP/TLS stack behaves identically.
- TLS still enforces certificate name and identity checks; DNS returning the right IP does not mean certificates match the called name.

## 4. Where Does Cluster DNS Run?

In many clusters, **CoreDNS** provides internal DNS via a Deployment and DNS Service, commonly in `kube-system`. That Service is often named `kube-dns` for compatibility, though exact names and installation layouts vary across distributions.

```mermaid
flowchart TB
    Client["Container inside Pod"]
    Resolver["/etc/resolv.conf\nnameserver, search, ndots"]
    DNS["Cluster DNS Service\nCoreDNS or equivalent"]
    API["Kubernetes API\nService/EndpointSlice/Pod metadata"]
    Ext["Upstream DNS\nfor off-cluster names"]
    Client --> Resolver --> DNS
    API -->|"Watch/reconcile via plugin"| DNS
    DNS -->|"Forward when appropriate"| Ext
```

CoreDNS typically uses the `kubernetes` plugin to serve internal cluster records and forwards external queries to upstream resolvers. In some environments, **NodeLocal DNSCache** intercepts DNS queries on each node to cache and forward, reducing load and latency. Thus, `nameserver` inside a Pod may be:

- The DNS Service's ClusterIP.
- A node-local IP managed by NodeLocal DNSCache.
- A custom resolver when `dnsPolicy`/`dnsConfig` is customized.

### 4.1. Not Every DNS Error Is a CoreDNS Outage

Lookups can fail because:

1. The Pod uses an incompatible `dnsPolicy`, pointing to the wrong nameserver.
2. The target Service does not exist or the namespace/name is misspelled.
3. An egress NetworkPolicy blocks TCP/UDP 53 to DNS.
4. CNI/node networking is broken and cannot reach the DNS Service or cache.
5. CoreDNS is NotReady, overloaded, or misconfigured.
6. Upstream DNS is unresponsive (normally affecting **external names**, not internal Service records).
7. Client-side resolvers or caches hold stale results or negative caches.

Identify **which exact name fails**, **which Pods**, **which namespace**, **which DNS server**, and **whether the failure is NXDOMAIN, timeout, or SERVFAIL** before touching control-plane components.

### 4.2. Inspecting DNS Resources Within Authorized Permissions

```bash
kubectl get services -n kube-system
kubectl get deployments -n kube-system
kubectl get pods -n kube-system -o wide
```

Identify the actual DNS components from resources present in your cluster. Only after identifying the DNS Deployment/Service and verifying read permissions should you inspect its `describe`/logs. Never restart CoreDNS or delete production DNS Pods just because one app called a misspelled FQDN.

## 5. DNS Records Across Service Types

### 5.1. Standard ClusterIP Service

Given:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

`inventory.shop.svc.cluster.local` normally has:

- An **A record** for the IPv4 ClusterIP when the Service uses IPv4.
- An **AAAA record** for the IPv6 ClusterIP when the Service uses IPv6.
- Both address families if the Service/cluster is configured for dual-stack.

Key point: ClusterIP Service DNS returns the **ClusterIP**, **not** Pod IPs. The Service dataplane handles forwarding to endpoints after the client connects.

### 5.2. Headless Service: No ClusterIP

A headless Service sets:

```yaml
spec:
  clusterIP: None
  selector:
    app: inventory
```

For a **selector-based** headless Service, DNS typically returns the **endpoint addresses** directly instead of a single ClusterIP. This fits clients needing per-peer/Pod discovery, such as StatefulSets or distributed systems.

However:

- Unready endpoints may be excluded from DNS answers unless `publishNotReadyAddresses` and DNS policies say otherwise.
- DNS responses can return multiple addresses; apps must choose and retry endpoints themselves.
- DNS caches/TTLs may temporarily retain replaced Pod IPs.
- Headless **does not provide ClusterIP-style connection load balancing** for clients.

### 5.3. `publishNotReadyAddresses` and Peer Discovery

Some apps require Pods to discover each other **before passing readiness probes**. Operators can configure:

```yaml
spec:
  clusterIP: None
  publishNotReadyAddresses: true
```

This lets unready endpoints be published for peer discovery. It **does not fix** broken liveness/readiness probes and does not guarantee backends are ready for HTTP traffic.

On normal frontend Services, enabling this just to make DNS return records sends clients to uninitialized Pods. Use it only when application protocols specifically require it.

### 5.4. ExternalName Service

An `ExternalName` Service declares:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: third-party-api
  namespace: shop
spec:
  type: ExternalName
  externalName: api.example.net
```

Under standard cluster DNS, the Service name resolves as a **CNAME** to `api.example.net`. It **does not** create a ClusterIP proxy, auto-generate EndpointSlices from Pod labels, or open TCP connections on your behalf.

Apps still connect directly to the target hostname subject to DNS, network policies, TLS/certificates/SNI, and firewalls. Exercise caution using `ExternalName` with HTTP/TLS because the Service alias name differs from the hostname the backend expects.

### 5.5. Quick Comparison Table

| Service Type | DNS Typically Points To | How Backends Are Selected? | Key Checks |
| --- | --- | --- | --- |
| Selector-based ClusterIP | ClusterIP A/AAAA | Controller-managed EndpointSlices; dataplane picks backend | Selector, Ready endpoints, ports, proxy |
| Selector-based Headless | Eligible endpoint/Pod A/AAAA | DNS discovery; client handles addresses | Readiness, TTL, peer discovery, client retries |
| ExternalName | CNAME to configured hostname | No ClusterIP or Pod selector backends | External DNS, SNI/TLS, network egress |
| Selectorless Service | ClusterIP or headless per spec | Separate EndpointSlices managed by operator/controller | Do not expect Pod labels to auto-populate backends |

DNS records are one part of **discovery**; they do not replace readiness/endpoint checks or network policies.

## 6. SRV Records and Named Service Ports

DNS serves more than A/AAAA. When a Service has **named ports**, Kubernetes DNS can serve **SRV records** enabling clients to discover both hostname and port for a service/protocol.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: data
spec:
  selector:
    app: database
  ports:
    - name: postgres
      protocol: TCP
      port: 5432
      targetPort: 5432
```

Corresponding SRV query name under the default cluster domain:

```text
_postgres._tcp.database.data.svc.cluster.local
```

For a ClusterIP Service, SRV results point to the Service hostname and port `5432`. For a selector-based headless Service with proper hostnames, SRV records point to individual Pod/backend names and ports, enabling protocol-level peer discovery.

**Rule:** do not assume `_postgres._tcp` exists unless the Service port explicitly sets `name: postgres` and the matching protocol. Use a tool supporting SRV queries (such as `dig -t SRV` or `nslookup -type=SRV` if supported); BusyBox `nslookup` may not support all flags on every image.

## 7. Pod Hostname, Subdomain, and StatefulSet DNS

Beyond Service names, Kubernetes supports Pod-level `hostname` and `subdomain` fields.

### 7.1. `hostname` and `subdomain`

A Pod can declare:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: database-0
  namespace: data
spec:
  hostname: database-0
  subdomain: database-headless
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

This is an **illustrative** manifest lacking real database Services/storage/config. When a matching headless Service named `database-headless` exists in namespace `data` and DNS readiness conditions are met, a record is published following:

```text
database-0.database-headless.data.svc.cluster.local
└────────┘ └────────────────┘ └──┘ └─┘ └───────────┘
 hostname      subdomain       NS  svc    domain
```

Do not assume a Pod named `database-0` automatically gets such a DNS record without a **matching headless Service** and `hostname`/`subdomain` configuration.

### 7.2. StatefulSet and Stable Identities

A StatefulSet typically pairs:

- `spec.serviceName` pointing to a **headless Service**.
- Stable ordinal Pod names such as `db-0` and `db-1`.
- Peer DNS names like `db-0.db-headless.data.svc.cluster.local` when configured properly.
- Per-ordinal PVCs, independent of Pod IP changes across rescheduling.

A Pod having a stable name/identity **does not mean its Pod IP is immutable**. Peer DNS lets callers reconnect by name once endpoints update, yet apps must still handle DNS caching, reconnects, and failover.

### 7.3. Pod IP-Based DNS: Avoid Relying on It Unless Needed

Some cluster DNS setups also serve records derived from **dash-separated Pod IPs**, e.g., under `pod.<cluster-domain>`. However, record scope, format, and plugin flags depend on the DNS implementation; some Pod-IP records are disabled by default.

For normal applications, prefer **Service DNS**. For stateful peer discovery, prefer explicit StatefulSet/headless Service identities rather than constructing URLs from Pod IPs.

## 8. `dnsPolicy`, `dnsConfig`, and `hostNetwork` Pods

A Pod's DNS behavior also depends on `spec.dnsPolicy`.

| `dnsPolicy` | Primary Meaning | Caution |
| --- | --- | --- |
| `ClusterFirst` | Prefers cluster DNS for internal names, forwards external names | Typical default; `hostNetwork` has an important exception |
| `ClusterFirstWithHostNet` | Uses cluster DNS for Pods running `hostNetwork: true` | Needed when a hostNetwork Pod still requires Service discovery |
| `Default` | Inherits node resolver config per kubelet | Node DNS normally cannot resolve short/cluster Service names |
| `None` | Ignores base cluster DNS; relies strictly on `dnsConfig` | Must supply valid nameservers/search/options; easy to misconfigure |

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

This snippet shows the right DNS policy for a `hostNetwork` Pod; **never** enable `hostNetwork` on a workload just to work around a DNS issue. `hostNetwork` alters node networking, security exposure, port collisions, and observability.

### 8.1. Custom DNS Settings

When a specific Pod needs custom resolver tuning:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-dns-example
  namespace: shop
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

This is an **example setting `ndots`**, not a blanket default for every app. Changing `dnsConfig.options` affects resolver libraries and query counts, so test same-namespace, cross-namespace, external domains, and TLS afterward.

When using `dnsPolicy: None`, you must configure `dnsConfig.nameservers` and appropriate options; leaving them empty will not restore cluster DNS automatically.

### 8.2. Why Editing `/etc/resolv.conf` Inside a Container Does Not Persist

The resolver file is generated and managed by kubelet and the container runtime from Pod spec/policy. Editing it inside a running container (even if permitted) does not change **desired state**: when the Pod is recreated, configuration reverts to the Pod template.

Fix `spec.dnsPolicy`/`spec.dnsConfig` in the Deployment/StatefulSet/Job template (or cluster config if authorized) and commit changes to GitOps/Helm/Operator sources.

## 9. Caching, TTL, and Application Resolver Behavior

Even after CoreDNS and EndpointSlices update, clients do not necessarily re-query DNS for **every** connection:

- OS or library resolvers cache positive and negative (NXDOMAIN) answers.
- Java, Go, glibc, musl, HTTP runtimes, and discovery SDKs differ in lookup and caching policies.
- Apps hold HTTP keep-alive connections or connection pools without re-resolving while sockets stay open.
- DNS servers/caches enforce TTLs and policies; headless endpoint IPs can stay stale for the TTL duration.
- Updating a DNS record does not migrate existing open connections to a new backend.

### 9.1. Interpreting DNS Lookups at a Point in Time

Steps:

1. Check current Service and EndpointSlice state.
2. Query DNS from **the exact failing namespace and Pod**, not just your laptop.
3. Compare lookups of the short name, namespaced name, and FQDN.
4. Read `/etc/resolv.conf`.
5. If DNS returns the right IP yet the app still hits an old IP, inspect DNS caching, connection pools, and app lifecycle.

**A passing `nslookup` does not prove the app's runtime resolver cleared its old cache.** Conversely, a minimal `nslookup` binary may behave differently from the `getaddrinfo` calls used by the application; always cross-check with actual connections.

### 9.2. Dual-Stack and A/AAAA

On IPv4/IPv6 dual-stack clusters, a Service may publish one or both IP families. Clients may try AAAA before A or vice versa depending on runtime/resolver; NetworkPolicies and CNI must also support whichever IP family the connection picks.

If DNS returns both A and AAAA while only one family has a working network path, symptoms appear as **slow or intermittent connections**, not a broken Service selector. Check `Service.spec.ipFamilies`/`clusterIPs` and network policies before changing DNS.

## 10. Lab — Two Namespaces with Identical Service Names

Lab goal: observe clearly that the short name `echo` resolves in the **client Pod's** namespace, whereas `echo.dns-lab-server` reaches the **other** namespace.

### 10.1. Scope and Prerequisites

The lab deploys:

- Namespace `dns-lab-server`: Deployment `echo` and Service `echo`, returning `from=dns-lab-server`.
- Namespace `dns-lab-client`: its own Deployment `echo` and Service `echo`, returning `from=dns-lab-client`.
- Pod `dns-client` in `dns-lab-client` to test DNS lookups and HTTP calls.

Both backends run simple BusyBox `httpd` on port 8080. There are no databases, Secrets, PVCs, `hostPath` mounts, or node privileges. Image `busybox:1.36` is illustrative; verify approved registries/architectures/images in your environment.

Verify the target cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create deployments.apps -n default
kubectl auth can-i create services -n default
```

**Important:** ensure these two namespaces are **not already used by another team** before creating them:

```bash
kubectl get namespace dns-lab-server
kubectl get namespace dns-lab-client
```

When both return `NotFound` and you have permission, create your **own** namespaces:

```bash
kubectl create namespace dns-lab-server
kubectl create namespace dns-lab-client
```

If either name already exists, pick unique lab namespace names and update **all namespace references in manifests and commands**. Never reuse or delete another user's namespace.

### 10.2. Create the Multi-Resource Manifest

Create `dns-namespace-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: dns-lab-server
  labels:
    app: echo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'from=dns-lab-server\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            tcpSocket:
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
  name: echo
  namespace: dns-lab-server
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: dns-lab-client
  labels:
    app: echo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'from=dns-lab-client\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            tcpSocket:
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
  name: echo
  namespace: dns-lab-client
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: dns-lab-client
  labels:
    app: dns-client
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

The two Services both named `echo` **do not collide** because they live in separate namespaces. Both Deployments select `app=echo`, yet each Service matches Pods **only inside its own namespace** without mixing Pods across namespaces.

### 10.3. Validate and Apply

**Create the namespaces first** as in Section 10.1 before running server-side dry-run for resources targeting them:

```bash
kubectl apply --dry-run=server -f dns-namespace-demo.yaml
kubectl apply -f dns-namespace-demo.yaml

kubectl rollout status deployment/echo \
  -n dns-lab-server --timeout=180s
kubectl rollout status deployment/echo \
  -n dns-lab-client --timeout=180s

kubectl wait --for=condition=Ready pod/dns-client \
  -n dns-lab-client --timeout=120s

kubectl get services,pods -n dns-lab-server -o wide
kubectl get services,pods -n dns-lab-client -o wide
```

**Do not proceed if either Deployment is not Ready:** inspect `describe pod`, image pulls, resource quotas, CNI, and Events. An HTTP failure caused by unready backends does not demonstrate DNS scope.

### 10.4. Inspect the Client Pod's Resolver

```bash
kubectl exec -n dns-lab-client dns-client -- \
  cat /etc/resolv.conf
```

Look for:

```text
search dns-lab-client.svc.cluster.local svc.cluster.local cluster.local ...
options ndots:5
```

These lines are **examples** for the default cluster domain. If your real cluster domain differs from `cluster.local`, substitute the actual suffix in the FQDN queries below.

Inside namespace `dns-lab-client`, the short name `echo` expands via the search path to:

```text
echo.dns-lab-client.svc.<cluster-domain>
```

### 10.5. Call Short Name: Must Reach Same-Namespace Service

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo:8080/
```

Expected once backends are Ready:

```text
from=dns-lab-client
```

This confirms calling the short name from the client Pod hits the **Service in the current namespace**. It **does not** search all `echo` Services cluster-wide or prefer `dns-lab-server` just because that namespace contains the word "server."

### 10.6. Call Namespaced Name: Must Reach the Other Namespace's Backend

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

Expected:

```text
from=dns-lab-server
```

`echo.dns-lab-server` expands via the search domains to the Service in namespace `dns-lab-server`. This is the core distinction of the lab.

Test the FQDN with the default cluster domain:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server.svc.cluster.local:8080/
```

If the cluster uses a custom domain, replace `cluster.local` with the real domain. FQDNs make both namespace and the `svc` branch explicit.

### 10.7. Compare DNS Lookups Against HTTP Responses

```bash
kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo

kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.dns-lab-server.svc.cluster.local

kubectl get svc echo -n dns-lab-client -o wide
kubectl get svc echo -n dns-lab-server -o wide
```

Compare the returned IP with **each Service's `CLUSTER-IP`**. For IPv4 ClusterIP Services, DNS returns the Service's VIP, not a Pod IP.

**Caution:** BusyBox `nslookup` and `wget` do not necessarily invoke identical resolver code paths or search expansion across all images. If `nslookup echo` prints unexpected output while `wget http://echo:8080` succeeds, inspect the tool's behavior, `/etc/resolv.conf`, and actual DNS queries before concluding DNS is broken.

### 10.8. What Happens for a Nonexistent Namespace?

Use only harmless test names in the lab:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.namespace-khong-ton-tai.svc.cluster.local
```

When the cluster domain is `cluster.local`, this name has no DNS record and normally returns **NXDOMAIN** (adjust domain if customized). Depending on resolver/search domains, extra lookups may run; the takeaway is that Kubernetes **never falls back to an `echo` Service in another namespace** when the specified namespace does not exist.

### 10.9. Test That DNS Still Resolves When No Backends Exist

To separate DNS discovery from serving availability, optionally **only on the lab Deployment**:

```bash
kubectl scale deployment/echo -n dns-lab-server --replicas=0

kubectl get pods -n dns-lab-server
kubectl get endpointslices -n dns-lab-server \
  -l kubernetes.io/service-name=echo -o yaml

kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.dns-lab-server.svc.cluster.local
```

For a ClusterIP Service, DNS still returns the **ClusterIP** even with zero usable backends. When calling HTTP:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

the command is expected to **fail or time out**, depending on the dataplane. That is **not** a DNS failure.

Restore immediately:

```bash
kubectl scale deployment/echo -n dns-lab-server --replicas=1
kubectl rollout status deployment/echo \
  -n dns-lab-server --timeout=180s

kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

**Never repeat this experiment on a production Service**, because scaling to 0 causes an outage.

### 10.10. Clean Up Within Scope

```bash
kubectl delete -f dns-namespace-demo.yaml

# Delete both namespaces ONLY if you created them exclusively and no data needs keeping.
kubectl delete namespace dns-lab-server
kubectl delete namespace dns-lab-client
```

Never delete shared namespaces or namespaces containing other Pods, PVCs, or Secrets. If you used custom namespace names, update cleanup commands accordingly so you never delete someone else's namespace matching the example names.

## 11. Workflow for Diagnosing Cluster DNS Failures

Always start from the **failing client Pod**, because DNS resolution depends on its namespace, `dnsPolicy`, node, and application.

### Step 1 — Record the Exact Queried Name and Real Namespace

```bash
kubectl config current-context
kubectl get pod CLIENT_POD -n CLIENT_NAMESPACE -o wide
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  cat /etc/resolv.conf
```

Note:

- Which namespace is the client Pod in?
- What `dnsPolicy` does it use, and does it have `hostNetwork`?
- Is the app calling `api`, `api.backend`, or an FQDN?
- What are the actual `search` and `ndots` values?
- Which `nameserver` is configured?

**Never debug cluster DNS solely by running `nslookup` from your laptop**, because your laptop does not share the cluster DNS or Pod namespace.

### Step 2 — Confirm the Target Service Exists

```bash
kubectl get svc SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl describe svc SERVICE_NAME -n TARGET_NAMESPACE
```

Verify Service name, namespace, type, `clusterIP/clusterIPs`, ports, `targetPort`, selector, and traffic policies. If the Service object does not exist, CoreDNS cannot serve internal records for a nonexistent Service.

### Step 3 — Distinguish NXDOMAIN, Timeout, and SERVFAIL

| Response | Typical Meaning | Investigation Path |
| --- | --- | --- |
| **NXDOMAIN** | Queried DNS name does not exist per resolver | Check spelling, namespace, cluster domain, search suffixes, and Service existence |
| **SERVFAIL** | DNS server failed to process the query | Check CoreDNS/upstream, logs, CNI/DNS Service, config |
| **Timeout / no servers could be reached** | Client received no DNS reply within timeout | Check `nameserver`, egress NetworkPolicy, TCP/UDP 53, DNS Service / NodeLocal cache |
| **A/AAAA record** returned | Address resolved | Move on to check Service backends, routing, ports, and policies |
| **CNAME** returned | Alias requires further resolution | Check `ExternalName`, external DNS, and TLS hostname |

Never assume every `wget: bad address` message means NXDOMAIN. Client messages often lump timeouts, unreachable resolvers, and nonexistent names together. Compare DNS tool output against `/etc/resolv.conf` and the Service spec.

### Step 4 — Check EndpointSlices and Readiness If DNS Resolves

```bash
kubectl get pods -n TARGET_NAMESPACE -o wide --show-labels
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
```

For selector-based ClusterIP Services, DNS still works when EndpointSlices are empty. Read:

- `Service.spec.selector` and same-namespace Pod labels.
- `EndpointSlice.endpoints[].addresses`, `targetRef`, and `conditions.ready`.
- Pod readiness, `terminating`, and `publishNotReadyAddresses` if set.
- Backend port resolved from `targetPort`.

If Pods are unready, fix the app/readiness rather than carelessly enabling `publishNotReadyAddresses` on a web Service "just to get DNS."

### Step 5 — Separate DNS Bugs from NetworkPolicy / Dataplane Bugs

Seeing:

```text
nslookup api.backend.svc.cluster.local  -> 10.96.10.20
wget http://api.backend:8080/           -> timeout
```

**does not prove DNS is broken.** Possible causes include zero Ready endpoints, port mismatch, CNI/kube-proxy/eBPF faults, blocking NetworkPolicies, or an app not listening.

Inspect within permissions:

```bash
kubectl get networkpolicies -n CLIENT_NAMESPACE
kubectl get networkpolicies -n TARGET_NAMESPACE
kubectl get pods -n TARGET_NAMESPACE -o wide
kubectl describe pod BACKEND_POD -n TARGET_NAMESPACE
```

If a policy blocks egress TCP/UDP 53, **DNS queries** fail. If DNS queries pass while ingress to backends is blocked, **DNS succeeds yet HTTP fails**. Never delete a production NetworkPolicy just to "prove" a hypothesis; follow approved change procedures.

### Step 6 — Determine Failure Scope

| Scope | Priority Suspects |
| --- | --- |
| Only one Pod fails while others in same namespace work | `dnsPolicy`/`dnsConfig`, resolver/app cache, specific Pod/node |
| Every Pod in one namespace resolves short names wrong | Search path / namespace confusion, Service name collision, shared Pod template |
| Pods on one node repeatedly time out DNS | NodeLocal DNSCache, CNI/node networking, kubelet DNS config |
| Internal names work while Internet names fail | Upstream/forwarder DNS, firewall, network egress |
| FQDNs work while short names fail | Search domains, `ndots`, resolver behavior, namespace |
| DNS returns ClusterIP yet TCP fails | Endpoints, Service dataplane, app port, NetworkPolicy |
| Headless returns old Pod IP | EndpointSlice update lag, DNS TTL/cache, Pod readiness/termination |
| Java/Go app fails while `nslookup` succeeds | Runtime DNS cache/resolver, connection pool, DNS timeout policy |

## 12. Common Configuration Mistakes

### 12.1. Hardcoding `cluster.local` Across Every Environment

**Mistake:** environment A's manifest hardcodes `api.backend.svc.cluster.local`, while cluster B uses a different domain.

**Fix:** parameterize target names per environment, read the actual search path/cluster domain, and inject via deployment config. Never assume every cluster uses `cluster.local` simply because examples do.

### 12.2. Calling Short Names Across Namespaces

**Mistake:** a Pod in `frontend` calls `database` when the real Service lives in `data`—or worse, `frontend` also has a `database` Service pointing to a different backend.

**Fix:** specify `database.data` or FQDN `database.data.svc.<cluster-domain>`, and enforce application authn/authz so callers cannot accidentally access sensitive data in the wrong Service.

### 12.3. Assuming DNS Is a Security Boundary

**Mistake:** "Short names only search the local namespace, so Pods cannot call Services in other namespaces."

**Reality:** DNS only resolves names. Cross-namespace connectivity is governed by routing, NetworkPolicies, service/mesh policies, and the application. Any Pod can call another namespace's Service by FQDN if policies permit.

### 12.4. Using `dnsPolicy: Default` While Expecting Kubernetes Search Paths

**Mistake:** a Pod inherits node DNS lacking `<namespace>.svc.<cluster-domain>`, yet the app still calls `http://api:8080`.

**Fix:** inspect the Pod spec; use `ClusterFirst` or platform-appropriate DNS settings. With `hostNetwork`, use `ClusterFirstWithHostNet` instead of manually editing `/etc/resolv.conf`.

### 12.5. Enabling `publishNotReadyAddresses` to Fix a Broken HTTP Service

**Mistake:** Pods are NotReady, so someone sets `publishNotReadyAddresses` so DNS publishes unready endpoints and assumes the app is fixed.

**Fix:** diagnose the readiness probe, startup, ports, and dependencies. Only use publish-not-ready when the app genuinely needs peer discovery during bootstrap.

### 12.6. Changing `ndots` Without Testing

**Mistake:** seeing many DNS queries, setting `ndots:1` globally to "optimize," accidentally changing resolution order for internal names.

**Fix:** measure DNS QPS/latency and trace real lookups; test short names, namespaced names, FQDNs, external domains, and TLS in staging before rolling out.

### 12.7. Counting DNS Records to Count Backends

**Mistake:** a ClusterIP Service returns one A record so someone thinks only one Pod exists, or headless returns two A records so someone assumes exactly two Pods exist.

**Fix:** for ClusterIP, inspect EndpointSlices; for headless, cross-check endpoints/Ready, TTLs, caching, and IP families. A DNS response is not a complete snapshot of workload replicas.

### 12.8. Believing Passing `nslookup` Guarantees App Connectivity

**Mistake:** ignoring app ports, mTLS, NetworkPolicy, endpoint readiness, and runtime DNS caching.

**Fix:** test real requests from the failing Pod; inspect the exact DNS response, TCP connect, TLS handshake, HTTP status, and app logs.

## 13. Safe DNS Operations Checklist

- [ ] Verified **right kubeconfig context** and both client and target Service namespaces.
- [ ] Read `Service.metadata.name`, `metadata.namespace`, `type`, and `clusterIP/clusterIPs`.
- [ ] Used `<service>.<namespace>.svc.<cluster-domain>` properly without hardcoding the wrong cluster domain.
- [ ] Understood short names expand using the **client Pod's namespace**, never scanning all namespaces.
- [ ] Inspected `/etc/resolv.conf` (`nameserver`, `search`, `ndots`) inside the failing Pod.
- [ ] Checked `dnsPolicy`, `dnsConfig`, and `hostNetwork` when non-default DNS behavior is suspected.
- [ ] Distinguished multi-label FQDNs from **absolute** DNS names with a trailing dot.
- [ ] Tested both DNS lookups and actual HTTP/TCP connections from the right namespace.
- [ ] Distinguished ClusterIP A/AAAA, headless endpoint addresses, ExternalName CNAME, and SRV records.
- [ ] For headless/StatefulSets, checked Pod hostname/subdomain, readiness, and `publishNotReadyAddresses`.
- [ ] When DNS works yet connections fail, inspected Service selector, EndpointSlices, Pod Ready, `targetPort`, and traffic policies.
- [ ] Checked ingress/egress NetworkPolicies, TCP/UDP 53, and CNI/dataplane where relevant.
- [ ] Accounted for caching, TTLs, and connection pooling rather than trusting a single `nslookup` snapshot.
- [ ] Avoided restarting CoreDNS, deleting NetworkPolicies, or editing node configs without evidence and runbooks.
- [ ] Tested DNS config / Service name edits against TLS, app resolvers, and GitOps/Helm sources.
- [ ] Monitored DNS failure rates, lookup latency, NXDOMAIN/SERVFAIL, DNS service health, and app-level errors.

## 14. Self-Check Questions

1. Why can Pod IPs change while a Service remains callable via a stable name?
2. What is the typical FQDN form for Service `api` in namespace `orders`?
3. Must every Kubernetes cluster use `cluster.local` as its cluster domain?
4. When a Pod in namespace `frontend` calls `api`, which namespace does the resolver search first?
5. If both `frontend` and `orders` have a Service named `api`, how do `api` and `api.orders` differ from a client in `frontend`?
6. Why can `api.orders.svc.cluster.local` still undergo search-suffix attempts under `ndots:5`, and what does a trailing dot do?
7. What roles do `nameserver`, `search`, and `ndots` play in `/etc/resolv.conf`?
8. For a ClusterIP Service, does the A record normally point to the ClusterIP or to individual Pod IPs?
9. For a headless Service, which addresses does DNS normally return?
10. Is `ExternalName` a DNS alias or a TCP reverse proxy to backends?
11. What record type is `_http._tcp.api.orders.svc.cluster.local`, and when can it be queried?
12. Which components are required for a Pod to get a DNS record like `db-0.db-headless.data.svc.cluster.local`?
13. What need does `publishNotReadyAddresses: true` serve, and what risk arises if used on normal APIs?
14. How does `ClusterFirstWithHostNet` differ in purpose from `ClusterFirst`?
15. If `nslookup` for a ClusterIP Service succeeds yet `wget` times out, which layers should you inspect?
16. Why can `nslookup` and an application's real DNS resolver behave differently?
17. When every Pod on one node hits DNS timeouts, are NodeLocal DNSCache and CNI worth checking?
18. Why is DNS resolving short names within the local namespace **not** an access boundary against other namespaces?
19. If HPA/Deployment scales backends to 0, can ClusterIP Service DNS still return an IP?
20. After editing a Deployment's `dnsPolicy`/`dnsConfig` with `kubectl`, why must you also update the GitOps/Helm source?

**Suggested Answers:** (1) Services retain their name/ClusterIP while EndpointSlices update Pod IPs; (2) `api.orders.svc.<cluster-domain>`; (3) no; (4) `frontend`; (5) short name hits `frontend`, while `api.orders` reaches `orders` via the search path; (6) four dots is under `ndots:5`, so search-first runs; trailing dot forces absolute lookup; (7) DNS server, search suffixes, and dot threshold for lookup order; (8) ClusterIP; (9) endpoint/Pod addresses; (10) DNS CNAME, not a proxy; (11) SRV for matching named port/protocol; (12) `hostname`/`subdomain`, headless Service, and publishing conditions; (13) peer discovery prior to Ready; risks sending traffic to unready Pods; (14) uses cluster DNS for `hostNetwork` Pods; (15) endpoints, Pod Ready, `targetPort`, NetworkPolicy, CNI/proxy, app; (16) caching, resolver libraries, search behavior, and pooled connections; (17) yes; (18) network/policies govern traffic; (19) yes, ClusterIP DNS is independent of backend count; (20) prevents the desired-state controller from reverting to old config.

## Summary

**DNS in Kubernetes is a name-lookup mechanism, not a guarantee that backends are running.** Services are normally called via `<service>.<namespace>.svc.<cluster-domain>`; short names like `api` work via the **client Pod's DNS search domains**, meaning the same short name can resolve to different Services across namespaces. `/etc/resolv.conf` and `ndots` explain why seemingly full names still trigger search queries, and a trailing dot denotes an absolute DNS name where clients support it.

For **ClusterIP Services**, DNS normally returns the ClusterIP while EndpointSlices and the dataplane choose backends. For **headless Services**, DNS returns endpoint addresses directly; for **ExternalName**, DNS returns a CNAME. In StatefulSet/peer-discovery designs, Pod `hostname`/`subdomain`, readiness, and `publishNotReadyAddresses` must align with the application protocol.

When troubleshooting, follow the chain **verify namespace and name → inspect `/etc/resolv.conf` → query DNS from the failing Pod → check Service and EndpointSlices → test HTTP/TCP → inspect NetworkPolicy/CNI/caches/app**. Fixing the right layer and syncing back to the desired-state source keeps services reliable without risky changes to cluster-wide DNS infrastructure.
