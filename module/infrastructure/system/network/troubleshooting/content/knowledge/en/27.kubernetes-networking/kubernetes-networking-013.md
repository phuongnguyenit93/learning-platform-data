# Troubleshooting Overlay MTU and Dual-Stack Issues in a Cluster

An application inside Kubernetes calls an internal Service very quickly for small requests, yet a 200 KiB upload or a TLS handshake carrying a large certificate hangs. Pods on the same node communicate fine; Pods on **two different nodes** fail. The operations team sees `mtu 1500` on the physical NIC, a default ping succeeds, and CoreDNS returns the right address, so they consider raising timeouts or turning off NetworkPolicy. That is not yet a diagnosis: **an overlay adds headers that reduce usable MTU**, ICMP *Packet Too Big* messages may be filtered, or one IPv6 address family in a dual-stack cluster is configured or routed differently from IPv4.

This lesson belongs to the **Kubernetes** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to measure and interpret the **Pod → node → overlay/tunnel → underlay → node → Pod/Service** path, recognize MTU/Path MTU Discovery (PMTUD) faults and IPv4/IPv6 asymmetries, and correlate IP, route, TCP, ICMP, TLS, HTTP/gRPC, packet captures, and logs before changing configuration. No single MTU value or CNI command fits every cluster.

> **Practice and safety scope:** Names like `shop`, `web-abc`, `api-xyz`, `orders`, interfaces `eth0`/`ens192`, Pod IPs `10.244.1.21`, `10.244.2.33`, IPv6 `fd00:10:244:1::21`, and ClusterIP `10.96.40.15` are all **hypothetical examples**. `192.0.2.10`, `198.51.100.20`, and `2001:db8::/32` are documentation ranges. Run only observation commands in authorized clusters/namespaces. Never run `kubectl apply/patch/delete`, raise MTU, alter MSS, disable ICMP, turn off firewalls, switch CNI, or launch privileged debug Pods without approval and a rollback plan. Packet captures and logs can expose addresses, tokens, or payloads.

## 1. Learning Objectives and the First Four Questions

After this lesson, you can:

1. Distinguish **interface MTU**, **underlay path MTU**, **overlay/tunnel overhead**, **Pod MTU**, and **TCP MSS**.
2. Compute usable MTU using a header budget for a hypothetical VXLAN/Geneve scenario; explain why `1450` cannot be assumed blindly for every cluster.
3. Interpret **IPv4 DF/Fragmentation Needed**, **IPv6 Packet Too Big**, and **PMTUD/PLPMTUD**, distinguishing filtered ICMP from routing/firewall or application faults.
4. Test **Pod same-node**, **Pod cross-node**, **Pod → ClusterIP Service**, and **Pod → external address** segments to pinpoint the first hop where symptoms diverge.
5. Inspect `ip link`/`ip route`, node routes/interfaces, Pod MTU, CNI/overlay mode, packet sizes/DF, and TCP retransmissions in the exact namespace.
6. Verify dual-stack across **node, Pod, Service, EndpointSlice, DNS A/AAAA, CNI, and NetworkPolicy**, without mistaking a Service having IPv6 for every Pod having IPv6.
7. Troubleshoot IPv4 succeeding while IPv6 fails, large-packet-only failures, inter-node-only failures, and Service-VIP-only failures.
8. Write reports containing **evidence, measurement bounds, limitations, falsification checks, and verification plans** instead of guessing network changes.

Before capturing packets, answer:

- **Which hop fails?** Same-node Pod→Pod, cross-node Pod→Pod, Pod→Service, or Pod→Internet?
- **Which exact IP family?** IPv4, IPv6, or does the client receive both A/AAAA yet pick an unworking family?
- **At what size do errors begin?** Small payloads succeeding while large ones time out suggests PMTU, though not as sole proof.
- **What encapsulation does the real datapath use?** VXLAN, Geneve, IP-in-IP, WireGuard, IPsec, direct routing, cloud VPC, or a combination of layers?

~~~mermaid
flowchart LR
    C["Source Pod\neth0 / route / DNS"] --> V["veth / CNI datapath\nNetworkPolicy"]
    V --> T["Overlay encapsulation\nVXLAN/Geneve/tunnel if present"]
    T --> U["Underlay Node A → Node B\nNIC, gateway, fabric MTU"]
    U --> D["Decapsulation\nCNI / service dataplane"]
    D --> P["Target Pod\nTCP/UDP/TLS/HTTP"]
    U -. "ICMP Fragmentation Needed / IPv6 PTB" .-> C
~~~

The diagram is a conceptual model. With **direct routing/eBPF/cloud-native Pod routing**, there may be no VXLAN/Geneve, and ICMP PMTU feedback may be handled at the tunnel endpoint/node before reaching the Pod. Never treat the figure as the literal physical topology of every cluster.

## 2. How MTU, Path MTU, MSS, and Packet Size Differ

An interface's **MTU (Maximum Transmission Unit)** is the maximum IP packet size configured for transmission on that interface, typically **excluding** Ethernet header/FCS/preamble. **Path MTU** is the largest IP packet able to cross the **entire path** without fragmentation at the layer considered. **TCP MSS** is the maximum TCP payload per segment per advertisement/negotiation, bounded by IP/TCP headers and PMTU mechanisms.

| Term | Example | Do not misinterpret as |
| --- | --- | --- |
| **Underlay NIC MTU** | Node `ens192 mtu 1500` | Pod path MTU is definitely 1500 |
| **Overlay interface/Pod MTU** | Pod `eth0 mtu 1450` | Every packet carries up to 1450 bytes of **app data** |
| **Underlay path MTU** | Between two nodes across physical fabric is 1500 | True for every node-pair, VPN, and Internet path |
| **Overlay overhead** | Outer IP/UDP/VXLAN/inner Ethernet headers | One fixed constant across all CNIs and IP families |
| **TCP MSS** | IPv4/TCP without options, MTU 1450 → baseline MSS 1410 | TLS records/HTTP bodies are sent unsegmented as 1410 |
| **Application payload** | HTTP POST 200 KiB | A single unsegmented 200 KiB IP packet |
| **GSO/TSO/GRO** | Host capture displays large logical segments | Real wire carries frames as huge as the host pcap |

### 2.1. Usable MTU Formula

For a simple encapsulated datapath:

\[
\mathrm{MTU}_{\text{inner, max}} \leq
\mathrm{PMTU}_{\text{outer path}} -
\mathrm{encapsulation\ overhead}
\]

**Overhead must reflect the real path**: outer IPv4/IPv6, UDP, VXLAN/Geneve, inner Ethernet, tunnel security headers, options, additional encapsulation, and CNI/provider constraints. If the uplink NIC is 9000 yet an intermediate router/hop allows only 1500, use the **actual underlay path MTU**, not the NIC's 9000.

### 2.2. Baseline VXLAN Example with Outer IPv4/IPv6

Assume **baseline VXLAN with no options or extra encapsulation**, carrying an inner Ethernet frame. In standard IP MTU budgeting:

| Component | Outer IPv4 | Outer IPv6 |
| --- | ---: | ---: |
| Outer IP header (no extensions/options) | 20 B | 40 B |
| UDP header | 8 B | 8 B |
| VXLAN header | 8 B | 8 B |
| Inner Ethernet header (no VLAN tag) | 14 B | 14 B |
| **Approximate total overhead** | **50 B** | **70 B** |

With **underlay PMTU = 1500 B**:

\[
\mathrm{inner\ MTU}_{\text{outer IPv4 VXLAN}}
\approx 1500 - (20+8+8+14)=1450\ \mathrm{B}
\]

\[
\mathrm{inner\ MTU}_{\text{outer IPv6 VXLAN}}
\approx 1500 - (40+8+8+14)=1430\ \mathrm{B}
\]

This is an **arithmetic model to illustrate the mechanism**, not a mandate that every CNI sets Pod MTU to 1450/1430. Some paths add VLANs, Geneve options, encryption, nested tunnels, or VPNs, or use IP-in-IP/direct routing; Docker/Kubernetes networking also have varying fragmentation/GSO behaviors. For Geneve, baseline overhead resembles VXLAN's 8-byte header, yet **variable options** mean 50/70 alone does not suffice.

### 2.3. MTU Budget and TCP MSS

Suppose Pod IPv4 `eth0 mtu 1450`, TCP without IP options, counting a 20 B IP header + 20 B baseline TCP header:

\[
\mathrm{MSS}_{\mathrm{IPv4,\ baseline}}
\approx 1450 - 20 - 20 = 1410\ \mathrm{B}
\]

Suppose Pod IPv6 `eth0 mtu 1450`, with a 40 B IPv6 header and 20 B baseline TCP header:

\[
\mathrm{MSS}_{\mathrm{IPv6,\ baseline}}
\approx 1450 - 40 - 20 = 1390\ \mathrm{B}
\]

TCP options and extension headers vary per-segment overhead; offloading can make host captures display oversized logical segments. The MSS advertised in SYN reflects the interface/local route at handshake time and adjusts later via PMTU/stack behavior. **Never cite `MSS=1410` alone as proof that end-to-end outer PMTU is healthy**, since nested tunnels or underlay hops can still impose a smaller path MTU.

## 3. Kubernetes Network Path: Overlay or Direct Routing?

The Kubernetes network model requires cluster-configured Pods to communicate across CNI/infrastructure-provisioned networking. However, **Kubernetes does not require every CNI to use the same overlay**.

| Datapath | Typical model | MTU questions to ask |
| --- | --- | --- |
| **VXLAN** | Inserts UDP/VXLAN headers between nodes; inner Ethernet/IP | What is the outer family, underlay PMTU, and has Pod MTU deducted overhead? |
| **Geneve** | Tunneling with extensible headers/options | Are Geneve options, added security, or extra encapsulation used? |
| **IP-in-IP** | Inner IP encapsulated inside outer IP | What are outer IPv4/IPv6, routing, DF, and PMTUD behavior? |
| **WireGuard/IPsec** | Encryption/tunnel layer per CNI/service | Does security overhead reduce inner MTU further? |
| **Direct/native routing** | Routes Pod CIDR across nodes/cloud fabric without VXLAN-like overlay | Does the real underlay know Pod CIDR routes; are host firewalls/ENIs/MTUs uniform? |
| **Cloud provider CNI** | Pod IP/ENI, overlay, or hybrid depending on plugin | VPC fabric limits, jumbo frames, security groups/NAT, and IPv6 support? |
| **Service proxy/eBPF** | Maps Service VIP to backend via policy/dataplane | Does the Service path differ from direct PodIP in NAT, tunnel, or backend path? |

