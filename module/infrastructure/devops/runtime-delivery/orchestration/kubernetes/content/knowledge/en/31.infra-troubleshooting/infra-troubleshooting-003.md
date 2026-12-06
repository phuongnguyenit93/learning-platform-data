# Connectivity Failures Between Pods, Across Nodes, and to External Services

> **Chapter:** Infrastructure Troubleshooting
>
> **Context:** A Kubernetes application can be in the `Running` state with its desired replica count met and still fail to reach an in-cluster backend or an external service. This lesson combines Pod, Deployment, Service, CNI, DNS, NetworkPolicy, scheduling, RBAC, and system observability to pinpoint where the network path breaks, verify with data, and remediate safely.

## 1. Learning How to Pinpoint Where the Path Fails

After this lesson, you will be able to:

1. Map and test three paths: **Pod → Pod**, **Pod on node A → Pod on node B**, and **Pod → external service outside the cluster**.
2. Distinguish issues in **DNS**, **Service discovery**, **Service load balancing**, **CNI/routing**, **NetworkPolicy**, **firewall/NAT**, and **application/TLS**.
3. Choose tests with the **same source, same destination, same protocol, and same port** to isolate the fault; never conclude from a single failed ping.
4. Read Pod/Node status, EndpointSlices, events, policy labels, and relevant metrics/logs before altering infrastructure.
5. Propose remediation based on service impact and confirm the system returns to its desired state.

### Three paths you must distinguish

~~~mermaid
flowchart LR
    subgraph N1["Node A"]
        P1["Pod frontend"]
        P2["Pod checkout-api"]
        C1["CNI datapath / veth"]
        P1 --> C1
        C1 --> P2
    end
    subgraph N2["Node B"]
        C2["CNI datapath / veth"]
        P3["Pod checkout-api"]
        C2 --> P3
    end
    C1 <-- "underlay / overlay; routes + firewall + MTU" --> C2
    P1 -. "DNS" .-> DNS["CoreDNS / cluster DNS"]
    P1 -. "Service VIP or eBPF LB" .-> S["Service checkout-api"]
    S -. "selected endpoint" .-> P2
    S -. "selected endpoint" .-> P3
    C1 --> GW["Egress NAT / proxy / gateway"]
    GW --> EXT["External service"]
~~~

This diagram shows only the **logical path**. In real deployments, a Service ClusterIP is not necessarily a network interface with a listening IP; kube-proxy uses iptables/IPVS, or an eBPF datapath may forward/select endpoints. The CNI may use an overlay, native routing, BGP, or a cloud-managed solution; never assume every cluster runs VXLAN or kube-proxy.

**From the user's perspective:** rising 5xx rates, timeouts, or latency are the primary signals for determining severity. A failed ICMP/ping, an incrementing drop counter, or an unready Pod is supporting diagnostic evidence—not sufficient by itself to conclude total service disruption.

## 2. Gather Context Before Running Tests

A connectivity test result is only useful if you know **who is calling whom**. Record all of the following:

| Component | What to Record | Why It Matters |
| --- | --- | --- |
| **Source** | Cluster, namespace, Pod, container, labels, node, Pod IP | NetworkPolicy applies by Pod/namespace; a source on another node may take a different path |
| **Destination** | DNS name, Service, Pod IP, or external FQDN; resolved IP | Separates discovery, load balancing, and transport failures |
| **Protocol** | TCP/UDP, port, HTTP path, HTTPS/SNI, DNS A/AAAA | Successful ping does not prove TCP 443 or UDP 53 works |
| **Timing** | Start time, duration, only during rollout/scale or continuous | Correlates with policy, node, CNI, DNS, or version changes |
| **Scope** | Single Pod, entire Deployment, one node/zone, or multiple services | Helps find common factors and identify the right owner |
| **Error Output** | NXDOMAIN, SERVFAIL, timeout, connection refused, reset, TLS error, or HTTP 403/500 | Each category traverses different layers |

Example: **frontend** in namespace **shop** calls **checkout-api.shop.svc.cluster.local:8080**. If calling the DNS name fails, test the **ClusterIP** and **Pod IP** next from the **same source Pod**. If it fails from Pod A but succeeds from Pod B, compare nodes, network policies, labels, routes, and selected endpoints before speculating about a cluster-wide failure.

### Distinguishing common symptoms

| Symptom | What Is Known | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **NXDOMAIN** | DNS replied that the name does not exist in the query context | Does not mean CNI is broken; could be wrong name/namespace/search domain |
| **SERVFAIL** | Resolver failed to process the query | Could be upstream failure, CoreDNS config, or a dependency |
| **DNS timeout** | No response within the timeout window | Could be blocked UDP/TCP 53, overloaded DNS, routing, or NetworkPolicy |
| **TCP connect timeout** | TCP handshake did not complete in time | Could be dropped by policy/firewall, routing, or unresponsive host/endpoint |
| **Connection refused** | A network component actively rejected the connection | Often relates to a non-listening port/wrong target; does not prove which component sent RST |
| **Connection reset** | Connection dropped during or after setup | Could be application, proxy, middlebox, or timeout |
| **TLS certificate error** | Connectivity reached the certificate check step | Check CA, hostname/SNI, system clock, and proxy |
| **HTTP 401/403/404/500** | An HTTP response was returned | Typically investigate auth/routing/application before blaming pure networking |

