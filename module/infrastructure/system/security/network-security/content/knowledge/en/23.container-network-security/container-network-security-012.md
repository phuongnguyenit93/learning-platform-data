# Container Traffic Observability: From Network Namespaces to Flow Logs, eBPF, and Anomaly Detection

## 1. Why Is Container Traffic Observability Necessary?

**Container traffic observability (container network observability)** is the ability to collect, correlate, and interpret evidence answering **who is connecting to whom, over which protocol/port, when, with what outcome, and whether the traffic complies with network policy** in containerized environments. Evidence comes from **flow logs**, counters, packet captures, DNS logs, eBPF attachment points, CNIs, ingress/egress gateways, service meshes, applications, and monitoring systems.

Within the **Container Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module, network visibility serves far more than connectivity troubleshooting. It reveals **east–west lateral movement, unauthorized egress paths, cross-namespace misconfigurations, access to metadata or administrative endpoints, NetworkPolicy errors, DNS anomalies, and signs of data exfiltration**. These telemetry layers complement segmentation, firewalls, VPNs, IDS/IPS, WAFs, and DNS protections in a defense-in-depth architecture.

**Challenge:** containers and Pods are ephemeral; an IP belonging to workload A now may be reassigned to workload B minutes later. A request targeting a **Kubernetes Service IP** undergoes NAT to a **Pod IP**; mesh traffic routes through **sidecars or node proxies**; HTTPS stays encrypted across every hop. Consequently, inspecting only source/destination IPs in one packet is rarely **sufficient to establish workload identity or security root cause**.

### Learning Objectives

After this lesson, you will be able to:

1. Trace packet paths across **container network namespaces, `veth` pairs, CNI plugins, Service routing, `kube-proxy`/eBPF, overlays, and node networks**.
2. Pick the right **observation point** for intra-Pod, Pod-to-Pod, Pod-to-Service, ingress, egress, and cross-node traffic.
3. Distinguish **flow metadata, metrics, packet captures, DNS telemetry, L7 telemetry, distributed traces, and Kubernetes audit logs**.
4. Correlate traffic accurately with **Pod UID, namespace, workload owner, service account, node, network identity, and timestamp**.
5. Understand strengths, blind spots, and overhead across **`tcpdump`, `conntrack`, CNI flow logs, eBPF, and service mesh telemetry**.
6. Architect observability pipelines incorporating **sensitive data minimization, sampling, retention, RBAC, and collector health**.
7. Author detection use cases, run safe lab exercises, and handle incidents grounded in verifiable evidence rather than guesswork.

## 2. Container Networking Foundations: Who Is Actually Communicating?

### 2.1. Network Namespaces

On Linux, a **network namespace** isolates interfaces, IP addresses, routing tables, sockets, and certain firewall/conntrack tables. A container runtime typically creates a dedicated network namespace or attaches processes to an existing one.

In Kubernetes, ordinary containers within **the same Pod** normally **share one Pod network namespace**: sharing one Pod IP, loopback interface, and port space. They **do not receive separate per-container IPs** under standard Pod networking. Consequently:

- Connections from container A to container B **in the same Pod** over loopback stay inside the Pod namespace without crossing the node `veth`.
- Flow logs captured on the host `veth` **miss intra-Pod loopback traffic**.
- In multi-container Pods (app + sidecar), **Pod IP alone cannot distinguish which container opened a socket**; process/socket-level telemetry or app logs are needed.

**Exceptions:** `hostNetwork`, specialized plugins, multiple interfaces via Multus, or alternative runtimes change datapaths and labeling. Never assume every workload uses one interface on one identical path.

### 2.2. `veth`, Bridges, and CNI

In many Linux container setups, a **virtual Ethernet (`veth`) pair** links the Pod's network namespace to host networking. One end lives inside the Pod; the other sits on the node, where the CNI configures bridges, routing, tunnels, eBPF datapaths, policies, or IPAM.

~~~mermaid
flowchart LR
    subgraph POD["Pod network namespace"]
      APP["Application socket"]
      ETH["eth0 / Pod IP"]
      APP --> ETH
    end
    ETH --> VETH["veth endpoint"]
    VETH --> HOST["Node datapath<br/>bridge / routing / eBPF"]
    HOST --> NIC["Node NIC / underlay"]
    NIC --> OTHER["Other node / network"]
    HOST -. "Flow/policy observation" .-> COL["Telemetry collector"]
~~~

This depicts **one common model**, not a guarantee that your CNI uses a plain Linux bridge or standard host `veth`. Clusters also use natively routed datapaths, eBPF hooks, overlays, or hardware offloads; hook placement determines whether telemetry captures **pre- or post-NAT addresses and inner vs. outer encapsulated packets**.

### 2.3. Pod IP, Service IP, and Endpoints

| Concept | Meaning | Key Investigation Caveat |
| --- | --- | --- |
| **Pod IP** | Address assigned to a Pod inside cluster networking | Rotates on Pod replacement and gets reused |
| **Container** | Process/app running in a Pod | Shares Pod IP with sibling containers in the same Pod |
| **Service `ClusterIP`** | Logical virtual address backed by endpoints | Translated to Pod IPs; not a real server itself |
| **`EndpointSlice`** | Live endpoint records backing a Service | Vital for determining ready targets at an exact timestamp |
| **Node IP** | Underlying host/node address | Appears in logs due to SNAT or tunnel encapsulation |
| **External / NAT egress IP** | IP visible outside the cluster/cloud | Shared across many Pods or tenants |
| **ServiceAccount** | Kubernetes API identity governed by RBAC | Not automatically identical to network or end-user identity |
| **Workload owner** | Deployment/StatefulSet/DaemonSet/Job owner chain | Better long-term baseline key than ephemeral Pod names |

**Service name differs from container name, Pod UID, and source IP.** An HTTP request to a frontend Service hits varying backend Pods via load balancing, and mesh proxies add intermediate hops. Always clarify **at which layer a log was recorded**.

### 2.4. Traffic Paths Worth Distinguishing

| Flow Type | Conceptual Path | Recommended Observation Points |
| --- | --- | --- |
| **Intra-Pod** | Container A → loopback → Container B | Process/socket/app telemetry; in-Pod loopback capture |
| **Same-node, cross-Pod** | Pod A → node dataplane → Pod B | `veth`/`tc`/eBPF/CNI flow logs |
| **Cross-node** | Pod A → Node A → underlay/overlay → Node B → Pod B | CNI, node underlay, tunnels, `veth` |
| **Pod → `ClusterIP` Service** | Pod → Service VIP → selected backend Pod | Service translation, `conntrack`, CNI/service-map telemetry |
| **Internet → Ingress → Pod** | Edge/LB → ingress controller → service/Pod | Edge/WAF/LB logs, ingress L7, CNI, app |
| **Pod → Internet** | Pod → node/egress gateway/NAT → Internet | CNI egress flow, node/egress NAT, DNS, firewall |
| **Service mesh** | App → proxy/ambient component → proxy → app | Proxy access logs/traces + CNI/underlay |
| **`hostNetwork` Pod** | Pod process using host networking | Host/process telemetry, node firewall, socket owner |

Never model the entire cluster around **one single traffic pattern**. Service meshes, `hostNetwork`, Direct Server Return, `externalTrafficPolicy`, and egress NAT shift which observation hooks see packets.

## 3. Service Routing, `kube-proxy`, and NAT

### 3.1. Why Destinations in Flow Logs Differ from Service Names

Suppose a client calls a `ClusterIP` Service:

~~~text
Logical request:
  namespace: shop
  service: catalog
  clusterIP: 10.96.0.25:8080

Selected endpoint:
  pod UID: catalog-pod-uid-7
  podIP: 10.244.2.17:8080

Flow observed pre-DNAT:
  10.244.1.10:52144 -> 10.96.0.25:8080

Flow observed post-DNAT:
  10.244.1.10:52144 -> 10.244.2.17:8080
~~~

**These addresses are internal illustrative topology examples**, not mandatory Kubernetes CIDRs. Cluster A may use `10.96.x` while cluster B does not—read real cluster Pod/Service CIDRs rather than assuming values from examples.

Kubernetes forwards Services via **`iptables`, IPVS, or eBPF** depending on CNI/proxy mode and version. Endpoint selection, session affinity, and NAT mean:

- Pre-DNAT hooks observe the **Service VIP**.
- Post-DNAT hooks observe the **Pod endpoint IP**.
- Some paths apply SNAT, rewriting source IPs to node or egress gateway IPs.
- `conntrack` tracks flow translations with TTLs and resets if nodes reboot.

### 3.2. Essential Fields When NAT Is Present

Where telemetry supports it, preserve both the **original tuple** and **translated tuple** with timestamps:

~~~text
Observed at: node-a / hook-pre-DNAT
Original:
  src=10.244.1.10:52144
  dst=10.96.0.25:8080
  protocol=TCP
Translated destination:
  dst=10.244.2.17:8080
Context:
  service=shop/catalog
  src_pod_uid=...
  dst_pod_uid=...
  time=...
~~~

Not every CNI flow record includes all fields; the **absence of translated tuples** never proves absence of NAT. Confirm exact sensor capabilities and hook ordering.

### 3.3. Overlay vs. Underlay

CNIs often encapsulate Pod packets inside **VXLAN or Geneve overlays** between nodes. Observing at the **underlay node NIC** may show only:

~~~text
Outer traffic:
  node-a-IP:UDP → node-b-IP:tunnel-port

Inner traffic:
  pod-a-IP:TCP → pod-b-IP:service-port
~~~

If underlay captures **fail to decapsulate** or sensors log only the outer 5-tuple, distinct Pod connections collapse into one node-to-node tunnel flow. Depending on CNI, traffic uses native routing, encapsulation, encrypted tunnels, or direct routing—never assume VXLAN or exposed inner headers by default.

### 3.4. Connection Tracking and Return Traffic

**`conntrack`** lets the OS/firewall track flow state, NAT bindings, and return packets. Use `conntrack` state to verify:

- Did the SYN/handshake reach the node and get forwarded?
- Which NAT translation applied?
- Was the flow tracked as established or classified as `NEW`?
- Is `conntrack` table utilization high enough to cause drops?

**A `conntrack` entry never authenticates a user or container.** Entries hold network tuples/state that expire or get reused quickly after flows close. Build timelines from historical snapshots/logs rather than querying live `conntrack` hours later.

## 4. Six Distinct Types of Telemetry

Container observability does not require storing **every packet**. Sources vary sharply in depth, cost, and sensitivity:

| Telemetry Type | Example Fields | Answers Best | Limitations |
| --- | --- | --- | --- |
| **L3/L4 flow logs** | Src/dst IP, ports, protocol, bytes, verdict, time | Who called whom? Did policy drop it? | Blind to HTTPS payloads and end users |
| **Interface / socket metrics** | Packets, drops, retransmits, socket states, RTT | Where is congestion/loss/timeout? | Hard to tie to single business requests |
| **Packet capture (PCAP)** | Full headers and packet bytes | Protocol debugging, handshakes, plaintext DNS | Storage-heavy, sensitive, blind inside TLS |
| **DNS telemetry** | QNAME, RCODE, resolver, answers, latency | Which names were queried? DNS errors? | DoH/DoT, caches, alternate resolvers hide traffic |
| **L7 access logs / traces** | HTTP/gRPC method, route, status, duration, trace ID | Which endpoint errored? Latency & service map | Requires proxy/TLS termination or app instrumentation |
| **Kubernetes control-plane audit/events** | Pod scheduling, identities, policy updates, rollouts | What changed/deployed around the flow? | Omits data-plane packets |

**No single dashboard replaces every layer.** Flow logs show TCP allowed while missing HTTP 403; access logs show HTTP 500 without seeing earlier node packet loss; Kubernetes audit shows a NetworkPolicy edit without showing which packets it dropped.

### 4.1. Flow Logs Are Not Packet Captures

Flow logs typically **aggregate** multiple packets into periodic or connection-end summaries. Some entries record **policy verdicts** rather than exact payload bytes, with schemas varying by agent.

