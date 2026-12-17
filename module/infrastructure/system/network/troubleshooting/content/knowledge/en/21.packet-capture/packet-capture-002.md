# Identifying the Right Interface, Traffic Direction, and Network Namespace

## Lesson Objectives

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module. A PCAP file missing a TCP SYN, DNS query, or HTTP request **is not sufficient to conclude the packet was never sent**. The investigator may have captured on the wrong interface, wrong direction, wrong network namespace, used a filter matching post-NAT addresses incorrectly, observed the wrong leg relative to a proxy, or the packet may have traversed a datapath invisible at the chosen capture point.

The goal of this lesson is to practice an **identify observation point first, capture second** workflow: starting from the symptom, determine the real process, socket/5-tuple, ingress/egress interface, routing domain, container/Pod namespace, and proxy, firewall, LB, NAT, and tunnel boundaries. Then place captures on edges capable of falsifying hypotheses rather than capturing everything and searching randomly.

By the end of this lesson, you will be able to:

- Distinguish **network interfaces**, **IP addresses**, **routes/next hops**, **network namespaces**, **VRFs**, **network bridges**, **veth pairs**, and **tunnels**, and know which determines where packets appear.
- Identify the **true client/source**, real TCP/UDP destination, and flow interface for IPv4/IPv6, including when the client uses a forward proxy, sidecar, or multi-record DNS.
- Select capture points across **client, pre/post-router/firewall, proxy downstream/upstream, Pod, node, and server**, and correlate both directions using timestamps and flow IDs.
- Use `ip`, `ss`, `tcpdump`, `tshark`, Wireshark, `ip netns`, `nsenter`, and equivalent platform tools within authorized boundaries.
- Accurately interpret the behavior and limits of `tcpdump -i any`, `-Q in/out`, BPF capture filters, Wireshark display filters, and interface names.
- Recognize **capture loss, snaplen/truncation, checksum offloading, GRO/GSO/TSO, VLAN tag stripping, and XDP/eBPF/hardware offload**, along with other causes of incomplete PCAP data.
- Write a "**seen / not seen / unverified**" evidence table to choose the next test without changing DNS, firewall, routing, or restarting services by guesswork.

> **Key message:** A packet capture is a **snapshot from a single vantage point**, not a camera covering the entire network. Not seeing a packet on one interface is different from proving it was dropped end-to-end.

## 1. Opening Problem: Does "No SYN Seen" Really Mean the Client Didn't Send It?

Suppose an application inside a Kubernetes Pod calls `https://api.example.com/health`, and the client reports a **TCP connect timeout**. An investigator SSHs into the node and runs:

```bash
sudo tcpdump -ni eth0 'host 203.0.113.80 and tcp port 443'
```

No packets appear. A hasty conclusion is "the app never sent the request" or "DNS failed." Yet other possibilities include:

- The Pod uses a **veth/overlay interface**, and the real node egress is `ens192`, not `eth0`.
- The app uses a **forward proxy**; the real TCP destination is `10.20.0.10:3128`, not `203.0.113.80:443`.
- DNS selected an **AAAA** record, so the real connection uses IPv6 `2001:db8:20::80` while the filter matches only IPv4.
- Traffic traverses a **WireGuard tunnel `wg0`**, overlay `vxlan0`, or a different egress gateway.
- The CNI uses an **eBPF datapath** and the capture hook sits off the packet's processing branch.
- A firewall or NAT **translated addresses/ports**, so downstream filters no longer match the original tuple.
- The capture started only after the request timed out, or dropped-packet counters indicate the PCAP lost packets.
- The process reused a **previously opened TCP socket**: new requests emit no SYN.
- Packets travel over **loopback** to a local proxy/sidecar and never appear on a physical NIC as expected.

To investigate properly, start from the **actual process and flow**, then pick the interface.

### 1.1. Minimal Question Flow

```text
Which application is failing?
    |
    v
Which host/VM/Pod/container/network namespace runs the process?
    |
    v
Which IP:port does the application open its TCP/UDP connection to?
    |               \
    |                \-- Proxy/sidecar? Real target may be the proxy
    v
Which source IP, interface, and next hop does kernel/VRF/policy pick?
    |
    v
On which interface and in which direction is the packet observed?
    |
    v
Do tuple and protocol change after NAT/bridge/tunnel/proxy?
    |
    v
Where should a second capture sit to see how far the packet gets?
```

**Rule:** A measurement taken from an admin laptop does not represent the routes, interfaces, and sockets of the Pod/VM experiencing the failure.

## 2. Understanding the "Right Interface" Through Packet Paths

### 2.1. Network Interfaces Come in Many Types

| Interface Type | Examples | Capture Considerations |
|---|---|---|
| **Physical Ethernet NIC** | `eth0`, `ens160`, `enp3s0` | Sees host/interface traffic at OS point; does not by default see every switch port |
| **Loopback** | `lo` | Local-to-local traffic; may never touch physical NICs |
| **Veth pair** | `eth0` in Pod, `veth...` on node | Two ends live in different network namespaces; identify pair and direction |
| **Bridge** | `br0`, `docker0`, `cni0` | May see bridge-handled traffic, though exact visibility depends on datapath |
| **VLAN subinterface** | `eth0.100` | Sees VLAN-tagged/separated traffic; NIC offload can alter visible tags |
| **Bond/team** | `bond0`, `team0` | Packets may traverse different physical members depending on hash/mode |
| **Tunnel/VPN** | `tun0`, `wg0`, `vxlan0`, `gre0` | Inner packets and outer encapsulated packets are two distinct vantage points |
| **Virtual machine NIC** | `ens192` inside VM | Guest typically sees only its vNIC traffic, not all hypervisor packets |
| **Container/Pod interface** | `eth0` inside container | Same name `eth0` as host does **not mean the same interface** |
| **Traffic mirror/SPAN interface** | Dedicated monitor port | Sees only what the mirror session supplies; may drop/omit under load |
| **SR-IOV VF/DPDK** | VM/Pod VF, userspace NIC | Packets may bypass normal kernel capture hooks |

Having the same name `eth0` in two network namespaces **does not mean the same interface**. Always correlate namespace + interface index/name + IP address + topology.

### 2.2. Every Interface Has One Perspective

Suppose a host has two NICs:

```text
Application A
    |
    +--> eth0: 10.10.1.15/24, default route to Internet
    |
    +--> eth1: 10.30.0.15/24, private/backend network
```

If the application connects to `10.30.0.25:8443`, routing likely picks `eth1`. Capturing with `-i eth0` and seeing nothing is normal. Similarly, a server with **policy routing** selects interfaces by source IP, fwmark, or VRF; inspecting only the default route is insufficient.

### 2.3. Expected Path vs. Observed Path

```mermaid
flowchart LR
    A["Process<br/>network namespace N"] --> R["Route lookup<br/>source, rule, VRF"]
    R --> V["Internal interface<br/>veth / bridge / lo"]
    V --> T["NAT / tunnel / CNI<br/>may alter tuple"]
    T --> E["Actual egress interface"]
    E --> FW["Gateway / firewall / LB"]
    FW --> B["Server / proxy endpoint"]
```

Each edge can be a **different capture point**. This diagram does not imply every flow passes all hops by default; it helps frame the right questions about which components actually exist.

## 3. Identifying Process, Socket, and Target IP Before Running tcpdump

### 3.1. Distinguish Hostname from Real TCP Endpoint

The URL `https://api.example.com/health` provides a hostname for DNS, TLS SNI, and HTTP `Host`/`:authority`. Yet the TCP connection might go to:

- IPv4 `203.0.113.80:443` from an A record.
- IPv6 `[2001:db8:20::80]:443` from an AAAA record.
- Forward proxy `10.20.0.10:3128` via HTTP `CONNECT`.
- Local sidecar `127.0.0.1:15001` or an address redirected by CNI/iptables/eBPF.
- A CDN/LB VIP different from the backend IP logged in application logs.

If the target is an **L7 reverse proxy**, there is also an independent upstream connection proxy→service. A client-side packet filter cannot observe the proxy's upstream socket.

### 3.2. Linux Observation Commands