**Testing principle:** always use the protocol and port the real application uses. ICMP is often disabled or rate-limited; a Service ClusterIP is also not required to respond to ping.

## 3. Diagnosing with a Connectivity Matrix

Isolate each layer by testing from the **exact source Pod** or an ephemeral debug container in **that same Pod**. A separately created debug Pod may carry different labels, sit on a different node, and be governed by different NetworkPolicies; its results are only reference data if conditions differ from the real workload.

| Test from Source Pod | If It Succeeds | If It Fails |
| --- | --- | --- |
| DNS lookup of Service name | Resolver knows the Service and returns records | Check name, namespace, search domain, kube-dns/CoreDNS, and DNS policy |
| TCP/HTTP to target **Pod IP** | Path exists to that specific backend | Check app listening, Pod IP, CNI, routing, policy, host firewall |
| TCP/HTTP to **Service ClusterIP** | Service path and endpoint selection work | If Pod IP works but Service IP fails: check Service, EndpointSlice, kube-proxy/eBPF LB |
| TCP/HTTP to **Service DNS** | DNS + Service + backend work | Compare directly against ClusterIP to isolate DNS |
| TCP/TLS to **external FQDN** | DNS, egress, NAT/proxy, and target respond | Isolate DNS, IP/route, egress policy, SNAT, firewall, proxy/TLS in order |
| Same test from Pod on a **different node** | Narrows down cluster-wide outage hypotheses | Compare network path, node, MTU, firewall, CNI, and per-node endpoints |

For a Service with multiple endpoints, results can be **intermittent** if only one backend is failing. Run multiple attempts and record the actual backend IP that served each request (via logs/traces or test responses), while checking readiness and EndpointSlices. One successful curl does not prove every replica is reachable.

### Baseline read-only commands

~~~bash
# Source, destination, hosting nodes, labels targeted by policies
kubectl -n shop get pods -o wide --show-labels
kubectl get nodes -o wide
kubectl -n shop get deploy,svc -o wide

# Service and endpoints
kubectl -n shop describe svc checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o yaml

# Events and NetworkPolicy configuration
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop get networkpolicy -o yaml
kubectl get networkpolicy -A
kubectl get namespaces --show-labels
~~~

Namespace and resource names are examples. Always run commands with names verified in the real cluster; some environments enforce RBAC policies that restrict reading events, policies, or EndpointSlices.

## 4. Pod ↔ Pod on the Same Node: Checking the App and Local Datapath

Each regular Pod has its own **network namespace**, Pod IP, and containers within the same Pod share that network namespace. The CNI attaches interfaces and configures local forwarding on the node; the datapath may rely on veth/bridge, routing, iptables/nftables, or eBPF depending on the plugin.

Verify in order:

1. **Does the destination still exist and is it Ready?** Pod IPs change when Pods are recreated; the IP in use might be stale or the Pod may have terminated.
2. **Is the application listening on the right port and address?** A server bound only to **127.0.0.1** inside the Pod cannot receive direct connections from other Pods over the Pod IP; it must bind an appropriate address, usually **0.0.0.0** for IPv4.
3. **Do source and destination NetworkPolicies permit it?** The source needs **egress** allowed if egress-isolated, and the destination needs **ingress** allowed if ingress-isolated.
4. **Is a Service or intermediate proxy involved?** Testing the Pod IP directly removes part of Service load balancing, but traffic may still pass through a sidecar or CNI policy.
5. **Are the dataplane or node firewall dropping packets?** If same-node TCP times out, use CNI flow/drop logs or controlled packet captures at both ends to see where packets stop.

A failure due to the server not listening often manifests as **connection refused**, while routing/policy errors often appear as **timeouts**, though exact behavior depends on the implementation. Do not treat that distinction as an absolute rule.

### Inspecting container sockets when tools are present

~~~bash
# Inside the source Pod or an ephemeral debug container in the same Pod
ip addr
ip route
cat /etc/resolv.conf
ss -lnt
nc -vz -w 3 10.244.1.20 8080
curl -sv --connect-timeout 3 --max-time 8 http://10.244.1.20:8080/ready
~~~

**10.244.1.20** is only an example IP: replace it with the **actual Pod IP** and appropriate health check path. Not every image includes **ip**, **ss**, **nc**, or **curl**; you can use an ephemeral debug container if cluster policies and permissions allow. A debug container in the same Pod shares the network namespace, preserving the source path, even though it does not necessarily share the process namespace or file permissions of the application container.