**Never infer** "`FORWARDED` flow logged" = "HTTP transaction succeeded." Networking can pass TCP while TLS handshakes, API authorization, or backend DB calls fail.

### 4.2. Packet Captures Are Deep Yet Constrained

PCAPs illuminate TCP SYN/ACK/RST sequences, plaintext UDP DNS, and VXLAN headers, yet face limits:

- HTTPS/mTLS, IPsec, and encrypted overlays conceal payloads.
- Capturing on the wrong NIC shows only outer encapsulated headers.
- `snaplen`, capture filters, ring buffers, and drops truncate packets.
- NIC offloads (GRO/GSO/TSO) distort captured packet sizes vs. the physical wire.
- Intra-Pod loopback packets never cross host `veth` interfaces.
- PCAPs capture secrets, cookies, tokens, and PII; gather strictly under explicit scope and approval.

### 4.3. Logs vs. Traces vs. Metrics

- **Metric:** time-aggregated measurements (flow counts, drop rates, RTT percentiles).
- **Log:** discrete contextual records of events, flows, or requests.
- **Trace:** linked spans tracking one transaction across services, often sampled.

Distributed traces excel at mapping **`checkout → payment → inventory`**, yet omit un-instrumented connections and raw TCP behavior. Conversely, PCAPs cannot stitch business transactions without L7 correlation IDs.

## 5. Choosing Observation Points and Understanding Their Blind Spots

~~~mermaid
flowchart TB
    INTERNET["External client"] --> EDGE["CDN / LB / Ingress"]
    EDGE --> P1["Pod frontend"]
    P1 --> SVC["Service VIP / routing"]
    SVC --> P2["Pod backend"]
    P2 --> EGRESS["Egress gateway / node NAT"]
    EGRESS --> EXT["External service"]
    EDGE -. "L7 access + WAF" .-> OBS["Observability pipeline"]
    P1 -. "Process / app / mesh" .-> OBS
    SVC -. "CNI/eBPF service translation" .-> OBS
    P2 -. "Flow/policy telemetry" .-> OBS
    EGRESS -. "Firewall/NAT logs" .-> OBS
~~~

### 5.1. Observing at Ingress

**Ingress controllers, API gateways, reverse proxies, and cloud LBs** capture HTTP host, path, status, TLS negotiation, WAF actions, and latency whenever handling L7 traffic. However, they see only **ingress-routed traffic**, missing Pod-to-Pod east–west calls and direct Pod Internet egress.

### 5.2. Observing at `veth` / `tc` / eBPF

In Linux datapaths, **traffic control (`tc`)** or eBPF hooks inspect and enforce at interface ingress/egress points. When the CNI maps flows to network identities, records include **namespace, Pod labels, and policy verdicts**.

Do not assume **every eBPF program decrypts TLS or reads HTTP URLs**. Visibility depends entirely on hook type (socket, `tc`, XDP, cgroup, kprobe/tracepoint), kernel support, and software instrumentation.

### 5.3. Observing at Node NICs

Node NICs and cloud VPC flow logs capture traffic **between nodes, to the Internet, and to cloud APIs**, yet Pod IPs are often NATted or hidden inside overlay tunnels. Node-to-node flows cannot replace **Pod-identity-aware CNI logs** during namespace investigations.

### 5.4. Observing at Sidecars or Service Meshes

Sidecars and mesh proxies log **mTLS identities, service destinations, HTTP routes, status codes, and latency** depending on mesh configuration—vital for **east–west service telemetry**.

Blind spots: traffic **bypassing mesh proxies**, unsupported UDP/protocols, intra-Pod loopback, exempted ports, and sampled telemetry. Mesh access logs never replace CNI flow logs or NetworkPolicies.

### 5.5. Observing at Egress Gateways / NAT

Egress points record external destinations, DNS/CONNECT proxy metadata, and NAT bindings. When dozens of workloads share one public egress IP, **external source IPs cannot identify the originating Pod**. Correlate **Pod/service identity → gateway flow → external destination** with synchronized timestamps.

### 5.6. Hook Selection Matrix

**Start with the operational question**, not by turning on every sensor blindly:

| Question | Primary Source | Supporting Sources |
| --- | --- | --- |
| Which Pod was blocked by NetworkPolicy? | CNI policy verdict logs | Kubernetes policies, targeted PCAP |
| Did HTTP 503 happen at ingress or backend? | Ingress/mesh + app logs | Distributed traces, endpoint health |
| Why can't Pod A call Pod B? | CNI flows, DNS, endpoints | `conntrack`, TCP handshake capture |
| Which workload called the Internet? | CNI egress + NAT gateway logs | DNS logs, temporal identity mapping |
| Is a Pod scanning internal ports? | Flows aggregated by src/dst/port/time | IDS/IPS, runtime endpoint alerts |
| Why is inter-node traffic spiking? | Node NIC metrics + CNI flows | Overlay capture, app telemetry |
| Who edited a NetworkPolicy? | Kubernetes audit + GitOps/IaC | CNI policy revision/verdict |

## 6. Binding Network Flows to Container and Workload Identities

### 6.1. Why Pod IPs and Pod Names Are Ephemeral Keys

Kubernetes appends random hashes or ordinals to Pod names. During rollouts, Job completions, or node failures, old Pods vanish and new Pods inherit **previously used IPs**. Querying live cluster state today for IP **`10.244.2.17`** to attribute yesterday's flow produces false conclusions.

**Preferred correlation keys:**

- **Pod UID:** uniquely identifies one Pod instance across its exact lifetime.
- **Namespace and cluster UID/name:** prevents collisions across multi-cluster estates.
- **Workload owner:** Deployment, StatefulSet, DaemonSet, Job/CronJob for durable service baselines.
- **ServiceAccount:** Kubernetes API identity (complementary, not inherently identical to mTLS peer identity).
- **CNI network/security identity:** derived from labels/selectors per plugin semantics.
- **Node UID/name and container ID:** pinpoints host placement and process context.
- **Valid time window:** mandatory when joining IPs, labels, node assignments, policy revisions, and NAT maps.

### 6.2. Pod IP Reuse Example

~~~text
09:00–09:20 UTC:
  cluster=lab-east
  namespace=shop
  pod=checkout-7cbd-abc
  pod_uid=uid-111
  pod_ip=10.244.2.17

09:20:
  Pod uid-111 deleted.

10:30–11:10 UTC:
  namespace=monitoring
  pod=collector-52f-xyz
  pod_uid=uid-222
  pod_ip=10.244.2.17  (IP reused)

Flow at 09:10 to 10.244.2.17:
  Must correlate to uid-111, NEVER current live mapping uid-222.
~~~

Names, UIDs, and IPs here are wholly synthetic. **Never infer a fixed 70-minute reuse delay in CNIs**; this illustrates why historical IP-to-UID mapping is mandatory.

### 6.3. Recommended Normalized Flow Record

~~~json
{
  "event_time_utc": "2026-11-28T09:10:00Z",
  "observed_at": "node-b/tc-ingress",
  "cluster_id": "lab-east",
  "node_id": "node-b",
  "source": {
    "pod_uid": "uid-source-01",
    "namespace": "shop",
    "workload": "checkout",
    "service_account": "checkout-sa",
    "ip": "10.244.1.10"
  },
  "destination": {
    "pod_uid": "uid-111",
    "namespace": "shop",
    "workload": "catalog",
    "ip": "10.244.2.17",
    "port": 8080
  },
  "protocol": "TCP",
  "policy_verdict": "FORWARDED",
  "bytes_observed": 1840,
  "policy_revision": "lab-policy-rev-17",
  "sensor_version": "lab-cni-v1"
}
~~~

This is **not a specific CNI's native schema**; it illustrates desired enriched fields. **`FORWARDED`** merely means the sensor allowed the packet—not that the business request succeeded. Whenever Pod UID is missing, record **`unknown`** and join historically rather than inventing speculative UIDs.

### 6.4. Temporal Enrichment Pipeline

~~~mermaid
flowchart LR
    FLOW["Flow event<br/>5-tuple, time, node, verdict"] --> JOIN["Temporal join"]
    K8S["Pod/EndpointSlice events<br/>UID, IP, labels, owner"] --> JOIN
    NET["CNI/service/NAT records<br/>before/after translation"] --> JOIN
    JOIN --> NORMAL["Normalized event<br/>cluster + workload identity"]
    NORMAL --> SIEM["Search / SIEM / NDR"]
    NORMAL --> GRAPH["Service dependency graph"]
    NORMAL --> DETECT["Detection rules"]
~~~

Reliable enrichment must account for:

1. **Event time** vs. **log ingest time**.
2. Watch stream delays or collector restart gaps.
3. Dynamic label updates shifting CNI identity buckets.
4. Service VIPs and NAT altering tuples across hooks.
5. Node reboots, container restarts, and Pod evictions losing transient tables.
6. Multi-homed Pods carrying multiple IPs/interfaces (IPv4, IPv6, Multus).

**Never query live Kubernetes state during incident triage to backfill historical mappings.** Preserve Pod/EndpointSlice lifecycle streams in real time.

### 6.5. Labels Are Useful Metadata, Not Cryptographic Identity

Kubernetes labels group flows effectively by **team, app, environment, and tier**. However, labels can be changed by users permitted to patch workloads, and not all labels are platform-controlled.

Never treat **`app=payments`** as cryptographic proof of caller identity. Where strong identity matters, rely on **workload identity, mTLS/SPIFFE, or verified tokens** plus app authorization; use labels alongside governed ownership.

## 7. Observing NetworkPolicy: Intended Policy vs. Live Enforcement

### 7.1. What Does Kubernetes NetworkPolicy Control?

**Kubernetes NetworkPolicy** defines ingress/egress allow rules via **Pod selectors**, namespace selectors, peers, and ports. Enforcement rests entirely on the **CNI plugin**. Standard NetworkPolicy covers **L3/L4** concepts; L7 filtering, explicit deny rules, and FQDN controls are **CNI-specific extensions**, not portable Kubernetes defaults.

In a standard Pod-to-Pod flow, verify **destination ingress policy** and **source egress policy** wherever Pods are isolated. Allow rules combine **additively**—creating an empty policy never revokes allow rules granted elsewhere. Always verify plugin and API semantics.

### 7.2. Default Deny and Drop Visibility

Example **default-deny ingress** policy for Pods in namespace **`shop-lab`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This learning example must **not be applied blindly to production**. It ingress-isolates all Pods in `shop-lab` under standard NetworkPolicy semantics—it is **not default-deny egress** and not a host firewall for node traffic. Confirm CNI support and test live behavior.

**Flow triage pitfall:** dropped connections may stem from **NetworkPolicy, cloud security groups, node firewalls, missing routes, broken DNS, or dead listeners**. Never tag a timeout as a "policy drop" unless telemetry yields a verified policy verdict.

### 7.3. Selectors and Cross-Namespace Rules

Suppose only Pods labeled **`role=frontend`** in **`web-lab`** may reach TCP/8080 on **`app=catalog`** Pods in **`shop-lab`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-to-catalog
  namespace: shop-lab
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
              kubernetes.io/metadata.name: web-lab
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Putting **`namespaceSelector` and `podSelector` in the same `from` element** applies **AND** logic. Separating them into two list items switches to **OR**, granting far broader access. One YAML indentation slip changes security posture dramatically.

This manifest governs only `catalog` **ingress**; end-to-end enforcement also demands **source egress policies**, DNS rules, `kube-system` dependencies, alternate entry checks, and app authorization.

### 7.4. Policy Verdict vs. Network Outcome

