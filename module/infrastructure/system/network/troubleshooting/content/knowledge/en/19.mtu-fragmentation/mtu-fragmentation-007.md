# Using Packet-Size Tests Appropriate to the Protocol and Operating System

## Learning Objectives

In the **MTU and Fragmentation** chapter of the **NETWORK_TROUBLESHOOTING** module, a connection may **succeed on small pings and complete TCP handshakes, yet hang on page loads, file transfers, VPN connections, or gRPC streams when data grows larger**. Symptoms are easily misattributed to DNS, TLS, HTTP, or a slow backend, when the real cause may involve **Path MTU, IPv4 fragmentation, blocked ICMP Packet Too Big, tunnel encapsulation, TCP MSS, or UDP datagram policies**.

This lesson guides selecting **packet-size tests matched to protocol and operating system**, calculating from the **IP packet MTU** rather than guessing payload sizes, noting the inferential limits of ICMP Echo, and cross-checking with **TCP/UDP/TLS/HTTP logs, packet captures, and network devices**. The objective is evidence-based isolation, without changing MTU or enabling fragmentation by guesswork.

After this lesson, you can:

1. Distinguish **link MTU, Path MTU (PMTU), TCP MSS, ICMP/UDP payload size**, and application data size.
2. Accurately compute test sizes for **IPv4/IPv6**, including IP, ICMP, TCP, UDP, and tunnel overhead when real encapsulation is known.
3. Use **Linux `ping -M do -s`**, **Windows `ping -f -l`**, and appropriate BSD/macOS syntax without mixing up OS flags.
4. Understand why **IPv6 routers do not fragment** and require ICMPv6 **Packet Too Big**; while IPv4 has DF, ICMP **Fragmentation Needed**, and possible fragmentation when DF is unset.
5. Explain why passing small or even large pings **does not by itself prove** TCP, TLS, QUIC, or HTTP works.
6. Use controlled incremental size probes, `tracepath`, `ip route`, `ss`, `tcpdump`, cURL, and logs to separate MTU issues from ICMP filtering, packet loss, congestion, ACLs, or application bugs.
7. Read **outbound packets, MTU ICMP replies, TCP retransmissions, advertised MSS, tunnel overhead, and return paths** along a timeline.
8. Write a report containing **calculation formulas, observation points, commands run, pass/fail sizes, hypotheses, and next tests**.

> **Principle:** "ping succeeded at 1472 bytes" is only an **ICMP observation on that path, direction, and time**, not proof every flow uses the same PMTU. "Large ping timed out" does not prove MTU is the cause either: ICMP may be rate-limited, filtered, or routed differently from TCP.

## 1. Reading three units accurately: MTU, IP packet, and probe payload

**MTU (Maximum Transmission Unit)** of an IP interface generally denotes the **maximum size of an IP-layer packet** the interface can forward directly as configured, excluding Layer 2 Ethernet framing. **Path MTU** is the limit fitting a **specific IP path**, which may be smaller than the local interface MTU due to tunnels, WAN links, or an intermediate hop.

~~~text
Application / API / RPC
       |
       v
Transport: TCP / UDP / ICMP(v6)
       |
       v
IPv4 or IPv6 packet (size compared against IP MTU)
       |
       v
Ethernet / PPPoE / Wi-Fi / VPN tunnel / overlay encapsulation
       |
       v
Each link has its own limit; PMTU depends on the path
~~~

For instance, an Ethernet host having an IP MTU of 1500 does not guarantee the entire path over a VPN has a PMTU of 1500. If a tunnel adds outer IP/UDP/encapsulation headers while the underlay keeps MTU 1500, **the inner IP packet size** may need to shrink.

### 1.1. Why not add the Ethernet header to the ping formula?

On standard Ethernet, IP MTU 1500 is **1500 bytes of IP packet**; the Ethernet header, FCS, and VLAN tags belong to Layer 2 framing and **are not added directly into 1500 when computing ICMP payload**. VLAN tags make the wire frame longer; there is no rule saying "whenever VLAN exists, always subtract 4 bytes from IP MTU" if devices support properly sized frames.

With PPPoE, GRE, IPsec, WireGuard, VXLAN, Geneve, or cloud overlays, determine **which overhead actually consumes underlay MTU** and check interface MTUs on both ends; do not use a single hardcoded overhead across all deployments.

### 1.2. Different sizes that are easily confused

| Metric | Unit/object | What it measures |
| --- | --- | --- |
| Interface MTU | Bytes of an IP packet on an interface in context | Local config limit, not guaranteed end-to-end PMTU |
| **PMTU** | Bytes of an IP packet along a one-way path/flow | Effective limit across hops |
| **TCP MSS** | Bytes of TCP payload advertised/selected per direction | Not the full IP packet size |
| **ICMP Echo data size** | Bytes of Echo data after the ICMP header | Usually `-s` on Linux/macOS, `-l` on Windows |
| **UDP payload length** | Bytes of app data after the UDP header | Excludes the 8-byte UDP header and IP header |
| **HTTP body length** | Bytes of app payload after TCP/TLS/HTTP framing | A large body is split across many TCP segments |
| **Ethernet frame size** | Includes Layer 2 framing as displayed by devices | Not identical to IP MTU |

**Do not use downloaded file size to infer IP packet size.** A 10 MB file can be carried in thousands of TCP segments smaller than PMTU; conversely, a 1600-byte UDP datagram can fail on a 1500 PMTU without app/transport segmentation.

## 2. Formula to calculate ICMP Echo payload without exceeding MTU

When running ping, `payload size` is normally the byte count of **ICMP Echo data**, excluding the ICMP header and IP header.

### 2.1. IPv4 without IP options

~~~text
IPv4 packet = IPv4 header + ICMPv4 header + Echo data
            = 20 bytes   + 8 bytes       + Echo data

To make IP packet equal MTU:
Echo data = MTU - 20 - 8
          = MTU - 28
~~~

With **MTU = 1500**:

\[
\text{IPv4 Echo data}=1500-20-8=\mathbf{1472\ bytes}
\]

Thus Linux `ping -s 1472` or Windows `ping -l 1472` (with proper flags) produces an IPv4 Echo Request with an IP length of roughly **1500 bytes** if the IPv4 header has no options. Testing 1473 bytes typically requires a 1501-byte IPv4 packet, exceeding MTU 1500.

### 2.2. IPv6 without extension headers

~~~text
IPv6 packet = IPv6 base header + ICMPv6 header + Echo data
            = 40 bytes         + 8 bytes       + Echo data

Echo data = MTU - 40 - 8
          = MTU - 48
~~~

With **MTU = 1500**:

\[
\text{IPv6 Echo data}=1500-40-8=\mathbf{1452\ bytes}
\]

With **MTU = 1280**:

\[
\text{IPv6 Echo data}=1280-40-8=\mathbf{1232\ bytes}
\]

**Important assumption:** formulas use basic IP headers; if **IPv4 options, IPv6 extension headers, or outer encapsulation** exist, add real overhead. A ping command may also interact with PMTU cache and the OS's IPv6 Fragment header policy; do not assume every ping generates a single unsplit IP packet on the wire without checking a capture.

### 2.3. Quick lookup table by candidate MTU

| Expected IP MTU (bytes) | Max IPv4 Echo data (MTU−28) | Max IPv6 Echo data (MTU−48) | Context commonly needing verification |
| ---: | ---: | ---: | --- |
| 1500 | 1472 | 1452 | Standard Ethernet |
| 1492 | 1464 | 1444 | Some PPPoE links |
| 1480 | 1452 | 1432 | Hypothetical tunnel/encapsulation |
| 1450 | 1422 | 1402 | Hypothetical overlay |
| 1400 | 1372 | 1352 | Hypothetical VPN/tunnel |
| 1280 | 1252 | 1232 | IPv6 minimum MTU and some tunnels |