## 5. Pod ↔ Pod Across Two Nodes: CNI, Underlay, Overlay, and MTU

This is a key step that differs from same-node Pod communication. Under standard Kubernetes networking requirements, Pod IPs must be reachable across nodes without the application managing NAT between Pods, unless network policy deliberately restricts it. To achieve that, the cluster needs a **valid route** from the source node to the destination Pod CIDR/node and a corresponding return path.

### Mechanisms you may encounter

| Datapath | What to Inspect | Typical Failure Modes |
| --- | --- | --- |
| **VXLAN/Geneve or other overlay tunnels** | Tunnel endpoints, routes, overlay interfaces, encapsulated traffic, and CNI-configured tunnel ports | Same-node works, cross-node times out; blocked tunnel traffic or MTU |
| **Native routing/BGP** | Routes to Pod CIDRs, neighbors/peering, cloud route tables, bidirectional traffic | Missing or wrong routes for one or more Pod IP ranges |
| **Cloud CNI using VPC/VNet IPs** | NIC/IP attachment, subnet routes, security groups/NACLs, IP quotas | Pods Pending due to IP exhaustion, or cross-node blocked by cloud firewall/policy |
| **eBPF CNI** | Node/Pod endpoint identity, policies, maps/programs, drop reasons, tunneling/native mode | Uneven Service or Pod connectivity across nodes/endpoints |

Do not guess the active plugin from a metric name or single interface. Some clusters implement direct routing **without an overlay**, so the absence of VXLAN is not a bug.

### Signs distinguishing cross-node failures

- **Pods on the same node communicate, different nodes time out:** prioritize checking inter-node paths, CNI, firewalls, encapsulation, asymmetric routing, and MTU.
- **Only Pods scheduled on one specific node fail:** inspect that node's CNI agent status, interfaces, IP addresses, routes, and node health.
- **Only large-payload connections hang while small requests succeed:** suspect **MTU/MSS/PMTUD**, especially when tunnel headers shrink effective MTU.
- **Only return traffic fails to arrive:** check return routes, SNAT, and stateful firewalls/conntrack.
- **Errors appear after scaling or adding nodes:** compare new nodes with old nodes, CIDR allocations, route tables, and firewall rules.

### Kubernetes-layer inspection commands

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
kubectl -n shop get pods -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

With authorized infrastructure access, node/CNI engineers can read **ip route**, **ip -s link**, **ip rule**, **tracepath**, MTU settings, and CNI agent logs on **both nodes**. Linux examples:

~~~bash
ip addr
ip route
ip -s link
ip route get 10.244.2.15
tracepath 10.244.2.15
~~~

Example IPs must be replaced with actual Pod IPs. These commands must run in the **appropriate network namespace** and only with authorized operational access; routes looked up inside a container are not identical to host routes. Packet captures on the host/CNI must be controlled, brief, and avoid sensitive payload content.

### MTU and return paths

An interface with MTU **1500** does not guarantee every path between two Pods carries a 1500-byte payload: overlays reduce usable payload size. If an oversized packet needs fragmentation or Path MTU errors are blocked by ICMP filtering, connections can **complete the TCP handshake and then hang during large data transfers**. Check effective MTU at both ends, tunnels, CNI settings, TCP MSS, and Path MTU Discovery before editing. Do not lower cluster-wide MTU simply because one large ping failed.

**Note on tunnel ports:** VXLAN commonly uses UDP 4789 and Geneve commonly uses UDP 6081, but the actual port, transport, and tunnel path are determined by CNI configuration. Check your plugin's documentation/configuration and real cluster firewalls; never open broad port ranges blindly from default lists.

## 6. Service and EndpointSlice: Pod IP Works but ClusterIP Fails

A Service is an abstraction allowing clients to reach backend Pods by name and virtual IP (for ClusterIP Services). The Service **selector** selects Pods by label; **EndpointSlice** describes the endpoints; readiness and endpoint conditions determine which Pods are preferred to serve traffic depending on Service settings.

Investigation order:

1. **Right Service and namespace?** The name **checkout-api.shop.svc.cluster.local** uses the common cluster domain **cluster.local**, though domains can be customized.
2. **Valid Service port and targetPort?** For example, client calls Service port 80, while the container actually listens on 8080. If `targetPort` is named, check the container port name.
3. **Does the Service selector match Pod labels?** If there are no endpoints, check for label mismatches or unready backends.
4. **Does EndpointSlice have the right IPs/ports and healthy endpoints?** Running Pods that fail readiness may be excluded from normal Service routing.
5. **Is the Service datapath working?** If Pod IP succeeds while ClusterIP fails from the same source, inspect kube-proxy (if used) or the eBPF load balancer and policies applied along the Service path.

