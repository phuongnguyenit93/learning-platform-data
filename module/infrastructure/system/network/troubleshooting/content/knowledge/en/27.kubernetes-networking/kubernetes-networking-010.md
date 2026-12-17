# Checking Outbound Paths, SNAT, and Cluster Egress Policies

## Learning Objectives

After this lesson, you can:

- **Trace the egress path** from an application in a Pod through the network namespace, CNI/dataplane, node, underlay/VPC/VNet network, NAT gateway, firewall, proxy, or service mesh to an external destination; identify which points can change the source address.
- **Distinguish Pod IP, Node IP, egress gateway IP, NAT gateway IP, and the public IP address observed by the destination server**; do not assume the server always sees the Pod or Node IP.
- Classify problems at the **DNS → route/CNI → NetworkPolicy → SNAT/conntrack → cloud firewall/NAT → TCP/UDP → TLS/HTTP/gRPC** layers using evidence at the exact timestamp.
- Understand **Kubernetes NetworkPolicy egress** semantics: Pods selected by a policy, `policyTypes`, default-deny, additive allow rules, `namespaceSelector`/`podSelector`, `ipBlock`, and CNI-dependent limitations; do not confuse standard NetworkPolicy with plugin-specific FQDN policies.
- Distinguish cluster and external policies: **CNI policy**, host network namespace, cloud Security Group/NSG/NACL, route tables, NAT gateway, enterprise firewall, proxy, and service-mesh egress gateway.
- Use `kubectl`, Kubernetes API information, Linux commands that inspect the exact node/network namespace, rate-limited DNS/TCP tests, logs/traces, and approved packet captures to isolate the issue instead of blindly deleting NetworkPolicies or changing NAT.
- Investigate scenarios: DNS blocked by egress deny; FQDN resolves but TCP times out; Pod A/Node A reaches outside while Pod B/Node B fails; source IP misses the allowlist; SNAT/conntrack port exhaustion; proxy/TLS timeout; dual-stack IPv6 egress behaving differently from IPv4.
- Write an incident report distinguishing **observed, hypotheses, not proven, verification tests, owner, and rollback**, with complete flow, Pod, namespace, node, CNI, IP family, NAT stage, and timestamps.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module: training a network troubleshooting workflow from symptoms/scope to verifying DNS, IP, routing, TCP, TLS, and HTTP via measurements, packet captures, and logs rather than guessing configuration changes. Every example should be interpreted within the scope of **one workload, one hop, and one specific timestamp**.

> **Safety boundaries:** The IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are reserved for documentation. `api.example.test` and `payments.partner.example.test` are fictitious names. Reading manifests, logs, or metrics requires appropriate permissions. `kubectl exec` spawns a new process in a Pod; `curl`/`nc` generates network traffic; `tcpdump` captures sensitive metadata/payloads. Only test against authorized targets with rate/time limits. Do not create debug Pods, attach ephemeral containers, modify NetworkPolicies, flush conntrack, change egress gateways, or restart the CNI in production without approval.

## 1. “A Pod Cannot Reach Outside” Is a Symptom, Not a Root Cause

### 1.1. Distinguishing Five Questions

1. **Can the Pod resolve the name?** DNS to CoreDNS/NodeLocal DNSCache or external DNS; does it return the right A/AAAA records?
2. **Does the Pod have a route and socket to the right IP/port?** Route inside the Pod, path through node/CNI, source IP, and next hop?
3. **Is the flow permitted by policy?** Kubernetes NetworkPolicy, CNI-specific policy, host firewall, cloud firewall, proxy ACL?
4. **What source does the packet leave the cluster with?** Pod IP, Node IP, egress gateway IP, private NAT gateway IP, or public IP?
5. **Can the destination server receive and reply?** TCP handshake, UDP protocol, TLS/SNI/CA, HTTP status, gRPC trailers, and return path?

A successful DNS query **does not prove** outbound TCP/443 works. A successful TCP connect **does not prove** TLS certificate, HTTP hostname, authorization, or proxy upstream are correct. A command working from a node **does not prove** traffic from a Pod is handled the same way by policy/NAT.

### 1.2. Reproducible Incident Description

Do not write “K8s egress down”. Write:

> “From namespace `orders`, Pod `worker-7f4...` on node `node-b`, an HTTPS request to `payments.partner.example.test:443` at 10:21–10:24 returned a connect timeout. CoreDNS returned `203.0.113.20`; a Pod on `node-a` of the same workload succeeded. Need to check NetworkPolicy, route/CNI, node SNAT, cloud NAT, and cross-check the public IP seen by the partner.”

Minimum fields: cluster/context, namespace, Pod UID/name, node, CNI, FQDN + actual IP after DNS, source/destination/port/protocol, IP family, whether the container has a sidecar, ISO 8601 timestamp with timezone, error message, and simultaneous results from a healthy Pod/Node and a failing Pod/Node.

### 1.3. Scope Is More Useful Than Guessing

| Failure scope | Priority hypotheses | Do not jump to conclusions |
| --- | --- | --- |
| Only one Pod | DNS/cache/app/proxy, Pod labels/policy, Pod IP/netns, workload-specific issue | Cluster-wide NAT gateway is definitely down |
| All Pods in one namespace | NetworkPolicy/labels, DNS/proxy config, namespace-specific CNI policy | All nodes lost Internet |
| Only Pods on node B | CNI agent/node route, conntrack, SNAT, cloud subnet/zone/firewall | Global DNS is always failing |
| Many Pods on many nodes in the same subnet/zone | Route table/NAT gateway/SG/NACL, regional egress service | Need to redeploy all Pods |
| Only one FQDN or partner IP | Destination ACL/allowlist, DNS/CDN, TLS/SNI, proxy policy | Cluster egress is broken everywhere |
| DNS fails while IP-literal TCP can succeed | DNS egress, resolver policy, CoreDNS/NodeLocal | Application TCP port is definitely blocked |
| DNS and TCP succeed, HTTP 403/407 | Proxy/WAF/authentication/partner allowlist, source IP | Cluster lacks a default route |
| Only IPv6 fails, IPv4 passes | IPv6 route/ACL/CNI/egress capability/AAAA listener | A/IPv4 record is wrong |

**The unit of observation is a flow, not the overall cluster.** Even when a cluster has “Internet”, a Pod may be subject to an egress policy designed to isolate it.

## 2. Full Egress Path from Pod to Outside the Cluster

### 2.1. Multi-Layer Diagram

~~~text
             Kubernetes Pod: orders/worker
       +--------------------------------------+
       | Application + optional sidecar/proxy |
       | TCP socket in Pod network namespace  |
       | eth0: 10.244.7.23 (example)          |
       +----------------+---------------------+
                        |
                 veth / CNI dataplane
                        |
                 Node node-b (private IP)
                        |
           [CNI policy / routing / BPF]
                        |
         [Node masquerade / conntrack if any]
                        |
          Node private IP: 10.10.4.12
                        |
         VPC/VNet subnet route / firewall
                        |
          [Egress gateway / NAT gateway?]
                        |
     Public SNAT IP: 198.51.100.72 (example)
                        |
               Internet / VPN / WAN
                        |
       Partner endpoint: 203.0.113.20:443
                        |
                Return packets/ACK
~~~

The diagram illustrates **possible hops**, not a claim that every cluster performs NAT at both the node and a cloud NAT gateway. A cluster with pod-routable CIDRs, Cilium eBPF masquerading, Calico BGP, private network peering, IPv6 native routing, cloud Egress NAT, or a service mesh can look completely different.

### 2.2. Packet Capture Points Must Be Tied to a Network Namespace

- **Inside the Pod:** the application sees `10.244.7.23` as source; it may see sidecar interception but does not necessarily see outer NAT.
- **Host-side veth/CNI:** sees the Pod IP or post-dataplane-transform packets depending on the measurement point/driver.
- **Node uplink:** may see the Node private IP after masquerade, or the Pod IP if directly routed.
- **Cloud/VPC NAT/firewall:** may see the node private IP translated to an egress public IP and translated port.
- **Destination server/partner:** sees the public/gateway/proxy address terminating TCP with it; if an HTTP proxy terminates the connection, the partner sees the **proxy IP**, not directly the Pod/Node IP.

If a partner server says “we see IP `198.51.100.72`”, ask **at which layer and by whom it was translated**. Do not take Pod IP `10.244.7.23` and put it into a public allowlist.

### 2.3. Know What Environment the Cluster Runs In

| Environment | What can differ |
| --- | --- |
| Bare metal/Linux nodes | Pod CIDR via CNI route/overlay, node firewall, separate NAT or egress gateway |
| Cloud managed Kubernetes | VPC/VNet route tables, per-subnet NAT gateway, cloud firewalls/SG/NSG/NACL, managed egress |
| CNI overlay | Inner Pod packet is encapsulated in VXLAN/Geneve/IP-in-IP or similar; MTU/underlay become points to measure |
| CNI direct routing/native | Pod CIDR may be routed via L3; SNAT is determined by plugin/node/cloud policy |
| IPv6/dual-stack | IPv6 may be routed directly without NAT66, or use an egress gateway/NAT64 by custom design; do not assume IPv4 SNAT applies identically |
| Service mesh | App → local proxy/sidecar → mesh/egress gateway → external peer; source IP and TLS policy change per hop |

**Do not apply one cloud/CNI's NAT formula to all clusters.** Verify the CNI name/version, topology, IPAM/Pod CIDRs, node placement, cloud subnet routes, and actual egress architecture.

## 3. Defining Egress and How Paths Differ

### 3.1. Pod → Public IP

~~~text
Pod (10.244.7.23:50012) -> 203.0.113.20:443
                       |
                     CNI / node
                       |
                 SNAT may occur
                       |
                 VPC NAT / Internet
~~~

In this test, DNS may be needed if starting from an FQDN, plus a route to the public IP, TCP/443 egress policy, NAT/Internet gateway, TLS/SNI, and server allowlist. If a Pod lacks a public source, outbound traffic normally needs an appropriate SNAT or public route design.

### 3.2. Pod → Internal Network/VPN/Peering

~~~text
Pod 10.244.7.23 -> corporate 10.40.5.20:443
                       |
              CNI / node / VPN or peering
~~~

Many setups **do not SNAT the Pod CIDR** when going to an internal network because they want to preserve the Pod IP source and have a return route. If the corporate network has no route back to the Pod CIDR, replies may be dropped. Conversely, if the node SNATs the Pod IP to the Node IP, internal systems may see the Node source instead of the Pod. You must know the CIDR, route, and non-masquerade policy design.

### 3.3. Pod → ClusterIP Service

A Kubernetes `ClusterIP` is an internal virtual service address, typically load-balanced to endpoints/Pods. This is **not** synonymous with Internet egress:

- Packets going to a Service IP may undergo DNAT/eBPF load balancing to an endpoint.
- Egress and ingress NetworkPolicies may apply depending on implementation and NAT ordering; check based on the actual flow and CNI.
- An internal HTTP proxy or gateway may have a ClusterIP, while the Pod subsequently reaches the Internet through the gateway.

If a Pod calls `https://external-api` via `http-proxy.svc.cluster.local`, “Pod outbound egress” actually involves **two connections**: Pod → proxy Service, and proxy Pod/Node → Internet. Egress policy and SNAT must be checked on **both**.

### 3.4. Node → Internet Does Not Represent Pod → Internet

Node processes use host networking/routing and may not be subject to NetworkPolicies applied to regular Pods. A `hostNetwork: true` DaemonSet also has different source, DNS policy, and security semantics from non-hostNetwork Pods.