```bash
# View all TCP sockets and owning processes when permissions allow.
ss -tnp
ss -ltnp

# UDP sockets if the app uses DNS or QUIC.
ss -unp

# Check DNS via system resolver; does not guarantee app uses the same resolver.
getent ahosts api.example.com

# Inspect proxy environment variables in the active environment (redact secrets).
env | grep -iE '^(http_proxy|https_proxy|all_proxy|no_proxy)='
```

**Limits of `ss`:** It sees only sockets in the **current network namespace**, and process details require appropriate privileges. Short-lived connections may close before you run the command. With HTTP/2, many requests can share **one already-open socket**; do not expect a fresh socket/SYN per request.

### 3.3. Connections Do Not Always Start with SYN Inside the Capture Window

```text
09:00:00  TCP SYN -> SYN,ACK -> ACK (socket opened)
09:00:01  HTTP request #1 / response #1
09:01:00  HTTP request #2 / response #2 over SAME socket
09:01:10  You start capturing only from this moment
```

A capture starting at 09:01:10 will lack the SYN of a connection opened at 09:00:00. This **does not prove there is no TCP connection**. When checking reuse/keepalive, inspect `ss`, proxy connection IDs, packet history, and socket creation time; start capturing **before** the event you want to observe.

## 4. Route Lookup: Answering "Where Will the Packet Exit?"

### 4.1. Check IPv4 and IPv6 Separately

```bash
# List interfaces, addresses, and link state.
ip -br address
ip -d link show

# IPv4 routes and policy rules.
ip -4 rule show
ip -4 route show table all
ip -4 route get 203.0.113.80

# IPv6 routes and policy rules.
ip -6 rule show
ip -6 route show table all
ip -6 route get 2001:db8:20::80

# Neighbors / next hops (IPv4 ARP, IPv6 NDP).
ip -4 neigh show
ip -6 neigh show
```

Hypothetical example:

```text
$ ip -4 route get 203.0.113.80
203.0.113.80 via 10.10.1.1 dev ens160 src 10.10.1.15
```

This shows what the kernel **expects** to pick—`ens160`, source `10.10.1.15`, gateway `10.10.1.1`—for that lookup context, but it does not prove packets actually left `ens160`. If the socket binds a different source, or uses fwmark policy, VRF, tunnels, or an explicit proxy, this lookup may not match the real flow.

### 4.2. Routing by Source/VRF/Policy

```bash
# When the process source IP is known, test matching route context.
ip -4 route get 203.0.113.80 from 10.10.1.15

# Read all routing tables and policy rules that can alter paths.
ip -4 rule show
ip -4 route show table all

# Inspect links attached to VRFs/tunnels/bridges on the host.
ip -d link show
```

**Never assume** `ip route get` without mark/VRF fully simulates a socket: policy routing can depend on incoming interface, TOS, fwmark, cgroup/UID, and other attributes. If a real flow takes a different route than expected, record **socket/source/namespace/mark** before claiming kernel routing is wrong.

### 4.3. Return Path Also Needs Its Own Interface

If the client sends SYN via gateway A while the server returns SYN-ACK via firewall B, capturing only at A shows outbound traffic with no reply. That alone does not prove A dropped the packet. Check the **server egress route toward the source IP the server actually sees post-SNAT**, state ownership, and intermediate routers.

## 5. Traffic Direction: "in/out" Does Not Mean "request/response"

### 5.1. Two Distinct Concepts

- **Interface direction:** Whether a packet enters (**in**) or leaves (**out**) an interface at the capture point.
- **Application direction:** Client sends request, server sends response.
- **TCP direction:** Original vs. reply traffic within a 5-tuple.
- **Firewall direction:** Ingress/egress zone or policy direction per design/vendor.

On a client, a SYN request is typically **out** and SYN-ACK is **in**. On a server, SYN is typically **in** and SYN-ACK is **out**. On an intermediate firewall, the **same request** is **in on the client-facing interface and out on the server-facing interface**.

### 5.2. Observation Table for One Handshake

| Capture Point | Packet | Expected Interface Direction | Application Role |
|---|---|---|---|
| Client `eth0` | Client→server SYN | Out | Initiating connect |
| Firewall `lan0` | Client→server SYN | In | Client-side ingress |
| Firewall `wan0` | Client→server SYN | Out | Server-side egress |
| Server `eth0` | Client→server SYN | In | Receiving connect |
| Server `eth0` | Server→client SYN-ACK | Out | Replying to connect |
| Firewall `wan0` | Server→client SYN-ACK | In | Return-path ingress |
| Firewall `lan0` | Server→client SYN-ACK | Out | Return-path egress |
| Client `eth0` | Server→client SYN-ACK | In | Receiving reply |

This assumes a **no-proxy, no-special-NAT model** routed symmetrically through the same firewall. With NAT, tuples change; with proxies, a new TCP connection starts at the proxy; with asymmetric routing, the reply may traverse another device.

### 5.3. tcpdump `-Q in/out`: Useful with Limitations

On platforms and libpcap/tcpdump versions that support it:

```bash
# Ingress packets only on interface eth0.
sudo tcpdump -ni eth0 -Q in 'tcp port 443'

# Egress packets only on interface eth0.
sudo tcpdump -ni eth0 -Q out 'tcp port 443'

# No direction restriction.
sudo tcpdump -ni eth0 'tcp port 443'
```

**Keep in mind:**

- `-Q` may be **unsupported** or behave with limitations depending on OS, link type, interface, and capture driver.
- With `-i any`, Linux cooked capture, bridges, veths, or redirected traffic, inbound/outbound semantics can diverge from intuitive request/response.
- Direction on a host interface **does not carry the same meaning** as direction on the Pod-end of a veth.
- For critical incident analysis, **do not rely solely on `-Q`**; verify source/destination IP/port, TCP flags, and true flow direction.
- If a direction filter drops expected packets, test briefly **without direction filtering** before blaming the network.

## 6. `tcpdump -i any`: Exploratory Tool, Not an All-Seeing Vantage Point

### 6.1. When to Use `any`?

On Linux, `any` is a special libpcap capture pseudo-interface useful when **you do not yet know which interface carries the traffic** inside the **current network namespace**.

```bash
# Quick exploration of active interfaces in the current namespace.
sudo tcpdump -ni any -nn -tttt -c 80 \
  '(tcp port 443) or (udp port 53) or (tcp port 53)'
```

Once packets appear, use metadata/interface clues, routing, and `ip -d link` to pick a **specific interface** for confirmatory measurement. If you need Ethernet source/destination MACs, VLAN tags, or clear direction, capture on an interface with the appropriate link-layer type.

### 6.2. Important Limitations of `any`

- **Does not cross network namespace boundaries:** `-i any` on the host does not automatically capture all packets inside Pod netns or VM guests.
- **Does not observe all hardware/DPDK/eBPF bypass paths:** some traffic sits outside regular libpcap capture hooks.
- **Uses Linux cooked capture (SLL/SLL2)** instead of raw Ethernet headers; link-layer fields and semantics differ from `-i eth0 -e`.
- **Can show the same packet multiple times** as it crosses veth/bridge/loopback/forwarding paths within the namespace; do not hastily call that a TCP retransmission.
- **May miss newly created interfaces** or interfaces not enumerated properly by libpcap on a given platform; verify capture scope.
- **Does not guarantee full "pre-NAT" and "post-NAT" visibility:** kernel capture hook positions and datapaths vary.
- Easily pulls in unrelated traffic, increasing **capture drops** and exposure risk.

### 6.3. Two-Phase Selection

**Discovery phase:** short capture, capped by packet count/time and metadata-only, to find the real interface/destination.

**Proof phase:** place targeted filters on the two relevant interfaces/points, start captures **simultaneously** before reproduction, and cross-check logs/counters. Do not use a single `-i any` file as sole proof that a packet exited the physical NIC.

## 7. Network Namespaces: The Most Common Trap in Containers

### 7.1. Each Network Namespace Has Its Own Interfaces/Routes/Sockets

A Linux network namespace can have isolated:

- Interfaces, IP addresses, loopback.
- Route tables, policy rules, neighbor caches.
- TCP/UDP socket tables and network stack state.
- Netfilter/conntrack state scoped to the namespace and datapath.