~~~bash
kubectl -n shop get svc checkout-api -o yaml
kubectl -n shop get pods --show-labels -o wide
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api -o yaml
kubectl -n shop describe deployment checkout-api
~~~

If the Service is **headless** (`clusterIP: None`), DNS may return endpoint IPs directly instead of a virtual ClusterIP. If the Service uses **ExternalName**, DNS returns an alias record; do not test it like a ClusterIP. When using a Service Mesh, sidecar or ambient proxies can alter L4/L7 flows, policies, and failure symptoms.

### Example isolating root cause

From the same frontend Pod, **curl to Pod IP:8080 succeeds**, while **curl to ClusterIP:80 times out**. Do not rush to fix DNS. Check **Service port=80, targetPort=8080**, EndpointSlice, and the Service datapath first. If **ClusterIP:80 succeeds while checkout-api.shop.svc.cluster.local fails to resolve**, focus on naming/DNS.

A Service with no endpoints usually causes connection failures, though the exact error appearance varies by datapath. Thus, **reading EndpointSlice** is better evidence than guessing from one style of curl error.

## 7. DNS: Naming Errors, Query Errors, and Reachability to the Resolver

Pods typically receive DNS settings in **/etc/resolv.conf** from kubelet. The cluster DNS service (usually CoreDNS) answers Service names and forwards external names depending on configuration. The resolver may apply **search domains** and **ndots**, producing multiple queries before reaching the final name.

Example names:

- **checkout-api**: may resolve via search path if the client is in namespace **shop**.
- **checkout-api.shop**: may complete to the in-cluster Service name depending on resolver settings.
- **checkout-api.shop.svc.cluster.local**: full name using the common cluster domain.
- **api.partner.example**: external name, potentially forwarded to an upstream resolver.

### DNS tests

~~~bash
# Inside a debug container sharing the source Pod's network namespace
cat /etc/resolv.conf
dig +time=2 +tries=1 checkout-api.shop.svc.cluster.local A
dig +time=2 +tries=1 checkout-api.shop.svc.cluster.local AAAA
dig +time=2 +tries=1 api.partner.example A
dig +tcp +time=2 +tries=1 api.partner.example A
~~~

**api.partner.example** is only a placeholder: replace it with an external FQDN authorized for testing. Choosing between **A/AAAA** records matters in dual-stack clusters; DNS may return IPv6 while IPv6 egress is broken, or the application may prefer an unavailable address family.

At the Kubernetes layer:

~~~bash
kubectl -n kube-system get services
kubectl -n kube-system get pods -o wide
kubectl -n shop get networkpolicy
~~~

Do not assume the DNS Service is named **kube-dns**, that CoreDNS runs in `kube-system`, or that it uses fixed labels in every cluster. Verify your provider's actual configuration. If using **NodeLocal DNSCache**, queries may hit a node-local cache IP before reaching CoreDNS; inspect the corresponding daemon/cache.

**How to read errors:**

| Result | Next Check |
| --- | --- |
| Service FQDN returns NXDOMAIN | Check spelling, namespace, Service existence, cluster domain |
| Returns SERVFAIL | Check CoreDNS, upstream resolver, forward policy, load, and DNS logs |
| Both UDP and TCP 53 time out | Check reachability to resolver, NetworkPolicy, CNI, and DNS service health |
| UDP times out while TCP 53 works | Check firewall/NetworkPolicy or UDP issues; do not assume packet size alone |
| Only external names fail | Check DNS forwarding, upstream, split-horizon, proxy resolver |
| DNS resolves but TCP to IP fails | Move to routing, policy, NAT/firewall, or destination service |

**A successful DNS query does not prove HTTPS will succeed.** After resolution, the application must still complete TCP handshake, negotiate TLS/SNI, and receive a valid response from the destination.

## 8. NetworkPolicy: Distinguishing Ingress and Egress

Standard Kubernetes NetworkPolicy regulates traffic **to** and **from** a group of Pods in a namespace, primarily at the IP/port/protocol level. **NetworkPolicies take effect only if the CNI/network plugin enforces them.** Platforms may add cluster-wide policies outside the standard API; confirm which enforcement mechanisms are active.

### Four rules to remember

1. **By default, if no policy applies**, a Pod is not isolated by Kubernetes NetworkPolicy. Once a policy selects a Pod and declares **Ingress**, that Pod becomes ingress-isolated; the same applies to **Egress**.
2. **Policies are additive**: a connection is allowed if any applicable rule permits it in the corresponding direction. There is no "deny overrides allow" mechanism in the standard NetworkPolicy API.
3. If the **source** is egress-isolated and the **destination** is ingress-isolated, both respective directional permissions must allow the path. Allowing ingress at the destination **does not automatically open** egress at the source.
4. **podSelector** inside a rule selects Pods in the same namespace as the policy unless paired with `namespaceSelector`; **namespaceSelector** selects namespaces by label. When both selectors are in **the same item** of a `from`/`to` list, they combine with AND; separate list items combine with OR.

