# Diagnosing Service DNS, Namespace, Search Path, and CoreDNS Configuration

A Pod named `checkout-7d9` in namespace `shop` connects to `http://orders:8080`, yet another Pod in namespace `payments` reports `no such host` when calling the exact same name `orders`. On the node, a technician runs `nslookup orders`, sees a different result than inside the Pod, and concludes CoreDNS is broken. In reality, the **short name** `orders` is normally expanded using the **search domains of the Pod's own namespace**: `orders.shop.svc.cluster.local` differs from `orders.payments.svc.cluster.local`. Alternatively, the Pod may use `dnsPolicy: Default`, face a NetworkPolicy blocking UDP/TCP 53, or CoreDNS may be returning SERVFAIL because Kubernetes API access is degraded. You must distinguish these hypotheses through controlled testing.

Another scenario: `nslookup orders.shop.svc.cluster.local` returns the right ClusterIP, yet `curl` to the Service still times out. Here DNS **already returned an address**, and the cause may lie in Service `port`/`targetPort`, an EndpointSlice lacking ready backends, `kube-proxy` or eBPF dataplane, NetworkPolicy, TCP, TLS, or the application. **Resolving a name does not mean the Service can serve requests.**

This lesson belongs to the **Kubernetes** chapter in the `NETWORK_TROUBLESHOOTING` module. The module goal is developing diagnostic discipline from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP, using measurements, logs, and packet captures to locate root causes rather than changing configurations by guesswork. The focus here is **DNS for Kubernetes Services, namespaces, in-Pod search paths, and CoreDNS configuration**, along with directly related boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the path from a Service name in the application, through the in-Pod resolver, DNS Service/NodeLocal cache, and CoreDNS, to Kubernetes records.
2. Qualify Service names accurately with namespace and cluster domain, distinguishing short names, namespace-qualified names, and trailing-dot FQDNs.
3. Read `/etc/resolv.conf` inside the **exact Pod** and interpret `nameserver`, `search`, and `options ndots`.
4. Use `kubectl get/describe` to verify Service, ClusterIP, EndpointSlice, `port`/`targetPort`, and backend status.
5. Distinguish regular Services, headless Services, ExternalName, and A/AAAA/SRV records where applicable.
6. Understand `dnsPolicy: ClusterFirst`, `Default`, `None`, `ClusterFirstWithHostNet`, `dnsConfig`, and the effect of `hostNetwork`.
7. Inspect the `kube-dns` Service, CoreDNS Deployment/Pods, Corefile plugins, caching, and forwarding per real configuration.
8. Recognize NodeLocal DNSCache, NetworkPolicy, CNI, and differences among UDP/53, TCP/53, and application-level resolvers.
9. Distinguish NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, timeouts, and cross-namespace mismatches.
10. Design a test matrix covering the same Pod, other namespaces, FQDNs, explicit DNS servers, and failure timestamps.
11. Correlate DNS evidence with TCP/TLS/HTTP and request IDs, avoiding blaming CoreDNS for downstream failures.
12. Write accurately scoped conclusions without editing Corefile, flushing caches, restarting Pods/CoreDNS, or relaxing NetworkPolicy before obtaining evidence and owner approval.

> **Data and safety:** Names `orders`, `shop`, `payments`, `cluster.local`, addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and the ClusterIPs/PodIPs below are examples only. **The cluster domain is not always `cluster.local`**; verify on the actual cluster. Example commands are mostly read-only, though `kubectl exec` and DNS/HTTP probes still send traffic; operate strictly within authorized scope. Never create debug Pods, run `kubectl debug`, rollout-restart CoreDNS, edit ConfigMaps, change policies, or flush caches/Pods arbitrarily to "test." Corefiles, Service names, and query logs can be sensitive; restrict access and sanitize before sharing.

---

## 2. Map of Name Resolution in Kubernetes

A request from a Pod to an internal Service can traverse these steps:

```text
App in Pod payments/checkout
  |
  | orders.shop.svc.cluster.local:8080
  v
Application resolver (glibc/musl/Go/JVM, cache)
  |
  | Reads /etc/resolv.conf inside Pod:
  | nameserver <DNS IP>
  | search payments.svc.cluster.local svc.cluster.local cluster.local ...
  | options ndots:5
  v
Configured DNS server for the Pod
  |
  +-- May be kube-dns Service ClusterIP
  |      |
  |      +-- service load balancing to CoreDNS Pod endpoint
  |
  +-- Or NodeLocal DNSCache on the node
         |
         +-- Cache/forward to CoreDNS or appropriate upstream
  |
  v
CoreDNS:
  kubernetes plugin -> Service/EndpointSlice records
  cache plugin -> positive/negative answers
  forward plugin -> zones not served internally
  |
  v
DNS answer: A/AAAA/SRV/CNAME, or error
  |
  v
App picks IP and connects to Service
  |
  +-- Service dataplane / EndpointSlice -> backend Pod
  +-- NetworkPolicy, routing, TCP/UDP, TLS, HTTP
```

This is a **common model**, not a rigid diagram for every cluster. Deployments may replace CoreDNS, use NodeLocal DNSCache, custom stub domains, eBPF CNI replacements for `kube-proxy`, service meshes, or dedicated DNS proxies. To pick the right diagnostic point, ask: **which nameserver is the Pod using, where does that server run, and which zone does the active Corefile serve?**

### 2.1. DNS Service and Application Service Are Two Different Services

Do not confuse them:

- **DNS Service:** normally named `kube-dns` in namespace `kube-system`, exposing DNS TCP/UDP 53 endpoints to CoreDNS or the equivalent resolver.
- **Application Service:** e.g., `orders` in namespace `shop`, ClusterIP `10.96.120.15`, Service port `8080`, routing traffic to backend Pods.
- **CoreDNS Pods:** where DNS server logic runs; may scale across multiple replicas.
- **Backend application Pods:** where `orders` HTTP/TCP traffic is actually handled.

A successful A lookup for Service `orders` proves the **DNS path returned a record**, not that Service load balancing, EndpointSlices, or backend applications work.

## 3. How Are Kubernetes Services Named in DNS?

With the common cluster domain `cluster.local`, Service `orders` in namespace `shop` typically has the full name:

```text
orders.shop.svc.cluster.local
       |    |   |
       |    |   +-- cluster domain
       |    +------ service subdomain
       +----------- namespace
```

General structure:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Verify the target Service's namespace and name; never apply the caller's namespace onto a Service residing in a different namespace.

Cluster query examples:

| Query Name | Intent | Notes |
|---|---|---|
| `orders` | Service in the Pod's own namespace | Depends on search path/`dnsPolicy` |
| `orders.shop` | Service `orders` in namespace `shop` | May be expanded via search domains |
| `orders.shop.svc` | Includes Service branch without cluster domain | Still subject to search expansion |
| `orders.shop.svc.cluster.local` | Without trailing dot | With `ndots:5`, may still try search paths first |
| `orders.shop.svc.cluster.local.` | Absolute DNS name | Trailing dot forces exact lookup in DNS |
| `orders.payments.svc.cluster.local.` | Service `orders` in namespace `payments` | If nonexistent, may return NXDOMAIN |

Do not rely on examples to assume the real cluster domain is `cluster.local`. It may be a custom domain; adjust all FQDN examples accordingly.

### 3.1. The Pod's Namespace Is Not the Service's Namespace

When Pod `checkout` runs in `payments`:

```text
Request "orders" from checkout/payments
  -> often orders.payments.svc.cluster.local

Request "orders.shop.svc.cluster.local."
  -> orders Service in shop namespace
```

If namespace `payments` has no Service named `orders`, the short name fails to resolve while the cross-namespace FQDN succeeds. The cause is **context-relative naming**, not CoreDNS being down.

### 3.2. Namespace Names Do Not Automatically Isolate Networks

A namespace is a Kubernetes object naming scope, **not automatically a firewall**. A Pod in `payments` can resolve an FQDN for a Service in `shop` even while NetworkPolicy blocks TCP to the backend. In that case DNS PASSES and Service connect FAILS—separate DNS scope from egress/ingress policy.

## 4. Short Names, Full Names, and Trailing Dots

DNS search paths let the resolver append suffixes to relative names. In Kubernetes, `orders` is normally expanded to the Service FQDN in the caller's namespace. Convenient, yet prone to cross-namespace mistakes.

A good controlled check:

```sh
# Run INSIDE an authorized Pod if the image includes nslookup
nslookup orders
nslookup orders.shop.svc.cluster.local
nslookup orders.shop.svc.cluster.local.
```

Interpretation:

- Only `orders` fails while the `shop` FQDN PASSES: check namespace/search path and Service name; insufficient to call CoreDNS broken.
- Both short name and FQDN fail: check resolver config, DNS server, policy, CoreDNS zones, and DNS rcode.
- FQDN query PASSES yet HTTP fails: shift to Service dataplane/backend/TCP/HTTP.
- Services with identical names exist in multiple namespaces: short names can resolve the **unexpected Service**. FQDN removes ambiguity.

When you want to eliminate DNS suffix search during verification, use a **trailing-dot FQDN**. Note that some HTTP clients treat URLs with trailing dots differently for Host/SNI/certificates; use the trailing dot in **DNS queries**, not by modifying production URLs.

## 5. Reading `/etc/resolv.conf` of the Exact Pod

This is the foundational evidence for the nameserver and search path read by most resolvers inside a Pod.

