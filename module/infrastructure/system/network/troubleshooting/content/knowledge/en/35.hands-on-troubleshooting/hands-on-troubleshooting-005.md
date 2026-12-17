# Reproducing Large Data Transfer Stalls Caused by Path MTU

An HTTPS connection over a VPN opens TCP cleanly, completes the TLS handshake, and returns `HTTP 200` on `/health` with only a few hundred bytes; yet when a user downloads an 8 MiB report, the browser stalls in "receiving data" and times out. The on-call engineer raises the timeout from 10 to 60 seconds: a few requests succeed, while many others still hang. One candidate worth checking is a **Path MTU black hole**: small TCP segments pass through, whereas an IP packet larger than the MTU of an intermediate hop is silently dropped because the sender never receives (or cannot process) the ICMP message needed to shrink packet size.

However, **"large packets stall" does not automatically equal Path MTU**. The backend might be slow generating the body, a proxy might enforce a request size limit, the TCP receiver might advertise **Zero Window**, policy firewalls might drop specific traffic, or the application might be waiting on downstream dependencies. This hands-on lab reproduces **one specific PMTUD black hole mechanism** in isolation, captures evidence in both directions, and compares competing hypotheses before proposing remediation.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module: it trains an incident-diagnosis workflow spanning symptoms, blast radius, DNS, IP, routing, TCP, TLS, HTTP, and packets/logs, prioritizing **measurement and isolation** over guesswork configuration changes. This guide is self-contained: it covers theory, topology, safe lab commands, expected signals, how to handle unexpected results, a verification matrix, field cases, and worked exercises.