If `curl` from a node succeeds while from a Pod it times out, investigate Pod-specific policy, CNI, SNAT, container proxy/DNS, and namespace. Conversely, node outbound failure does not rule out a Pod using a dedicated egress gateway with a working path.

## 4. SNAT: Who Changes the Source IP and at Which Hop?

### 4.1. Source IP/Port Can Change Multiple Times

~~~text
Stage A - Pod socket:
  10.244.7.23:50012 -> 203.0.113.20:443

Stage B - after node masquerade (if present):
  10.10.4.12:61032 -> 203.0.113.20:443

Stage C - after cloud NAT gateway (if present):
  198.51.100.72:45019 -> 203.0.113.20:443

Stage D - partner observed:
  source = 198.51.100.72:45019
~~~

The example shows **SNAT changes both the source address and potentially the source port**. There is no rule that every hop always translates: a deployment may translate only once, or go through an egress gateway with a static IP, or not translate at all if the Pod subnet is routed directly.

### 4.2. Why Does SNAT Need Connection State?

Stateful NAT typically stores mappings so that when a reply returns to `198.51.100.72:45019`, the system can deliver it back to the corresponding flow on the node/Pod. State may reside in kernel conntrack, a NAT gateway, an eBPF map, or a dedicated appliance depending on architecture.

When state runs out of space, expires too early, encounters asymmetric routing, or hits node/gateway failover:

- SYN leaves, but SYN-ACK does not reach the Pod.
- Active connections get reset or time out.
- Many outbound TCP connections to the same destination hit port exhaustion.
- Only one node/egress IP shows elevated errors while other nodes are healthy.

Do not attribute every TCP timeout to a missing NetworkPolicy rule; **return paths and NAT state** matter too.

### 4.3. Partner Source IP Allowlists

A partner may only allow `198.51.100.72`. If a cluster adds a new node/subnet/NAT gateway or an egress gateway fails over, the public source IP changes to `198.51.100.73` and the partner returns timeout/403 depending on policy.

Verification approach:

1. Confirm the IP that the **exact Pod and exact request** actually use when leaving.
2. Check partner firewall/access logs by timestamp and source IP/port.
3. Inspect gateway/NAT EIP assignments, VPC routing, and per-zone/subnet NAT.
4. Cross-check if going through an HTTP proxy: the partner sees the proxy's public IP, not necessarily cloud node NAT.
5. Verify whether the error is a TCP timeout, TLS issue, or HTTP 403; their natures differ.

**Do not put an unowned “what is my IP” endpoint into a production Pod** to measure without authorization; it creates external connections and can leak infrastructure IPs. Prefer egress gateway/NAT/partner logs and organization-managed test endpoints.

### 4.4. Masquerade and ip-masq-agent Are Mechanisms, Not Assumptions

In many Linux clusters, Pod traffic to CIDRs outside the cluster may be **masqueraded/SNATed at the node**. Some deployments configure `ip-masq-agent` or an equivalent mechanism with a list of **non-masquerade CIDRs**:

- Destinations within those prefixes retain the Pod IP source if routing/return paths allow.
- Destinations outside the list may be SNATed to the Node IP.
- The CNI may manage eBPF masquerade or iptables/nftables rules directly; policy may vary per node, Pod, or destination.
- Managed clusters may maintain this list automatically, syncing configuration from the control plane.

Do not assert that every node runs `ip-masq-agent`, or that `/etc/config/ip-masq-agent` is a universal config path. Only conclude after reading the CNI design and **actual** state. Changing non-masquerade CIDRs can break return paths from corporate networks; it requires an owner, route impact analysis, and rollback.

### 4.5. DNAT vs. SNAT

- **DNAT:** changes the **destination address/port**, e.g., ClusterIP Service → Pod endpoint, NodePort/ingress forwarding.
- **SNAT:** changes the **source address/port**, usually so egress/return traffic flows properly through a node/NAT gateway.
- **Masquerade:** a form of SNAT that selects the source address based on interface/route.
- **Proxy:** can **terminate one TCP connection and open a new connection**, rather than simple packet NAT.

In a packet capture, if the destination IP changes after load balancing, do not assume NetworkPolicy sees the same destination IP at every phase: the enforcement point and before/after translation depend on the CNI/dataplane.

## 5. How IPAM, Pod CIDR, and Node Routes Affect Egress

### 5.1. Pod IPs Are Not Necessarily Routable by External Networks

A Pod `10.244.7.23/24` has a default route inside its namespace:

~~~text
default via 169.254.1.1 dev eth0
10.244.7.0/24 dev eth0 ...
~~~

This is **one dataplane example**; not every kubelet/CNI uses this style of gateway address. CNIs like Cilium may use a virtual gateway/link-local address, Calico may use another model, and cloud VPC-native CNIs may assign Pod IPs from a routable subnet. Therefore, do not treat a gateway outside the Pod prefix as an error when the CNI design uses host routes.

### 5.2. Underlay Routes and Overlay Encapsulation

~~~text
Pod A 10.244.7.23 (Node A)
      |
   CNI overlay
      |
Outer packet: Node A 10.10.4.12 -> Node B 10.10.5.18
      |
   Underlay route / cloud firewall
      |
Pod B 10.244.8.19 (Node B)
~~~

Cross-node Pod-to-Pod failures may stem from underlay/encapsulation, though this lesson focuses on **outbound egress**. For Pod → Internet, the outer path may go only to an egress gateway/node or NAT gateway depending on the CNI. Do not take Docker Swarm's assumed VXLAN port and apply it to a Kubernetes CNI: VXLAN/Geneve/IP-in-IP/eBPF-native routing ports and policies must be checked for the **exact plugin/version**.

### 5.3. Checking Routes to the Exact Destination

If authorized to run commands inside a running container/Pod that already has the tools:

~~~bash
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

`ip route get` inside a Pod shows the **expected source/interface/next hop of the Pod namespace**; it does not tell you what source the partner will see after node SNAT or cloud NAT. On the actual node, the route command may return a different source/interface; that is not a contradiction because they are two different network stacks.

### 5.4. Prefix Overlap Issues

A Pod CIDR `10.244.0.0/16` overlapping with a corporate network or cloud peering, or a more specific static route pointing to the wrong place, can route Pod packets to the wrong CNI overlay/component. DNS may return the right IP, yet TCP cannot reach it.

Investigate via Pod/node routes, CNI IPAM configuration, VPC route tables, and the return path. **Do not reflexively change the cluster Pod CIDR in production**: this is usually a difficult architectural change and risks requiring node/cluster recreation.

## 6. Kubernetes NetworkPolicy: Conditional Egress Isolation

### 6.1. Standard NetworkPolicy Is a Pod L3/L4 Policy

Kubernetes `NetworkPolicy` is a standard API using `podSelector` within a namespace to select which Pods a policy applies to. The `egress` section describes permitted destinations/ports for selected Pods **when they are egress-isolated**. Whether a policy takes effect **depends on a network plugin/CNI enforcing NetworkPolicy**; the Kubernetes API accepting an object does not mean the dataplane is enforcing it.

Key principles:

1. By default, a Pod is **not egress-isolated** if no NetworkPolicy selects that Pod for egress.
2. A Pod selected by a policy with `policyTypes: [Egress]` or corresponding egress isolation is restricted to the allowed egress rules.
3. NetworkPolicies applying to the same Pod have **additive allow semantics**, not “newer deny rule beats older rule”. Standard Kubernetes NetworkPolicy has no priority-ordered deny rule.
4. A Pod → Pod connection may need **allowed egress at the source** and **allowed ingress at the destination** when the receiver is ingress-isolated; reply traffic for allowed connections behaves according to plugin enforcement/state.
5. Standard NetworkPolicy is primarily **Pod L3/L4**, not native HTTP hostname, TLS SNI, URL path, or built-in domain-based allowlisting.

### 6.2. Egress Default-Deny: An Example to Understand Before Using

~~~yaml
# Academic example: DO NOT copy-paste straight into production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

In namespace `orders`, `podSelector: {}` selects **every Pod**; `policyTypes: [Egress]` + `egress: []` specifies allowing no egress per standard policy semantics for those Pods. This can block DNS, API access, or remote dependencies unless **allow rules** come from another policy.

**Critically important:** Even though the object is named “deny-all”, if another NetworkPolicy selects the same Pod and allows the corresponding egress, the union of allow rules can still permit the connection. Standard NetworkPolicy has no ordered hard deny; actual enforcement also depends on the CNI.

### 6.3. Verifying Whether a Policy Actually Selects the Pod

A policy only affects Pods matching `podSelector` in the **namespace where the policy is created**. For example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: worker-egress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: worker
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
      ports:
        - protocol: TCP
          port: 443
~~~

In this example, the rule allows **TCP/443** to addresses within `203.0.113.0/24` provided the CNI enforces according to the appropriate address semantics/phase. It **does not** automatically allow DNS UDP/TCP/53 to CoreDNS, does not allow every FQDN pointing outside that CIDR, and does not guarantee cloud egress NAT/partner allowlists are right.

Always check the Pod's and namespace's actual labels, not just the Deployment name. If a Pod lacks the `app=worker` label, the policy does not select it even if its name starts with `worker`. A newly rolled-out Pod with different labels may be selected by a different policy.

### 6.4. Selector OR and AND Rules

Inside one `egress.to`:

~~~yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            team: shared
        podSelector:
          matchLabels:
            app: proxy
    ports:
      - protocol: TCP
        port: 3128
~~~

`namespaceSelector` and `podSelector` within **the same element** of `to` mean **AND**: selecting Pods with `app=proxy` inside namespaces labeled `team=shared`. If written as **two separate elements** in the `to` list, the result is **OR** between the two target sets, which can be much broader.

~~~yaml
# Two to-items = OR, broader scope than the example above:
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            team: shared
      - podSelector:
          matchLabels:
            app: proxy
    ports:
      - protocol: TCP
        port: 3128
~~~

In the OR form, a `podSelector` element without a `namespaceSelector` selects Pods in the **NetworkPolicy's own namespace**, not every namespace. Reading YAML indentation carefully is vital; differing by a single leading hyphen can alter the allowed target set.

### 6.5. `ipBlock` and Limitations with Service/NAT

`ipBlock.cidr`/`except` are IP CIDR filters per API semantics, typically useful for **external cluster destinations**. For Pod IPs, ClusterIP Services, SNAT/DNAT, and plugin implementations, whether policy evaluates **before or after translation** can differ. Kubernetes documentation also notes that connections to Services rewritten in the pipeline can affect policy behavior; do not deduce that an `ipBlock` matching a ClusterIP will match endpoints the same way across every CNI.

**Diagnostic recommendation:** record both the IP the client intends to call (service/FQDN resolution) and the backend IP after translation if applicable, then check CNI policy verdicts/traces. Do not read `ipBlock` alone and assert a packet will be allowed without knowing the CNI dataplane.

### 6.6. Standard NetworkPolicy Does Not Allow Directly by FQDN

Standard `NetworkPolicy` has `podSelector`, `namespaceSelector`, `ipBlock`, ports, and protocols; **there is no standard `toFQDNs` field**. Some CNIs such as Cilium or Calico have CRDs or extended policy engines for FQDN/HTTP/egress gateway rules, but syntax and capabilities vary by CNI and version.

**Do not copy one CNI's CRD into a cluster using another CNI**, and do not assume a new DNS record updates every FQDN policy instantaneously if a plugin has its own DNS caching/TTL/behavior. Before analyzing FQDN rules, identify the actual CNI and policy resources.

## 7. DNS Egress: Why DNS Fails Even When HTTPS Is Allowed

### 7.1. Resolver Inside the Pod