Values like 1492/1480/1450/1400 in the table are **calculation candidates**, not confirmation that your network actually uses that MTU. If interface MTU is lower than the tested value, ping may be rejected **right at the sending host**; if in-path PMTU is lower, results depend on DF, ICMP replies, and firewalls.

## 3. TCP MSS differs from ICMP data size: do not use 1472 as TCP MSS

With a basic **20-byte** IPv4 TCP header at MTU 1500:

~~~text
IPv4 TCP packet = IPv4 header 20 + TCP header 20 + TCP payload
Basic TCP MSS   = 1500 - 20 - 20 = 1460 bytes
~~~

With IPv6 without extension headers:

~~~text
IPv6 TCP packet = IPv6 header 40 + TCP header 20 + TCP payload
Basic TCP MSS   = 1500 - 40 - 20 = 1440 bytes
~~~

| On a path with MTU 1500 | Basic headers | Remaining data |
| --- | --- | --- |
| ICMPv4 Echo | IPv4 20 + ICMP 8 | **1472 bytes Echo data** |
| ICMPv6 Echo | IPv6 40 + ICMPv6 8 | **1452 bytes Echo data** |
| TCP/IPv4 | IPv4 20 + TCP 20 | **1460 bytes basic TCP MSS** |
| TCP/IPv6 | IPv6 40 + TCP 20 | **1440 bytes basic TCP MSS** |
| UDP/IPv4 | IPv4 20 + UDP 8 | **1472 bytes UDP payload** |
| UDP/IPv6 | IPv6 40 + UDP 8 | **1452 bytes UDP payload** |

**Note:** TCP options, timestamps, SACK, TCP segmentation offload, and tunnels can affect actual segment sizes; MSS in SYN, learned PMTU, and actual packet sizes must be observed per flow. MSS is **advertised per direction**; do not assume both directions share identical MSS.

A TCP connection can send payloads larger than MSS **across multiple segments**; MSS is not the maximum size of an HTTP body or gRPC message.

### 3.1. MSS clamping is a conditional mitigation, not a first step

On some paths over low-PMTU tunnels, devices may apply **TCP MSS clamping** on SYN to help TCP endpoints pick smaller segments. This can ease symptoms when PMTUD is broken, yet:

- Does not replace permitting required ICMP PTBs per policy.
- Does not automatically fix **UDP/QUIC** paths, which do not use TCP MSS.
- Does not fix routing bugs, packet loss, or backend errors.
- Can affect both directions and throughput.
- Requires examining SYN options, rule hook effectiveness, and NAT/proxy termination.

**Do not modify MSS clamping or interface MTU before collecting evidence** on PMTU, paths, and impact.

## 4. IPv4 DF, fragmentation, and ICMP Fragmentation Needed

IPv4 has the **Don't Fragment (DF)** flag. For an IPv4 packet larger than egress MTU:

- If **DF is set**, compliant routers **must not fragment** the packet; they may drop it and emit **ICMP Destination Unreachable, Fragmentation Needed** (IPv4 Type 3 Code 4) with MTU info if supported.
- If **DF is unset**, an IPv4 router may fragment the packet when allowed, though some networks/firewalls still block fragments or apply other conditions.
- Receivers normally need to **reassemble fragments** before transport/application layers handle the original packet.

### 4.1. Fragmentation exists, yet is not the default solution

~~~text
Sender IPv4 packet 1500 bytes, DF=0
               |
           Hop MTU 1400
               |
   Router may create multiple IPv4 fragments
               |
   Receiver reassembles before handing to UDP/TCP
~~~

IPv4 fragments use **Identification, fragment offset (8-byte units), and More Fragments flag** per rules. They can be dropped by filtering, reassembly timeouts, missing pieces, overlap policies, or intermediate gear. The first fragment may carry the TCP/UDP header, while trailing fragments lack full port details for firewall classification.

**"Small packets work while large DF=0 packets fragment and get lost"** is a distinct failure mode from DF=1 being dropped and ICMP Fragmentation Needed being blocked. Read IP flags/fragment offsets and real traffic instead of lumping every "exceeds MTU" scenario into one conclusion.

### 4.2. PMTUD and black holes

In traditional **Path MTU Discovery (PMTUD)**, the sender transmits packets matching DF/PMTU, a router reports it cannot forward oversized packets, and the sender adjusts packet size down to what fits.

~~~text
Host A (interface MTU 1500)              Router R (egress MTU 1400)
   | IPv4 1500 bytes, DF=1 ----------------->|
   |                                        | Cannot forward fragment
   |<---- ICMP Type 3 Code 4 (MTU 1400) ----|
   | Sender updates PMTU/segment size       |
   | IPv4 packet <=1400 -------------------->|
~~~

If the MTU ICMP message is blocked by a firewall, the sender may keep emitting oversized packets or hit retries/backoff; users see **connections succeed yet large data hang**. This is a form of **PMTU black hole**.

However, **not receiving ICMP** does not automatically prove a firewall dropped the notice; ICMP could be rate-limited, hit a broken reverse route, never be generated by the router, or the packet never reached the relevant hop. Compare sent packets, logs/counters, and captures at both ends or near the bottleneck.

### 4.3. Caution about IPv4 DF probes

An IPv4 ping with DF only tests **one ICMP Echo path** and policy at that instant. If the sender immediately returns `message too long`, this could be a **local interface/PMTU cache limit**. If packets go out and ICMP Fragmentation Needed returns from a router, you have evidence of a lower-MTU hop. If you only get `Request timed out`, the cause remains undetermined.

## 5. IPv6: routers do not fragment, Packet Too Big is essential

Unlike IPv4, **IPv6 routers do not fragment packets**. When a packet is too large for the next hop, the router drops it and may send **ICMPv6 Packet Too Big, Type 2**, notifying the sender of the MTU. If fragmentation is needed in IPv6, the **source node** handles it via the IPv6 Fragment extension header when appropriate; routers do not proactively split packets like IPv4.

~~~text
IPv6 Host A                         Router R, downstream MTU 1280
    | 1500-byte IPv6 packet ------------>|
    |                                    | Too big; no fragmenting
    |<---- ICMPv6 Packet Too Big 1280 ---|
    | Host A adjusts packetization       |
    | IPv6 packet <=1280 --------------->|
~~~

**IPv6 mandates a minimum link MTU of 1280 bytes** (with specific mechanisms/exceptions when an underlying link cannot directly carry that size). An IPv6 path can have PMTU below 1500 yet must still ensure proper Packet Too Big handling.

### 5.1. No equivalent DF bit in IPv6

- Windows `ping -f` sets **IPv4 DF**; do not use it as an equivalent test on IPv6.
- Linux `ping -M do` in this lesson is primarily used to control **IPv4 DF/PMTUD**; do not treat it as creating an "IPv6 DF bit".
- For IPv6, send appropriately sized Echo payloads and read **local errors, Packet Too Big, and actual packets**; if the goal is checking **unfragmented packets**, verify via captures/source behavior rather than ping exit codes alone.
- ICMPv6 serves essential functions like Neighbor Discovery and Path MTU. Do not propose blocking all ICMPv6 "for safety", as that can break connectivity.

### 5.2. Formulas 1452 and 1232 are not universal thresholds for all IPv6 packets