```bash
# On a host with kubectl and exec permission into the specific Pod:
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

Assumed example:

```text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local corp.example
options ndots:5
```

Explanation:

- `nameserver 10.96.0.10`: the resolver address the Pod queries per this config, e.g., the DNS Service ClusterIP; not the backend app address.
- `search payments.svc.cluster.local ...`: suffixes appended to relative names per resolver logic.
- `options ndots:5`: dot-count threshold guiding whether a name is queried as-is before or after search expansion in many resolvers.
- Suffix `corp.example` illustrates an external/corporate domain inherited from node/kubelet config, not a fixed requirement.

**Do not assume another Pod has the identical file.** `dnsPolicy`, `dnsConfig`, `hostNetwork`, admission mutation, and the Pod's node can change its contents.

### 5.1. `cat` Can Fail on Minimal Images

Distroless/scratch images may lack `cat`, `nslookup`, `sh`, or `dig`. An error like:

```text
exec: "cat": executable file not found in $PATH
```

**does not prove DNS is broken**; it merely means the image lacks that executable. Inspect the Pod spec, app logs/metrics, or have the owner use an approved debug container inside a change window. `kubectl debug` mutates resources/processes and is not read-only; never use it to bypass restrictions.

### 5.2. Reading the Pod Resolver File Does Not Guarantee the App Uses It

Go/JVM/native libraries may run custom caching or resolver implementations; HTTP proxies or service mesh DNS capture can also alter the path. `/etc/resolv.conf` only shows the **configuration file** inside the namespace; verify actual queries, chosen IPs, or app logs to confirm runtime behavior.

## 6. `ndots:5` — Why Dotted Names Still Get Expanded

In a common configuration:

```text
options ndots:5
search payments.svc.cluster.local svc.cluster.local cluster.local
```

A name with **fewer dots than the `ndots` threshold** can be tried with search suffixes before being queried as an absolute name. For example, `api.partner.example` has **two** dots, so queries may be attempted in the sequence:

```text
api.partner.example.payments.svc.cluster.local
api.partner.example.svc.cluster.local
api.partner.example.cluster.local
api.partner.example
```

This **illustrates search logic**, not a strict guarantee of exact order or query count across every libc, Go resolver, JVM, retry policy, or A/AAAA lookup. The DNS server can return NXDOMAIN for the internal variants before the app receives the final public IP.

### 6.1. Why High `ndots` Affects Latency and QPS

If an app makes many external calls, search expansion generates extra DNS queries and negative cache entries, increasing QPS to CoreDNS/NodeLocal cache and adding latency on cache misses or resolver retries. Operators may also see `NXDOMAIN` for suffixed variants in CoreDNS logs and wrongly think the original domain failed—always correlate the **full sequence of queries for a request**, not a single log line.

### 6.2. Absolute FQDN Isolates Search Paths—It Is Not a Default Fix

In DNS tests:

```sh
nslookup api.partner.example.
```

The trailing dot skips suffix expansion in most resolvers, separating search issues from upstream DNS issues. However, rewriting production application URLs to include a trailing dot can affect TLS SNI, Host headers, certificates, and app logic; never modify production URLs without evaluation.

### 6.3. Do Not Arbitrarily Set `ndots:1`

Lowering `ndots` alters query order and can break short Service names or other workloads without fixing DNS policy or CoreDNS health. Adjust `dnsConfig.options` only after measuring cost, understanding client resolvers, and obtaining owner approval and regression testing.

## 7. Minimum Questions Before Touching CoreDNS

To avoid blind troubleshooting, record:

| Field | Example | Purpose |
|---|---|---|
| Actual Pod | `checkout-7d9` | Exact failing workload/Pod |
| Caller namespace | `payments` | Determines search path |
| Target namespace | `shop` | Determines Service FQDN |
| Target Service | `orders` | Verifies name and UID |
| Cluster domain | `cluster.local` (example only) | Avoid hardcoding |
| Query type | A or AAAA/SRV | Match exact question |
| Raw name app queries | `orders` | Preserve raw input |
| DNS resolver IP | `10.96.0.10` or NodeLocal | Identify first DNS hop |
| `dnsPolicy` | `ClusterFirst` | Identify configured resolver mode |
| Network | CNI, Node, NetworkPolicy | Reachability to DNS |
| Time/window | Timestamp, retries | Correlate CoreDNS logs/cache |
| Symptoms | NXDOMAIN / SERVFAIL / timeout / TCP refused | Separate layers |

If the issue affects **only one Pod**, compare it against a healthy Pod in the **same namespace and node** or purposefully on another node; jumping straight to global CoreDNS checks can miss Pod `dnsPolicy`, NetworkPolicy, or node-local faults.

## 8. Identifying Pod, Namespace, and DNS Fields in PodSpec

Read-only commands:

```bash
# Exact namespace; do not rely on kubectl context's default namespace
kubectl get pod checkout-7d9 -n payments -o wide

# Spec and status, focusing on DNS/hostNetwork fields
kubectl get pod checkout-7d9 -n payments -o yaml

# If target namespace is uncertain, list concisely by name
kubectl get svc -n shop
kubectl get svc orders -n shop -o wide
```

In PodSpec, inspect:

```yaml
spec:
  dnsPolicy: ClusterFirst
  hostNetwork: false
  dnsConfig: null
```

This is illustrative, not a full deployment manifest. If real YAML omits fields due to API defaulting, the API populates effective values per version; read the live object and cluster behavior.

### 8.1. `kubectl` Context Might Point to Another Cluster

A risky mistake during investigation is using the wrong `kubectl` context:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl get namespace payments
```

These are observation commands (though they can reveal cluster metadata); if the context is wrong, the Services/Pods you inspect will be wrong. **Do not switch contexts or overwrite kubeconfig on your own**; use your assigned context and record the cluster name/environment in the ticket.

### 8.2. Namespace Is an API Scope, Not Inferred from Pod Name

`kubectl get pod checkout-7d9` without `-n payments` defaults to another namespace and returns `NotFound`. API `NotFound` **is not** DNS `NXDOMAIN` and does not indicate CoreDNS is broken. Specify the namespace explicitly in every check to avoid inspecting the wrong object.

## 9. Inspecting the Service Object and ClusterIP

A standard Service has a ClusterIP and ports:

```bash
kubectl get service orders -n shop -o wide
kubectl describe service orders -n shop
kubectl get service orders -n shop -o yaml
```

Logical example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  clusterIP: 10.96.120.15
  ports:
    - name: http
      port: 8080
      targetPort: 9090
      protocol: TCP
  selector:
    app: orders
```

Distinguish:

- `clusterIP`: virtual Service address, typically the IPv4 A record for the Service.
- `port: 8080`: port clients call on the **Service**.
- `targetPort: 9090`: port mapped onto backend Pods, which may also be a container port name.
- `selector`: determines which Pods can become backends via controllers, without guaranteeing readiness.
- `type: ClusterIP`: does not expose the Service to the Internet; DNS creates no external exposure.
- `metadata.namespace`: target namespace in the FQDN.

If an operator calls `orders.shop.svc.cluster.local:9090` because they saw `targetPort: 9090`, they are confusing the **Service port** with the **Pod port**. An A record succeeding also does not prove TCP on the chosen port works.

### 9.1. DNS Returns ClusterIP Even When No Backends Are Ready

A ClusterIP Service can still hold an A record pointing to ClusterIP even when EndpointSlices have zero ready backends. Then:

```text
DNS A orders.shop.svc.cluster.local -> 10.96.120.15  PASS
TCP 10.96.120.15:8080                FAIL
EndpointSlice ready endpoints       none
```

Do not blame "CoreDNS returning a dead IP" when **DNS returned the right ClusterIP** while backend selection/readiness needs separate investigation.

## 10. EndpointSlice and Backend Readiness

Kubernetes normally uses EndpointSlices to represent a Service's backend endpoints. When Service DNS resolves yet requests fail, inspect:

```bash
# List EndpointSlices linked to the Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o wide

# Inspect ports, addresses, ready conditions, and targetRef
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o yaml

# Compare backend Pods matching selector (if selector-based)
kubectl get pods -n shop -l app=orders -o wide
```

Fields to read:

- `addresses`: IPs of endpoint Pods or controller-supplied backends.
- `ports`: backend port, name/protocol.
- `conditions.ready/serving/terminating`: endpoint state, with distinct semantics when Pods are terminating.
- `targetRef`: reference to the Pod when present.
- `addressType`: IPv4 or IPv6.
- EndpointSlice owner/manager (selector-backed vs. manual/another controller).

Do not rely solely on the legacy Endpoints API for large Services when EndpointSlice is primary; legacy Endpoints can truncate or omit details. **Service having zero ready endpoints** is a likely cause of TCP failure, not a DNS lookup failure for a standard ClusterIP record.

### 10.1. Selectorless Services

A Service may have EndpointSlices managed manually or by an external controller without a selector. Then `kubectl get pods -l app=...` cannot prove backends exist; read the EndpointSlices and their owner.

### 10.2. Check Readiness Without Oversimplifying

A `Running` Pod is not necessarily `Ready`; a failing readiness probe can keep the endpoint out of normal traffic. For headless Services, this can also affect which endpoint addresses DNS returns; inspect `publishNotReadyAddresses` and endpoint conditions rather than applying standard ClusterIP assumptions to every headless case.

## 11. How Do ClusterIP, Headless, and ExternalName Differ in DNS?

| Service Type | DNS Typically Returns | What Else to Check |
|---|---|---|
| IPv4 ClusterIP | A record with ClusterIP | Service dataplane, endpoints, ports |
| Dual-stack ClusterIP | May return A and AAAA per allocated IP families | IPv4/IPv6 routing/filters |
| Headless (`clusterIP: None`) | A/AAAA of eligible endpoint addresses | EndpointSlice readiness, Pod IPs |
| ExternalName | CNAME pointing to specified external name | Upstream DNS, TLS Host/SNI, actual target |
| Service absent in queried namespace | Likely NXDOMAIN | Namespace, name, search list |
| StatefulSet Pod/hostname | Endpoint names per headless/hostname/subdomain config | Pod/StatefulSet spec and Service |

### 11.1. Headless Has No Virtual ClusterIP

Headless Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: db
  ports:
    - port: 5432
```

`db.shop.svc.cluster.local` can return matching Pod/endpoint IPs directly. Do not expect a virtual ClusterIP like a regular Service. When a backend turns NotReady, the returned address set can change per EndpointSlice/config rather than DNS malfunctioning.

### 11.2. ExternalName Is an Alias, Not a TCP Proxy

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: partner
  namespace: shop
spec:
  type: ExternalName
  externalName: api.partner.example