| Sensor Event | Safely Inferred | Never Infer Automatically |
| --- | --- | --- |
| **Policy `DROPPED`** | Enforcement hook denied packet per rule/verdict | Malicious user or confirmed data theft |
| **Policy `FORWARDED`** | Packet passed that specific enforcement hook | App returned HTTP 200 or caller is authorized |
| **TCP `RST`** | Endpoint or middlebox sent reset | Guaranteed firewall block |
| **TCP retransmissions** | Packets went unacknowledged in time | Guaranteed CNI failure |
| **DNS `NXDOMAIN`** | Resolver reported nonexistent name | Guaranteed DNS tunneling |
| **HTTP 403** | L7 server/proxy rejected per policy | Guaranteed NetworkPolicy drop |
| **gRPC `UNAVAILABLE`** | L7 call failed on availability | Guaranteed Pod packet drop |

Enrich verdicts with **policy name/UID/revision, direction, endpoint identities, node, timestamp**, and **evidence confidence** where supported.

### 7.5. CNI-Specific Policy and Flow Logs

CNIs such as **Cilium, Calico**, and cloud-native plugins enforce policies and emit telemetry differently depending on edition, mode, CRDs, kernel version, and node agents:

- **Cilium / Hubble** emits eBPF datapath flows with identities and policy verdicts; L7 visibility depends on proxy/policy config and feature support.
- **Calico** provides flow/policy logs in supported editions/components/configs; do not assume every Calico install enables full flow logging out of the box.
- **Cloud VPC flow logs** sit at cloud NIC/subnet layers, differing from CNI logs in Pod mapping and pre-/post-NAT visibility.
- **Service mesh telemetry** covers mesh-routed proxy traffic, never replacing CNI policy verdicts.

**Pick telemetry sources based on what needs proving**, not product buzzwords. Verify version docs and collection permissions before enabling cluster-wide logging.

## 8. Observing via eBPF and Kernel Attachment Points

### 8.1. What Does eBPF Enable?

**eBPF (extended Berkeley Packet Filter)** runs kernel-verified programs on targeted hooks. Observability tools leverage eBPF to collect **network events, socket metadata, drops, DNS flows, and policy verdicts** enriched with process, cgroup, and Pod context.

**"eBPF" is not one uniform tool.** Two eBPF tools can behave very differently: one attaches at socket/cgroup hooks, another at `tc`/XDP, and another on kprobes or tracepoints.

### 8.2. Common Kernel Hooks

| Hook / Point | Typical Visibility | Blind Spots / Caveats |
| --- | --- | --- |
| **XDP** (early driver RX path) | Packet headers, early drops, L3/L4 | Runs before stack context; lacks native Pod ID or TLS plaintext |
| **`tc` ingress / egress** | Packet headers, interface, policy/routing state | Ordering relative to NAT/overlay varies by datapath |
| **cgroup socket hooks** | `connect`/`bind`/`sendmsg` by process/cgroup | Does not mirror every wire packet |
| **tracepoints / kprobes** | Kernel events, drop reasons, socket/`conntrack` hooks | Kernel version dependencies and CPU overhead |
| **Userspace proxy instrumentation** | HTTP/gRPC methods, routes, statuses, mTLS identities | Sees only proxied traffic; often sampled |

### 8.3. Can eBPF Read HTTPS?

Kernel network hooks normally see **TLS ciphertext**, not plaintext HTTP URLs or JSON bodies. Certain L7 observability approaches hook userspace TLS libraries or proxies **before encryption / after decryption** within strict permissions and runtime support, yet this is never automatic across every eBPF agent.

When designing telemetry:

- Never claim "eBPF inspects all HTTPS payloads" without verifying exact TLS instrumentation.
- Separate **TLS handshake/connection metadata** from **decrypted HTTP contents**.
- Map precisely where TLS terminates or is hooked.
- Enforce privacy, data minimization, and instrumentation access governance.

### 8.4. Event Drops and Overhead

eBPF exporters move data via kernel ring/perf buffers to userspace agents. Under load, expect:

- Ring/perf buffer overflows dropping events.
- Intentional sampling skipping a fraction of flows.
- Node/collector CPU and memory overhead.
- High cardinality across Pods, IPs, ports, and labels.
- Missing features on older kernels or agent builds.
- Collector disconnects dropping shipments to log backends.

**Zero events never proves zero traffic.** Monitor **sensor health, buffer drops, agent restarts, and pipeline delivery lag**.

## 9. DNS Telemetry and Egress Visibility

### 9.1. What Do DNS Signals Show?

DNS query/response logs reveal queried domains, RCODEs (NXDOMAIN/SERVFAIL), answers, frequencies, and lookup latency. They help:

- Spot apps hitting unapproved resolvers or misconfigured DNS.
- Track egress to unfamiliar or out-of-policy domains.
- Correlate outbound IP connections with prior hostname lookups.
- Flag potential DNS exfiltration/tunneling for **investigation** without convicting on one odd domain string alone.

### 9.2. CoreDNS, NodeLocal DNSCache, and App Caches

Kubernetes DNS commonly uses **CoreDNS** (or equivalent), optionally accelerated by **NodeLocal DNSCache**. Apps also cache results, hardcode IPs, connect directly by IP, or query external resolvers. Therefore:

- One CoreDNS query does not map 1:1 to one HTTP call.
- A new TCP socket may reuse cached DNS without emitting a query.
- Un-enriched node/cache logs may hide which Pod triggered a lookup.
- Responses contain multiple A/AAAA records with varying TTLs.
- CDNs and dynamic IPs rotate frequently; never treat a resolved IP as a permanent workload identity.

### 9.3. DoH/DoT, Encrypted DNS, and Missing Queries

If a workload uses **DNS over HTTPS (DoH)**, **DNS over TLS (DoT)**, an embedded resolver, or a sidecar DNS proxy, CoreDNS query logs stay **completely blind**. Hardcoded direct IPs likewise emit zero DNS events.

Never assert "zero DNS logs means zero Internet egress." Correlate **egress flow/NAT logs, runtime config, and DNS controls**.

### 9.4. Egress via NAT / Gateways

An egress gateway may record:

~~~text
Observed at cluster egress:
  source private: 10.244.2.17:52144
  translated source: gateway-public-IP:60018
  destination: external-IP:443
  protocol: TCP
  time: 09:10 UTC
~~~

NAT gateway records show addresses/ports at the edge; attributing to one Pod requires **time-bound Pod UID mappings**, 5-tuple/port NAT bindings, and intermediate proxy hops.

### 9.5. DNS Allowlists and FQDN-Based Egress Policies

CNIs/proxies offering FQDN egress rules require verifying:

- Are IP connections strictly constrained to trusted DNS answers?
- How do caches, TTLs, changing records, and multi-IP answers behave?
- Are IPv6 lookups and direct-IP traffic covered?
- Can workloads query unauthorized resolvers?
- Do `hostNetwork` or privileged Pods bypass FQDN proxies?

**An FQDN allowlist never authenticates servers.** HTTPS still needs TLS certificate/hostname verification, and APIs still require authorization.

## 10. Service Mesh, Sidecars, and Ambient Networking

### 10.1. How Meshes Alter Observation Paths

Service meshes inject **sidecar proxies**, **node-level ambient proxies**, or similar components for mTLS, routing, retries, policy, and telemetry. Traffic shifts from direct Pod-to-Pod paths to:

~~~mermaid
sequenceDiagram
    participant A as App in Pod A
    participant PA as Source mesh proxy
    participant PB as Destination mesh proxy
    participant B as App in Pod B
    A->>PA: Service request
    Note over PA: Logs identity, route, timing if configured
    PA->>PB: mTLS channel / mesh datapath
    Note over PB: Verifies peer and enforces policy
    PB->>B: Local forward
    B-->>PB: Response
    PB-->>PA: Response via mesh
    PA-->>A: Deliver response
~~~

This shows a **logical proxy-to-proxy flow**; ambient meshes, L7 waypoints, and proxy modes implement hops differently. Never assume every mesh hop emits L7 access logs or intercepts 100% of traffic.

### 10.2. Workload Network Identity vs. End-User App Identity

**mTLS workload identity** binds to service accounts, namespaces, SPIFFE IDs, or certificates. When chains/policies pass verification, mTLS proves **service-to-service peer identity**—not that the end user inside the HTTP request is authorized.

For an API receiving traffic from a frontend:

- The mesh knows the **frontend workload identity**.
- The API verifies **end-user identity** via JWT/session.
- The CNI logs **Pod IP / network security identity**.
- Kubernetes audit logs **who updated the Deployment**.

**Keep these identities distinct.** A valid request from an authentic frontend workload can still carry an unauthorized user trying to access another tenant's records.

### 10.3. Sidecars Can Double-Count Flows

Tracing `app → local proxy → remote proxy → app` across multiple hooks produces **multiple flow records** for one logical API call. Never sum bytes across hooks blindly as unique business traffic—that double- or triple-counts volume.

Record **`observation_point`, `traffic_direction`, transport 5-tuple, and trace/span correlation** to separate:

1. App → local sidecar.
2. Sidecar → remote proxy/workload.
3. Remote sidecar → app.

With TLS between proxies, wire bytes also include handshakes, retries, and framing overhead beyond raw HTTP payload size.

### 10.4. Mesh Blind Spots

- Un-enrolled Pods/namespaces.
- **`hostNetwork`**, node agents, and non-intercepted egress paths.
- Protocols or ports exempted from mesh redirection.
- Intra-Pod loopback or proxy-bypassing local traffic.
- Disabled or heavily sampled L7 telemetry.
- L4 mTLS tunnels lacking L7 waypoint/proxy inspection.

Never declare "strict mTLS enforced everywhere" solely because a namespace bears an injection label. **Verify live interception and bypass paths.**

## 11. Ingress/Egress and Cloud Context

### 11.1. What Do Ingress Logs Provide?

Cloud LBs, API gateways, ingress controllers, and reverse proxies capture:

- Request host, path/method, status, bytes, latency, and request ID.
- TLS termination details, cipher/version, and client cert identity (if mTLS).
- WAF/rate-limit verdicts, upstream pools, and target errors.
- Client IP derived cleanly via a **trusted proxy chain**.

Headers like **`X-Forwarded-For`, `Forwarded`, and `PROXY` protocol** are trustworthy only across controlled hops. Keying rate limits on raw client-spoofable `XFF` enables bypasses, log poisoning, and collateral blocks against shared NAT users.

### 11.2. Correlating CNI, Ingress Controller, and Application Telemetry

~~~text
One user request:
  Edge LB log:
    request_id=r-100, status=200, target=ingress-controller

  Ingress log:
    request_id=r-100, upstream=checkout.shop.svc, status=200

  CNI flow:
    source=ingress-pod, destination=checkout-pod, verdict=FORWARDED

  Application trace:
    trace_id=t-200, operation=POST:/checkout, status=success
~~~

IDs are illustrative; real platforms require explicit trace-header propagation. CNI flows usually **lack HTTP request IDs**, requiring correlation by **time window + source/dest Pod + 5-tuples + L7 trace metadata**. Never assume "one flow = one HTTP request" under HTTP keep-alive or HTTP/2 multiplexing.

### 11.3. Egress Policies and Cloud NAT

A Pod calling an external HTTPS API may traverse:

~~~text
Pod IP → CNI routing → Node SNAT → Cloud NAT/egress gateway
       → Cloud firewall → Internet
~~~

Steps vary with private endpoints or proxies. Accurate attribution requires:

1. Determining **which egress gateway/path traffic actually took**.
2. Retrieving time-aligned NAT port/address mappings.
3. Checking trusted DNS resolver records (if available).
4. Resolving source back to Pod UID / workload / service.
5. Checking egress policies and cloud firewall verdicts.

Knowing only one shared public egress IP **never identifies the exact Pod** when hundreds of Pods share that NAT gateway.

### 11.4. Kubernetes NetworkPolicy Does Not Replace Cloud SGs/NSGs

| Layer | Typical Protection | Does Not Replace |
| --- | --- | --- |
| **Cloud firewall / SG / NSG** | Node/VM/NIC ingress/egress, subnet/route boundaries | Pod identity and app authorization |
| **CNI NetworkPolicy** | Pod-to-Pod ingress/egress by selectors and peer/port rules | Public cloud LBs, host firewalls, DNS/web auth |
| **Service mesh** | Workload mTLS and optional L7 authorization | Cloud SGs/NACLs or non-meshed flows |
| **Ingress WAF** | L7 request inspection on proxied ingress | East–west flows or direct-to-origin bypass |
| **App authorization** | User/tenant/resource operations | Network segmentation, routing, volumetric DDoS |