Packets with extension headers need extra overhead. A 1500-byte IPv6 packet with 16 bytes of extension headers leaves less Echo data than the simple 40+8 formula; know the real packet format. Similarly, tunnels/overlays make **outer packets** larger than inner IPv6 packets, lowering effective inner PMTU.

## 6. Choosing the right ping options by operating system

**Flags with the same letter can mean completely different things across Linux, Windows, and macOS.** Never copy commands without checking the platform. In particular, **`-f` on Windows ping means IPv4 Don't Fragment**, whereas **`-f` on many Linux ping builds means flood ping**, which must not be used in safe labs.

| OS/tool | Specify Echo data size | Specify IPv4 DF | Limit Echo Request count | Key notes |
| --- | --- | --- | --- | --- |
| Linux iputils `ping` | `-s BYTES` | `-M do` | `-c COUNT` | `-M` varies by implementation; not universal across BusyBox |
| Windows `ping.exe` | `-l BYTES` | `-f` with `-4` | `-n COUNT` | `-w` timeout is usually in **milliseconds** |
| macOS/BSD `ping` | `-s BYTES` | Usually `-D` for macOS IPv4 | `-c COUNT` | Confirm via `man ping`/help on exact version |
| IPv6 on many Linux systems | `ping -6 -s BYTES` | No IPv6 DF bit | `-c COUNT` | Read ICMPv6 PTB/IPv6 Fragment |
| IPv6 Windows | `ping -6 -l BYTES` | Do not use `-f` | `-n COUNT` | Do not copy IPv4 DF flag |

**Warning when copying commands:** addresses `192.0.2.20`, `203.0.113.20`, and `2001:db8::20` below are documentation data only, **not live test endpoints**. Replace with an authorized machine/peer capable of replying to ICMP Echo. Do not measure out-of-scope traffic.

## 7. Linux: size-based IPv4 DF tests

### 7.1. Check interface MTU and path first

~~~bash
# UTC timestamp to correlate with logs/pcap.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Inspect interface MTU, addresses, and state.
ip -br link
ip -br address

# Route chosen by kernel for illustrative destination IP.
ip route get 192.0.2.20

# Details of suspected interface, if authorized.
ip -d link show dev eth0
~~~

**Limitation:** `ip route get` runs in the current network namespace; with containers, VRFs, policy routing, source-based routing, VPN tunnels, or service meshes, the app's true path may differ. If `eth0` does not exist, pick the real interface; do not create/edit interfaces.

### 7.2. DF ping at a few sizes, bounded count

~~~bash
# IPv4, 3 Echo Requests, ~2s timeout per reply per iputils.
# Run only toward authorized IPs.
ping -4 -M do -s 1200 -c 3 -W 2 192.0.2.20

# For IP MTU candidate 1400: Echo data = 1400 - 28 = 1372.
ping -4 -M do -s 1372 -c 3 -W 2 192.0.2.20

# For IP MTU candidate 1500: Echo data = 1500 - 28 = 1472.
ping -4 -M do -s 1472 -c 3 -W 2 192.0.2.20
~~~

**Field breakdown:**

- `-4` forces IPv4 so IPv6 paths are not mixed in.
- `-s 1472` requests **1472 bytes of Echo data**, producing a ~1500-byte standard IP packet.
- `-M do` in iputils selects DF PMTU discovery mode, **preventing IPv4 router fragmentation during the test**.
- `-c 3` limits to 3 probes, avoiding continuous pings.
- `-W 2` in Linux iputils sets reply wait time in seconds per version semantics.

If the command reports `invalid option` or BusyBox does not support `-M`, that is **not a network MTU error**. Use a ping build supporting the feature or approved observation tools; check `ping -h`/`ping --help` locally.

### 7.3. How to read four result patterns

~~~text
A. Echo Reply received:
64 bytes from 192.0.2.20: icmp_seq=1 ...

B. Local/kernel error:
ping: local error: message too long, mtu=1400

C. Router returns ICMP reporting PMTU:
Frag needed and DF set (mtu = 1400)

D. No reply within deadline:
Request timeout / 100% packet loss in test
~~~

**A:** ICMP Echo reply arrived at current size/path; does not prove TCP/HTTPS or UDP works at that size.  
**B:** host or kernel PMTU cache **already knows** it cannot send the packet under requested constraints; the packet may not even leave the interface.  
**C:** evidence of a hop replying with an oversized-MTU error on the measured path (correlate source/time).  
**D:** missing ICMP Echo Reply in the test window, **which does not prove MTU is the cause**: Echo/ICMP PTB may be blocked, host rate-limiting, path loss, silent host, or unreachable packets.

Do not treat the MTU printed by a kernel error as the latest direct measurement of all hops; the kernel may be using a cached **route PMTU entry**.

### 7.4. Narrowing the approximate threshold without flooding

Suppose Echo data 1372 succeeds and 1472 fails. You can run controlled probes:

~~~bash
# At MTU 1450: Echo data 1422.
ping -4 -M do -s 1422 -c 3 -W 2 192.0.2.20

# At MTU 1420: Echo data 1392.
ping -4 -M do -s 1392 -c 3 -W 2 192.0.2.20
~~~

Narrow via **binary search or a few planned values**, never looping through thousands of sizes. Call it a **candidate threshold for the ICMP path** only if the pattern repeats and packet loss/rate limiting are ruled out; do not change service MTU from this result alone.

### 7.5. Linux tracepath adds context

~~~bash
# If tracepath is installed; inspect route and suggested PMTU.
tracepath -n 192.0.2.20
~~~

`tracepath` on Linux typically uses probes to infer PMTU and hops, though results depend on **router ICMP replies, routing, firewalls, container privileges, and versions**. Missing PMTU info or question marks at a hop do not prove that hop is healthy or broken. `tracepath` is not a substitute for real TCP/UDP app traffic.

## 8. Windows: use ping -f -l for IPv4, do not mix Linux flags

### 8.1. Inspect interfaces and IP MTU

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# NlMtu is the MTU value reported by Windows for the IP interface.
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# A non-intrusive way to view per-interface IPv4 MTU.
netsh interface ipv4 show subinterfaces

# Check TCP/443 path, does not prove PMTU.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

In Windows, **`NlMtu` is the MTU seen by the interface/stack**, not verified end-to-end PMTU. A VPN or virtual adapter may have a different MTU than Wi-Fi/Ethernet. `Test-NetConnection` only checks **TCP connect** to the port, not large data packets or end-to-end TLS/HTTP.

### 8.2. IPv4 ping with DF

~~~powershell
# 3 Echo Requests, data size 1200, timeout 2000 milliseconds.
ping -4 -f -l 1200 -n 3 -w 2000 192.0.2.20

# Candidate MTU 1400 => 1372 Echo data.
ping -4 -f -l 1372 -n 3 -w 2000 192.0.2.20

# Candidate MTU 1500 => 1472 Echo data.
ping -4 -f -l 1472 -n 3 -w 2000 192.0.2.20
~~~

Windows flags:

- `-4` uses IPv4.
- `-f` sets DF for the IPv4 packet.
- `-l 1472` is Echo data payload size, **not IP packet total length**.
- `-n 3` sends three Echo Requests, avoiding continuous pinging.
- `-w 2000` waits at most ~**2000 milliseconds** per Echo Reply.

**Especially important:** on Linux iputils, `ping -f` is usually **flood ping**, not DF. Do not copy Windows commands onto Linux.

### 8.3. Reading Windows replies

Possible messages include:

~~~text
Reply from ...: bytes=... time=... TTL=...
Packet needs to be fragmented but DF set.
Request timed out.
Destination host unreachable.
General failure.
~~~