By default, a Pod typically receives `/etc/resolv.conf` configured by kubelet per `dnsPolicy`, cluster DNS, search suffixes, and ndots options; it may point to the CoreDNS Service ClusterIP or a NodeLocal DNSCache link-local address. DNS queries are usually **UDP/53**, and can fall back to or use **TCP/53** for large/truncated responses, DNSSEC, or other conditions.

A network policy allowing only TCP/443 to the Internet without allowing DNS → **FQDNs fail to resolve**, even though TCP to a literal IP might succeed if routing/NAT are valid.

### 7.2. Example Allowing DNS to Selected Pods

This is a **structural example** for a hypothetical cluster, not a copy-paste rule to apply immediately. It assumes CoreDNS Pods have label `k8s-app=kube-dns` in namespace `kube-system`, and namespace `kube-system` has label `kubernetes.io/metadata.name=kube-system`. Verify your cluster's labels and DNS mode before applying:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-selected-dns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: worker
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

**Limitation to state explicitly:** If the cluster runs NodeLocal DNSCache on host-network/link-local addresses or the CNI handles Service DNAT differently, a Pod-selector rule targeting **CoreDNS Pods** may not describe the actual hop to which the Pod sends DNS. In that case, inspect Pod `/etc/resolv.conf`, DNS Service/NodeLocal listeners, CNI policy verdicts, and real endpoints. Do not assume this policy suffices for every managed cluster.

### 7.3. DNS Query Succeeds, Yet the Application Cannot Reach Outside

An `nslookup`/`getent` may return A record `203.0.113.20`, yet:

- TCP/443 is denied by egress policy.
- DNS points to a private/internal VIP lacking a route.
- Cloud NAT/SG/NACL/firewall blocks SYN or return packets.
- The returned IP changed due to DNS/CDN and an `ipBlock` policy is stale.
- The app uses a proxy/sidecar or IPv6 AAAA instead of A.
- TLS hostname/certificate or HTTP authorization fails.

Do not call it a “DNS failure” merely because the application reports `Could not connect` after the resolver already returned an IP.

### 7.4. CoreDNS Upstream Also Needs Egress

When Pod → CoreDNS is allowed, but CoreDNS cannot query its upstream recursive resolver:

~~~text
Workload Pod -> CoreDNS Service (PASS)
CoreDNS Pod -> upstream resolver (FAIL due to policy/NAT/firewall)
Result: DNS SERVFAIL/timeout for external FQDN
~~~

Here the fault lies in **CoreDNS Pod/Node egress**, not workload Pod TCP/443. Check CoreDNS logs/metrics, DNS forward plugin/upstream addresses, policy/route/NAT of the CoreDNS namespace, and timeout patterns. Do not arbitrarily add public DNS when the cluster requires internal/split-horizon DNS.

### 7.5. Checking IP Family

A dual-stack client may receive both A and AAAA records and prefer IPv6 per Happy Eyeballs/client behavior. A cluster with healthy IPv4 egress NAT but missing corresponding IPv6 routing/egress policy will cause IPv6 attempts to fail or add latency before fallback. Test IPv4 and IPv6 separately when the target supports them and testing is permitted, instead of lumping all errors into one `curl` run.

## 8. Egress Policies Have Multiple Independent Layers

### 8.1. Policy Chain

~~~text
Pod L3/L4 egress NetworkPolicy (CNI-enforced)
         |
  Optional L7 CNI policy / sidecar outbound rules
         |
  Node firewall / host routing / conntrack / SNAT
         |
  Cloud SG/NSG/NACL / subnet route / NAT gateway
         |
  VPC/enterprise firewall / proxy / service mesh gateway
         |
  Partner allowlist, port, TLS, HTTP authorization
~~~

A flow succeeds only if every relevant condition allows it. **An allow at layer A does not override a deny at layer B**. Conversely, Kubernetes NetworkPolicy does not configure a cloud Security Group or partner firewall.

### 8.2. Kubernetes NetworkPolicy vs. CNI Extensions

| Type | Typical scope | Capabilities & limitations |
| --- | --- | --- |
| Standard `networking.k8s.io/v1 NetworkPolicy` | Pod-to-Pod/Pod-to-IP L3/L4 ingress/egress | Additive allow; no native FQDN/HTTP path/ordered deny |
| CNI-specific policies | Plugin-dependent: Cilium/Calico/... | May support FQDN, L7, global policy, egress gateway, ordered deny; APIs/behavior vary |
| Host firewall/node policy | Host network stack, node egress, forwarding | Can block Pod traffic even when NetworkPolicy allows it |
| Cloud SG/NSG/NACL | ENI/VM/subnet, differing stateful/stateless behavior | Usually unaware of Pod labels; routes & NAT also matter |
| HTTP proxy/mesh egress gateway | Application-level identity, hostname, TLS/SNI, URL | Opens a separate connection; public source IP may be the gateway/proxy |
| Partner IP allowlist/WAF | Source verification, mTLS, tokens, policy | May return TCP timeout or HTTP 403 depending on implementation |

A node-level firewall may apply to `hostNetwork` or forwarded packets differently from Pod CNI policy. When a CNI uses eBPF/XDP/TC, checking only iptables can miss where policies/NAT actually execute. Therefore, do not conclude “empty iptables = cluster has no policy”.

### 8.3. Egress Default-Deny May Be Intentional

A payments namespace might only be permitted to reach DNS/partners or a controlled proxy. If a Pod cannot call `example.com`, that is not automatically an incident. Compare the **expected workload policy** against the actual policy and business requirements. Bypassing policy by running a debug Pod in another namespace does not prove the original workload is healthy; it is a **comparison in a different security context** and may violate requirements.

## 9. Node, NAT Gateway, Firewall, and Egress Gateway

### 9.1. Node-Level Masquerade

A Linux node may use `iptables`, `nftables`, or an eBPF dataplane for NAT/forwarding. When Node A and Node B have different egress behavior due to CNI config drift, routes, conntrack pressure, or different subnets:

- Pods with the same image/namespace PASS on Node A and TIMEOUT on Node B.
- The Node IP/public gateway source may differ.
- Host routes on Node B may fail to reach the NAT gateway/egress policy.
- A CNI DaemonSet/node agent may be unhealthy or on a different revision.

Do not reflexively restart the DaemonSet or flush conntrack; collect Node/CNI logs and host counters first.

### 9.2. Cloud Subnet Routes and NAT Gateways

Private nodes without public IPs may reach the Internet via NAT gateways/firewalls deployed across one or more zones. Required conditions:

1. The node subnet route sends traffic to the correct NAT/gateway.
2. The NAT gateway has an outbound path to the Internet/remote network (Internet gateway, peering, transit, VPN depending on architecture).
3. Firewalls/security groups/NACLs allow egress and return traffic, including the right ports/ephemeral ports.
4. The SNAT IP/port pool has sufficient capacity for open connections.
5. The remote server/partner allows the source IP and the connection has valid TLS/HTTP.

A cloud NAT gateway does not necessarily see the Pod IP if the node already SNATed beforehand. Many cloud NAT architectures have public egress IPs per zone, subnet, or route; **do not assume a single IP for every Pod** before measuring or reading the configuration.

### 9.3. CNI/Mesh Egress Gateway

A plugin can deploy an **egress gateway** to force selected Pods/traffic through a designated node/gateway with a stable source IP. A service mesh also offers an egress gateway proxy at the application layer. The two differ:

~~~text
CNI Egress Gateway:
 Pod packet -> CNI redirect/routing -> gateway node -> SNAT / routing
              (source IP and 5-tuple may be translated)

Service Mesh Egress Gateway:
 App -> sidecar/proxy -> mesh gateway -> external TCP/TLS
              (may be a new connection, separate SNI/policy)
~~~

If a partner allowlists a public IP, inspect the **actual gateway used** and any subsequent NAT. Merely creating an egress gateway resource does not guarantee every Pod is selected or every FQDN or IP family automatically routes through it; selectors, mode, priority, destination CIDRs, and plugin version decide.

### 9.4. Proxy Environment and NO_PROXY

Applications may use `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY`, or transparent service-mesh interception. When using an HTTP proxy, the Pod's socket may look like:

~~~text
Pod 10.244.7.23:50120 -> proxy.svc.cluster.local:3128
Proxy Pod/Node -> partner 203.0.113.20:443
~~~

A direct test from the Pod to `203.0.113.20:443` **does not represent** app traffic going via the proxy, nor does it prove the proxy upstream is failing. Proxy access logs, CONNECT responses (such as 407 authentication), TLS/SNI, and the proxy's source IP are separate pieces of evidence.

Do not run `curl --noproxy '*'` to bypass a mandatory organizational proxy if policy prohibits it. If an approved comparison test is performed, explicitly record that the **direct path differs from the production path**.

### 9.5. When SNAT Is Not Needed

In private routed networks, Pod CIDRs may be routed directly to partners or data centers; the server needs a route back to the Pod IP. In that scenario, a no-SNAT configuration can be **by design**, whereas forcing SNAT could break auditing/identity. With routed IPv6, SNAT is not always necessary. Diagnosis must rely on return-routing/firewall architecture rather than assuming “all egress must NAT”.

## 10. Kubernetes API: Verifying Existing Pods, Nodes, and Policies

### 10.1. Start from the Right Context and Namespace

The following commands mainly read from the Kubernetes API, though they can expose internal topology; only use authorized kubeconfigs/clusters:

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get pods -n orders -o wide
kubectl get nodes -o wide
~~~

**Caution:** `kubectl config current-context` shows the selected context in kubeconfig, which is **not sufficient to verify production vs. staging per operational policy**; cross-check cluster identity/ownership via trusted sources before impactful commands. Do not paste full `kubectl config view --raw` output into reports because it may contain credentials.

Example `kubectl get pods -o wide` output:

~~~text
NAME                 READY   STATUS    IP           NODE
worker-7f4-example   1/1     Running   10.244.7.23  node-b
worker-7f5-example   1/1     Running   10.244.6.18  node-a
~~~

Same image on different nodes may traverse **different subnet routes, NAT gateways/zones, CNI agents, node firewalls, and egress IPs**. Always record Pod UID or creation timestamp to avoid confusion when a Deployment replaces a Pod with a similar logical name.

### 10.2. Labels, Namespace Labels, and Workload Owners

~~~bash
kubectl get pod -n orders worker-7f4-example --show-labels
kubectl get pod -n orders worker-7f4-example -o wide
kubectl get namespace orders --show-labels
kubectl describe pod -n orders worker-7f4-example
~~~

`describe pod` may expose annotations, events, images, environment metadata, and sidecar states. Do not copy the entire output into a ticket if it contains hostnames, container args, or sensitive config. Fields to extract:

- Pod namespace/UID/labels, service account.
- Current node, Pod IP/IPs, `hostNetwork`.
- Does the Pod have sidecar proxies, init containers, or mesh annotations?
- Signs of frequent Pod restarts/CrashLoop or unready app: this could be an app issue rather than egress.
- CNI attach/lifecycle error status in Events, if present.

**Important:** `kubectl get pod -o wide` only shows IP/node; it does not prove which gateway/SNAT the Pod traversed.

### 10.3. Standard NetworkPolicy Objects

~~~bash
kubectl get networkpolicy -A
kubectl get networkpolicy -n orders -o wide
kubectl describe networkpolicy -n orders worker-egress
kubectl get networkpolicy -n orders worker-egress -o yaml
~~~

If no policy named `worker-egress` exists, the example is purely illustrative; use the actual policy name. `kubectl describe` reads the policy source from the API, **not the dataplane verdict**. To compute effective egress for a Pod:

1. Identify all NetworkPolicies **in the Pod's namespace**.
2. Read each policy's `podSelector` and compare against actual labels.
3. Select policies that isolate the Pod for `Egress` per `policyTypes`.
4. Take the union of all `egress.to` and `ports` allow rules across policies selecting the Pod.
5. Check destination IP, protocol/port, IP family, and CNI policy engine/extended CRDs.
6. If the destination is an in-cluster Pod, check the **destination's** ingress policy (if ingress-isolated).
7. Verify dataplane enforcement through plugin observability/traces/logs where available.

Do not look at a single default-deny policy and conclude all traffic is blocked; another allow policy may exist. Conversely, seeing one allow `TCP/443` rule is not enough for DNS, NAT/firewall, and the return path.

### 10.4. Inspecting the CNI and Add-Ons Without Guessing from Folder Names

~~~bash
kubectl get daemonsets -A -o wide
kubectl get pods -n kube-system -o wide
kubectl api-resources --api-group=networking.k8s.io
~~~

Components such as Calico, Cilium, Antrea, kube-router, cloud VPC CNI, or a custom policy controller may be present. A cluster can have multiple add-ons; **relying on DaemonSet names alone to determine enforcement implementation and version is insufficient**. Confirm the actual cluster design/CNI mode and plugin configuration via the owner.

Plugin-specific CRDs may reside in different API groups, such as CNI policy/egress gateway resources. Do not assume CRDs are installed. When lacking read permissions, report RBAC limitations rather than requesting cluster-admin or turning on cluster-wide debug logging.

### 10.5. kube-proxy, eBPF, and NetworkPolicy

`kube-proxy` may use iptables/IPVS/nftables, while some CNIs perform Service load balancing/eBPF replacement; **NetworkPolicy enforcement does not have to live in kube-proxy**. If `iptables -L` shows no corresponding rules, do not conclude NetworkPolicy is inactive. Some plugins enforce policy in TC/eBPF, OVS, or another mechanism.

Review the deployed design; do not reset iptables/nftables, kube-proxy, or CNI agents in production just to “retry”.

## 11. Measuring DNS, Routes, and TCP from the Right Pod Without Breaking Context

### 11.1. Use Tools Already Inside the Pod When Authorized

`kubectl exec` **spawns a new process inside the container**, which can impact sensitive workloads. These examples apply only when authorized and when the image already contains the tools:

~~~bash
kubectl exec -n orders worker-7f4-example -- cat /etc/resolv.conf
kubectl exec -n orders worker-7f4-example -- ip -br addr
kubectl exec -n orders worker-7f4-example -- ip -4 route
kubectl exec -n orders worker-7f4-example -- ip -4 route get 203.0.113.20
~~~

If a Pod has multiple containers, specify `-c <container-name>` as appropriate. Although containers in the same Pod normally share a network namespace, they can differ in filesystems, proxy environment variables, DNS runtime libraries, and application logic.

If an image is distroless or lacks a shell, `ip`, `getent`, or `curl`, **do not install packages yourself** or attach a privileged debug container to a production Pod. Use cluster observability, logs/metrics, traffic mirroring, or an approved debug workflow.

### 11.2. DNS in a Pod Differs from DNS on a Node

Example using available tools:

~~~bash
kubectl exec -n orders worker-7f4-example -- getent ahosts payments.partner.example.test
~~~

`getent` reflects the NSS/libc resolver inside the container; a Java/Go/Node application may use DNS caching or different resolver behavior. Read:

- `/etc/resolv.conf`: is `nameserver` the CoreDNS ClusterIP, NodeLocal, or a custom resolver?
- `search` suffixes and `ndots`: can generate multiple DNS queries per FQDN.
- A/AAAA responses and TTL if displayed by the tool; do records change over time?
- Pod `dnsPolicy`: `ClusterFirst`, `Default`, `None`, or `ClusterFirstWithHostNet` per spec; with `hostNetwork`, DNS policy behavior must be checked separately.
- CoreDNS/NodeLocal DNSCache logs and upstream resolvers, if accessible.

A Pod with `dnsPolicy: None` and custom `dnsConfig` may bypass CoreDNS by design; do not assume every Pod uses the `kube-dns` Service.

### 11.3. Rate-Limited TCP/HTTPS Probes

If the tool is installed and the test endpoint is approved:

~~~bash
kubectl exec -n orders worker-7f4-example -- curl -4 -sS --connect-timeout 4 --max-time 12 -o /dev/null -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} total_s=%{time_total}\n' https://payments.partner.example.test/health
~~~

`/health` is an example endpoint; **do not call real partner endpoints** without confirming method, rate limits, auth, and side effects. `-4` selects IPv4; test `-6` separately if the cluster is dual-stack and the target supports it. `http=000` means no valid HTTP response was received, not a server code 000.

`local_ip` is the TCP socket's IP **before SNAT** inside the Pod namespace (or proxy socket context), not the public source IP seen by the partner. `remote_ip` may be the **proxy** IP if curl uses proxy environment variables; verify the proxy path before jumping to DNS and NAT conclusions.

### 11.4. Testing a Specific IP While Preserving FQDN and TLS SNI

If DNS/CNI returned `203.0.113.20`, to test this IP with the right FQDN and normal certificate validation (only when a direct path is allowed):

~~~bash
kubectl exec -n orders worker-7f4-example -- curl --resolve 'payments.partner.example.test:443:203.0.113.20' --connect-timeout 4 --max-time 12 -sS -o /dev/null 'https://payments.partner.example.test/health'
~~~

`--resolve` pins the IP for that host/port within the **test**, while keeping the URL hostname for TLS/HTTP. It bypasses normal DNS IP selection, so a passing test **does not prove DNS works**. If the environment enforces a mandatory HTTP proxy, curl may still go through the proxy per config; do not use `--noproxy` to bypass policy. Record the mode, proxy, and test differences clearly.

### 11.5. Comparing DNS/TCP/TLS/HTTP Errors

| Observation | Investigation branch |
| --- | --- |
| `getent` returns no IP, CoreDNS timeout | DNS egress, NodeLocal DNS, CoreDNS upstream, namespace policy |
| DNS returns the right IP, `curl` connect timeout | Egress policy, CNI/node route/NAT, cloud firewall/partner ACL, return path |
| Fast TCP refused | Destination listener, firewall reject/RST, backend policy, wrong IP/port |
| TCP connects, TLS certificate error | SNI/SAN/trust, mTLS, TLS interception proxy, CA trust inside image |
| TLS succeeds, HTTP 403 | Partner IP allowlist/WAF/auth/business policy, proxy authorization |
| Proxy HTTP 407 | Proxy authentication/config, not necessarily Pod route |
| HTTP 502/504 | Proxy/upstream backend timeout/reset; isolate each TCP segment |
| gRPC DEADLINE_EXCEEDED | gRPC deadline/app/backend/HTTP2/TCP path; requires traces, do not blame NetworkPolicy immediately |

Data from a working Pod and a failing Pod should use the **same FQDN, remote IP, IP family, method, headers, proxy, and time window** to isolate one variable. Different endpoints/CDNs can invalidate the comparison.

## 12. Reading CNI Policy Verdicts and Flow Observability

### 12.1. Policy Allow Does Not Guarantee Packets Reach the Destination

A standard NetworkPolicy `allow TCP/443 to 203.0.113.0/24` may be correct, yet:

- The CNI agent on the node has not programmed the rules.
- A cloud Security Group blocks outbound TCP/443.
- The NAT gateway lacks a route or ran out of SNAT ports.
- The Pod route points the destination across an unsupported VPN.
- The partner blocks the public egress IP.
- Proxy interception causes the real connection to go to port 3128 or another gateway.

Thus, distinguish the **declared API policy** from the **dataplane verdict** and whether packets actually reach the server.

### 12.2. CNI-Aware Logs/Flows

Plugins have their own telemetry: for example, Cilium may offer flow observation/policy verdicts via Hubble or agent diagnostics; Calico may offer dataplane/flow logs/policy traces depending on edition/config; Antrea/OVS has corresponding tracing tools. Tool names, API schemas, and fields change across versions, so **do not run guessed commands** or enable cluster-wide verbose auditing without documentation and authorization.

A useful flow record should answer:

~~~text
time:       2026-12-08T10:21:24+07:00
source:     namespace=orders, podUID=..., podIP=10.244.7.23
dest:       203.0.113.20:443 / TCP
verdict:    FORWARDED / DROPPED / UNKNOWN
policy:     exact policy/rule ID if plugin reports it
node:       node-b
stage:      Pod egress, overlay, node uplink...
identity:   CNI identity / labels if available
~~~

If telemetry shows `DROPPED by policy` for the exact flow and timestamp, that is strong evidence; having only node-wide dropped packet totals cannot attribute every drop to this request.

### 12.3. CNI-Specific FQDN Egress: Names Can Change IPs

An extension allowing FQDNs may rely on DNS response observation/caching to map domain → IPs. Cases where partners use a CDN, short TTLs, multiple A/AAAA records, or apps using DoH can prevent an FQDN policy from seeing DNS queries as expected. Read the plugin-specific FQDN cache/flow verdicts and the app's actual DNS; do not treat a `toFQDNs` line in a CRD as an eternal guarantee that every CDN IP is allowed.

### 12.4. How Policy Affects Reply Traffic

Stateful tracking and established connection return handling depend on the CNI/implementation. Standard NetworkPolicy does not have “allow ephemeral reply ports” syntax like a stateless firewall. A **stateless** cloud subnet NACL (on some providers) may require rules for return ephemeral ports, whereas Security Groups are typically stateful. Read the actual firewall type in use rather than copying a list of TCP ephemeral ports into every NetworkPolicy as if mandatory.

## 13. Linux Node: Routing, Masquerade, Conntrack, and Firewall

### 13.1. Target the Right Node Before Running Commands

Identify the real node from `kubectl get pod -o wide`. On a Linux node with authorized access procedures, **read-only** commands may include:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route
ip -6 route
ip -4 route get 203.0.113.20
ip -s link
ss -tn
~~~

A route lookup on the **node** reflects the host namespace, which differs from the Pod route and may differ if the Pod is redirected to an egress gateway. Do not SSH into every node when only one Pod is failing; prioritize the node hosting the Pod and one control node.

### 13.2. Where Is Masquerade/NAT?

On authorized systems using iptables:

~~~bash
# Read-only; output may be large and should be filtered with proper permissions.
sudo iptables -t nat -S
sudo iptables -S
~~~

If the system uses nftables:

~~~bash
sudo nft list ruleset
~~~

**Limitations:**

- A CNI may program eBPF masquerading/policy, which does not appear as iptables chains.
- kube-proxy may use iptables/IPVS/nftables or be replaced by CNI eBPF.
- Seeing a `MASQUERADE` rule alone does not prove **the exact packet** matched that rule.
- Reading rules can expose internal CIDRs/ACLs; protect the output.
- Never run `iptables -F`, `nft flush ruleset`, or add `ACCEPT all` to test in production.

To prove the source IP, correlate captures at Pod/node uplink, NAT gateway telemetry, and the partner, not just nominal rule listings.

### 13.3. Conntrack/NAT State Exhaustion

Depending on kernel/dataplane and permissions:

~~~bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
sudo conntrack -S
~~~

The `conntrack` utility is not installed on every host; eBPF CNIs or cloud NAT may maintain state outside Linux conntrack. The numbers above are usually **host/netns counters**, not automatically attributable to the failing Pod.

Suspected exhaustion signs:

- `nf_conntrack_count` near `nf_conntrack_max`, with kernel logs showing table full or matching drops.
- TCP connect timeouts spike on a specific node under high concurrency.
- Multiple Pods on that node fail while other nodes are healthy.
- Cloud NAT logs/metrics report SNAT port exhaustion/failed connections even when node conntrack is not full.
- Error rates vary by destination IP:port due to port allocation limits.

**Warning:** Headroom in the node conntrack table does not rule out cloud NAT port exhaustion; healthy cloud NAT does not rule out CNI map capacity limits. Check the exact state location. **Do not run `conntrack -F`** or raise limits across the board as a test: flushing state can drop thousands of active connections.

### 13.4. Node CNI Agent and Dataplane Drift

Inspect the CNI DaemonSet/pod's node placement, version, readiness, restarts, recent deployments, and kernel/rules changes by timestamp. An unready CNI agent can leave network policies/routes unprogrammed or hold stale state, but **do not assert the agent is faulty solely because Pod egress failed**.

Events to correlate:

- CNI restart/upgrade, kube-proxy mode change.
- Node drain/reschedule, cloud subnet/ENI IP exhaustion.
- NAT gateway failover, route update, IP allowlist change.
- Egress gateway assignment change.
- NetworkPolicy label/selector changes.
- DNS/CoreDNS/NodeLocal rollouts.

Do not restart the CNI DaemonSet or kube-proxy **to see if the error goes away** without an operational plan; it can disrupt the whole node or cluster.

## 14. Checking Cloud Routes/NAT/Firewalls and Partner Sides

### 14.1. Cloud Route Tables by Subnet/Zone

When errors occur only for Pods on node B, ask:

- Are nodes A and B in the same subnet/VPC/VNet route table?
- Is the NAT gateway per-zone/subnet or on a different private route table?
- Is the private source IP before NAT within the firewall-allowed range?
- Do subnet/node Security Groups/NSGs or NACLs differ?
- Is there a more specific private endpoint/peering/VPN route overriding default?
- Do the IPv6 default route/egress-only Internet gateway/firewall differ from IPv4?
- Did the CNI egress gateway choose node B/a different gateway after rescheduling?

**Do not run cloud commands that modify routes** during data collection. If lacking cloud access, ask the cloud network owner to cross-check route tables, security controls, and NAT logs by source/node/time.

### 14.2. Stateful vs. Stateless Firewalls and the Return Path

A flow with outbound SYN and inbound SYN-ACK must pass policy in both directions with matching return-path state. Stateful security groups usually permit return traffic for allowed flows automatically; stateless ACLs/NACLs may need explicit return ephemeral ranges. Design and port ranges vary by cloud/OS/NAT.

If a node capture shows SYN leaving with no SYN-ACK seen:

- The cloud firewall/NAT/partner may not be replying.
- SYN-ACK may arrive on a different interface/host or be dropped by asymmetric routing.
- The capture may be on the wrong interface, affected by offload, or missing due to filters/drops.
- A proxy/TLS service may actually be connecting to a different IP.

Do not conclude from a single node capture that an NACL blocked the traffic. Cloud flow logs, partner logs, or multi-point captures are needed.

### 14.3. Partner Source IP Allowlists

A public IP may be stable by design (egress gateway/NAT EIP) yet still have conditions:

- Another node/zone or fallback NAT IP differs.
- The proxy egress path and direct path have different sources.
- TCP vs. UDP, or IPv4 vs. IPv6 have different egress sources.
- Cloud route failover/scale-out changes the public IP.
- One Pod uses a mesh egress gateway while another Pod uses direct SNAT.

An effective cross-check is **partner logs recording source IP and timestamp** combined with internal NAT/gateway logs. If the partner returns HTTP 403 after TLS instead of dropping SYN, investigate allowlist/WAF policy and application authentication separately.

### 14.4. Private Endpoints, NAT64, and IPv6

An FQDN may resolve to a private endpoint/PrivateLink-like address instead of a public IP; flows to it traverse a VPC/peering route and may **bypass the cloud public NAT gateway**. If an IPv6-only Pod calls an IPv4-only destination, a NAT64/DNS64 architecture may exist, but **do not assume** Kubernetes provides NAT64 out of the box. Inspect the specific CNI/cluster IP family, IPv6 routing, and DNS64/translator.

Accordingly, do not use “what is my public IP” to validate private endpoint connectivity: it measures a different path.

## 15. Multi-Point Packet Capture to Locate Drops/SNAT

### 15.1. Measurement Points Along the Path

~~~text
C1  Pod eth0 / app socket
         |
C2  Node host-side CNI / veth / BPF dataplane
         |
C3  Node uplink / ENI / routed underlay
         |
C4  Egress gateway / cloud NAT / enterprise firewall
         |
C5  Partner / destination socket and logs
~~~

Measurement points are meaningful only when recording **the exact Pod UID, Node, source/dest tuple, and timestamp**. eBPF/overlay CNIs or proxies can create multiple distinct flows. With NAT, `10.244.7.23:50012` pre-SNAT can become `198.51.100.72:45019` post-NAT. You need NAT flow logs or correlation by timestamp/translated 5-tuple, rather than searching for the literal Pod IP on the partner side.

### 15.2. Short, Scoped Captures

In a Pod/Node with authorized access and approved tools, **illustrative example only**:

~~~bash
# Do not run without capture approval, and replace with real interface/IP.
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 100 'host 203.0.113.20 and tcp port 443'
~~~

On a node, the outbound interface may be `ens192`/`eth0`/ENI, a veth, or another tunnel; inside a Pod it is usually `eth0`, though CNIs may vary. `-c 100` limits packet count, **not duration**, if there is no traffic; teams need appropriate timeouts/process management. Captures can contain IP topology, plaintext HTTP, TLS SNI/metadata, and sensitive data; restrict access and retention.

### 15.3. Table for Interpreting Captures at the Right Layer

| C1–C5 findings | Can support | Not enough to conclude |
| --- | --- | --- |
| No SYN at C1; app reports DNS error | Resolver/app has not initiated TCP | CNI firewall dropped it |
| SYN seen at C1; C2 reports CNI policy denied | Pod egress policy enforcement | Cloud NAT is faulty |
| SYN seen at C1; packet absent at C3 | Node CNI/forwarding or wrong capture point | CNI agent itself is root cause |
| SNAT Node IP seen at C3; C4 does not receive | Underlay/cloud route/firewall or missing C4 capture | Node SNAT is definitely wrong |
| NAT public IP seen at C4; partner at C5 does not see it | WAN/partner firewall/route or missing logs | Partner policy is definitely blocking |
| SYN seen at C5 but no response | Partner listener/firewall/backlog | Pod NetworkPolicy blocked it |
| C5 sends SYN-ACK; Pod does not receive | Return path, conntrack/NAT/ACL, or incomplete capture | DNS resolver is broken |
| TCP/TLS PASS, HTTP 403 | Auth/WAF/allowlist/identity | Pod lacks a default gateway |
| DNS query to CoreDNS PASS, CoreDNS upstream timeout | CoreDNS upstream egress path | Workload Pod TCP/443 egress is denied |

**Not seeing a packet** requires checking **capture completeness, NIC/interface, filter, clock sync, encapsulation, NAT, sampling, and direction** before claiming the packet was dropped. Wireshark retransmission/expert labels are also heuristics when captures are incomplete.

### 15.4. TLS and HTTP Can Still Fail Even When SYN/ACK Passes

- Wrong TLS SNI/SAN/trust chain, missing CA inside image, expired mTLS credentials.
- Proxy CONNECT authorization, sidecar egress policy, or gateway upstream failure.
- HTTP 403/429/503/504 due to partner rate limiting/authorization/overload.
- gRPC DEADLINE_EXCEEDED, UNAVAILABLE, HTTP/2 flow control/keepalive.
- Backoff/retries may mask the initial error or amplify load.

Concluding “network is fine” just because TCP connect succeeds is too broad; yet once TCP/TLS finishes and HTTP 403 comes from the server, changing routes/SNAT is usually not the first step without IP allowlist evidence.

## 16. Controlled Experiment Matrix

Assume an approved test target `payments.partner.example.test:443`, test IP `203.0.113.20`. Matrix:

| Source/hop | DNS | TCP/443 | HTTPS/health | Source IP at destination | Meaning |
| --- | --- | --- | --- | --- | --- |
| Pod A on Node A | PASS/FAIL | PASS/FAIL | Code/timeout | NAT/gateway/partner log | Healthy/unhealthy baseline |
| Pod B same namespace on Node B | PASS/FAIL | PASS/FAIL | Code/timeout | Compare vs. Node A | Isolate node/subnet |
| Pod other namespace on Node B | PASS/FAIL | PASS/FAIL | Code/timeout | Compare vs. B | Suggests namespace policy/identity |
| Host process on Node B | May differ | PASS/FAIL | Code/timeout | Node/NAT | Not subject to full Pod policy |
| CoreDNS Pod/node → upstream DNS | N/A | TCP/UDP 53 | DNS response | DNS resolver path | Isolate DNS upstream |
| Egress proxy/gateway → partner | Per proxy | PASS/FAIL | Code/timeout | Proxy EIP | Separate the two TCP hops |

**Rule:** Compare the **same FQDN, IP record, IP family, time window, method, proxy, and policy labels** to attribute one variable. A debug Pod in the `default` namespace has different policies from `orders`, so success in a debug Pod is only a control point, not proof that the original workload is not denied.

### 16.1. Variables to Hold Constant or Record Explicitly

- Node/zone/subnet/egress gateway assignment.
- Pod labels, service account, NetworkPolicy selection, and CNI identity.
- DNS IP record, TTL, A/AAAA, CoreDNS/NodeLocal endpoint.
- Proxy/mesh injection, environment variables, HTTP method, SNI.
- TCP vs. UDP, target port, IP family, connection reuse.
- Background load, NAT port usage/conntrack capacity, rollout/time of day.

If you change node, namespace, image/debug tool, and remote IP at the same time, you cannot say the difference came solely from network policy.

## 17. 12-Step Production Egress Investigation Workflow

### Step 1 — Define the Failing Flow

Record cluster/context, namespace, Pod UID, workload, node, source Pod IP, FQDN and **actual IP**, protocol/port, timestamp, symptom, and SLA.

### Step 2 — Separate DNS from the Data Path

Within the authorized context, read resolver configuration, A/AAAA records, and CoreDNS/NodeLocal/upstream logs. If DNS passes while TCP fails, do not modify DNS arbitrarily.

### Step 3 — Verify Pod Spec and Policy Labels

Check labels, namespace, `hostNetwork`, `dnsPolicy`, sidecar/proxy, and recent rollouts. Do not assume a host-network Pod has the same source as a standard CNI Pod.

### Step 4 — Read All Standard NetworkPolicies Selecting the Pod

Compute the union of allowed `Egress`, selectors, and port/protocol. Verify whether the CNI enforces them and whether any CRD-specific policy adds deny or FQDN rules.

### Step 5 — Check Pod Routes and Rate-Limited TCP/HTTPS

`ip route get` inside the Pod if available, `curl`/service logs, separating timeout/refused/TLS/HTTP status. Record the app's local IP and remote IP.

### Step 6 — Compare a Healthy Pod on Another Node and a Same-Node Pod with Different Policy

Keep service/dest/method/time constant. Compare whether the failure is node-only, namespace-only, Pod-label-specific, or cluster-wide.

### Step 7 — Read the Node/CNI Dataplane

Host routes, veth/ENI, CNI status/verdicts, SNAT/masquerade config, conntrack/NAT state. Do not assume iptables contains all rules if eBPF is used.

### Step 8 — Correlate Egress Source IP Across Hops