```

DNS for `partner.shop.svc.cluster.local` normally returns a CNAME to `api.partner.example`. It **does not** create a ClusterIP or NAT TCP forwarding. When an HTTP client uses `partner.shop.svc.cluster.local` for TLS, the remote certificate may only be valid for `api.partner.example`; this is an identity/SNI/Host design issue, not a CoreDNS bug if the CNAME was returned accurately.

### 11.3. Service Records Differ from Pod Records

Kubernetes has DNS rules for Pod hostname/subdomain and DNS-based discovery, yet **never assume every Pod IP gets a stable FQDN just from its Pod name**. For StatefulSet hostnames, inspect the headless Service, Pod hostname/subdomain, readiness, and cluster domain. An NXDOMAIN for a guessed Pod name does not mean Service DNS is broken.

## 12. SRV Records for Named Ports

For a Service with a **named port** `http` and protocol TCP, Kubernetes DNS can publish an SRV record such as:

```text
_http._tcp.orders.shop.svc.cluster.local
```

Inside a Pod with `dig`:

```bash
# Example when Pod includes dig
dig +noall +answer _http._tcp.orders.shop.svc.cluster.local. SRV
```

An SRV record carries priority/weight/port/target; targets and response behavior differ between headless and ClusterIP Services. Do not assume standard HTTP clients query SRV; most only query A/AAAA from the URL hostname.

If SRV returns no answer while A PASSES, verify **whether the port is named**, the right type/protocol, and cluster version/config. Never blame CoreDNS for SRV failure if the Service declared an unnamed port.

## 13. `dnsPolicy`: Why Pods in the Same Cluster Use Different Resolvers

PodSpec can set a DNS policy:

| `dnsPolicy` | General Meaning | Diagnostic Pitfall |
|---|---|---|
| `ClusterFirst` | Prefers cluster DNS for internal names, forwards/falls back for external names | Common default for non-`hostNetwork` Pods |
| `Default` | Inherits DNS config from the node environment per kubelet behavior | May not know `*.svc.<domain>` |
| `None` | Uses explicitly specified `dnsConfig` | May point to a resolver other than CoreDNS |
| `ClusterFirstWithHostNet` | For `hostNetwork: true` Pods needing cluster-first DNS | Avoids accidentally using external node DNS |

Exact behavior depends on kubelet, cluster DNS settings, and Kubernetes version. Never infer the exact nameserver from the policy name alone; read the **effective `/etc/resolv.conf` inside the Pod**.

### 13.1. Pod with `dnsPolicy: Default`

For instance, the Pod inherits the node's nameserver, where DNS knows the corporate domain yet is not authoritative for `svc.cluster.local`. Querying `orders.shop.svc.cluster.local` returns NXDOMAIN while another `ClusterFirst` Pod PASSES.

Before editing CoreDNS, inspect:

```bash
kubectl get pod checkout-7d9 -n payments \
  -o jsonpath='{.spec.dnsPolicy}{"\n"}'

kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

If the Pod lacks `cat`, use Pod spec, app telemetry, or an owner-approved debug workflow; do not deploy debug containers arbitrarily. **Same node does not guarantee the same resolver** when `dnsPolicy`/`dnsConfig` differ.

### 13.2. `dnsPolicy: None` and `dnsConfig`

Illustrative custom DNS design, not a deployment recommendation:

```yaml
spec:
  dnsPolicy: None
  dnsConfig:
    nameservers:
      - 10.96.0.10
    searches:
      - payments.svc.cluster.local
      - svc.cluster.local
    options:
      - name: ndots
        value: "5"
```

A Pod with `dnsPolicy: None` may accidentally point to a public DNS server unaware of internal zones, causing internal NXDOMAINs. Yet valid split-DNS/sidecar/proxy use cases also exist. Never force a Pod back to `ClusterFirst` without checking its owner and dependencies.

### 13.3. DNS Config Merging Has Limits

Kubernetes and libc/OS impose limits on nameserver count, search domain count, and search line length; kubelet/CRI can truncate or reject oversized configs depending on version. A Pod spec with a complex `dnsConfig.searches` list **does not prove** the resulting file matches YAML verbatim. Check the effective `resolv.conf`, events/logs, and OS libc behavior if truncation is suspected.

## 14. `hostNetwork` and `ClusterFirstWithHostNet`

A `hostNetwork: true` Pod shares the node's network namespace. Under matching kubelet/config combinations, `dnsPolicy: ClusterFirst` does not yield cluster DNS like a normal network-namespace Pod; therefore Kubernetes provides `ClusterFirstWithHostNet` to get cluster DNS inside host-network Pods.

Example:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

If a `hostNetwork` DaemonSet fails resolving Service FQDNs while regular Pods PASS:

1. Read `hostNetwork` and `dnsPolicy`.
2. Inspect the effective resolver file inside that Pod/namespace.
3. Compare the nameserver against node DNS vs. cluster DNS.
4. Query the absolute FQDN against the right server.
5. Check node routes/firewalls to the DNS server if the Pod uses the node path.
6. Do not declare CoreDNS broken cluster-wide based on one `hostNetwork` DaemonSet.

Never change `dnsPolicy` on a production DaemonSet without assessing impact (admission, Pod restarts, secrets, management networking).

## 15. Cluster DNS Config: Cluster Domain and DNS Address

Not every cluster uses `cluster.local` or DNS Service IP `10.96.0.10`. Kubelet normally receives cluster DNS IP and domain from cluster bootstrap/config. CNI or NodeLocal DNSCache can alter the actual nameserver placed inside Pods.

Read-only ways to observe without altering config:

```bash
# Inside the exact contextual Pod
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf

# Common CoreDNS Service (if organization uses this name)
kubectl get service -n kube-system kube-dns -o wide

# Services in kube-system to locate the real DNS service if named differently
kubectl get services -n kube-system
```

If `kubectl get service kube-dns` returns `NotFound`, do not conclude DNS does not exist. The Service name, namespace, or implementation may be customized; cross-check the nameserver IP inside the Pod and owner-confirmed architecture docs.

### 15.1. The Nameserver Is Not Always a ClusterIP

Example Pod:

```text
nameserver 169.254.20.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

This may be NodeLocal DNSCache or a similar node-local resolver using a link-local address. Do not test connectivity to `10.96.0.10` and assume all Pod queries go there when the Pod actually queries `169.254.20.10`. Diagnose the **node cache first**, then upstream CoreDNS.

## 16. Separating the `kube-dns` Service from CoreDNS Pods

In many deployments:

```text
Pod resolver -> kube-dns ClusterIP:53
                      |
                      v
          Service networking dataplane
                      |
                      v
          CoreDNS Pod #1 / Pod #2 / ...
                      |
                      v
              kubernetes plugin
```

Inspect both the Service and the EndpointSlices of the DNS Service itself:

```bash
# Service object
kubectl get svc kube-dns -n kube-system -o yaml

# Endpoints associated with the Service when cluster uses EndpointSlice
kubectl get endpointslice -n kube-system \
  -l kubernetes.io/service-name=kube-dns -o wide

# All pods in kube-system to identify the DNS workload
kubectl get pods -n kube-system -o wide

# Deployments, DaemonSets to identify implementation
kubectl get deployments -n kube-system
kubectl get daemonsets -n kube-system
```

If the DNS Service has a ClusterIP yet **no ready DNS backends**, UDP/TCP 53 packets to the ClusterIP may have nowhere to land. If CoreDNS Pods are Ready yet NetworkPolicy/CNI from one namespace blocks traffic to them, only that Pod group will time out.

### 16.1. Do Not Read Readiness Mechanically

Readiness passing on a CoreDNS Pod indicates the DNS server process serves on that node; it does not prove every client namespace/node can reach the DNS Service. Conversely, a NotReady Pod may be starting up or overloaded. Combine Service EndpointSlices, CoreDNS logs/metrics, and source-matched DNS probes.

## 17. What Does CoreDNS Do with In-Cluster Names?

CoreDNS is the DNS server commonly used by Kubernetes, configured via a **Corefile**. A Corefile can include custom plugins; for study, examine an illustrative example **with no guarantee it matches a live cluster**:

```text
.:53 {
    errors
    health
    ready
    kubernetes cluster.local in-addr.arpa ip6.arpa {
        pods insecure
        fallthrough in-addr.arpa ip6.arpa
        ttl 30
    }
    prometheus :9153
    forward . /etc/resolv.conf
    cache 30
    loop
    reload
    loadbalance
}
```

This is a **model example** for zone `cluster.local`, not a copy/paste recommendation. Even minor differences in plugin order, zones, or forwarders change behavior. Read the active Corefile and CoreDNS version on the target cluster.

Key meanings:

- `kubernetes cluster.local ...`: plugin serving records for Kubernetes objects in the configured zone (and reverse zones if configured).
- `forward . /etc/resolv.conf`: forwards queries unhandled by other plugins to upstream resolvers configured inside CoreDNS's environment.
- `cache 30`: caches responses per plugin parameters/mechanics; effective TTL depends on answer type and settings.
- `errors`: logs server/plugin errors as configured—does not log every DNS query.
- `health` and `ready`: expose health/readiness endpoints for the DNS process/plugins as configured.
- `prometheus`: exports metrics when enabled and reachable.
- `loop`: detects certain forwarding loops and can terminate the process to break them.
- `reload`: reloads Corefile changes per plugin conditions.
- `loadbalance`: randomizes/rotates record order in answers; does not verify backend app readiness.

Do not assume `forward` handles `*.svc.cluster.local` names when the `kubernetes` plugin is authoritative for that zone.

### 17.1. Plugin Order in the File Is Not a Simple Line-by-Line Pipeline

CoreDNS orders its plugin chain by build/runtime behavior and configuration, so never assume from line order in the Corefile that every query flows sequentially top-to-bottom through every directive. To diagnose, determine **which zone and plugin own the query**, whether `fallthrough` is set, and whether requests are forwarded or answered with NXDOMAIN directly inside the Kubernetes zone.

### 17.2. The `kubernetes` Plugin Needs API State Sync

The CoreDNS `kubernetes` plugin relies on Kubernetes Service/EndpointSlice data and API watch permissions. If API connectivity breaks or RBAC blocks sync, you can see SERVFAIL, missing/stale records, or readiness issues depending on timing. Never claim CoreDNS Pod `Running` means the data watch is healthy; inspect logs, metrics, and API connectivity.

## 18. Reading the Real Corefile and Detecting Configuration Drift

In many clusters, CoreDNS uses ConfigMap `coredns` in `kube-system`. Where applicable and authorized:

```bash
kubectl get configmap coredns -n kube-system -o yaml