CNIs such as Flannel, Calico, Cilium, or cloud CNIs support **multiple modes** depending on version and config. Do not deduce “cluster uses Cilium, so it must be VXLAN” or “Calico must be IPIP”. Check **official configuration and runtime state you are authorized to read**, then verify packets/counters along the live path.

### 3.1. What Does Same-Node Success, Cross-Node Failure Suggest?

Two Pods on the same node can traverse veth/bridge/local eBPF datapaths without **touching the inter-node underlay**. When Pods sit on two nodes, packets may traverse tunnels/physical NICs, routers, security groups, and underlay MTUs. If cross-node fails only on large packets, prioritize **overlay overhead/PMTU**, while still checking:

- NetworkPolicy or CNI policy differing by node or namespace.
- Wrong node route, blocked IPIP/VXLAN/Geneve UDP ports, firewall/ACL, or unhealthy tunnel peer.
- Underlay path between a **specific node pair** having smaller MTU due to VPN/peering/cloud fabric.
- Stateful firewall/NAT returning ICMP or ACKs to the wrong node, mimicking a PMTUD black hole.
- App/proxy/LB picking a different backend when the client sits on another node—not the same TCP 5-tuple.

### 3.2. Pod → Service Path Need Not Match Direct PodIP

When a client calls **Service ClusterIP:port**, the dataplane can choose any backend Pod, apply NAT/load balancing, and enforce traffic policies. Calling **PodIP:targetPort** directly tests a specific backend. Comparing both helps isolate the Service proxy from the overlay/CNI, yet you **must know which Pod was picked and which node hosts it** before blaming the overlay. Sidecars/mTLS or Ingress can introduce another TCP/TLS hop.

## 4. PMTUD: Why Small Pings Work While Large TLS/HTTP Hangs

When a sender emits a packet exceeding a hop's path MTU, the expected mechanism signals the sender path to shrink packet size. However, signal types and fragmentation rules **differ between IPv4 and IPv6**.

### 4.1. IPv4: DF and ICMP Fragmentation Needed

In IPv4, intermediate routers may fragment packets **if protocol/config allows and DF is unset**; if the packet exceeds outgoing MTU with **Don't Fragment (DF)=1**, the router normally drops it and sends **ICMP Destination Unreachable, type 3 code 4: Fragmentation Needed and DF set** (per RFC 1191 and related implementations), ideally including next-hop MTU. Firewalls may block return ICMP, leaving the sender without PMTU feedback.

~~~text
Pod sends IPv4 TCP packet with DF (e.g., inner 1450 B)
  -> node wraps outer IPv4 VXLAN, adding 50 B
  -> real underlay path allows only 1460 B
  -> encapsulated 1500 B packet exceeds path
  -> requires PMTU/ICMP handling or smaller inner size

If ICMP feedback is filtered and TCP keeps sending oversized segments:
  -> SYN and small packets get through
  -> large DATA/TLS drops, causing retransmissions/timeouts
  -> symptom suggests a PMTU black hole
~~~

**Do not treat every large-packet failure as blocked ICMP.** Nodes can drop locally for egress MTU, CNIs may mishandle tunnel PMTUD, custom outer DF policies may drop, firewalls may drop fragments, or the server app may stall reading. Captures/counters are needed to verify how far packets get.

### 4.2. IPv6: Routers Do Not Fragment; ICMPv6 Packet Too Big

IPv6 routers **do not fragment packets in flight** like IPv4. When a packet exceeds next-hop MTU, the router drops it and sends **ICMPv6 Packet Too Big (type 2)** to the source; the source must reduce packet size or fragment at the endpoint appropriately. ICMPv6 PTB is vital to PMTUD (RFC 8200/8201).

Every IPv6 link requires a **minimum MTU of 1280 B** under IPv6. Overlays/tunnels must ensure the IPv6 path can carry required datagrams; blindly subtracting 70 B from a 1280 underlay to claim “Pod IPv6 MTU 1210” is flawed reasoning. Depending on stack and tunnel, solutions may require **outer fragmentation at source, larger underlay MTU, lower overhead, or another PMTU handling design**.

**Do not block all ICMPv6 thinking it is just “ping”**: Neighbor Discovery, Packet Too Big, and control errors are core to IPv6 operation. Check actual NetworkPolicy/CNI/node firewalls and ICMPv6 policies rather than opening traffic indiscriminately.

### 4.3. Classical PMTUD vs. Packetization Layer PMTUD

- **Classical PMTUD** relies on ICMP/ICMPv6 feedback to learn where packet size must drop.
- **Packetization Layer PMTUD (PLPMTUD)** and **Datagram PLPMTUD (DPLPMTUD)** probe sizes at transport/packetization layers, avoiding complete reliance on ICMP in some protocols/stacks. Whether it applies depends on application/kernel/transport; **do not assume every TCP, UDP, or QUIC stack uses the same algorithm**.
- **TCP MSS clamping** is sometimes applied at tunnels/gateways to cap TCP segments; it **does not automatically fix UDP, QUIC, ICMP, or other datagrams**. A working TCP connection after MSS clamping does not prove all overlay protocols have valid PMTU.
- **TLS records** may exceed MTU while TCP segments them; failures arise when segments exceed the **actual path MTU**, not because a large TLS certificate sends a single giant IP packet.

### 4.4. PMTU Black-Hole Signals to Watch For

| Evidence | Why consistent with PMTU? | Counter-evidence / limitations |
| --- | --- | --- |
| TCP SYN/SYN-ACK succeed; large DATA retransmits | Handshake uses small packets; large DATA exceeds MTU | Receiver/app stalls or congestion also cause retransmits |
| DNS and default ping pass, yet HTTPS large page hangs | Small packets traverse path | Independent TLS/application bugs also hang |
| Same-node OK, cross-node fails on large packets | Cross-node traverses overhead-adding tunnel/underlay | CNI policies/node firewalls also differ |
| Outer ICMP Frag Needed or ICMPv6 PTB observed | Explicit path signal to shrink size | Must match exact source/flow, MTU value, and hop |
| Source sees no PTB while underlay logs sending it | ICMP return path blocked or misrouted | Source capture dropped packets or used wrong filter |
| Fails only between one node pair | Underlay path MTU may differ | Node placement and policies also differ |
| Lowering MSS in an authorized test makes requests pass | Suggests smaller segments help | Does not pinpoint failing hop without captures/counters |

## 5. Start with Kubernetes Topology and Evidence, Not Editing MTU

Before sending probes, verify the **exact cluster, namespace, source, destination, Pod IPs, and node placement**. A recreated Pod changes IP/node; a Service may pick a different backend on the next attempt.

~~~bash
# Read current context only; do not switch clusters casually:
kubectl config current-context
kubectl version

# List source/target Pods and the nodes running them:
kubectl -n shop get pods -o wide
kubectl -n shop get pod web-abc -o yaml
kubectl -n shop get pod api-xyz -o yaml

# Check node addresses and Kubernetes-reported Pod CIDRs:
kubectl get nodes -o wide
kubectl get nodes -o yaml
~~~

**Warning:** `kubectl get nodes -o yaml` can be very long and contain internal labels/metadata; extract only needed fields when sharing. `Node.spec.podCIDRs` and `Node.status.addresses` reflect control-plane state and **do not by themselves prove actual CNI routes/tunnels exist**. Multi-attachment clusters (Multus) require checking the actual interface and NetworkAttachmentDefinition within permissions rather than assuming from `status.podIP`.

### 5.1. Using JSONPath to Extract Pod IPs, Node, and Host IP

~~~bash
# Source Pod IP, all IP families if present:
kubectl -n shop get pod web-abc \
  -o jsonpath='{.status.podIP}{" "}{.status.podIPs}{"\n"}'

# Target Pod IP, nodeName, and hostIP:
kubectl -n shop get pod api-xyz \
  -o jsonpath='{.status.podIP}{" "}{.spec.nodeName}{" "}{.status.hostIP}{"\n"}'

# Node Pod CIDRs (may be empty or CNI-dependent):
kubectl get node worker-1 -o jsonpath='{.spec.podCIDRs}{"\n"}'
~~~

`worker-1` and Pod names are illustrative. In dual-stack, `status.podIPs` can list **two IPs**; `status.podIP` shows only one primary address and cannot prove host/Pod is single-stack. Some CNIs/clouds do not populate `spec.podCIDR` in simple routed style; empty fields are not automatically errors.

### 5.2. Checking the Service and Actual Selected Endpoints

~~~bash
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
kubectl -n shop get pods -l app=orders -o wide --show-labels
~~~

Record **Service ClusterIPs (IPv4/IPv6), `ipFamilies`, `ipFamilyPolicy`, selector, port/targetPort, EndpointSlice `addressType`, addresses/ports/conditions**, and backend nodes. Service DNS A/AAAA does not prove all matching endpoints are ready. When testing cross-node, ideally use both a **verified target PodIP** and a Service probe to separate the Service dataplane from the overlay/CNI.

### 5.3. Build an A/B Measurement Matrix Before Diving Deep

| From source Pod | Destination | IP family | Question answered |
| --- | --- | --- | --- |
| Pod A node 1 | Pod B **same node 1** | IPv4 | Local datapath avoiding cross-node underlay |
| Pod A node 1 | Pod C **node 2** | IPv4 | Cross-node tunnel/underlay routing |
| Pod A node 1 | Pod B **same node 1** | IPv6 | Local IPv6 CNI/ND/policy |
| Pod A node 1 | Pod C **node 2** | IPv6 | Cross-node IPv6 underlay/overlay and return path |
| Pod A | Service ClusterIP v4/v6 | Each family | DNS/Service selection + backend path |
| Pod A | Design-intended external IP | Each family | Egress gateway/NAT/VPN/cloud firewall/PMTU |

Do not compare **A calling Pod B** against **A calling Service picking Pod C** and blame MTU: the two tests may hit different backends, nodes, and policies. Test the **same service/host/port and backend** where possible to minimize confounding variables.

## 6. Checking MTU and Routes Inside the Pod Namespace

Kubernetes does not guarantee container images ship `ip`, `ping`, `tracepath`, or `ss`. For Pods with tools and authorization, start with **read-only** commands:

~~~bash
# Interfaces and MTU inside the source Pod namespace:
kubectl -n shop exec pod/web-abc -- ip -br link show
kubectl -n shop exec pod/web-abc -- ip -d link show
kubectl -n shop exec pod/web-abc -- ip -br address show