Sound security **verifies enforcement across all relevant layers**, rather than trusting YAML existence as proof.

## 12. Observing Encrypted Traffic

### 12.1. What Changes with TLS?

Over HTTPS/mTLS, passive network sensors observe:

- Source/destination IPs, ports, protocols, and packet counts.
- Unencrypted handshake metadata per TLS version.
- Packet sizes, directionality, timing, and retransmissions.
- SNI in select TLS modes—**never rely on SNI always being visible** as ECH and privacy extensions evolve.

Sensors **cannot read** encrypted HTTP methods, URLs, status codes, JSON bodies, or payloads. Obtain authorized L7 visibility at **TLS termination points, app instrumentation, or authorized proxies**.

### 12.2. Service Mesh mTLS and Endpoint Telemetry

Meshes track workload identities and authZ verdicts even when node captures show pure TLS ciphertext, while apps log L7 routes/statuses behind proxies. Correlate:

~~~text
network observed:   Pod A -> Pod B TCP/15008, encrypted
mesh observed:      principal=shop/checkout -> shop/catalog
application traced: GET /items, response HTTP 200
~~~

Port **15008** is merely an example seen in certain mesh modes, **never a universal port across meshes**. Verify your product's actual datapath before writing firewall rules around port numbers.

### 12.3. TLS Inspection Carries Risk

Never turn on **full-payload HTTP decryption and archival** blindly for visibility: it captures passwords, session cookies, customer PII, and secrets. Whenever an approved business case requires TLS inspection, govern:

- Explicit scope and collection purpose.
- Hardened TLS termination endpoints and key/telemetry access control.
- Zero retention of raw tokens, credentials, and unnecessary payloads.
- Retention caps, access audits, and legal compliance.
- Pre-ingestion scrubbing of sensitive fields.

**Flow metadata + targeted app security events** usually outperform dumping raw decrypted user traffic centrally.

## 13. Technical Metrics and Container Network Health

### 13.1. High-Value Metrics

| Metric | Reflects | When Anomalous, Inspect |
| --- | --- | --- |
| **Flows/s & bytes/s per workload** | Communication volume | Deployments, batch jobs, retry loops, abuse |
| **Policy drops by namespace/src/dst** | Blocked connection attempts | Rule changes, new policy, label mismatch, rogue flows |
| **TCP SYN / handshake failures** | Transport setup failures | Dead listeners, firewalls, routing, `conntrack` |
| **TCP retransmits / RTT** | Transport quality | Packet loss, MTU, queuing, congestion |
| **`conntrack` usage / evictions / drops** | Connection-table pressure | NAT/flow churn, low limits, traffic bursts |
| **DNS latency / NXDOMAIN / SERVFAIL** | Name resolution health | CoreDNS, NodeLocal cache, upstream resolvers |
| **HTTP/gRPC p95/p99 latency** | End-to-end instrumented experience | App CPU, mesh proxy, DB, timeouts |
| **Total ingress/egress bytes** | Bandwidth & cost profile | NAT spend, exfiltration hypotheses, backup runs |
| **Mesh AuthN/AuthZ denials** | Identity/service policy checks | Cert rotations, policy drift, migrations |
| **Packet/flow export drops** | Telemetry coverage loss | Collector overload, buffer exhaustion, sampling |
| **Interface errors / drops** | Node NIC/interface health | NICs, `veth`, CNI, kernel/offload issues |
| **NetworkPolicy coverage** | Share of governed workloads | Shadow apps, new namespaces, CNI support gaps |

**Never treat HTTP request latency as a pure proxy for network RTT.** HTTP p99 includes app code and database time; socket RTT can stay flat while backend CPU chokes.

### 13.2. "Higher Throughput" Does Not Mean a Healthy Network

A Pod blasting traffic pushes throughput up alongside **packet drops, retransmissions, and queuing delays**. Conversely, low volume may indicate failed connections rather than light user demand.

Combine **volume, error/drop ratios, latency, target readiness, and policy verdicts** on shared dashboards.

### 13.3. Metric Cardinality and Retention

Large clusters explode metric combinations:

~~~text
cluster × namespace × pod × destination IP × port × verdict × label
~~~

Putting unbounded dimensions into **time-series labels** spikes CPU, memory, and storage costs. Keep metric labels low-cardinality (cluster, namespace, workload, policy, verdict); ship high-cardinality Pod UID / IP details to **event logs** with governed retention and indexing.

### 13.4. Separating Signals from Ground Truth

A "300% spike in `policy_drops`" could mean:

- A newly deployed policy is **working as designed** to drop unneeded noise.
- A newly deployed app calls the wrong service/port.
- A client entered a retry storm following an outage.
- A runtime bug or active probing is occurring.

Overlay **deploy/change windows, owners, baselines, and policy revisions**, and inspect sample logs before escalating.

## 14. Designing a Container Network Observability Pipeline

~~~mermaid
flowchart TD
    CNI["CNI/eBPF flow + policy verdicts"] --> AGENT["Collectors / Agents"]
    MESH["Mesh / Ingress L7 logs"] --> AGENT
    DNS["DNS logs"] --> AGENT
    K8S["Kubernetes lifecycle + audit"] --> AGENT
    NODE["Node / conntrack / metrics"] --> AGENT
    AGENT --> QC["Normalize, parse, schema & loss checks"]
    QC --> ENRICH["Temporal enrichment<br/>cluster, pod UID, owner, NAT"]
    ENRICH --> STORE["Metrics / log store / traces"]
    STORE --> VIS["Dashboards + service map"]
    STORE --> DET["Detection + SOC / alerting"]
    DET --> FEED["Investigation + detector feedback"]
    FEED -. "Rule tuning" .-> DET
~~~

### 14.1. Placing Collectors Wisely

Some collection needs **node-level DaemonSets** to watch Pod flows; others leverage **sidecar/mesh telemetry**, **cloud VPC flow logs**, or **Kubernetes API watches**. Never grant `privileged` to every agent carelessly "for better visibility."

Review carefully:

- Exact node agent privileges needed (`CAP_BPF`/`CAP_NET_ADMIN`/`CAP_NET_RAW`, host PID/network, `/sys/fs/bpf`, kernel interfaces).
- Least-privilege RBAC for reading Pods, Nodes, EndpointSlices, NetworkPolicies, and Events.
- mTLS/auth and egress policies protecting telemetry export.
- Failure isolation so crashing agents never disrupt the dataplane/CNI.
- Edge filtering/sampling to shed load and strip sensitive data early.

Many platforms **already bundle flow exporters**; adding a second redundant agent duplicates events and wastes node resources.

### 14.2. Standardizing Flow Records

Minimum recommended schema fields:

- **`event_time`, `ingest_time`**, sensor/collector ID, and clock source.
- **`cluster`, `node`, `namespace`, Pod UID, workload owner** where evidenced.
- **Source/destination network 5-tuple**, transport protocol, direction.
- **Verdict/action**, policy ID/revision where supported.
- **Bytes, packets, duration/latency** with clear units and aggregation notes.
- **Observation hook**, NAT/encapsulation context, and sampling rate.
- **Sensor version, collection status, parse errors**.

Mark missing attributes **`unknown`/`not_collected`**. Never backfill a missing **Pod UID** by guessing from DNS names or current cluster state.

### 14.3. OpenTelemetry and Centralized Tooling

**OpenTelemetry (OTel)** standardizes **metrics, logs, and traces**, with the OTel Collector routing and transforming telemetry via receivers/processors/exporters. Yet **deploying an OTel Collector never magically generates kernel flow logs**—you still need CNI/eBPF exporters, proxy logs, or network sensors feeding it.

Keep vendor-specific attributes mapped cleanly to documented schema conventions for services, namespaces, Pods, network peers, status codes, and timestamps.

### 14.4. Pipeline Health Matters as Much as Detection Rules

Monitor:

| Pipeline Indicator | Failure Caught |
| --- | --- |
| DaemonSet coverage across nodes | New nodes lacking sensors or crashing agents |
| Receiver / collector queue depth | Backpressure and log backlog |
| Dropped events / sampling rates | Partial visibility blind spots |
| Parse / schema error spikes | CNI upgrades changing record formats |
| Export failures / retries | Unreachable SIEM / log backend |
| Time-to-search ingestion lag | Delayed incident timelines |
| Kubernetes watch reconnects / gaps | Lost time-bound Pod IP-to-UID history |
| Storage retention / partition health | Missing historical forensic windows |

**A silent dashboard** might mean zero threats—or crashed agents, dropped ring buffers, and disabled rules. Run **authorized synthetic/known-good observation tests** to prove pipeline integrity.

### 14.5. Privacy and Evidence Protection

Flow logs expose internal topology, microservices, domain names, and activity patterns; L7 logs expose URIs, headers, and payloads.

Controls:

1. Collect strictly fields justified by clear use cases.
2. **Never log passwords, JWTs, API keys, cookies, private keys, or sensitive bodies** by default.
3. Restrict PCAP and flow log access; audit queries and exports.
4. Apply retention limits and encryption matching policy and regulations.
5. Hash/pseudonymize aggregate dashboards lacking user-attribution needs.
6. Segregate forensic incident evidence from daily ops storage for chain of custody.
7. Ensure telemetry collectors never act as **unrestricted egress tunnels** outside the org.

**Expanding observability must never turn telemetry stores into central secret dumps.**

## 15. Baselining Container Traffic and Building Service Dependency Maps

### 15.1. Baseline by Workload, Not Ephemeral Pod

Pods churn constantly; anchor baselines to **workload owners (Deployment/StatefulSet), namespaces, service accounts, routes, and environments**:

| Dimension | Valid Baseline Example | Changes Worth Investigating |
| --- | --- | --- |
| Workload → workload | `frontend → catalog → inventory` | App suddenly calls payment or admin services |
| Source/dest namespace | `shop → shop-data` | `shop` Pod suddenly contacts `kube-system` |
| Dest port / protocol | `catalog → database TCP/5432` | Connections to SSH, RDP, or unknown ports |
| Egress domains / ASNs | Approved payment gateway & telemetry | New unowned domains or mystery IPs |
| DNS query rate / NXDOMAIN | Stable across deploy cadence | High-entropy bursts or resolver errors |
| Bytes / flows per workload | Characteristic per API/job role | Unusual uploads, retry storms, unexpected batches |
| Policy drop rate | Near zero or known blocked noise | Rule drift, lateral scans, migrated services |
| L7 status / latency | Normal HTTP 2xx/4xx/5xx mix | Surging 5xx or TLS handshake failures |
| Connections / concurrency | Typical app concurrency | `conntrack` exhaustion or sudden spikes |
| Encryption / identity | mTLS from permitted peers | Un-meshed traffic or cert failures |

**Avoid one-size thresholds across namespaces.** Scheduled backups, data imports, or CronJobs legitimately burst on schedule, whereas login services and control planes need tighter rules.

### 15.2. Constructing Dependency Graphs

Build service maps from enriched flow edges:

~~~mermaid
flowchart LR
    FE["namespace web / frontend"] -->|"HTTP/443"| CART["namespace shop / cart"]
    FE -->|"HTTP/443"| CAT["namespace shop / catalog"]
    CART -->|"TCP/6379"| CACHE["namespace data / cache"]
    CART -->|"TCP/5432"| DB["namespace data / database"]
    CAT -->|"HTTPS/443"| EXT["External inventory API"]
    CART -. "Deny to kube-system" .-> KUBE["Kubernetes system services"]
~~~

This reflects **logical workload dependencies**, not physical node hops. Accurate graphs require:

- Mapping Service VIP edges to real services/endpoints.
- Deduplicating multi-hook observations of the same connection.
- Preventing Pod IP reuse from attributing old edges to new apps.
- Preserving logical caller identity across NAT and mesh proxies.
- Labeling edges with **confidence** and **observed/allowed/dropped** states.

### 15.3. Use Baselines to Inform Least Privilege—Never Auto-Allow Everything

Weeks of flow history show what workloads have contacted, yet **"previously seen" never equals "should be permitted."** Rogue activity or misconfigurations appear in historical telemetry too.

Before turning an observed graph into a **NetworkPolicy allowlist**:

1. Validate dependencies with source and destination owners.
2. Capture rare legitimate jobs (backups, failovers, cert renewals).
3. Separate DNS/control-plane dependencies from business flows.
4. Test in lab/staging via explicit rules and measure impact.
5. Keep clean rollback plans protecting DNS, health checks, and telemetry.

### 15.4. Deployment Changes Provide Essential Context

A workload calling a brand-new service right after deployment could be an intentional feature—or a bad config or supply-chain anomaly. Correlate:

- Deployment/Helm/GitOps releases and image digests.
- Pod reschedules, restarts, node migrations, and autoscaling.
- NetworkPolicy and CNI policy revisions.
- DNS, Service, and EndpointSlice updates.
- Secret rotations, mTLS CA updates, and ingress/firewall edits.
- Approved maintenance/incident windows.

Never **mute all detectors during deploy windows**—attackers hide inside rollout noise too. Use deploy context to prioritize triage accurately.

## 16. Security Detection Use Cases Built on Container Traffic

### 16.1. East–West Lateral Scanning

**Behavior:** a Pod normally hitting one backend starts probing multiple Pod IPs, namespaces, ports, or admin sockets outside its role.

**Signals:** `count_distinct(destination_pod)`, `count_distinct(destination_port)`, failed connection rates, policy drops, and historical workload baselines within a time window.

**Benign triggers:** service discovery, health probes, authorized vulnerability scanners, migrations, or automated connectivity checks. **Never convict solely on port count** without checking owners, baselines, scanner identities, and approvals.

### 16.2. Egress to Unfamiliar or Out-of-Policy Destinations

**Behavior:** an internal web Pod needing no Internet suddenly connects persistently to unfamiliar IPs, ASNs, or domains—especially from sensitive namespaces.

**Correlate:** DNS logs, CNI egress flows, NAT mappings, ServiceAccounts, release history, and business purpose. New targets can turn out to be CDNs, newly onboarded vendors, or approved proxies.

**Reminder:** shared NAT IPs never prove which Pod called out, and egress policies work only when enforced on the real datapath.

### 16.3. Cross-Namespace Boundary Violations

**Behavior:** a Pod in **`public-web`** reaches **`admin`/`data`** namespaces against intended segmentation.

**Check:** live NetworkPolicy selectors, CNI enforcement, bidirectional isolation, cloud SGs/NSGs, `hostNetwork`, and NodePort/Service paths. **One `FORWARDED` hook event does not prove the app authorized the data**, yet it exposes an L3/L4 segmentation gap.

### 16.4. DNS Anomalies and Tunneling Indicators

Signals include **query volume spikes**, long high-entropy subdomains, surging NXDOMAIN ratios, and unusual record types/lengths. Worth investigating, though telemetry SDKs, discovery quirks, or broken apps also trigger noisy lookups.

Keep raw secret-bearing DNS payloads out of unguarded SIEM indexes via aggregation/pseudonymization, and never conclude tunneling from domain entropy alone.

### 16.5. Anomalous Kubernetes API Access

A workload needing no Kubernetes API suddenly opens traffic to `kube-apiserver` or control-plane endpoints. Assess by:

1. Verifying the **real destination** via routes/IP/Service mappings.
2. Inspecting the Pod's ServiceAccount and RBAC grants.
3. Checking Kubernetes audit logs for **verb, resource, caller, and decision** where enabled.
4. Reviewing recent deploys/configs and owners.
5. Separating app code from injected sidecars/monitoring agents.

**Network reachability to the API server does not prove authorization.** Authentication and RBAC still apply—check API audit logs for real outcomes.

### 16.6. Traffic to Metadata / Credential Endpoints

Cloud platforms expose **instance metadata or workload identity endpoints**. Reachability and hardening vary by cloud, node runtime, and network rules.

**Behavior:** workloads with zero metadata dependency query metadata endpoints. **Inspect:** does the cluster use node identity vs. workload identity? Are provider protections (e.g., hop limits/session tokens/IMDSv2) enforced? Do approved SDKs or egress rules permit it?

Never assume one universal metadata IP fits every cloud or that a single flow log automatically means credentials were stolen.

### 16.7. Multi-Signal Network Behavior from a Compromised Container

**Correlated signals:** surging outbound flows, byte spikes, odd DNS lookups, unusual socket owners, image/process runtime alerts, and rising policy drops.

**Triage:** combine CNI flows, runtime `exec`/process telemetry, deploy/image digests, ServiceAccount permissions, and app logs. Post-deploy spikes may be batch jobs. Preserve forensic evidence before killing Pods per IR runbooks unless urgent approved containment requires termination.

### 16.8. Exfiltration Hypotheses

High outbound bytes or huge HTTP responses **suggest** possible exfiltration, yet **byte counters never reveal which records left**.

Verify:

- **Byte directionality** from the sensor's exact perspective (Pod egress/ingress, gateway, or NIC).
- Scheduled backups, telemetry shipping, artifact uploads, log exports, or normal batch jobs.
- **App-level data-access audit logs** showing what resources were queried.
- Whether the destination is approved.
- NAT/mesh/overlay overhead and multi-hook double counting.

### 16.9. Loss of mTLS or Mesh Enforcement

**Behavior:** workloads normally speaking mTLS appear **outside the mesh** or spike auth failures during cert rotation.

Verify:

- Active proxy injection/ambient enrollment and live mesh policies.
- Whether traffic hits node proxies, sidecars, or bypasses.
- Whether telemetry covers all endpoints.
- Workload/CA trust chains, SAN identities, expirations, and clock skew.

**Never read "missing mTLS telemetry" as "mTLS disabled"** when telemetry is sampled or misses that path.

### 16.10. NetworkPolicy Edits Shifting Allow or Drop Rates

**Behavior:** right after a policy change, **`DROPPED`** counts plunge or blocked services suddenly connect—either valid rule updates or dangerous widening.

Verify **policy audit logs**, namespace/Pod selectors, CNI revisions, newly permitted flows, and change tickets. Because allow rules union additively, one new policy can reopen traffic even while `default-deny` remains intact.

## 17. Use Case Matrix and Evidence Confidence

| Use Case | Primary Evidence | Key Enrichment | Recommended Response |
| --- | --- | --- | --- |
| **Lateral scanning** | High distinct dest/ports + drops per workload | Approved scanners, rollouts, flow outcomes | Investigate source, tighten segmentation |
| **Unexpected egress** | CNI egress flows to new destinations | NAT mapping, DNS, business owner | Triage, validate against policy |
| **Cross-namespace breach** | Src/dst identities + allow/drop verdict | Live NetworkPolicy, CNI, routing | Audit and tighten rules as needed |
| **Suspicious DNS** | Off-baseline DNS patterns | Resolver/cache paths, deploys | Investigate and lock down DNS egress |
| **Kubernetes API access** | Flows to API server | K8s audit, RBAC, ServiceAccount | Audit privileges, logs, and runtime |
| **Metadata access** | Flows to metadata/identity endpoints | Cloud topology, SDKs, identity config | Verify whether access is authorized |
| **Exfiltration candidate** | Unusual outbound byte/flow spikes | App data-access logs, backup/change context | Triage; never convict on bytes alone |
| **mTLS enforcement gap** | Un-meshed traffic or authZ denials | Mesh enrollment, cert/policy state | Fix trust, policy, or bypass route |
| **Policy drift** | Flow verdicts shift post-deploy | IaC/K8s audit, policy revision | Review diffs and roll back if unintended |
| **Node datapath outage** | Drops/retransmits across Pods on one node | CNI health, kernel, node metrics | Fix availability and reduce SOC noise |

**Never flag every `DROPPED` flow as high severity.** A well-tuned default-deny policy blocks benign background noise constantly; prioritize by **target sensitivity, caller identity, evidence confidence, history, and real impact**.

### 17.1. Alerts Should Carry Complete Context

A well-structured alert includes:

~~~text
Use case: Unexpected cross-namespace egress
Time: 2026-11-28 09:10 UTC (example)
Cluster: lab-east
Source:
  namespace=shop
  workload=checkout
  pod_uid=uid-source-01
Destination:
  namespace=admin
  workload=control-api
Protocol/port: TCP/8443
Verdict: DROPPED at CNI policy hook
Policy revision: lab-policy-rev-17
Corroboration:
  no authorized dependency in current service map
  deployment changed 7 minutes before event
Uncertainty:
  not proof that application data was accessed
~~~

Values above are **illustrative**; production alerts must pull verified data without fabricating fields, flagging missing Pod identity mappings explicitly.

### 17.2. Thresholds and Time Windows

Rules commonly evaluate **5–15 minute** sliding windows or align to job/deploy cadences, though **no single threshold fits universally**. Batch jobs and CronJobs require schedule-aware tuning, while ultra-sensitive targets may alert immediately on **any policy violation** rather than waiting for high counts.

### 17.3. False Positives and False Negatives

| Scenario | Classification Risk | Handling |
| --- | --- | --- |
| Autoscaling spins up new Pod IPs | FP "new destination" | Group by workload owner + Pod UID/time |
| CronJob backup creates egress bursts | FP "exfiltration" | Match schedules, workload roles, app audits |
| Mesh retries multiply flows | FP "scanning" | Deduplicate by logical request/mesh trace |
| DNS cache suppresses repeat queries | FN if relying solely on DNS | Pair with CNI egress flow logs |
| mTLS hides L7 payloads | FN if trusting wire packet inspection | Use authorized proxy/app L7 telemetry |
| Post-NAT node flow logs | FN / misattribution | Use temporal NAT bindings + CNI flows |
| Collector drops records | FN | Track collector health and buffer-drop metrics |
| Modified labels spoof workload | Misattribution | Govern ownerRefs, RBAC/admission, workload identity |
| CNI skips non-default paths | FN | Test `hostNetwork`, node, ingress/egress paths |

**True false negatives rarely announce themselves in dashboards.** Measure detection gaps through **labeled lab scenarios, incident retrospectives, and negative tests**.

## 18. Ordered Container Network Incident Triage

### 18.1. Workflow from Symptom to Bottleneck