Pod source → node uplink source → egress gateway/NAT public source → partner-observed source. If flow logs are incomplete, state clearly which hop is unproven.

### Step 9 — Inspect Cloud Subnets/Firewalls/NAT

Routes per zone/subnet, SG/NSG/NACL, NAT pool/port exhaustion, peering/VPN/private endpoints, and asymmetric return paths. Ask the cloud/network owner for logs if permissions are lacking.

### Step 10 — Check Proxy/Mesh and Destination

Note whether the app uses `HTTPS_PROXY`/sidecar/egress gateway; review partner allowlist/TLS/WAF/access logs. An egress proxy may be the real NAT/TLS/HTTP termination point.

### Step 11 — Multi-Point Capture/Trace If Still Unclear

Run brief approved captures from Pod, node, gateway, and partner; correlate TCP SYN/SYN-ACK, NAT tuples, policy verdicts, and timestamps. Check capture drops, clock offsets, and flow transformations.

### Step 12 — Finalize Conclusion, Fix Plan, and Rollback

Separate **observed/hypothesis/not proven**. Change CNI/NetworkPolicy/route/NAT/gateway/DNS rules only via the owner, with canary testing and clear rollback. Re-measure from the **originally failing Pod** under equivalent conditions, not only an easier-to-pass debug Pod.

## 18. “Quick Fixes” That Destroy Evidence

### 18.1. Deleting All NetworkPolicies

Deleting default-deny may let traffic pass, but it also opens broad unintended egress, masks the wrong rule, and violates security requirements. Instead, check the specific selector/verdict and apply a **narrow** approved change for the exact Pod, destination, and port.

### 18.2. Raising Conntrack or Flushing the Table

Raising limits helps only when the bottleneck is proven. `conntrack -F` wipes state and can drop active connections; never run it just because of a TCP timeout. Cloud NAT port exhaustion may have nothing to do with node conntrack max.

### 18.3. Switching a Pod to `hostNetwork: true` to “Test”

HostNetwork changes the network namespace, source IP, DNS policy, and policy enforcement context, often bypassing several Pod networking stages. If a hostNetwork test passes, it only proves a **different path** works—insufficient to prove the fault is CNI or a specific NetworkPolicy. Do not move a production workload to hostNetwork to evade egress deny without authorization.

### 18.4. Opening Egress `0.0.0.0/0:0-65535`

Giving every Pod full Internet egress may hide the root cause while increasing exfiltration risk. If a debug exception is needed, use an endpoint allowlist, TTL/owner, auditing, and rollback approved by the security team. Do not create an `allow all` NetworkPolicy in sensitive namespaces based on generic advice.

### 18.5. Switching to Public DNS

If a tenant relies on split DNS/private endpoints, forcing a Pod or CoreDNS onto a public resolver can route requests to the wrong IP, leak internal names, or fail over a VPN. Verify the actual DNS failure and resolver policy first.

### 18.6. Disabling TLS Verification

`curl -k`/`--insecure` or disabling mTLS does not solve NetworkPolicy/SNAT issues and hides certificate problems. Use the proper FQDN, managed trust store, and handshake logs—never skip verification as a network fix.

## 19. Scenario A — Egress Default-Deny Accidentally Blocks DNS

**Hypothetical context:** namespace `orders` applies `deny-all-egress`. Pod `worker` calls `https://payments.partner.example.test` and reports a name resolution error, even though the team created a policy allowing TCP/443 to the partner.

**Evidence to collect:**

1. Pod labels/namespace confirm both default-deny and allow-TCP/443 select the Pod.
2. `/etc/resolv.conf` points to the real CoreDNS/NodeLocal endpoint.
3. UDP/53 or TCP/53 DNS queries are not allowed under the Pod's effective policy.
4. CNI flow verdicts (if available) explicitly show DNS flows dropped by policy; CoreDNS serves other Pods normally.
5. Testing a TCP connection to a known IP on an authorized endpoint can highlight the difference between DNS failure and TCP path, though bypassing DNS must not be treated as valid production behavior.

**Conditional conclusion:** the egress policy **lacking an appropriate DNS allow** is a strong candidate. Fix with a narrow policy to the actual resolver endpoint on UDP/TCP 53, verified with CNI implementation and owner, without opening full Internet egress.

## 20. Scenario B — Another Policy Makes “deny-all” Not Actually Deny

**Context:** namespace `orders` has a NetworkPolicy named `deny-all-egress` selecting all Pods; an on-call engineer still sees some Pods making outbound TCP/443 calls.

**Primary explanation:** standard NetworkPolicy is an **additive allow-list**. Another policy with a `podSelector` matching the Pod's labels can permit outbound TCP/443. Naming an object “deny-all” does not give it priority overriding other allow rules.

**Actions needed:**

- List **all** NetworkPolicies in the namespace.
- Compute the union of policyTypes/selectors/allows against actual labels.
- Check CNI enforcement and extension policies.
- Match the exact Pod identity and 5-tuple; a `hostNetwork` Pod or proxy may take a different policy path.
- Do not call it a “CNI bypass” when another allow rule validly applies.

**Conclusion:** object names are not semantics. Egress behavior may strictly follow the union; modify policy only after reviewing security requirements and owners.

## 21. Scenario C — API Accepts NetworkPolicy, but CNI Does Not Enforce

**Context:** operations creates an egress-blocking policy; YAML is valid and `kubectl get networkpolicy` shows the object. The workload still calls external endpoints.

**Possibilities to check:**

- The cluster networking plugin does not enforce standard NetworkPolicy or the feature is not enabled.
- The Pod does not match `podSelector`/namespace.
- Another allow policy or CNI extension policy permits it.
- The workload uses `hostNetwork`, a sidecar/proxy, or a different path.
- The actual test connects to a different IP/port from the rule being evaluated.

**Conclusion:** the Kubernetes API storing a policy does not guarantee dataplane enforcement. Verify CNI implementation and flow verdicts; do not blindly change cloud firewalls or assume policy is active just because YAML applied cleanly.

## 22. Scenario D — Zone-Based NAT Gateway Changes Public Source IP

**Context:** partner only allowlists `198.51.100.72`. Pods on node A/zone A call the API successfully; the same Deployment scheduled onto node B/zone B times out. Cloud NAT in zone B uses EIP `198.51.100.73`.

~~~text
Pod A -> Node A -> NAT Gateway A -> 198.51.100.72 -> Partner PASS
Pod B -> Node B -> NAT Gateway B -> 198.51.100.73 -> Partner FAIL
~~~

**Workflow:**

1. Measure the same destination, DNS A/AAAA, and method on both Pods.
2. Compare node/zone/subnet/route tables and gateway associations.
3. Use NAT flow logs/partner logs to prove the public source IP **of the failing request**.
4. Distinguish TCP timeout (dropped at partner firewall) from HTTP 403 (L7 allowlist/WAF).
5. Verify whether the egress design requires one or multiple allowlisted IPs; never add an unowned EIP to the partner list.

**Conclusion:** per-zone/NAT-gateway source IP is a well-founded cause if partner logs confirm it. Do not change Pod IPs/namespace DNS to fix a public allowlist.

## 23. Scenario E — Only One Node Hits Conntrack Exhaustion

**Context:** dozens of Pods on node B experience connect timeouts during traffic spikes; Pods on node A are healthy. Node B has `nf_conntrack_count` near `nf_conntrack_max`, with matching table-full/drop counters in logs.

**Analysis:**

- Correlate metrics within the **same minute as the errors**, not a cumulative counter from another time.
- Check conntrack/kernel dataplane scope and the rate of new flows from Pods.
- Check CNI eBPF conntrack/maps if used by the plugin; do not treat Linux nf_conntrack as the only state table.
- Check whether Node B has disk/CPU/CNI agent/log errors causing similar delays.
- If cloud NAT is shared across multiple nodes, distinguish cloud SNAT exhaustion from node conntrack.

**Conclusion:** state-table pressure on Node B is a strong candidate when count/limit/drops rise together. Do not run `conntrack -F` as a quick fix because it can sever all established flows.

## 24. Scenario F — Cloud NAT Runs Out of SNAT Ports Despite Node Headroom

**Context:** many Pods open thousands of short-lived TCP connections to the same API `203.0.113.20:443`. Node kernel conntrack has headroom, yet cloud NAT telemetry reports source port allocation failures for an egress IP/destination set.

**Indicators:**

- New connection failures rise with concurrency; established connections may keep working.
- NAT gateway logs/metrics show failures or port allocation pressure.
- One specific NAT EIP/zone or one destination IP:port is hit harder.
- App retries without backoff can amplify short-lived connection volume.
- A single `curl` test during off-peak hours may PASS and fail to reproduce.

**Conclusion:** the bottleneck is in **cloud NAT port/state allocation**, not necessarily node NetworkPolicy. Improve connection reuse/keepalive/rate, or adjust SNAT capacity/egress architecture with owner approval and rollback; do not raise node conntrack without evidence of node shortage.

## 25. Scenario G — Stale IPBlock Policy When Partner Moves to Another CDN IP

**Context:** standard NetworkPolicy allows `203.0.113.0/24` on TCP/443. DNS for `payments.partner.example.test` shifts to an IP outside the prefix (e.g., `198.51.100.20`); the app still uses the FQDN and suddenly times out.

**Workflow:**

1. Record the actual A/AAAA/IP used by the app at failure time, TTL, and DNS/CNAME chain.
2. Compare against the CIDR policy and plugin verdict for the new destination.
3. Check whether the path to the new IP has a different NAT/route.
4. If domain-based rules are required, identify CNI extensions supporting FQDNs and cache semantics—do not assume standard NetworkPolicy has `toFQDNs`.
5. Design a CIDR allowlist or egress proxy per partner contract and security team; do not arbitrarily add `0.0.0.0/0`.

**Conclusion:** IP allowlists can become insufficient when backends/CDNs rotate IPs. However, a DNS IP change **does not by itself prove** a policy drop without verdict and path proof.

## 26. Scenario H — Non-Masquerade to Private Network Without Return Route

**Context:** Pod `10.244.7.23` calls internal server `10.40.5.20` over peering; CNI configuration preserves the Pod IP source, but the partner network only has a route back to the Node IP and knows no route to `10.244.0.0/16`.

**Hypothetical observation:**

~~~text
Pod SYN:
  src=10.244.7.23 -> dst=10.40.5.20:443

Partner receives SYN:
  src=10.244.7.23 (source Pod IP preserved)

Partner reply:
  dst=10.244.7.23, missing/incorrect return route
~~~

**Cross-check:** partner capture sees SYN, replies never reach the Pod; route tables/peering firewalls lack a path back to the Pod CIDR. CNI policies may allow everything, yet TCP still times out.

**Conclusion:** this is a **return routing and SNAT design** issue. There are two different architectural options: route the Pod CIDR end-to-end or apply controlled SNAT at egress/gateway. Do not force SNAT on all traffic if auditing/security requires preserving Pod IPs; the decision belongs to the network/cluster owner.

## 27. Scenario I — NodeLocal DNSCache Changes the DNS Destination to Allow

**Context:** NetworkPolicy allows DNS egress to Pods `k8s-app=kube-dns` in `kube-system`. The cluster enables NodeLocal DNSCache, so `/etc/resolv.conf` inside the Pod points to link-local `169.254.20.10` (example), and DNS queries start timing out.

**Investigation:**

- Inspect the actual DNS resolver IP, CoreDNS Service, and NodeLocal DNSCache DaemonSet/listener.
- Check how the CNI policy handles node-local/hostNetwork addresses and at what stage Service DNAT applies.
- Compare an unisolated Pod vs. a policy-selected Pod for the same hostname/time.
- Read NodeLocal DNSCache logs and upstream/health to avoid blaming policy if the agent is unready.
- Design the resolver rule **according to the CNI implementation**, rather than blindly copying a CoreDNS Pod selector rule without testing.