# Deployment metadata and state; verify actual workload name
kubectl get deployment coredns -n kube-system -o wide
kubectl describe deployment coredns -n kube-system
```

If ConfigMap/Deployment names differ, `NotFound` only means the **guessed object name was not found**, not that DNS is absent. Locate the relevant object via `kubectl get configmap -n kube-system` within authorized scope, then cross-check volume mounts, Deployment, image, and the Corefile actually loaded.

Items to record:

| Component | Question |
|---|---|
| `kubernetes` plugin zone | Is the domain `cluster.local` or custom? |
| `forward` destination | Which upstream IP or file in the CoreDNS container? |
| `cache` | What positive/negative cache, TTL, and scope? |
| `rewrite`, `hosts`, `template`, or other plugins | Do any plugins alter record behavior? |
| `fallthrough` | Which zones and record types fall through? |
| `loop` | Any signs of a forwarding loop? |
| `errors`/`log` | Is logging/format enabled for relevant queries? |
| `health`/`ready` | What do those endpoints prove and not prove? |
| Resource requests/limits | Any CPU throttling, eviction, or OOM? |
| Reload/rollout state | Have all replicas loaded the same configuration? |

Do not read and edit the Corefile directly as a "test," because that can disrupt DNS cluster-wide rather than affecting one Pod.

### 18.1. Watch Out for `forward . /etc/resolv.conf`

`/etc/resolv.conf` inside the CoreDNS container/Pod can point to a node/service DNS resolver. If CoreDNS is configured to forward queries back to itself or into a cycle, it can produce SERVFAIL/timeouts and `loop` logs. However, do not claim every `forward . /etc/resolv.conf` loops: behavior depends on kubelet, node resolvers, and cluster bootstrap.

Diagnostic path: inspect the CoreDNS Pod's `resolv.conf` if authorized, the Corefile, real upstream resolvers, `loop` logs, and external-domain DNS probes.

## 19. Service DNS Is Handled by `kubernetes` Plugin, External DNS by `forward`

Compare two queries:

```text
orders.shop.svc.cluster.local.  -> cluster Service zone
api.partner.example.            -> external/corporate zone
```

In the illustrative Corefile, the `kubernetes` plugin serves `cluster.local` records; public names outside that zone are typically handled by `forward` or additional plugins. This yields two distinct failure classes:

- **Internal Service DNS fails, external PASSES:** suspect name/namespace, cluster domain, `kubernetes` plugin sync/RBAC, Service object/EndpointSlices, or query path/policy targeting internal DNS.
- **Internal PASSES, external fails:** suspect `forward` upstream, node `resolv.conf`, corporate DNS, split-zone/stub config, upstream ACLs, or a loop.
- **Both fail:** suspect Pod nameserver/policy, DNS Service dataplane/CoreDNS availability, NodeLocal DNSCache, or CNI path—use timestamps and rcodes to differentiate.
- **Only one name fails:** suspect wrong namespace/name, alias/zone ownership, or cache/record rather than rushing to scale/restart CoreDNS.

Note that external DNS may use stub zones, `rewrite`, or custom forward plugins, so the breakdown above is an **initial hypothesis**, not an immutable rule.

## 20. CoreDNS Logs, Events, and Replica Health

When read permissions allow:

```bash
# List Pods/replicas in kube-system
kubectl get pods -n kube-system -o wide

# Assuming deployment named coredns; reads logs from one selected Pod
kubectl logs -n kube-system deployment/coredns \
  --since=10m --tail=200

# Rollout state and events for the workload
kubectl describe deployment coredns -n kube-system
kubectl get events -n kube-system --sort-by=.lastTimestamp
```

**Do not assume `kubectl logs deployment/coredns` aggregates logs across all replicas.** It normally picks one Pod; if only one replica is degraded, inspect each individual Pod, align timestamps, and sample representatively.

Signals to separate:

- CoreDNS Pod `CrashLoopBackOff`, `OOMKilled`, liveness/readiness failures.
- Logs of `plugin/loop`, upstream I/O timeouts, API watch/list/RBAC errors.
- DNS query/response metrics by rcode, latency, and upstream errors; metric names vary by CoreDNS version/plugins.
- CPU throttling/saturation, memory pressure, query rate, per-node/per-replica imbalance.
- NetworkPolicy/CNI between caller and DNS Service/Pods; **no query appearing in CoreDNS Pod logs does not prove the client never sent one**, since query logging may be off.

### 20.1. Query Logging Is Not Always Enabled

A Corefile with `errors` logs only plugin/server errors; it does not log **every** DNS query. The `log` plugin can be configured to log queries, yet enabling it cluster-wide in production risks high-cardinality/PII/performance overhead. Rely on existing metrics, bounded traces, and owner-approved log scopes rather than turning on global `log`.

### 20.2. Does CoreDNS Ready Prove Every DNS Record Is Right?

No. A CoreDNS replica can be Ready while a query returns NXDOMAIN because the Service does not exist, search paths mismatch, or a policy applies. Or CoreDNS can return a valid record while the Service backend is unready. Readiness is only one signal, never a substitute for DNS query and app tests.

## 21. NodeLocal DNSCache: DNS Can Fail on Just One Node

NodeLocal DNSCache typically runs a DNS caching agent on every eligible node, often as a DaemonSet named `node-local-dns` or similar. Pods may send DNS queries to a link-local address (e.g., `169.254.20.10`) before reaching CoreDNS or upstream.

```text
Pod on node-A -> NodeLocal cache A -> CoreDNS/upstream
Pod on node-B -> NodeLocal cache B -> CoreDNS/upstream
```

Therefore:

- Pods on `node-A` time out on DNS while `node-B` PASSES: suspect **NodeLocal cache A**, `node-A` conntrack/CNI, or node routing/firewall—not a cluster-wide CoreDNS outage.
- Pods on both nodes FAIL the same zone: suspect CoreDNS/upstream or shared policy.
- Cache A returns an old IP while B returns a new IP: check TTL and caching behavior before concluding authoritative records differ.
- Pod `nameserver` uses link-local yet the operator tests `kube-dns` ClusterIP from the node: those are two different test paths.

Read-only checks when NodeLocal DNSCache is deployed:

```bash
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

Never assume the DaemonSet is always called `node-local-dns` or uses fixed IP `169.254.20.10`; confirm the configuration. For logs, select the NodeLocal Pod **on the exact failing node** at the matching timestamp.

## 22. NetworkPolicy and CNI: DNS Packets Can Be Blocked

Kubernetes NetworkPolicy (when enforced by the CNI) governs connections between Pods/namespaces by policy selectors and ports/protocols. An egress-deny policy can block DNS UDP/53 or TCP/53 from a Pod to the DNS endpoint. CoreDNS ingress policies or node-level rules can also interfere.

Observation commands:

```bash
# Policies active in the caller namespace
kubectl get networkpolicy -n payments
kubectl get networkpolicy -n payments -o yaml

# Policies in the DNS namespace if permitted
kubectl get networkpolicy -n kube-system
kubectl get networkpolicy -n kube-system -o yaml

# Pod labels to match selectors
kubectl get pod checkout-7d9 -n payments --show-labels
kubectl get pods -n kube-system --show-labels
```

**Do not infer** "a NetworkPolicy object exists, so all traffic is enforced": verify the cluster's CNI plugin and which Pods the policy selects. A namespace without NetworkPolicy does not rule out cloud firewalls, extended CNI policies, eBPF/tc, or service mesh DNS interception.

### 22.1. DNS Service IP and Policy Engines Can See Different Destinations

The Pod sends queries to the DNS Service ClusterIP, which the dataplane may DNAT/forward to a CoreDNS Pod IP. CNI enforcement can occur **before or after Service translation**, depending on plugin/mode. Do not hardcode an egress allow rule for "ClusterIP only" and assume it works across all CNIs. Verify CNI enforcement semantics, `kube-system` namespace labels, DNS Pod labels, and both TCP and UDP 53.

### 22.2. NetworkPolicy Namespace Selector Must Select the Right Namespace

A policy allowing `egress to namespaceSelector name=kube-system` **will not match** if the namespace lacks that assumed label. Namespace name and **labels** are distinct; inspect actual labels, actual selectors, and CNI/version behavior rather than guessing validity.

### 22.3. DNS UDP and TCP Are Separate

If egress allows only UDP/53, large/truncated responses or clients forcing TCP DNS will fail while small queries PASS. Conversely, TCP/53 PASS does not prove UDP/53 works. Test both protocols when symptoms suggest it, without opening all ports to the Internet.

## 23. DNS Service ClusterIP Also Depends on the Service Dataplane

When a Pod's nameserver is the DNS Service ClusterIP, DNS packets traverse `kube-proxy` (iptables/IPVS) or an eBPF CNI service proxy and NodeLocal agent. Execution varies by cluster:

```text
Pod -> DNS Service ClusterIP:53
          |
          +-> kube-proxy iptables/IPVS (if used)
          +-> eBPF service dataplane (some CNIs)
          +-> NodeLocal DNSCache / local interception depending on setup
          |
          v
       DNS backend
```

**Do not assume** every cluster has `KUBE-SVC-*` iptables chains or IPVS services; some use eBPF without `kube-proxy`. Likewise, `kubectl get endpointslice` showing backends does not prevent a per-node routing/service translation failure.

If DNS Service ClusterIP times out:

1. Check the Pod resolver nameserver IP.
2. Query the absolute FQDN from the **failing Pod** over UDP/TCP as authorized.
3. Inspect the DNS Service, EndpointSlices, and CoreDNS readiness.
4. If one node fails, compare another Pod on the same node and a Pod on another node.
5. Test directly against a DNS backend IP (only in owner-authorized tests) to separate Service translation from the DNS server; do not alter service routing.
6. Use CNI/dataplane logs, counters, and bounded captures when authorized.

Direct queries to a CoreDNS Pod IP follow a different policy path than the DNS Service IP; if that PASSES, it proves only the Pod IP path works, not automatically that `kube-proxy` is at fault.

## 24. DNS Traffic: UDP/53, TCP/53, and Retries

DNS normally uses UDP/53 and switches to TCP/53 on large/truncated responses or when clients select TCP. Query tools vary:

```sh
# Inside a Pod with dig, queries server per resolv.conf
dig orders.shop.svc.cluster.local. A +time=2 +tries=1

# Forces DNS over TCP; does not verify UDP
dig +tcp orders.shop.svc.cluster.local. A +time=2 +tries=1
```

If `dig` is absent, `nslookup` or application DNS diagnostics may exist; verify permissions and environment. Avoid `dig +trace` for internal zones unless you understand delegated DNS mechanics, as it can send queries to inappropriate resolvers/roots and leak internal names.

### 24.1. Testing TCP/53 Is Not Equivalent to Testing DNS Over TCP

A TCP connect test to `DNS_IP:53` only checks the TCP listener/firewall. It does not prove the server returns valid A/AAAA records. Use `dig +tcp @DNS_IP name type` or an equivalent DNS tool to verify the **returned answer**.

### 24.2. Namespace and Source IP Matter

A DNS query from Pod `payments` can face a different egress policy than a query from a CoreDNS Pod or node. Run `kubectl exec` inside the **failing Pod** or a test Pod with **matching network identity and policy**, noting any differences if a debug workload is used; never treat a node shell as representative of a Pod.

## 25. IPv4/IPv6 and Record Types

A dual-stack Service can hold both A and AAAA records reflecting its allocated IP families. If the Pod or cluster lacks complete IPv6 support, clients may receive AAAA and fail connecting. Distinguish:

- DNS returns no AAAA because the Service is IPv4-only: may be intended.
- DNS returns AAAA yet IPv6 TCP fails: inspect IPv6 routing, Service dataplane, and backends.
- DNS returns A/AAAA yet the client picks a different family than expected: inspect resolver/Happy Eyeballs before blaming CoreDNS.
- Headless Services list per-family endpoint addresses; readiness changes alter the returned set.

Example:

```sh
dig +short orders.shop.svc.cluster.local. A
dig +short orders.shop.svc.cluster.local. AAAA
```