~~~mermaid
flowchart TD
    A["App/Pod reports timeout or deny"] --> B{"Does DNS resolve cleanly?"}
    B -->|No| C["CoreDNS/NodeLocal/cache/search domains"]
    B -->|Yes| D{"Does Service have ready endpoints?"}
    D -->|No| E["EndpointSlice, readiness, Pod health"]
    D -->|Yes| F{"Did policy DROP src/dst flow?"}
    F -->|Yes| G["Live ingress+egress policies, labels, CNI"]
    F -->|No/Unclear| H{"Does L3/L4 TCP/UDP path work?"}
    H -->|No| I["Routing, NAT, conntrack, SG/NSG, MTU"]
    H -->|Yes| J{"Did TLS/mTLS handshake succeed?"}
    J -->|No| K["CA/SAN, mesh identity, cert, clock"]
    J -->|Yes| L["App authZ, HTTP/gRPC status, backend"]
    C --> M["Retest over the exact path"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

**Never jump straight to disabling NetworkPolicies** during a timeout. Failures equally arise from DNS, unready endpoints, cloud firewalls, mesh TLS errors, or slow backends—prove each step with hook-specific evidence.

### 18.2. Separating DNS, TCP, TLS, and Application Faults

| Symptom | Hypothesis | Primary Evidence |
| --- | --- | --- |
| `NXDOMAIN` / `SERVFAIL` | Wrong hostname, upstream fault, DNS policy | Resolver logs, Pod `/etc/resolv.conf`, CoreDNS |
| DNS returns IP yet TCP times out | NetworkPolicy, SG/NSG, routing, dead target | CNI flows, node/cloud flows, endpoints |
| TCP `connection refused` / `RST` | Process not listening, wrong port, active reject | Socket list, app logs, packet summary |
| `SYN` retransmits | Drops, filtering, routing, `conntrack`, MTU | Targeted `tcpdump`, counters, node logs |
| TLS `unknown CA` / expired cert | Truststore/CA/rotation issue | Mesh/TLS logs, cert chains, system clocks |
| TLS succeeds yet HTTP 403 | App or mesh authorization | Ingress/mesh logs, JWT claims, app audit |
| HTTP 502 / 503 / 504 | Upstream error, unready Pod, or backend timeout | Ingress/gateway, target health, app/DB |
| Slow queries with steady network RTT | App CPU or database bottleneck | Distributed traces, CPU, DB metrics |

### 18.3. Triaging a Policy Drop

For a **`DROPPED`** flow verdict:

1. Capture **cluster/node, source/destination Pod UIDs, and timestamp**.
2. Confirm the exact **enforcement point** and live policy ID/revision.
3. Inspect destination ingress policies alongside source egress policies.
4. Verify `namespaceSelector`, `podSelector`, ports, protocols, `ipBlock`, and CNI extensions.
5. Check **Service → Endpoint** translation and NAT at that exact sensor hook.
6. Confirm with owners whether the business flow is genuinely required.
7. Test policy changes in **lab/staging**, canary, and prepare owner-reviewed rollback before widening rules.

**Never open allow-all traffic** for one broken app; adjust exact source/destination/port rules or fix service discovery cleanly.

### 18.4. Triaging Anomalous Traffic Spikes

When a Pod spikes outbound volume:

1. Verify **byte volume and directionality** at the reporting hook.
2. Map Pod UID and owner for that exact timestamp; check Pod IP reuse.
3. Inspect source process/app, CronJob schedules, recent deploys, and DNS queries.
4. Correlate destination, egress gateway/NAT mappings, and app data-access logs.
5. Check whether egress/mTLS/WAF rules blocked or permitted the flow.
6. If compromise evidence emerges, invoke the IR runbook—preserving **logs and restricting credentials**.

Never treat every spike as exfiltration, nor dismiss one blindly because the process bears a familiar app name.

## 19. Visibility on Docker, `hostNetwork`, and Exceptions

### 19.1. Docker Bridges and Network Namespaces

On Linux Docker/container runtimes, containers attach to bridge, host, overlay, or custom plugin networks. Identify the exact **network driver** and namespace before choosing capture interfaces.

A **bridge-network** container gets its own network namespace and `veth`, often hitting host NAT when calling the Internet. A **host-network** container shares the host network stack, rendering "Pod `eth0`" irrelevant for attribution.

**Docker bridges differ from Kubernetes CNIs**, and Docker commands never surface Kubernetes Service or NetworkPolicy identities.

### 19.2. Multiple Interfaces and SR-IOV

Workloads configured with **Multus**, `macvlan`/`ipvlan`, or SR-IOV hold multiple NICs. Secondary data-plane interfaces can carry traffic **straight past the default CNI hooks** watched by sensors.

Whenever workloads use network accelerators or extra NICs, inventory:

- Pod UID and **full interface/network attachment list**.
- Routing tables and source-based policy routing rules.
- Capture and enforcement hooks per interface.
- Whether NetworkPolicies apply to secondary NICs.
- Cloud/underlay ACLs, device mappings, and DPDK/SR-IOV paths.

**Zero events on the default CNI never proves silence** on multi-homed Pods.

### 19.3. Node-Local Traffic and `hostNetwork`

Node agents, `hostNetwork` Pods, and node-originated flows often show under **node identity** rather than Pod identity in CNI telemetry. Supplement with **process/socket owners, cgroups, runtime context, and host firewall logs**.

Capabilities like `hostNetwork` and `privileged` widen blast radius dramatically on compromise—pair observability with **admission controls, runtime hardening, RBAC, and segmentation**.

## 20. Lab Exercise: Observing Pods, Services, and NetworkPolicies

**Safety boundaries:** execute strictly in clusters/containers where you hold authorized access and collection rights. Read-only commands below do not mutate manifests, yet **expose sensitive topology details**—never paste secrets, tokens, or personal data publicly, and never run cluster-wide packet captures in production without formal approval.

### 20.1. Hypothetical Lab Environment

~~~text
Cluster: lab-east

Namespace web-lab:
  frontend (Deployment, illustrative Pod IP: 10.244.1.10)

Namespace shop-lab:
  catalog (Deployment, illustrative Pod IP: 10.244.2.17)
  Service catalog (illustrative ClusterIP: 10.96.0.25:8080)

Namespace data-lab:
  database (permits only approved workloads)

Targets:
  frontend -> catalog: TCP/8080 allowed
  frontend -> database directly: denied
  DNS to cluster resolver: allowed per policy
~~~

These namespaces, labels, and IPs are **purely illustrative** and will not exist automatically on your machine. Verify selectors, ports, and policy implementations before testing live clusters.

### 20.2. Reading Kubernetes Inventory

Read-only commands assuming sufficient Kubernetes RBAC:

~~~bash
# List Pods and Pod IPs across cluster.
kubectl get pods -A -o wide

# List Services and endpoints in lab namespace.
kubectl get services -n shop-lab -o wide
kubectl get endpointslices -n shop-lab \
  -l kubernetes.io/service-name=catalog -o wide

# Inspect declared NetworkPolicies.
kubectl get networkpolicies -A
kubectl describe networkpolicy -n shop-lab

# Map Pod IPs to Pod UIDs and nodes at query time.
kubectl get pods -n shop-lab \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,IP:.status.podIP
~~~

**Reading desired configs never proves live enforcement.** Unsupported CNI plugins, mismatched selectors, or secondary interfaces break parity with YAML—verify **flow/policy verdicts** and authorized tests.

### 20.3. Linking Pods to Deployments and ServiceAccounts

~~~bash
# Inspect Pod details and recorded Events.
kubectl describe pod -n shop-lab <pod-name>

# List workload owners without reading Secrets.
kubectl get deployments,statefulsets,daemonsets -n shop-lab

# Extract identity and scheduling attributes from Pod API:
kubectl get pod -n shop-lab <pod-name> \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}'
~~~

Replace **`<pod-name>`** with a real permitted Pod name. API visibility varies by RBAC and version; **`Forbidden`** signals missing permissions, not a network fault.

### 20.4. Observing Networking Inside a Running Lab Container

If a lab Pod includes Linux network tools and RBAC allows `exec`, safe read-only inspections include:

~~~bash
# Run inside a container equipped with iproute2 tools.
ip -br address
ip route
ip -6 route
ss -tn

# Inspect resolver configuration in the lab.
cat /etc/resolv.conf
~~~

If a minimal image lacks **`ip`, `ss`, or `cat`**, command errors **do not indicate network failure**. Use approved debug images in **lab** environments, keeping in mind ephemeral debug containers or capture privileges **alter Pods and broaden access**—govern permissions and image provenance strictly.

### 20.5. Bounded Packet Capture in a Lab

Strictly when authorized on the exact Linux interface/namespace:

~~~bash
# Capture at most 20 packets with 64-byte snaplen
# filtered strictly to lab test API ports.
# Output may still contain sensitive metadata: never share raw dumps loosely.
tcpdump -i any -nn -c 20 -s 64 'tcp port 8080 or udp port 53'
~~~

**Notes:**

- Requires `CAP_NET_RAW`/equivalent privileges and `tcpdump`.
- Linux **`any`** captures across interfaces, showing single flows multiple times.
- `snaplen 64` truncates payloads, yet **does not guarantee stripping all sensitive data**.
- Filters miss HTTPS or DNS flowing across unexpected ports/namespaces.
- Hardware offloads and overlays alter captured headers relative to the physical wire.
- Capture only self-generated authorized test traffic—never capture cluster-wide out of curiosity.

### 20.6. Inspecting `conntrack` and Node Networking

On an authorized lab node with proper tooling:

~~~bash
# Interface summary and packet/drop counters.
ip -s link show

# If conntrack CLI is installed:
conntrack -S
~~~

These yield local node counters; **they cannot attribute Pod UIDs** without enrichment. Counter scoping varies by kernel/netns configuration.

### 20.7. Product-Specific CNI/Mesh Flow Visibility

If a lab runs **Cilium/Hubble**, use the administrator-approved UI/CLI filters:

~~~text
Suggested UI/CLI filters:
  cluster = lab-east
  namespace = shop-lab
  time range = last 5 minutes
  verdict = FORWARDED or DROPPED
  source workload = frontend
  destination workload = catalog

Fields to capture:
  event time, Pod UID/identity, source/destination,
  L4 ports, observation point, policy/verdict, node
~~~

**Never assume Cilium/Hubble or any specific sensor is installed.** Where absent, combine cloud flow logs, mesh/ingress logs, and node metrics while documenting blind spots explicitly.

### 20.8. Verifying with Minimal Legitimate Traffic

Compare **permitted vs. policy-denied flows** using **tiny test requests**, avoiding artificial load. Once lab admins deploy test HTTP targets and policies:

1. Send **one** HTTP request from `frontend` to `catalog` via Service DNS.
2. Record client status, timestamp, and DNS answer.
3. Locate the CNI/sensor flow record and verify Service-to-endpoint translation.
4. Send **one** request to a **lab-designed unauthorized** endpoint.
5. Confirm a policy drop or network block at the right hook—not merely HTTP 403.
6. Check target app logs: traffic dropped at the network layer **must never reach app access logs**.

Never probe non-lab internal subnets or run broad port scans—use only prepared lab targets with owner consent.

### 20.9. Blind-Spot Test Matrix

| Test | Expected Evidence | Key Distinction |
| --- | --- | --- |
| Pod A → Pod B (same node) | Flow logged at CNI/`veth` | Intra-Pod loopback differs from cross-Pod |
| Pod A → Pod B (cross node) | Node-mapped flow + overlay context | Outer underlay IP is not Pod UID |
| Pod A → `ClusterIP` Service | Correlated Service VIP and live endpoint | Pre- vs. post-DNAT |
| Pod → Internet | Egress flow + NAT binding | Shared public IP is not Pod identity |
| Pod → DNS resolver | DNS event or port-53 flow | Caches/DoH/DoT cause blind spots |
| NetworkPolicy block | Verdict/`DROPPED` at enforcement hook | TCP timeout alone isn't proof of policy drop |
| App HTTP 403 | App/mesh access log | L3/L4 still shows `FORWARDED` |
| mTLS handshake fail | Mesh/TLS logs | L3/L4 allowed while identity auth failed |
| Pod restart + IP reuse | Accurate historical UID correlation | Never query current live Kubernetes state |
| `hostNetwork` / secondary NIC | Explicit coverage or documented gap | Default CNI misses bypass traffic |
| Collector disconnect | Pipeline health alert | "Zero events" != "zero traffic" |

### 20.10. Lab Completion Criteria

Learners must document **two permitted flows, one blocked flow, one Pod IP or workload-state transition, one DNS/ingress evidence trail, and one observability blind spot**. Full PCAPs are unnecessary if metadata logs suffice, and cluster-wide `privileged` access should never be enabled just for lab exercises.

## 21. Reference Architecture: Observability Map for an Order Service

### 21.1. Functional Diagram

~~~mermaid
flowchart TD
    USERS["External clients"] --> LB["Cloud LB / WAF"]
    LB --> ING["Ingress controller"]
    ING --> FRONT["Frontend pod / web namespace"]
    FRONT --> ORDER["Order service / shop"]
    ORDER --> PAY["Payment service / finance"]
    ORDER --> DATA["Database / data namespace"]
    ORDER --> OUT["Egress gateway / allowed provider"]
    LB -. "Request/WAF logs" .-> SOC["SOC + SRE observability"]
    ING -. "L7 request logs" .-> SOC
    FRONT -. "CNI flows" .-> SOC
    ORDER -. "CNI + mesh/trace" .-> SOC
    PAY -. "Service identity + authz logs" .-> SOC
    OUT -. "DNS/NAT egress logs" .-> SOC