# Real route lookup to destination IP, per family:
kubectl -n shop exec pod/web-abc -- ip -4 route get 10.244.2.33
kubectl -n shop exec pod/web-abc -- ip -6 route get fd00:10:244:2::33

# Routing tables and source IP selection:
kubectl -n shop exec pod/web-abc -- ip -4 route show
kubectl -n shop exec pod/web-abc -- ip -6 route show
~~~

Example output:

~~~text
Pod web-abc:
  eth0@if123: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1450
  inet  10.244.1.21/24
  inet6 fd00:10:244:1::21/64

ip -4 route get 10.244.2.33:
  10.244.2.33 via 10.244.1.1 dev eth0 src 10.244.1.21

ip -6 route get fd00:10:244:2::33:
  fd00:10:244:2::33 via fe80::1 dev eth0 src fd00:10:244:1::21
~~~

This is **simulated output**; actual prefixes/gateways depend on CNI. `mtu 1450` on `eth0` proves only the interface's configured MTU at check time; **it does not prove the outer path has 1500 PMTU**. `ip route get` shows kernel-expected route/source, **not TCP listener, tunnel health, or return path**.

### 6.1. If `ip` Is Missing from the Image

- Do not treat `exec: "ip": executable file not found` as a network failure.
- Prefer app health/metrics, `kubectl get/describe`, and organization-supported host/CNI observability.
- Debug containers/`kubectl debug`, `nsenter`, or node captures may require higher RBAC, security policies, and alter observation context; **never create privileged Pods, alter securityContext, or mount host namespaces** without authorization.
- In multi-container Pods, containers **share one network namespace**, yet you still must identify which app/sidecar process actually handles traffic.

### 6.2. Comparing Pod and Node MTUs

On an authorized Linux node:

~~~bash
# Run in an authorized terminal/node, not inside random Pods:
ip -br link show
ip -d link show
ip -4 route get 192.0.2.10
ip -6 route get 2001:db8::20

# If the exact datapath interface is known, check counters:
ip -s link show dev ens192
~~~

A node may show `ens192 mtu 1500` alongside tunnel `vxlan.calico`/`flannel.1`/`cilium_vxlan` or another tunnel name (**common examples only, not guaranteed present**). Determine the real CNI mode before reading. If the outer route to node B **uses another NIC/VPN**, `ens192`'s MTU may be irrelevant.

### 6.3. A Packet Can Be Constrained in Multiple Places

~~~text
Pod eth0 MTU           1450
CNI tunnel inner MTU   1450 (hypothetical)
Node A physical MTU    1500
Gateway underlay PMTU  1480 (due to secondary VPN path, hypothetical)
Node B physical MTU    1500

Outer IPv4 VXLAN overhead 50:
  inner 1450 + 50 = 1500 > underlay PMTU 1480
  safe inner per baseline calculation must be <= 1430
~~~

In this example, looking only at **both node NICs showing MTU 1500** misses the **1480** VPN/peering hop. Nested tunnels or IPv6 outer encapsulation alter overhead further. Arithmetic provides **hypothesis bounds**; inspect CNI encapsulation/DF/fragmentation, ICMP, and real packets before concluding where packets drop.

## 7. Probing Packet Sizes with `ping` and `tracepath`: Conditions and Limits

Default `ping` sends small packets, so passing **does not confirm large PMTU**. When authorized to test, step **sizes upward gradually**, keeping source/destination/interface/family constant and interpreting sizes per IP headers. Note that `ping -s` sets **ICMP payload size**, not total IP datagram size.

### 7.1. IPv4 on Linux: payload + 8 + 20

For **IPv4 without options**, the ICMP Echo header is 8 B and IPv4 header is 20 B. To probe a local 1450 IP MTU boundary:

\[
\mathrm{IPv4\ datagram}=\mathrm{ICMP\ payload}+8+20
\]

\[
1450 = 1422+8+20
\]

~~~bash
# Example on host or container with iputils ping supporting -M do:
# Target must be an authorized Pod IP that responds to ICMP.
ping -4 -c 3 -W 2 -M do -s 1200 10.244.2.33
ping -4 -c 3 -W 2 -M do -s 1400 10.244.2.33
ping -4 -c 3 -W 2 -M do -s 1422 10.244.2.33
~~~

With `-M do` on **Linux iputils**, the probe requests appropriate IPv4 DF/PMTUD handling. Specific flags/support vary across BusyBox, distros, and ping versions; **do not assume universal OS support**. Never raise payloads to trigger floods or uncontrolled fragmentation. `1422` totals **1450** without IP options in this example, **not necessarily the end-to-end path limit** if kernel/CNI/protocols handle encapsulation/fragmentation differently.

If `-s 1423` on an MTU-1450 interface with DF reports `message too long, mtu=1450` **right at the source**, that is **local MTU validation**—it does not prove any remote underlay hop received packets. Conversely, missing echo replies alone do not indicate MTU (ICMP policy, CPU, rate limits, or silent hosts can also drop echoes).

### 7.2. IPv6: payload + 8 + 40 (No Extension Headers)

~~~bash
# IPv6 echo payload probing low and near limit, per ping implementation.
ping -6 -c 3 -W 2 -s 1200 fd00:10:244:2::33
ping -6 -c 3 -W 2 -s 1402 fd00:10:244:2::33
~~~

With a 40 B IPv6 header and 8 B ICMPv6 Echo header, payload `1402` creates a **1450 B** IP packet without extension headers. Not every IPv6 `ping` shares identical `-M`/DF semantics; many systems delegate IPv6 PMTUD to the kernel. When replies are absent, check **ICMPv6 Packet Too Big**, routing, policy, and Echo Reply return paths instead of immediately claiming “IPv6 MTU is wrong”.

### 7.3. What Does `tracepath` Help With?

~~~bash
# If image includes tracepath and namespace/ACLs allow:
tracepath -n 10.244.2.33
tracepath -6 -n fd00:10:244:2::33

# From node, test underlay PMTU between known, authorized node IPs:
tracepath -n 192.0.2.10
tracepath -6 -n 2001:db8::20
~~~

`tracepath` can display `pmtu` per route/hop when appropriate feedback arrives. **Seeing no reported pmtu** does not prove all sizes pass; ICMP/UDP firewalls, routing/tunnels, and permissions can constrain visibility. `tracepath` toward a **PodIP** does not necessarily reflect the outer underlay path; verifying encapsulation requires knowing node IPs/encapsulation routes and measuring on the right underlay leg.

### 7.4. Picking Test Sizes Under the Right Conditions

| Probe size | Finding supported | Does NOT prove |
| --- | --- | --- |
| 56 B echo passes | Target replies to small ICMP on that path | Large TCP/gRPC packets or valid PMTU |
| IPv4 DF with 1422 B payload passes | 1450 B datagrams traverse path under ping conditions | 200 KiB HTTP body will always succeed |
| Local `Message too long` | Source kernel knows local/route MTU is smaller than requested | A remote router dropped packets |
| ICMP Frag Needed/PTB shows MTU | Some hop/tunnel asks to reduce size | That hop is sole cause without other policies |
| Echo times out at all sizes | ICMP filtering/route/host down also possible | MTU is definitely wrong |
| IPv4 passes, IPv6 fails at same payload | Family/path divergence worth investigating | IPv6 necessarily lacks MTU; may be route/policy/DNS |

**Always log precisely:** shell/host namespace, tool version, IP family, source/destination, payload size, DF behavior, verbatim errors, timestamp, and node placement. Pings from two different locations are not equivalent comparisons.

## 8. Packet Capture: Finding PMTU ICMP and Where Packets Vanish

`tcpdump`/Wireshark lets you correlate **inner IP/TCP/UDP in the Pod** against **outer tunnel packets between nodes**. Captures require proper placement; a single pcap on one node rarely proves whether drops happened in the tunnel, firewall, or remote host.

### 8.1. Choosing Capture Points: Pod, Tunnel, Underlay NIC

| Observation point | Visible packets | Interpretation risks |
| --- | --- | --- |
| **Pod `eth0`** | Inner IP/TCP/UDP in Pod netns | Outer VXLAN/Geneve headers from node are invisible |
| **Node veth/CNI datapath** | Inner traffic through host stack, possibly post-BPF/NAT | veth names change on Pod recreation; hooks may miss traffic |
| **Tunnel interface** | Inner/outer depending on driver/capture hook | Interface/behavior varies by CNI |
| **Node physical egress** | Outer encapsulated packets toward node B | TSO/GSO can make logical sizes exceed wire MTU |
| **Node physical ingress** | Outer packets from node A | NIC/GRO/offload/SPAN can skew stats |
| **Destination Pod `eth0`** | Inner packets after decapsulation and policy | Outer underlay ICMP errors are invisible |

To isolate cross-node problems, a strong evidence chain is: **Pod A emits DATA → Node A egress outer packet → Node B ingress → Pod B ingress → return TCP ACK/response**, with synchronized timestamps, pre/post-NAT tuples, and capture drop counters. If Node A egress lacks packets seen on Pod A, check node A routes/CNI encapsulation; if outer packets leave A without reaching B, check underlay path/ACLs; if B receives outer yet Pod B never sees inner, check decapsulation, policy, route, and Pod state.

### 8.2. Filters Focused on IPv4/IPv6 PMTU

On an authorized Linux node, on a **verified interface**:

~~~bash
# IPv4: ICMP Destination Unreachable, type 3 code 4 (Frag Needed).
# Example BPF syntax for tcpdump/libpcap on Linux:
sudo tcpdump -ni ens192 -s 160 -c 100 \
  'icmp and icmp[0] = 3 and icmp[1] = 4'

# IPv6: ICMPv6 Packet Too Big is type 2:
sudo tcpdump -ni ens192 -s 160 -c 100 \
  'icmp6 and ip6[40] = 2'

# Broad ICMP/ICMPv6 capture when other messages are also needed:
sudo tcpdump -ni ens192 -s 160 -c 120 \
  'icmp or icmp6'
~~~

**Critical warning:** BPF `ip6[40] = 2` inspects only the byte right after the base IPv6 header and is **unreliable when IPv6 extension headers exist**; moreover, offset/filter syntax can behave differently across link types. When thoroughness is required, capture `icmp6` with sufficient snaplen and filter in Wireshark/tshark via `icmpv6.type == 2`. Never rely on a narrow filter to declare **no PTB occurred**; the filter may have missed valid packets.