To inspect DNS rcode and TTL, **do not rely only on `+short`**, which strips metadata. When diagnosing NXDOMAIN/NODATA/SERVFAIL, use `dig +noall +answer +comments` or full output.

## 26. Applications Can Cache DNS Independently of CoreDNS

DNS resolution does not end at the DNS server. Runtimes and clients maintain caches or connection pools:

| Possibility | Consequence |
|---|---|
| JVM positive/negative caching per policy | Old Service IP or negative entry persists even after CoreDNS updates |
| Go cgo/native resolver per build/runtime | Search/timeout/family behavior can differ from `nslookup` |
| glibc vs. musl across container images | Search, `ndots`, retry, and concurrency semantics differ |
| Browser/HTTP client connection pool | New requests reuse existing connections without querying DNS |
| Application hardcodes an IP | CoreDNS may not be queried at all |
| Service mesh DNS capture/proxy | Queries/connections go to a sidecar/agent instead of the expected DNS server |

Therefore, even a `nslookup` inside the same Pod must be correlated with application request IDs and the **actual remote endpoint**. Never slash CoreDNS TTLs cluster-wide when the root cause is app caching or connection reuse.

## 27. Separating NXDOMAIN, NODATA, SERVFAIL, REFUSED, and Timeout

A "DNS failure" report must specify **response code, responder source, and timing**.

| Symptom | Initial Interpretation | What Remains Unproven |
|---|---|---|
| NXDOMAIN | Server reports the name does not exist in the queried zone/view | CoreDNS is broken cluster-wide |
| NOERROR with no A record | Name exists yet has no A record (NODATA) | Service does not exist at all |
| SERVFAIL | Server could not process the query successfully | Name definitely does not exist |
| REFUSED | Server refused the query per policy | Packet was dropped by a firewall |
| Timeout / no servers reached | Client received no response before deadline | CoreDNS process definitely crashed |
| Valid A/AAAA record | DNS lookup returned data for the question | TCP/TLS/HTTP to backend will succeed |
| Different DNS answers across nodes | NodeLocal cache, replica, view, or policy differs | Authoritative zone changes randomly |
| Only short name fails | Namespace, search path, or `dnsPolicy` | Cluster lacks a DNS server |

### 27.1. NXDOMAIN Differs from NOERROR/NODATA

For example, Service `orders.shop` has an IPv4 ClusterIP: the A lookup passes while AAAA returns NOERROR with zero answers. Returning NOERROR with no AAAA is not a DNS outage. Check Service `ipFamilies`/`clusterIPs` and application requirements.

Receiving NXDOMAIN for `orders.payments.svc.cluster.local.` while `orders.shop.svc.cluster.local.` has an A record reflects **different namespaces**, not unsynced CoreDNS data.

### 27.2. SERVFAIL Points to CoreDNS Plugins or Upstream

SERVFAIL for an internal zone can involve an unsynced `kubernetes` plugin, API watch/RBAC, malformed records, or an overloaded DNS server; SERVFAIL for an external zone can involve `forward` resolver timeouts, DNSSEC, or upstream failures. Correlate **qname, qtype, DNS server, rcode, and plugin/forward logs**; do not loosely declare "API server is down."

### 27.3. Timeouts Must Separate Unreached Servers from Unreturned Answers

A DNS timeout can stem from:

1. Pod never sent the query due to app cache/bind or tool timeout.
2. Packet left Pod yet was dropped by NetworkPolicy/CNI.
3. DNS Service ClusterIP translation or NodeLocal cache did not forward it.
4. CoreDNS Pod is unready, not receiving queries, or overloaded.
5. Server sent a reply yet return routing/conntrack/policy blocked it.
6. UDP truncation required TCP fallback while TCP/53 was blocked.
7. CoreDNS forwarded the query upstream and upstream timed out.

Use bounded packet captures, Service/EndpointSlice/counters, and aligned timestamps to distinguish; a single "no servers could be reached" message does not pinpoint where the packet was lost.

## 28. Reading `dig`/`nslookup` Output for Correlated Evidence

A DNS query carries QNAME, QTYPE, server address, protocol, flags, rcode, answer TTL, RTT, and search behavior.

Example inside a Pod with `dig`:

```sh
# Absolute FQDN; no search expansion
dig orders.shop.svc.cluster.local. A +time=2 +tries=1

# IPv6 type
dig orders.shop.svc.cluster.local. AAAA +time=2 +tries=1

# Query a specific nameserver (example IP)
dig @10.96.0.10 orders.shop.svc.cluster.local. A +time=2 +tries=1

# Test TCP DNS from the same Pod
dig @10.96.0.10 +tcp orders.shop.svc.cluster.local. A +time=2 +tries=1
```

In `dig` output, check:

- `SERVER`: the DNS IP queried; specifying `@10.96.0.10` tests a different path than a Pod's NodeLocal nameserver.
- `status`: NOERROR, NXDOMAIN, SERVFAIL, etc.
- `ANSWER SECTION`: record type, target IP/CNAME/SRV, and TTL.
- `Query time`: query latency **at the time of measurement**, not HTTP latency.
- `QUESTION SECTION`: exact qname; crucial when tools expand short names via search paths.
- `flags`/truncation: if the response sets TC (truncated), test TCP fallback.

**Warning:** `dig orders` does not automatically apply search lists like `getaddrinfo("orders")` by default. Some `dig` builds require `+search`/`+ndots` to mimic search logic. Use **absolute FQDNs** to test the DNS server, and verify short names with app-matching tools or `dig +search` as appropriate.

### 28.1. `dig @server` Differs from Application Context

`dig @10.96.0.10 ...` pins the DNS destination. If the Pod actually uses NodeLocal `169.254.20.10`, that test bypasses NodeLocal. If the cluster applies source-based DNS policies, another test Pod still will not represent the workload. Always record both "server queried by tool" and "actual resolver used by app."

### 28.2. Short Output Can Hide Critical Details

```sh
dig +short orders.shop.svc.cluster.local. A
```

Printing only an IP is convenient, yet hides rcode, server, TTL, and query timing. When diagnosing DNS errors, run verbose output or read comments instead of capturing just the IP.

## 29. Selecting Controls by Impact Scope

One Pod hits DNS timeouts while other Pods are healthy? Choose deliberate controls:

| Control Pod | Shared With Failing Pod | Differentiating Question |
|---|---|---|
| Failing Pod itself | Same resolver, labels, node, runtime | Does the error repeat right now? |
| Another Pod, same namespace, same node | Likely shares policy/network path | App/`dnsConfig` specific vs. node issue? |
| Another Pod, same namespace, different node | Shares most namespace policies | NodeLocal/CNI node-specific issue? |
| Pod in another namespace, same node | Shares node yet different namespace policy | Egress NetworkPolicy / namespace search? |
| `hostNetwork` Pod | Shares node yet different netns/`dnsPolicy` | Node resolver vs. cluster resolver? |
| CoreDNS Pod or node shell | Different vantage point than caller | DNS server/API state, not representative of user Pod |

A brand-new debug Pod can differ in **labels, ServiceAccount, network namespace, sidecar injection, and policy**. Thus, a debug Pod PASSING does not prove the workload Pod PASSES. Prefer existing authorized Pods/endpoints; if unavailable, explicitly document the limitation.

## 30. When Internal DNS PASSES yet External DNS FAILS

Example:

```text
orders.shop.svc.cluster.local. A -> 10.96.120.15  NOERROR
api.partner.example. A           -> SERVFAIL or timeout
```

Possibilities:

- CoreDNS `kubernetes` plugin is healthy, yet `forward .` cannot reach upstream.
- Upstream DNS in CoreDNS's `/etc/resolv.conf` is wrong or creates a loop.
- Conditional stub zone / corporate DNS forwarding is misconfigured.
- NetworkPolicy/CNI or firewall blocks CoreDNS→upstream UDP/TCP 53.
- External zone DNSSEC/authoritative error or source-specific ACL.
- A single external name is negatively cached rather than a full upstream outage.

Verification: query both internal and external absolute FQDNs from the **same Pod**, and check Corefile, CoreDNS logs/timeouts, and upstream DNS health from an authorized location. Never remove the `kubernetes` plugin, rewrite `forward`, or hardcode public DNS just to make one external hostname resolve.

## 31. When Service DNS FAILS yet External DNS PASSES

Example:

```text
orders.shop.svc.cluster.local. A -> NXDOMAIN
example.com. A                   -> NOERROR
```

Check first:

1. Does Service `orders` actually exist in namespace `shop`?
2. Is the cluster domain truly `cluster.local`?
3. Did the Pod query the **exact absolute FQDN** and check server/rcode?
4. Is it a headless Service lacking ready endpoints, altering the answer?
5. Does the Corefile have the `kubernetes` plugin serving the right zone?
6. Are custom `rewrite`/`forward` rules routing internal names elsewhere?
7. Is the CoreDNS plugin watching/syncing from the Kubernetes API?
8. Is a negative/NXDOMAIN cache TTL still lingering right after Service creation?
9. Is a specific CoreDNS replica or NodeLocal cache out of sync?

Do not edit NetworkPolicy when the DNS server already **returned an authoritative NXDOMAIN** for a nonexistent name; the query already reached the resolver and received a reply, so prioritize name/zone/record.

## 32. When DNS PASSES yet Accessing the Service FAILS

This boundary must be kept distinct:

```text
DNS A: orders.shop.svc.cluster.local -> 10.96.120.15
                                                  |
                                                  v
                                          Service TCP/8080
                                                  |
                                kube-proxy/eBPF service dataplane
                                                  |
                                       EndpointSlice ready Pods
                                                  |
                                            targetPort 9090
                                                  |
                                          application listener
```

Test from an authorized Pod to an authorized endpoint:

```sh
# HTTP service example; not every Service exposes this endpoint
curl --connect-timeout 3 --max-time 10 \
  http://orders.shop.svc.cluster.local:8080/health
```

If `curl` is missing from the image, use the app client/logs or an owner-approved probe; never install packages into production Pods.

Post-DNS failure causes can include:

- Wrong Service port 8080; confusing `targetPort` 9090.
- EndpointSlice empty or lacking ready backends.
- CNI/`kube-proxy` Service translation error.
- Caller egress or backend ingress NetworkPolicy blocking TCP/8080/9090 per implementation.
- Backend Pod listening only on loopback, app crashed, or Readiness failing.
- TLS verify/SNI/Host mismatch when switching URLs.
- HTTP status 401/403/404/502 from app/ingress—not a DNS lookup failure.
- HTTP/2/gRPC or QUIC/UDP using distinct protocols and ports.