**Packet needs to be fragmented but DF set** supports that the packet cannot travel at that size/DF, though you must check whether the reply came from the **local machine or a router** plus route/PMTU cache. **Request timed out** does not pinpoint oversized packets; ICMP may be filtered or the remote silent. **Destination unreachable/General failure** requires inspecting routing, interfaces, policies, and OS context before blaming MTU.

Windows Firewall, VPN policies, or corporate networks may block ICMP Echo; `ping` outputs must be cross-checked against real TCP/UDP tests.

## 9. macOS and BSD: do not assume -M do or -f work like Linux/Windows

On macOS versions using BSD-style ping, **`-s`** sets Echo data size and `-c` limits request count. Depending on the system, **`-D`** usually sets IPv4 Don't Fragment; **verify with `man ping` on that exact macOS build** before running.

~~~bash
# Check MTU on real interface, e.g., en0, if appropriate.
ifconfig en0

# IPv4 DF using macOS syntax supporting -D.
ping -D -s 1200 -c 3 192.0.2.20

# IPv4 Echo data 1472 => 1500 IP packet if IPv4 header is 20.
ping -D -s 1472 -c 3 192.0.2.20
~~~

**Do not use** Linux `ping -M do` on macOS if unsupported. Conversely, **`-D` on some Linux iputils means timestamp**, not DF; this shows flag letters cannot be guessed by character alone.

If macOS/BSD or a given build lacks the expected DF option, do not guess other flags. Check `man ping`, `ping -h`, or organization-supported tools for an equivalent test.

### 9.1. Other factors that can make macOS results differ from Windows

- App may pick **IPv6** while IPv4 ping uses an IPv4-only destination.
- Machine may route through a **`utun`/VPN interface** rather than `en0`.
- macOS routing and PMTU caches may differ per flow.
- Sleep/wake or Wi-Fi/VPN changes can alter the path.
- Certain ICMP errors may be policy-limited on the network regardless of ping flags.

**Use the same destination IP, valid interface/route, load level, and timestamp** when comparing two operating systems. Do not treat a difference in one ping run as proof of an OS bug.

## 10. Size-based IPv6 ping on Linux and Windows

### 10.1. Linux IPv6: use -6 and MTU−48

~~~bash
# 2001:db8::20 is a documentation IPv6 address.
# 1232 data => 1280 IPv6 packet if no extension headers.
ping -6 -s 1232 -c 3 -W 2 2001:db8::20

# 1352 data => 1400 IPv6 packet.
ping -6 -s 1352 -c 3 -W 2 2001:db8::20

# 1452 data => 1500 IPv6 packet.
ping -6 -s 1452 -c 3 -W 2 2001:db8::20
~~~

**Limitation:** there is no IPv4-like IPv6 DF bit. If the size is large enough for the source to choose fragmentation or hit a local error, inspect real packets and ICMPv6 PTB to see whether a single packet is actually being tested. Do not declare a PMTU threshold solely from ping exit codes, especially if remote Echo Replies are filtered.

### 10.2. Windows IPv6: -6 and -l, do not use -f

~~~powershell
# 3 IPv6 Echo Requests, payload 1232/1452 bytes.
ping -6 -l 1232 -n 3 -w 2000 2001:db8::20
ping -6 -l 1452 -n 3 -w 2000 2001:db8::20
~~~

Windows `-f` is only for IPv4; for IPv6 read **Packet Too Big**, route/PMTU cache, and how the stack emits real packets.

### 10.3. macOS IPv6

On macOS versions with `ping6`, you can use the examples below after checking the installed manual:

~~~bash
# Only when ping6 is present and supports -s/-c on the system.
ping6 -s 1232 -c 3 2001:db8::20
ping6 -s 1452 -c 3 2001:db8::20
~~~

If `ping6` is absent or syntax differs, check the OS CLI docs instead of guessing options. **IPv6 results must be analyzed separately from IPv4**; the two addresses may traverse different tunnels/routers.

## 11. Finding a size threshold without prematurely calling it PMTU

A useful test must isolate **payload size, IP family, DF, destination IP, route, timestamp, rate, and timeout**.

### 11.1. Hypothetical result table

| IPv4 Echo data | Expected IP packet | Result | What can be stated |
| ---: | ---: | --- | --- |
| 100 | 128 | 3/3 replies | Small ICMP replies work |
| 1200 | 1228 | 3/3 replies | ICMP at this size replies |
| 1372 | 1400 | 3/3 replies | ICMP path can carry ~1400 packets in test |
| 1422 | 1450 | 0/3, ICMP Frag Needed MTU 1400 | Clear feedback suggesting 1400 PMTU limit |
| 1472 | 1500 | Local error `message too long, mtu=1400` | Kernel already holds 1400 PMTU cache/local limit |
| 1200 (repeat) | 1228 | 3/3 replies | Small ICMP connectivity still intact |

**With these facts**, there is a solid basis for a candidate IPv4 PMTU of **1400** on the measured path, because **ICMP explicitly reported the MTU** and results are consistent. If the 1422 row merely timed out with no PTB, consider loss/filtering/rate limiting before concluding.

### 11.2. Confidence levels of observations

| Observation | Strength for concluding MTU | Next step |
| --- | --- | --- |
| Local `EMSGSIZE/message too long` with MTU | Strong for current **local/PMTU cache** limit | Check route/cache and whether packets went out |
| ICMPv4 Fragmentation Needed with MTU | Strong for a hop reporting low PMTU | Match flow, ICMP source, route, packet size |
| ICMPv6 Packet Too Big with MTU | Strong for IPv6 path segment reporting PMTU | Check whether PTB reached and was used by sender |
| Large DF Echo reply succeeds | Evidence ICMP round-trip carried that size on current path | Compare real app flow/protocol if app still fails |
| Large DF Echo times out, small Echo succeeds | **Insufficient**: could be PMTU, size ACL, rate limit, or loss | Captures, PTB logs, TCP/UDP tests |
| All Echoes time out, TCP works | ICMP may be blocked | Do not use ping as MTU evidence |
| TCP handshake succeeds, TLS response hangs | Consistent with PMTU black hole, though not unique | MSS, TLS flights, retransmits, ICMP PTB, backend logs |

Do not treat the "largest passing size" from a few pings as an exact measurement for all paths when **ECMP, load balancing, policy routing, asymmetric return paths, VPN shifts, or PMTU caches** exist.

### 11.3. Why stepped size tests are more reliable than one packet

- **Local limit:** a size exceeding egress interface MTU is rejected immediately by the stack; reveals nothing about intermediate hops.
- **Random packet loss:** sending 1 ping can time out despite a valid size; small sample counts and repeats help distinguish.
- **ICMP rate limits:** rapid probes can trigger rate limiting, creating a false threshold.
- **Route shifts:** mobile/VPN/Wi-Fi switching alters the threshold.
- **Traffic shaping/policy:** may treat ICMP differently from TCP/UDP, or classify by port.
- **PMTU cache:** an earlier probe updated the cache, causing later commands to fail locally without putting a new packet on the wire.

Therefore, record **probe sequence**, timestamps, and a repeat small test after a large size fails.

## 12. Tunnels, VPNs, VLANs, PPPoE, overlays: compute inner/outer overhead at the right layer

When encapsulation adds outer headers, **max inner packet size** depends on **underlay MTU** and actual total overhead.

~~~text
Inner IP packet
      |
      + encapsulation / tunnel header(s)
      + outer IP header
      + outer UDP/ESP/GRE/... headers if used
      v