### Example allowing only frontend Pods to call checkout-api

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-ingress-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

This policy **selects checkout-api Pods** in namespace **shop** and allows TCP 8080 from Pods labeled **app=frontend** also in **shop**. It does not allow access from a frontend in another namespace; add an appropriate **namespaceSelector** when truly needed. Nor does it resolve any **egress** policy applied to the source. The port in the policy is the actual target Pod port after endpoint address translation, not necessarily the Service port called by the client.

**Lab warning:** once this policy selects `checkout-api`, ingress connections not permitted by another rule may be blocked, including health checks from other workloads, scrapers, or traffic from other namespaces. Do not apply directly to production before checking dependent flows and existing policies. How node/kubelet traffic is handled can depend on the plugin.

### Checking policies against real labels

~~~bash
kubectl -n shop get pods --show-labels
kubectl get namespaces --show-labels
kubectl -n shop get networkpolicy -o yaml
kubectl -n shop describe networkpolicy checkout-ingress-from-frontend
~~~

If the last command reports the policy does not exist, that was only an illustrative name. For policies with **namespaceSelector**, check current namespace labels; for **podSelector**, check labels on running Pods, not just labels in the intended Deployment template.

**DNS egress is a special case:** a default-deny egress policy can block UDP/TCP 53 to the resolver, causing applications to report "host not found" even when TCP to target IPs still works. Opening DNS requires matching the right Pod/namespace selectors, resolver destination, and both protocols/ports per actual configuration, including NodeLocal DNSCache if used.

## 9. Pod → External Service: DNS, SNAT, Gateway, Proxy, and TLS

A connection from a Pod to the Internet, a partner API, or a service in another VPC/VNet can traverse several layers:

~~~mermaid
flowchart LR
    A["Application in Pod"] --> B["DNS lookup"]
    B --> C["Pod egress / NetworkPolicy"]
    C --> D["CNI routing"]
    D --> E["Node SNAT / egress gateway / NAT gateway"]
    E --> F["Firewall / proxy / external network"]
    F --> G["Target TCP + TLS + HTTP"]
    G -. "response path" .-> A
~~~

Not every cluster performs SNAT at the node: some systems use VPC-native Pod IPs, egress gateways, or routing proxies; some traffic to internal subnets skips SNAT. Identify the **actual source IP observed externally** from egress/proxy logs or platform details before configuring allowlists.

### Step-by-step analysis

1. **DNS:** does the FQDN return the right A/AAAA? Are there split-horizon DNS, private endpoints, or corporate resolvers?
2. **NetworkPolicy/egress firewall:** does a policy select the source Pod; is the target IP/port or port 53 blocked?
3. **Routes and NAT:** does the node/subnet have a route to a NAT gateway, Internet gateway, peering/VPN/private link, or appropriate egress gateway? Is the return path valid?
4. **Security groups, NACLs, corporate firewalls:** are the right source IP/SNAT IP, destination, port, and return flows permitted?
5. **Proxy:** does the application use **HTTP_PROXY, HTTPS_PROXY, NO_PROXY**? Are internal Service addresses accidentally routed through the proxy?
6. **TLS/SNI and application:** does the hostname match the certificate; is the CA trust right; are node/container clocks accurate; does the target enforce authentication or rate limits?

**How to isolate DNS from the TCP path** in an authorized test environment:

~~~bash
# Inside the same network namespace as the failing client
dig +time=2 +tries=1 api.partner.example A
curl -v --connect-timeout 5 --max-time 12 https://api.partner.example/

# Once the target IP is verified, bypass DNS while preserving Host/SNI:
curl -v --connect-timeout 5 --max-time 12 \
  --resolve api.partner.example:443:203.0.113.25 \
  https://api.partner.example/
~~~

The name and IP **api.partner.example / 203.0.113.25** are documentation examples, **not targets to run directly**. Replace both with an authorized FQDN and verified IP belonging to the system under test. **--resolve** tests DNS isolation with the same HTTPS Host/SNI; never use **-k/--insecure** as a fix for TLS errors, as it hides real certificate failures.

### Failures appearing only when traffic increases

Even with valid DNS and routes, connections can break due to **conntrack table exhaustion**, **NAT port exhaustion**, stateful firewall timeouts, rising retries/concurrency, or proxy overload. Symptoms often include intermittent timeouts, peak-hour failures, or impact limited to one node/subnet. Inspect metrics/logs for conntrack, egress gateways, NAT gateways, and TCP retransmissions; correlate with request rates and new connection rates rather than blaming everything on DNS.

### Notes on IPv6 and dual-stack

An FQDN can return both **A** and **AAAA** records. If an application prefers IPv6 while the cluster lacks valid IPv6 egress, access can be slow or time out depending on fallback behavior. Compare the same endpoint over IPv4/IPv6 when tools support it; do not disable IPv6 cluster-wide just to work around an unverified service.

