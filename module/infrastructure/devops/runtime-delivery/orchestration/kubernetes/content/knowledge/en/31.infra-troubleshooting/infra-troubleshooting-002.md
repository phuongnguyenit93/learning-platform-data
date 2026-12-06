# DNS Fails to Resolve or Returns Unexpected Results

> **Chapter:** Infrastructure Troubleshooting
>
> **Context:** In Kubernetes, DNS enables workloads to locate Services and names outside the cluster. When an application encounters name resolution errors, unexpected IP addresses, or connects to the wrong destination, you must investigate along the chain **application → Pod DNS resolver → DNS Service/CoreDNS → Service/EndpointSlice records or upstream DNS** to pinpoint the true cause and restore desired state.

## 1. Correctly Identifying a DNS Incident

An application request may fail with messages such as:

~~~text
java.net.UnknownHostException: payment-api
curl: (6) Could not resolve host: payment-api
nslookup: can't resolve 'payment-api'
;; connection timed out; no servers could be reached
~~~

These messages are not enough to conclude "CoreDNS is broken". There are at least three separate questions:

1. **Which name is the application querying?** A short name, an FQDN, wrong namespace, or wrong cluster domain?
2. **What does DNS return?** No record, server error, timeout, or a valid IP that is not the expected one?
3. **Once an IP is obtained, does connecting to the target application succeed?** DNS resolves only one part of the path; successful DNS does not guarantee the Service has healthy endpoints.

For example: a frontend in the `web` namespace calls `payment-api`, while the Service resides in the `payments` namespace. Under standard DNS configuration, the short name `payment-api` from a Pod in namespace `web` is searched under the current namespace, such as `payment-api.web.svc.cluster.local`. If only `payment-api.payments.svc.cluster.local` exists, the fault lies in the **queried name**, not necessarily in CoreDNS.

Conversely, if both `kubernetes.default.svc.cluster.local` and external names time out from multiple Pods, the investigation shifts to the DNS Service, CoreDNS, NodeLocal DNSCache, network path, or egress policies.

### Learning Objectives

After this lesson, you will be able to:

- Explain how Kubernetes DNS resolves Service names through the `kube-dns` Service/CoreDNS, the Pod resolver, and search domain rules.
- Distinguish `NXDOMAIN`, `SERVFAIL`, timeouts, wrong records, stale caches, and post-resolution connection failures.
- Use `kubectl`, `nslookup`/`dig`, Pod `/etc/resolv.conf`, Service, EndpointSlice, and CoreDNS logs to isolate the problem.
- Check the impact of `dnsPolicy`, `hostNetwork`, NetworkPolicy, NodeLocal DNSCache, and upstream DNS.
- Remediate through the managed configuration source, minimize production impact, and confirm results by querying from the affected Pod and verifying the application.

## 2. The DNS Model in Kubernetes

### 2.1. Path of a Query

~~~mermaid
flowchart LR
    A["Application in Pod"] --> R["Pod resolver<br/>/etc/resolv.conf"]
    R --> D{"Target DNS<br/>for Pod"}
    D -->|ClusterIP DNS Service| S["Service kube-dns<br/>usually in kube-system"]
    D -->|NodeLocal DNSCache| N["DNS cache on node"]
    N --> S
    S --> C["CoreDNS pods"]
    C -->|Name in cluster zone| K["kubernetes plugin<br/>Service / EndpointSlice"]
    C -->|External name| F["forward plugin<br/>upstream resolver"]
    F --> X["External DNS"]
    K --> C
    X --> F
    C --> A
~~~

This diagram is conceptual: NodeLocal DNSCache may forward queries according to its own configuration, and a cluster may use a DNS add-on other than CoreDNS. In many clusters, a Service named `kube-dns` in the `kube-system` namespace fronts the CoreDNS Pods. Application Pods send queries to the IP listed in `/etc/resolv.conf`, typically the DNS Service ClusterIP or a local IP provided by NodeLocal DNSCache.

CoreDNS typically handles the following tasks:

- Answering records for Services and certain other Kubernetes names in the cluster zone, such as `cluster.local`, via the `kubernetes` plugin.
- Forwarding external names, such as `api.example.org`, to an upstream resolver via `forward` or an equivalent plugin.
- Caching results according to configuration and TTL; in some environments, NodeLocal DNSCache provides an additional caching layer close to Pods.

**Do not assume defaults:** not every cluster uses the `cluster.local` domain, a Deployment named `coredns`, a DNS Service named `kube-dns`, or the same management ports and DNS IPs. These are common values; verify the actual configuration before intervening.

### 2.2. Pods use /etc/resolv.conf to locate DNS

Example contents inside a Pod in the `web` namespace:

~~~text
nameserver 10.96.0.10
search web.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

- `nameserver`: where the resolver sends DNS queries. The IP above is only an example; other clusters may use different IPs, especially when NodeLocal DNSCache is enabled.
- `search`: suffixes tried for non-absolute names. The short name `payment-api` may be evaluated sequentially with the namespace suffix, Service zone, and cluster zone.
- `ndots:5`: names with fewer than 5 dots are typically tried with search suffixes before being queried as an absolute name; exact behavior depends on the resolver and can generate multiple DNS queries.
- A trailing dot, such as `payment-api.payments.svc.cluster.local.`, denotes an absolute DNS name, avoiding search suffix expansion.