Outer IP packet must be <= MTU of underlay next hop
~~~

General formula:

\[
\text{Candidate inner PMTU}\ \leq\ \text{Underlay PMTU}-\text{Encapsulation overhead}
\]

**Watch units:** if underlay MTU is measured as **outer IP packet size**, overhead must include only encapsulation pieces sitting inside that outer IP packet. Do not subtract Ethernet headers or VLAN tags twice, and do not use "50-byte overhead" for every VXLAN because outer IPv4/IPv6, security headers, and Layer 2 setups differ.

### 12.1. Example with confirmed 80-byte overhead

Suppose underlay PMTU is **1500** and tools/design confirm total tunnel overhead is **80 bytes** in matching units:

~~~text
Underlay PMTU         1500 bytes
Encapsulation           80 bytes
--------------------------------
Candidate inner IP MTU 1420 bytes

IPv4 ICMP Echo data = 1420 - 28 = 1392 bytes
IPv6 ICMP Echo data = 1420 - 48 = 1372 bytes
~~~

This is a **mathematical example**; 80 must not be treated as default overhead for WireGuard, IPsec, or VXLAN. Confirming effective MTU requires checking **tunnel type, outer IPv4/IPv6, encryption/auth headers, padding, VLAN/PPPoE, and actual underlay config**.

### 12.2. Tunnel interface MTU is not always underlay MTU

A VPN may set a virtual interface MTU smaller than the physical NIC. When running `ip -d link` or `Get-NetIPInterface`, record the exact interface used by the **app/route**: `tun0`, `wg0`, `utun`, `vEthernet`, or the physical NIC. Check tunnel endpoint routes/outer paths, since inner routes and outer encapsulated paths can differ.

### 12.3. Jumbo frames do not automatically improve end-to-end paths

If an internal LAN enables MTU 9000 yet the WAN/VPN has PMTU 1500/1400, oversized packets still need segmentation/fragmentation or PTB. **Jumbo frames help only when all relevant segments support them and apps handle them properly.** Do not raise every NIC to MTU 9000 just for throughput, especially across LAGs, virtual switches, cloud NICs, and overlays.

## 13. When ping passes yet TCP/TLS/HTTPS still hangs

A path can reply to 1472-byte ICMP Echoes while HTTP/gRPC fails because **protocols, directions, or paths differ**.

### 13.1. PMTU black hole pattern in TCP/TLS

~~~text
Client -> Server: TCP SYN (small packet)             OK
Server -> Client: TCP SYN-ACK (small packet)         OK
Client -> Server: TLS ClientHello (small)            OK
Server -> Client: Large TLS handshake flight         TCP segments lost/unACKed
Server retransmits same TCP segment                  Continues timing out
Client: TLS handshake timeout
~~~

Competing possibilities:

- Low PMTU on **Server → Client**; ICMP PTB blocked so sender fails to adjust in time.
- Advertised TCP MSS misaligned with actual tunnel/route.
- Firewall filtering IP fragments or enforcing packet-size policies.
- Unrelated TCP congestion/packet loss.
- Middlebox/LB/TLS inspection/MTU offload interactions.
- Internal TLS library bug on server or client.

**Do not say** "the TLS certificate is too big and broke it" merely because the timeout occurs during the certificate flight. TLS records can span multiple TCP segments; check **on-wire** IP packet sizes, MSS, retransmissions/ACKs, ICMP PTB, and TLS logs. A large certificate chain only **exposes the symptom** rather than being the final root cause.

### 13.2. TCP segmentation, GSO/GRO, and host captures

On Linux, NICs and the kernel can use **TSO/GSO** to segment outbound data after host capture points, and **GRO/LRO** to coalesce inbound data before capture points. Thus a host pcap can show a "TCP packet" buffer larger than MTU even though **frames on the wire never exceed MTU**.

How to verify:

- Read interface MTU, MSS in TCP SYN, and `ss -ti` state.
- Capture on the **network side or another device** if permitted.
- Document capture location/driver/offload.
- Do not turn off TSO/GRO on production just for cleaner captures, as it is a runtime change affecting performance.

### 13.3. cURL only measures HTTP/TLS, not a large IP packet directly

~~~bash
# Authorized safe read-only GET endpoint.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

cURL timing fields like `time_connect`/`time_appconnect`/`time_total` are **cumulative timestamps** from the start of the test. `http_code=000` can appear if no HTTP status was received, and is not a real HTTP status.

If TCP/TLS connect quickly yet TTFB or download hangs, inspect **upstream/backend hops, TLS, TCP retransmissions, MSS, and path MTU**. Do not conclude MTU from HTTP latency alone.

### 13.4. Controlled small/large body testing on the same endpoint

In an authorized environment, use a **safe read-only resource** supporting HTTP Range to compare small vs. large responses:

~~~bash
# Technical example only when server confirms Range support and safe GET.
curl --silent --show-error --output /dev/null \
  --range 0-1023 --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'small: code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/test-object.bin'

curl --silent --show-error --output /dev/null \
  --range 0-262143 --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'large: code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/test-object.bin'
~~~

**Check** that the server returns `206 Partial Content` and the exact `Content-Range`; if the server ignores Range, returns the whole file, dynamically alters content, compresses differently, or hits a different CDN cache, the comparison **is no longer equivalent**. Range alters **HTTP response body size**, not IP packet size directly. This test is only supporting evidence of application symptoms as transfer size grows.

Do not download sensitive/huge data or send side-effecting POSTs just to measure.

## 14. UDP, QUIC, and DNS: datagram size differs from TCP MSS

UDP preserves **datagram** boundaries at the transport layer. A large UDP application payload can create an IP datagram exceeding PMTU and requires suitable mechanisms (staying under size, PMTUD/DPLPMTUD, sender fragmentation in IPv6, or IPv4 fragmentation when permitted).

### 14.1. UDP overhead at MTU 1500

~~~text
UDP/IPv4:  IPv4 20 + UDP 8 + payload 1472 = IP packet 1500
UDP/IPv6:  IPv6 40 + UDP 8 + payload 1452 = IP packet 1500
~~~

Using a **1472-byte** app UDP payload is not like TCP MSS 1460. Conversely, a QUIC/HTTP3 app places its own headers/packetization **inside the UDP payload**, so effective app data is even smaller than the datagram.

### 14.2. QUIC and datagram PMTU

QUIC over UDP/443 can use **Path MTU discovery / Datagram Packetization Layer PMTUD** to choose datagram sizes. A session may connect using smaller packets yet hit issues when sending large datagrams. Inspect:

- Actual **UDP source/destination tuple**, NAT, and which IP/port paths run to.
- QUIC connection IDs, packet loss/ACKs, and transport logs if available.
- **Datagram size** and PMTU probe outcomes from the implementation.
- Whether firewalls block UDP/443, ICMP PTB, or fragments.
- Tunnel/overlay overhead, especially when clients use VPNs.

**Do not use TCP ping or OpenSSL `s_client` over TCP/443 to declare a QUIC/HTTP3 path healthy.** They are different protocols/paths.

### 14.3. Large DNS and EDNS(0)

DNS typically uses UDP/53, yet response sizes vary by **EDNS(0) UDP payload size**, DNSSEC, record counts, and server policies. If a response does not fit UDP/path sizes, systems may:

- Shrink the UDP response or set **TC (truncated)** and retry over TCP per rules.
- Lose fragments or miss PMTU/ICMP feedback, causing **DNS timeouts** on large queries.
- Run DoT/DoH over TCP/TLS/HTTPS, completely different from UDP/53 tests.