~~~

Even with healthy application code:

- WAF blocks pre-ingress → **zero backend app logs**.
- Ingress forwards, CNI drops before `order` Pod → **NetworkPolicy logs** explain the timeout.
- CNI passes, mesh mTLS rejects → **TLS/service identity logs** explain the drop.
- mTLS passes, app returns 403 → **app authorization logs** hold the verdict.
- App succeeds, database stalls → **traces and DB metrics** expose the bottleneck.

### 21.2. Questions Evidence Must Answer

1. Can only approved ingress controllers/identities reach `frontend`?
2. Can only `order` reach `database` on the right port with valid DB auth?
3. When `order` calls `payment`, do workload identity and TLS policy verify cleanly?
4. Do WAF/ingress blocks emit downstream CNI or app events?
5. Can external egress to payment providers trace back to exact Pod UIDs and tenants?
6. Did a new release spike DNS failures, retries, or policy drops?
7. Are mesh-proxied connections **double-counted** across datapath hooks?
8. Do logs land in the SIEM with accurate event timestamps and bounded ingest lag?

### 21.3. Ownership Matrix Across Evidence Sources

| Team | Owned Telemetry | Coordinates With |
| --- | --- | --- |
| **Platform / Kubernetes** | Pod lifecycle, CNI, NetworkPolicies, nodes | Networking / SRE |
| **Network / Cloud** | VPC/NSG/SG, NAT, LB/ingress routes | Platform / SOC |
| **App team** | HTTP logs, traces, identity/authZ, dependencies | SRE / SOC |
| **Security / SOC** | Detections, incident correlation, retention/access | Source data owners |
| **Identity / PKI** | Workload identities, mTLS certs, trust/revocation | Platform / App |
| **SRE / Observability** | Pipeline health, metrics, dashboards, sampling | Platform / SOC |

A SOC alert should never just say "Pod X made a weird connection" without **owner lookup paths, exact timestamps, active policy context, and verification steps**. Maintain runbooks and clean escalation paths for deeper logs when warranted.

## 22. Phased Rollout of Container Traffic Observability

### Step 1 — Define Scope and Business Questions

Pick high-value workloads/namespaces first: public APIs, databases, authentication, payments, batch jobs, control-plane dependencies, and Internet egress. Frame concrete questions: **Can we prove default deny works? Which Pod called an unlisted domain? When HTTP 504 hits, did DNS, CNI, or backend fail?**

Skip full-cluster packet capture whenever **flow metadata + L7 request logs** answer your questions.

### Step 2 — Inventory Datapaths and Blind Spots

Catalog CNIs, runtimes, Service routing modes (`iptables`/IPVS/eBPF), network interfaces, overlays/native routing, sidecar/ambient meshes, cloud VPCs, egress NATs, ingress edges, and dual-stack configs. Map **`hostNetwork`, SR-IOV/Multus, NodePorts, and cluster-external routes**.

**Without a datapath map**, node and egress logs routinely get pinned on the wrong Pod or user.

### Step 3 — Define Identity and Temporal Mapping

Establish clear join keys:

~~~text
Flow event (time, node, 5-tuple)
     |
     +-- Pod UID / namespace / owner at event time
     +-- Service VIP -> selected endpoint mapping
     +-- NAT/egress translations at event time
     +-- Network policy revision/verdict
     +-- Mesh/TLS peer identity if available
     +-- App request/trace ID if applicable
~~~

Key off **Pod UIDs and ownerRefs**, never live Pod names/IPs alone. Tag missing fields with confidence/unknown rather than guessing.

### Step 4 — Pick Minimal High-Signal Telemetry

Starter blueprint:

| Goal | Minimal Telemetry | Add When Needed |
| --- | --- | --- |
| Segmentation compliance | CNI allow/drop verdicts + K8s policies | Timed NAT/endpoint bindings, cloud SGs |
| App availability | Ingress/app logs, latency/5xx | Traces, mesh, TCP metrics |
| Egress security | CNI egress + cloud NAT/firewalls | DNS, workload runtime, data audits |
| Lateral-movement detection | Flows by source workload / dest ports | Runtime `exec`, IDS/IPS |
| DNS issues | CoreDNS/NodeLocal logs/metrics | Resolver path / targeted capture |
| Cert / mTLS faults | Mesh/authN logs and cert inventory | App TLS handshake diagnostics |

### Step 5 — Harden the Collectors

Audit DaemonSet privileges, Kubernetes RBAC, export TLS authentication, network policies, secret handling, auditing, and memory/CPU budgets. Tune early filtering so spikes neither drop vital verdicts nor crash agents.

### Step 6 — Baseline and Test Coverage

Capture representative baselines across roles, schedules, and release cycles. Build service graphs and test labeled **allow, deny, DNS failure, TLS failure, Pod churn, and collector outage** cases.

### Step 7 — Turn On Context-Rich Alerts

Start with deterministic policy signals: **NetworkPolicy drops to restricted zones, out-of-policy egress, unexpected Kubernetes API calls, mTLS failures**. Expand gradually into statistical anomalies like service-graph drift, DNS spikes, or byte surges.

### Step 8 — Canary Rollout and Feedback

Ship changes under review using node/namespace canaries where supported. Track **collector CPU/memory, dropped events, ingest lag, alert noise, and backend health**, confirming broader visibility has neither leaked sensitive data nor blown storage budgets.

### Step 9 — Continuous Maintenance

After CNI, kernel, or mesh upgrades, new network attachments, or cluster migrations, re-validate datapath coverage. Audit **collector privileges, retention, policy owners, silent sources, and historical IP-to-UID pipelines** periodically.

## 23. Container Observability Acceptance Checklist

| Item | Acceptance Question | Acceptable Evidence |
| --- | --- | --- |
| **Datapath inventory** | Know exact interfaces/CNI/mesh paths per workload? | Live path diagram + CNI inventory |
| **Pod identity** | Time-bound Pod UID, owner, and namespace correlation? | IP reuse test + event timeline |
| **Service translation** | Service VIP linked accurately to backing endpoints? | Pre/post-NAT + EndpointSlice correlation |
| **Intra-Pod visibility** | Documented whether loopback is visible or blind? | In-Pod test + documented gap |
| **Same-/cross-node** | Node flows show inner vs. outer tunnel context accurately? | CNI/node capture + topology match |
| **NetworkPolicy** | Drops include policy verdicts and revisions? | Deny test + src/dst identities |
| **Cloud firewalls** | Correlated SG/NSG/route/egress logs available? | Allow/deny test along live path |
| **Service mesh** | Know which paths emit mTLS/L7 proxy logs? | Mesh identities, access logs, bypass tests |
| **DNS** | DNS lookups/errors tied to supported sources? | CoreDNS/NodeLocal logs + known gaps |
| **Egress NAT** | External flows map back to workloads accurately? | Temporal NAT + CNI join |
| **IPv4 / IPv6** | Both families verified if dual-stack active? | Dual-stack flow test + policy logs |
| **`hostNetwork` / extra NICs** | Non-default-CNI workloads explicitly tracked? | Workload/attachment inventory |
| **TLS boundaries** | Clear where L7 plaintext vs. ciphertext exists? | TLS topology + L7 log sources |
| **Packet capture** | Scoped, approved, bounded, and audited? | SOP, RBAC, audit, retention |
| **Identity integrity** | Labels/spoofable headers never trusted as strong auth? | Workload identity verification |
| **Flow sampling** | Event loss and sampling rates actively measured? | Sensor metrics + synthetic test |
| **Pipeline health** | Alerts exist for collector crashes and schema breaks? | Health dashboards + outage drill |
| **Privacy** | Tokens/PII excluded and access tightly governed? | Data classification, retention, access audit |
| **Detections** | Tested TP/FP/unknown cases with rollout context? | Labeled lab runs / incident reviews |
| **Rollback** | Tested plan to disable/throttle overloaded sensors? | Owner, canary, approved runbook |

**An "observable network" is not automatically a "secure network."** High telemetry coverage must pair with live policy enforcement, verified workload identities, data protection, and owner-driven incident response.

## 24. Capstone Scenario: Checkout Loses Connectivity After a New NetworkPolicy

### 24.1. Context

Cluster **`lab-east`** runs:

~~~text
Namespace: web-lab
  frontend -> Service checkout.shop-lab:8080

Namespace: shop-lab
  checkout -> Service catalog.shop-lab:8080
  checkout -> Service payment.finance-lab:8443

Namespace: finance-lab
  payment -> external payment provider via egress gateway

DNS:
  CoreDNS / NodeLocal DNSCache per lab config
~~~

Previously, `checkout` worked fine. Platform rolls out **`default-deny-egress`** in `shop-lab`, paired with one allow rule permitting `checkout` → **`catalog` TCP/8080**. Right after deployment, `checkout` times out calling `payment`, and some Pods report DNS failures.

### 24.2. Simulated Observations

| UTC | Source | Event |
| --- | --- | --- |
| 09:00 | Kubernetes audit | NetworkPolicy `shop-lab/default-deny-egress` created |
| 09:01 | CNI policy | `checkout → catalog:8080` `FORWARDED` |
| 09:02 | App trace | `GET catalog` succeeded |
| 09:03 | DNS / app | Lookup for `payment.finance-lab` timed out |
| 09:03 | CNI policy | `checkout → resolver:53` `DROPPED` |
| 09:04 | CNI policy | `checkout → payment:8443` `DROPPED` when probing IP directly |
| 09:05 | Ingress | Client receives HTTP 504 on checkout workflow |

**This is a synthetic lab scenario**, not a live incident report. Flow schemas differ across CNI products.

### 24.3. Layer-by-Layer Root Cause Analysis

1. **09:00 policy change** provides temporal correlation, yet alone does not prove causality without drop verdicts.
2. **`catalog` `FORWARDED` + app trace** proves that allowed path functions properly.
3. **DNS resolver `DROPPED`** explains the `payment.finance-lab` lookup failure; DNS failure does not mean `payment` backend died.
4. **Direct `payment` TCP/8443 `DROPPED`** confirms the business dependency itself also lacks an egress allow rule.
5. **Ingress HTTP 504** reflects downstream symptom only; without CNI/app correlation it cannot identify which rule failed.

### 24.4. Controlled Remediation

Do not delete namespace default deny. Instead:

- Confirm **`payment`** is an approved dependency of `checkout`.
- Identify the live DNS resolver IP/namespace/port used by `checkout` (accounting for NodeLocal DNSCache vs. CoreDNS Pods).
- Add narrow **egress allow rules** for DNS and `payment` alongside matching ingress rules at the destination.
- Execute **positive** (`checkout → catalog`/`payment`/DNS) and **negative** (`checkout → admin`/`data` blocked) tests in the lab.
- Monitor CNI verdicts, app traces, and 5xx rates across canary rollout.
- Maintain policy revision records and rollback readiness.

### 24.5. Variant Making Triage Harder

Suppose at 10:00 `checkout` restarts and a `monitoring` Pod inherits its old IP. Querying **current Pod IP mappings** retroactively mislabels the 09:03 drop as "monitoring tried calling payment." Always key incident timelines on **Pod UID + event time**.

And if `checkout → payment` traverses a service mesh mTLS proxy, certificate/identity errors can still fail calls even after fixing NetworkPolicies. **Never stop triage at L3/L4 policy** if TLS or app failures persist.

### 24.6. Scenario Questions

1. Which evidence confirms DNS was blocked by NetworkPolicy rather than CoreDNS crashing?
2. Is HTTP 504 at ingress enough to blame an egress policy?
3. Why must you check **both `checkout`'s egress policy and `payment`'s ingress policy**?
4. With `default-deny-egress` on `shop-lab`, can `frontend` still call `checkout`?
5. Why does opening DNS UDP/TCP 53 require checking the actual resolver path instead of guessing a ClusterIP?
6. If Pod IPs recycle, which attributes prevent misattributing historical flows?
7. How can indentation mistakes widen a namespace + pod selector policy?
8. If `checkout → payment` shows `FORWARDED` yet mTLS fails, which logs come next?