These examples capture **only 100–120 packets** to avoid unbounded collection; never run unauthorized captures on production clusters. To match an ICMP error to a flow, ICMP usually quotes part of the **original offending packet**: inspect the quoted inner source/dest/protocol, next-hop MTU, and originating node rather than counting unrelated ICMP type 3/type 2 totals.

### 8.3. Capturing Outer Encapsulation per Verified CNI

~~~bash
# Example ONLY when runtime confirms VXLAN UDP/4789 is actually used:
sudo tcpdump -ni ens192 -s 200 -c 100 \
  'udp port 4789'

# Geneve often uses UDP/6081, though port/config can vary:
sudo tcpdump -ni ens192 -s 200 -c 100 \
  'udp port 6081'

# Packets toward node B at an authorized underlay IP:
sudo tcpdump -ni ens192 -s 200 -c 120 \
  'host 192.0.2.10'
~~~

**Never assume VXLAN/Geneve uses default ports in a cluster**, and do not treat seeing zero UDP/4789 as proof no overlay exists: the CNI may use direct routing, IP-in-IP, encrypted transport, cloud offload, or custom ports. Document CNI mode/config and verify Node A/Node B IPs before setting capture filters.

### 8.4. Wireshark: Which Fields to Inspect?

| Layer | Field / phenomenon | Interpretation |
| --- | --- | --- |
| **Inner IPv4** | `ip.len`, `ip.flags.df`, `ip.frag_offset` | Packet size, DF/fragmentation if present |
| **Outer IPv4** | IPv4 total length + DF/fragment flags | Compare inner + tunnel overhead vs. underlay PMTU |
| **Outer IPv6** | IPv6 payload length, next header/extension chain | Routers do not fragment; check PTB and source fragmentation |
| **ICMPv4** | `icmp.type==3 && icmp.code==4` | Fragmentation Needed per IPv4 semantics |
| **ICMPv6** | `icmpv6.type==2` | Packet Too Big, usually carrying MTU |
| **TCP** | SYN MSS option, Seq/Ack, retransmissions, zero-window | Negotiated segments and return acknowledgments |
| **UDP/QUIC** | UDP datagram size and transport/app retransmissions | Do not use TCP MSS to explain QUIC |
| **VXLAN/Geneve** | UDP encapsulation, inner/outer headers, options | Compute overhead from observed packets |

Wireshark/tshark field names can vary across versions/dissectors. When packets are encrypted with WireGuard/IPsec, inner payloads may be **unreadable from outer pcaps**; capture at an authorized pre-encryption/post-decryption point instead. Encrypted TLS payloads likewise hide HTTP bodies/status without authorized logs/decryption.

### 8.5. Avoiding False Conclusions from Offloads and Capture Gaps

- **TSO/GSO** can make host egress captures display logical TCP segments > MTU; the NIC splits them into wire frames. Never conclude the node put a 64 KiB Ethernet frame onto a 1500 link solely from host pcap `frame.len`.
- **GRO/LRO** can coalesce segments at host ingress, altering packet counts relative to switch taps.
- **Checksum offload** can trigger “TCP checksum incorrect” warnings on host captures before the NIC computes checksums.
- **Capture drops, small snaplen, or one-way BPF filters** can hide ICMP errors or fragments from pcaps. Check tool drop counters and note limitations.
- **Clock skew between two nodes** prevents directly measuring one-way latency from raw timestamps. Synchronize clocks or use packet anchors, and state uncertainty.

## 9. Verifying Dual-Stack: Do Nodes and Pods Truly Have Both IP Families?

**Dual-stack** in Kubernetes means operating IPv4 and IPv6 per cluster/CNI/network config. Having an IPv6 field in a manifest or AAAA in DNS does **not guarantee all nodes, Pods, and Services run over IPv6**. A dual-stack cluster can run single-stack Pods/Services by policy, or Pods can hold two IPs while cross-node IPv6 lacks routes or PMTU handling.

### 9.1. Four Layers to Cross-Check

| Layer | Data to inspect | Pitfalls |
| --- | --- | --- |
| **Node** | `status.addresses` (InternalIP/ExternalIP if any), `spec.podCIDRs`, routes, physical/tunnel interfaces | Node having a management IPv6 does not prove CNI allocated an IPv6 Pod CIDR |
| **Pod** | `status.podIPs`, `ip -4/-6 addr`, route/source address per family | Pod having IPv6 link-local does not mean a routable Pod IPv6 |
| **Service** | `spec.ipFamilies`, `ipFamilyPolicy`, `clusterIPs`, `ports[]` | Dual-stack ClusterIP does not prove ready v6 backend endpoints |
| **EndpointSlice** | `addressType`, `ports[]`, `endpoints[].addresses/conditions` | IPv4 and IPv6 live in separate slices; read all |
| **Client resolver** | DNS A/AAAA, `/etc/resolv.conf`, app address selection | Having AAAA does not mean app picks IPv6 or connects |
| **Underlay/CNI** | Node-to-node IPv4/IPv6 underlay, tunnel family, egress policies, MTU | IPv6 Pod traffic may ride an IPv4 tunnel or vice versa depending on implementation |

### 9.2. Reading Node and Pod Addresses

~~~bash
# Read Kubernetes object fields:
kubectl get nodes -o wide
kubectl get node worker-1 \
  -o jsonpath='{.status.addresses}{"\n"}{.spec.podCIDRs}{"\n"}'

kubectl -n shop get pod web-abc \
  -o jsonpath='{.status.podIPs}{"\n"}'
kubectl -n shop get pod api-xyz \
  -o jsonpath='{.status.podIPs}{"\n"}'

# If Pod image has iproute2:
kubectl -n shop exec pod/web-abc -- ip -4 addr show
kubectl -n shop exec pod/web-abc -- ip -6 addr show
kubectl -n shop exec pod/web-abc -- ip -4 route show
kubectl -n shop exec pod/web-abc -- ip -6 route show
~~~

Illustrative output for a dual-stack Pod:

~~~text
Pod status.podIPs:
  10.244.1.21
  fd00:10:244:1::21

eth0:
  inet  10.244.1.21/24
  inet6 fd00:10:244:1::21/64 scope global
  inet6 fe80::1234/64 scope link

ip -4 route get 10.244.2.33:
  ... dev eth0 src 10.244.1.21

ip -6 route get fd00:10:244:2::33:
  ... dev eth0 src fd00:10:244:1::21
~~~

IPv6 `fe80::/10` link-local is **not normally routable as a Pod IPv6 across nodes**; using link-local also requires an interface zone. IPv6 ULA `fd00::/8` can work inside cluster/private networks yet does not automatically route to the Internet; track **internal IPv6 reachability** separately from **IPv6 Internet egress**.

### 9.3. IPv4 and IPv6 in the Same Pod Do Not Share the Same MTU Path

A Pod with `eth0 mtu 1450` for both IPv4/IPv6 does not ensure outer packets share overhead or PMTU. Possible combinations:

- **Inner IPv4 → outer IPv4 VXLAN**: baseline sample overhead 50 B.
- **Inner IPv6 → outer IPv4 VXLAN**: outer header stays 20 B, so baseline overhead remains 50 B (even though inner TCP/ICMPv6 headers differ).
- **Inner IPv4 → outer IPv6 VXLAN**: baseline sample overhead 70 B.
- **Inner IPv6 → outer IPv6 Geneve**: at least outer IPv6/UDP/Geneve/inner Ethernet, plus Geneve options.
- **Untunneled IPv6 direct routing**: carries no VXLAN overhead, yet depends on underlay path MTU and ICMPv6 PTB.

**Never infer from an inner IPv6 address that the outer overlay must also be IPv6.** Use routes, node IPs, and tunnel packet captures to verify outer family. PMTU diagnosis needs both **app-traffic IP family** and **underlay-transport IP family**.

## 10. Dual-Stack Services, DNS A/AAAA, and EndpointSlices

A Service can configure `ipFamilyPolicy` as `SingleStack`, `PreferDualStack`, or `RequireDualStack` depending on cluster capability/config. Kubernetes allocates matching Service IPs when cluster/network support exists. **Do not edit `ipFamilyPolicy` to “enable IPv6” if the CNI, Service CIDRs, and node routing lack support.**

### 10.1. Illustrative Dual-Stack Service YAML

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  ipFamilyPolicy: RequireDualStack
  ipFamilies:
    - IPv4
    - IPv6
  clusterIPs:
    - 10.96.40.15
    - fd00:10:96::40
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

This is a **hypothetical structure**, not a manifest valid as-is on every cluster: IPs must belong to configured Service CIDRs, policy must be supported, and `clusterIPs` assignment/updates are restricted. **Do not apply this manifest to a real cluster.** The teaching point is that a Service can hold **two VIP addresses** (IPv4 and IPv6), yet having VIPs does not prove the matching backend endpoints work.

### 10.2. Reading Service Families and Per-Family Endpoints

~~~bash
kubectl -n shop get svc orders -o wide
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilyPolicy}{"\n"}'
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilies}{"\n"}'
kubectl -n shop get svc orders -o jsonpath='{.spec.clusterIPs}{"\n"}'

# List all EndpointSlices matching the Service label:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Comparison example:

~~~text
Service:
  IPv4 ClusterIP: 10.96.40.15
  IPv6 ClusterIP: fd00:10:96::40

EndpointSlice addressType=IPv4:
  10.244.1.21:8080 ready=true
  10.244.2.33:8080 ready=true

EndpointSlice addressType=IPv6:
  fd00:10:244:1::21:8080 ready=true
  fd00:10:244:2::33:8080 ready=false
~~~

Above, do not see **2 ready IPv4 endpoints** and assume IPv6 also has 2 ready backends. Check **`addressType`** and each endpoint's `conditions.ready/serving/terminating`. `targetPort` may be a named port; `EndpointSlice.ports[].port` gives the resolved backend port for that slice.

### 10.3. Service DNS A/AAAA and Client Address Selection

~~~bash
# If the client Pod has getent:
kubectl -n shop exec pod/web-abc -- \
  getent ahosts orders.shop.svc.cluster.local

# If dig is available:
kubectl -n shop exec pod/web-abc -- \
  dig +time=2 +tries=1 A orders.shop.svc.cluster.local
kubectl -n shop exec pod/web-abc -- \
  dig +time=2 +tries=1 AAAA orders.shop.svc.cluster.local

# If curl is available, force one family for independent A/B testing:
kubectl -n shop exec pod/web-abc -- \
  curl -4 -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health