**Do not label every DNS failure "DNS server down"** if only specific query types or large responses fail. Compare query types, flags, EDNS sizes, resolver logs, packet sizes, and TCP fallback.

### 14.4. Active UDP testing only in labs

`iperf3` can test UDP in an **approved test environment** with a dedicated server and bounded rate/duration:

~~~bash
# LAB ONLY: iperf3 server deployed at authorized peer.
# Limit 100 Kbps, duration 5 seconds, datagram length 1200.
iperf3 -u -c 192.0.2.20 -b 100K -l 1200 -t 5
~~~

This is **not** a default production diagnostic command: it creates new traffic and depends on how `iperf3` packetizes, the receiving server, firewall/policy, and measurement intervals. High UDP loss/jitter does not automatically prove MTU; congestion, CPU, rate limits, or a UDP path differing from ICMP can cause it.

## 15. Using traces, logs, and packet captures to verify causes

### 15.1. Fields to correlate

| Source | What to record | Avoid over-inferring |
| --- | --- | --- |
| Client ping | OS/implementation, family, flags, data size, RTT/loss, local/PTB error | Passing ping means HTTP/gRPC is healthy |
| Route/interface | Interface, gateway, local MTU, route/VRF/namespace | Interface MTU equals entire PMTU |
| TCP SYN/SYN-ACK | MSS options on **both sides**, source/destination tuple, TCP window | Advertised MSS guarantees all segment sizes match |
| TCP data trace | IP total length, DF, retransmits/ACKs, timestamps | Truncated/GRO capture represents real frame sizes |
| ICMPv4 Type 3 Code 4 | Source router, advertised MTU, embedded original headers | Every ICMP error belongs to one flow without matching |
| ICMPv6 Type 2 | Reported MTU, related inner IPv6 packet | Every IPv6 Echo timeout means PTB is blocked |
| Tunnel logs | Inner/outer MTU, encapsulation, fragmentation/drop counters | Overhead is identical across every deployment |
| TLS/HTTP/gRPC logs | Handshake stage, request ID, response completeness, deadline | App timeouts come solely from MTU |

### 15.2. Short tcpdump capturing only MTU-related control/relevant traffic

~~~bash
# Pick real interface; limit to 15 seconds or 120 packets.
# ICMPv4/ICMPv6 and TCP toward illustrative endpoint.
sudo timeout 15 tcpdump -ni eth0 -c 120 -s 160 -vv \
  'icmp or icmp6 or (tcp and host 192.0.2.20)'
~~~

In `tcpdump`:

- IPv4 DF can be displayed in flags.
- IPv4 fragment offset/MF shows fragmentation when captured at the right point.
- ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big carry details to correlate.
- TCP SYN options can contain MSS, requiring sufficient snaplen to observe.
- Capturing on a host can be skewed by offload; inspect egress/underlay when needed.

**Do not enable network-wide captures, export TLS traffic secrets, or store sensitive payloads** without approval. Headers/timings alone suffice for many PMTU hypotheses; pcaps can expose internal IPs, hostnames, and application data.

### 15.3. Wireshark: match filters to the capture point

~~~text
icmp
icmp.type == 3 && icmp.code == 4
icmpv6
icmpv6.type == 2
tcp.flags.syn == 1
tcp.analysis.retransmission
ip.flags.df == 1
ip.frag_offset > 0
~~~

**Notes:**

- `icmp.type == 3 && icmp.code == 4` finds IPv4 Destination Unreachable/Fragmentation Needed when Wireshark decodes properly.
- `icmpv6.type == 2` finds IPv6 Packet Too Big.
- `tcp.flags.syn == 1` helps inspect MSS in SYN/SYN-ACK.
- `tcp.analysis.retransmission` is a heuristic for TCP retransmissions; it does not isolate packet-loss causes on its own.
- `ip.flags.df == 1` and `ip.frag_offset > 0` are IPv4 fields; **IPv6 has no equivalent DF bit**.
- Field names may vary by Wireshark version and dissectors; a filter showing zero packets does not prove packets do not exist.

Do not treat an empty Wireshark capture due to a wrong filter as evidence. Record capture/display filters and tap locations.

### 15.4. Correlating both sides if PTB does not reach sender

~~~text
Sender A                            Router R                       Receiver B
  |  Large IP packet + DF ------------>|
  |                                    | Drops due to egress MTU
  |                                    | Emits ICMP Frag Needed
  |<--- ICMP PTB ? --------------------|
  | (Did A receive it or blocked/lost?)|
~~~

To pinpoint lost ICMP PTB, collect at least:

1. Sender actually **transmitted the large packet** on the wire, not local EMSGSIZE.
2. Router/hop **saw the large packet** and generated ICMP PTB.
3. PTB left the hop and reached the sender along the return path.
4. Sender received and applied the PMTU info.
5. Whether TCP/UDP packetization changed after PTB.

You will not always have capture access on intermediate routers; in that case, note **limited evidence scope** and use provider logs/counters when available.

## 16. Layer-by-layer diagnosis: DNS, TCP, TLS, HTTP, gRPC, and QUIC

A "large packet failure" symptom can originate at many layers, so follow an **ordered decision tree**:

~~~text
App fails based on data size?
    |
    +-- DNS/IP unstable -> check resolver, route, IPv4/IPv6
    |
    +-- TCP connect fails -> check SYN/SYN-ACK, ACL, listener
    |
    +-- TCP connect OK; TLS handshake stalls after large flight
    |       -> check MSS, retransmissions, PTB, certificate/TLS logs
    |
    +-- TLS OK; HTTP headers OK yet large body hangs
    |       -> check response segmentation, flow control, app/logs
    |
    +-- HTTP/2 / gRPC streaming stalls
    |       -> separate stream idle, WINDOW_UPDATE, deadline, MTU
    |
    +-- QUIC/HTTP3 over UDP fails while HTTPS/TCP OK
            -> check UDP/443, NAT, QUIC datagrams, PMTU, ALPN
~~~

### 16.1. Small TCP SYN is not a test of large data packets

A TCP 3-way handshake uses relatively small packets. TCP `ESTABLISHED` only proves TCP state, not that PMTU supports large payloads. If large data packets keep retransmitting, examine **advertised/actual MSS, route/tunnel MTU, window/ACKs, and ICMP PTB**.

### 16.2. TLS record size does not equal IP packet size

A single TLS record can span many TCP segments; do not take TLS record length and conclude every IP packet is that long. TLS 1.3 also encrypts many handshake messages, hiding contents in un-decrypted pcaps. Combine **TCP/IP packet headers and TLS endpoint logs** rather than assuming an "Application Data" record means HTTP returned data.

### 16.3. HTTP 200 headers yet incomplete body

If a proxy already sent HTTP 200 headers yet a large response segment fails to arrive, the client may see a **truncated body** or timeout without necessarily receiving HTTP 504. Check completion/end-of-stream, Content-Length/chunked state, response bytes, and TCP retransmissions. Do not report "HTTP succeeded" from the initial 200 status alone.

### 16.4. gRPC deadlines and HTTP/2 flow control are competing hypotheses

A gRPC stream can reset due to **client deadline**, **stream idle timeout**, **zero flow-control window**, **upstream read timeout**, or a PMTU fault. If packet captures only show TCP retransmissions, PMTU is not yet proven; if server logs show it held back DATA waiting for `WINDOW_UPDATE`, investigate HTTP/2 flow control and the receiver.

### 16.5. QUIC is not proven by TCP/443 tests