**Keep measurements separate:** DNS rcode and answer, TCP connect, TLS, HTTP status, request ID, and Pod endpoint/readiness. A ClusterIP answer starts the next network phase—it is not the final diagnosis.

## 33. Hypothesis and Discriminating Evidence Matrix

| Observation | Testable Hypothesis | Concrete Evidence |
|---|---|---|
| `orders` in `payments` fails, `shop` FQDN PASSES | Wrong namespace for short name | Pod search path, Service namespace |
| Pod `dnsPolicy: Default`, external PASSES/internal fails | Pod uses node DNS | Effective `resolv.conf`, PodSpec |
| Pod `dnsPolicy: None` with public nameserver | Custom DNS unaware of internal zone | `dnsConfig` and resolver query |
| Absolute FQDN NXDOMAIN, Service absent | Wrong resource name/namespace | `kubectl get svc -n...` |
| Headless FQDN NODATA, zero ready endpoints | No eligible endpoint records | EndpointSlice conditions/`publishNotReady` |
| ClusterIP A PASSES, TCP 8080 fails | Backend/dataplane/policy | EndpointSlice, `port`/`targetPort`, network trace |
| Only one node times out on DNS | NodeLocal agent/CNI node path | Node placement, DaemonSet logs, captures |
| Internal PASSES, external SERVFAIL | Upstream CoreDNS forward/stub | Corefile, forward metrics/logs |
| Both internal and external time out | DNS Service/NodeLocal/egress or DNS Pods | Pod nameserver, ClusterIP/backend tests |
| A PASSES, AAAA NODATA | IPv4-only Service | Service IP families, record types |
| App DoT/DoH fails, `dig` UDP/53 PASSES | App uses different resolver path | App DNS config, network/sidecar logs |
| Only TCP DNS fails | DNS TCP/53 policy | `dig +tcp` vs. UDP, CNI filter |
| External queries log multiple NXDOMAIN suffixes | `ndots:5` + search expansion | QNAME logs, Pod `resolv.conf` |
| One CoreDNS replica returns SERVFAIL | Replica-specific sync/CPU/cache | Per-Pod logs, endpoints, targeted tests |
| Newly created Service returns NXDOMAIN for some clients | Negative cache / propagation timing | TTL, NodeLocal cache, API changes |
| DNS times out under peak load | CoreDNS throttling/query burst/slow upstream | Latency/QPS metrics, CPU, retries |

This table guides the next measurement—it is **not** a conclusive lookup table. Match timestamp, qname, qtype, DNS server, source Pod, and path.

## 34. 12-Step Service DNS and CoreDNS Diagnostic Workflow

### Step 1 — Lock Symptom and Scope

Record Pod, namespace, node, app/version, timestamp, raw hostname, qtype, DNS/HTTP error, and request ID. Is one Pod affected, or a namespace/cluster? Separate short names from FQDNs.

### Step 2 — Check `kubectl` Context and Resource Identity

Confirm the right cluster/environment, Pod namespace, and target Service name/namespace. Do not edit YAML or DNS just because `kubectl get svc` lacked `-n`.

### Step 3 — Read Effective DNS Config Inside the Pod

Inspect `/etc/resolv.conf`, `dnsPolicy`, `dnsConfig`, and `hostNetwork`. Identify the nameserver the Pod actually uses, search path, and `ndots`.

### Step 4 — Contrast Short Name vs. Absolute FQDN

Query `orders`, `orders.shop.svc.cluster.local.`, and where relevant `orders.payments.svc.cluster.local.`, recording rcode/qtype/server. If only the short name fails, prioritize namespace/search logic.

### Step 5 — Inspect Service Object, Type, and Ports

Confirm the target Service exists, its ClusterIP/headless/ExternalName type, selector, `port`/`targetPort`, and IP families. Do not mistake Service port for Pod port.

### Step 6 — Inspect EndpointSlices and Readiness if App Connect Fails

When ClusterIP DNS PASSES, inspect endpoints, readiness, `addressType`, and ports. Never call it a Service DNS failure when the real problem is zero backends.

### Step 7 — Trace the DNS Service Path

Is the nameserver `kube-dns` ClusterIP or NodeLocal? Inspect DNS Service, EndpointSlices, and CoreDNS Pods, comparing tests from the same Pod/node and explicit servers.

### Step 8 — Compare UDP/TCP 53 and NetworkPolicy

On DNS timeouts, inspect CNI enforcement, caller egress, DNS ingress, node firewalls, and translations; test protocols as permitted. Do not alter policy just because a probe got no reply.

### Step 9 — Read Corefile and Identify Plugins/Zones

Record `kubernetes` zone, `forward` upstreams, `cache`, `rewrite`/stub, `fallthrough`, and `loop`. Separate internal from external query paths.

### Step 10 — Read DNS Pod/NodeLocal Logs/Metrics at Same Timestamp

Inspect CoreDNS replicas, readiness/events, QPS/latency/rcode, upstream errors, and API watch/RBAC. Do not infer zero queries reached CoreDNS from an `errors`-only log when query logging is disabled.

### Step 11 — Connect DNS to TCP/TLS/HTTP

Once an IP/alias is resolved, use Service port, EndpointSlice, and client app logs to verify transport, identity, and status. Never disable TLS verification to "fix" CoreDNS.

### Step 12 — Conclude and Verify Under Change Control

Document the evidence chain and uneliminated hypotheses; let owners approve any changes to Pod `dnsPolicy`, Corefile, NodeLocal, NetworkPolicy, or Deployments. Afterward, verify FQDNs/short names, UDP/TCP 53, Service responses, multiple namespaces/nodes, and security posture.

## 35. Practice Case A — Short Name Works Only in Namespace `shop`

**Symptom:** Pod `frontend` in `shop` connects to `orders:8080` cleanly; Pod `checkout` in `payments` gets NXDOMAIN for the same short name.

**Assumed evidence:**

```text
shop/frontend /etc/resolv.conf search:
  shop.svc.cluster.local svc.cluster.local cluster.local
payments/checkout /etc/resolv.conf search:
  payments.svc.cluster.local svc.cluster.local cluster.local
Service:
  orders exists in shop namespace only
Query:
  orders.shop.svc.cluster.local. A -> 10.96.120.15
  orders.payments.svc.cluster.local. A -> NXDOMAIN
```

**Interpretation:** Short names depend on the caller's namespace; CoreDNS answered accurately for two distinct QNAMEs. **Do not restart CoreDNS** to "share names." The app owner should use the cross-namespace Service FQDN or intended discovery mechanism.

## 36. Practice Case B — Pod `dnsPolicy: Default` Uses Node Resolver

**Symptom:** Pod `job-legacy` cannot resolve `orders.shop.svc.cluster.local.`, while other Pods in the same namespace PASS.

**Evidence:**

```text
job-legacy spec: dnsPolicy: Default
job-legacy resolv.conf nameserver: 192.0.2.53
healthy Pod: dnsPolicy: ClusterFirst
healthy Pod nameserver: 10.96.0.10
```

**Interpretation:** The failing Pod inherits a node resolver unaware of cluster zones. Review app requirements, node DNS config, Pod owner, and effective `resolv.conf`. Never modify CoreDNS ConfigMap when Pod queries aren't even going to cluster DNS.

## 37. Practice Case C — Pod Uses `dnsPolicy: None` Without Namespace Search Path

**Data:** Pod has `dnsPolicy: None` and `dnsConfig.nameservers` pointing to Cluster DNS, yet `searches` omits `payments.svc.cluster.local`. FQDN `orders.shop.svc.cluster.local.` PASSES while short name `orders` FAILS.

**Analysis:** Custom DNS config caused search expansion to skip expected suffixes. The passing FQDN proves the DNS server resolves the name properly; the fault lies in Pod resolver configuration/usage.

**Next step:** Read PodSpec, effective `resolv.conf`, and runtime resolver. The owner decides how to align naming/config; do not modify CoreDNS for one Pod with custom search domains.

## 38. Practice Case D — ClusterIP A Record Exists Despite Zero Ready Backends

**Data:**

```text
orders.shop.svc.cluster.local. A -> 10.96.120.15
kubectl get service orders -n shop:
  ClusterIP 10.96.120.15, port 8080, targetPort 9090
EndpointSlice:
  no ready endpoints
curl http://orders.shop.svc.cluster.local:8080:
  TCP connect fails or times out
```

**Analysis:** DNS returned the right **Service ClusterIP**. Missing ready backends prevent Service forwarding from serving requests. Check selector, readiness, `targetPort`, and Deployment/Pods; do not scale CoreDNS replicas to fix a TCP failure.

## 39. Practice Case E — Headless Service Does Not Return a ClusterIP-Style Address

**Data:** `db.shop` is a headless Service (`clusterIP: None`) with three backend Pods, only one currently Ready. An A query returns eligible endpoint IPs per state/conditions rather than a virtual ClusterIP.

**Analysis:** This may be expected headless behavior. If only one IP is returned, check EndpointSlice readiness and `publishNotReadyAddresses` before blaming CoreDNS. Since clients pick Pod IPs directly, networking/NetworkPolicy differs from ClusterIP; check each endpoint.

## 40. Practice Case F — ExternalName Returns CNAME, HTTPS Mismatch

**Data:**

```text
Service partner.shop: type ExternalName
externalName: api.partner.example
DNS query partner.shop.svc.cluster.local. -> CNAME api.partner.example.
TLS to https://partner.shop.svc.cluster.local -> hostname mismatch
```

**Analysis:** CoreDNS returned the exact CNAME defined on the Service. ExternalName **does not terminate TLS or rewrite Host/SNI**. The origin certificate is likely valid only for `api.partner.example`; the app/API owner must align hostname/TLS design rather than disabling verification or blindly altering CoreDNS zones.

## 41. Practice Case G — Only Pods on `node-A` Time Out on DNS

**Evidence:**

```text
Pod payments/A on node-A: nameserver 169.254.20.10, timeout
Pod payments/B on node-B: nameserver 169.254.20.10, PASS
CoreDNS Pods: Ready; kube-dns DNS Service reachable from node-B
```

**Analysis:** Suspect `node-A`'s NodeLocal DNSCache, node-specific CNI/firewall, or node pressure. Does not prove a global CoreDNS failure. Inspect the NodeLocal DaemonSet Pod/logs on that node, cache/upstream, node-local routing, and bounded query captures.

## 42. Practice Case H — NetworkPolicy Blocks DNS Egress

**Symptom:** Pods with label `tier=restricted` time out resolving both internal and external DNS, while other Pods in the same namespace PASS.