kubectl -n shop exec pod/web-abc -- \
  curl -6 -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health
~~~

These commands require binaries inside the image; `getent ahosts` follows libc resolver rules and is not a perfect substitute for raw DNS A/AAAA queries. Dual-stack client libraries may prefer IPv6, IPv4, or race both via Happy Eyeballs. **Verify which IP family the socket actually uses** via client traces or socket/pcaps rather than guessing from DNS records.

### 10.4. IPv4 OK, IPv6 Failed: Four Distinct Causes to Separate

1. **No IPv6 Service address/AAAA:** Service is single-stack or cluster/DNS config does not allocate v6 as expected.
2. **Service has IPv6 VIP, zero ready IPv6 endpoints:** Pod/CNI lacks IPv6 allocation, endpoints NotReady, or selector/port mapping mismatch.
3. **IPv6 endpoint ready, yet route/policy blocks:** IPv6 Pod route/ND, NetworkPolicy/CNI, service proxy/eBPF, host firewall, or return path.
4. **Small IPv6 connections pass, large ones time out:** inspect **IPv6 PMTUD/ICMPv6 PTB**, outer overlay family/overhead, tunnel MTU, and packet captures.

Do not restart CoreDNS when DNS AAAA returns the right VIP while TCPv6 fails to reach Pods; do not raise HTTP timeouts when only IPv6 hits a PTB black hole.

## 11. NetworkPolicy, CNI, Node Firewalls, and PMTU ICMP

A Ready IPv6 EndpointSlice and a valid Node route are **not enough for packets to pass**. In Kubernetes, traffic may traverse multiple policy layers: source/target NetworkPolicies, CNI-specific policies, host firewalls, cloud security groups/network ACLs, tunnel port ACLs, egress gateways, and service mesh rules.

### 11.1. Read Policies Without Immediately Disabling Them

~~~bash
# Read only relevant namespace policies:
kubectl -n shop get networkpolicies
kubectl -n shop get networkpolicies -o yaml

# Check labels and node placement because selectors may match differently:
kubectl -n shop get pods -o wide --show-labels
kubectl get namespace shop --show-labels

# Verify Service and EndpointSlices select the right backends/families:
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

**Standard NetworkPolicy** in the Kubernetes API primarily defines L3/L4 rules over Pod/namespace/IPBlock and TCP/UDP/SCTP. Control over **ICMP/ICMPv6, host traffic, underlay tunnels, and pre/post-NAT policy ordering** can depend on the CNI and policy extensions. Do not assume a policy declaring only `allow TCP/443` explains all IPv6 PTB behavior, nor treat “no NetworkPolicy” as “no firewall”.

### 11.2. ICMP Must Be Handled in the Right Direction

**IPv4:**

- When a DF packet exceeds PMTU, a router/tunnel node can send ICMP **Destination Unreachable, type 3 code 4**.
- Feedback may return to the **encapsulating node** rather than appearing directly inside the Pod, depending on tunnel implementation.
- If ICMP is dropped on the return path, the source fails to lower path MTU in time and TCP may keep retransmitting oversized segments.

**IPv6:**

- ICMPv6 **Packet Too Big type 2** is core to PMTUD.
- ICMPv6 Neighbor Solicitation/Advertisement and Router Advertisement can also be essential depending on datapath; avoid blanket-blocking ICMPv6 as “just ping”.
- Intermediate IPv6 routers do not fragment; tunnel endpoints/hosts must handle inner/outer packet sizes properly.

**Never recommend opening “allow all ICMP” as a default fix.** If a rule is proven to drop needed PTB, propose a narrow rule scoped to the exact type/source/destination/zone per security design, verify logs/counters, and retest. No firewall mutation syntax is shown here since this exercise focuses strictly on diagnosis.

### 11.3. Service VIP/NAT Can Alter the Path

When a client connects to `orders:80`, the dataplane may map Service VIP to PodIP, apply NAT, session affinity, and traffic policies. Remote-node backends may traverse overlays, whereas same-node backends can stay local without an outer tunnel.

If requests **via Service work intermittently** while calling a fixed PodIP stays stable, check:

1. Which backend the Service selected at failure time, especially with broad selectors or mixed-readiness EndpointSlices.
2. Which node hosts that backend, and whether it matches the client's node.
3. `internalTrafficPolicy: Local`, session affinity, and topology distribution if configured.
4. Whether failures occur strictly on **cross-node**, **IPv6**, or **large payloads**.
5. CNI proxy/conntrack/network-policy differences between the Service path and direct Pod path.

**Do not conclude kube-proxy/eBPF is broken merely because direct PodIP passes while Service VIP fails.** The two tests may pick different backends, address families, source IPs, and policy paths.

### 11.4. Notes for Traffic Types Other Than TCP

| Traffic | Possible MTU issues | Measurements |
| --- | --- | --- |
| **TCP/HTTPS/gRPC** | Small SYN passes, large DATA retransmits; mismatched MSS/PMTU | SYN MSS, Seq/Ack, ICMP/PTB, TLS/app logs |
| **UDP telemetry** | Large datagrams dropped; no TCP MSS adjustment | UDP length, datagram IDs (if app-provided), receiver logs |
| **QUIC/HTTP3** | UDP PMTU/fragmentation/transport probes and client/server retries | QUIC endpoint logs, UDP pcap, ICMP/PTB |
| **UDP DNS** | Large EDNS0 responses exceed UDP/path/fragment policy; TCP fallback per resolver | Query/response, `TC` bit, TCP fallback, captures |
| **ICMP Echo** | Echo request/reply affected by policy/rate limits, payload-size tests | Size/datagram/ICMP type, node capture |
| **IPv6 Neighbor Discovery** | NS/NA fail on link or hit wrong policy | ICMPv6 NS/NA, neighbor state, L2/CNI logs |

A passing `ping` does not prove UDP/gRPC works; a passing `curl -4` does not prove `curl -6` works. **Every test must record the exact protocol and IP family.**

## 12. Separating MTU, Routing, DNS, and Application Faults by Symptom

### 12.1. “Symptom → Next Measurement” Table

| Symptom | Priority hypotheses | Additional evidence needed |
| --- | --- | --- |
| **All sizes, both same-node and cross-node fail** | Service selector/port, listener, policy, DNS, or Pod down | Service/EndpointSlice, readiness, Pod listener, DNS |
| **Same-node OK, cross-node fails even for small packets** | CNI tunnel peer/route, underlay ACL, node firewall, NetworkPolicy | Node route, outer packets, CNI logs, small cross-node ping |
| **Same-node OK, cross-node fails only for large packets** | Overlay MTU/PMTUD, underlay bottleneck, ICMP feedback | MTU budget, DF probes, outer capture, ICMP Frag Needed/PTB |
| **IPv4 OK, IPv6 fails even for small packets** | Missing v6 routes/IPAM, Service v6 endpoints, policy/ND, app bind | Pod v6 IP/route, Service v6 VIP, EndpointSlice v6, TCPv6 SYN |
| **Small IPv4/IPv6 OK, large IPv6 fails** | IPv6 PMTU/ICMPv6 PTB, outer family/overhead | IPv6 size probes, PTB, tunnel egress, TCPv6 segments |
| **DNS has A, no AAAA** | Single-stack Service, DNS resolver/client lookup, cluster config | `ipFamilies/clusterIPs`, A/AAAA, Pod v6 support |
| **DNS has AAAA, TCPv6 times out** | IPv6 Service proxy, endpoint readiness, CNI v6/return path | Service v6 VIP→Pod v6, captures, policies |
| **TCP OK, HTTP 503** | Proxy/backend/app readiness/dependency | Request ID, upstream/service logs, EndpointSlice conditions |
| **TLS cert name mismatch, TCP OK** | Endpoint SNI/SAN/CA/hostname | TLS logs/certificate, exact FQDN |
| **Timeouts after node change/rollout** | Node placement, endpoint change, MTU mismatch, network policy | Pod UID/node, EndpointSlices/history, CNI path |

### 12.2. Paired Tests for Rapid Elimination

**Test 1: Same source Pod and same target Pod, varying packet size**

If small pings pass while near-limit sizes fail, **PMTU is worth checking**. Since ping uses ICMP only, add TCP packet/ACK and ICMP feedback checks to identify affected protocols.

**Test 2: Same source Pod, one local target Pod and one remote target Pod**

If remote fails while local passes, this confirms **cross-node path** behavior differs from local. Caveat: different targets can differ in app/policy. Prefer the same deployment/port/protocol, checking readiness and routes; do not call it absolute proof of a CNI fault.

**Test 3: Same Pod/service, forcing IPv4 vs. IPv6**

`curl -4` vs. `curl -6` is fair only when both use matching FQDN, port, TLS hostname, endpoint availability, and backend behavior. If IPv6 fails, capture v6 SYN/PTB and check v6 Service/EndpointSlice; do not modify DNS A records because the IPv6 path is broken.

**Test 4: Service VIP vs. Direct PodIP**

If direct PodIP succeeds while Service VIP fails, check service proxy/selection/family. Remember direct PodIP can bypass policy/NAT and hit a different endpoint; note the hop differences explicitly without equating both paths.

**Test 5: Small TCP request vs. Large HTTP response**

Hold the endpoint/HTTP route constant where possible. When small passes and large stalls past a byte threshold, look for retransmissions/MSS, dropped outer packets, or PTB. If the server simply stalls building the response due to CPU/DB, MTU may be completely innocent; request logs and TCP ACKs decide.

### 12.3. The Fallacy of “Just Lower MTU to 1400”

Lowering MTU experimentally in a lab can make one path work, yet that only provides **evidence of size sensitivity**. Applying `1400` cluster-wide without knowing the real underlay hop can:

- Mask **dropped ICMP/PMTU** while leaving broken policies intact.
- Hurt throughput/packet rate due to extra segmentation.
- Fail to cover paths adding WireGuard/IPsec/nested tunnel overhead.
- Affect only TCP/IPv4 while UDP/IPv6 still break.
- Cause unexpected side effects across running Pods, the CNI dataplane, or cloud networking.

MTU choices must be grounded in **outer path MTU, encapsulation overhead, IPv6 minimum MTU, CNI support, and policy rollout/rollback**. This lesson does not ask you to change any MTU value.

## 13. Repeatable 12-Step Investigation Workflow