**Guidance:** (1) CNI `DROPPED` on resolver flow correlated with app DNS timeouts; (2) no; (3) both sides must permit the flow when both Pods are isolated; (4) ingress rules govern inbound while `default-deny-egress` governs outbound from selected Pods (checking return/state semantics per CNI); (5) NodeLocal caches, `hostNetwork`, and CNI DNS paths vary; (6) Pod UID + valid timestamp; (7) splitting selectors into separate list items turns AND into OR; (8) mesh proxy/TLS handshake, cert/CA trust, and app authorization logs.

## 25. Review Questions and Reference Answers

**1. Why don't two regular containers inside one Pod get separate Pod IPs?**

Standard containers in the same Pod **share a single network namespace** and IP stack. Differentiating intra-Pod loopback callers requires process, socket, or app telemetry rather than Pod IPs.

**2. Why might `tcpdump` on a node NIC show only node IPs instead of Pod IPs?**

Cross-node Pod packets are often encapsulated inside VXLAN/Geneve overlays or translated via SNAT. Always check capture hooks, inner/outer headers, and CNI datapaths.

**3. Is a Kubernetes Service IP always the final TCP socket destination?**

No. A `ClusterIP` is usually a **logical VIP** translated by `iptables`/IPVS/eBPF to backing Pod endpoints; capture pre-/post-NAT and EndpointSlice mappings with timestamps.

**4. Why shouldn't investigators attribute old flows using current live Pod IP mappings?**

Pod IPs are recycled rapidly. Always correlate via **Pod UID, cluster, valid timestamp window, and workload owner**.

**5. Does a flow verdict of `FORWARDED` prove an HTTP request succeeded?**

No. It only proves the packet cleared **one observation/enforcement point**; TLS handshakes, app authZ, databases, or backends can still fail.

**6. Does HTTP 403 indicate a NetworkPolicy drop?**

No. HTTP 403 is emitted at L7 by apps, gateways, or meshes after L3/L4 packets succeeded.

**7. What goes wrong when a NetworkPolicy exists in Kubernetes yet the CNI ignores it?**

The policy provides zero enforcement. Verify CNI feature support and confirm with live **deny** tests.

**8. Why check both ingress and egress policies for Pod-to-Pod flows?**

When source and destination are isolated by policies, both **source egress** and **destination ingress** must permit the flow.

**9. How does placing `namespaceSelector` and `podSelector` in one `from` entry differ from two separate `from` entries?**

Same entry creates **AND** (matching Pods inside matching namespaces); separate entries create **OR**, potentially widening access far past intent.

**10. Do CNI flow logs replace Kubernetes audit logs?**

No. Flow logs capture the data plane; Kubernetes audit logs capture control-plane mutations such as who edited a NetworkPolicy or Deployment.

**11. Do Cilium/Hubble or eBPF decrypt all HTTPS automatically?**

No. L7 visibility requires explicit proxy or library instrumentation with permissions; raw network hooks observe TLS ciphertext and metadata.

**12. Why doesn't "zero DNS logs" prove a container never reached the Internet?**

Caches, external resolvers, DoH/DoT, proxies, and hardcoded direct IPs bypass monitored cluster DNS logs.

**13. Can one public NAT IP identify which Pod initiated an outbound call?**

No. Correlate **historical NAT mappings**, source Pod UIDs, and 5-tuples—especially across shared gateways.

**14. Why can service mesh telemetry count a single request multiple times?**

The same transaction crosses `app → local proxy`, `proxy → remote proxy`, and `remote proxy → app` hooks; deduplicate and label by exact `observation_point`.

**15. Does a `hostNetwork` Pod appear on a standard CNI Pod `veth`?**

No. It uses the host network stack and requires host/process-level telemetry or specialized sensors.

**16. Can traffic over secondary interfaces / SR-IOV skip default CNI monitoring?**

Yes, depending on plugins/drivers. Always inventory every interface and verify enforcement/telemetry coverage per NIC.

**17. Which signals separate network timeouts from an overloaded application?**

DNS lookups, endpoint readiness, TCP handshakes/retransmits, policy verdicts, mesh TLS logs, HTTP/gRPC statuses, distributed traces, and backend resource metrics.

**18. Why aren't large backup transfers automatically data exfiltration?**

Confirm byte directionality, job schedules, approved destinations, app data-access logs, and permissions—byte volume alone proves no unauthorized access.

**19. Why does tracking only connection counts miss resource-heavy workloads?**

Single persistent HTTP/2 or gRPC connections carry huge payloads and thousands of RPCs; track bytes, latency, concurrency, and L7 metrics.

**20. If collectors go silent and alerts drop to zero, did security improve?**

No. Monitor **collector health, dropped buffers, ingest lag, and coverage**—silence frequently signals telemetry failure.

**21. Why avoid full PCAPs or raw HTTP headers by default for all Pods?**

They leak credentials, tokens, and PII while exploding cost. Prefer scoped metadata, redaction, RBAC, and bounded retention.

**22. Is an automatically generated service graph ready to copy straight into NetworkPolicy allowlists?**

No. Observed traffic can include rogue flows, experiments, retries, or NAT artifacts. Owners must validate real dependencies first.

**23. Does a TCP `RST` always mean a firewall blocked the connection?**

No. Target processes, proxies, or closed ports also emit `RST`s; verify reset origin and correlated logs.

**24. What context belongs in a "Pod A scanning multiple ports" alert?**

Pod UID and owner, distinct destination ports/identities over time, policy verdicts, approved scanner lists, recent deploys, process/runtime events, and traversed network paths.

**25. Why can't NetworkPolicy ingress/egress replace API authorization?**

NetworkPolicy governs L3/L4 reachability (plus vendor extensions), whereas APIs must authenticate callers and authorize every resource/tenant action.

## 26. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Every container inside a Pod gets its own IP." | Standard containers in one Pod share one network namespace and Pod IP. |
| "Reaching a Service VIP proves which backend IP handled it." | Endpoint selection and NAT mappings must be correlated. |
| "Node NIC flows always show real Pod IPs." | Overlays and SNAT obscure inner Pod identities. |
| "Pod IP is a durable security identity." | IPs recycle; key off Pod UID, workload owner, timestamps, and workload identity. |
| "Every container flow crosses a Linux bridge." | CNIs use routing, eBPF, tunnels, hardware offload, and diverse datapaths. |
| "Having a NetworkPolicy object means CNI is blocking traffic." | Verify plugin support, selectors, and live enforcement. |
| "Default-deny ingress blocks outbound egress." | Ingress and egress are configured independently. |
| "One deny policy overrides overlapping allow policies." | Native NetworkPolicy unions allow rules; inspect all matching policies. |
| "CNI `FORWARDED` equals HTTP 200." | Network verdict differs from TLS, authZ, and app outcomes. |
| "HTTP 403 means NetworkPolicy dropped it." | HTTP 403 is an L7 response; NetworkPolicy drops packets before L7. |
| "One flow record equals one HTTP request." | Persistent sockets, HTTP/2, and gRPC multiplex many requests per flow. |
| "One `tcpdump` on one NIC captures the whole cluster." | Multiple namespaces, overlays, secondary NICs, and offloads split traffic. |
| "Running an eBPF agent automatically sees plaintext HTTPS." | Visibility requires exact TLS hooks/proxies and permissions. |
| "Service meshes observe 100% of workload traffic." | Bypasses, exempted ports, ambient modes, and unsupported protocols create gaps. |
| "Enabling mTLS authorizes every user API call." | Service authentication differs from end-user resource authorization. |
| "No CoreDNS logs means zero DNS activity." | Caches, DoH/DoT, alternate resolvers, and direct IPs bypass CoreDNS. |
| "One public NAT IP maps 1:1 to one Pod." | Hundreds of Pods can share one NAT IP; use temporal NAT correlation. |
| "Spiking outbound bytes equals data theft." | Verify direction, schedules, destinations, and app data audits. |
| "A Pod calling a new endpoint is automatically an attack." | Deploys, scaling, and new features legitimately shift edges. |
| "Flow logs replace Kubernetes audit logs." | Data-plane vs. control-plane logs capture distinct facts. |
| "Having metric counts makes sensor health checks optional." | Drops, sampling, and restarts silently skew counts. |
| "Capturing maximum detail everywhere makes systems safer." | Over-collection leaks secrets, breaches privacy, and strains storage/CPU. |
| "Deleting NetworkPolicies is the fastest fix for timeouts." | Drops trust boundaries; diagnose DNS, policy, routing, and TLS instead. |
| "Auto-generated dependency maps equal least privilege." | Validate business necessity and uncover flows hidden by sampling. |

## 27. Summary

**Container traffic observability** reconstructs network activity from **actual datapaths and verified workload identities**, never raw IPs and ports alone. Across Kubernetes and containers, packets cross **namespaces, `veth` pairs, CNIs, Service NATs, overlays, host NICs, gateways, and service meshes**—where every hook reveals just one slice.

Reliable architectures unite:

- **CNI/eBPF flow logs and policy verdicts** showing L3/L4 enforcement.
- **Time-aligned Kubernetes Pod/EndpointSlice/audit events** binding Pod UIDs, owners, revisions, and Service mappings.
- **DNS, cloud NAT, ingress/mesh L7 logs, and app traces** exposing hostnames, business requests, TLS, and authZ.
- **Technical metrics (RTT, drops, retransmits, `conntrack`, DNS, pipeline health)** separating outages from attacks.
- **Privacy, RBAC, sampling/retention, log integrity, and incident runbooks** keeping telemetry from turning into a vulnerability.

Within **SECURITY_NETWORK_SECURITY**, these observables anchor **segmentation, firewalls, NAC, IDS/IPS, DNS protection, VPNs, cloud/workload defense, and intrusion forensics**. Always start with the question at hand, prove **your sensor sits on the real datapath**, correlate identities over accurate timestamps, and only then decide what policy or deeper telemetry belongs next.

### References and Further Reading

- **Kubernetes Documentation — Services, EndpointSlices, DNS for Services and Pods:** logical service routing, endpoints, and internal naming.
- **Kubernetes Documentation — Network Policies:** selectors, ingress/egress isolation, and CNI support requirements.
- **Kubernetes Documentation — Pod Lifecycle, Pod Networking, and Audit:** Pod identity/lifecycles, networking models, and audit APIs.
- **Kubernetes Documentation — Debugging Services and Debugging Pods:** sanctioned triage workflows for non-connecting Pods/Services.
- **Container Network Interface (CNI) Specification:** plugin architecture and container networking execution.
- **Linux Kernel Documentation — Network namespaces, `veth`, traffic control, eBPF, and `conntrack`:** Linux datapath internals and hooks.
- **Cilium / Hubble Documentation:** eBPF datapaths, flow observability, identities, and policy verdicts by version.
- **Calico Documentation:** network policy enforcement and flow-log capabilities by edition/mode.
- **Istio, Linkerd, and deployed service mesh docs:** mTLS workload identities, access logs, proxy/ambient datapaths, and caveats.
- **OpenTelemetry Documentation:** traces, metrics, logs, Collectors, and resource schemas.
- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** encrypted transport and handshakes.
- **RFC 9110 / RFC 9113:** HTTP semantics and HTTP/2 multiplexing separating requests from connections.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** documentation IP blocks used for examples.
- **NIST SP 800-207 — Zero Trust Architecture:** combining network controls with per-resource identity and authorization.
- **OWASP Kubernetes Security Cheat Sheet:** hardening, RBAC, segmentation, and container/cluster controls.
- **CNI, cloud flow-log, and service-mesh documentation matching your deployed versions:** exact datapaths, schemas, sampling, caveats, and enforcement behavior.