A process inside a Pod sees the Pod's `eth0`, `lo`, and routes; a host process sees host NICs, veth peers, bridges, and host routes. Running `tcpdump -i eth0` on the host is **not** running `tcpdump -i eth0` inside the Pod.

### 7.2. Veth Pair Illustration

```text
Pod network namespace                  Host/node network namespace
+------------------------------+     +----------------------------------+
| Pod process                  |     |                                  |
|  TCP 10.42.5.17:51500        |     |                                  |
|         |                    |     |                                  |
|       eth0  <--- veth pair --------> vethXYZ (host-side peer)        |
|         |                    |     |          |                       |
+------------------------------+     |     CNI bridge / eBPF / route    |
                                     |          |                       |
                                     |        ens192 --> gateway        |
                                     +----------------------------------+
```

The **same packet** may be observed at:

1. Pod `eth0`.
2. Host-side veth.
3. CNI bridge/TC/XDP processing point.
4. Node egress NIC `ens192`.

However, **there is no guarantee** every packet appears at all four places: policy may drop it early, NAT may change its tuple, tunnels may encapsulate it, or datapath offload/direct routing may bypass the drawn bridge.

### 7.3. Finding the Process's Correct Network Namespace

On a Linux host with appropriate permissions, read-only checks include:

```bash
# Named namespaces created via ip netns; does not list all container namespaces.
ip netns list

# Inspect namespace of a process with known PID.
readlink /proc/12345/ns/net

# Inspect current shell namespace for comparison.
readlink /proc/self/ns/net

# View interfaces and routes inside a named namespace (read-only).
sudo ip netns exec demo-ns ip -br address
sudo ip netns exec demo-ns ip -4 route show
```

`ip netns list` may be **empty** even when many Pods/containers exist: runtime-created netns are not necessarily registered under `ip netns`. With container runtimes, identify the Pod/container process PID using approved operational tools, then inspect that PID's netns.

**Do not blindly use example PID `12345`**; obtain and verify the actual PID of the target container/Pod before proceeding.

### 7.4. Capturing in a Namespace by Verified PID

With `CAP_SYS_ADMIN`/`CAP_NET_RAW` or equivalent authorization and tooling, an administrator can run:

```bash
# Example only: replace 12345 with verified target process PID.
sudo nsenter -t 12345 -n ip -br address
sudo nsenter -t 12345 -n ip -4 route get 203.0.113.80

# Capture inside the process's netns, on the eth0 that process sees.
sudo nsenter -t 12345 -n tcpdump -ni eth0 \
  -s 160 -c 200 -w /tmp/pod-flow.pcap \
  'tcp port 443'
```

`nsenter -t PID -n` runs the **command inside that PID's network namespace**; the `tcpdump` binary can reside on the host without being installed inside the container. However, opening the output file is affected by mount namespaces and permissions depending on how `nsenter` is invoked, so verify the output file and actual path before handoff.

**Safety:** Entering a namespace is strictly for observation—do not edit routes/`ip rule`, attach/detach interfaces, or enable unauthorized promiscuous mode. In Kubernetes or multi-tenant environments, coordinate with node/security admins.

### 7.5. Reading from a Pod via kubectl When Authorized

```bash
# Check which node and IP the Pod has.
kubectl -n demo get pod orders-api-0 -o wide

# Inspect interfaces/routes inside the Pod if image includes iproute2.
kubectl -n demo exec orders-api-0 -- ip -br address
kubectl -n demo exec orders-api-0 -- ip -4 route show
kubectl -n demo exec orders-api-0 -- ip -6 route show
```

Not every Pod has `ip` or `tcpdump`; do not install packages, add capabilities, or spin up privileged debug Pods in production without authorization. When direct Pod capture is unauthorized, use **CNI flow observability**, node captures, or egress gateway logs at appropriate boundaries.

## 8. Bridges, VLANs, Bonds, and Overlays: What Does Each Interface See?

### 8.1. Bridge and veth

A Linux bridge connects veth peers or NICs at Layer 2. Capturing on `br0`, host-side veth, and physical NIC can sometimes show the **same flow multiple times**, yet each point has distinct semantics.

```text
Pod A veth --> Linux bridge --> Pod B veth
                    |
                    +--> Node uplink / tunnel (if present)
```

If Pod A talks directly to Pod B on the same node via a bridge, traffic may **never exit the physical NIC**. Seeing nothing on `ens192` is normal. If traffic uses eBPF direct routing, it may bypass the drawn bridge entirely; always verify the actual datapath.

### 8.2. VLAN: Tags Can Vanish in Captures

An 802.1Q VLAN network may use subinterfaces like `eth0.100` or VLAN ID 100 on switches. However, NIC **VLAN hardware offload** can strip tags before libpcap sees packets, placing the tag in metadata instead of the raw frame.

```bash
# View detailed link info and VLAN subinterfaces.
ip -d link show

# With suitable Ethernet link-layer, -e prints MAC and some L2 details.
sudo tcpdump -eni eth0 -c 40 'tcp port 443'
```

Do not conclude "traffic has no VLAN tag" simply because a PCAP lacks an 802.1Q header field. Check interface/switch VLAN configuration, offload settings, and capture point. Using `vlan` in a `tcpdump` filter shifts BPF offsets in some cases; use it only when tags are genuinely present at that vantage point.

### 8.3. Bond: Logical Device vs. Physical Members

On bonded interfaces, routing may return `bond0`, while packets actually traverse `eno1` or `eno2` based on hashing/mode. To locate the physical link carrying packets:

- Check bond/team configuration with system tools.
- Inspect interface counters.
- Capture `bond0` and relevant physical member(s) if authorized.
- Remember that **flow hashes can pin** your target flow to a different member than a test flow.
- When switch port mirroring, mirror the right member(s); never assume one LAG port sees all traffic.

Seeing zero packets on one physical member while the logical bond carries traffic can be normal behavior, not proof of packet loss.

### 8.4. VXLAN/GRE Overlays and Encapsulation

```text
Pod A (inner packet)
10.42.1.5 -> 10.42.2.7, TCP 8080
       |
       v
VTEP / overlay encapsulation
Node A 192.0.2.10 -> Node B 192.0.2.11, UDP VXLAN (commonly 4789)
       |
       v
Node B decapsulation -> Pod B TCP 8080
```

The filter `host 10.42.2.7 and tcp port 8080` on a physical uplink **may match nothing** because outer packets are UDP between node IPs. Capture before/after encapsulation or filter on the exact overlay UDP port. Depending on CNI, port and tunnel protocol vary; do not assume all Kubernetes clusters use VXLAN/4789.

### 8.5. Identifying Tunnel Traffic in Captures

| Capture Point | What Is Visible | Evidence / Tools to Correlate |
|---|---|---|
| Pod `eth0` | Inner source/destination, application TCP/UDP | Pod routes, CNI policies |
| Host-side veth/bridge | Inner traffic or transformed packets per datapath | veth peer, bridge/TC/eBPF |
| Physical node NIC | Outer node↔node traffic (VXLAN/GRE/IPsec/WireGuard) | CNI/tunnel config, physical routes |
| Remote node tunnel interface | Inner packet after decapsulation | Tunnel metadata, CNI counters |
| Server Pod | Packet arriving in target namespace | Listeners/sockets and app logs |

If you capture only the outer tunnel, **do not claim you observed the HTTP request inside**, especially when the tunnel is encrypted.

## 9. VPN, IPsec, WireGuard: Inner and Outer Are Two Separate Views

A user connects to an API over VPN:

```text
Application
   |
   | Inner: 10.8.0.10 -> 10.30.0.25:443 TCP
   v
tun0 / wg0 / IPsec virtual path
   |
   | Outer: 192.0.2.10 -> VPN gateway 198.51.100.30
   | UDP/ESP or actual encapsulation protocol
   v
Physical eth0 -> Internet -> VPN gateway -> Backend
```

Capturing on `tun0`/`wg0` exposes **inner IP/TCP**. Capturing on `eth0` shows **outer encrypted VPN packets**, hiding `10.30.0.25:443`. Filtering `host 10.30.0.25 and tcp port 443` on the physical uplink will not match outer packets.