> **Safety boundaries:** Example IPs use documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32`; they exist strictly inside lab namespaces or diagrams. **Changing MTU, enabling forwarding, filtering ICMP, and deleting namespaces** must be run ONLY in a **disposable, authorized Linux VM/lab with root privileges**—never copy-paste the whole block onto a production host, router, or cluster. Even read-only status/capture commands on live systems require proper authorization, avoidance of sensitive data, and strict packet/size limits. Never deliberately disrupt other users' traffic to reproduce an outage.

## 1. Objectives and Lab Completion Criteria

After this lesson, learners will be able to:

1. Distinguish **interface/link MTU**, **Path MTU (PMTU)**, **TCP MSS**, **IP fragmentation**, **IPv4 DF**, and **IPv6 Packet Too Big**.
2. Explain why **TCP SYN and small HTTP requests succeed** while large data transfers time out across a tunnel/VPN/encapsulated path.
3. Build a fully isolated **client → low-MTU router → server** network using Linux network namespaces and `veth` pairs without touching real network devices.
4. Reproduce a low-PMTU path when **ICMP Fragmentation Needed is blocked**, observe small vs large body differences, and verify recovery when PTB messages are allowed through.
5. Interpret `ip route get`, `ip -d link`, `tracepath`, `ping -M do -s`, `ss -tin`, `tcpdump`, and Wireshark, including each tool's limitations.
6. Correlate **Seq/ACK, retransmissions, ICMP type/code, effective MSS, pmtu, and receiver window** with HTTP timeouts and application logs.
7. Select the appropriate remediation—**ICMP PMTUD, effective tunnel MTU, TCP MSS clamping**, or application fixes—instead of blindly raising timeouts.
8. Design verification covering **forward/return directions, IPv4/IPv6, small/large payloads, TCP/UDP, multi-path, TLS/HTTP/gRPC**, and rollback criteria.
9. Report **positive evidence, negative evidence, capture points, measurement limits, and confidence level** without calling a single successful ping "network fixed."

**Lab PASS criteria:** (a) small transactions work; (b) a large TCP body send exhibits stalled/retransmitted behavior **while the lab router blocks ICMP needed back to the client**; (c) two-point captures and kernel socket state match the mechanism; (d) removing the ICMP block on a fresh connection/clean lab lets the large body complete; (e) you can explain why **MTU is only a hypothesis** when these observations are absent.

## 2. Core Concepts: MTU, PMTU, MSS, and Packet Sizing

### 2.1. MTU Is Not HTTP Body Size

**MTU (Maximum Transmission Unit)** of an IP/Ethernet interface is the maximum size of an **IP packet** transmissible over that interface in standard network settings; for an Ethernet MTU of 1500, 1500 **excludes the Ethernet MAC header/trailer** under standard OS conventions. VLAN tags, PPPoE, tunnels, ESP, VXLAN, and other layers add **distinct overhead and semantics**, so clarify whether you mean **outer link MTU or inner tunnel MTU**.

**Path MTU** from source to destination is the smallest MTU along the **specific forwarding path** a packet takes; with multiple routes, ECMP, or load balancers, individual 5-tuples or sessions can hit different PMTUs. **Forward and return paths can have different PMTUs.** PMTU is neither "the client NIC's MTU" nor "the first router's MTU."

**TCP Maximum Segment Size (MSS)** caps only the **TCP payload per segment** that a peer is willing to receive; MSS is advertised in the TCP SYN option, not the size of an HTTP body. An application can write 5 MiB into TCP and the kernel slices it into many TCP segments/IP packets. A 5 MiB HTTP body is **not** a single 5 MiB IP packet.

### 2.2. Quick IPv4/IPv6 Calculations

Excluding IP/TCP options, extension headers, and encapsulation:

| Path | IP Header | TCP Header | Max IPv4/IPv6 TCP MSS for PMTU |
| --- | ---: | ---: | ---: |
| IPv4 PMTU 1500 | 20 B | 20 B | 1460 B |
| IPv4 PMTU 1400 | 20 B | 20 B | 1360 B |
| IPv4 PMTU 1280 | 20 B | 20 B | 1240 B |
| IPv6 PMTU 1500 | 40 B | 20 B | 1440 B |
| IPv6 PMTU 1400 | 40 B | 20 B | 1340 B |
| IPv6 PMTU 1280 | 40 B | 20 B | 1220 B |

Baseline estimation formulas:

\[
\mathrm{MSS}_{IPv4}\approx\mathrm{PMTU}-20_{\mathrm{IPv4}}-20_{\mathrm{TCP}}
\]

\[
\mathrm{MSS}_{IPv6}\approx\mathrm{PMTU}-40_{\mathrm{IPv6}}-20_{\mathrm{TCP}}
\]

These are **estimates omitting IP/TCP options, extension headers, offloads, and tunnel overhead**. TCP timestamps/SACK and real header lengths change **bytes on the wire**; the OS ensures the final packet stays within effective PMTU. Route `advmss`, active TCP `mss`, and socket `pmtu` can differ depending on endpoints, options, and kernel behavior.

### 2.3. IPv4 Ping Sizing Also Needs Headers Added

On many Linux distributions with `ping -4 -M do -s N`, `-s` specifies **ICMP Echo payload bytes**, excluding the 8-byte ICMP header and 20-byte IPv4 header:

\[
\mathrm{IPv4\ Echo\ total}=N+8+20=N+28
\]

On a path with **PMTU 1400**, `-s 1372` produces a 1400 B IPv4 datagram (no IP options) and can pass; `-s 1373` produces 1401 B, which the router can drop while sending IPv4 ICMP **Destination Unreachable: Fragmentation Needed** if DF is set. Echo replies must also return and may traverse a different return PMTU; a failed ping **alone does not prove outbound PMTU**.

For IPv6 without extension headers, the total IPv6 Echo datagram is \(N+8+40=N+48\), though `ping` syntax and DF flags vary across OSes and `iputils` versions; **IPv6 routers do not fragment** forwarded packets. Do not treat Linux `ping -M do` as portable across every OS; check `ping -h`/`man ping` on the target host.

## 3. How PMTUD Works and How a Black Hole Forms

### 3.1. IPv4 and the Don't Fragment Flag

In IPv4, when a packet exceeds egress MTU with **DF=1**, the router cannot fragment it; normally it **drops the packet and returns ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and DF set)** to the source, typically carrying the next-hop MTU. The source lowers the packet size for that flow/route and **retransmits data** in smaller packets. If **DF=0**, an IPv4 router can fragment per IPv4 rules, though fragmentation adds overhead, amplifies loss sensitivity, hits policy filters, and is not a sound production solution for PMTUD black holes.

**Black hole:** The router drops the oversized packet, yet the required ICMP feedback **fails to reach the source** or the source fails to act on it; the sender keeps retransmitting large packets or hits a timeout. Some TCP stacks support **Packetization Layer PMTUD (PLPMTUD) / TCP MTU probing** and may shrink segments even without ICMP, so a black hole test **may not stall permanently** on every kernel or config. Record kernel versions, sysctls, and observed results rather than calling a self-recovering stack a failed lab.

### 3.2. IPv6 and Packet Too Big

IPv6 routers **never fragment forwarded packets**. If a packet exceeds egress MTU, the router drops it and emits **ICMPv6 Packet Too Big, Type 2** to the source; any needed fragmentation is performed by the source via the IPv6 Fragment extension header. IPv6 requires paths to support at least a 1280-byte IP-layer packet, with tunnels/mechanisms handling sub-1280 links specially when required.

Blanket blocking of **ICMPv6** breaks PMTUD, Neighbor Discovery, and core IPv6 operations. Never advise "block all ICMP for security"; constrain and rate-limit appropriately while permitting essential ICMP types per policy.

### 3.3. Illustrative Sequence of a TCP POST Through a Low-MTU Router

~~~mermaid
sequenceDiagram
    participant C as Client (link MTU 1500)
    participant R as Router (egress MTU 1400)
    participant S as Server (link MTU 1500)
    C->>R: SYN (small, advertised MSS 1460)
    R->>S: SYN
    S-->>C: SYN-ACK (small)
    C->>R: POST headers / small DATA segment
    R->>S: Small DATA, server ACKs
    C->>R: DATA IPv4 total ~1500, DF=1
    Note over R: Egress MTU 1400 → drop DATA
    R--xC: ICMP Frag Needed (when filter blocks)
    Note over C: Sender unaware of lower PMTU
    C->>R: TCP retransmits large segment
    Note over C,S: HTTP upload hangs, curl times out
    Note over R,C: Remove ICMP filter (clean lab)
    R-->>C: ICMP Frag Needed, MTU 1400
    C->>R: Retransmits split into IP packets <= 1400
    R->>S: DATA passes through
    S-->>C: HTTP 200 after reading full body
~~~

This diagram shows the **logic**, not a guarantee that the kernel retransmits byte-for-byte identically; segment coalescing, GSO/TSO, and TCP MTU probing can alter real traces. The router generates ICMP when forwarding fails on an egress interface; if filtered along the return path to a specific source, the client never sees it.

### 3.4. "Large Packets" Can Be Filtered by Direction, Not Application

If the **client→server** PMTU is small, **large uploads / POST request bodies** fail easily. If the **server→client** PMTU is small, **large downloads / response bodies** fail easily. When a VPN tunnel or asymmetric route affects only one direction, the same FQDN and TCP service can pass in one direction and fail in the other. Inspect the **source/destination of dropped packets**, not merely total HTTP response size.

## 4. Why VPNs, Cloud Overlays, and Tunnels Introduce Unexpected PMTUs

### 4.1. Inner Packets Must Fit Inside Outer Packets

~~~text
Application bytes
  └─ TCP header + IPv4/IPv6 inner header
      └─ Encapsulation (IPsec ESP + optional UDP NAT-T,
                        GRE, VXLAN, WireGuard, PPPoE, ...)
          └─ Outer IP packet over underlay path
              └─ Underlay link MTU (e.g., 1500)
~~~

As a **simplified hypothetical example**: if the underlay has a 1500 MTU and a tunnel adds **80 B of real outer IP packet overhead** for that flow, the inner IP packet cap is roughly **1420 B**; with minimum 40 B inner IPv4/TCP headers, MSS is around **1380 B**. **80 B is not a universal IPsec constant**: ESP mode, cipher/IV/tag/padding, outer IPv4/v6, UDP/4500, stacked tunnels, and VLAN/encapsulation shift overhead. Never configure MSS by subtracting an unverified constant.

### 4.2. Default MTU Traps at Each Hop

| Hop | What to Verify | Risk of Hasty Conclusions |
| --- | --- | --- |
| Laptop/VM NIC | `ip link` shows 1500 | Does not prove PMTU from VM to service is 1500 |
| VPC/CNI overlay | VXLAN/Geneve/WireGuard overhead | CNI may adjust Pod MTU; host vs Pod PCAPs differ |
| IPsec VPN | ESP, NAT-T UDP/4500, fragmentation policy | IKE UP does not prove inner large data passes |
| Cloud load balancer | Frontend→backend is a separate TCP leg | Frontend TCP MSS does not represent the backend leg |
| Hybrid transit/TGW | Route/MTU/PMTUD support varies by attachment | Transit router may lower PMTU or drop ICMP |
| IPv6 client | ICMPv6 PTB/RA/ND | IPv4 pass does not imply IPv6 pass |
| HTTP/2 / gRPC | Single TCP connection carries many streams | Stream timeouts may be flow control, not IP PMTU |

PMTU is often **flow- and path-dependent at test time**. After failover or ECMP hashing, two TCP connections to the same server can traverse different underlays or tunnels; running `curl` from a local gateway does not substitute for testing from the affected client LAN/VPN.

## 5. Lab Design: Three Network Namespaces, Two Links, One 1400-MTU Hop

To reproduce a **true PMTUD black hole**, do not simply lower MTU on the **client itself**: if the client knows its own egress MTU is 1400 up front, TCP advertises/uses a smaller MSS and uploads succeed. We need **two endpoints that believe their links are 1500**, separated by a middle router with an **egress MTU of 1400** whose MTU-feedback ICMP messages are blocked on the return path.

### 5.1. Topology

~~~mermaid
flowchart LR
    C["Namespace pmtu-c\ncv0: 192.0.2.10/30\nMTU 1500\ncurl HTTP client"] -->|"veth, MTU 1500"| R["Namespace pmtu-r\nrv0: 192.0.2.9/30, 1500\nIPv4 forward on\nrv1: 198.51.100.9/30, MTU 1400"]
    R -->|"veth, router egress MTU 1400"| S["Namespace pmtu-s\nsv0: 198.51.100.10/30\nMTU 1500\nPython HTTP server :8080"]
    R -. "ICMP Type 3 Code 4\nallowed = works\nblocked = black hole" .-> C
~~~

| Component | IPv4 | Link/MTU | Role |
| --- | --- | --- | --- |
| Client `pmtu-c` / `cv0` | `192.0.2.10/30` | veth 1500 | Sends HTTP GET/POST, SYN, and DATA |
| Router `pmtu-r` / `rv0` | `192.0.2.9/30` | veth 1500 | Receives packets from client |
| Router `pmtu-r` / `rv1` | `198.51.100.9/30` | veth **1400** | PMTU bottleneck, origin of ICMP Frag Needed |
| Server `pmtu-s` / `sv0` | `198.51.100.10/30` | veth 1500 | Receives POST and reports bytes read |

The router namespace has connected routes to both `/30` subnets; client reaches `198.51.100.8/30` via `192.0.2.9`, and server returns to `192.0.2.8/30` via `198.51.100.9`. **Do not configure a default route to the Internet** in the lab. Server `sv0` remains 1500 while router `rv1` is 1400; this is an **intentional lab model**, not a production architecture to deploy.

### 5.2. Pre-Run Requirements

- **Disposable Linux VM**, e.g., an authorized standalone lab VM; never run on Kubernetes nodes, production routers/hypervisors, or hosts already using identically named network namespaces.
- `sudo/root` access plus `iproute2` (`ip`), `iptables` (with working filter support), `python3` (stdlib HTTP server), `curl`, and `tcpdump`; `ping`/`tracepath` are useful if installed.
- Kernel support for network namespaces, veth, IPv4 forwarding, and TCP without security policies blocking namespace/veth creation.
- Know how to **stop the Python HTTP server**, delete only the three lab namespaces, and roll back the filter without touching unrelated resources. Upload payloads use synthetic **zero bytes**, never PII.
- Record `uname -r`, versions of `ip`, `iptables` (nft/legacy backend), `curl`, and `sysctl net.ipv4.tcp_mtu_probing` to explain variations; never edit global host sysctls.

**Immediate abort conditions:** Names `pmtu-c`/`pmtu-r`/`pmtu-s` already exist, carry someone else's services/traffic, lack privileges, or require adding rules to the default/host namespace. **Stop immediately** and never delete pre-existing namespaces. Only namespaces **created specifically for this lab session** should be cleaned up.

### 5.3. Pre-Change Run Sheet

~~~text
Run ID and Linux VM hostname:
UTC / local timezone, kernel/iproute2/curl versions:
Namespace names to create:
Expected client→router→server topology and routes:
Expected MTUs for cv0, rv0, rv1, sv0:
ICMP Frag Needed policy applied strictly inside pmtu-r:
Test transactions: small GET, 256 KiB POST, 12s timeout:
Check capture drops / sysctl tcp_mtu_probing:
Owner and rollback/cleanup commands:
~~~

## 6. Build the Isolated Lab Network and Verify Bidirectionally Before Reproducing

**Execute strictly on the authorized lab Linux VM.** The commands below create **new** interfaces, routes, and netns instances. They intentionally modify state inside **the three lab namespaces**—never run them on a production host. Run sequentially in the lab shell.

### 6.1. Create Namespaces and Two Veth Pairs

~~~bash
# Strictly on a clean lab VM: inspect first to avoid name collisions.
ip netns list

sudo ip netns add pmtu-c
sudo ip netns add pmtu-r
sudo ip netns add pmtu-s

# Client ↔ router link
sudo ip link add cv0 type veth peer name rv0
sudo ip link set cv0 netns pmtu-c
sudo ip link set rv0 netns pmtu-r

# Router ↔ server link
sudo ip link add rv1 type veth peer name sv0
sudo ip link set rv1 netns pmtu-r
sudo ip link set sv0 netns pmtu-s
~~~

If any group errors out, **stop** and inspect the state of the namespaces you created; never run `ip netns del` on names unless you are sure they belong to your lab run. Newly created interfaces start down by default.

### 6.2. Assign Addresses, Set MTUs, and Bring Interfaces Up

~~~bash
# Client
sudo ip netns exec pmtu-c ip link set lo up
sudo ip netns exec pmtu-c ip addr add 192.0.2.10/30 dev cv0
sudo ip netns exec pmtu-c ip link set cv0 mtu 1500 up

# Router
sudo ip netns exec pmtu-r ip link set lo up
sudo ip netns exec pmtu-r ip addr add 192.0.2.9/30 dev rv0
sudo ip netns exec pmtu-r ip addr add 198.51.100.9/30 dev rv1
sudo ip netns exec pmtu-r ip link set rv0 mtu 1500 up
sudo ip netns exec pmtu-r ip link set rv1 mtu 1400 up

# Server
sudo ip netns exec pmtu-s ip link set lo up
sudo ip netns exec pmtu-s ip addr add 198.51.100.10/30 dev sv0
sudo ip netns exec pmtu-s ip link set sv0 mtu 1500 up
~~~

`rv1` at MTU 1400 acts as the **router egress bottleneck in the client→server direction**. Rather than simulating specific IPsec overhead, it simulates the *effect* of a lower effective hop PMTU; we will reuse the same evidence interpretation for real VPNs.

### 6.3. Bidirectional Routes and Forwarding Strictly Inside the Router Namespace

~~~bash
# Client reaches server subnet via router next hop.
sudo ip netns exec pmtu-c ip route add 198.51.100.8/30 via 192.0.2.9

# Server returns to client subnet via router next hop.
sudo ip netns exec pmtu-s ip route add 192.0.2.8/30 via 198.51.100.9

# Enable IPv4 forwarding strictly inside lab namespace pmtu-r.
sudo ip netns exec pmtu-r sysctl -w net.ipv4.ip_forward=1
~~~

Never run `sysctl -w net.ipv4.ip_forward=1` outside the router namespace. In locked-down containers or VMs, even namespace-scoped forwarding may be denied by policy; if so, this lab cannot run there—never toggle host-global sysctls as a "workaround."

### 6.4. Read Back Lab Network State Before Testing

~~~bash
sudo ip netns exec pmtu-c ip -br addr
sudo ip netns exec pmtu-r ip -br addr
sudo ip netns exec pmtu-s ip -br addr

sudo ip netns exec pmtu-r ip -d link show rv1
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
sudo ip netns exec pmtu-s ip -4 route get 192.0.2.10

# Inspect client stack PMTU probing capability (read-only):
sudo ip netns exec pmtu-c sysctl net.ipv4.tcp_mtu_probing
~~~

Verify router egress `rv1 mtu 1400`, client source `192.0.2.10`, server destination `198.51.100.10`, and next-hop routes. If route lookups exit the wrong interface, stop before testing MTU: that is a **routing setup error**, not a PMTU black hole.

### 6.5. Small Ping Test and Knowing Its Limits

~~~bash
# Two small pings, no flood; inside client namespace:
sudo ip netns exec pmtu-c ping -4 -c 2 -W 2 198.51.100.10

# Server pings back to client:
sudo ip netns exec pmtu-s ping -4 -c 2 -W 2 192.0.2.10
~~~

Successful small pings prove only that **IPv4 forwarding + ICMP Echo** work from the lab source. They do not validate large POST bodies, TCP/8080, TLS, or PMTUD. Also avoid running **large DF pings during blackhole prep before taking baseline**: prior permitted ICMP PTB messages can populate the client's PMTU cache and change subsequent reproduction state.

## 7. Run the Lab HTTP Server and Verify Small Payloads

### 7.1. Stdlib Python Server (No Disk Body Writes)

In a **separate terminal on the lab VM**, run the HTTP server inside `pmtu-s`. It uses the Python standard library, caps POST reads at **1 MiB** of synthetic data, returns only the read byte count, discards payload, uses no TLS, and is **not for production or public Internet use**.

~~~bash
sudo ip netns exec pmtu-s python3 -u - <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 <= length <= 1024 * 1024:
            self.send_error(413, "Lab body limit")
            return
        self.connection.settimeout(15)
        remaining = length
        while remaining:
            chunk = self.rfile.read(min(65536, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
        received = length - remaining
        body = f"received={received}\n".encode()
        self.send_response(200 if remaining == 0 else 400)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

ThreadingHTTPServer(("198.51.100.10", 8080), Handler).serve_forever()
PY
~~~

**Tool requirement:** `ThreadingHTTPServer` ships with modern Python 3 versions; if absent, use a compatible lab environment rather than altering production Python. Thread-per-connection keeps a stalled POST from blocking control GETs; timed-out POST threads finish after the socket read timeout and may log benign errors after the client closes. Stop the server with **Ctrl+C in this exact terminal** before deleting namespaces.

### 7.2. Small GET Is a Control Check, Not a PMTU Verdict

In a **second terminal**:

~~~bash
sudo ip netns exec pmtu-c curl --http1.1 -sS -v \
  --connect-timeout 3 --max-time 5 \
  http://198.51.100.10:8080/health
~~~

Expect TCP connection establishment and `HTTP/200` returning `ok`. If this fails, verify the listener and routes:

~~~bash
sudo ip netns exec pmtu-s ss -lnt
sudo ip netns exec pmtu-r ip -4 route show
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
~~~

Never blame PMTU when a **small GET fails**; separate server, route, and firewall setup errors first. Use `-v` only on token-free/PII-free lab traffic; redact sensitive headers in production.

### 7.3. Small POST to Test the Upload Direction Independently

~~~bash
printf 'hello' | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS --connect-timeout 3 --max-time 5 \
  -H 'Expect:' --data-binary @- \
  http://198.51.100.10:8080/upload
~~~

Expect `received=5`. This exercises **client→router→server** with a small body and response on the **same method/port/handler** as the upcoming large POST, though it still does not exercise full-sized TCP segments.

## 8. Reproduce the Black Hole: Drop Only PMTU ICMP Inside the Lab Router

**Critical safety check:** This section **adds a firewall rule inside namespace `pmtu-r`**; execute only in an **authorized lab VM** inside your newly created namespace after confirming zero shared workloads. Never apply a similar `iptables` rule to the **host** `OUTPUT` chain, production firewalls, container hosts, or real VPN gateways. Never drop all ICMP; block only the message type required for this mechanism.

### 8.1. Why Not Drop TCP Directly?

Dropping TCP/8080 breaks SYN and small GETs as well, demonstrating only a service firewall block. A PMTU experiment requires **SYN/GET/small POST to keep passing**, oversized DF=1 packets to be dropped **due to egress MTU**, and the size-reduction notification to be blocked on return. Therefore, place the filter strictly on **ICMP IPv4 Type 3 Code 4 emitted by the lab router**.

### 8.2. Insert the Controlled Filter

~~~bash
# ONLY inside the lab VM router namespace.
# Block ICMP Fragmentation Needed emitted by the router toward the sender:
sudo ip netns exec pmtu-r iptables -I OUTPUT 1 \
  -p icmp --icmp-type fragmentation-needed -j DROP

# Read-only check of counters on the new rule:
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
~~~

In standard iptables/nft-compat builds, `fragmentation-needed` maps to ICMP IPv4 **Destination Unreachable Type 3 Code 4**. Minimal images may **lack iptables** or forbid netfilter rules in namespaces: if so, **stop and log BLOCKER lab-tool**—never fall back to the host firewall. If counters stay zero during the large transfer test, verify packet path, DF flag, egress MTU, and rule match before claiming success.

To keep results clean, **do not run large DF pings or tracepath before the first large POST while ICMP is blocked**. Those probes can populate PMTU caches or generate diagnostic side effects; save them for Section 11.

### 8.3. Re-Run Small GET/POST Controls With the Rule Active

~~~bash
# Client namespace after blocking only ICMP Frag Needed:
sudo ip netns exec pmtu-c curl --http1.1 -sS \
  --connect-timeout 3 --max-time 5 \
  http://198.51.100.10:8080/health

printf 'hello' | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS --connect-timeout 3 --max-time 5 \
  -H 'Expect:' --data-binary @- \
  http://198.51.100.10:8080/upload
~~~

Expect small transactions to **continue succeeding**. If inserting the rule breaks small GETs, you no longer have a clean PMTU black hole model; inspect rules, listeners, routes, namespaces, and firewall state instead of theorizing. Never "fix" the lab by loosening host firewall rules.

### 8.4. Run a Bounded Large Upload

POST **256 KiB of zero data** from the **client namespace**; send nothing to the Internet and use zero real data:

~~~bash
# /dev/zero generates synthetic payload only; server caps at <= 1 MiB.
head -c 262144 /dev/zero | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS -v \
    --connect-timeout 3 --max-time 12 \
    -H 'Expect:' --data-binary @- \
    -w '\nHTTP=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
    http://198.51.100.10:8080/upload
~~~

**Typical behavior on common kernels when TCP PMTU probing does not rescue the flow:** SYN and initial data pass, then once TCP emits IP datagrams exceeding **1400 B** with DF=1, the router drops them and fails to deliver ICMP Frag Needed; the client retransmits/backs off and receives no complete HTTP/200 within **12 seconds**. `curl` reports a timeout (HTTP code `000`); remember `size_upload` reported by curl **does not prove the server received those bytes**, because userspace writes can buffer into the kernel.

**This outcome is not universal across every Linux configuration.** If `tcp_mtu_probing`/PLPMTUD is enabled or the transport lowers segments automatically, the upload may recover despite blocked ICMP. If `curl` does not emit large enough segments, the MTU bottleneck may not trigger. Capture `ss -tin`, PCAPs, and kernel settings; never alter global `net.ipv4.tcp_mtu_probing` on the host just to force the lab to fail. Stick to **clean namespaces**, proper payload sizes, and recorded evidence.

### 8.5. Co-Occurring Evidence Required

| Observation Point | During an Actual Black Hole | Distinguishes From Competing Hypotheses |
| --- | --- | --- |
| Client `cv0` | TCP SYN/SYN-ACK OK; emits ~1500 IPv4 DATA with DF; retransmits without ACK progress | Rules out DNS / TCP connect timeout |
| Router `rv0` (incoming) | Oversized DATA **reaches the router** | Rules out client→router packet loss |
| Router `rv1` (outgoing) | Oversized DATA never forwarded; small GETs still pass | Pinpoints the drop hop |
| Router filter | ICMP Frag Needed drop counter **increments** if rule matches | Directly observes PMTUD feedback suppression |
| Server `sv0` | Never receives full DATA needed to finish large POST | Server cannot finish reading body |
| HTTP result | Small GET/POST pass; large POST times out | Size-dependent symptom (not yet proof alone) |

If all TCP data fails immediately from the start, inspect **routes, firewalls, and veth state**. If the server actually receives all 256 KiB and still fails to return 200, inspect the **HTTP server/application** rather than assuming dropped packets.

## 9. Capture Evidence at Both Endpoints and the Router in Separate Terminals

### 9.1. Capture Points, Timelines, and Evidence Standards

Because client, router, and server reside in three namespaces on the **same VM**, captures share a single kernel clock source, though hook overhead and placement still differ. Across multi-host production systems, verify **NTP/clock skew, hardware/software timestamps, and timezones** before comparing cross-host timing deltas.

**Limit concurrent captures to two if lab resources are tight**; repeat on a **fresh flow under identical conditions** when rotating interfaces. Log `capture start/stop`, **BPF, interface, drop counters**, and correlate flows using **original 5-tuple, TCP ISN, Seq/Ack, and timestamps**—never match `tcp.stream` indices across two separate PCAP files.

### 9.2. Terminal A: Client-Side TCP and ICMP

~~~bash
# Authorized on the lab VM; stop with Ctrl+C after the test:
sudo ip netns exec pmtu-c tcpdump -ni cv0 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'
~~~

Watch **SYN, SYN-ACK, ACK, DATA length, IPv4 DF, ICMP type/code, and retransmitted sequences**. Unlike Wireshark, `tcpdump` prints raw Seq/Ack/timestamps without `tcp.analysis.retransmission` tags—derive retransmissions yourself from sequence numbers. `-s 160` avoids full payload capture while preserving IP/TCP headers; never publish PCAPs holding real traffic.

### 9.3. Terminal B: Router Ingress and Egress

~~~bash
# Router incoming on rv0 from client:
sudo ip netns exec pmtu-r tcpdump -ni rv0 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'

# In another test or terminal, inspect outgoing egress rv1:
sudo ip netns exec pmtu-r tcpdump -ni rv1 -vv \
  -s 160 -c 160 \
  'tcp port 8080 or icmp'
~~~

On `rv0` you observe large DATA **arriving**, while on `rv1` it is absent due to the 1400 MTU. Because ICMP is dropped in `OUTPUT`, it may **never appear on interface captures** even though the router generated it; **filter hit/drop counters** supply that missing evidence. Never conclude "dropped on rv1" from absence alone without confirming matching BPF filters, time windows, and routes.

### 9.4. Terminal C: Server and Socket Queues

~~~bash
# Separate terminal on the lab VM during the POST:
sudo ip netns exec pmtu-s tcpdump -ni sv0 -vv \
  -s 160 -c 120 \
  'tcp port 8080 or icmp'

# Read kernel socket internals on client/server:
sudo ip netns exec pmtu-c ss -tin
sudo ip netns exec pmtu-s ss -tin
~~~

While the client retransmits unACKed segments, `ss -tin` may expose `retrans`, `rto`, `mss`, `pmtu`, and `unacked` depending on iproute2/kernel versions. **Do not assume every field appears on every build.** If the server shows high `Recv-Q` alongside an advertised **TCP Zero Window**, investigate the app reader, CPU, or HTTP parser—that is a different mechanism from a router DF/PMTU drop.

### 9.5. Read Rule Counters After the Test

~~~bash
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
sudo ip netns exec pmtu-r ip -d link show rv1
sudo ip netns exec pmtu-r ip -4 route get 198.51.100.10
~~~

Expect the `icmp ... fragmentation-needed DROP` rule to show **packet counter > 0** when the router actually generated and dropped ICMP during the test. Always compute **windowed counter deltas** rather than reading cumulative multi-run counters as proof for one run. If the counter stayed 0, check MTU, route, DF flag, and iptables backend.

### 9.6. Illustrative Deduction Timeline

~~~text
00.000  Client → Server: SYN, MSS 1460
00.003  Server → Client: SYN-ACK, MSS 1460
00.010  Client → Server: POST headers, small payload
00.014  Server ACKs small payload
00.020  Client cv0 → router rv0: IPv4 DATA length ~1500, DF
00.020  Router rv1 MTU=1400: drops oversized DF packet
00.021  Router OUTPUT ICMP Frag Needed: dropped by lab filter
01.020  Client retransmits unACKed DATA (illustrative RTO)
03.020  Client retransmits again / backs off
12.000  curl total-time timeout; no HTTP 200 body
~~~

These timestamps are **illustrative**, not fixed Linux RTO values or mandatory packet ordering; delayed ACKs, segmentation/offload, cwnd, curl buffering, OS scheduling, and PLPMTUD alter real traces. Build your timeline from **your actual lab PCAPs** rather than copying sample values.

## 10. Recover the Lab: Remove the ICMP Filter and Prove PMTUD Adaptation

### 10.1. Delete Only the Added Filter Rule

~~~bash
# ONLY inside the created pmtu-r namespace, remove the exact rule:
sudo ip netns exec pmtu-r iptables -D OUTPUT \
  -p icmp --icmp-type fragmentation-needed -j DROP

# Read back rule list:
sudo ip netns exec pmtu-r iptables -vnL OUTPUT
~~~

**Never run `iptables -F`, delete chains, or change default policies** while testing. If the rule was absent or the namespace is not yours, stop and inspect. On a clean lab VM this lifts the synthetic black hole; in production, **permitting required PMTUD messages** requires firewall design alignment, scoped sources/destinations/rate limits, and change approval.

### 10.2. Retry the Large Upload Over a Fresh TCP Connection

~~~bash
head -c 262144 /dev/zero | sudo ip netns exec pmtu-c \
  curl --http1.1 -sS -v \
    --connect-timeout 3 --max-time 15 \
    -H 'Expect:' --data-binary @- \
    -w '\nHTTP=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
    http://198.51.100.10:8080/upload
~~~

**Expected behavior:** The router sees an oversized DF packet, **emits ICMP Type 3/Code 4** back to the client unobstructed, the sender updates PMTU/MSS per stack rules, and retransmits with smaller IP packets. The server receives all **262144 bytes** and returns `HTTP 200` with body `received=262144`. Note that some TCP stacks retain PMTU route cache or probe state from earlier runs; for a clean **bad vs good** comparison, rebuild the **three lab namespaces cleanly** or document cache/probing differences instead of assuming independent runs.

### 10.3. Observe ICMP Delivery and Shrinking TCP Segment Sizes

~~~bash
# Router/client capture during the fresh upload:
sudo ip netns exec pmtu-c tcpdump -ni cv0 -vv \
  -s 160 -c 200 \
  'icmp or tcp port 8080'

# While the POST is running, optionally inspect:
sudo ip netns exec pmtu-c ss -tin
~~~

Once ICMP reaches the client and is accepted by the stack, the PCAP shows **Frag Needed + next-hop MTU 1400**, followed by **smaller TCP data packets**. `ss` may show `pmtu:1400` and a reduced MSS; exact field names depend on the stack. A few retransmissions can still occur **before adaptation completes**; healthy PMTUD does not require zero retransmissions.

### 10.4. Guard Against "False Recovery"

Do not stop at a single `HTTP=200`. Confirm:

1. The server genuinely logged **`received=262144`**, not just client userspace `size_upload`.
2. Small transactions continue working; correctness/bodies are intact after packet sizing shifts.
3. ICMP traversed the **expected path**, rather than traffic routing elsewhere or MSS changing by coincidence.
4. Another fresh TCP connection from the same source repeats cleanly; record retries and duration.
5. No unintended lab filter remains, and lab VM packet loss, CPU, or conntrack did not distort results.

If large POSTs/PUTs still fail **after removing the filter**, do not declare "PMTU is innocent" right away: check whether ICMP actually reached the client, whether the router generated it, whether the OS honored it, route caching, HTTP server read timeouts, `tcp_mtu_probing`, other policies, and **which direction is dropping packets**.

## 11. Measuring PMTU and TCP MSS With ping, tracepath, ip route, and Wireshark

**Order matters:** Run **large DF pings** and `tracepath` only *after* finishing your bad/good reproduction; those probes update the **PMTU route cache** and alter conditions for any subsequent POST. When you need a clean baseline again, tear down and recreate **only the three lab namespaces** after stopping processes per the final cleanup checklist.

### 11.1. IPv4 Ping With DF at Boundary Sizes

~~~bash
# Inside client namespace of the lab VM, just a few probes:
sudo ip netns exec pmtu-c ping -4 -M do -c 2 -W 2 \
  -s 1372 198.51.100.10

sudo ip netns exec pmtu-c ping -4 -M do -c 2 -W 2 \
  -s 1373 198.51.100.10
~~~

Client→server has **router egress MTU 1400**. Without IP options:

\[
1372_{\mathrm{ICMP\ payload}}+8_{\mathrm{ICMP}}+20_{\mathrm{IPv4}}=1400
\]

\[
1373+8+20=1401>1400
\]

**Expected outcomes:** `-s 1372` receives Echo replies; `-s 1373` either triggers ICMP Frag Needed (if allowed) or elicits a local kernel error such as `message too long, mtu=1400` if PMTU is already cached. If PTB is blocked and PMTU is uncached, the oversized probe times out. **Ping failure alone never proves PMTU**, because Echo/Reply could be ACL-blocked, return routing could fail, source could differ, IPv4 options could shift totals, or ping flags could differ across implementations.

### 11.2. Why `ping -s 1400` Does Not Mean "a 1400-Byte IP Packet"

In common Linux `iputils`, `-s` specifies **ICMP payload size**, excluding IP and ICMP headers; `-s 1400` produces roughly a **1428 B** IPv4 packet. Informal remarks like "ping 1400 passed" often confuse **payload, IP datagram, and Ethernet frame** sizes. Always record **total packet length from capture**, IP family, and headers; never change an MTU from an undefined number.

### 11.3. Tracepath: Helpful Signal, Not Proof for Every TCP Payload

~~~bash
# If tracepath is installed in the lab VM:
sudo ip netns exec pmtu-c tracepath -n 198.51.100.10

# Route selection / route cache from the exact client:
sudo ip netns exec pmtu-c ip -4 route get 198.51.100.10
~~~

`tracepath` uses probes and ICMP feedback to estimate path MTU and may report **pmtu 1400** at the bottleneck hop; exact output and flags depend on `iputils` version and firewalls. It can fail to resolve if ICMP is filtered or follow a different ECMP path from TCP/8080. Treat it as **corroborating evidence**, never standalone proof; combine with captures and flow-exact checks.

### 11.4. Comparing MSS in SYN Against Real MSS After ICMP

~~~text
TCP SYN from client:
  MSS option = 1460  (endpoint interface ~1500 IPv4)

Router path:
  egress MTU = 1400

After ICMP Frag Needed reaches client:
  effective path MTU may be 1400
  TCP segment payload should become small enough
  to fit emitted IP packets within that PMTU
~~~

The SYN MSS option reflects what a **peer advertises for incoming segments**; mid-path PMTU adaptation does not rewrite the **MSS option already sent in the SYN**. Never inspect SYN `MSS=1460` alone and assume actual segments stay 1460. Verify **IP total length of DATA segments after PTB**, `ss -tin` metrics, and retransmission/ACK progress.

### 11.5. Wireshark and TShark: Evidence-Focused Filters

Example Wireshark **display filters**:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 8080
ip.addr == 198.51.100.10 && tcp.port == 8080
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.zero_window
icmp.type == 3 && icmp.code == 4
ip.flags.df == 1
ip.len > 1400
~~~

On a **client host** capture, `ip.len > 1400` may catch pre-TSO/GSO packets; router ingress captures can also differ from wire framing depending on offload. Do not diagnose solely from a large host frame; confirm **router egress MTU + DF drop behavior/ICMP + Seq/ACK**. Note `tcp.analysis.retransmission` is a Wireshark heuristic that misfires on missing packets or out-of-order captures. For IPv6 Packet Too Big, Wireshark commonly filters `icmpv6.type == 2`; verify exact syntax for your Wireshark dissector version.

### 11.6. Inspecting PMTU Cache and Flow-Specific Behavior

On Linux, `ip route get` sometimes exposes cached PMTU metrics, though route cache management varies across kernel releases; **do not assume `mtu 1400` always prints after PTB**. Running `ss -tin` against an active TCP socket reflects per-connection state more reliably. PLPMTUD/TCP MTU probing can shrink segments after retransmissions, letting a **large upload finish slowly** even with ICMP blocked. Track **latency, retransmission counts, mss/pmtu, and MTU probing state**, rather than treating a 12-second pass/fail cutoff as absolute.

## 12. IPv4 vs IPv6 Differences: ICMPv6 Is Not Optional

### 12.1. Comparison Table

| Property | IPv4 | IPv6 |
| --- | --- | --- |
| Router fragmentation | Allowed when DF=0 | **Routers never fragment forwarded packets** |
| Packet > egress MTU | DF=1: drop, typically ICMP Type 3 Code 4 | Drop, typically ICMPv6 **Packet Too Big Type 2** |
| Source response | Lowers PMTU/packet size; optional PLPMTUD | Lowers PMTU/packet size; source fragmentation if needed |
| Minimum IPv6 link MTU | Not enforced identically to IPv6 | Minimum **1280** bytes at IPv6 layer per standard |
| Risk from blanket blocking | Breaking IPv4 PMTUD | Blanket ICMPv6 block also breaks ND/RA and PMTUD |
| Echo ping sizing (no options) | `N + 28` (20 IPv4 + 8 ICMPv4) | `N + 48` (40 IPv6 + 8 ICMPv6) |
| Defensive fix | Allow essential ICMP for PMTUD, fix PMTU/PLPMTUD/tunnels | Allow essential ICMPv6 PTB/ND, fix PMTU/PLPMTUD/tunnels |

IPv6 packets can include **Extension Headers** and outer IPv6 tunnels; `N+48` applies strictly to headerless Echo requests, not all IPv6 packets. IPv6 Fragment headers are emitted only by the **source**, and middleboxes often restrict fragments—do not treat fragmentation as a blanket black-hole fix.

### 12.2. IPv6-Only Failure Scenario

~~~text
Client DNS A:    api.example.test → 203.0.113.20
Client DNS AAAA: api.example.test → 2001:db8:100::20

curl -4 ... → HTTP/200 with large response
curl -6 ... → TCP/TLS small success, large response stalled
Underlay v6 path egress MTU 1280, ICMPv6 PTB filtered
~~~

This scenario is **illustrative**. With Happy Eyeballs, clients may fall back to IPv4 and exhibit only **startup fallback latency**, hiding failures on backend error dashboards. Record the **actual selected IP family**, request sizes, client→LB/backend paths, and ICMPv6 policy status. Never "fix" this by deleting AAAA records globally without evaluating IPv6 clients, policy, availability, and change approval.

### 12.3. Authorized IPv6 Inspection Commands

~~~bash
# Read-only; substitute authorized FQDN/IP:
ip -6 route get 2001:db8:100::20
ping -6 -c 2 2001:db8:100::20

# On the appropriate interface with tight bounds:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'icmp6 or tcp port 443'
~~~

Never treat `ping -M do` as a portable IPv6 DF option: **IPv6 forwarding routers never fragment**, and ping flags/kernel behavior vary by OS. When testing specific IPv6 Echo sizes, verify your `ping` version, `-s` behavior, and total packet length rather than diagnosing PMTU from a single timeout.

## 13. Distinguishing PMTU Black Holes From TCP Zero Window, Firewalls, and Application Stalls

**Three distinct data-stall mechanisms:**

1. **PMTU black hole:** Sender transmits oversized packets, an intermediate router drops them, PTB feedback fails to reach the source; the **same TCP sequence goes unACKed**, triggering retransmissions or fallback.
2. **TCP receiver zero window:** Receiver **advertises window=0**, flow-controlling the sender into pausing new data and sending window probes. The cause is buffer exhaustion or a slow reader on the receiver—**packets need not be dropped on the path**.
3. **Application/backend stall:** TCP data is ACKed and possibly read into userspace, yet the HTTP handler, DB, GC, or event loop stalls; TCP windows and `Recv-Q` may look completely normal.

### 13.1. Evidence Differentiation Table

| Signal | PMTU Black Hole | TCP Zero Window | App/Backend Slow |
| --- | --- | --- | --- |
| TCP handshake | Usually passes | Usually passes | Usually passes |
| Large DATA packets | Dropped at bottleneck MTU | May pause at sender due to window 0 | Usually received in full |
| ICMP Frag Needed/PTB | Generated, then lost/blocked | Not characteristic | Generally unrelated |
| TCP Seq/ACK | Oversized DATA seq unACKed | Receiver explicitly advertises small/0 window | Often ACKed normally |
| Server `Recv-Q` | Low; server never gets lost DATA | High at the exact socket and moment | Often 0 once bytes enter userspace |
| TCP retransmissions | Climb on oversized segments | Sender sends window probes rather than normal loss | Few or none |
| Small vs large requests | Size/route dependent | Backlog/time/rate dependent | Handler/body processing dependent |
| Shrinking segment size | Often restores progress | Does not fix an unread socket | Does not fix DB or GC |

**ACK never proves the handler processed the request.** TCP ACK confirms **kernel TCP byte receipt** only. Once the server ACKs all DATA yet sends no response, prioritize TLS, HTTP framing, parsers, DB, and queues before blaming MTU drops.

### 13.2. Distinct Firewall / NACL Failure Patterns

- Rule **dropping the TCP service port**: blocks SYN immediately, affecting small requests too.
- Rule **dropping ICMP Type 3/Code 4 or ICMPv6 PTB**: TCP SYN and small payloads pass while large transfers hit a black hole.
- **Stateless return NACL**: server emits SYN-ACK to the client's ephemeral port and gets blocked; the **TCP handshake never completes** at the client, unlike our passing-handshake lab.
- IDS/WAF/HTTP body caps: typically return **HTTP 413/403/RST** on large uploads; PCAPs and logs clearly differ from retransmitted oversized DF IPv4 packets.
- Physical/virtual per-interface MTU mismatch: a hop may drop oversized L2 frames before IP forwarding **without generating Frag Needed**, yielding similar symptoms via different L2 mechanics. Separate L2 from L3 drop points.

### 13.3. TLS, HTTP/2, gRPC, and Proxies Shift Sizes and Connections

TLS record boundaries do not mirror IP packet boundaries. HTTP/2 DATA frames apply independent flow control, and many gRPC streams share one TCP socket. A proxy terminates frontend TLS and opens a **separate TCP leg** to a Java backend with different MSS/PMTU. If small TLS POSTs pass while large ones fail, measure:

- Whether the stall occurs on **client→LB or LB→backend**, using post-NAT/proxy 5-tuples.
- Whether `ClientHello`/TLS handshake finished cleanly before data transfer.
- HTTP/2 `WINDOW_UPDATE` and gRPC consumer demand whenever TCP receive windows stay open.
- Backend `ss -tin`/`Recv-Q`, thread dumps, and GC logs once packets **reach the kernel**.
- IPv4/IPv6 selection and ECMP path for the specific failing flow.

Never decrypt production TLS solely to read payloads without explicit policy/authorization; request IDs, packet lengths, Seq/Ack, and app logs usually suffice.

### 13.4. Hop-by-Hop Isolation Logic

~~~text
Did client emit DATA seq X:Y?
  No  → client app/proxy/body/read flow control; do not blame MTU yet
  Yes → Does router before bottleneck see DATA?
          No  → source→router routing, firewall, or capture gap
          Yes → Does router after bottleneck see DATA?
                   Yes → inspect server ACKs and application
                   No  → inspect DF, MTU, and ICMP PTB route/filter
                           Did PTB reach source?
                            No → strong PMTUD black hole hypothesis
                            Yes → sender ignores PTB? route cache?
                                   offload/stack policy? PLPMTUD?
~~~

With **only a single capture point**, true drops are indistinguishable from **bad BPF filters, NAT address shifts, offload, mirror drops, or clock skew**. Tie every root-cause claim to **measurement locations and gaps**.

## 14. Decision Tree for "Small Packets Pass, Large Transfers Hang"

~~~mermaid
flowchart TD
    A["Small request passes,\nlarge transfer stalled"] --> B["Confirm source, destination, DNS A/AAAA,\nprotocol, and DATA direction"]
    B --> C{"TCP handshake / TLS\ncompleted?"}
    C -- "No" --> D["Investigate DNS, routing,\nSYN, firewall, TLS first"]
    C -- "Yes" --> E{"Large DATA emitted by sender\ninto kernel/network?"}
    E -- "No" --> F["Client/app/proxy buffering,\nHTTP/2 flow control"]
    E -- "Yes" --> G{"TCP receiver ACKed\nthe large DATA?"}
    G -- "Yes" --> H["Check Recv-Q, handler,\nDB/GC, response write"]
    G -- "No" --> I["Check DF, IP total length,\nhop MTU, retransmissions"]
    I --> J{"DATA seen before bottleneck,\nabsent after bottleneck?"}
    J -- "Unknown" --> K["Check capture scope,\nNAT/route/offload/drops"]
    J -- "Yes" --> L{"Router emitted ICMP Frag Needed\nor ICMPv6 PTB?"}
    L -- "Yes, source received" --> M["Check PMTU adaptation,\nMSS/PLPMTUD, route cache"]
    L -- "Emitted, missing at source" --> N["Suspect ICMP policy/return path:\nPMTUD black hole"]
    L -- "Not observed" --> O["Check L2 MTU, policy, DF,\ninterface counters"]
    N --> P["Choose rollback-ready fix\nand test matching traffic"]
    M --> P
    H --> P
    K --> P
    O --> P
~~~

### 14.1. Four Conclusion Confidence Levels

| Level | Permitted Phrasing |
| --- | --- |
| **CONFIRMED (in lab)** | "Router `rv1` egress MTU 1400 dropped ~1500-byte IPv4 DF datagrams while our lab filter dropped ICMP Type 3/Code 4; after removing the filter, the client received PTB, TCP shrank packets, and the server read all 256 KiB." |
| **SUPPORTED HYPOTHESIS** | "Large POSTs retransmit across the VPN; egress MTU is lower and no PTB reaches the client. We lack middlebox captures/counters, so PMTUD black hole is suspected." |
| **NOT OBSERVED** | "Backend PCAP missed DATA seq X:Y during this window; filters, drops, and backend target selection remain unverified." |
| **UNKNOWN / PERMISSION GAP** | "Cannot read managed VPN ICMP counters to confirm whether the gateway generated PTB; network owner access required." |

**Failure appearing only on large bodies is merely a size-dependent symptom**, not final proof of PMTU. Missing client→LB or LB→server captures, HTTP 413/body caps, worker pool exhaustion, or middlebox policies can all match that symptom.

### 14.2. Why Changing Multiple Variables Destroys Causal Proof

If an engineer simultaneously **lowers MSS, raises proxy timeouts, switches VPN routes, and restarts Java**, and large POSTs suddenly work, nobody knows which action removed the fault. During an emergency outage you may have to mitigate quickly, provided you log **unconfirmed causal attribution**, archive exact diffs, and verify in lab afterward. This lab holds **client, router, server, and payload size constant** while toggling only the **ICMP filter** to isolate causation cleanly—though even here, PMTU cache and PLPMTUD still require documentation.

## 15. Root-Cause PMTU Remediations, Risks, and Rollback

In production, **never copy-paste the lab's `iptables -D` command** onto a live router. Once the mechanism is proven, the network owner must update the **proper policy, interface, or tunnel** under change control with clear scope and rollback windows.

### 15.1. Prefer Fixing PMTUD Feedback Properly

Where evidence confirms a router **generates ICMP Frag Needed / PTB** that an intermediate firewall drops, the root fix is allowing **required ICMP types** narrowly by zone/source/destination/path with abuse protections:

- IPv4: ICMP **Destination Unreachable Type 3 Code 4**.
- IPv6: ICMPv6 **Packet Too Big Type 2**, while keeping essential ICMPv6 types for ND/RA per topology.
- Verify **return routing** for ICMP messages; allowing TCP/443 data in an SG does not automatically cover return PTB across every stateful/stateless hop.
- Preserve anti-spoofing/security: overly permissive or spoofed PTB can be abused; policy must validate sources and context.

**Risk:** Opening ICMP too broadly or removing filters carelessly expands attack surface and telemetry noise. **Rollback:** revert by exact rule/change ID if unexpected effects appear; never flush device-wide firewall state. **Acceptance:** sender receives valid PTB, traffic continues in smaller packets, and unauthorized traffic stays denied.

### 15.2. Adjust Effective Tunnel MTU Once Overhead Is Measured

Across VPN/GRE/VXLAN paths, if inner MTU exceeds what underlay PMTU supports, setting the **tunnel interface MTU** (or equivalent managed tunnel setting) according to measured overhead lets endpoints packetize cleanly from the start. Note:

- Distinguish **inner interface MTU, outer link MTU, encapsulation headers/trailers, and route-specific PMTU**.
- IPv4 and IPv6 carry different header sizes; dual-stack stacks select different MSS values.
- Tunnel stacking (IPsec over GRE, Kubernetes overlay over VPN) **compounds overhead**, and encryption padding/ICV may vary by packet size.
- Lowering MTU increases packet counts and PPS/CPU load, may reduce peak throughput, and may not retroactively reshape open connections/cached PMTUs.

**Never hardcode our illustrative `1500 - 80 = 1420` as a universal default.** Consult vendor/protocol specs and two-point packet captures on the live path. Rollback requires identifying who owns tunnel config and assessing HA/ECMP impact.

### 15.3. TCP MSS Clamping: When It Helps and Where It Fails

MSS clamping rewrites **SYN MSS options** on TCP flows crossing a gateway, prompting peers to send smaller TCP segments that stay below path PMTU. This can be an **effective mitigation** when ICMP PMTUD feedback cannot traverse the path reliably, especially over tunnels with fixed outer overhead.

However:

1. It **applies only to TCP**—it does nothing for UDP/QUIC, large DNS replies, or ICMP.
2. It normally affects **new TCP connections** whose SYN crosses the rule; long-lived existing connections keep old MSS/cached state.
3. Evaluate **both directions** and which gateway observes SYN; an L7 LB/proxy initiates separate TCP legs with separate MSS values.
4. Clamping MSS aggressively increases packet rate/CPU and cuts efficiency; fixed values still cannot cover every IPv4 option, IPv6 extension header, or nested tunnel.
5. Some kernels use TCP PLPMTUD; MSS clamping does not excuse breaking essential ICMP required by policy or standards.

**Never prescribe `iptables TCPMSS --clamp-mss-to-pmtu` as a universal production fix.** If the local gateway lacks an accurate route PMTU, clamping "to PMTU" fails too; inspect actual MSS values/counters and end-to-end payload tests before and after. For gRPC over HTTP/2/TCP, clamping affects TCP segment sizing, **not** HTTP/2 stream flow control.

### 15.4. PLPMTUD / TCP MTU Probing

Some transports infer size limits from **delivery feedback** (such as Linux `tcp_mtu_probing`). While it can **recover through an ICMP black hole**, recovery speed hinges on retransmission timers and implementation details; a "client eventually finished uploading after 30 seconds" result does not satisfy a 3-second SLO.

**Changing probing sysctls** impacts every TCP socket in the network namespace, requiring kernel/vendor validation, load testing, change approval, and rollback. In the lab, simply observe and log probing state; never flip host-global sysctls just to force lab outcomes.

### 15.5. Non-Root "Fixes" That Mask or Miss the Mechanism

| Change | Why Symptoms Might Improve | Why It Is Not a PMTU Root Fix |
| --- | --- | --- |
| Increase `curl`/proxy timeout | Gives kernel time to retransmit/probe | Router still drops oversized DF; p99 degrades |
| Retry / reconnect | New flow hits different MSS/path/cache | Original path still breaks PMTUD |
| Shift to backup backend/VPN | Uses a different path PMTU | Original path remains a black hole |
| Shrink HTTP chunks / app writes | App/kernel may send smaller segments | App write size does not bound IP packet size; TCP coalesces |
| Shrink server TCP send buffer | Alters write pacing | Unproven PMTU impact; mostly caps throughput |
| Disable TCP segmentation offload | Changes host PCAPs/packetization | Hurts CPU/throughput; rarely fixes underlay |
| Disable IPv6 | Forces traffic onto working IPv4 path | Leaves IPv6 clients/paths broken |
| Block all ICMP "for security" | Reduces ICMP log noise | **Often the direct cause of PMTUD black holes** |

### 15.6. Change Card and Rollback Checklist

~~~text
Incident + affected source networks and FQDN:
Observed forward path, return path, NAT/LB translations:
Failure: size threshold, IP family, protocol, TCP Seq/ACK:
Root evidence: hop egress MTU, DF/PTB capture, ICMP policy counters:
Candidate fix: ICMP allow, tunnel MTU, TCP MSS, or other:
Exact resource/rule/interface/version, owner, approvals:
Security invariants, allowed vs denied sources:
Expected change in pmtu/mss, retransmits and end-to-end latency:
Canary cohort and traffic sizes, zones and session age:
Rollback command/procedure + trigger, state/cache caveats:
Start/end timestamps, packet/log references, monitoring window:
Decision: keep/rollback/pending further evidence:
~~~

## 16. Post-Fix Verification Matrix: More Than One HTTP 200 POST

A validation check is valid only if it matches the **previously failing conditions** across source, route, protocol, data direction, and payload size. MTU changes can affect **new connections** differently from old ones, IPv6 differently from IPv4, and uploads differently from downloads.

### 16.1. Positive Tests Across Direction and Size

| Test Group | What to Measure | Expected Outcome After Correction |
| --- | --- | --- |
| **Small TCP connect** | SYN/SYN-ACK/ACK, chosen IP/route | Handshake within budget |
| **Small HTTP GET** | TLS identity/HTTP status/body from failing source | Correct business response, not just TCP UP |
| **Large HTTP POST/upload** | Client DATA past bottleneck, server bytes-read | Full bytes delivered, ACK progress, response completes |
| **Large HTTP download** | Server→client path MTU, ACK/ICMP | Complete response matching length/checksum |
| **Payload size sweep** | Sizes straddling the ~1400 inner IP threshold | No abrupt cliff or timeout |
| **IPv4 and IPv6** | A/AAAA, routing, TCP, ICMPv4/ICMPv6 | Every supported IP family succeeds |
| **TCP vs UDP/QUIC** | Transport path/PLPMTUD/UDP datagrams | Do not assume TCP MSS clamp fixes UDP |
| **VPN active/backup** | Tunnel selectors, encapsulation, PMTU | Same data pattern passes on every active/failover path |
| **Kubernetes cross-node** | Pod/node/AZ/overlay MTU | Both same-node and cross-node paths succeed |
| **Long-lived TLS/gRPC** | Idle windows, streaming, message sizes, reconnect | No drops past trigger intervals |

### 16.2. Negative Tests to Ensure Security Did Not Weaken

When remediation permits ICMP PTB, verify from **authorized test sources**:

- Only necessary PTB messages reach the target source; **inbound TCP/UDP service ports remain unchanged**.
- Stateless forward/return firewall policies stay intact; explicit-deny sources remain rejected.
- TCP/TLS endpoints still enforce **SNI/SAN/CA/mTLS**; never validate via `curl -k`.
- ICMP rate-limiting and anti-spoofing remain enforced per policy without exposing reflection or routing risks.
- Captured PCAPs and logs contain zero unauthorized credentials, tokens, or user payloads.

Negative tests must never scan the public Internet or probe unauthorized endpoints. Remember a "timed out" unauthorized probe alone does not prove the firewall blocked it (the service could simply be down); pair rule counters with a positive control.

### 16.3. When to Extend the Observation Window

If the black hole occurs **only after VPN failover**, monitor across at least one **approved failover** or replicate in staging/lab. If paths vary via **5-tuple ECMP**, test multiple controlled flows/sources because one healthy ephemeral port proves nothing for all hashes. If production failed on **10 MiB TLS downloads**, verify matching payloads rather than stopping at 256 KiB. If flow/ICMP logs lag in ingestion, wait for telemetry ingestion before claiming "zero drops."

### 16.4. Reporting Gaps Without Guessing

~~~text
HTTP small GET: PASS (client A, IPv4, path tunnel-1)
HTTP 256 KiB POST: PASS (client A, IPv4, path tunnel-1)
TCP/ICMP evidence: PTB Type3 Code4 observed; MSS adjusted
HTTP large download: UNKNOWN (no server→client egress capture)
IPv6: UNKNOWN (no authorized IPv6 vantage in this lab)
QUIC UDP/443: NOT APPLICABLE to this HTTP/1.1 lab
Other partner sites: NOT TESTED
Security negative tests: PENDING OWNER APPROVAL
Corrective status: VALIDATED ONLY FOR CONTROLLED IPv4 LAB
~~~

**Never report "entire VPN/cluster fixed" from this lab**: it validates PMTUD mechanics and one remediation in a simulated topology. Production still requires measuring live tunnel overhead, vendor policies, multi-flow paths, and change-controlled rollout.

## 17. Twelve Field Cases: Same "Large Data Stalls" Symptom, Different Causes

### Case A — IPsec VPN + NAT-T: Health Check Passes, 4 MiB Report Times Out

**Symptom:** Site A calls a cloud backend over IPsec. `GET /health`, TCP connect, and TLS pass; downloading a 4 MiB response times out. Both IKE and Child SA are `established`, with zero backend HTTP 5xx errors.

**Facts:** Backend `10.20.2.80` emits large TLS/TCP DATA, `Send-Q` and retransmissions climb; pre-tunnel gateway shows DF inner packets exceeding effective tunnel MTU. The underlay carries ESP + UDP/4500 overhead while an ACL drops return ICMP needed.

**Hypothesis:** PMTUD black hole on the **server→client download direction**. Account for tunnel egress MTU vs server packet size, outer ESP length, return ICMP policy, and NAT translation; IKE UP does not prove the data plane.

**Verification:** Capture both sides of the VPN matching **translated 5-tuples**, inspect DF/ICMP/SYN MSS/Seq/Ack, replay the **large download** from the affected client, and check both active and backup tunnels. Only confirm scope once approved policy/MTU changes complete the download; note MSS clamping may not protect QUIC.

### Case B — IPv6-Only: Packet Too Big Blocked at the Edge

**Symptom:** `curl -4` downloads 3 MiB cleanly; `curl -6` completes TCP/TLS yet hangs on large responses. Public AAAA returns the IPv6 frontend and IPv6 routes exist.

**Facts:** An IPv6 router with low egress MTU logs oversize drops and sends **ICMPv6 Type 2 Packet Too Big**, yet edge security filters drop PTB on its way to the source. Small `HTTP/200` responses stay below the threshold.

**Hypothesis:** IPv6 PMTUD black hole. **Never** fix this by unblocking/dropping all ICMPv6 blindly or breaking Neighbor Discovery / Router Advertisements. Check real IPv6 source/target, PTB routing/ACLs, IPv6 Extension Headers, and effective path.

**Verification:** Run authorized v6 size-step probes, capture PTB/Seq/ACK in the proper direction, keep IPv4 as a control, and re-test large IPv6 transfers after policy remediation. Never strip AAAA site-wide as a permanent fix.

### Case C — Firewall Permits TCP/443 Yet Drops ICMP Frag Needed

**Symptom:** TCP SYN/ACK and 1 KiB JSON succeed; large POST bodies stall with retransmissions. Firewall logs show `TCP/443 ACCEPT`, leading engineers to rule out the firewall.

**Facts:** The bottleneck router emits IPv4 ICMP **Type 3 Code 4**, yet a "block all ICMP" policy drops it before reaching the client. Permitting TCP/443 **does not permit return PMTUD feedback**.

**Hypothesis:** ICMP policy caused the black hole—not a TCP/443 block. **Counterfactual:** if PTB reaches the client and MSS shrinks yet failures persist, inspect the data path, stack, or app instead of repeatedly tweaking the same rule.

**Verification:** Correlate firewall drop counters and pre/post PCAPs, replay failing client requests, run negative security tests, and update the rule using least privilege and rate limits without disabling the firewall.

### Case D — Upload Works, Large Download Fails: Reverse PMTU

**Symptom:** Client POSTs a 2 MiB file cleanly, yet large generated PDFs stall mid-download. Backend logs show HTTP 200 and full app byte writes.

**Facts:** Server→client DATA segments lack ACKs while server `Send-Q` and retransmissions rise; client→server request packets are ACKed promptly. The bottleneck exists solely on the **return path** or proxy→client frontend leg.

**Isolation:** Suspect PMTU, receiver window, or loss along **server→client**—never dismiss MTU issues based solely on `POST upload success`. Capture both directions, check TCP advertised window, and verify whether the source receives ICMP PTB.

**Validation:** Complete large downloads matching expected Content-Length/checksum over the previously broken path alongside small POSTs and TLS identity verification. Never take `write() success` as proof of remote receipt.

### Case E — HTTP 413 / Proxy Body Cap, Not Path MTU

**Symptom:** Small POSTs pass, whereas POSTs above 10 MiB fail immediately with **HTTP 413 Payload Too Large**. Proxy/server logs show a 10 MiB limit; TCP Seq/Ack and TLS look clean with zero size-based retransmissions.

**Isolation:** This is an **application/proxy payload-size limit**, not a PMTUD black hole. If the 10 MiB cap protects capacity intentionally, rejecting >10 MiB uploads is by design.

**Action:** Align upload product contracts with proxy/server limits under change control if capacity allows. Tweaking PMTU, MSS, or ICMP **will not** change HTTP 413. Validate sizes above/below the limit plus rejection behavior.

### Case F — TCP Zero Window From Blocked Java/Netty Reader

**Symptom:** TCP establishes and a large POST hangs; PCAP shows the server ACKs incoming data, then advertises **window=0**, triggering client window probes. Server `Recv-Q` climbs while thread dumps show the event loop blocked on a database call.

**Isolation:** **Receiver backpressure / application scheduling**. The sender pauses because the peer's TCP receive window closed, not because a router dropped oversized DF packets; ICMP PTB is irrelevant here.

**Action:** Collect multi-sample JFR/thread dumps, event-loop lag, DB pool pending waiters, userspace queues, and TCP window updates. Offload blocking work or fix the dependency under change control, verifying backpressure/latency on large bodies. **Shrinking MSS or bumping `SO_RCVBUF`** only masks symptoms or inflates memory.

### Case G — ECMP: Same Target, Only Certain TCP Connections Fail

**Symptom:** From one client, roughly one in every few large TCP uploads times out. Small probes always pass, and a single `tracepath` reports PMTU 1500.

**Facts:** Network fabric hashes flows across 5-tuple ECMP; one next hop traverses an underlay with MTU 1400 while others run 1500. `tracepath` using a different UDP source port hashes onto a clean link rather than the failing TCP/443 hash.

**Isolation:** **Flow/path-specific** PMTU. Correlate 5-tuples, ECMP next-hop selection, FIB routes, captures, and hop-level MTU/drop counters. Never generalize cluster health from a probe that hit one healthy next hop.

**Validation:** Test a controlled cohort of multiple **TCP source ports/flows** (or safe lab hash testing) covering all relevant next hops, fix the defective hop's MTU/ICMP policy, and regression-test healthy paths.

### Case H — Cloud Flow Log Shows ACCEPT Yet Upload Times Out

**Symptom:** Cloud flow logs on the backend NIC show `ACCEPT` for TCP/443 while 1 MiB client uploads time out. The on-call wants to raise Java threads because "the firewall allowed it."

**Facts:** Flow logs **aggregate** metadata at one interface per window; they capture neither Seq/ACK nor payload delivery. A managed VPN mid-path enforces a smaller MTU while filtering return ICMP.

**Isolation:** `ACCEPT` never guarantees end-to-end delivery. Check client/server TCP Seq/ACK, ICMP PTB counters, backend read progress, translated NAT/LB 5-tuples, and flow-log window/ingestion lag. Never blame app code solely from `ACCEPT` logs.

**Validation:** Post-fix, confirm **bytes actually read by the application**, ACK progress, security posture, payload size sweep, and SLOs from affected sources.

### Case I — QUIC/HTTP3 Large UDP Transfers Fail Despite Working TCP MSS Clamping

**Symptom:** After enabling TCP MSS clamping on the VPN, large HTTP/2-over-TCP downloads recover, yet **HTTP/3/QUIC** clients still suffer stalls or slow fallback.

**Facts:** QUIC runs over **UDP**, lacking any TCP SYN MSS option. UDP datagrams and QUIC packetization manage PMTU independently; a `TCPMSS` rule ignores UDP/443.

**Isolation:** Collect UDP/443 packet captures, inspect QUIC PMTUD/packetization behavior, check permitted ICMP feedback, tunnel overhead, HTTP/2 fallback, and selected protocol. Never cite `ss -tin` on a TCP socket to prove QUIC health.

**Validation:** Test large payloads over both HTTP/3/QUIC and TCP/HTTP2, both v4/v6, body correctness, and security policy. If the service does not support QUIC, mark it **NOT APPLICABLE** rather than PASS.

### Case J — TCP PLPMTUD Self-Recovers Yet Breaches SLO

**Symptom:** With ICMP Frag Needed blocked, a 256 KiB upload skips the 12-second timeout and finishes in **9 seconds** amid heavy retransmissions; with ICMP allowed, it takes 100 ms.

**Facts:** The client kernel enabled TCP MTU probing and stepped down segments after RTOs. This **transport fallback** hides failure rate without proving healthy PTB/ICMP policy.

**Isolation:** A PMTUD black hole still harms performance despite eventual HTTP 200; track **time-to-first-progress, pmtu/mss, TCP probes/retransmissions, RTO**, and latency SLOs. Never claim "PMTU is irrelevant because curl returned 200."

**Validation:** After fixing ICMP/policy, confirm p95/p99 latency and retransmission/probing delay drop on matching payload sizes and paths; stronger confirmation comes when fresh flows no longer rely on PLPMTUD rescue.

### Case K — Kubernetes Same-Node Passes, Cross-Node Upload Fails

**Symptom:** Pod A→Pod B on the same node completes 2 MiB POSTs cleanly; calls via Service VIP to a Pod on another node hang. Pod MTU is 1500 while the CNI overlay or VPN underlay yields a smaller effective PMTU.

**Facts:** Cross-node packets add encapsulation (VXLAN/Geneve/IPIP/WireGuard per CNI), hitting an egress MTU bottleneck. Host captures reflect GRO/GSO, Pod captures reside in separate netns/tuples, and sidecars split TCP legs.

**Isolation:** Check CNI mode, Pod/veth MTU, node underlay MTU, ingress/egress hooks, ICMP feedback routes, NetworkPolicies, and selected endpoints. Never blame PMTU if cross-node TCP SYN also fails from CNI routing or firewall rules.

**Validation:** Run controlled same-node and cross-node tests across node pools/AZs with small/large HTTP payloads, checking MTU feedback, routing, and security. **Rescheduling a Pod onto the same node** is only a workaround while misconfigured CNI MTU remains.

### Case L — Asymmetric Return Path / NAT State Drop, Not Packet Size

**Symptom:** Large uploads time out while small GETs over gateway A succeed. Under load or ECMP failover, reply SYN-ACK or DATA packets return via firewall B lacking session state, breaking select sessions.

**Facts:** Server PCAP shows **the full request body arrived** (or SYN-ACK was sent), while return packets cross a different firewall whose NAT/conntrack state is not synced. Errors do not correlate clearly with **IP datagram > PMTU** or Type 3/Code 4/PTB.

**Isolation:** Although symptoms correlate with duration/load, the mechanism is **return routing / stateful firewall / HA**, not PMTU. Inspect **original/translated 5-tuples, effective return FIB, firewall state drops**, across both new and long-lived flows.

**Validation:** Repair routing or HA state sync under change control, verifying bidirectional flow progression and ACKs across failover; never shrink MTU or MSS to paper over asymmetric paths.

### Quick Classification Table Across the 12 Cases

| Case | Common Trap | Decisive Evidence |
| --- | --- | --- |
| A | IKE UP = large data works | Outer overhead, DF, PTB, and retransmissions on download path |
| B | IPv4 pass = dual-stack healthy | IPv6 Type 2 PTB, IPv6 routes, actual selected IP family |
| C | Firewall permits TCP = PMTUD unblocked | ICMP Type 3 Code 4 rule counters and delivery |
| D | Upload works = download works | Server Send-Q, client ACKs, **return-path** PMTU |
| E | "Payload size" issue = always MTU | HTTP 413/body limit with clean TCP ACKs |
| F | Stall = network loss | Server advertised zero window, Recv-Q/event loop |
| G | One traceroute represents all ECMP flows | Per-5-tuple next hop and path MTU |
| H | Cloud `ACCEPT` = HTTP body delivered | Aggregated flow logs vs TCP Seq/ACK/handler |
| I | TCP MSS clamp fixes all protocols | QUIC on UDP/443 has no TCP MSS |
| J | Eventual HTTP 200 = healthy PMTUD | PLPMTUD fallback penalty, RTO/p99 |
| K | Same-node test proves cluster OK | Cross-node overlay MTU and ICMP feedback |
| L | Upload timeout = PMTU | Return routing/NAT state and post-backend ACKs |

## 18. Fourteen Practice Exercises With Worked Answers and Counter-Checks

### Exercise A — Calculating IPv4 DF Ping Thresholds

**Prompt:** Link A has MTU 1500, router egress B has MTU 1400, and server link C has MTU 1500. IPv4 Echo packets carry no IP options. On Linux, how big are the IP datagrams created by `ping -4 -M do -s 1372` and `-s 1373`? Which exceeds router egress B?

**Solution:**

\[
L_{1372}=1372+8_{\mathrm{ICMP}}+20_{\mathrm{IPv4}}=1400.
\]

\[
L_{1373}=1373+8+20=1401.
\]

The **1400 B** datagram fits the MTU; **1401 B** exceeds it. With DF=1, the router cannot fragment the 1401 B packet and normally returns IPv4 ICMP **Type 3 Code 4** to the source. If neither ICMP nor Echo reply returns, ping times out; **ping failure alone** does not prove the router emitted PTB and something blocked it.

### Exercise B — TCP MSS From PMTU

**Prompt:** Maximum inner IP packet PMTU is **1420 B**. Estimate IPv4/TCP and IPv6/TCP MSS assuming zero IP/TCP options or extension headers. Why can't this value be applied blindly to every VPN flow?

**Solution:**

~~~text
IPv4/TCP: MSS ≈ 1420 - 20 - 20 = 1380 B
IPv6/TCP: MSS ≈ 1420 - 40 - 20 = 1360 B
~~~

Both numbers are **upper bounds under minimum headers**, ignoring extension headers, TCP options, ESP padding, NAT-T, outer IPv6, CNI overlays, route/family shifts, and MSS policies. Always measure **actual outer PMTU** and effective tunnel overhead alongside real wire lengths instead of pushing `1380` to all users.

### Exercise C — Conditional Subtraction for Tunnel Overhead

**Prompt:** An underlay path has PMTU 1500 B, and encapsulation layer A adds exactly 72 B to the outer IP datagram relative to the inner IP datagram **per reliable measurement**. Compute the ideal inner MTU; if encapsulation layer B later adds 28 B more overhead (assuming independent additive overhead and unchanged padding), what is the new limit?

**Solution:**

~~~text
One layer: 1500 - 72      = 1428 B inner packet
Two layers: 1500 - 72 - 28 = 1400 B inner packet
IPv4 TCP min-header MSS for 1400 = 1360 B
~~~

Never treat **72/28 B** as permanent ESP/GRE/VXLAN constants. Padding changes, outer IP family changes, or fragmentation invalidate simple subtraction. Verify with **packet captures and exact encapsulation specs for the live flow**.

### Exercise D — A 256 KiB Body Is Not a 256 KiB IP Packet

**Prompt:** An HTTP client sends a 262,144 B body over TCP with MSS 1360 B. Ignoring HTTP/TLS framing and ACKs/retransmissions, what is the minimum number of TCP data segments required?

**Solution:**

\[
\left\lceil\frac{262144}{1360}\right\rceil=193\text{ segments}.
\]

Quick check: \(192\times1360=261120\), leaving \(1024\) B for segment 193. **This is not the exact wire packet count**: HTTP headers, TLS records, TCP options, retransmissions, GSO offload, coalescing, and app pacing shift it. This math shows how large bodies split across segments and why **HTTP body size is not directly filtered by IP MTU**.

### Exercise E — Identifying the First Drop Hop From Dual Captures

**Prompt:** Client PCAP shows TCP DATA seq `5001:6461`, IP total length 1500, DF=1. Router ingress `rv0` sees that exact seq, while router egress `rv1` (MTU 1400) does not. The router rule blocking ICMP Type 3/Code 4 increments by 1, and the server never ACKs `5001:6461`. What is the strongest root hypothesis?

**Solution:** **PMTUD black hole at router egress MTU 1400**, since DATA reached the router, failed to exit `rv1`, carried DF=1, and triggered the ICMP drop counter. Still confirm zero capture drops/misfilters, verify `rv1` route selection, check sender MSS/PMTU, and verify in the lab that removing the rule delivers PTB, shrinks DATA packets, and lets the server ACK/progress. Never treat missing egress packets as certain drops if the capture sensor itself dropped packets.

### Exercise F — IPv6 PMTUD and ICMP Type

**Prompt:** An IPv6 source emits a 1500 B datagram across a router egress with MTU 1280. Does the router fragment it? Which feedback message should return to the source? What is the total length of a 1232 B IPv6 Echo payload without extension headers?

**Solution:** IPv6 routers **never fragment forwarded packets**; they drop oversized packets and emit **ICMPv6 Packet Too Big Type 2** advertising the appropriate MTU. The Echo packet's total length is \(1232+40_{\mathrm{IPv6}}+8_{\mathrm{ICMPv6}}=1280\) B (pure datagram math, not a cross-OS ping command guarantee). The source must shrink packets or perform source fragmentation; blocking PTB creates a black hole.

### Exercise G — Linux and Windows Ping Flags Differ

**Prompt:** One engineer runs Linux `ping -4 -M do -s 1472` while another runs Windows `ping -f -l 1472 203.0.113.20`. Do both represent the same ideal IPv4 datagram size? Can those flags be reused unchanged on IPv6?

**Solution:** In standard Linux iputils and Windows `ping`, both generally specify a **1472-byte ICMP Echo payload** with IPv4 DF set, forming a **1500 B** IPv4 datagram when no IP options exist (1472+8+20). However, **flags, output formats, and behavior vary by version**, and Windows `-f` applies to IPv4 DF—**it does not port directly to IPv6**. Results may still diverge due to vantage point, ICMP firewalls, routes, or PMTU caches. Always record **OS/tool versions, IP family, and actual packet length** instead of saying "ping 1472 worked."

### Exercise H — Zero Window Differs From MTU Loss

**Prompt:** A 3 MiB POST hangs after 8 seconds. Server PCAP shows every transmitted DATA segment was ACKed, followed by TCP receiver `window=0` and client window probes; `ss` on the server shows `Recv-Q` at 200 KiB while the Java event loop waits on a DB pool. Is shrinking MSS for PMTU justified?

**Solution:** **No.** The receiver **actively closed its TCP receive window** because the app stopped draining socket data; the sender stopped because of **flow control**, not oversized DF drops on the wire. Inspect JVM/app thread dumps, event-loop lag, DB pools, kernel Recv-Q/window updates, and deadlines. Lowering TCP MTU/MSS cannot fix an exhausted DB pool or blocked Java reader. If retransmissions happen concurrently, classify them by sequence and window context instead of blaming PMTU indiscriminately.

### Exercise I — Does Cloud Flow Log `ACCEPT` Prove HTTP Upload Success?

**Prompt:** A VPC flow log reports `action=ACCEPT` for TCP/443 with 120 packets over a 1-minute aggregation window. The client reports large POST timeouts while server HTTP access logs remain empty. Can you conclude the request body entered the application?

**Solution:** **No.** Flow `ACCEPT` reflects policy metadata at **that specific NIC/logging point**, not TCP Seq/ACK, body bytes, or HTTP transaction completion. Empty server logs may mean the POST stalled before the handler, TLS failed, logs were sampled, or collectors dropped events. Check actual NAT/LB 5-tuples across client/proxy/backend, TCP DATA/ACK/ICMP PCAPs, app listener/request logs, and flow-log window/ingest delays. Never scale up Java threads solely from `ACCEPT` logs.

### Exercise J — MSS Clamping Fixed TCP, Why Does QUIC Still Fail?

**Prompt:** After deploying TCP MSS clamping on a VPN, 5 MiB HTTP/2 downloads succeed cleanly, yet QUIC/HTTP3 over UDP/443 still hangs on large transfers across the overlay. Has the root fix been validated service-wide?

**Solution:** **No.** `TCPMSS` acts exclusively on **TCP SYN options** and does not affect UDP/QUIC packet sizes or PMTUD. Inspect QUIC PMTU/packetization, UDP datagram sizes and paths, PTB feedback, and firewall policy. If HTTP/3 is supported, add dedicated **QUIC tests**; if unsupported, mark QUIC **NOT APPLICABLE**. A positive TCP test never covers UDP.

### Exercise K — TCP MTU Probing Recovers Slowly

**Prompt:** In the lab with Frag Needed blocked, a large POST finishes after 9 seconds with multiple RTO retransmissions and shrinking TCP MSS. With ICMP unblocked, it finishes in 0.2 seconds. Can we conclude ICMP policy is irrelevant because both returned HTTP 200?

**Solution:** **False.** TCP PLPMTUD/MTU probing can **work around a black hole** after packet loss, but adding 8.8 seconds of latency can violate SLOs and deadlines. Track PMTU feedback, retransmission timelines, MSS step-downs, and response times. "Eventually succeeded" is not "healthy path"; judge fixes by **p95/p99 latency, drops/retransmissions, and deadline compliance**, not status code alone.

### Exercise L — Same Server, Different ECMP Paths

**Prompt:** Ping/`tracepath` to `198.51.100.10` reports PMTU 1500, yet a TCP upload from source port `53000` stalls. A router/firewall hashes ECMP by 5-tuple, and one next hop has MTU 1400. Which measurement carries more weight for explaining the upload?

**Solution:** Captures and forward-path routing **matching the exact failing TCP 5-tuple** outweigh a probe that likely hashed onto another next hop. Identify the chosen ECMP path, egress interface MTU, hop-level DF/PTB counters, and TCP Seq/ACK; authorized tests can vary source ports safely in a controlled cohort. **Never** launch broad port scans or alter production ECMP solely to prove the point.

### Exercise M — From One HTTP 200 to Evidence-Based Sign-Off

**Prompt:** After the firewall owner unblocks ICMP Frag Needed, one IPv4 client inside the VPC completes a 256 KiB POST. Production serves dual-stack Internet clients, runs VPN tunnels A and B, and supports gRPC streaming. What remains unverified?

**Solution:** Still unverified: **Internet client→LB frontend**, IPv6 PTB/AAAA, parity of overhead/return policies across **both tunnels**, **server→client large downloads**, UDP/QUIC if used, gRPC streaming/deadlines, and all AZ/ECMP paths. Also still missing: **negative security tests** proving nothing extra opened, sufficient volume to track error rates/latency, and confirmation of zero sampling/drops in telemetry. Report "validated for IPv4 VPC client POST path," never "all networking fixed."

### Exercise N — Write a Three-Part RCA and Counterfactual Based on Timeline

**Prompt:** In the lab, the client emits IPv4 DATA total length 1500 DF=1; router `rv0` captures it, `rv1` (MTU 1400) does not. With the Type 3/Code 4 drop rule active, the rule counter increments by 6, the client retransmits, and POST times out. Removing that rule lets the client receive Type 3/Code 4, emit packets <=1400, and the server reads all 262,144 bytes and returns HTTP 200. Write a 3-part conclusion: fact, causal mechanism, limitations.

**Sample Answer:**

> **Fact:** Within the documented namespace topology, router egress `rv1` has MTU 1400. ~1500-byte IPv4 DF DATA datagrams reached `rv0` yet did not appear on `rv1` for the same flow; the lab router's ICMP Type 3/Code 4 drop counter incremented when the filter was active. The client received insufficient ACKs, retransmitted repeatedly, and timed out on large POSTs while small POSTs kept passing.
>
> **Mechanism and counterfactual test:** The router cannot forward oversized DF packets, and the lab filter prevented ICMP Frag Needed from reaching the source. After removing only that filter and opening a fresh connection, the client received MTU feedback, sent smaller packets, and the server verified full body delivery. This strongly supports **a PMTUD black hole caused by the deliberate lab filter**.
>
> **Limitations:** This covers IPv4/TCP/HTTP traffic inside three Linux namespaces and does not directly verify external production VPNs, cloud overlays, IPv6, or QUIC. Offload, capture drops, route cache/probing behavior, sample count, and application state still require logging. Production fixes need live path evidence and separate change approval.

### 18.1. Two Sanity-Check Questions

**Question 1:** Will every IPv4 datagram exceeding MTU be dropped even when DF=0? **Answer:** No. An IPv4 router may fragment when DF=0 and policy/implementation permit; however, relying actively on fragmentation to "work around" PMTU is poor practice. When DF=1 and a datagram is too large, routers must not fragment and normally respond with Frag Needed.

**Question 2:** Does "large data stalls" mean only oversized TCP DATA packets are failing? **Answer:** No. Large TLS handshake packets or ICMP/UDP datagrams can also hit PMTU, and large requests fail for many non-MTU reasons: HTTP body limits, gRPC backpressure, Java/DB pools, NAT state timeouts, or return routing. Follow **IP packet size, direction, TCP/UDP, exact drop point, and feedback**.

## 19. Lab Report, Evidence Matrix, and Real-Incident Reporting

### 19.1. Template for a Reproduction Run

Never write "MTU fault" solely from "large POST timeout." Complete fields **before, during, and after** the test; mark unauthorized or unavailable fields **UNKNOWN / NOT APPLICABLE** instead of defaulting to PASS.

~~~text
LAB / INCIDENT ID; operator; Linux VM / timezone:
Start/end time, kernel, iproute2, iptables backend, curl versions:
Safety: disposable lab, sudo scope, self-created namespaces:
Topology, diagram, source→router→server IP:port/protocol:
Link MTUs: cv0, rv0, rv1, sv0; underlay/tunnel (if production):
IPv4/IPv6, selected route/FIB and return route:
Application GET/POST sizes and expected responses:
Baseline small GET/POST evidence + HTTP status:
Blackhole rule ID/description/namespace + initial counter:
TCP SYN MSS, DF and IP total lengths, relevant options:
Client cv0 capture window/BPF/packet drops:
Router rv0 ingress capture window/BPF/packet drops:
Router rv1 egress capture window/BPF/packet drops:
Server sv0 capture window/BPF/packet drops:
ICMPv4 Type3 Code4 / ICMPv6 Type2 observed or filtered:
TCP Seq/ACK progression, retransmissions/zero window:
Socket metrics: ss -tin pmtu/mss/rto/retrans/Recv-Q/Send-Q:
tcp_mtu_probing/PLPMTUD state, route PMTU/cache caveats:
Large POST result: HTTP code, elapsed, server bytes received:
Remediation in lab: exact ICMP filter removal timestamp:
Repeat POST on fresh connection, observed packet sizes:
Do packets pass? Did the application read all body bytes?:
Counterfactual / competing hypotheses and what ruled them out:
Capture sampling/offload/clock uncertainty/permission gaps:
Security invariants / zero external traffic:
Cleanup: server stopped; filter absent; namespaces deleted:
Result: PASS / PARTIAL / INCONCLUSIVE and reason:
~~~

### 19.2. Before/After Comparison Table on the Same Transaction

| Step | Blackhole Mode | PTB-Allowed Mode | What It Proves |
| --- | --- | --- | --- |
| Client SYN/ACK | PASS | PASS | Transport connection setup is not the fault |
| Small HTTP GET | HTTP/200 | HTTP/200 | Small-payload path works |
| 256 KiB HTTP POST | Timeout or markedly slow | Server `received=262144`, HTTP/200 | Size-sensitive behavior |
| Router incoming oversized DF packet | Present | Present prior to sender adaptation | Oversized data reaches the bottleneck |
| Router egress 1400 | Oversized not forwarded | Only MTU-compliant packets forwarded | Identifies the size-constraining hop |
| ICMP Frag Needed | Dropped, counter increments | Reaches source (if captured cleanly) | Feedback path altered |
| TCP payload/Seq/ACK | UnACKed + retransmits | ACK progression + smaller packet sizes | Sender learns and adapts PMTU |
| Security / cleanup | No host firewall touched | Lab rule cleanly removed | Only lab namespaces modified |

If the client **recovers via PLPMTUD** in blackhole mode, record **PARTIAL / DIFFERENT-BEHAVIOR** along with latency and TCP probing evidence—never alter the table to claim a timeout just to match an expected answer. If the ICMP counter never increments, do not report "ICMP blocked" unless other tooling proves it.

### 19.3. Scoped Root-Cause Statement Template

> **Observation:** A 256 KiB POST from client namespace `192.0.2.10` to server `198.51.100.10:8080` timed out while small GET/POST requests passed. Router ingress `rv0` received ~1500-byte IPv4 DF datagrams while egress `rv1` (MTU 1400) did not forward them; the ICMP Type 3 Code 4 drop counter climbed on the lab router itself.
>
> **Mechanism tested in lab:** The router drops IPv4 DF packets exceeding egress MTU, and blocked ICMP feedback stops the client from downsizing packets early. Removing only that ICMP rule restores MTU feedback, smaller TCP DATA segments cross the router, and the server reads the full body. This demonstrates an **evidence-backed PMTUD black hole in the simulated topology**.
>
> **Limits and next steps:** This verifies only IPv4/TCP across three namespaces and does not prove live VPN, IPv6, or UDP behavior. In a real incident, collect packet/counter evidence at the source, affected VPN/underlay gateway, and backend, validating security policy and application behavior before altering MTU, MSS, or ICMP rules.

### 19.4. Data Controls When Investigating Live Systems

- **PCAPs** may reveal client IPs, hostnames, TLS metadata, and occasionally plaintext; limit snaplen, filter tightly to the service, and store per retention policy.
- **Access logs** may hold query strings or auth tokens; redact before sharing outside secure channels.
- **Flow logs** suffer from aggregation, sampling, and ingestion lag—never equate them with packet truth.
- **VPN/cipher configs** and IPsec SA state can be sensitive; pull only needed counters/selectors without extracting key material.
- **Post-NAT BPF filters** must match source/destination addresses visible at that exact capture point; never filter by public client IP on a backend behind proxy SNAT.
- **Clock skew** across client, gateway, and server complicates one-way latency calculations; rely first on Seq/ACK, packet identity, and synchronized time bases.

### 19.5. Criteria to Declare "Fixed" in Production

Declare remediation verified **within defined scope** only when: (1) evidence ties DF oversize, PMTU, and ICMP feedback directly to the failure; (2) the change addresses the mechanism with a named owner and rollback; (3) real customer-cohort uploads, downloads, and TCP/TLS/HTTP/gRPC flows pass; (4) **each supported** TCP/UDP and IPv4/v6 combination is tested independently; (5) positive and negative security invariants hold; (6) SLI error rates, latency, retransmissions, and capacity stay stable over a sufficient window; and (7) any untested paths/cohorts are marked **UNKNOWN**.

If traffic was simply shifted onto a backup tunnel or payload size reduced, report **SERVICE_RESTORED_BY_WORKAROUND**, not **PMTU ROOT FIX VALIDATED** on the old path. If symptoms vanished after restarting a proxy, causal proof is still missing—route convergence, DNS refreshes, connection recreation, and backend health changes could all explain it.

## 20. Lab Cleanup, Deliverables, and Wrap-Up

### 20.1. Revert Changes Strictly Inside the Lab Network

First **stop the Python HTTP server with Ctrl+C in its terminal**. Stop running `tcpdump` sessions with Ctrl+C and record capture drop counters. Check namespace PIDs for lingering commands; **never kill arbitrary PIDs** on a VM running other workloads.

~~~bash
# Read-only: inspect any processes still holding the three namespaces:
sudo ip netns pids pmtu-c
sudo ip netns pids pmtu-r
sudo ip netns pids pmtu-s

# Read-only: if pmtu-r still exists, check rules:
sudo ip netns exec pmtu-r iptables -S OUTPUT
~~~

If the **lab ICMP rule remains**, remove it cleanly as in Section 10.1; never flush firewall chains and **never run delete commands on namespaces your lab session did not create**. Once you confirm all three namespaces are the disposable ones created in Section 6 with zero remaining critical processes:

~~~bash
# Strictly on a disposable lab VM after stopping HTTP and captures:
sudo ip netns del pmtu-c
sudo ip netns del pmtu-r
sudo ip netns del pmtu-s

# Read back: lab names should be absent:
ip netns list
~~~

Deleting self-created namespaces deletes the veth interfaces, routes, filter rules, and netns state inside them. If a process still holds a namespace open, `ip netns del` unlinks the name without releasing resources right away—stop verified lab processes first and check. Never alter root-namespace routing, host-level sysctls, or host security policies during cleanup.

### 20.2. Required Lab Deliverables

A complete practical write-up contains:

1. **Topology**: client/router/server diagram plus IP/MTU/route table backed by `ip -d link` and `ip route get` output.
2. **Small control**: small GET/POST success in both bad mode and good mode.
3. **Large transfer**: 256 KiB POST impact when ICMP feedback is blocked, with TCP Seq/ACK/retransmission and packet-size evidence (or latency + PLPMTUD evidence if the stack recovered automatically).
4. **Router evidence**: oversized DF packets entering ingress, egress MTU 1400, and generated/filtered ICMP counts/captures within observation limits.
5. **Recovery evidence**: after removing the exact rule, the sender adapts packet sizes and the server confirms **`received=262144`** (not client `size_upload` alone).
6. **Counterfactuals**: why the lab fault was not DNS, a TCP port firewall block, Zero Window, or an HTTP body cap.
7. **Limits and security**: note IPv4/TCP/HTTP lab-only scope (not representative of production IPv6/UDP/VPN), capture drops/cache/probing notes, and completed cleanup.

### 20.3. Common Lab Setup Mistakes

| Lab Mistake | Likely Cause | How to Handle |
| --- | --- | --- |
| Small GET also times out | Wrong route, forwarding off, HTTP server bind, or interface down | Check `ss -lnt`, routes, link UP, forwarding before mentioning PMTU |
| Large POST passes while ICMP blocked | TCP MTU probing, naturally small MSS, cached PMTU, small packets | Check `ss -tin`, packet lengths/DF, and counters; use a clean lab |
| ICMP drop counter stays 0 | No oversized DF emitted, wrong namespace/backend, wrong route | Inspect egress MTU, route, DF flag, and filter match |
| Server doesn't return 200 after lifting filter | Stale POST thread, timeout, PTB still blocked on path | Check server logs, reader state, fresh connection, and PCAP |
| Ping `-s 1373` fails locally immediately | Kernel already cached PMTU 1400 | Log observation; do not claim packets crossed to the router |
| Wireshark displays frames > MTU | Host offload/coalescing/capture hook point | Account for GSO/TSO/GRO and actual router egress MTU |
| `iptables` missing or rule won't match | Lab image/backend unsupported | Stop; never fall back to host-wide rules |
| Namespace fails to delete | Lab server or capture still holds netns open | Stop **lab** processes, check `ip netns pids`, then clean up |

### 20.4. Key Takeaways

**Path MTU is not the endpoint's local MTU.** Every packet must fit the smallest MTU along its **actual forwarding path**; an appropriate TCP MSS aids initial packetization, while PMTUD propagates bottleneck limits back to the source. With IPv4 DF=1, routers cannot fragment oversized packets and normally return **ICMP Type 3/Code 4 Fragmentation Needed**. In IPv6, routers never fragment and emit **ICMPv6 Type 2 Packet Too Big**. Blocking this feedback causes **TCP/TLS handshakes and small requests to succeed while large transfers retransmit and time out**.

**Sound reproduction tests causation rather than merely inducing a timeout.** In this lab, holding source, route, server, hop MTU, and payload steady while toggling only **whether ICMP feedback is blocked or permitted** inside the router namespace cleanly isolates the effect across packet Seq/ACK, DF/length, rule counters, and server bytes-read. Even if PLPMTUD rescues the transfer slowly, capturing **recovery time, retransmissions, and MSS adjustments** still produces valid operational evidence without falsifying configs.

Outside the lab in **NETWORK_TROUBLESHOOTING**, follow the workflow: **confirm symptom and data direction → verify DNS/routing/TCP connect/TLS → capture on both sides and at the bottleneck → compare IP total length/DF, MSS/PMTU, ICMPv4/v6 PTB, Seq/ACK, and app reads → rule out Zero Window, HTTP body caps, or DB backlogs → change tunnel MTU, TCP MSS, or ICMP policy only with evidence and approval → verify on the affected client cohort across small/large, upload/download, TCP/UDP, IPv4/IPv6, and security invariants → state exact limits**. Until the drop hop and PMTU feedback are proven, **never raise timeouts, block ICMP, flush firewalls, or change system-wide MTUs by guesswork**.