HTTP/3/QUIC uses UDP/443 with separate packetization and PMTU discovery. Passing TCP ping/HTTPS only speaks to **a TCP flow**, not the QUIC path. Record HTTP version/ALPN `h3` vs. `h2` and whether the client actually supports QUIC.

## 17. Practical scenarios

### Scenario A — Linux reports local message too long before sending

**Facts:**

~~~text
Host interface/tunnel route MTU = 1400
Linux: ping -4 -M do -s 1372 -c 3    -> Echo replies
Linux: ping -4 -M do -s 1472 -c 3    -> local error: mtu=1400
Egress capture shows no 1472 request on the wire
~~~

**Conclusion:** the host/kernel enforced a **~1400** limit for IPv4 packets on the test path; the 1500 packet was never sent per DF requirements. **Not yet concluded** whether a remote network hop is 1400 or if it is solely the local virtual interface MTU. Check route/tunnel/PMTU cache before requesting MTU changes.

### Scenario B — Router reports Fragmentation Needed yet ICMP misses application

A 1500-byte DF=1 IPv4 packet traverses a tunnel with egress MTU 1400. The router logs emitting ICMP Type 3 Code 4 (MTU 1400); sender captures show no ICMP, and TCP keeps retransmitting large segments.

**Hypothesis:** ICMP PTB is filtered/lost on the return path, causing a PMTU black hole. **Verification test:** captures/logs at router/sender, related ICMP ACLs, return route, TCP MSS/PMTU cache. **Do not open all ICMP**; permit required ICMP types per approved policy.

### Scenario C — Windows 1472 bytes fails, 1372 bytes passes

On Windows:

~~~text
ping -4 -f -l 1472 -n 3 -> Packet needs fragmentation / no reply
ping -4 -f -l 1372 -n 3 -> 3/3 replies
ping -4 -f -l 1422 -n 3 -> error or PTB
~~~

**Interpretation:** the IPv4/DF ICMP path has a candidate threshold within the tested range, possibly tied to MTU 1400 if **a Fragmentation Needed message explicitly cites that MTU**. If only timeouts occur, still distinguish ICMP filtering/rate limiting/loss. Do not immediately set all NIC MTUs to 1400.

### Scenario D — macOS uses wrong flag from Linux

A technician enters `ping -M do -s 1472` on macOS; the tool reports invalid option. They conclude "the VPN is dropping ICMP".

**Answer:** that is **unsupported CLI syntax**, not a network result. Check `man ping`, use the IPv4 DF option for that exact macOS build (usually `-D`), bound `-c`, and verify the actual VPN route.

### Scenario E — IPv6 Packet Too Big is blocked

An IPv6 client sends 1500-byte packets across a 1280-MTU hop; the router creates ICMPv6 Packet Too Big, yet a security policy blocks it on the return path. TCP handshakes and small requests succeed, while large responses/streams time out.

**Conditional conclusion:** evidence supports **broken IPv6 PMTUD** if PTB is confirmed leaving the router without reaching the sender. **Do not use IPv4 DF as an equivalent test** since IPv6 routers do not fragment. Run proper IPv6 checks, fix ICMPv6 PTB policy, and verify packetization.

### Scenario F — TCP MSS clamping helps HTTP yet QUIC still fails

A tunnel device applies TCP MSS clamping matched to inner PMTU; HTTPS/TCP downloads work cleanly. HTTP/3/QUIC over UDP/443 still loses data when datagram sizes increase.

**Interpretation:** MSS clamping directly affects only TCP SYN/segment sizes, and **does not fix QUIC UDP datagrams**. Investigate QUIC PMTU/UDP path/NAT/firewalls and underlay MTU separately rather than declaring tunnel MTU fully healthy.

### Scenario G — Host pcap shows "8 KB TCP packet" despite NIC MTU 1500

The host uses GSO/TSO; `tcpdump` on the host before segmentation shows large payloads, while captures on a network device past the NIC show MTU-compliant IP packets.

**Conclusion:** caused by **offload/capture observation point**, not proof jumbo packets crossed a 1500-MTU link. Document capture point/offload; do not disable production offload just for convenience.

### Scenario H — Large DNSSEC response times out, small A query works

UDP DNS A queries return small replies cleanly, yet large DNSSEC/EDNS responses fail; captures show fragments filtered or responses missing. TCP fallback fails due to ACL/transport policy.

**Investigation direction:** UDP/EDNS size, TC flags, fragment loss, DNS-over-TCP, resolver logs. This could be an MTU/fragmentation or firewall issue, not proof the authoritative DNS lacks records.

### Scenario I — Small HTTP Range succeeds, large Range fails

On the same authorized read-only resource, a 206 response for a small range finishes; a large range hangs even though TLS/TCP connect fast. Proxy logs and TCP captures show the server retransmitting data packets in one direction; no PTB seen yet.

**Hypothesis:** could be a PMTU black hole, TCP loss/congestion, downstream flow control, or backend/proxy buffering. Inspect MSS, IP packet lengths, retransmission ACKs, request IDs, and return path; Range results **do not by themselves prove** packet sizes exceeded PMTU.

### Scenario J — Internal jumbo frames work, public VPN fails

An MTU 9000 LAN server transfers files cleanly to a same-VLAN server; across a VPN with 1500 WAN underlay plus overhead, large transfers hang or crawl.

**Investigation direction:** real routes, inner/outer MTU, tunnel overhead, PMTU messages, MSS/fragmentation, and VPN endpoint captures. Do not drop the whole LAN to 1500 or push 9000 onto WAN without verifying paths and requirements.

## 18. Self-assessment exercises and answers

### Exercise 1 — IPv4 Echo data for MTU 1500

To craft an IPv4 ICMP Echo Request with total IP length 1500, 20-byte IPv4 header, and 8-byte ICMP header, what payload size do you set?

**Answer:** **1472 bytes**, from 1500 − 20 − 8.

### Exercise 2 — IPv6 Echo data for MTU 1500

IPv6 base header 40, ICMPv6 header 8; what must Echo data be?

**Answer:** **1452 bytes**, from 1500 − 40 − 8, assuming no extension headers.

### Exercise 3 — Basic IPv4 TCP MSS at MTU 1400

Assume 20-byte IPv4 header and 20-byte TCP header.

**Answer:** **1360 bytes** per 1400 − 20 − 20. Actual segment sizes may depend on TCP options, PMTU, and stack behavior.

### Exercise 4 — Why not use Linux `ping -f` to set DF?

A technician copies Windows `ping -f -l 1472` to Linux.

**Answer:** on Linux iputils, `-f` is usually **flood ping**, not DF, and `-l` is not equivalent to payload size `-s`. Use `ping -4 -M do -s 1472 -c 3` if supported and authorized.

### Exercise 5 — How do local EMSGSIZE and remote PTB differ?

Linux prints `message too long, mtu=1400` immediately; did a 1500 packet necessarily leave the NIC and get blocked by a router?

**Answer:** **no**. The kernel may reject locally based on interface MTU or PMTU cache; check egress capture to see if the packet left the host.

### Exercise 6 — Is a large ping timeout alone enough to say PMTU is low?

100-byte ping succeeds, 1472-byte ping times out, no PTB received.

**Answer:** **not yet**. Could be PMTU black hole, ICMP size policy, rate limit, packet loss, asymmetric route, or capture/filter issue. Run controlled repeats, trace/PTB checks, and real TCP/UDP tests.

### Exercise 7 — Will an IPv6 router fragment to fit MTU 1280?

Sender emits a 1500-byte IPv6 packet, next router only has MTU 1280.