### 9.1. Pick the Capture Point by Question

- **Did the app send SYN toward the backend over VPN?** Capture inner on the tunnel interface or inside the app namespace.
- **Did encrypted tunnel packets leave the machine?** Capture physical uplink filtering outer peer/protocol.
- **Did the VPN gateway decapsulate and forward?** Capture tunnel ingress and backend-side egress at the gateway.
- **Are return replies lost?** Capture server egress, gateway return, and client tunnel ingress.
- **MTU/PMTUD issues?** Record packet sizes, retransmissions, ICMP/ICMPv6 Packet Too Big, and tunnel overhead.

Do not change MTU, VPN routes, or disable encryption before isolating the failing segment.

### 9.2. A Common Mistake

```bash
# Wrong context if inner flow is encrypted outside eth0:
sudo tcpdump -ni eth0 'host 10.30.0.25 and tcp port 443'

# Measure near app, if real VPN interface is wg0:
sudo tcpdump -ni wg0 'host 10.30.0.25 and tcp port 443'

# Measure outer path on eth0 using real peer gateway;
# replace example filter per VPN deployment:
sudo tcpdump -ni eth0 'host 198.51.100.30'
```

The second and third commands **answer different questions**. An inner SYN on `wg0` does not prove encrypted outer packets left `eth0`; outer packets leaving `eth0` do not prove the remote gateway forwarded the inner packet to the backend.

## 10. Proxies, LBs, NAT: Must Capture Each Leg

### 10.1. Forward Proxy: Real TCP Destination Is the Proxy

Suppose a client uses `HTTPS_PROXY=http://proxy.corp.example:3128`:

```text
Client                  Forward proxy                    Origin
  |                         |                                |
  | -- TCP A:3128 ---------> |                                |
  | -- CONNECT origin:443 -> |                                |
  | <- 200 Connection Established (if allowed)               |
  |                         | -- TCP B:443 -----------------> |
  |                         |                                |
  | <== TLS inside tunnel (if proxy does not intercept) ====> |
```

Filtering `tcp port 443` on the client NIC may yield **zero packets** because the client's outer TCP connection to the proxy uses port `3128`; HTTPS/TLS to origin runs **inside the CONNECT tunnel**. If the proxy performs TLS interception, there are two independent TLS sessions.

Diagnostic check:

```bash
# Read actual remote/proxy in curl logs; omit secrets from reports.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

In reports, treat **client→proxy** and **proxy→origin** as two separate segments requiring distinct measurements, especially when the client receives HTTP 502/504 from the proxy.

### 10.2. Reverse Proxy / L7 LB: Frontend and Upstream Are Two TCP Connections

```text
Client                    Reverse proxy                   Backend
10.10.1.15                203.0.113.80                    10.30.0.25
     |                          |                                |
     | -- TCP/TLS A:443 -------> |                                |
     |                          | -- TCP/TLS B:8080 ------------> |
     |                          | <--- HTTP/gRPC response ------ |
     | <--- HTTP 200/502/504 --- |                                |
```

If the client receives HTTP 502 and frontend TCP/TLS capture looks clean, move the capture to the **proxy upstream interface/namespace** targeting the real `10.30.0.25:8080`. Do not use a laptop TCP/443 capture to blame backend RSTs or upstream TLS errors.

### 10.3. NAT Changes Tuples Across Sides

```text
Pre-SNAT:
  10.10.1.15:51500 -> 203.0.113.80:443 TCP

Post-SNAT:
  198.51.100.25:62011 -> 203.0.113.80:443 TCP

Reply pre-reverse-NAT:
  203.0.113.80:443 -> 198.51.100.25:62011

Reply post-reverse-NAT:
  203.0.113.80:443 -> 10.10.1.15:51500
```

When comparing PCAPs across NAT:

1. Obtain mappings from the firewall/conntrack/session table at the right owner.
2. Record original/reply 5-tuples and timestamps.
3. Use TCP seq/ACK, packet sizes, and timing to assist matching.
4. If a proxy terminates TCP, **do not** use TCP seq/ACK to match two independent connections; use request/trace/connection IDs.

### 10.4. Capturing Before or After NAT on the Same Linux Host?

Netfilter has multiple hooks and priorities; packet captures on Linux interfaces observe packets at specific datapath points that vary with bridges, tc/eBPF, XDP, routing, or offloading. There is no universal rule valid across every system saying:

> "Capturing `-i lan0` always sees pre-NAT packets, and `-i wan0` always sees post-NAT packets."

Always **read actual tuples in the PCAP**, NAT mappings, and the platform's hook/config layout. If a `wan0` filter uses source `10.10.1.15` while traffic is SNATed to `198.51.100.25`, you can miss every packet even though they were forwarded.

## 11. BPF Capture Filters and Wireshark Display Filters Are Two Different Things

### 11.1. Capture Filters Apply Before Saving

`tcpdump`/libpcap BPF examples:

```bash
# TCP 443 only for one IPv4 endpoint (use when endpoint IP is confirmed).
sudo tcpdump -ni eth0 -c 100 \
  'host 203.0.113.80 and tcp port 443'

# Traditional DNS on UDP/TCP port 53.
sudo tcpdump -ni eth0 -c 100 \
  'udp port 53 or tcp port 53'

# TCP SYN without ACK, e.g., finding connection attempts.
sudo tcpdump -ni eth0 -c 100 \
  'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
```

If a capture filter **does not match**, the packet is discarded and cannot be recovered from the PCAP file. Build filters matching the actual **IP family, port, and vantage point**, keeping them reasonably broad during initial discovery.

### 11.2. Display Filters Apply After Saving

In Wireshark:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
dns
tls.handshake.type == 1
http.response.code >= 400
ip.addr == 203.0.113.80
ipv6.addr == 2001:db8:20::80
tcp.stream == 3
```

**Never** pass `tcp.analysis.retransmission` or `ip.addr == ...` directly to `tcpdump` as a capture BPF. In `tshark`, `-f` specifies a capture filter while `-Y` specifies a display filter on decoded packets.

### 11.3. Wrong Filters Cause "False Packet Loss"

| Mistake | Why It Drops Packets | How to Check |
|---|---|---|
| Filtering IPv4 when client picked AAAA | Traffic uses IPv6 | Check DNS/client remote IP, capture `ip6` |
| Filtering origin IP while client uses proxy | Real TCP target is the proxy | Read proxy config/socket/verbose logs |
| Filtering port 443 post-DNAT to 8443 | Egress packet changed destination port | Check NAT mapping, filter right port per side |
| Filtering Pod IP on physical VXLAN | Outer IP is node-to-node UDP tunnel | Capture inner in Pod/tunnel or outer by peer |
| Filtering `tcp` when browser uses HTTP/3 | QUIC uses UDP/443 | Check ALPN/protocol and filter UDP |
| Filtering `src host client` post-SNAT | Source IP was translated | Obtain translated tuple |
| Filtering `-Q out` on server for inbound SYN | Wrong interface direction | Omit `-Q` temporarily or use `in` |
| Filtering TCP SYN during HTTP/2 socket reuse | No new SYN is emitted | Capture open connection earlier or data packets |
| Filtering target host when hunting ICMP | Router ICMP uses a different source IP | Include `icmp`/`icmp6` appropriately |

### 11.4. Avoid Leaving Overly Broad Filters as Production Defaults

```bash
# On a quiet/lab host, print metadata for 50 packets to find the interface.
sudo tcpdump -ni any -c 50 -s 96 \
  'tcp or udp or icmp or icmp6'
```

Even with `-s 96`, packet metadata can expose internal IPs, DNS names, SNI, or partial payloads; no capture is "automatically harmless" without reviewing data sensitivity. On high-traffic production nodes, even this filter can capture substantial volume; ensure proper authorization, duration limits, and secure storage.

## 12. Capture Before Reproduction: Timestamps, Snaplen, and Capture Loss

### 12.1. Capture Both Sides Over the Same Window

```text
09:10:00.000   Start capture at client
09:10:00.000   Start capture at firewall ingress
09:10:00.000   Start capture at firewall egress
09:10:00.000   Start capture at server
09:10:02.000   Trigger one approved request
09:10:05.000   Record client error/status
09:10:06.000   Stop all captures, collect counters
```