1. **Define the failure:** which app, source/destination/FQDN/port, HTTP/gRPC status, time, frequency, request/response sizes, and affected Pods.
2. **Lock cluster context and objects:** `kubectl config current-context`, namespace, Pod names + UIDs, node placement, version/rollout; avoid mixing staging/prod or recreated Pods.
3. **Map the topology:** Pod→Service/PodIP→CNI overlay/direct→node underlay→target Pod, inner and outer IPv4/IPv6, plus NAT/ingress/service mesh if any.
4. **Capture MTU settings:** Pod `ip link`, node physical/tunnel interfaces, underlay routes, known PMTU, CNI encapsulation/encryption overhead.
5. **Gather Service/dual-stack state:** `ipFamilies/clusterIPs/selector/ports`, all EndpointSlices `addressType/ports/conditions`, PodIPs, Pod readiness.
6. **Inspect per-family routes/sources:** `ip -4/-6 route get` from the exact Pod/netns to relevant PodIPs and node IPs; check policy/IPv6 ND if needed.
7. **Run test matrix:** local vs. remote Pod, direct vs. Service VIP, small vs. larger probes, IPv4 vs. IPv6; record differing variables.
8. **Measure PMTU read-only:** rate-limited sized ICMP Echo and `tracepath` where supported, without load generation or system MTU changes.
9. **Capture at exact hops:** inner Pod/host interface, outer underlay A/B, ICMPv4 type 3 code 4 or ICMPv6 type 2, TCP MSS/Seq/Ack, and capture drop counters.
10. **Cross-check policies/dataplane:** CNI mode, NetworkPolicy, node firewalls/security groups, tunnel ports, service proxy/eBPF/conntrack, TCP/UDP/QUIC handling.
11. **Check counter-evidence:** whether the app really listens/responds, CPU/GC/DB latency, TLS/hostname errors, DNS address selection, capture gaps, or clock skew.
12. **Report and verify:** change configs only with owner/approval, target, and rollback; re-measure **every family, node path, packet size, p95/p99, and error rate** under equivalent load.

### Fields to Save to Avoid Mixing Facts

| Group | Fields to capture |
| --- | --- |
| **Scope** | Cluster context, namespace, source/target Pod UID, node, timestamp + timezone |
| **Datapath** | CNI/driver/mode, outer transport family, node underlay IPs, Pod interface name/MTU |
| **L3** | Pod v4/v6 IPs, Service ClusterIPs, route lookup `dev/src/via`, underlay PMTU |
| **L4** | TCP MSS, Seq/Ack/retransmits, UDP length, ICMPv4/v6 type/code, PTB MTU |
| **Kubernetes** | Service ports, `ipFamilies`, EndpointSlice family/ports/ready, NetworkPolicy, `trafficPolicy` |
| **L7** | DNS A/AAAA, TLS/SNI/cert, HTTP TTFB/status, gRPC code/deadline, request ID |
| **Evidence limits** | RBAC, missing tools, capture filters/drops, offloads, clock skew, proxy layers |

**If a hop is missing, never invent numbers.** For instance, seeing `ip link mtu 1450` on a Pod plus a TLS timeout is insufficient to claim “the underlay drops 1500”; prove the real path and what happens to oversized packets.

## 14. Ten Overlay MTU and Dual-Stack Diagnostic Cases

### Case A — VXLAN with Pod MTU 1450 While Real Underlay PMTU Is Only 1480

**Hypothetical symptom:** Two Pods on different nodes succeed on small TCP/HTTPS packets, yet large uploads time out. CNI uses outer-IPv4 VXLAN and Pod `eth0 mtu 1450`. Both physical NICs report `mtu 1500`.

~~~text
Node A physical NIC MTU:          1500
Node B physical NIC MTU:          1500
Actual underlay path MTU A->B:    1480 (one VPN/peering hop)
VXLAN IPv4 overhead (base):         50
Current Pod inner MTU:            1450

Inner 1450 + outer overhead 50 = 1500 > 1480
Upper bound per baseline calc = 1480 - 50 = 1430
~~~

**Hypothesis:** max-size tunnel packets fail across an underlay hop whose PMTU is smaller than the NIC MTU. **Verification:** confirm actual outer encapsulation, `tracepath`/ICMPv4 Frag Needed on the exact node flow, capture Node A egress and receiving hop while large packets drop; check DF and how the CNI handles tunnel PMTU. Never conclude from arithmetic alone, since an implementation may handle outer fragmentation/MSS in its own way.

**What NOT to do:** drop Pod MTU across the whole cluster to 1430 solely from an unverified path calculation; inspect underlay/overlay ownership, encryption/nested tunnels, and rollout impact first.

### Case B — Return ICMPv4 Fragmentation Needed Blocked by Firewall

**Symptom:** TCP SYN/SYN-ACK succeed, small requests pass, large TCP DATA segments retransmit repeatedly at similar sizes; node egress sees oversized outer packets.

**Multi-point evidence:** an underlay router logs dropping/emitting ICMP type 3 code 4 with next-hop MTU 1460, yet a capture at the encapsulating node shows no matching ICMP error. Firewall counters/ACLs along the return ICMP path increment at the same time.

**Isolation:** PMTUD feedback appears **not to return to the outer-packet originator**. Do not conclude solely from “node didn't capture it” without checking capture filters/snaplen/dropped packets. Once firewall blocking is evidenced, propose a narrow approved rule and recheck TCP segmentation instead of disabling the entire firewall.

### Case C — IPv6 Packet Too Big Filtered While IPv4 Works Normally

**Symptom:** `curl -4` to Service succeeds with large payloads; `curl -6` opens TCP yet hangs fetching large content. Pods and Service have IPv6, and IPv6 EndpointSlice is Ready.

**Evidence:** outer IPv6 packets hit an MTU bottleneck on a hop; node/router capture sees **ICMPv6 type 2 Packet Too Big** emitted, yet the source client/node never receives it. A policy or return route blocks PTB per logs/counters.

**Bounded conclusion:** candidate **IPv6 PMTU black hole**. Check node underlay routes, IPv6 PTB flow/quoted packets, policies, and both IPv6 endpoints, then re-measure sizes and HTTP/TLS. Do not alter DNS AAAA or disable IPv6 merely because one path mishandles PTB.

### Case D — IPv6 Link-Local Exists, Yet Pods Lack Routable IPv6 Addresses

**Symptom:** Every Pod shows `fe80::.../64` under `ip -6 addr`, leading an engineer to think dual-stack is enabled. `kubectl get pod -o jsonpath='{.status.podIPs}'` shows IPv4 only; Service `ipFamilies` is also IPv4-only.

**Explanation:** IPv6 link-local does not prove the cluster CNI assigns **inter-node routable Pod IPv6 addresses**. Inspect `status.podIPs`, CNI IPAM/Pod IPv6 routes, node Pod CIDRs/families, and Service `ipFamilies/clusterIPs`.

**Appropriate action:** verify whether architecture requires dual-stack, cluster/service scope, and CNI/cloud readiness. Never force-assign Pod IPv6s or set `RequireDualStack` before the cluster supports it.

### Case E — Dual-Stack Service Has IPv6 ClusterIP, Zero Ready IPv6 Endpoints

**Symptom:** DNS returns both A and AAAA. IPv4 clients succeed; IPv6 clients time out. Service YAML shows two ClusterIPs; the new API Pod is Ready on IPv4, yet the IPv6 EndpointSlice lists only `ready=false`.

**Explanation:** an IPv6 VIP existing **does not create eligible backends**. Investigate Pod `podIPs`, IPv6 interface/routes, EndpointSlice `addressType/conditions`, named `targetPort`, and readiness; if IPv6 listener differs from IPv4, inspect socket bindings. Do not blame CoreDNS when AAAA already returned the right Service VIP.

**Post-fix check:** expected count of IPv6 backends ready and TCPv6/HTTP passing from the right client, alongside IPv4 checks to guard against regressions.

### Case F — Same-Node OK, Cross-Node IPv6 Fails Starting with Small Packets

**Symptom:** Pod A and B on the same node communicate fine over IPv6. When B moves to `worker-2`, both small IPv6 pings and TCPv6 fail while cross-node IPv4 keeps working.

**Priority hypothesis:** missing or misconfigured **IPv6 CNI routing/underlay/tunnel/NetworkPolicy/ND** on a node pair; do not blame PMTU when **small packets fail too**. Check `ip -6 route get` both ways, node IPv6 underlay reachability (or outer IPv4 tunnel if used), new EndpointSlices/Pod IP/NodeName, and packets at tunnel endpoints.

**Falsification:** if Node A lacks the right Pod IPv6 route after rescheduling, look at control/dataplane route propagation; if outer packets reach Node B yet inner ones never reach Pod B, check decapsulation/policy.

### Case G — Large Cross-Node UDP Telemetry Fails While TCP HTTP Passes

**Symptom:** HTTP/TCP via Service works normally, while 1450 B UDP telemetry datagrams frequently fail to reach remote Pods. A prior change enabled TCP MSS clamping on the tunnel.

**Explanation:** **MSS clamping affects TCP only**, imposing no cap on arbitrary UDP datagrams. UDP can be dropped/fragmented and relies on PMTUD/DPLPMTUD or application framing. Measure UDP lengths in sender/receiver captures, ICMPv4 Frag Needed/IPv6 PTB, CNI outer sizes, and app datagram framing; never use HTTP success to rule out UDP MTU issues.

### Case H — DNS Returns Valid AAAA, Client Picks IPv6 Lacking a Return Path

**Symptom:** `dig AAAA orders.shop.svc` returns a valid IPv6 VIP; `curl -4` is fast while `curl -6` times out even on small requests. IPv6 EndpointSlice is Ready; SYN reaches the backend Pod and server sends SYN-ACK, yet the client never sees it.

**Explanation:** signs point to a broken **reverse IPv6 routing/policy/conntrack** step; PMTU is not the first hypothesis since small SYN arrived and the reply failed to return. Check routes from Pod/server node back to the v6 source, egress/ingress NetworkPolicies, node firewalls, symmetric/asymmetric paths, and two-sided captures.

### Case I — Post-Rollout Failures Only on Pods Scheduled to a New Node

**Symptom:** A deployment schedules an API Pod onto `worker-4`; some large HTTPS requests via Service time out, whereas requests hitting Pods on `worker-1`/`2` succeed. `kubectl get svc` is unchanged and DNS is healthy.

**Evidence:** the new EndpointSlice includes a PodIP on `worker-4`; traffic from another node traverses a VPN/underlay path with lower PMTU or different policy/tunnel health. Captures/logs link failing requests to `worker-4`.