A full name **without a trailing dot** may still be tried against search paths first by the resolver, even when the reader assumes it is already an FQDN. When troubleshooting, use a trailing dot to test a specific record accurately, then verify how the application actually issues queries.

**Note:** `ndots` affects query order and latency; it does not directly turn a valid Service name into a different Service. Do not change `ndots` cluster-wide before verifying names, domains, caches, and actual query results.

### 2.3. dnsPolicy and hostNetwork

| Pod Configuration | Operational Meaning | Common Mistakes |
|---|---|---|
| `dnsPolicy: ClusterFirst` | Common default for regular Pods; prioritizes cluster DNS | Cannot resolve Services if DNS Service or network path to DNS fails |
| `dnsPolicy: Default` | Inherits the node's resolver per kubelet configuration | Node lacks search domains or cluster DNS access, so Service names fail to resolve |
| `dnsPolicy: None` | Disables default DNS setup; configured via `dnsConfig` | Missing or incorrect nameserver/search when configured manually |
| `dnsPolicy: ClusterFirstWithHostNet` | Intended for `hostNetwork: true` Pods that need cluster DNS | Using `ClusterFirst` with `hostNetwork` may fall back to node DNS behavior |

Here `Default` refers to the Pod's DNS policy, not the `default` namespace. Distinguish these two clearly in incident reports.

Inspect directly:

~~~bash
kubectl -n web get pod <POD_NAME> -o jsonpath='{.spec.dnsPolicy}{"\n"}'
kubectl -n web get pod <POD_NAME> -o jsonpath='{.spec.hostNetwork}{"\n"}'
kubectl -n web get pod <POD_NAME> -o yaml
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- cat /etc/resolv.conf
~~~

`/etc/resolv.conf` inside the container reflects what a standard application sees. With applications using custom DNS libraries, sidecars, a service mesh, or JVM caching, the actual path can be more complex.

## 3. Service DNS Names and Records

### 3.1. Short name, namespace-qualified name, and FQDN

Suppose a Service has:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: payment-api
  namespace: payments
spec:
  selector:
    app: payment-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

With the common default cluster domain `cluster.local`:

| Queried Name | Usual Meaning |
|---|---|
| `payment-api` | Looks up a Service in the **calling Pod's namespace** via search suffixes |
| `payment-api.payments` | Usually expands to Service `payment-api` in namespace `payments`, depending on search configuration |
| `payment-api.payments.svc.cluster.local` | Standard full name for the Service in namespace `payments` |
| `payment-api.payments.svc.cluster.local.` | Absolute name, no search suffix applied |
| `payment-api.web.svc.cluster.local.` | Service `payment-api` in namespace `web`; a **different** name |

Do not infer the target namespace from the application name. If the caller is in `web` and the Service is in `payments`, the reliable approach is `payment-api.payments.svc.cluster.local` or an explicit environment-configured name.

### 3.2. ClusterIP, headless, and ExternalName Services

| Service Type | Typical DNS Return | Interpretation Notes |
|---|---|---|
| Standard `ClusterIP` | A/AAAA pointing to the ClusterIP matching the Service's IP families | Having a DNS record **does not guarantee** Ready backend Pods |
| `Headless` with `clusterIP: None` and selector | A/AAAA for eligible endpoint addresses, usually depending on ready status and EndpointSlice | May return no address records if no endpoints are published |
| `ExternalName` | CNAME pointing to the configured hostname | Does not create a proxy IP or perform TLS validation on behalf of the app |
| Service with named ports | May have SRV records such as `_http._tcp.payment-api.payments.svc.cluster.local.` | SRV holds port and target host info; semantics differ between standard and headless Services |

When querying A/AAAA records, do not insist on receiving both IPv4 and IPv6. A single-stack cluster may not return records for the other family; a "no AAAA record" response is not an error if the application can use A records.

**Common trap:** `nslookup payment-api.payments.svc.cluster.local` returns the right ClusterIP, yet `curl` to the Service still times out. Possible causes include an empty EndpointSlice, non-Ready Pods, wrong port/`targetPort`, NetworkPolicy, CNI, or the application not listening. This is a **post-DNS** issue—redirect the investigation accordingly.

### 3.3. How do EndpointSlice and readiness relate?

For Services with a selector, EndpointSlice represents the backends associated with the Service. If a container just started and its readiness probe has not passed yet, the endpoint is not ready to serve traffic. For headless Services, this also affects the addresses DNS publishes; `publishNotReadyAddresses` can alter this behavior for special cases such as certain StatefulSets.

~~~bash
kubectl -n payments get service payment-api -o wide
kubectl -n payments describe service payment-api
kubectl -n payments get endpointslices -l kubernetes.io/service-name=payment-api -o wide
kubectl -n payments get pods -l app=payment-api -o wide
~~~