**Answer:** **no**. IPv6 routers do not fragment packets; they drop it and emit ICMPv6 Packet Too Big if appropriate. The source adjusts packetization or uses an IPv6 Fragment header when needed.

### Exercise 8 — Large DNS responses fail; should you raise UDP timeout?

Small DNS queries work, large DNSSEC responses lose fragments. Is the first fix raising client timeout from 2 to 20 seconds?

**Answer:** no. Check EDNS UDP payload size, TC/TCP fallback, IP fragmentation, PTB, and ACLs. Raising timeouts may simply prolong waiting without fixing packet drops.

### Exercise 9 — Large TLS certificate flight hangs; is the cert definitely invalid?

TCP and ClientHello succeed, server sends multiple TCP segments, then client TLS times out.

**Answer:** no. Could be PMTU, retransmissions, routing, server processing, or certificate verification. Read TCP/IP packet traces, MSS, PTB, and TLS certificate/verify logs before concluding.

### Exercise 10 — Does TCP MSS clamping fix UDP/QUIC?

Tunnel has MSS clamp 1360 making HTTPS/TCP work, yet QUIC UDP/443 still fails with large datagrams.

**Answer:** **no**. MSS is a TCP parameter; UDP/QUIC needs separate packetization/PMTU discovery. Check UDP paths, tunnel overhead, and QUIC logs.

### Exercise 11 — What is Echo data for IPv6 MTU 1280?

Without IPv6 extension headers, which ICMPv6 Echo data creates a 1280 packet?

**Answer:** **1232 bytes**, since 1280 − 40 − 8.

### Exercise 12 — What are `-s`/`-l` for IPv4 MTU 1492?

Need an exact 1492-byte IPv4 Echo Request on both Linux and Windows.

**Answer:** Echo data **1464 bytes**; Linux iputils `-s 1464` with `-M do`/`-4`; Windows `-l 1464` with `-f`/`-4`; bound probe counts on both.

### Exercise 13 — Does a host pcap larger than MTU prove fragmentation?

`tcpdump` on a Linux host shows an ~8 KB TCP "packet" despite interface MTU 1500. Are 8 KB IP packets definitely on the wire?

**Answer:** not yet. TSO/GSO/GRO/LRO can make host captures show large buffers; check a post-segmentation capture point, SYN MSS, and wire IP lengths.

### Exercise 14 — Why can 1472 Echo pass while HTTPS still fails?

A client's IPv4 DF ping 1472 passes, yet large HTTPS downloads still hang.

**Answer:** ICMP paths/policies can differ from TCP flows/directions; reverse path, TCP MSS, TLS record segmentation, proxies, load balancing, HTTP flow control, or app timeouts can all be involved. Trace the exact failing TCP connection.

## 19. PMTU measurement log and report template

~~~text
Incident / recorder:
UTC timestamp and incident window:
Client OS/version, ping tool/version:
Client IP, IPv4 or IPv6, real remote IP (post-DNS):
Application, TCP/UDP/QUIC/HTTP protocol version, URL/RPC:
Source/destination IP:port, route/VRF/VPN/namespace:
Real interface, interface MTU, underlay/overlay interfaces:
How encapsulation overhead was verified:
ICMPv4 or ICMPv6; DF or IPv6 send behavior:
Assumed IP header size, extensions/options if any:
Echo data size, expected total IP packet size:
Exact command used and packet count/duration/timeout:
Small/medium/large results, probe order, reply rate:
Local EMSGSIZE, ICMP Frag Needed, or ICMPv6 PTB:
ICMP error source, advertised MTU, embedded tuple:
PMTU cache/route state if observed:
Bidirectional TCP SYN MSS, actual data packets, retrans/ACK:
UDP datagram size/QUIC PMTU logs if relevant:
DNS/HTTP/TLS/gRPC status, deadline, response completeness:
Ingress/egress capture points, snaplen, offload, dropped packets:
Firewall/ACL ICMP/PTB counters across hops if authorized:
Hypotheses H1/H2, supporting/refuting evidence:
Low-impact distinguishing measurement, authorization:
Change (if approved), baseline, canary, rollback:
Post-change results and conclusion limits:
~~~

**Example of a verifiable conclusion:**

> During 02:10–02:14 UTC, Linux client A used an IPv4 path over VPN `tun0`. `ip route get` showed egress via the tunnel with MTU 1400. `ping -4 -M do -s 1372 -c 3` received full replies; `-s 1472` returned local error `message too long, mtu=1400` and egress captures showed no 1500-byte test packets on the wire. Data confirms a host/tunnel sending limit for the IPv4 DF test; it **does not yet prove** downstream hops have PMTU 1400 or that ICMP PTB is blocked. Next step is inspecting underlay/encapsulation configuration and comparing TCP MSS/packet sizes of the failing app, without raising MTU based on ping alone.

This style separates **observations** (local error, route/capture) from **inferences** (remote PMTU, tunnel config, firewall).

## 20. Checklist before adjusting MTU or MSS

- [ ] Recorded real destination IP post-DNS, **IPv4/IPv6** family, protocol, and source/route/VPN.
- [ ] Distinguished **interface MTU, PMTU, TCP MSS, ICMP data size, and UDP payload**.
- [ ] Calculated Echo data accurately: IPv4 `MTU−28`, IPv6 `MTU−48` when no options/extensions apply.
- [ ] Did not mechanically count Ethernet headers/VLAN tags as IP payload overhead.
- [ ] Determined encapsulation and underlay/inner MTUs without assuming arbitrary default overhead.
- [ ] Used proper OS flags: Linux iputils `-M do -s`, Windows `-f -l`, macOS/BSD per manual.
- [ ] Avoided Linux `ping -f` for DF testing since it can flood.
- [ ] Bounded probe counts and timeouts; avoided continuous size scans or heavy traffic.
- [ ] Recorded test size order, UTC timestamps, reply counts, and local/PTB error details.
- [ ] Distinguished local EMSGSIZE, ICMP PTB, and silent timeouts.
- [ ] For IPv6, remembered routers do not fragment and ICMPv6 Packet Too Big is required.
- [ ] Did not treat ping timeout as proof of lost PMTU, nor passing ping as healthy HTTPS/gRPC/QUIC.
- [ ] Checked TCP SYN MSS, real packet lengths, retransmissions, ACKs, routes, and NAT/ECMP if relevant.
- [ ] Accounted for GSO/TSO/GRO offload when host pcaps show packets exceeding MTU.
- [ ] Distinguished UDP/QUIC datagram sizing from TCP MSS clamping.
- [ ] When streaming apps hang, separated PMTU from read/idle timeouts, flow control, and backend issues.
- [ ] Verified ICMPv4 Frag Needed/ICMPv6 PTB policy by source/path rather than allowing all ICMP unconditionally.
- [ ] If MTU/MSS/firewall/tunnel changes are needed, secured baseline, owner, canary, impact monitoring, and rollback.
- [ ] Conclusions cite **tests, sizes, observation points, evidence, limitations, and next checks**.

**Lesson conclusion:** picking the right ping size is not merely finding the largest number that replies. You need to know **MTU is measured at the IP layer**, IPv4/IPv6 payload formulas, **flag differences across Linux, Windows, and macOS**, the roles of **IPv4 DF/Fragmentation Needed** and **IPv6 Packet Too Big**, and the impact of **TCP MSS, UDP datagrams, tunnel overhead, and capture offload**. A good test is bounded, reproducible, correlated with logs/captures, and draws conclusions strictly within what was measured—allowing you to isolate PMTU black holes or fragmentation issues without adjusting MTU, MSS clamping, or firewalls by guesswork.