## 10. Advanced Diagnostic Commands and Permission Limits

**Prefer tools already available in the source Pod.** If a minimal image lacks `curl`/`dig`/`ip`, use an **ephemeral debug container** inside the source Pod with an organization-approved image. Creating ephemeral containers requires RBAC permissions, and some clusters restrict them via admission/security policies.

Example:

~~~bash
# Check source Pod and container names
kubectl -n shop get pods -o wide
kubectl -n shop get pod FRONTEND_POD -o jsonpath='{.spec.containers[*].name}'

# When permitted, open an ephemeral debug container inside that same Pod
kubectl -n shop debug -it pod/FRONTEND_POD \
  --image=nicolaka/netshoot:v0.13 \
  --target=frontend -- /bin/bash
~~~

Replace **FRONTEND_POD** and container names with actual values. The example image may not be pullable in private environments; use an approved diagnostic image if needed. Depending on the runtime, **--target** does not guarantee sharing the target container's process namespace; the debug container still shares the Pod-level network namespace for testing connectivity. Do not assume shell or packet capture privileges are granted by default.

When packet inspection at source/destination is needed in an authorized environment, observe minimal headers using **tcpdump** or CNI telemetry. Keep captures brief, filter strictly to the relevant IP/port, and avoid storing payloads containing tokens or user data. Example filtering TCP 8080:

~~~bash
tcpdump -ni any -c 30 'tcp port 8080'
~~~

Clusters running Cilium, Calico, or cloud CNIs may offer flow logs, policy verdicts, drop reasons, and dedicated tools. Pick **the tool matching the installed plugin** and check its version before interpreting output; do not mix commands across different CNIs.

## 11. Connectivity Troubleshooting Runbook

### Step 1 — Confirm impact and scope

- Which SLI degraded: HTTP 5xx rate, gRPC failures, timeouts, p95/p99 latency, synthetic probes, or failed transaction counts?
- Who is impacted: one Pod, one node/zone, one route, an entire Service, or an entire namespace?
- What changed beforehand: deploy/rollout, label/NetworkPolicy edits, added nodes, CNI, DNS, route tables, NAT, firewall, or proxy changes?
- Is there sufficient request volume to conclude? When seeing **No data**, check data collection and independent probes.

### Step 2 — Cross-check Kubernetes state

~~~bash
kubectl -n shop get deploy,svc,pods -o wide
kubectl -n shop rollout status deploy/checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

A **Running** Pod is not necessarily **Ready**; the Service may have lost healthy endpoints. If Pods are Pending due to scheduling/IP capacity issues, resolve that before investigating the datapath. If Pods restart continuously due to OOMKilled, broken connectivity may be a consequence of container crash loops rather than a CNI failure.

### Step 3 — Test from the same source in order

1. **DNS name:** `resolv.conf`, `dig` A/AAAA; if failing, inspect CoreDNS, DNSCache, and port 53 policy.
2. **Pod IP:** test TCP/HTTP directly to an endpoint verified as Ready.
3. **Service ClusterIP:** test the Service's actual port; cross-check EndpointSlice and Service LB.
4. **Cross-node:** run the same test with destination/source on a different node if available; compare CNI, routes, tunnels, firewalls, and MTU.
5. **External:** test the FQDN, compare against a verified IP, and check egress routes/NAT/proxy/TLS.

Record results in a table covering **timestamp, source Pod/node, destination, protocol, port, DNS result, TCP result, HTTP/TLS result**. Control tests should mirror real requests as closely as possible.

### Step 4 — Choose the right mitigation

| Stronger Evidence | Evidence-Based Action | Caution Required |
| --- | --- | --- |
| Wrong Service selector or unready backend | Fix selector, port/targetPort, or readiness cause through the deployment pipeline | Avoid sending traffic to unhealthy Pods |
| Default-deny NetworkPolicy accidentally blocks frontend | Add minimal allow rules matching exact labels, namespaces, ports | Do not open namespace-wide ingress/egress for convenience |
| Overloaded CoreDNS or broken DNS forwarding | Analyze upstream load/config, capacity, DNS policies, then restore per runbook | Caching only masks symptoms; wrong forwarding still fails |
| Only cross-node fails after firewall/CNI edit | Compare routes/tunnels/MTU and prior changes; fix the underlying configuration | Routing/CNI changes can impact the entire cluster |
| Egress fails only from one subnet/node | Inspect routes, NAT/egress gateway, SNAT IP, conntrack, and firewalls | Do not alter allowlists before knowing the real source IP |
| HTTPS fails while TCP 443 connects | Inspect SNI, certificate chain, trust store, proxy, and auth | Never disable TLS verification to mask an incident |