Clocks across hosts may drift; record UTC offsets, NTP sync state, and timestamp precision. Without clock sync, align using TCP sequence numbers, NAT mappings, request IDs, and distinctive events; never assume timestamps a few milliseconds apart belong to the same flow without tuple correlation.

### 12.2. Choosing Appropriate Snaplen

`tcpdump -s <N>` caps bytes saved per packet. `-s 0` typically requests full-packet capture in modern builds, but:

- **Full payloads** may contain cookies/tokens, DNS data, business records, or personal data.
- Smaller snaplen can suffice for IP/TCP headers, yet truncate TCP options or tunnel/IPv6 extension headers if set too low.
- With VXLAN/MPLS/encapsulation, overhead pushes inner headers deeper; `-s 96` may be too short to inspect inner TCP.
- TLS handshake dissection may require more bytes and still leave later flights encrypted; do not capture full payloads merely to see FIN/RST.

Good practice is **metadata first**, increasing snaplen only within scoped, authorized bounds when the diagnostic question strictly demands it.

### 12.3. Limiting Duration and Packet Count

```bash
# Short window, capped at 120 packets; write file for offline analysis.
sudo tcpdump -ni eth0 -s 160 -c 120 \
  -w /tmp/flow-short.pcap \
  'host 203.0.113.80 and tcp port 443'

# On Linux with GNU timeout, example running at most 20 seconds.
sudo timeout 20 tcpdump -ni eth0 -s 160 \
  -w /tmp/flow-20s.pcap \
  'host 203.0.113.80 and tcp port 443'
```

`/tmp` paths are illustrative only. In practice, save files in authorized directories—never write sensitive captures to shared directories or personal machines. If `timeout` is unavailable, use the capture tool's built-in duration option or controlled manual stopping.

### 12.4. Reading Capture Packet-Drop Counters

When stopped, `tcpdump` typically outputs something like:

```text
120 packets captured
150 packets received by filter
20 packets dropped by kernel
```

These counters have OS/libpcap-specific semantics and do not necessarily relate by simple subtraction. However, if **packets dropped by kernel** rises, the PCAP may be missing packets. Reduce volume, narrow filters/windows, tune buffers, and cross-check another capture point.

**Absence of SYN in a PCAP with significant capture drops is insufficient to conclude SYN never arrived.**

### 12.5. Ring Buffers and Traceability

For intermittent faults, tools support file rotation by size/time. Continuous captures must comply with security, disk capacity, and operational authorization. Never leave long-running full-payload host captures running simply because a bug is hard to reproduce.

When using `dumpcap`/`tshark` or observability platforms, record **drop counts, filters, interface IDs, snaplen, capture window, and retention policy** so findings remain reproducible.

## 13. Offloading and Accelerated Forwarding: PCAP Is Not Raw Wire State

### 13.1. Checksum Offloading

For outbound TCP, the OS may pass packets with incomplete checksums to the NIC, and the **NIC computes the wire checksum**. Host `tcpdump` may display "bad TCP checksum" even though packets transmitted on the wire are completely valid.

```text
Host TCP stack: checksum incomplete
        |
        v
tcpdump observes outbound packet
        |
        v
NIC computes checksum before wire transmission
```

Do not infer checksum corruption **solely from outbound checksum warnings in a local PCAP**. Cross-check captures at the receiving device or offload settings provided by administrators. Never disable production checksum offload just to make Wireshark look clean.

### 13.2. GSO/TSO/GRO/LRO and "Oversized Packets"

| Mechanism | Effect Observable in Host Capture | Interpretation Trap |
|---|---|---|
| **TSO / GSO** | Large outbound packet/segment before NIC/kernel segments into wire frames | Assuming wire MTU frames are oversized |
| **GRO / LRO** | Multiple inbound wire segments merged moving up the stack | Assuming peer sent a single huge TCP packet |
| **Checksum offload** | Outbound checksum incomplete in PCAP | Assuming data corrupted in transit |
| **VLAN stripping/insertion** | 802.1Q tag missing or shifted in host capture | Assuming VLAN ID was lost |
| **Flow/hardware offload** | Part of forwarded traffic bypasses expected capture hook | Assuming traffic never traversed the device |
| **XDP/eBPF early drop/redirect** | Packets processed before libpcap capture hook | Absence in `tcpdump` does not mean absence at NIC |

To verify **wire behavior**, capture at the peer, a switch mirror, or an appropriate off-host point. Keep in mind mirror devices can drop packets under overload and do not automatically prove zero loss.

### 13.3. Toggling Offload Is Not a Default Diagnostic Step

`ethtool -k` reads NIC offload capabilities on Linux:

```bash
# Read-only offload capabilities/status; changes nothing.
ethtool -k eth0
```

**Disabling TSO/GRO/checksum offload** can increase CPU usage, reduce throughput, and alter issue timing. Perform such changes only in lab or approved canary environments. Capturing both sender and receiver on the same flow is usually far safer and more informative than arbitrary NIC configuration edits.

## 14. VMs, Switch SPAN, TAP, SR-IOV, and DPDK: Wrong Observation Layer

### 14.1. In-VM Capture vs. Hypervisor Capture

A VM guest sees only traffic entering/leaving **its virtual NIC** per virtual switch policy. Capturing on the hypervisor uplink may expose **outer tunnel traffic** or traffic from multiple VMs. Never assume a VM can promiscuously sniff an entire vSwitch, or that one physical NIC sees all VLAN frames.

### 14.2. Switch Mirroring Limitations

A SPAN/mirror session reflects only **configured ports, VLANs, or directions**:

- Port-ingress-only mirroring misses egress replies.
- Mirroring one link of a LAG misses flows hashed onto other members.
- Mirror output bandwidth lower than aggregate traffic drops packets.
- Some switches do not mirror hardware ACL-dropped traffic relative to the hook where you expect it.
- ERSPAN/remote mirroring adds encapsulation and can introduce loss/jitter.

Always document **source ports, directions, VLAN selection, destination monitor port, and counters** of the mirror session.

### 14.3. SR-IOV / DPDK / Userspace Datapaths

With SR-IOV VFs or DPDK, packets can pass directly between hardware queues and userspace applications, **bypassing the standard kernel network stack**. Host `tcpdump -i eth0` will not necessarily see VF/DPDK app traffic.

Investigate according to the actual datapath: NIC hardware counters, virtual functions, vSwitch/OVS datapaths, DPDK telemetry, application-level capture, or authorized mirrors. Never claim "the client sent nothing" from a host kernel PCAP when the flow bypasses the host stack completely.

## 15. IPv4, IPv6, DNS, and HTTP/3: Pick Family/Protocol Before Filtering

### 15.1. Compare IPv4 and IPv6 from the Right Source

```bash
dig +short api.example.com. A
dig +short api.example.com. AAAA

curl -4 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

If `curl -4` succeeds while `curl -6` times out, check IPv6 source addressing, RA/NDP/default routes, IPv6 firewalls, listener/VIP bindings, and the return path. Never treat `tcpdump -i eth0 'host 203.0.113.80'` as an IPv6 check.

### 15.2. QUIC/HTTP/3 Uses UDP

Browsers may negotiate **HTTP/3 over QUIC/UDP port 443**. Capturing only `tcp port 443` misses application traffic even while QUIC succeeds.

```bash
# Observe both TCP and UDP/443 on an actual interface.
sudo tcpdump -ni eth0 -c 100 \
  'tcp port 443 or udp port 443'