If a Service has no selector, EndpointSlices may be managed manually or by another controller; you cannot assume all backends come from Pods labeled `app=payment-api`. When a selector exists, compare the **Service selector against actual Pod labels** before concluding a DNS bug.

## 4. Distinguishing DNS Response Types

When `dig` is available, inspect the `status` field in the response. `nslookup` can collapse different status codes into simplified messages, especially in the BusyBox version.

| Observed Result | Primary Meaning | Priority Investigation |
|---|---|---|
| `NOERROR` + correct A/AAAA | Name resolution succeeded | If requests still fail: inspect endpoints, ports, connectivity, and the application |
| `NXDOMAIN` | Resolver/authority reports the DNS name does not exist | Wrong name, wrong namespace, wrong cluster domain, missing Service, search path |
| `NOERROR` with no record of requested type | Name may exist but has no matching record type (NODATA) | Query the right A/AAAA/SRV; IP family and Service type |
| `SERVFAIL` | DNS server could not complete processing the query | CoreDNS plugin/forward, upstream DNS, loops, internal issues |
| `REFUSED` | DNS server refused the query | Policy or configuration of resolver/upstream |
| Timeout / DNS unreachable | No response received within timeout | Nameserver, NetworkPolicy, firewall, CNI, overloaded CoreDNS, NodeLocal cache |
| Unexpected or occasionally changing IP | Can be valid for headless Services, multiple IP families, cache/rollout; or wrong target | Service type, EndpointSlice, TTL, cache, queried DNS server |
| DNS returns IP but connection fails | DNS record may be valid; failure occurs after lookup | Service/EndpointSlice, app port, TLS, policy, routing |

An `NXDOMAIN` does not prove CoreDNS "is dead"; a healthy CoreDNS can return `NXDOMAIN` very quickly for a nonexistent name. Conversely, a timeout is fundamentally different from "name does not exist". Use this distinction to avoid fixing the wrong component.

Reference commands if `dig` is available in the container:

~~~bash
dig payment-api.payments.svc.cluster.local. A
dig payment-api.payments.svc.cluster.local. AAAA
dig +short payment-api.payments.svc.cluster.local. A
dig +tcp payment-api.payments.svc.cluster.local. A
~~~

`dig +tcp` forces DNS queries over TCP and helps compare against standard UDP. Missing TCP/53 sometimes only surfaces with large responses or when clients fall back to TCP, so both UDP and TCP port 53 must be considered in network policies.

## 5. Ordered Diagnostic Runbook

Suppose a `frontend` Pod in namespace `web` calls Service `payment-api` in namespace `payments` and reports `UnknownHostException`. Substitute namespace, Pod, container, and cluster domain names for your actual environment.

### Step 1 — Scope the issue and record the error name

Collect:

- The **exact DNS name used by the application**, including namespace, dots, port, and hostname configuration.
- Caller Pod/namespace/node/version; whether the error occurs in one Pod, one node, or across the cluster.
- When it started, and whether it coincides with an application rollout, CoreDNS deployment, NetworkPolicy change, or CNI configuration edit.
- Whether it affects internal Kubernetes names, external names, or both.

~~~bash
kubectl -n web get pods -o wide
kubectl -n web describe pod <POD_NAME>
kubectl -n web get deployment frontend -o yaml
~~~

If the application logs a Java `UnknownHostException`, record the hostname before the colon, while avoiding exposing URLs containing tokens, headers, or sensitive data.

### Step 2 — Test a known Kubernetes name and the target name

From **inside the failing Pod** (if DNS tools are present):

~~~bash
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- nslookup kubernetes.default.svc.cluster.local.
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- nslookup payment-api.payments.svc.cluster.local.
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- nslookup payment-api
~~~

The last two queries test two different things: the FQDN of the Service in the correct namespace, and the short name from the caller's namespace. If the FQDN works while the short name fails, check search domains and namespaces. If even `kubernetes.default...` times out, the issue is broader than a single Service.

To distinguish internal from upstream DNS, you can also query an organization-approved public name:

~~~bash
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- nslookup example.org.
~~~

If a minimal container lacks `nslookup` or `dig`, use a temporary diagnostic Pod in the same namespace/network policy or an organization-approved ephemeral debug container. **Do not conclude DNS is broken just because the command returns "executable file not found".** Results from a separate debug Pod may differ from the real Pod if DNS policy, node, service account, network policy, or sidecars differ.

### Step 3 — Inspect the resolver inside the Pod

~~~bash
kubectl -n web exec <POD_NAME> -c <CONTAINER_NAME> -- cat /etc/resolv.conf
kubectl -n web get pod <POD_NAME> -o jsonpath='{.spec.dnsPolicy}{"\n"}'
kubectl -n web get pod <POD_NAME> -o jsonpath='{.spec.dnsConfig}{"\n"}'
kubectl -n web get pod <POD_NAME> -o jsonpath='{.spec.hostNetwork}{"\n"}'
~~~

Ask:

- Is `nameserver` the right DNS IP for Pods, or a node resolver unaware of cluster zones?
- Does the search domain include the namespace and the right cluster domain?
- With `dnsPolicy: None`, is `dnsConfig.nameservers` valid?
- Does the Pod have `hostNetwork: true` while using `ClusterFirst` instead of `ClusterFirstWithHostNet`?
- Do failing and healthy Pods have different `/etc/resolv.conf` contents?

A `169.254.x.x` address can be NodeLocal DNSCache in specific setups; do **not** assume a link-local address is wrong without checking the DNS architecture.

### Step 4 — Inspect Service name, namespace, and endpoints

~~~bash
kubectl -n payments get svc payment-api -o yaml
kubectl -n payments get endpointslices -l kubernetes.io/service-name=payment-api -o yaml
kubectl -n payments get pods -l app=payment-api -o wide
~~~

Compare `metadata.name`, `metadata.namespace`, `spec.type`, `spec.clusterIP`, `spec.clusterIPs`, `spec.selector`, `spec.ports`, and `EndpointSlice.endpoints[].conditions.ready`.

For a ClusterIP Service, **having a ClusterIP with an empty EndpointSlice** does not normally remove the Service's DNS record, though requests to that IP may fail. For a headless Service, unready or nonexistent endpoints can prevent any backend addresses from being published. For `ExternalName`, verify `spec.externalName` and upstream CNAME resolution.

### Step 5 — Inspect the DNS Service and CoreDNS

In common clusters:

~~~bash
kubectl -n kube-system get service kube-dns -o wide
kubectl -n kube-system get endpointslices -l kubernetes.io/service-name=kube-dns -o wide
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get deployments
kubectl -n kube-system logs deployment/coredns --tail=100 --since=15m
~~~

The `logs deployment/coredns` command assumes the workload is named `coredns` and deployed as a Deployment. In managed environments or custom DNS add-ons, locate the actual workload first; do not alter system manifests simply because the Deployment name differs from the example.

Signs to check:

- Are CoreDNS replicas `Ready`, or `Pending`/`CrashLoopBackOff`?
- Does the DNS Service have healthy endpoints and the right DNS ports?
- Recent rollout events; is CoreDNS hitting CPU/RAM limits, `OOMKilled`, or probe failures?
- Do logs show `plugin/errors`, upstream timeouts, `SERVFAIL`, or issues reaching the Kubernetes API?
- If only external names fail, are `forward` and the upstream resolver working?

CoreDNS does not necessarily log every query in default configurations. Absence of `NXDOMAIN` or timeout lines in logs is insufficient to conclude queries never reached the server.

### Step 6 — Check network path to DNS and policies

~~~bash
kubectl -n web get networkpolicies
kubectl -n kube-system get networkpolicies
kubectl -n web describe networkpolicy <POLICY_NAME>
~~~

With a default-deny egress policy, Pods may be blocked from sending DNS over UDP/TCP 53. Also check CNI policies outside standard NetworkPolicy if the cluster uses Cilium, Calico, or another policy layer; do not assume every rule appears in `kubectl get networkpolicy`.

If Pods query the DNS Service IP and DNS Pods are healthy, also inspect Service routing, kube-proxy or eBPF dataplane, CNI, firewalls, and network policies between the caller namespace and DNS backends. When NodeLocal DNSCache is enabled, check the cache agent on **the node running the failing Pod** and its downstream forwarding path, not only central CoreDNS status.

### Step 7 — Compare by node and timestamp

If only Pods on node A fail:

~~~bash
kubectl -n web get pods -o wide
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
~~~

Compare the caller's node, CoreDNS's node, NodeLocal DNSCache (if present), CNI paths, and failure timestamps. Do not rush to drain nodes or restart CoreDNS cluster-wide. If errors spike only under high load, examine DNS QPS, latency, CPU, memory, cache hit/miss, rate limiting, extra queries caused by search paths, and upstream health.

## 6. Using a Decision Tree to Isolate the Issue

~~~mermaid
flowchart TD
    A["Application reports DNS error"] --> B{"From failing Pod, can it resolve<br/>kubernetes.default... FQDN?"}
    B -- "No / timeout" --> C["Check resolv.conf,<br/>DNS Service, CoreDNS,<br/>NodeLocal cache, and network"]
    B -- "Yes" --> D{"Does target Service FQDN<br/>resolve?"}
    D -- "NXDOMAIN / NODATA" --> E["Check name, namespace,<br/>cluster domain, Service type,<br/>headless endpoints"]
    D -- "SERVFAIL / timeout" --> F["Check DNS plugin,<br/>policy, upstream, load, and routes"]
    D -- "Yes, returns IP" --> G{"Are IP and record type<br/>appropriate?"}
    G -- "No" --> H["Compare Service type,<br/>EndpointSlice, TTL/cache,<br/>queried DNS server"]
    G -- "Yes" --> I["Check HTTP/TCP,<br/>Service endpoints, ports,<br/>readiness, and network policy"]
~~~

This is an investigative sequence, not a rigid rule. During a production incident, you can inspect multiple **read-only** sources in parallel to reduce the time needed to confirm blast radius.