**Isolation:** compare CNI mode, MTU, physical egress, route/node paths, Node conditions, and EndpointSlice selection. Do not restart CoreDNS or alter Service ports when the failure correlates with **node placement**.

### Case J — HTTP/gRPC Timeout from Slow App Processing, Not MTU

**Symptom:** Client reports high HTTP p99 for large responses. Authorized large pings succeed, TCP captures show no abnormal retransmissions, server receives the full request and ACKs; app traces show handlers waiting 2 seconds on the database.

**Interpretation:** facts point toward **application/backend processing** rather than MTU; a larger HTTP body may simply trigger heavier work. Evidence does not warrant changing MSS/MTU. Investigate worker threads, DB dependencies, GC, TLS CPU, HTTP/2 flow control, or gRPC deadlines via traces.

### Quick Separation Table

| Case | Key signal | Priority suspect |
| --- | --- | --- |
| A | Inner 1450 + 50 > underlay PMTU 1480 | Overlay MTU budget |
| B | Outer ICMPv4 Frag Needed fails to reach node | IPv4 PMTUD feedback |
| C | IPv4 OK, IPv6 large fails + PTB blocked | IPv6 PMTUD |
| D | Only `fe80::` present; Pod `podIPs` IPv4-only | Pod v6 not allocated |
| E | IPv6 VIP exists; v6 slice NotReady | No eligible IPv6 backend |
| F | Cross-node IPv6 **small** fails | IPv6 route/CNI/policy; insufficient MTU evidence |
| G | TCP OK via MSS; large UDP fails | UDP datagram/PMTU |
| H | IPv6 SYN arrives; SYN-ACK never returns | Return path/policy |
| I | Fails only when backend sits on one node | Node/path-specific MTU or CNI |
| J | Full TCP ACKs; app handler waits on DB | Application, not MTU |

## 15. Overlay MTU and Dual-Stack Decision Tree

~~~mermaid
flowchart TD
    A["Pod/Service timeout or large request hangs"] --> B["Confirm cluster, source/target Pods, and nodes"]
    B --> C["Check DNS, Service family/EndpointSlice, PodIP/routes"]
    C --> D{"Fails on IPv4, IPv6, or both?"}
    D -- "IPv6 only" --> E["Pod v6 IP, v6 VIP/ready endpoints,\nroute/ND/NetworkPolicy"]
    D -- "Both" --> F["Compare same-node vs cross-node,\nPodIP vs Service VIP"]
    E --> G{"Do small packets in same family pass?"}
    F --> G
    G -- "No" --> H["Routes, tunnel peer, CNI, policy,\nbackend listener, return path"]
    G -- "Yes, large fails" --> I["Pod MTU + encapsulation overhead\nvs underlay PMTU"]
    I --> J["Capture outer packets + ICMPv4 type3/code4\nor ICMPv6 PTB type2"]
    J --> K{"PTB/Frag Needed tied to flow?"}
    K -- "Yes" --> L["Verify hop MTU and ICMP return path,\nDF/fragmentation/PMTUD handling"]
    K -- "No / not seen" --> M["Check capture completeness,\nCPU/app/conntrack/UDP/TCP"]
    H --> N["Falsify via TCP/UDP, routes, logs"]
    L --> N
    M --> N
    N --> O["Approved change, rollback,\nre-measure per IP family/size/node"]
~~~

### Why Does This Order Reduce “Guesswork Fixes”?

A failure on **small IPv6 packets** is not yet proven to be PMTU. A **cross-node large-packet** failure suggests overlay PMTU, yet could also be a firewall dropping fragments or transport resets. A **Service VIP** failure could be selectors/EndpointSlices/traffic policy. The decision tree forces isolating layers by evidence rather than applying a `sysctl` tweak or lowering cluster-wide MTU for every timeout symptom.

## 16. Self-Assessment Exercises and Answers

| Scenario or question | Evidence-based answer |
| --- | --- |
| Node physical MTU 1500, baseline outer IPv4 VXLAN overhead 50 B | Simple arithmetic max inner MTU is **1450 B** |
| Node physical MTU 1500, baseline outer IPv6 VXLAN overhead 70 B | Simple arithmetic max inner MTU is **1430 B** |
| Real underlay path MTU 1480, outer IPv4 VXLAN 50 B | Inner upper bound ~**1430 B**, excluding other layers |
| Outer IP is IPv4, inner Pod IP is IPv6 | Baseline VXLAN outer-IPv4 overhead **stays 50 B**, not 70 B |
| Node NIC 9000, intermediate hop PMTU 1500 | Do not budget tunnel on 9000; use **underlay path MTU 1500** |
| Geneve with options / encrypted path | Do not assume fixed 50/70 B overhead; measure real headers |
| IPv4 MTU 1450, baseline 20 B TCP + 20 B IP | Baseline theoretical MSS is **1410 B** |
| IPv6 MTU 1450, baseline 20 B TCP + 40 B IP | Baseline theoretical MSS is **1390 B** |
| IPv4 ping payload 1422 B, no IP options | **1450 B** IP datagram after adding 20+8 B |
| IPv6 ping payload 1402 B, no extension headers | **1450 B** IP datagram after adding 40+8 B |
| `ping -M do` reports `Message too long` right at source | Local/route MTU blocked emission; **does not** prove remote router dropped |
| 56 B ping succeeds | Verifies only small ICMP on that path; does not prove large TCP/UDP |
| Same-node OK, cross-node large fails | Suspect overlay/underlay PMTU; still rule out CNI policy/route |
| Same-node OK, cross-node **small** fails | Check routes, CNI tunnel/policy, and return path first |
| IPv4 router sees DF packet larger than outgoing MTU | May emit **ICMPv4 type 3 code 4** (Fragmentation Needed) |
| IPv6 router sees packet larger than outgoing MTU | Drops and emits **ICMPv6 Packet Too Big type 2** by design |
| Blocking all ICMPv6 as “just ping” | **Wrong**; PTB and Neighbor Discovery are vital |
| `/proc/net/softnet_stat` shows zero rising drops | Does not rule out NIC, tunnel, firewall, or underlay drops |
| Host pcap sees >MTU segments | Could be TSO/GSO, not oversized wire frames |
| TCP MSS clamp helps HTTPS while large UDP still breaks | Entirely possible because MSS affects **TCP** only |
| Pod has only `fe80::` link-local | Does not prove routable dual-stack Pod IPv6 |
| `Pod.status.podIPs` has IPv4 only | Never cite link-local IPv6 to claim Pod has routable IPv6 |
| Service `ipFamilies=[IPv4,IPv6]` | Service configures both families; does not guarantee ready IPv6 endpoints |
| EndpointSlice `addressType=IPv6` has `ready=false` | Ready IPv4 endpoints do not substitute for IPv6 readiness |
| DNS returns AAAA, TCPv6 gets no SYN-ACK | Could be CNI/service/route/policy/return path; do not blame DNS automatically |
| `curl -4` succeeds, `curl -6` times out | Compare real IP family, backend/readiness/routes, and PTB if large |
| Inner IPv6 over **outer IPv4** tunnel | Outer PMTU feedback may be **ICMPv4**, depending on datapath |
| Inner IPv4 over **outer IPv6** tunnel | Outer feedback may be **ICMPv6 PTB** |
| Service VIP fails, direct PodIP works | Insufficient to conclude proxy broken; backend/policy/path can differ |
| IPv6 minimum is 1280 yet subtraction gives inner 1210 | Do not treat interface IPv6 MTU 1210 as standard fix; address path/tunnel properly |
| HTTP/gRPC times out identically for small and large packets | No MTU-specific signature yet; check L7/route/policy |
| Same PodIP/port fails after moving nodes | Underlay path/CNI may differ; match Pod UID/node/route |

### Exercise A — Computing VXLAN Outer IPv4 and IPv6 MTU Budgets

**Prompt:** Underlay PMTU is 1500 B. CNI uses baseline VXLAN with either IPv4 or IPv6 outer IP. No Geneve options, VLAN tags, or encryption. Compute inner MTU upper bounds in both cases.

**Solution:**

~~~text
Outer IPv4:
  IP20 + UDP8 + VXLAN8 + innerEthernet14 = 50 bytes
  Max inner IP MTU = 1500 - 50 = 1450 bytes

Outer IPv6:
  IP40 + UDP8 + VXLAN8 + innerEthernet14 = 70 bytes
  Max inner IP MTU = 1500 - 70 = 1430 bytes
~~~

1450/1430 are **model estimates under stated assumptions**; encrypted tunnels, nested encapsulation, different outer PMTU, or varying headers/options require recalculation. CNIs may also require different padding/overhead per actual datapath.

### Exercise B — Underlay PMTU Lower Than Both NICs' MTU

**Prompt:** Nodes A and B have NIC MTU 1500 and baseline outer-IPv4 VXLAN overhead 50. An intermediate network hop has PMTU 1460. Pod MTU is currently 1450. Can a 1450 B inner packet cross that path without fragmentation or PMTUD adjustment?

**Solution:** Not under the simple model: outer size = 1450 + 50 = **1500**, exceeding the **1460** underlay PMTU. Inner upper bound = 1460 − 50 = **1410 B**. Inspecting `ip link` on both nodes would miss the 1460 hop. Proving the root cause requires outer captures, route/`tracepath`, ICMP Frag Needed, or driver/router evidence—not subtraction alone.

### Exercise C — TCP MSS and ICMP Payload

**Prompt:** A Pod IPv4 interface has MTU 1450, baseline IP/TCP without options. Compute baseline TCP MSS and `ping -4 -s` payload producing a 1450 B IPv4 datagram. Then compute baseline MSS for IPv6 on the same MTU and the corresponding `ping -6` payload.

**Solution:**

~~~text
IPv4 TCP MSS = 1450 - 20 (IPv4) - 20 (TCP) = 1410 B
IPv4 ICMP payload = 1450 - 20 (IPv4) - 8 (Echo) = 1422 B

IPv6 TCP MSS = 1450 - 40 (IPv6) - 20 (TCP) = 1390 B
IPv6 ICMPv6 payload = 1450 - 40 (IPv6) - 8 (Echo) = 1402 B
~~~

These are **baseline headers without extensions/options**. Never assume TLS record size = MSS, nor use one ping to prove TCP PMTUD across every node path.

### Exercise D — IPv6 Minimum MTU and Tunnel Overhead