**Conclusion:** DNS traffic may require different policy/routing than assuming “every query goes to a CoreDNS Pod IP”. Do not switch DNS to public resolvers to bypass corporate DNSCache.

## 28. Scenario J — Proxy Returns 407/502 While Direct Path Works

**Context:** the application has `HTTPS_PROXY` pointing to an internal proxy. An authorized test using direct `curl` from the Pod to the partner PASSES, while the app still gets 407 or 502 through the proxy.

**Explanation:**

- Proxy 407 indicates proxy authentication; 502 can mean the proxy failed to connect upstream.
- The app connects TCP to the **proxy IP/port**, not directly to partner `:443`.
- The app Pod's NetworkPolicy may only need to allow the proxy, while the proxy workload needs its own egress to the partner.
- The proxy's public source IP or egress gateway differs from Node NAT; the partner allowlist needs the real source.
- DoH/proxy DNS resolution may occur on the proxy rather than inside the Pod.

**Conclusion:** separate **Pod→proxy** from **proxy→partner**. A passing direct test does not prove the proxy path is healthy; do not bypass corporate proxy policy as a “fix”.

## 29. Scenario K — IPv4 Works Outbound, IPv6 Lacks a Path

**Context:** a dual-stack Pod gets both A and AAAA for the same FQDN; `curl -4` finishes while `curl -6` times out. Some clients fall back, creating tail latency before eventually returning HTTP 200.

**Evidence:**

1. Record the A/AAAA records, actual remote IPv6 address, and cluster Pod `podIPs`.
2. Check IPv6 routes from Pod/node and CNI support.
3. Read IPv6 NetworkPolicy rules/capability, cloud firewall/egress gateway, and v6 return path.
4. Inspect IPv6 NAT64/NAT66/egress-only gateway per actual architecture; **do not assume NAT66 must exist**.
5. If IPv6 TCP PASSES while TLS fails, investigate CA/SNI/IPv6 backend separately.

**Conclusion:** a final HTTP 200 does not prove the IPv6 path is healthy. Do not reflexively disable AAAA/IPv6 cluster-wide before identifying the real DNS, route, or server listener fault.

## 30. Scenario L — Egress Gateway Moves Nodes, Changing Source IP

**Context:** a CNI egress gateway is configured for Pods labeled `app=worker`. After a rollout/gateway failover, part of the requests leave from gateway B with a different public IP from gateway A, while the partner allowlist includes only gateway A.

**Investigation:**

- Verify the egress gateway resource/selector, Pod labels, and destination CIDRs for the CNI version.
- Compare gateway node placement/health and routing/egress IP assignments at the time of error.
- Read CNI flow verdicts, NAT/gateway logs, and partner-observed IPs.
- If a service mesh egress gateway is used instead of a CNI gateway, trace sidecar → gateway → partner by request ID rather than treating it as a single NAT packet.
- Check whether fallback behavior is designed/allowlisted; do not declare failover healthy just because nodes are Ready.

**Conclusion:** gateway routing and allowlists can drift out of sync after failover. Fix config/policy via the owner with canarying and rollback rather than trying to pin Pods to one node to hide the root cause.

## 31. Scenario M — Pod Fails Namespace Policy While hostNetwork Test Passes

**Context:** a non-hostNetwork Pod under egress default-deny cannot reach `203.0.113.20:443`. A debug DaemonSet running `hostNetwork: true` on the same node reaches the target successfully; the responder concludes NetworkPolicy is “unrelated”.

**Analysis:** the hostNetwork test uses the **host TCP/IP network namespace** and Node IP source, and may not be enforced by standard Pod NetworkPolicy like the original workload. It rules out some node/cloud path restrictions for host-originated flows, but does not rule out CNI Pod policy, Pod IP SNAT, or per-identity egress gateway for the workload.

**Conclusion:** hostNetwork PASS is only a comparison on a different data path. Re-test inside an authorized Pod network context and check CNI verdicts; never switch workloads to hostNetwork to bypass egress isolation.

## 32. Scenario N — Pod Reaches ClusterIP Proxy Instead of Connecting Directly to Partner

**Context:** the application calls `proxy.shared.svc.cluster.local:3128`, routed to a proxy Pod in namespace `shared`. The proxy Pod forwards HTTPS to the Internet. Namespace `orders` NetworkPolicy allows TCP/443 to the partner but does not allow TCP/3128 to the proxy; the app fails before any external connection occurs.

**Isolation steps:**

1. App logs/`HTTPS_PROXY` and TCP remote IP confirm the Pod actually calls **ClusterIP proxy:3128**.
2. NetworkPolicy in `orders` must be evaluated for the proxy destination/Pod/port per implementation, not only partner IP/443.
3. If Pod→proxy PASSES while proxy→partner times out, inspect the **proxy Pod's** egress policy/NAT instead of keeping changes in `orders`.
4. Check TLS CONNECT, proxy auth, HTTP 407/502, and the public IP allowlist at the partner.

**Conclusion:** a single business request can span multiple TCP connections and multiple policy layers. You must identify which leg fails.

## 33. Scenario O — Egress Path Differs When Calling a Private Endpoint

**Context:** `storage.partner.example.test` resolves in-cluster to private IP `10.60.3.40` via private link/peering. An operator checks the public NAT IP, sees no flows, and concludes the NAT gateway is broken.

**Analysis:**

- A private destination has a more specific route than default Internet, so it **does not need to go through public NAT**.
- NetworkPolicy `ipBlock`, host/node routes, VPC routes, private endpoint DNS, SG/NACL, and return paths are what to measure.
- Seeing zero public NAT flows can be completely normal.
- If the same hostname resolves publicly against another DNS server, compare resolvers/split DNS and real IPs rather than conflating two paths.

**Conclusion:** egress **outside the cluster** is not synonymous with **public Internet**. Classify private peering/VPN vs. public NAT before diagnosing.

## 34. Symptom-Based Decision Matrix

| Observation on the exact Pod and destination | Priority checks | Cannot yet conclude |
| --- | --- | --- |
| Pod cannot resolve FQDN; policy allows only TCP/443 | DNS egress/NodeLocal/CoreDNS | TCP/443 NAT is definitely broken |
| DNS healthy; CNI flow verdict `DROP policy` | Effective NetworkPolicy/CNI policy | Cloud firewall is the cause |
| No NetworkPolicy object visible, yet egress drops | CNI CRD/global policy, host/cloud firewall, mesh | Cluster has no egress policies at all |
| Policy object exists, yet traffic still PASSES | CNI enforcement, selector/allow union, test context | CNI is definitely broken |
| Node A PASS, Node B FAIL | Node CNI/route, subnet NAT/zone, conntrack | Global CoreDNS failure |
| Node conntrack count near max and drops rise | Node NAT state capacity | Cloud NAT is definitely out of ports |
| Node conntrack has headroom; cloud NAT reports port allocation fail | Cloud gateway SNAT capacity | Need to increase node conntrack |
| Partner allows only EIP A; request uses EIP B | Public SNAT/egress gateway/allowlist | Pod IP is wrong |
| Node capture source=Node IP, Pod capture source=Pod IP | Node masquerade may be active | Packet definitely reached the Internet |
| Partner receives private Pod IP without replying | No-SNAT private route/return path | Must SNAT every address |
| `ipBlock` does not cover new CDN IP | CNI egress policy, dynamic DNS/backend | DNS record is definitely wrong |
| CoreDNS Pod upstream timeout | CoreDNS namespace egress/upstream route | Workload TCP/443 is blocked |
| NodeLocal DNSCache uses link-local resolver | Real DNS policy/endpoint | CoreDNS Pod selector is always sufficient |
| App uses `HTTPS_PROXY` while direct test PASSES | Proxy path/egress gateway/credentials | App Pod route matches direct test |
| HTTP 407 after TCP | Proxy authentication | Pod lacks a default route |
| HTTP 403 from partner after TLS | Partner WAF/allowlist/auth, source IP | CNI blocked TCP SYN |
| IPv4 PASS, IPv6 timeout | AAAA/IPv6 CNI route/ACL/return path | All egress is healthy |
| HostNetwork Pod PASS, normal Pod FAIL | Pod CNI/policy/SNAT context | Node routing is definitely the cause |
| Private endpoint does not enter public NAT | Peering/private route/DNS | NAT gateway is down |
| TCP SYN reaches partner; SYN-ACK does not return to Pod | Partner/firewall/return NAT/conntrack/capture gap | DNS must be fixed immediately |

## 35. Sample Incident Report for Egress, SNAT, and Policy

Hypothetical sample data, not representing a real cluster:

~~~yaml
incident_id: NET-K8S-EGRESS-20261208-010
lesson: "Checking Outbound Paths, SNAT, and Cluster Egress Policies"
status: investigating
time_window:
  start: "2026-12-08T10:21:00+07:00"
  end: "2026-12-08T10:24:00+07:00"
  clock_sync: "unverified between cluster, NAT gateway, and partner"
scope:
  cluster_context: "prod-cluster-example (fictitious name)"
  namespace: orders
  workload: "deployment/worker"
  pod_name: worker-7f4-example
  pod_uid: "record real UID"
  node_name: node-b
  node_zone: "zone-b; verify"
  cni_name_version: "unverified"
  dataplane_mode: "iptables/nftables/eBPF; unverified"
  pod_ip: "10.244.7.23"
  node_private_ip: "10.10.4.12"
destination:
  fqdn: payments.partner.example.test
  dns_a_result: "203.0.113.20; hypothetical"
  dns_aaaa_result: "unverified"
  protocol: TCP
  port: 443
  http_method: "GET read-only; hypothetical"
  tls_sni: payments.partner.example.test
  request_id: "req-810; hypothetical"
egress_path:
  pod_route_source: "10.244.7.23; verify via ip route get"
  cni_egress_verdict: "no flow log yet"
  node_snat_enabled_for_destination: "unverified"
  source_after_node: "10.10.4.12; example if masqueraded"
  nat_gateway: "gateway-b; hypothetical"
  nat_public_source: "198.51.100.73; cross-check logs"
  service_mesh_or_http_proxy: "unverified"
  source_observed_by_partner: "no evidence yet"
policy:
  selected_networkpolicies: "union not yet computed"
  policy_types: "Egress; verify"
  external_destination_cidr_allowed: "unverified"
  dns_udp_tcp_53_allowed: "unverified"
  cni_extended_policy: "unverified"
  host_cloud_firewall_policy: "unverified"
network_state:
  pod_tcp_result: "reported connect timeout; needs reproduction"
  node_route: "unread"
  node_conntrack_state: "unread"
  cloud_nat_port_allocations: "no metrics yet"
  return_path: "unverified"
  tcp_retransmissions: "unmeasured"
controlled_comparison:
  pod_same_workload_node_a: "PASS per hypothetical scenario"
  pod_same_workload_node_b: "TIMEOUT per hypothetical scenario"
  host_network_test: "not run; does not replace Pod context"
observed:
  - "Request on node-b timed out per hypothetical scenario"
hypotheses:
  - "NAT EIP in zone-b is not yet in partner allowlist"
  - "CNI policy or node route/conntrack differs from node-a"
  - "Partner reply lost after SNAT"
not_proven:
  - "Not yet proven whether SYN is blocked at CNI/cloud NAT/partner"
  - "Public source IP of failing request not yet verified"
  - "Not yet proven DNS is the cause"