## 7. Specific Causes and How to Recognize Them

### 7.1. Wrong name, wrong namespace, or cluster domain

**Scenario:** a container in namespace `web` calls `redis`, while the Service is in namespace `cache`.

- `redis` may be expanded with `web.svc.<domain>` and receive `NXDOMAIN`.
- `redis.cache.svc.cluster.local.` is the correct absolute name if the cluster domain is `cluster.local`.
- `redis.cache` may resolve via Kubernetes resolver search suffixes, though full names are preferable in cross-namespace configurations to reduce ambiguity.

**Remediation:** fix the hostname in the source manifest/ConfigMap/Helm values and redeploy according to how the application reloads configuration. Environment variables require a new Pod; mounted files require confirming whether the application reloads them.

### 7.2. CoreDNS is healthy but Pod resolver config is wrong

**Scenario:** a Pod uses `dnsPolicy: Default`, and the node only configures corporate DNS without the `cluster.local` zone.

Inspect the Pod template. For regular Pods requiring cluster DNS, `ClusterFirst` is usually appropriate. For Pods with `hostNetwork: true`, look at `ClusterFirstWithHostNet`. With `dnsPolicy: None`, valid `dnsConfig` must be provided; do not copy configurations arbitrarily, as doing so can break external resolution.

Example Pod template for a standard workload:

~~~yaml
spec:
  dnsPolicy: ClusterFirst
  containers:
    - name: app
      image: registry.example.invalid/app:1.0.0
~~~

This is only an illustrative snippet. Do not change `dnsPolicy` if the application genuinely requires a custom resolver without assessing the impact.

### 7.3. Headless Service has no eligible endpoints

**Scenario:** the application looks up `db-headless.database.svc.cluster.local`; the Service has `clusterIP: None`, but backend Pods are not Ready.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
  namespace: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: tcp
      port: 5432
      targetPort: 5432
~~~

Inspect:

~~~bash
kubectl -n database get svc db-headless -o yaml
kubectl -n database get endpointslices -l kubernetes.io/service-name=db-headless -o yaml
kubectl -n database get pods -l app=database -o wide
~~~

A headless Service can be valid at the API level yet publish no backend addresses because no endpoints satisfy the conditions. If using a StatefulSet and Pod-specific DNS, also check `serviceName`, `hostname`, `subdomain`, and the policy for publishing non-Ready addresses. Do not enable `publishNotReadyAddresses` just to make records "appear"; you must understand connectivity readiness before the backend passes readiness checks.

### 7.4. Different returned records due to caching, rollout, or IP family

What operators describe as "DNS returning the wrong IP" may actually be:

- Querying a **headless** Service, where DNS returns one of several backend IPs.
- Querying an old or new Service ClusterIP during Service recreation; caches retain the record until TTL expires.
- The application or JVM caching the name longer than expected.
- Pods querying different DNS servers, caches, or upstreams.
- One side querying A and another querying AAAA in a dual-stack environment.
- Different namespaces/search suffixes causing the same short name to resolve to different objects.

How to verify: query the **absolute FQDN** directly from the same Pod; record query time, record type, DNS server, returned IP, and the Service/EndpointSlice values at that exact moment. For Java, check `InetAddress` caching / `networkaddress.cache.ttl` and actual JVM settings. Do not automatically blame CoreDNS when a process continues using a cached IP.

### 7.5. Discrepancy between nslookup and the application

`nslookup`/`dig` usually issue direct DNS queries. Applications may use the OS name service, `/etc/hosts`, `nsswitch.conf`, the Java resolver, proxies, or their own caching libraries. A Pod can also declare `hostAliases` that inject mappings into `/etc/hosts`.

If `nslookup` returns the right IP yet the application calls the wrong IP, inspect:

- `/etc/hosts` and `hostAliases`;
- the actual configured hostname, checking whether it differs from the one just tested;
- whether environment variables or config files have been reloaded;
- application DNS cache and held keep-alive connections;
- HTTP proxies, service meshes, sidecars, or non-DNS service discovery;
- A vs. AAAA record differences and how the library selects addresses.

Conversely, if `nslookup` fails while the application still connects successfully, caching or pre-existing open connections may explain it.

## 8. NetworkPolicy Can Block DNS Queries

A default-deny `Egress` policy on a Pod can break DNS even when CoreDNS is Ready. With standard Kubernetes NetworkPolicy, check rules applying to the **caller Pod**, target namespace/Pod selectors, and ports.

Example **illustrating only the portion allowing DNS queries** from `frontend` Pods in namespace `web` to CoreDNS labeled `k8s-app: kube-dns` in namespace `kube-system`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-dns
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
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

**Before using:** check the actual labels of DNS Pods and the namespace. Not every cluster uses `k8s-app: kube-dns`, and `namespaceSelector` must match the real namespace.

~~~bash
kubectl -n kube-system get pods --show-labels
kubectl get namespace kube-system --show-labels
kubectl -n web get networkpolicy -o yaml
~~~