**Prompt:** Outer IPv6 underlay PMTU is only 1280 B. Baseline outer-IPv6 VXLAN overhead is 70 B. Subtraction yields 1210 B inner. Can you set Pod IPv6 MTU to 1210 and consider the issue cleanly solved?

**Solution:** **No**. IPv6 mandates a link minimum of **1280 B** (aside from defined tunnel/link adaptation mechanisms), so merely setting Pod IPv6 MTU to 1210 is inappropriate. Evaluate **higher underlay path MTU, smaller/different tunnel overhead, outer fragmentation at tunnel endpoints per standard/implementation, or valid PMTU adaptation**. Never manually lower cluster MTU below IPv6 requirements during investigation.

### Exercise E — IPv6 DNS Correct, Yet IPv6 EndpointSlice Lacks Ready Endpoints

**Prompt:** Service has `clusterIPs=[10.96.40.15, fd00:10:96::40]`. Both DNS A and AAAA return properly. IPv4 EndpointSlice has 3 Ready endpoints; IPv6 slice has only `ready=false`. `curl -4` succeeds while `curl -6` times out. What to investigate first?

**Solution:** First inspect **IPv6 backend availability** and readiness: Pod `status.podIPs`, IPv6 addresses/routes, named `targetPort`, Service/EndpointSlice `addressType=IPv6`, `ready/serving/terminating`, and readiness probes. Working DNS AAAA does not conjure ready IPv6 backends. If v6 endpoints are ready yet timeouts persist, inspect Service dataplane/CNI/NetworkPolicy/return path and PTB if only large packets fail.

### Exercise F — Broken Return Path, Not an MTU Fault

**Prompt:** A client Pod sends a small IPv6 SYN to a remote backend. Server Pod capture sees SYN and sends SYN-ACK, Node B egress sees SYN-ACK, Node A ingress never sees it. `tracepath` reports no PMTU fault. Can you conclude TCPv6 handshake failed due to MTU?

**Solution:** **Not yet**. Small SYN/SYN-ACK packets do not suggest exceeding MTU. Inspect the B→A path, IPv6 routes/ND, node firewalls/policies, tunnel peers, NAT/conntrack, and capture completeness. Prove which hop dropped SYN-ACK before blaming PMTU; `tracepath` showing nothing also does not rule out all PMTU issues.

### Exercise G — TCP Works After MSS Clamping, QUIC Still Hangs

**Prompt:** The platform applied TCP MSS clamping at the tunnel edge in an approved change; HTTPS/TCP works. QUIC/HTTP3 on UDP/443 still times out on large responses. Can you conclude all MTU issues are gone?

**Solution:** **No**. MSS clamping governs TCP segment sizing only, whereas QUIC relies on UDP/transport packetization and its own PMTU/PLPMTUD. Inspect QUIC sender/receiver logs, UDP datagram sizes, outer tunnel packets, IPv4 Frag Needed or IPv6 PTB, and fragment policies. Never turn off HTTP/3/QUIC merely to hide the issue without UX evaluation and rollback plans.

### Exercise H — Errors Only on the Remote-Node Backend Behind a Service

**Prompt:** Pod `web` runs on `worker-1`; Service `orders` has two Ready endpoints `10.244.1.21` on `worker-1` and `10.244.2.33` on `worker-2`. Half of large requests time out; direct PodIP to `worker-1` always passes, while `worker-2` fails on large packets. Priority suspect and caveats?

**Solution:** Investigate the **cross-node path to `worker-2`**, including tunnel overhead/PMTU/ICMP feedback, while also verifying CNI policy/route/backend listener and Service endpoint selection. Half of requests failing hints at load split across backends without proving an exact 50/50 split; session affinity, retries, and LB policy can skew ratios.

### Exercise I — Reading a Packet Capture with Offloading Enabled

**Prompt:** A host egress pcap shows a 16 KiB TCP “packet” while physical NIC MTU is 1500. An authorized switch capture sees normal ~1500 frames. The host has TSO enabled. Can you conclude the switch fragmented a 16 KiB IPv4 packet?

**Solution:** **No**. TSO lets the host stack/capture observe oversized logical segments prior to NIC segmentation; the switch sees the already-segmented wire frames. To check IP fragmentation, inspect IPv4 identification/MF/fragment offset (or source IPv6 Fragment headers) and actual wire packets rather than comparing `frame.len` across two captures.

## 17. Sample MTU and Dual-Stack Diagnostic Report

To make incidents auditable, record **each measurement and bounded hypothesis**, especially when failures are intermittent or Pods changed nodes.

~~~text
Incident ID, investigator, timestamp + timezone:
Application symptom: DNS / connect / TLS / HTTP / gRPC / UDP / QUIC:
URL/FQDN, request ID, transport, source Pod and actual destination:
Cluster context/version, namespace, and permitted RBAC/tools:
Source Pod name/UID/node, PodIP/podIPs, interface, MTU, route:
Target Pod name/UID/node, PodIP/podIPs, listener IP:port:
Service type, ipFamilies/ipFamilyPolicy/clusterIPs/selector/port:
EndpointSlices by addressType, addresses, ports, readiness:
CNI name/version, datapath mode, tunnel/encapsulation/encryption:
Outer IP family, node underlay IPs, interfaces, tunnel/physical MTUs:
Underlay route/PMTU evidence, intermediate VPN/peering/MTU transitions:
Overlay overhead calculation assumptions (headers/options/tags):
IPv4 PMTUD (DF, ICMP type3 code4), IPv6 PTB type2:
TCP SYN MSS, data size, Seq/Ack/retransmits/zero-window:
UDP/QUIC datagram lengths or PMTU probes if applicable:
A/B tests: same-node vs cross-node, direct PodIP vs Service:
A/B tests: IPv4 vs IPv6, small vs large, request vs response:
DNS A/AAAA and client's actual selected address family:
NetworkPolicy/CNI/host firewall/cloud ACL/return path:
Capture points, capture filters, snaplen, packet drops, offloads:
Clock sync/offset when comparing multi-node captures:
Kubelet/CNI/app/proxy/TLS/service/backend logs if authorized:
Proven findings (source/time/packet/counter):
Counter-evidence and non-excluded hypotheses:
Measurement limitations: permissions, missing tools, unavailable counters:
Approved remediation plan, risk, owner, rollback:
Post-fix verification per IP family/size/node/flow:
Error rate, p95/p99 latency, TCP retries, and business outcome:
~~~

### Illustrative Test Result Table

| Source -> destination | IP family | Size/path | Hypothetical result | Right interpretation |
| --- | --- | --- | --- | --- |
| Pod A -> Pod B same node | v4 | Small echo | Pass | Local path works for small ICMP |
| Pod A -> Pod B same node | v4 | 1450 B datagram | Pass | Local path admits packet under probe conditions |
| Pod A -> Pod C cross node | v4 | Small echo | Pass | Cross-node small ICMP works |
| Pod A -> Pod C cross node | v4 | 1450 B datagram | Timeout | Suspect size-dependent cross-node path; drop hop unknown |
| Pod A -> Pod C cross node | v4 | 1400 B datagram | Pass | Lowering size changes outcome; PMTU signaled |
| Pod A -> Pod C cross node | v6 | Small echo | Pass | Small IPv6 passes; large PMTU unverified |
| Pod A -> Pod C cross node | v6 | 1450 B datagram | Timeout | Check IPv6 PTB/outer family/path and policy |
| Pod A -> Service VIP | v6 | TCP handshake | Pass | Some backend/path completed handshake then |
| Pod A -> Service VIP | v6 | Large HTTP response | Timeout | Correlate exact backend, TCP retransmits, and app logs |

**Do not state an exact PMTU integer from just two pass/fail probes**: you know only that behavior shifted across that tested size interval alongside possible confounders like ICMP rate limiting, app framing, capture gaps, or MTU caches. To narrow a threshold, test intermediate sizes **in an authorized lab** while checking ICMP/PTB and live packets.

### Report Distinguishing Facts, Hypotheses, and Decisions

| Certainty level | Example phrasing |
| --- | --- |
| **Fact** | “Node A egress observed outer-IPv4 VXLAN total length 1500; gateway emitted ICMP type3/code4 next-hop MTU 1480 for matching quoted flow.” |
| **Bounded fact** | “No ICMP error observed on source node during 20s capture; BPF, offloads, and capture drops not yet verified.” |
| **Hypothesis** | “PMTUD feedback is lost on return path, causing sender to continue emitting oversized outer packets.” |
| **Falsification needed** | “Check firewall counters and two-sided captures on ICMP return leg; verify post-feedback outer packet sizes.” |
| **Approved decision** | “Fix exact ACL/MTU design per owner, small rollout with rollback, re-measure cross-node v4/v6 sizes and API p99.” |

## 18. Key Points to Remember

**Pod MTU is not underlay path MTU.** Overlays can add VXLAN/Geneve/outer IP/UDP/Ethernet headers as well as encryption/nested tunnel layers. Under baseline VXLAN math, **outer IPv4 adds ~50 B and outer IPv6 adds ~70 B**; a 1500 underlay PMTU thus yields hypothetical inner limits near 1450/1430 B, not universal default settings across all CNIs.

**Small pings, healthy DNS, and completed TCP handshakes do not rule out PMTU black holes.** Test large packets over the **exact same flow/path**, record TCP MSS/Seq/Ack, IPv4 DF with **ICMPv4 Fragmentation Needed type 3 code 4**, IPv6 **Packet Too Big type 2**, and the return path. Never mistake host-pcap GSO/TSO for wire frames, and never sum tunnel overhead without knowing the real outer IP family and route.

**Dual-stack must be verified layer by layer and family by family.** A node having IPv6 does not prove CNI allocated Pod IPv6; a Pod having `fe80::` does not mean routable IPv6; a Service having two ClusterIPs and DNS A/AAAA does not prove both **IPv4/IPv6 EndpointSlices are ready**. When IPv4 passes while IPv6 fails, inspect **PodIPs, Service/EndpointSlices, client address selection, IPv6 routes/ND, NetworkPolicy, CNI dataplane, and ICMPv6 PTB** before touching DNS or turning off IPv6.

The workflow is **confirm cluster/Pod/node and symptom → trace Pod/Service/overlay/underlay path → budget MTU and overhead on real routes → compare IPv4/IPv6, local/cross-node, small/large → capture ICMP/PTB and TCP/UDP across hops → find first hop where packets stall → correlate app/logs → apply approved change and re-measure**. Without timestamped, flow-exact evidence, **never guess changes to MTU, MSS, CNI, Services, or firewalls**.