```

If QUIC runs over IPv6, inspect `ip6`, UDP/443, QUIC connection IDs, handshakes, and network logs. QUIC supports connection migration, so 5-tuples can change while maintaining a single logical connection; do not assume two tuples always represent two separate app sessions.

### 15.3. DNS-over-HTTPS and DNS-over-TLS

Seeing no UDP/TCP 53 does not prove a process skipped name resolution. An application or browser may use:

- Local DNS cache or `/etc/hosts`.
- DNS-over-TLS (typically TCP 853).
- DNS-over-HTTPS over HTTPS/HTTP/2 or HTTP/3 to a resolver.
- Application-specific resolvers or a forward proxy performing origin DNS.

Identify the **actual resolver path** instead of capturing port 53 on an arbitrary interface and concluding DNS was never called.

## 16. Reading SYN, ACK, FIN, RST, and Retransmissions by Location

### 16.1. Common Observation Patterns

| Client Capture | Gateway / Firewall Capture | Server Capture | Initial Interpretation |
|---|---|---|---|
| SYN present, no SYN-ACK | Unmeasured | Unmeasured | Unknown where packets were lost |
| SYN present | Ingress present, egress absent | No SYN | Distinguish drop/routing/NAT/capture at gateway |
| SYN present | Ingress+egress present | Server sees none | Inspect gateway→server segment or wrong filter |
| SYN present, no reply | Outbound firewall sees it | Server sees SYN, sends SYN-ACK | Investigate **return path**, not just request |
| RST present | Firewall sees RST | Server did not send RST | Middlebox/proxy may have injected reset; verify |
| TCP completes, TLS hangs | TCP/TLS packets present | TLS endpoint receives ClientHello | Check TLS/MTU/inspection, not just firewall SYN |
| Client receives HTTP 502 | Frontend TCP/TLS OK | Backend unclear | Move capture to proxy→backend leg |
| No SYN during app request | Established socket exists | — | Possible **connection reuse** or capture started late |

### 16.2. Example of a Connection Through a Firewall

```text
Client capture C:
  09:00:01.000 C->S SYN
  09:00:02.000 C->S SYN retransmission

Firewall capture FI (inside):
  09:00:01.002 C->S SYN

Firewall capture FO (outside):
  No matching packets in window

Firewall decision log:
  09:00:01.003 DROP policy_id=demo-deny-44
  original tuple matches C->S SYN
```

This is **strong evidence** that the firewall dropped SYN between FI→FO, provided filters/interfaces/counters are verified and logs match the exact flow. If FO captured on the wrong interface or post-NAT addresses changed, that conclusion would not hold.

### 16.3. SYN-ACK Lost on Return Path

```text
Client C:         SYN outbound, no SYN-ACK seen
Firewall inside:  SYN inbound
Firewall outside: SYN outbound
Server:           receives SYN, sends SYN-ACK
Firewall outside: no SYN-ACK seen (or another FW-B sees it)
```

Since the server sent SYN-ACK, **do not claim the firewall blocked outbound SYN** simply because the client timed out. Check the route from server to the **post-SNAT source**, ECMP, firewall session/NAT ownership, and return-path captures. If SYN-ACK hits another firewall lacking session state, asymmetric routing may cause a stateful drop.

### 16.4. RST and FIN Do Not Guarantee Origin

A RST carrying the backend's source IP **does not guarantee** the backend app generated it: a firewall, NAT, LB, or proxy can send RST on the peer's behalf. Capture both sides of the suspected device and review logs. FIN typically indicates graceful close, whereas RST indicates abort/reset; business/idle/drain causes must be verified via timing and request context.

### 16.5. TCP Retransmissions in One PCAP Can Be Spurious

When capturing with `-i any`, a forwarded packet can be seen at multiple interfaces, producing duplicate frames. Wireshark may label retransmissions/out-of-order packets based on observed order and timestamps. If capture-point duplication is suspected, separate by interface/point before calculating packet loss.

## 17. Ten-Step Standard Diagnostic Workflow

### Step 1 — Record Symptom at the Right Layer

Example: "At 09:10 ICT, 8/20 `GET /health` calls from Pod `orders-api` to `api.example.com:443` timed out connecting; baseline request from host node succeeded." Record source, namespace, protocol, hostname, actual remote IP, and request/attempt ID.

### Step 2 — Identify the Socket Creator

Does the app open TCP/UDP directly or via forward proxy/sidecar? Is there connection pooling/reuse? Use logs/`ss` or owner-provided configuration docs. Never assume the URL hostname equals the client packet destination.

### Step 3 — Identify the Process's Network Namespace

If the process runs in a Pod/container, verify **its** namespace, interfaces, and routes—do not substitute host `eth0`. For VMs, separate guest vNIC from hypervisor; for DPDK, identify userspace datapaths.

### Step 4 — Trace Interface/Route and Tunnels

Run `ip route get`, `ip -d link`, check interface status/VRF, source IP, and next hop. If bridges/veths, tunnels, VPNs, or overlays exist, record **inner vs. outer** IPs and encapsulation boundaries.

### Step 5 — Choose the Right Capture Filter for the Vantage Point

Filter using the real tuple visible at that interface; account for NAT, IPv4/IPv6, proxy ports, and HTTP/3/UDP. If unsure, run a brief exploratory `-i any` **inside the right namespace**, then switch to a specific interface.

### Step 6 — Place Two Capture Points Flanking the Suspected Boundary

Examples: client egress and gateway ingress, firewall ingress and egress, or proxy upstream and backend ingress. Capture **simultaneously**, starting before sending requests, with appropriate filters per side.

### Step 7 — Reproduce with a Low-Impact Test

Use an authorized read/health endpoint with the same URL/SNI/port/family and timeouts. Record exact start/end times, local/remote IPs, HTTP/gRPC status, and stderr errors. Do not fire thousands of requests or disable firewalls to create a difference.

### Step 8 — Read PCAPs and Capture Limitations

Document SYN/ACK/FIN/RST/data, timestamps, TCP streams, ICMP/ICMPv6, and NAT tuples. Check capture drops, offload, snaplen, `-i any` duplicates, clock skew, and interface IDs.

### Step 9 — Falsify or Retain Hypotheses Using the Next Capture Point

If point A sees the packet and B does not, do not automatically blame a drop at A. Verify routing, NAT, interfaces, LB/bridges, and policy logs, adding point C if needed. If the backend sends a response that the client misses, pivot to the return path and stateful sessions.

### Step 10 — Conclude and Verify Post-Change

Report **observed** vs. **unverified**; recommend changes only on the exact device/layer supported by evidence. After remediation, re-verify TCP/TLS/HTTP/gRPC and business outcomes—not just "ping OK."

## 18. Seven Practical Scenarios

### Scenario A — Capturing Wrong Interface on a Dual-NIC Server

**Symptom:** Backend has `eth0` (management) and `eth1` (data). Client calls `10.30.0.25:8443`; server logs confirm arrival, yet `tcpdump -i eth0` shows nothing.

**Test:** Run `ip -4 route get 10.10.1.15` on the server for reply routing, check local addresses/bindings via `ss -ltnp`, and capture directly on `eth1` for the real tuple. For ingress traffic, local destination/interface bindings are key; reply routing does not always indicate the SYN ingress interface.

**Conclusion:** "Nothing on `eth0`" is expected when data enters `eth1`. Never claim the client failed to send; verify the data interface via captures/counters.

### Scenario B — Pod Calls API, Yet Host `tcpdump -i eth0` Is Empty

**Symptom:** Pod `10.42.5.17` reports TCP timeout; node `eth0` capture filtering Pod IP sees zero packets. The Pod routes via CNI and node egress uses `ens192` post-SNAT.

**Test:**

1. Inside Pod or netns, check `ip -br address` and `ip route get`.
2. Inspect host-side veth/CNI datapath or authorized node flow logs.
3. Capture on node egress `ens192` using **post-SNAT source**, not a fixed Pod IP filter.
4. If using an overlay, capture outer tunnel and inner Pod interface to correlate.

**Conclusion:** Host `eth0` proves nothing about packets leaving the Pod. You need the right namespace, interface, and NAT mapping.

### Scenario C — Forward Proxy Breaks Client Port 443 Filter

**Symptom:** Application sets `HTTPS_PROXY=http://proxy.corp.example:3128`; `tcpdump -i eth0 'tcp port 443'` captures nothing during HTTPS calls.

**Analysis:** The client opens TCP to proxy port 3128, not origin port 443. HTTP `CONNECT` and the TLS tunnel reside inside that connection. If the proxy opens a new upstream connection, measure on the proxy host.

**Test:** Check socket remote IP/port and `curl -v` (redacting credentials); capture `host <proxy-ip> and tcp port 3128` at client, then correlate proxy logs with upstream TCP/443. Do not blame origin DNS when the client delegates resolution to the proxy.