Effective NetworkPolicy is the union of allow rules from applicable policies, and allowing DNS does not automatically permit the application to reach backends or other APIs. Applying this sample policy to a Pod with no other egress allow rules can block non-DNS connections. In production, update network policies at the managed source and verify all required flows.

**Architectural exception:** with NodeLocal DNSCache, Pods may send DNS to a node-local IP rather than directly to CoreDNS Pods. How policies apply to this traffic depends on the CNI, deployment mode, and dataplane. The CoreDNS Pod rule above **does not guarantee** opening access to NodeLocal DNSCache; determine the actual IP/path before designing policies.

## 9. Investigating Failures Resolving External Names

Suppose:

~~~text
nslookup kubernetes.default.svc.cluster.local.  -> succeeds
nslookup api.example.org.                       -> SERVFAIL or timeout
~~~

This suggests the Kubernetes plugin still answers internal records, while **forwarding to upstream DNS** or the upstream itself has an issue. Reasonable steps:

1. From the failing Pod, confirm internal and external names with separate queries at the same time.
2. From DNS Pods, inspect CoreDNS logs/errors and the Corefile configuration if the environment permits.
3. Check the upstream resolver used by the `forward` plugin and UDP/TCP 53 reachability from DNS Pods/nodes to upstream.
4. Check NetworkPolicies, firewalls, routes, NAT, and node DNS configuration. If CoreDNS forwards to an unreachable resolver or hits a loop, external queries may timeout or return `SERVFAIL`.
5. Compare behavior across other nodes/DNS Pods; check if failure timing coincides with CNI, firewall, or corporate DNS changes.

Reference read-only commands:

~~~bash
kubectl -n kube-system get configmaps
kubectl -n kube-system get configmap coredns -o yaml
kubectl -n kube-system logs deployment/coredns --tail=200 --since=15m
~~~

ConfigMap name `coredns` and Deployment `coredns` are common examples; other clusters may use different names or DNS management mechanisms. Read the Corefile to see how `kubernetes`, `forward`, `cache`, `errors`, `loop`, or `reload` plugins are configured rather than assuming every Corefile is identical.

**Do not blindly use public DNS as a temporary workaround.** Pointing Pods or CoreDNS to external resolvers can break internal zone resolution, violate egress policies, and leak queried names. Upstream adjustments must follow the cluster's network and security design.

## 10. NodeLocal DNSCache and Single-Node Failures

Some clusters run **NodeLocal DNSCache** as a DaemonSet. Application Pods query the local cache first, reducing latency and load on central DNS. When a cache agent on one node fails, Pods on that node alone may see timeouts while Pods on other nodes operate normally.

Signs to compare:

| Observation | Investigation Direction |
|---|---|
| Pods on node A cannot resolve DNS, node B succeeds | NodeLocal agent on A, routes/iptables/eBPF on A, node state |
| Pods on the node use a link-local IP as `nameserver` | Verify whether NodeLocal DNSCache is present and which IP is configured |
| Central CoreDNS is Ready yet Pod queries time out | Check Pod → NodeLocal or Pod → DNS Service path; NodeLocal logs/metrics |
| External names fail on a specific node while cluster names succeed | Local cache/forwarding, per-node upstream/network path |
| Transient failures under rising load | CPU, memory, packet loss, query rate, timeouts/retries, query volume from `ndots` |

General observation commands:

~~~bash
kubectl -n web get pod <POD_NAME> -o wide
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
kubectl get node <NODE_NAME> -o wide
~~~

NodeLocal DNSCache DaemonSet/Pod names vary by distribution; look up the actual workload. If the cluster uses a provider-managed node-local agent, follow the platform's runbook and avoid deleting system resources or altering kubelet configuration before confirming impact.

## 11. Hands-On Lab: Observing Service DNS and Misnamed Lookups

**Lab objective:** test short names, FQDNs, ClusterIP Services, headless Services, and EndpointSlices from a Pod in a dedicated namespace. This exercise only requires permission to create lab resources and does not alter CoreDNS or cluster policies.

**Prerequisites:** a cluster with a working DNS add-on; the lab namespace is permitted to run approved NGINX and BusyBox images. If the registry is restricted, substitute equivalent available images.

### Step 1 — Create the manifest in lab-dns.yaml

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-dns
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dns-backend
  namespace: lab-dns
spec:
  replicas: 1
  selector:
    matchLabels:
      app: dns-backend
  template:
    metadata:
      labels:
        app: dns-backend
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: lab-dns
spec:
  selector:
    app: dns-backend
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api-headless
  namespace: lab-dns
spec:
  clusterIP: None
  selector:
    app: dns-backend
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: lab-dns
  labels:
    app: dns-client
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

### Step 2 — Deploy and verify the backend is ready

~~~bash
kubectl apply -f lab-dns.yaml
kubectl -n lab-dns rollout status deployment/dns-backend --timeout=120s
kubectl -n lab-dns wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl -n lab-dns get pods -o wide
kubectl -n lab-dns get svc -o wide
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api -o wide
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api-headless -o wide
~~~

If a Pod is not ready due to image pull failure, fix the image/registry issue first; do not interpret that failure as a DNS bug without evidence.