All configuration changes should go through authorized change processes, remain tightly scoped, have a rollback plan, and include post-change monitoring. When evidence is still incomplete, preserve diagnostic artifacts before mass-restarting Pods, kube-proxy, or CNI agents.

### Step 5 — Verify recovery

Do not close an incident just because one curl succeeded. Re-measure:

- **User-facing SLIs:** 5xx/timeouts, latency, synthetic probes, and task success rate.
- **Kubernetes stability:** desired/available replicas, readiness, EndpointSlices, and scheduling/restart errors.
- **Multi-dimensional paths:** from Pods on different nodes, DNS/Pod IP/Service IP/egress; both short requests and sufficiently large payloads if MTU was previously suspected.
- **Telemetry:** CNI drops, TCP retransmissions, DNS SERVFAIL/timeouts, and conntrack/NAT saturation no longer spike abnormally.
- **Recurrence:** monitor after rollout/scale and update runbooks, SLIs/alerts, and GitOps configuration if modified.

## 12. Safe Lab: Mapping Network Paths and Testing NetworkPolicy

**Objective:** deploy an HTTP echo backend and a diagnostic Pod in an isolated namespace, then test Service DNS, Pod IP, and optionally cross-node traffic. Practice only on a **lab/staging cluster** where you have namespace management rights; never send test traffic to unauthorized external services.

### Part A — Initialize the test Service

~~~bash
kubectl create namespace net-lab
kubectl -n net-lab create deployment echo \
  --image=hashicorp/http-echo:1.0.0 -- -text=ok -listen=:5678
kubectl -n net-lab expose deployment echo \
  --name=echo --port=5678 --target-port=5678
kubectl -n net-lab run diag \
  --image=nicolaka/netshoot:v0.13 --restart=Never \
  --command -- sleep 3600

kubectl -n net-lab rollout status deployment/echo
kubectl -n net-lab get pod,svc -o wide --show-labels
kubectl -n net-lab get endpointslice -l kubernetes.io/service-name=echo
~~~

Image/version choices are for practice; verify they can be pulled in your environment. If **net-lab** already exists or holds other resources, do not treat it as an isolated lab namespace.

From the **diag** Pod, test:

~~~bash
kubectl -n net-lab exec diag -- cat /etc/resolv.conf
kubectl -n net-lab exec diag -- dig +time=2 +tries=1 echo.net-lab.svc.cluster.local
kubectl -n net-lab exec diag -- curl -sv --connect-timeout 3 --max-time 8 http://echo:5678/
~~~

**Expected:** DNS holds the Service record; HTTP returns **ok** once the echo Pod is Ready. Check the echo Pod IP in **get pod -o wide**, then run **curl directly to Pod IP:5678** to compare. If the DNS-based command fails, inspect DNS results, ClusterIP, and direct Pod IP sequentially.

### Part B — Optional cross-node test

If your lab cluster has **at least two nodes** with sufficient resources, create **diag-other-node.yml** to place the test Pod on a different node from the echo Pod using `podAntiAffinity`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: diag-other-node
  namespace: net-lab
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: echo
          topologyKey: kubernetes.io/hostname
  containers:
    - name: diag
      image: nicolaka/netshoot:v0.13
      command: ["sleep", "3600"]
~~~

Apply and verify node placement:

~~~bash
kubectl apply -f diag-other-node.yml
kubectl -n net-lab get pod -o wide
kubectl -n net-lab exec diag-other-node -- curl -sv --max-time 8 http://echo:5678/
~~~

**Expected:** when anti-affinity is satisfied, **diag-other-node** runs on a different node from echo and can still reach the Service. If the Pod stays Pending, read events: the cluster may lack enough nodes or eligible nodes; **Pending does not prove cross-node CNI is broken**. To isolate CNI further, also test the target **Pod IP** from this Pod, then compare with **diag** from Part A. Verify actual node placement instead of assuming the scheduler placed it as intended.

### Part C — Controlled NetworkPolicy test

Only if your plugin supports NetworkPolicy enforcement, create **deny-echo-ingress.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-echo-ingress
  namespace: net-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
~~~

This policy selects the echo backend, isolates ingress, and defines no allow rules. Apply in **net-lab**:

~~~bash
kubectl apply -f deny-echo-ingress.yml
kubectl -n net-lab get networkpolicy
kubectl -n net-lab exec diag -- curl -sv --connect-timeout 3 --max-time 8 http://echo:5678/
~~~

**Expected when CNI enforces policy:** connections from **diag** to echo are blocked; the error type may be a timeout. If the connection still succeeds, inspect Pod labels, other policies with allow rules, whether the plugin enforces policies, and whether an existing connection is being reused. Do not conclude the YAML is wrong based on one successful curl.

Delete the policy and retest:

~~~bash
kubectl -n net-lab delete networkpolicy deny-echo-ingress
kubectl -n net-lab exec diag -- curl -sv --max-time 8 http://echo:5678/
~~~