**Expected evidence:** Effective egress-deny policy selects the failing Pod, lacks a valid DNS allow path per CNI, and packet probes leave the app yet never reach the resolver or increment policy drop counters. Inspect NetworkPolicies, actual Pod/namespace labels, and pre-/post-Service-translation CNI enforcement.

**Conclusion:** This is a testable policy hypothesis—**do not blindly add `allow 0.0.0.0/0:53`**. Security/network owners must add a scoped allow rule to the real DNS resolver covering both UDP and TCP 53, matching IPs/labels and NodeLocal if applicable.

## 43. Practice Case I — External DNS SERVFAIL, Service DNS PASSES

**Symptom:** Pod resolves `kubernetes.default.svc.cluster.local.` and `orders.shop.svc.cluster.local.`, yet `api.partner.example.` returns SERVFAIL.

**Expected evidence:**

```text
Internal A -> NOERROR
External A -> SERVFAIL
CoreDNS Corefile (illustrative):
  kubernetes cluster.local ...
  forward . /etc/resolv.conf
CoreDNS log:
  upstream DNS lookup failed / timeout at relevant timestamp
```

**Analysis:** The `kubernetes` plugin serves the internal zone cleanly, while the upstream forwarder or conditional stub zone is failing. Read the actual Corefile, CoreDNS Pod resolver file, and upstream DNS reachability/RBAC/counters; do not modify the `kubernetes` plugin or rename namespaces.

**Limitation:** External SERVFAIL alone does not prove upstream is unreachable; authoritative zones, DNSSEC, policy, or CoreDNS resource pressure can also cause it.

## 44. Practice Case J — CoreDNS Corefile Configured with Wrong Cluster Domain

**Data:** Kubelet injects Pod search suffix `shop.svc.company.internal`, yet CoreDNS `kubernetes` plugin serves a different zone due to misconfiguration after a migration.

**Symptom:** FQDNs using the Pod search path get NXDOMAIN or forward elsewhere, while external domains resolve.

**Analysis:** Pods and CoreDNS **disagree on cluster domain/zone ownership**. Compare kubelet DNS settings, effective Pod `resolv.conf`, Service records, and the Corefile loaded by each replica. Only platform owners should alter cluster DNS domains or Corefiles after assessing all workloads and a rollout plan; do not patch individual Pods to mask architectural inconsistency.

## 45. Practice Case K — `ndots:5` Triggers Multiple NXDOMAIN Queries Yet Final Request Succeeds

**Data:** A client calls `api.partner.example`. CoreDNS metrics/logs show several queries ending in `.payments.svc.cluster.local` returning NXDOMAIN; finally absolute `api.partner.example.` returns A and the app connects.

**Analysis:** With `ndots:5` and search lists, suffixed variants are tried first. **Seeing NXDOMAINs in logs does not mean user requests failed**, nor does it prove `api.partner.example` was deleted.

**Test:** Record exact qnames, qtypes, source Pod, resolver config, full request timeline, and cache hits. If QPS is high, owners can consider measured optimizations; do not change cluster-wide `ndots` from a single example.

## 46. Practice Case L — Newly Created Service Still Returns NXDOMAIN on Some Nodes

**Context:** After rolling out Service `offers.shop`, CoreDNS already holds the data from the Kubernetes API, yet some NodeLocal DNSCaches or app caches retain negative responses cached before the Service existed.

**Hypothesis:** Negative caching/propagation timing, differing node/resolver paths, or plugin sync lag.

**Test:** Record creation timestamp, DNS TTL/rcode, Pod nameserver, CoreDNS/NodeLocal source, per-node queries in the same window, and Service identity. Do not run mass flushes/restarts of NodeLocal/CoreDNS, which destroy evidence and impact the whole cluster.

**Conclusion:** Post-rollout queries can differ from pre-rollout queries; build a chronology rather than concluding "CoreDNS returns wrong answers" from two unaligned snapshots.

## 47. Practice Case M — Only the Second CoreDNS Replica Returns SERVFAIL

**Symptom:** DNS queries via the Service ClusterIP intermittently PASS and SERVFAIL; CoreDNS runs multiple replicas.

**Expected evidence:** When probed per authorized endpoint, CoreDNS replica A answers accurately; replica B has API watch/RBAC/CPU errors or timeouts while remaining listed in EndpointSlices temporarily.

**Analysis:** `kubectl logs deployment/coredns` may read only one replica and miss the broken instance. Inspect each Pod's logs, readiness, timestamps, and—if authorized—query individual DNS Pod endpoints to isolate. **Never scale down** or delete Pod B arbitrarily without owner and evidence.

**Limitation:** Varying replies across attempts can also reflect NodeLocal cache, differing QNAMEs/suffixes, or alternate paths—not solely a broken replica.

## 48. Practice Case N — DNS Over UDP PASSES, TCP/53 FAILS

**Data:** A Pod resolves small A records over UDP cleanly, yet when a client/tool requests TCP DNS, the connect/response fails. Workloads receiving large/truncated DNS answers suffer random failures.

**Analysis:** NetworkPolicy or firewall/CNI may permit UDP/53 while blocking TCP/53, or the CoreDNS Service/endpoint may not handle TCP as designed. Check `kubectl get svc kube-dns`, `dig +tcp` inside the real Pod, logs/counters, and active policies.

**Conclusion:** One passing UDP query does not prove DNS resolution can handle TCP fallback. Owners must scope ACLs properly for the DNS endpoint.

## 49. Practice Case O — DNS A Returns ClusterIP yet HTTP Returns 503

**Context:** `orders.shop.svc.cluster.local.` returns `10.96.120.15` NOERROR, TCP connects to the Service via proxy/ingress, yet HTTP returns `503`. EndpointSlice shows backends unready or upstream overloaded.

**Analysis:** DNS completed its job returning the Service address. Prioritize proxy/app logs, EndpointSlice/readiness, HTTP status, `targetPort`, flow-matching NetworkPolicies, and request IDs; do not change CoreDNS cache TTLs to fix 503.

**Note:** Depending on deployment, TCP may terminate at a sidecar/proxy before the failing backend; draw each connection separately instead of assuming every 503 comes from `kube-proxy`.

## 50. Practice Case P — Java App Keeps Old IP Even After `nslookup` Shows New IP

**Symptom:** Inside the same Pod, `nslookup orders.shop.svc.cluster.local.` returns the new Service IP, yet a Java app keeps sending traffic to the old IP after recreation/migration, causing timeouts.

**Hypothesis:** Runtime DNS cache / connection pooling, hardcoded IP in app config, service mesh DNS interception, or logs reflecting an older request.

**Test:** Check the actual remote IP in app logs/sockets when the failure occurs, read JVM DNS cache settings (if authorized), connection pool lifetime, DNS records/TTL, and CoreDNS response timeline. On regular ClusterIP recreation, the IP can change; an un-restarted app Pod can hold the stale address in cache. Do not mass-restart before confirming owner and rollback.

**Conclusion:** A current `nslookup` succeeding does not prove the app's sockets switched IPs; the root cause may be app caching/pooling rather than CoreDNS returning stale answers.

## 51. Self-Check Exercises with Answers

### Exercise 1 — DNS Service FQDN Structure

**Prompt:** Service `orders` is in namespace `shop` under cluster domain `cluster.local`. What is the DNS FQDN?

**Answer:** `orders.shop.svc.cluster.local`, and in absolute trailing-dot form `orders.shop.svc.cluster.local.`. For custom cluster domains, substitute `cluster.local` accordingly.

### Exercise 2 — Why Does Short Name `orders` Work in `shop` but Not in `payments`?

**Answer:** Search domains match the caller's namespace: `orders` expands to `orders.shop.svc.cluster.local` from a `shop` Pod, whereas a `payments` Pod tries `orders.payments.svc.cluster.local`. Use the target FQDN or intended discovery mechanism; insufficient to blame CoreDNS.

### Exercise 3 — Does Every Pod Use the `kube-dns` ClusterIP as Nameserver?

**Answer:** No. `dnsPolicy`, `dnsConfig`, `hostNetwork`, NodeLocal DNSCache, custom DNS implementations, and network setups alter `resolv.conf`. Inspect the **exact Pod** or equivalent evidence.

### Exercise 4 — What Does `ndots:5` Mean?

**Answer:** Many resolvers use the dot count in a name to decide when to try the raw name vs. appending search suffixes. Names with fewer than 5 dots may try search-expanded names first; exact behavior depends on libc/runtime/tool.

### Exercise 5 — What Is the Trailing-Dot FQDN Used For?

**Answer:** A trailing dot marks an absolute DNS name and strips search-path expansion from DNS tests. Do not blindly rewrite production HTTPS URLs with trailing dots without checking Host/SNI/TLS effects.

### Exercise 6 — Does a ClusterIP A Record Exist When the Service Has Zero Endpoints?

**Answer:** A regular ClusterIP Service can still have an A record pointing to its virtual ClusterIP even when EndpointSlices contain zero ready backends. DNS PASSING does not guarantee TCP/HTTP PASSES.

### Exercise 7 — How Does a Headless Service Return IPs?

**Answer:** Normally returns A/AAAA records of eligible endpoints rather than a single virtual ClusterIP. Returned addresses depend on EndpointSlices, readiness, and `publishNotReadyAddresses` as configured.

### Exercise 8 — Does ExternalName Create IP Forwarding?

**Answer:** No. ExternalName normally supplies a CNAME to an external hostname without creating a virtual ClusterIP or TCP proxy. TLS Host/SNI/cert alignment may need separate design.

### Exercise 9 — What Does an SRV Record Require?

**Answer:** The Service must declare a named port (and protocol). Example query: `_http._tcp.orders.shop.svc.cluster.local.`; most HTTP clients do not consume SRV automatically.

### Exercise 10 — How Does `dnsPolicy: Default` Differ from `ClusterFirst`?

**Answer:** `Default` normally inherits node DNS settings via kubelet; `ClusterFirst` uses cluster DNS for service names. A `Default` Pod may lack internal zone resolution. Read the effective `resolv.conf` rather than guessing from the policy name.

### Exercise 11 — With `hostNetwork`, Which `dnsPolicy` Provides Cluster DNS?

**Answer:** `ClusterFirstWithHostNet` is used for `hostNetwork` Pods needing cluster-first DNS. Read effective config and test in the real Pod; never force-edit production DaemonSets without a change plan.

### Exercise 12 — How Does NXDOMAIN Differ from SERVFAIL?

**Answer:** NXDOMAIN states the name does not exist in the queried zone/view; SERVFAIL states the DNS server failed to complete processing. SERVFAIL does not mean the name doesn't exist. Inspect QNAME/QTYPE, DNS server, and logs/rcodes.

### Exercise 13 — Does NOERROR with an Empty A Answer Prove the Service Does Not Exist?