next_actions:
  - "Read Pod/node/policy with exact context and timestamp"
  - "Collect CNI verdict and cloud NAT metrics/flow logs"
  - "Ask partner to confirm observed source IP and TCP/TLS error"
  - "Run brief multi-point capture only with owner/approval"
changes_made: "Did not delete NetworkPolicy, did not modify NAT/route/DNS"
rollback_prepared: false
owner: "SRE/Kubernetes coordinating with CNI, cloud network, and partner"
security:
  credentials_in_ticket: false
  pcap_and_flow_log_access: "per organization RBAC/retention"
~~~

A real report must include command/tool versions, time offsets, Pod UID/node/labels, actual DNS IP records, timeout/error classes, source IPs across each NAT stage, and policy verdicts; **never post kubeconfigs, service-account tokens, private keys, or raw packet payloads in unauthorized tickets**.

## 36. Exercises and Guided Answers

### Exercise A — DNS Blocked

**Prompt:** A Pod's NetworkPolicy allows only TCP/443 to `203.0.113.0/24`, yet `getent ahosts payments.partner.example.test` times out. What should be checked?

**Answer:** Check the resolver IP inside the Pod, NodeLocal/CoreDNS mode, policy for DNS UDP/TCP 53, and CNI verdicts; allowing TCP/443 does not automatically allow DNS.

### Exercise B — Does Standard NetworkPolicy Have a Hard Deny?

**Prompt:** A namespace has a `deny-all-egress` policy and another policy allowing TCP/443 selecting the same Pod. TCP/443 still PASSES. Is the CNI definitely broken?

**Answer:** No. Standard NetworkPolicy adds allow rules together; policy names do not create priority or hard-deny semantics. Read all policy selectors and CNI enforcement.

### Exercise C — Label Selector

**Prompt:** A policy selects `app=worker`, while the Pod has `app=worker-v2`. Can that policy apply to it?

**Answer:** Not under the illustrated exact-match selector. Always compare actual Pod labels and all other policies in the namespace.

### Exercise D — Selector AND vs. OR

**Prompt:** A `to` item contains both `namespaceSelector` and `podSelector`; when split into two `to` items, how does the scope change?

**Answer:** In the same item it is AND (Pods with matching labels inside selected namespaces); split into two items it is OR, potentially widening allows significantly. A standalone `podSelector` selects Pods in the policy's own namespace.

### Exercise E — DNS Pod vs. NodeLocal DNSCache

**Prompt:** NetworkPolicy allows DNS to CoreDNS Pod selectors, yet the workload's `/etc/resolv.conf` points to `169.254.20.10`. Why does it still fail?

**Answer:** NodeLocal DNSCache has different endpoint/link-local/hostNetwork semantics. Inspect CNI policy handling, NodeLocal listener/upstream, and Pod DNS routing; do not assume a CoreDNS selector suffices.

### Exercise F — Source Pod IP Differs from Partner-Observed IP

**Prompt:** Pod IP is `10.244.7.23`, Node IP is `10.10.4.12`, and partner sees `198.51.100.72`. Is that wrong?

**Answer:** Not necessarily. Node SNAT and cloud NAT/egress gateways can translate the source multiple times. Inspect the NAT chain/logs for the exact request/5-tuple/timestamp.

### Exercise G — NAT Gateway Changes by Zone

**Prompt:** Partner allowlists `198.51.100.72`; Pods in zone B egress via `198.51.100.73` and hit TCP timeout. Priority step?

**Answer:** Verify the partner-observed source/ACL, per-zone cloud NAT routes/EIPs, and request logs; coordinate egress architecture/allowlist updates via the owner rather than changing DNS blindly.

### Exercise H — Node Conntrack vs. Cloud NAT

**Prompt:** Node conntrack count is low, yet cloud NAT reports SNAT allocation failures. Should `nf_conntrack_max` be increased?

**Answer:** Not for that reason alone. The bottleneck may be the NAT gateway port pool; check cloud telemetry, rates, connection reuse, and owners. Node conntrack limits do not fix cloud exhaustion.

### Exercise I — No-SNAT Return Route

**Prompt:** A Pod sends SYN with source `10.244.7.23` to a corporate server; the server receives SYN but has no route back to the Pod CIDR. Is this a Pod policy deny?

**Answer:** No. This is a return routing/no-SNAT design issue. You need end-to-end Pod CIDR routing or managed SNAT, plus verification of return-path firewalls.

### Exercise J — Different Nodes

**Prompt:** Same Deployment/namespace: a Pod on Node A PASSES and Node B FAILS. What should be measured?

**Answer:** Node placement, CNI agent/verdicts, node route/SNAT/conntrack, subnet/zone NAT, firewall/underlay, with the same IP/port/time. Do not claim global DNS is broken.

### Exercise K — NetworkPolicy Object Exists but Is Not Enforced

**Prompt:** `kubectl get netpol` shows a deny-all policy, yet traffic goes outside. Is that enough to call it a CNI bug?

**Answer:** Not yet. Check Pod selectors, allow unions, CNI enforcement support, hostNetwork/proxy paths, and the actual tested IP/port. API existence does not guarantee dataplane enforcement.

### Exercise L — Service Mesh Egress Gateway

**Prompt:** A Pod socket connects to an internal proxy `:3128`, and partner logs show the gateway's public IP. Can you submit the Pod IP for the partner allowlist?

**Answer:** Usually insufficient. The partner sees the egress proxy/gateway's IP after NAT stages. Inspect gateway logs and the actual public source, considering both connections.

### Exercise M — Dynamic CDN IP

**Prompt:** An `ipBlock` policy covers one `/24`, and the partner FQDN's A record changes to an IP outside the prefix. Should `0.0.0.0/0` be opened?

**Answer:** No. Verify the DNS IP/TTL and CNI verdict, and use an owner-maintained allowlist/FQDN extension/egress proxy solution; avoid opening egress to the entire Internet.

### Exercise N — HTTP 403

**Prompt:** TCP/TLS succeed and the partner returns HTTP 403 for the exact request. Can you conclude a Pod route/SNAT fault?

**Answer:** No. Prioritize identity/authorization/WAF/IP allowlist (public source). An egress IP may be missing from the allowlist, but read partner logs first rather than immediately changing routes.

### Exercise O — HostNetwork Debug Passes

**Prompt:** A HostNetwork Pod reaches the Internet (PASS), while a normal Pod fails. Does that rule out NetworkPolicy?

**Answer:** No. HostNetwork differs in source/network namespace and may differ in CNI policy enforcement, proxy/DNS, and SNAT. Test inside a normal Pod context and inspect flow verdicts.

### Exercise P — IPv4 Healthy, IPv6 Timeout

**Prompt:** `curl -4` PASSES, `curl -6` times out, and the dual-stack app eventually gets HTTP 200. Can you report “no IPv6 issue”?

**Answer:** No. Fallback may be hiding the error. Measure AAAA, IPv6 source/route/CNI/firewall/return path, and TLS if TCP succeeds.

### Exercise Q — Private Endpoint Absent from Public NAT Logs

**Prompt:** An FQDN resolves to `10.60.3.40` and traffic traverses private peering; the public NAT dashboard shows no flows. Is NAT broken?

**Answer:** Not necessarily. Private routes typically bypass Internet NAT. Inspect private DNS, VPC routes/peering/ACLs, and the return path.

### Exercise R — IPBlock and Service DNAT

**Prompt:** An egress NetworkPolicy `ipBlock` targets a Service ClusterIP, yet the client still fails. Can you conclude the policy controller is wrong?

**Answer:** Not yet. Service DNAT/Pod endpoints and policy-before/after-NAT semantics vary by CNI; `ipBlock` is primarily intended for external CIDRs. Check flow verdicts and real endpoint IP/ports rather than reasoning from the ClusterIP string.

### Exercise S — Disabling Policies to Test

**Prompt:** An engineer proposes deleting every NetworkPolicy in the payments namespace and retrying. Why is that invalid?

**Answer:** It can open dangerous egress, impact multiple Pods, and destroy the baseline. Prefer reading all policies, CNI verdicts, and authorized canary testing with minimal rules and rollback.

### Exercise T — Packet at Node, Reply Not Seen by Pod

**Prompt:** The node uplink receives SYN-ACK from the Internet for a post-SNAT flow, yet the Pod never sees it. What should be inspected?

**Answer:** Reverse NAT/conntrack/eBPF state, route back to Pod, CNI forwarding/policy, node firewall, capture point, and timestamp. SYN-ACK at the node does not prove the Pod received it; do not touch DNS because the TCP reply already returned to the node.

## End-of-Session Diagnostic Checklist

1. Identified the **exact cluster context, namespace, Pod UID/name, node/zone, CNI version**, and failure timestamp?
2. Recorded **FQDN, A/AAAA, actual remote IP, TCP/UDP port, application method, IP family, and proxy**?
3. Separated DNS failure, TCP timeout/refused, TLS error, HTTP 403/502, and gRPC status at the right layer?
4. Read Pod/namespace labels and **all NetworkPolicies selecting the Pod**, not just a single default-deny?
5. Remembered standard NetworkPolicy has **additive allow rules**, no ordered hard deny, and requires CNI enforcement?
6. Understood **`namespaceSelector` + `podSelector` in the same item is AND, separate items is OR**?
7. Checked DNS to **CoreDNS/NodeLocal DNSCache** as well as CoreDNS upstream egress when needed?
8. Cross-checked Pod source IP/route against **Node source/route**, without treating the two netns as one?
9. Verified node masquerade/CNI eBPF/iptables/nftables and **non-masquerade CIDRs** per the deployment?
10. Identified the **public source IP actually seen by the partner**, after cloud NAT/egress gateway/proxy, without guessing from the Pod IP?
11. Treated node conntrack and **cloud NAT SNAT port allocation** as two distinct state locations?
12. Checked subnet/zone routes, SG/NSG/NACL, egress gateway assignments, and the return path?
13. If using FQDN policies, confirmed it is a **CNI extension**, not a standard NetworkPolicy field?
14. Separated Pod→ClusterIP proxy, proxy→Internet, and direct Pod→Internet into **distinct connections**?
15. Compared **same workload/destination across Node A and Node B** while holding other variables constant?
16. Understood `hostNetwork: true`, debug Pods in another namespace, and direct `curl` **do not represent** the original workload Pod?
17. In dual-stack, tested **IPv4 and IPv6 separately** along with listeners/policies/return paths?
18. When capturing, chosen exact **Pod/Node/NAT/partner points**, recorded NAT 5-tuples, timestamps, drop stats, and verified capture completeness?
19. Avoided deleting policies, flushing conntrack, switching to public DNS, disabling CNI/firewalls, skipping TLS verification, or stress-scaling by guesswork?
20. Included **observed/hypothesis/not proven**, owner, approval, canary, re-verification, and rollback in the report?

## Key Takeaways

**Kubernetes egress is not a single “Pod reaches the Internet” step: it is a chain from DNS → Pod network namespace/CNI → policy → node route/SNAT → cloud NAT/firewall or gateway/proxy → destination and return path.** An allow NetworkPolicy does not guarantee cloud firewall/partner allowance; working Internet from a Node does not prove a Pod is allowed; the partner sees the gateway/public SNAT IP rather than necessarily the Pod or Node IP. Because CNIs can use iptables/nftables, eBPF, or other gateway mechanisms, measure the exact implementation, exact source, and exact timestamp. Only after correlating **Pod labels/policy verdicts, DNS records, IP/port/routes, NAT translations, conntrack/gateway logs, TCP/TLS/HTTP, and partner responses** should you propose an owner-approved change with testing and rollback; never edit configurations by guesswork.