### Scenario D — VXLAN Hides Pod TCP from Physical NIC Filter

**Symptom:** Pod A calls Pod B on TCP 8080; Pod A capture shows requests, while node uplink sees only UDP 4789 between node IPs.

**Analysis:** Traffic is encapsulated in VXLAN; filtering `host <pod-b-ip> and tcp port 8080` on the physical NIC misses the outer UDP header.

**Test:** Capture Pod/veth/tunnel interfaces for inner traffic and node uplink for outer node-to-node UDP, correlating timestamps and tunnel endpoints. Inspect remote node capture post-decapsulation. Never claim "TCP 8080 never left the node" simply because the uplink shows only UDP.

### Scenario E — Two Sides of Firewall See Different Source IPs

**Symptom:** Inside capture sees `10.10.1.15:51500→203.0.113.80:443`; outside capture sees `198.51.100.25:62011→203.0.113.80:443`. An investigator calls them two different clients.

**Analysis:** This can be the **same flow post-SNAT**, which must be confirmed with NAT/conntrack mappings and TCP timing/sequence numbers. Different source IP/port is expected. Without a mapping, describe them only as "likely corresponding," not definitively matched.

**Test:** Retrieve original/reply tuples, timestamps, and interfaces on the NAT gateway; verify reply reverse translation. Do not filter private source IPs on the outside interface.

### Scenario F — `tcpdump -i any` Creates "Duplicate" Packets and False Retransmissions

**Symptom:** On a forwarding node, a `-i any` PCAP shows a TCP packet twice nearly simultaneously; Wireshark labels one as a retransmission. Yet client and server report zero loss.

**Analysis:** `any` can observe the packet at **two different interfaces/hooks** within the same namespace. Separate by interface metadata, 5-tuple, TCP sequence, timestamp, and run an interface-specific capture. If duplication comes solely from capture hooks, do not conclude the TCP peer retransmitted.

**Test:** Capture separately and simultaneously on host-side veth and egress NIC; verify the two distinct vantage points. With NAT/proxies, tuples/sequences may change, so correlate via mappings/logs.

### Scenario G — VPN Shows Only Outer Traffic, TLS "Disappears"

**Symptom:** User calls a private HTTPS backend over WireGuard. `wg0` capture shows TCP to `10.30.0.25:443`, while `eth0` capture shows only UDP packets to the VPN gateway.

**Analysis:** This is expected behavior: `wg0` sees **inner TCP**, whereas `eth0` sees the **outer encrypted tunnel**. Absence of TCP 443 on the physical NIC does not prove the app failed to send.

**Test:** Correlate inner SYN and outer encrypted packets within the time window; check post-decapsulation gateway egress and return path. If TLS stalls only on large payloads, investigate MTU/PMTUD/ICMP rather than changing backend certificates by guesswork.

## 19. Evidence Table Template Across Observation Points

Hypothetical results table:

| Point | Namespace / Interface | Address at Capture Point | Observation | Interpretation |
|---|---|---|---|---|
| C0 | Pod netns `eth0` | `10.42.5.17:51500→203.0.113.80:443` | SYN seen at 09:10:01 | Pod attempted SYN |
| C1 | Host node veth | Same inner tuple | SYN seen | Traversed Pod veth |
| C2 | Node egress `ens192` | `198.51.100.25:62011→203.0.113.80:443` | SYN seen | SNATed and exited node per capture |
| C3 | Firewall ingress | Post-SNAT tuple | SYN seen | Packet reached firewall |
| C4 | Firewall egress | Post-NAT tuple | Not seen | Unclear: policy, route, filter, offload |
| C5 | Backend ingress | Not captured | Not collected | Cannot claim backend did not receive |
| R1 | Firewall reply | Not captured | Unclear | Return path unknown |

**Assessment:** Evidence confirms arrival at C3. Absence at C4 is not enough to prove C3 dropped it; we need policy logs, real egress interface, NAT/routing checks, and capture-loss stats. Do not conclude "backend didn't receive" when C5 was never captured.

### 19.1. Result Classification Scale

- **PASS/SEEN:** Packet or event for the flow was observed at the measurement point with timestamp.
- **NOT SEEN WITH VALID CAPTURE:** Not observed after verifying interface, timing, filter, namespace, and drop counters.
- **UNKNOWN:** Not captured / insufficient data to decide.
- **EXPECTED ONLY:** Expected per diagrams or route config, but lacking packet evidence.
- **INFERRED:** Hypothesis linking multiple facts without direct confirmation.

In reports, avoid writing `DROP` when you only have **NOT SEEN**. `DROP` is a policy/action requiring separate evidence if attributing blame to a component.

## 20. Incident Report Template for Capture Point Selection

```text
INCIDENT ID             : PCAP-DEMO-002
Description             : Pod fails to reach API after egress policy change
Time window             : 2026-12-08 09:10–09:20 ICT (UTC+07:00)
Application source      : Pod orders-api, namespace orders, node A
Network namespace       : Verified Pod netns; PID recorded in ticket
Source IP:port          : 10.42.5.17:51500 (at Pod)
Destination hostname    : api.example.com, GET /health
Destination IP:port     : 203.0.113.80:443, TCP IPv4
Proxy/sidecar           : No explicit proxy observed; CNI datapath checked
Pod route               : eth0 -> CNI/node egress (read inside Pod)
Node egress interface   : ens192, not management eth0
NAT mapping             : 10.42.5.17:51500 -> 198.51.100.25:62011
Captures                : Pod eth0, node veth, node ens192, FW ingress/egress
Capture filter          : Separate pre/post NAT; 20 seconds, metadata snaplen
Capture loss            : Zero drop counters reported on relevant runs
Observed P0/P1          : SYN for same TCP flow on Pod eth0 and node veth
Observed P2/P3          : Post-NAT SYN on node ens192 and FW ingress
Observed P4             : No SYN seen at FW egress (interface verified)
FW rule/event           : None yet — policy drop not yet concluded
Backend ingress         : Not captured — no speculation
Client outcome          : TCP connect timeout; TLS never started
Hypothesis              : Forwarding/policy fault between FW ingress and egress
Verification plan       : Check policy logs/rules/counters, egress route, NAT mapping,
                          and verify capture hook path on FW
Not performed           : Did not alter CNI, firewall, DNS, or flush conntrack
Post-fix target         : SYN traverses FW, SYN-ACK reaches Pod, TCP/TLS/HTTP OK
Data safety             : Time-bounded PCAP/logs with redacted identifiers
```

### 20.1. Minimum Metadata Accompanying Every PCAP

When handing off a PCAP to another team, include metadata:

| Field | Example |
|---|---|
| Capture point | Node A, host namespace, interface `ens192` |
| Network / zone | Egress outside CNI, before firewall |
| Time | UTC/ICT offset, start–end, clock sync status |
| Filter | `host 203.0.113.80 and tcp port 443` |
| Snaplen | 160 bytes; sufficient for IP/TCP metadata on this flow |
| Packet loss | `tcpdump`/libpcap counters, explicitly noting unknowns |
| NAT mapping | Original/translated tuples and session ID |
| Datapath traits | SNAT, overlay tunnel, eBPF/offload if present |
| Sensitive data | Redacted copy / access-restricted |
| Request reference | Request/attempt ID, timestamp, outcome |

A PCAP **does not carry its own full context**. A file named `capture.pcap` tells a reader nothing about whether it came from a Pod veth or a switch mirror, whether NAT applied, or whether payloads were truncated.

## 21. Common Mistakes