**Answer:** No. It might have AAAA instead of A, or use a different query/Service type. Inspect Service IP families, CNAME/headless records, qtype, and authoritative zone.

### Exercise 14 — CoreDNS `kubernetes` Plugin vs. `forward`?

**Answer:** The `kubernetes` plugin serves its configured Kubernetes zones, e.g., `cluster.local`; `forward` normally relays remaining queries upstream per Corefile. Never infer from Corefile line order that all queries hit `forward`.

### Exercise 15 — Does a Ready CoreDNS Deployment Prove Cluster-Wide DNS Health?

**Answer:** No. Caller Pods may be blocked by NetworkPolicy, node-local agents can fail, individual DNS replicas can degrade, or a name/zone can legitimately return NXDOMAIN. Run DNS probes scoped by namespace and node.

### Exercise 16 — `kube-dns` Service Has an IP Yet Zero Ready DNS EndpointSlices?

**Answer:** DNS Service traffic likely cannot be served properly. Check CoreDNS Pod availability/readiness, DNS Service/EndpointSlice, dataplane, and logs; do not blame app DNS policy solely because the ClusterIP exists.

### Exercise 17 — How Can NodeLocal Cache Cause a Single-Node Failure?

**Answer:** Each node runs its own agent/cache/path; `node-A`'s agent or node egress failing can time out Pods on `node-A` while `node-B` stays healthy. Compare placement, nameservers, per-node DaemonSet Pods/logs, and queries.

### Exercise 18 — Is CNI NetworkPolicy Allowing UDP/53 Enough?

**Answer:** Not always. DNS can use TCP/53 for large/truncated responses or TCP-enforcing clients. Also verify pre-/post-DNAT enforcement, NodeLocal, and actual CoreDNS selectors/labels.

### Exercise 19 — Does `dig @10.96.0.10` Represent a Pod Using NodeLocal `169.254.20.10`?

**Answer:** No. Specifying a DNS server overrides the test's default nameserver; to test the Pod's real path, query without forcing `@server` and record `SERVER`, or explicitly contrast both servers as distinct controls.

### Exercise 20 — If Internal Service DNS PASSES and External DNS SERVFAILS, What Do You Check?

**Answer:** Suspect CoreDNS forwarding/upstreams/stub zones, node resolver, DNSSEC, or upstream ACLs while reading Corefile and logs. Do not claim the CoreDNS Kubernetes plugin is broken when internal records resolve cleanly.

### Exercise 21 — If A Returns the Right ClusterIP Yet `curl` Times Out, Is CoreDNS Broken?

**Answer:** Not proven. Check Service `port`/`targetPort`, EndpointSlices, ready Pods, CNI/NetworkPolicy, service dataplane, routing/TCP/TLS, and app logs. DNS already returned the record.

### Exercise 22 — Why Is `dig +short` Insufficient for DNS Errors?

**Answer:** It hides DNS rcode, TTL, server/timing, and record metadata. Use full/comments/answer `dig` output to distinguish NXDOMAIN, SERVFAIL, NODATA, and timeouts.

### Exercise 23 — Does a New Debug Pod PASSING Prove the Workload Pod PASSES?

**Answer:** No. A debug Pod can differ in namespace, labels, ServiceAccount, sidecar, Node, NetworkPolicy, and `dnsPolicy`. If an approved debug Pod is necessary, document differences and bound the conclusion.

### Exercise 24 — Should You Restart CoreDNS After an `orders` Resolution Error?

**Answer:** Not automatically. First verify name/namespace, Pod `resolv.conf`, Service, DNS rcode, Corefile, NodeLocal, NetworkPolicy, and CoreDNS logs. Restarting destroys evidence and impacts the entire cluster.

### Exercise 25 — When Is There Enough Basis to Call CoreDNS Configuration the Root Cause?

**Answer:** When an evidence chain holds: QNAME/QTYPE falls under a zone CoreDNS should serve; exact Pod and nameserver are verified; queries actually reach the CoreDNS path rather than stopping in app cache; the live loaded Corefile shows a misconfigured zone/plugin/forward/rewrite against design; logs/metrics and controlled tests rule out naming/NetworkPolicy/Service dataplane; and after an approved fix, queries and application workflows succeed with no regression. If any link is missing, report "suspected CoreDNS config," not absolute certainty.

## 52. Kubernetes DNS Incident Report Template

```text
Incident: checkout cannot resolve cross-namespace orders service
Cluster/context: approved staging cluster-01
Time window: 2026-12-08T10:10:00+07:00 -> 10:20:00+07:00
Caller:
  Pod=checkout-7d9; namespace=payments; node=node-A
  dnsPolicy=ClusterFirst; hostNetwork=false
  image/runtime and ServiceAccount recorded if relevant
Target:
  Service=orders, namespace=shop, ClusterIP=10.96.120.15
  servicePort=8080/tcp, targetPort=9090
Application QNAME: orders
Expected FQDN: orders.shop.svc.cluster.local.
Pod resolver:
  nameserver=10.96.0.10
  search=payments.svc.cluster.local svc.cluster.local cluster.local
  ndots=5
DNS tests from same Pod:
  orders (short name): NXDOMAIN or failed in app resolver
  orders.shop.svc.cluster.local. A: NOERROR 10.96.120.15
  queried resolver IP, query time and qtype documented
Kubernetes objects:
  Service exists in shop namespace
  EndpointSlice ready conditions checked separately
CoreDNS path:
  kube-dns Service/EndpointSlices and Pod readiness observed
  Corefile actual zone verified
  No evidence of CoreDNS server outage for exact FQDN
NetworkPolicy:
  caller egress and kube-system DNS ingress reviewed
Transport:
  FQDN HTTP/TCP test to Service port pending
Hypothesis:
  short name looked up relative to caller namespace,
  while target Service is in another namespace
Confirmed:
  exact FQDN resolves to expected ClusterIP from caller Pod
Not confirmed:
  application-selected IP, full HTTP transaction after change
Recommended:
  app owner review service discovery name; make approved config fix
Post-change verification:
  verify app query, DNS rcode, TCP/TLS/HTTP status,
  check cross-namespace traffic policy and request ID
Safety:
  no CoreDNS ConfigMap, dnsPolicy or NetworkPolicy edits performed
```

**Assumed template**: results are instructional only. Never mark "network policy checked," "CoreDNS healthy," or "IP selected" unless actually measured. When DNS logs containing internal QNAMEs are required, bound scope/timestamps, sanitize data, and obey retention policies.

### 52.1. Evidence-Based Conclusion Statement Example

> "Pod `checkout` in namespace `payments` queries short name `orders` and finds no Service in its own namespace. Querying the absolute FQDN `orders.shop.svc.cluster.local.` against the configured resolver returns the right ClusterIP; Service `orders` exists in namespace `shop`. Evidence supports a cross-namespace naming/search-path error rather than a global CoreDNS outage. End-to-end HTTP after updating the name in the application is not yet measured; owner verification needed."

That statement separates **observed**, **hypothesis**, and **unverified steps**, without declaring the issue fixed merely because one DNS query passed.

## 53. Checklist Before Concluding

- [ ] Recorded cluster/context, Pod, caller namespace, node, runtime/app, timestamp, and request ID.
- [ ] Recorded raw queried QNAME, QTYPE, DNS server queried by tool, and IP family.
- [ ] Separated short names, cross-namespace names, Service FQDNs, and trailing-dot absolute queries.
- [ ] Verified actual cluster domain; did not hardcode `cluster.local` on a customized cluster.
- [ ] Read effective `/etc/resolv.conf` of the exact Pod, especially `nameserver`, `search`, and `ndots`.
- [ ] Checked `dnsPolicy`, `dnsConfig`, `hostNetwork`, and application resolver behavior.
- [ ] Distinguished default app resolver behavior from `dig @server` and `dig +short`.
- [ ] Checked A/AAAA/SRV/CNAME per Service and record type; did not confuse NODATA with NXDOMAIN.
- [ ] Verified Service name/namespace/type, ClusterIP/headless/ExternalName, and ports.
- [ ] Inspected EndpointSlices/readiness and `port`/`targetPort` when DNS PASSES yet TCP/HTTP FAILS.
- [ ] Separated CoreDNS Service issues from application Service issues.
- [ ] Determined whether the Pod uses `kube-dns` ClusterIP or NodeLocal DNSCache; compared across nodes.
- [ ] Checked `kube-dns` Service/EndpointSlice/CoreDNS replicas and server Pod readiness.
- [ ] Read the live Corefile covering `kubernetes` zone, `forward`, `cache`, and `fallthrough`/rewrites.
- [ ] Checked CoreDNS logs/metrics for exact replicas/timestamps; did not infer missing queries from `errors`-only logs.
- [ ] Inspected NetworkPolicy and actual CNI enforcement/labels, separating UDP/TCP 53.
- [ ] On DNS timeouts, bounded Pod→DNS Service/NodeLocal→CoreDNS→upstream→reply.
- [ ] If only external fails, checked forwarding/upstreams/stub zones without altering cluster plugins.
- [ ] If only one node fails, checked NodeLocal/CNI/node pressure before declaring a global outage.
- [ ] If `ndots` causes multiple NXDOMAINs, inspected full QNAME sequence and request outcome rather than one log line.
- [ ] Considered negative cache, TTL, application DNS caches, and connection reuse along the timeline.
- [ ] Did not treat DNS record PASS as a substitute for Service dataplane or TCP/TLS/HTTP checks.
- [ ] Did not treat a new debug Pod as equivalent when labels/policy/namespace differ.
- [ ] Avoided editing `dnsConfig`/Corefile/NetworkPolicy, restarting Pods, or flushing caches without owner/rollback.
- [ ] Reported clear evidence, uncertainty, change owner, and post-fix verification across multiple nodes and namespaces.

**Conclusion:** Diagnosing DNS in Kubernetes must start from the **QNAME and namespace of the failing Pod**, then check search paths/`ndots` and the nameserver in `/etc/resolv.conf`. Next, cross-check the Service FQDN against the Service object, Service type (ClusterIP/headless/ExternalName), and EndpointSlices; distinguish the `kube-dns` Service, CoreDNS plugin zones and forwarding/upstreams, NodeLocal DNSCache, and NetworkPolicy/CNI. An NXDOMAIN query may simply reflect the wrong namespace or search suffix; a DNS timeout does not automatically prove CoreDNS crashed; a valid A record does not prove the HTTP backend works. Only by inspecting exact queries/rcodes, Pod DNS policy, Corefile, logs, and each connection boundary can we locate the fault source without modifying configurations by guesswork—that is the evidence-based troubleshooting workflow of `NETWORK_TROUBLESHOOTING`.