### Step 3 — Inspect search domains and query FQDNs

~~~bash
kubectl -n lab-dns exec dns-client -- cat /etc/resolv.conf
kubectl -n lab-dns exec dns-client -- nslookup kubernetes.default.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api
kubectl -n lab-dns exec dns-client -- nslookup demo-api-headless.lab-dns.svc.cluster.local.
~~~

Compare the results:

| Query | Expected on a cluster with domain `cluster.local` |
|---|---|
| `kubernetes.default.svc.cluster.local.` | Returns the Kubernetes API Service IP if cluster DNS works |
| `demo-api.lab-dns.svc.cluster.local.` | Returns the ClusterIP of Service `demo-api` |
| `demo-api` from namespace `lab-dns` | Resolves via the Pod's search suffixes |
| `demo-api-headless.lab-dns.svc.cluster.local.` | Returns published backend Pod IP(s), potentially multiple when scaled |

Do not expect the headless Service to return the same IP as the ClusterIP Service: they are two different mechanisms. If the cluster domain is customized, replace `cluster.local` according to `/etc/resolv.conf` and actual DNS configuration.

### Step 4 — Create a wrong-name scenario

~~~bash
kubectl -n lab-dns exec dns-client -- nslookup does-not-exist.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api.default.svc.cluster.local.
~~~

Expected: the nonexistent name may return `NXDOMAIN`; `demo-api.default...` refers to a **different** Service from `demo-api.lab-dns...`. Output may differ if the cluster already has a Service with the same name in the `default` namespace.

Compare with the valid query; explain why an application configured with the wrong namespace cannot be fixed by restarting CoreDNS.

### Step 5 — Test the zero-endpoint case (optional)

In a **separate lab**, scale replicas to 0:

~~~bash
kubectl -n lab-dns scale deployment/dns-backend --replicas=0
kubectl -n lab-dns get pods
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api -o yaml
kubectl -n lab-dns exec dns-client -- nslookup demo-api.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api-headless.lab-dns.svc.cluster.local.
~~~

Observe:

- `demo-api` is a ClusterIP Service, so DNS can still return the ClusterIP even with no backends remaining.
- `demo-api-headless` has no published endpoint addresses, so an A query may return no backend addresses. The exact response code depends on DNS plugin behavior and caching.
- A successful lookup does not mean a TCP request to the backend will succeed.

Restore the lab if you want to test further:

~~~bash
kubectl -n lab-dns scale deployment/dns-backend --replicas=1
kubectl -n lab-dns rollout status deployment/dns-backend --timeout=120s
~~~

### Step 6 — Cleanup

Only delete the namespace if it was created specifically for this lab and contains no other resources to retain:

~~~bash
kubectl delete namespace lab-dns
~~~

### Completion Criteria

- Distinguish a Service FQDN from a short name and see the effect of namespaces.
- Read and explain `nameserver`, `search`, and `ndots` inside a Pod.
- Identify IPs returned for a ClusterIP Service versus a headless Service.
- Explain why a ClusterIP Service still has a DNS record even when backend endpoints are empty.
- Given `NXDOMAIN`/timeout/`SERVFAIL`, choose the right investigative branch instead of arbitrarily restarting system components.

## 12. Safe Operations During Production DNS Incidents

### 12.1. Determine blast radius before intervening

Break down by **Pod, namespace, node, name type, and time**:

- Only one Pod failing: prioritize `dnsPolicy`, `/etc/resolv.conf`, app hostname, cache, Pod-specific NetworkPolicy.
- Multiple Pods in the same namespace failing: check namespace policies, release config, DNS search, and target Service.
- Multiple Pods on one node failing: check node network/NodeLocal cache.
- Multiple namespaces and nodes failing cluster DNS: check DNS Service, CoreDNS, CNI, API watches, and capacity.
- Only external DNS failing: check CoreDNS forwarding and upstream.
- Only one Service failing: check name, namespace, Service type, EndpointSlice, and cache.

Do not modify the Corefile, delete all CoreDNS Pods, restart kube-proxy, or change cluster-wide DNS config over a single failed lookup. Before any system-wide action, save read-only observations and evaluate the risk of disrupting multiple workloads.

### 12.2. Configuration and change control

A DNS-related change may reside in application Helm/GitOps manifests, NetworkPolicy, CoreDNS ConfigMap, kubelet/node configuration, or CNI. Always fix at the **authoritative configuration source** so controllers do not overwrite manual patches. Monitor rollouts of both the application and DNS add-on if changes are made.

When dealing with caches, remember that stale records can exist in CoreDNS, NodeLocal cache, and application processes with different TTLs. Do not immediately declare a fix failed just because a JVM keeps using an old IP; query DNS directly and determine which caching layer has not yet expired.

### 12.3. Observability for early detection

If metrics are available for CoreDNS, monitor:

- Rates of `NOERROR`, `NXDOMAIN`, `SERVFAIL`, and errors by zone/record type.
- Query latency, request volume, timeouts, or forwarding errors.
- CoreDNS CPU/RAM usage, Ready replica count, restart count, and readiness failures.
- Differences across nodes when NodeLocal DNSCache is used.
- Application-side resolution error rates (e.g., `UnknownHostException`), separated from post-resolution HTTP/TCP errors.
- Timestamps of NetworkPolicy, CoreDNS/Corefile, CNI, and Pod DNS setting changes.

Exact metric names and labels vary by CoreDNS version, Prometheus exporter, and deployment. Do not rely on guessed metric names before verifying the available metrics endpoint.

### 12.4. Do not turn a DNS issue into a security gap

Maintain least-privilege egress; never open all ports or all IPs just to troubleshoot DNS. If using external resolvers, review data policies and internal zones. Avoid pasting sensitive domain names, secret-bearing requests, or customer data into public tickets. For DNS-over-TLS/HTTPS in applications or egress gateways, identify the exact resolver path instead of assuming all queries use UDP/53.

## 13. Self-Check Scenarios

**Scenario A:** `kubernetes.default.svc.cluster.local.` resolves; `payment-api.payments.svc.cluster.local.` returns NXDOMAIN.

**Analysis:** cluster DNS may be working, while the target Service name does not exist in the queried zone/namespace, the domain is wrong, or the record type differs. Check Service `payment-api` in `payments` and the exact FQDN first.

**Scenario B:** `nslookup payment-api.payments.svc.cluster.local.` returns the right ClusterIP; application HTTP times out.

**Analysis:** DNS has already provided the address. Check EndpointSlice, readiness, Service port/targetPort, NetworkPolicy, and the backend application.

**Scenario C:** Pods on node A time out on DNS while similar Pods on node B succeed; both use a link-local DNS IP.

**Analysis:** suspect NodeLocal DNSCache or networking on node A; inspect the corresponding DNS cache workload and node configuration rather than blaming upstream globally.

**Scenario D:** Internal DNS works, while external names return SERVFAIL.

**Analysis:** inspect CoreDNS forwarding, upstream resolver, firewall/routes to upstream, and DNS server logs.

**Scenario E:** A Java application continues calling an old IP after a Service is recreated; `dig` returns the new IP.

**Analysis:** likely caching inside the JVM process, a proxy, or open connections. Record TTLs and client behavior, and verify the client uses the exact same hostname as the test query.

**Scenario F:** A headless Service returns no A records when all backend Pods are not Ready.

**Analysis:** inspect EndpointSlice and Ready/`publishNotReadyAddresses` conditions. Do not assume the DNS plugin is broken merely because backend records are unpublished.

## 14. Reusable Investigation Checklist

| Step | Question | Evidence or Command |
|---|---|---|
| 1 | What exact name is the app querying, from which Pod/namespace? | App logs, env, manifest, `kubectl get pod -o wide` |
| 2 | Does the absolute FQDN resolve from that Pod? | `nslookup ...svc.<domain>.`, `dig` if available |
| 3 | Does standard `kubernetes.default...` resolve? | Standard internal DNS query |
| 4 | Which resolver is the Pod using? | `cat /etc/resolv.conf`, `dnsPolicy`, `dnsConfig`, `hostNetwork` |
| 5 | Are the Service and endpoints correct? | `kubectl get svc`, `kubectl get endpointslices`, readiness |
| 6 | Are the DNS Service and CoreDNS healthy? | `kube-system` Service/EndpointSlice, Deployment/Pod, Events, logs, metrics |
| 7 | Do network and policies allow DNS? | NetworkPolicy, CNI, UDP/TCP 53, NodeLocal, routes |
| 8 | Is only external DNS failing? | CoreDNS forwarding, upstream DNS, node resolvers |
| 9 | Are there caching or A/AAAA query differences? | `dig`/record type/TTL, JVM cache, Service type |
| 10 | Where to fix and how to verify? | Source of truth, rollout, re-query from failing Pod, app connectivity test |

## 15. Key Principles to Remember

1. **"DNS fails" is a family of symptoms, not a single root cause.** Distinguish nonexistent names, server errors, timeouts, and valid records that fail to connect.
2. **Service names depend on namespace and cluster domain.** Use an absolute FQDN during diagnosis to separate search path issues from record issues.
3. **Read the resolver inside the failing Pod.** `dnsPolicy`, `/etc/resolv.conf`, and NodeLocal DNSCache determine where queries actually go.
4. **Do not confuse Service DNS with endpoint state.** A ClusterIP Service can have a DNS record even with no backends; a headless Service typically depends on publishable endpoints.
5. **Separate internal and external DNS paths.** Both may pass through CoreDNS yet involve different plugins, upstreams, and network rules.
6. **Compare by node, namespace, and time.** This helps distinguish local application, policy, or NodeLocal cache issues from cluster-wide DNS failures.
7. **Fix configuration at the source and verify end-to-end.** A successful `nslookup` is necessary for hostname-based access, but you must also verify readiness, connectivity, and application behavior.

By working from **actual hostname → Pod resolver → DNS server → Service/EndpointSlice or upstream → application connectivity**, you can diagnose Kubernetes DNS with evidence, fix the right component, and maintain safe cluster operations.