### Part D — Collect evidence and clean up the lab

Minimum record for the lab exercise:

| Test | Source / Node | Destination | Result and Evidence |
| --- | --- | --- | --- |
| Service DNS | diag / node A | echo.net-lab.svc.cluster.local | DNS answer / error |
| Service HTTP | diag / node A | Service echo:5678 | HTTP code, timing |
| Direct Pod HTTP | diag / node A | Pod IP echo:5678 | HTTP code, timing |
| Cross-node HTTP | diag-other-node / node B | Service and Pod IP | Success / timeout |
| After deny NetworkPolicy | diag / node A | Service echo:5678 | Behavior while policy applied |
| After removing NetworkPolicy | diag / node A | Service echo:5678 | Recovery confirmation |

~~~bash
# Only delete the namespace if it was created by this lab and holds no other resources to retain.
kubectl delete namespace net-lab
~~~

The lab is complete when the learner can **explain which layer is responsible**, back it up with test results, and articulate why ping or a single curl is insufficient proof.

## 13. Case Study: Intermittent Failures After Adding New Nodes

A `checkout-api` Service has four Pods spread across two nodes. Frontend calls to the Service are sometimes fast and sometimes time out. Dashboards show rising error rates following a recent node addition; DNS still resolves accurately and all Pods are Running.

**Hypotheses and verification:**

1. Inspect **EndpointSlice**: all four endpoints are Ready and the Service selector is accurate.
2. Call each endpoint's **Pod IP** directly from frontend: two endpoints on the old node work, while two endpoints on the new node time out.
3. Call the same Pod IPs from a Pod on the new node: results may differ depending on local vs. cross-node paths. Record exact source/destination nodes to confirm an inter-node issue rather than blaming the Service immediately.
4. Compare CNI datapath, node routing, policies, and firewalls on the new node: discover that infrastructure firewall rules lack the tunnel/underlay traffic actually used by the plugin.
5. Restore the minimal required rules per approved network configuration and re-verify Pod IP, Service IP, HTTP 5xx, latency, and flow drops.

This is a **hypothetical scenario** illustrating how to form hypotheses. If direct Pod IPs worked on every node while Service access failed, the investigation would shift toward Service LB, EndpointSlice, or a service mesh. If only large-payload requests failed, MTU/MSS tests would be needed instead of concluding the firewall blocks the entire path.

## 14. Quick Decision Table and Pre-Closure Checklist

| Observation | Priority Suspect | Next Evidence |
| --- | --- | --- |
| DNS FQDN fails; ClusterIP and Pod IP both work | DNS/CoreDNS, search domain, DNS egress | resolv.conf, dig, DNSCache, UDP/TCP 53 policy |
| Pod IP works; Service ClusterIP fails | Service selector/port, EndpointSlice, kube-proxy/eBPF LB | svc/endpointslice YAML, datapath LB, readiness |
| Same-node works; cross-node fails | CNI, routing, tunnel, firewall, MTU | Node placement, routes, CNI drops, MTU/path tests |
| Fails from one source, works from another | NetworkPolicy, labels, node, SNAT source | Pod/ns labels, ingress+egress policies, routes |
| External FQDN resolves but TCP times out | Egress route, NAT, firewall, proxy, upstream | Real source IP, conntrack/NAT metrics, security groups |
| TCP connects, TLS fails | SNI, certificate, CA/clock, proxy | TLS diagnostics and server certificate chain |
| Only large payloads or peak traffic fail | MTU/MSS/PMTUD, conntrack/NAT saturation | tracepath, retransmissions, drop counters, NAT/conntrack |
| Pod Running yet 503 increases | Backend readiness, EndpointSlice, app/Service | Ready condition, deployment status, per-backend 5xx |

**Operational checklist:**

- Identified **source, destination, protocol, port, timing, scope, and user impact**.
- Distinguished success/failure across **DNS → Pod IP → Service IP → cross-node path → egress** using same-source tests.
- Verified **Pod/Node/Deployment/Service/EndpointSlice**, labels, and corresponding ingress/egress policies.
- If CNI was suspected, checked **both directions of the path**, routes, tunnels, MTU, firewalls, and telemetry specific to the **actual plugin**.
- If egress was suspected, verified **DNS answer, routes, post-NAT/proxy source IP, firewalls, TLS/SNI**, and application error type.
- If configuration was changed, reviewed per RBAC/process, verified after rollout, and prepared a rollback plan.
- Confirmed **service SLIs** returned within thresholds, and updated the timeline, root cause, dashboards, alerts, and runbooks.

Effective Kubernetes network troubleshooting is the process of **narrowing scope through controlled tests**. A broken connection can originate in the application, DNS, policies, the CNI datapath, node-to-node links, or external egress. By maintaining source/destination context and validating service impact, operators act at the right layer, avoid unnecessary changes, and restore workloads to desired state safely.