- **"tcpdump -i any sees the entire network."** It usually covers only capturable interfaces in the **current namespace**.
- **"No SYN means the app never sent it."** Could be late start, reused socket, wrong interface, wrong filter, or proxy.
- **"Capturing on eth0 is right because the machine has eth0."** The process may use another NIC/namespace/route.
- **"Host eth0 and Pod eth0 are the same."** Two interfaces sharing a name live in separate namespaces.
- **"`ip netns list` is empty, so there are no container netns."** Runtime-created namespaces need not have `ip netns` names.
- **"Host shell route lookup applies to Pod sockets."** Sources, policies, and CNI differ.
- **"In/out equals request/response."** Interface direction depends on capture point; on a firewall, a request is both in and out.
- **"Capturing `-Q out` on server misses SYN-ACK, so server didn't reply."** SYN-ACK is normally out on a server, yet still depends on interface and `-Q` support.
- **"A packet appearing twice on `-i any` is a retransmission."** Likely double-observation on veth/bridge.
- **"No backend TCP on physical NIC means packets never left the node."** Inner TCP can be encapsulated in VXLAN/ESP/WireGuard.
- **"No VLAN tag means frames aren't VLAN-tagged."** VLAN offload/capture link type can hide tags.
- **"Outbound bad checksum in PCAP proves wire corruption."** Likely checksum offloading.
- **"Huge TCP segment in host PCAP proves MTU violation."** Likely TSO/GSO/GRO.
- **"Firewall ingress has packet, egress doesn't, so firewall definitely DROPPED it."** Must verify routes, NAT, interfaces, offload, and policy logs.
- **"Keep the same capture filter on both sides of NAT."** Addresses/ports are translated; adjust filter per side.
- **"Frontend proxy capture proves upstream reset."** Proxies maintain two independent TCP connections.
- **"DNS queries always use UDP/53."** Caches, DoH/DoT, or proxy resolvers differ.
- **"HTTPS clients always use TCP 443."** HTTP/3/QUIC can use UDP 443.
- **"An empty PCAP proves zero traffic."** Capture drops, snaplen/filters, and time windows can hide traffic.
- **"HTTP 200 headers mean the backend/stream succeeded."** Responses can truncate or carry non-OK gRPC trailers.
- **"Full-payload production captures are harmless."** PCAPs can leak secrets, tokens, and user data.
- **"Disable offload, enable promiscuous mode, or edit routes/firewalls immediately to test."** Such edits can disrupt service and destroy evidence.
- **"Mirroring one interface sees every LAG flow."** Mirror scope and hashing can place traffic on another member.
- **"One file from one point proves where a packet dropped."** You need a second vantage point and, where needed, logs from the device in between.

## 22. Self-Assessment Exercises

### Exercise 1 — Same Interface Name, Wrong Namespace?

A Pod has `eth0` and a node also has `eth0`. Node `tcpdump -i eth0` sees no Pod TCP SYN while the Pod app hits connect timeouts. Can we conclude the Pod never sent SYN?

**Answer:** No. Host and Pod reside in different network namespaces; check Pod `eth0`/host-side veth, CNI path, actual node egress interface, and post-NAT filters. Never equate capture points just because interface names match.

### Exercise 2 — Does `-i any` Capture Every Pod?

An admin runs `tcpdump -i any` on the host and sees no TCP from a Pod, yet CNI flow logs prove the Pod emitted packets. Why?

**Answer:** `any` observes only supported interfaces/hooks within the **host network namespace**, not automatically inside Pod netns or userspace/hardware datapaths. Traffic may traverse CNI eBPF, tunnels, or interfaces bypassing libpcap hooks.

### Exercise 3 — What Does "out" Mean on a Firewall?

A client SYN traverses a firewall to reach a server. Can the same packet be both "in" and "out" to the firewall?

**Answer:** Yes; **in** on the client-facing interface and **out** on the server-facing interface. Direction is relative to the interface/capture point, not a global tag on the request.

### Exercise 4 — Proxy Causes Filter Mismatch

A client uses proxy TCP/3128; client filter `tcp port 443` shows no traffic. What should be checked?

**Answer:** Inspect proxy environment variables and remote sockets; the client likely opens TCP only to proxy port 3128 and issues `CONNECT origin:443`. Capture client↔proxy and check proxy↔origin logs/captures; never assume direct client-to-origin connections.

### Exercise 5 — NAT Mapping Changes Source

An inside capture shows source `10.10.1.15:51500`; outside shows `198.51.100.25:62011`. Are these two different flows?

**Answer:** They may be the **same flow post-SNAT**. Check original/reply tuples in NAT session tables, timestamps, and supporting sequence/ACK numbers; never conclude two flows solely from differing source addresses.

### Exercise 6 — VXLAN on Physical NIC

Pod A sends TCP 8080 to Pod B; uplink shows only UDP 4789 between node IPs. Why is `tcp port 8080` empty on the uplink?

**Answer:** Inner TCP is encapsulated inside outer node-to-node VXLAN UDP; capture inside Pod/veth/tunnel for inner traffic or filter outer UDP/port per CNI, then correlate post-decapsulation on the remote node.

### Exercise 7 — Two Copies of the Same Packet on `any`

Wireshark labels a retransmission when a packet appears twice microseconds apart in a `-i any` capture. What should you do?

**Answer:** Inspect interface/packet metadata for a forwarded packet observed on both veth and bridge/NIC. Capture on a specific interface and check TCP seq, timing, and ACKs before concluding the peer actually retransmitted.

### Exercise 8 — VPN Inner/Outer

`wg0` capture shows TCP 443 to a private backend; `eth0` capture shows only UDP to the VPN gateway. Is the network blocking TCP 443 on `eth0`?

**Answer:** You cannot conclude that. When VPN encapsulates traffic, the physical NIC carries encrypted outer UDP while private TCP exists only on the tunnel/inner interface. Capture at the gateway and return path to verify.

### Exercise 9 — RST Bearing Server Source IP

Client receives a RST with the backend's source IP, yet backend capture shows no RST sent. What must be checked?

**Answer:** A middlebox/LB/firewall may forge RSTs on the flow's behalf, or the backend capture dropped packets. Capture both sides of intermediate devices, inspect NAT/session logs, and verify timestamps/tuples before attributing the RST to the backend.

### Exercise 10 — Packet Missing at Firewall Egress

Capture P1 at firewall ingress has SYN; P2 at firewall egress has no SYN; no rule log exists. Can we conclude a policy drop?

**Answer:** Not yet. Check true egress route, alternate interfaces, DNAT/changed tuples, filters, local delivery, offload, missing logs/counters, and capture loss. Conclude a drop only with corroborating flow-level drop evidence from a valid vantage point.

### Exercise 11 — No DNS/53 Visible

Client PCAP shows zero UDP/53 traffic, yet the browser resolves hostnames. Was DNS skipped?

**Answer:** Not necessarily. It could use caches, hosts files, DoH/DoT, resolver libraries, or a proxy performing origin DNS. Inspect the application's resolver path and where that traffic goes; do not treat port 53 as the sole DNS transport.

### Exercise 12 — Outbound "Bad" Checksum

Host `tcpdump` reports invalid outbound TCP checksums, yet the peer accepts requests normally. What usually causes this?

**Answer:** Checksum offloading causes captures to see unpopulated checksums before the NIC computes them. Check NIC features and peer captures; never disable production offload or blame packet corruption solely on this warning.

### Exercise 13 — Measuring HTTP/3 with a TCP Capture

Browser uses HTTP/3/QUIC to a VIP. You capture `tcp port 443` and see nothing. Did the browser send nothing?

**Answer:** No. HTTP/3 runs over QUIC/UDP; verify the actual protocol and filter UDP/443 or use QUIC-aware logs/captures, considering both IPv4 and IPv6.

### Exercise 14 — Packets Without SYN in Capture

An HTTP/2 request runs on a connection opened 10 minutes earlier. The PCAP starts right at the request; there is no SYN, only TLS application data. What does this prove?

**Answer:** The request likely reused an **already-established connection**; no new SYN is required. Identify socket/connection ID, stream, and capture timing; never diagnose "TCP failed to connect" just because SYN is absent.

---

**Remember:** Before running `tcpdump`, answer in order: **(1) Which process sends the request and in which network namespace? (2) Which IP:port does it actually talk to—origin, proxy, or sidecar? (3) Which interface, source IP, and next hop do routing/policies pick? (4) At that capture point, is the packet ingress or egress, inner or outer tunnel, pre- or post-NAT? (5) Could capture filter, timing, or offloading omit or duplicate data? (6) Which second capture point can verify whether the packet traversed or dropped?** Only from accurate vantage points and bidirectional evidence can you isolate DNS, IP, routing, TCP, TLS, or HTTP/gRPC causes without guessing configuration changes.
