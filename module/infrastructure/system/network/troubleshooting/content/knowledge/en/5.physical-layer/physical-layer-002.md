# Correlating Link Status with Actual Data Transmission Capability

A workstation shows **Connected**, the switch port has a green LED, and the NIC reports **1 Gbps**, yet the user still cannot reach the server. This scenario is frequently misdiagnosed hastily as "the network is fine because link is up" or "the cable is bad because the application timed out." Both lack evidence: physical link status only indicates that **certain lower-layer connection conditions are met**; the ability to forward frames, obtain an IP address, route packets, and reach services depends on many additional conditions.

This lesson belongs to the **Physical Layer** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to correlate link signals, port counters, and Wi-Fi status with actual measured network traffic, thereby defining symptoms, scope, and hypotheses before inspecting DNS, IP, routing, TCP, TLS, or HTTP as appropriate. The methodology prioritizes **observation, measurement, comparing both ends of the link, and analyzing logs/packets**, avoiding configuration changes by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **administratively up**, **carrier/link up**, **permitted to forward frames**, and **successful end-to-end application connectivity**.
2. Correctly interpret speed/duplex, auto-negotiation, CRC/FCS, drops, retries, link flaps, and Wi-Fi indicators.
3. Use Linux, Windows, and switch/access point telemetry to test hypotheses without assuming a link LED proves path quality.
4. Design controlled comparison tests: same device on a different port, same port with a different device, same destination over a different path, and before/after snapshots.
5. Isolate faults across cabling, connectors, transceivers, ports, Wi-Fi, VLAN/NAC, ARP/NDP, MTU, or services, stating the limits of evidence for each test.

## 2. What Does "Link Up" Actually Confirm?

### 2.1. Four Status Levels Not to Conflate

| Level | Question to Verify | Example Indicator | What It Does Not Prove |
|---|---|---|---|
| **Administrative** | Is the interface enabled in configuration? | Linux `UP` flag; switch port `no shutdown` | That the device detects a signal from the far end |
| **Link (operational/carrier)** | Do the device/driver detect a link-layer connection? | Linux `LOWER_UP`, `ethtool: Link detected: yes`; switch reports `up` | That frames reach the right VLAN, are error-free, or IP works |
| **Link data transmission** | Are frames sent and received properly on the intended path? | RX/TX incrementing, ARP/NDP replies received, error counters reasonable | That internetwork routes exist or TCP/443 or the app responds |
| **End-to-end** | Is the target service working from the exact source host? | TCP handshake, valid TLS, HTTP returns expected content | Does not guarantee all other users or paths also work |

**Administrative UP** means the interface is enabled in configuration. **LOWER_UP/carrier** usually indicates the driver sees a link signal. In Ethernet, both ends can negotiate speed/duplex and maintain carrier even while the switch blocks forwarding via STP, restricts port access, places the port in the wrong VLAN, or encounters frame errors. On Wi-Fi, associating with an SSID/BSSID does not prove the path to the gateway or Internet works.

Every inference should explicitly state its boundaries: **"Port up at 1 Gbps"** temporarily rules out *complete loss of physical signal at the time of measurement*, but does not rule out link flaps, per-frame errors, wrong network segmentation, or higher-layer faults.

### 2.2. Role of OSI/TCP-IP in Reasoning

Cable/radio faults belong to **OSI Layer 1**; Ethernet framing, MAC, VLAN, ARP/NDP neighbor discovery, and bridging behavior are mostly examined at **Layer 2**, while IP/gateway belong to **Layer 3**. In the TCP/IP model, the Network Access layer combines local link functions. **DHCP** is an application-layer protocol supporting IP configuration, even though its symptoms often surface right upon plugging in a cable or joining Wi-Fi.

Troubleshooting does not have to proceed strictly layer by layer through all seven layers. If **the adapter has no carrier**, inspect the cable/port/connectors first. If **HTTP returns 502**, the request already reached an HTTP component: investigate the proxy/upstream; re-plugging a cable without evidence only destroys traces of the real fault.

### 2.3. Data Flow Over Ethernet

```text
Application → TCP/UDP → IP → Ethernet frame
                                |
                          Client NIC
                           |  (cable/PHY)
                           v
                   Access switch port
                           |
                    VLAN / bridge / STP
                           |
                     gateway / route
                           |
                      target host
```

The NIC can report link up once both transceivers synchronize signals. Yet for an IP packet to reach the target host, the frame must still traverse the correct VLAN, switch policies, internetwork hops, and the return path. Sometimes **two separate links** are involved: client → access switch is healthy, whereas access switch → distribution switch is failing; the client's link LED says nothing about that uplink.

## 3. Minimum Evidence Before Taking Action

Record the following details, even when an incident lasts only a few seconds:

| Category | What to Collect | Example |
|---|---|---|
| Scope & timing | Affected users, start time, continuous or intermittent | 3 hosts in same meeting room; 09:10–09:20, 15-second outages each |
| Connection path | Host/adapter, switch/AP port, VLAN/SSID, wired or Wi-Fi | PC-07, `Ethernet0` → SW-A `Gi1/0/7`, VLAN 20 |
| Link status | Admin, operational, speed/duplex, up/down timestamps | `LOWER_UP` but link flapped at 09:13 |
| Counters | RX/TX, CRC/FCS, input/output errors, drops, retries over window | `CRC` increased 0 → 57 in 5 minutes |
| IP configuration | IP, subnet, gateway, DNS, IPv4/IPv6, routes | `10.10.20.25/24`; gateway `10.10.20.1` |
| Service evidence | Gateway ping, ARP/NDP, TCP on target port, HTTP, logs | Intermittent gateway ping, TCP SYN retransmissions |
| Control/baseline | Does another host/port/VLAN/path still work? | Host on same VLAN on port `Gi1/0/8` works |

Synchronize **timestamps and time zones** across clients, switches, and servers. **Cumulative** counters track totals since the last reset/reboot; a large number alone does not prove errors are currently happening. At least **two time-separated samples** are needed to see whether errors are growing during symptoms.

**Operational safety principle:** Prioritize observation and read-only commands first. Unplugging cables, bouncing ports, forcing speed/duplex, changing VLANs, clearing counters, or disabling NAC all alter the system and can cause outages or erase evidence; perform them only under appropriate authorization and change control.

## 4. Checking Link and Counters on Linux

The commands below assume interface `enp3s0`; replace it with the actual interface you are authorized to inspect.

### 4.1. Admin State, Operstate, Carrier, IP, and Route

```bash
ip -br link show
ip -br addr show
ip -details link show dev enp3s0
cat /sys/class/net/enp3s0/operstate
cat /sys/class/net/enp3s0/carrier
ip route get 10.10.20.1
```

- `ip -br link` prints short names and states. An interface with `UP` but **without `LOWER_UP`** may be administratively enabled without carrier; exact interpretation depends on interface type/driver.
- `operstate` can be `up`, `down`, `dormant`, `unknown`, and other states. Virtual interfaces, bridges, bonds, tun/tap, or Wi-Fi report differently from physical Ethernet.
- `carrier` on many physical NICs is `1` when carrier is present and `0` when absent; certain interface types or permissions may not support reading it.
- `ip route get` shows which route, source IP, and interface Linux **intends** to select to reach a destination; it does not prove frames actually get across.

Do not assume adapter name `eth0` out of habit when the host uses `enp3s0`, a bond, or a VLAN interface. For bonds/teams, inspect **each member** and forwarding state, not just the logical interface on top.

### 4.2. Speed, Duplex, Auto-Negotiation, and Counters

```bash
# Requires ethtool installed on the system
ethtool enp3s0

# General netdevice statistics
ip -s link show dev enp3s0

# NIC/driver-specific counters; names vary by vendor
ethtool -S enp3s0
```

Sample mocked `ethtool` output:

```text
Settings for enp3s0:
    Supported link modes: 100baseT/Full 1000baseT/Full
    Advertised auto-negotiation: Yes
    Speed: 1000Mb/s
    Duplex: Full
    Auto-negotiation: on
    Link detected: yes
```

This is a snapshot **at the moment the command ran**. It does not guarantee frames are error-free. Some NICs or virtual interfaces may report `Speed: Unknown`, omit duplex, or not support `ethtool`; do not jump to hardware failure.

Common counters:

| Counter / Indicator | Possible Meaning | Interpretation Notes |
|---|---|---|
| `rx_packets`, `tx_packets` | Received/transmitted packet counts as defined by the driver | Incrementing does not prove the target application received them |
| `rx_errors`, `tx_errors` | Receive/transmit-related errors | Inspect granular counters and NIC documentation |
| `rx_crc_errors`, `fcs_errors` | Received frames failed CRC/FCS check, if reported by hardware | Suspect cable/connector, optics, noise, port, NIC; compare both ends |
| `rx_dropped`, `tx_dropped` | Dropped in driver/stack/queue or elsewhere | **Do not assume** physical cabling fault; meaning depends on driver |
| `collisions`, `late_collisions` | Ethernet collisions, typically tied to half-duplex/duplex mismatch when meaningful | Usually unexpected on modern switched full-duplex Ethernet |
| `carrier_changes` or `link up/down` logs | Number of times carrier state changed | Multiple transitions during failure window are a key lead |
| `rx_missed_errors`, `rx_no_buffer_count` | NIC/driver could not keep up with traffic or ran out of buffers, implementation-dependent | Could be load/driver/CPU; do not immediately blame cabling |

**Counter names and definitions in `ethtool -S` vary across drivers.** Read the actual names and vendor descriptions, and compare against the opposite switch port. Some FCS errors are discarded by hardware before reaching Linux, so `ip -s link` counters may not reflect every error on the wire.

### 4.3. Measuring Counter Growth Properly

Mocked example running `ethtool -S enp3s0` twice, 5 minutes apart during the failure window:

| Counter | 09:10 | 09:15 | Delta |
|---|---:|---:|---:|
| `rx_packets` | 1,200,000 | 1,275,000 | +75,000 |
| `rx_crc_errors` | 0 | 63 | **+63** |
| `rx_dropped` | 250 | 250 | 0 |
| `carrier_changes` | 2 | 5 | **+3** |

Here, **CRC errors increase simultaneously with three carrier transitions**, consistent with an unstable physical link hypothesis. However, this does not yet pinpoint **cable, connector, transceiver, switch port, or NIC**. Compare switch-side counters, logs over the same window, and run controlled comparison tests.

To quantify errors, use deltas for the same counter over the same interval. **Do not assume** all counters share the same denominator or that `CRC / rx_packets` equals "application data loss rate"; many corrupted frames are dropped before being counted in `rx_packets`.

### 4.4. Checking ARP/NDP and Interface Traffic

```bash
ip neigh show dev enp3s0

# Check Layer 3 gateway status; note ICMP may be filtered
ping -n -c 4 -W 2 10.10.20.1

# Observe traffic only on an authorized interface
sudo tcpdump -ni enp3s0 'arp or icmp or icmp6'
```

For IPv4 on the same subnet, the host can send an **ARP Request** to resolve the gateway's MAC and receive an **ARP Reply**. If captures show repeated ARP Requests without Replies, check VLAN, forwarding, Layer 2 ACLs, gateway status, and switch port; **you cannot pinpoint the exact hop dropping frames from a source-host capture alone**.

For IPv6, neighbor discovery uses **ICMPv6 Neighbor Solicitation/Advertisement**, not ARP. A Layer 3 interface can have a valid IP while neighbor state remains `INCOMPLETE`/`FAILED`. An isolated `STALE` state does not mean broken: it may simply be a neighbor not recently re-verified.

**Important:** `tcpdump` typically does not see frames with bad FCS because the NIC drops them before passing them to the OS stack. Thus **a packet capture with no corrupted frames does not prove the wire is error-free**; check physical counters on the NIC and switch.

## 5. Equivalent Checks on Windows

Run read-only PowerShell commands on the affected host:

```powershell
Get-NetAdapter | Format-Table Name, InterfaceDescription, Status, LinkSpeed
Get-NetAdapterStatistics -Name "Ethernet"
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetNeighbor -InterfaceAlias "Ethernet"
Get-NetRoute -InterfaceAlias "Ethernet"
```

`Status = Up` with `LinkSpeed = 1 Gbps` indicates Windows/driver detects the link at measurement time; it **does not confirm** the switch port is forwarding into the right VLAN or that TCP can connect.

`Get-NetAdapterStatistics` exposes driver-provided statistics fields. The count, naming, and granularity of error statistics vary by Windows/driver version; detailed physical metrics may only exist in NIC vendor utilities or on the switch. Never compare Linux and Windows counter names directly and assume identical semantics.

To cross-check IP configuration and path reachability:

```powershell
ipconfig /all
Test-Connection -ComputerName 10.10.20.1 -Count 4
Test-NetConnection -ComputerName 10.20.8.15 -Port 443 -InformationLevel Detailed
```

- `Test-Connection` tests ICMP Echo, subject to ICMP filtering policies.
- `Test-NetConnection` checks TCP to the exact **address/port**; if `TcpTestSucceeded = True`, the TCP handshake succeeded with the responding endpoint, without proving TLS/HTTP works.
- Seeing an APIPA address like `169.254.x.x` on a DHCP-configured host is a clue that IP assignment did not complete, but is **insufficient** to blame a bad cable. The DHCP server, relay, VLAN, or NAC may be the cause.

For time-correlated events, inspect Windows Event Viewer alongside adapter/switch logs. Avoid disabling/re-enabling the adapter right after spotting a warning: doing so can clear transient error states and erase diagnostic baselines.

## 6. If It Is Wi-Fi: "Connected" Differs from Stable Data Transmission

For Wi-Fi, association/connection to an AP is **not** equivalent to clean frame transmission or gateway reachability. The displayed rate is the **PHY/link rate**, which fluctuates with signal, MCS, spatial streams, channel width, and RF conditions; application throughput is usually significantly lower and variable.

### 6.1. Observation Tools

**Linux** (when appropriate tools are installed):

```bash
iw dev
iw dev wlan0 link
ip -s link show dev wlan0
ip neigh show dev wlan0
```

**Windows:**

```powershell
netsh wlan show interfaces
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration
```

Note the **SSID, current BSSID/AP, frequency/channel, signal (RSSI/signal), TX/RX rates, retries, and roaming/disassociation events** if provided by the platform. A "good" RSSI does not guarantee absence of interference, congestion, or AP uplink issues.

### 6.2. Wi-Fi Reasoning Guide

| Phenomenon | Hypotheses Worth Checking | Useful Control / Comparison |
|---|---|---|
| Association succeeds but no DHCP IP | VLAN/SSID mapping, NAC, DHCP relay/server, AP uplink | Another host on the same SSID/AP; DHCP capture |
| Good signal but low throughput | Channel congestion, airtime usage, retries, AP limits, server load | Measure on the same AP and a different AP at the same time |
| Frequent roaming, rising packet loss | Overlapping coverage, RF, band steering, power-save/driver, roaming policy | Roaming logs, BSSID over time, packet loss while moving |
| Multiple hosts on one AP lose network while AP still broadcasts SSID | AP uplink, switch port, PoE, controller, or upstream routing | AP/switch logs; wired host sharing the same uplink |
| Only one host fails | Driver, antenna, supplicant config, 802.1X certificate, specific adapter | Same host on another SSID; another host on the same AP |

**Do not treat strong signal as proof of good application performance**; with Wi-Fi, simultaneously inspect retransmissions/airtime and the path from the AP to the wired network. When 802.1X connection errors occur, distinguish **association, authentication, and authorization**: a device can associate over RF without yet being authorized to forward data into the target network.

## 7. Inspecting Switch Ports, Transceivers, and Uplinks

When you have switch administrative access, compare **both ends** instead of looking solely at the client. Command names depend on the switch vendor/OS; the examples below use **common Cisco IOS-style syntax**, not universal syntax across all devices:

```text
show interfaces GigabitEthernet1/0/7
show interfaces GigabitEthernet1/0/7 status
show interfaces GigabitEthernet1/0/7 counters errors
show interfaces GigabitEthernet1/0/7 switchport
show logging
```

Inspect in order:

1. **Admin/oper state:** `administratively down`, `down`, `up`; `up/down` transitions near the incident window.
2. **Speed/duplex and auto-negotiation:** Did both ends settle on the same valid mode? On auto-negotiation-capable Ethernet, forcing one side while leaving the other on auto can cause issues depending on standard and hardware. For 1000BASE-T, check hardware auto-negotiation requirements. Never force speed/duplex without understanding the design and impact.
3. **Physical errors:** CRC/FCS, alignment, symbol errors, input errors, link flaps; compare with the peer side. Optical links may require inspecting optical diagnostics (Tx/Rx power, alarms) if supported by the transceiver.
4. **Forwarding and Layer 2 policies:** Access/trunk VLAN, native VLAN/tagging, STP forwarding/blocking, LACP, port-security, 802.1X/NAC, err-disable, storm-control, or port isolation.
5. **Uplink and downstream:** The client port is up, yet the switch uplink or trunk has errors; the AP broadcasts normally, yet its uplink/PoE is abnormal.

Cable diagnostic tools like **TDR** on switches or dedicated cable testers can assist with copper faults, but some measurements disrupt the link or yield ambiguous results on active ports. Follow vendor guidelines and appropriate maintenance windows.

### 7.1. Link at 100 Mbps Instead of 1 Gbps: What Can Be Concluded?

Suppose a link expected at 1 Gbps only negotiates 100 Mbps. This is an **indication of link-rate degradation/change**; it may relate to pair quality, cable or connector, port, NIC, speed configuration, or hardware capabilities. Yet it could also mean **the original design only supports 100 Mbps** (older device, adapter, or switch).

Before replacing cables, verify: specifications of both ends, port history, cable length/category, connector condition, auto-negotiation, and results of swapping one element against a control (if authorized). You cannot conclude "one wire pair is broken" solely from seeing `100 Mbps`.

### 7.2. Link Flap: Intermittent Link Up and Down Over Time

An interface may appear `up` at the exact moment you run a command while the incident occurred during brief `down/up` transitions earlier. To verify:

- Compare user-reported failure times against **link state changes** in NIC event logs and switch syslog.
- Observe **carrier changes/link transitions** counters before and after the failure window.
- Check whether **both ends of the link** saw carrier loss or only one end.
- Inspect power supply, PoE, SFP/optical diagnostics, cable movement, drivers, or power-saving features.

If switch logs report simultaneous link flaps across multiple ports, suspicion shifts toward the **switch, power supply, or uplink**, rather than all individual PC cables failing at once.

## 8. Confirming Data Exchange at Each Hop

### 8.1. Testing Near-to-Far and Comparing the Right Targets

For a host on `10.10.20.0/24`, gateway `10.10.20.1`, server `10.20.8.15`:

```text
[Client 10.10.20.25]
        |
  Ethernet/Wi-Fi link
        |
[Switch / AP / VLAN 20] ----> [Gateway 10.10.20.1]
                                        |
                                [Router / Firewall]
                                        |
                                 [Server 10.20.8.15:443]
```

A valuable sequence of tests:

| Question | Test | If Successful | If Failed |
|---|---|---|---|
| Carrier / association present? | NIC/switch/AP status | Move to frame observation | Check cable, PHY, RF, transceiver, port, access permissions |
| Valid IP/source network? | `ip addr` / `ipconfig /all` | Check route/neighbor | Check DHCP/VLAN/NAC/static IP; do not blame physical layer yet |
| Gateway MAC resolved in same subnet? | ARP/NDP, packet capture | Layer 2 dialogue with neighbor works | Check subnet, VLAN, switch, NAC, gateway; compare both ends |
| Gateway replies to ICMP? | Ping gateway | Round-trip ICMP works at test time | ICMP may be blocked; continue with ARP/route/port checks |
| Service reachable at right IP/port? | TCP connect / `curl` | Checked beyond the link layer | Check DNS, route, ACL, TCP, TLS, HTTP |
| Quality under real load? | Counters, RTT, loss, controlled throughput | Establish baseline and compare over time | Separate buffer/congestion drops from physical errors |

Some switch ports permit **EAPOL (802.1X)** frames before authorizing a device; link is up, yet normal IP traffic is restricted. Observing EAPOL frames is key evidence when NAC is suspected, though only capture traffic within your authorized scope.

### 8.2. ARP/NDP as the Bridge Between "Link Up" and "Frames Exchanged"

**Linux:**

```bash
ip neigh show
# Gateway must belong to the same subnet as the selected interface
ping -c 2 10.10.20.1
sudo tcpdump -ni enp3s0 'arp or icmp6'
```

**Windows:**

```powershell
arp -a
Get-NetNeighbor
```

When two devices share a VLAN/subnet:

- **ARP Request** leaves the client but the gateway never sees it: frames may be stopped by switch/VLAN/port/policy or sent out the wrong interface.
- Gateway sees the ARP Request and sends an ARP Reply, yet the client never receives it: inspect return path, switch egress, filters, NIC, or capture placement.
- ARP Reply reaches the client and a valid neighbor entry appears: Layer 2 interaction was sufficient for ARP at that moment; does not prove application IP/TCP works.

Do not confuse ARP for the **next hop** with ARP for a server IP in a **different subnet**. When the server is on another network, the client normally ARPs for the **gateway's** MAC, not the server's MAC directly.

### 8.3. TCP, TLS, and HTTP Are Closer to User Experience

When link and neighbor look normal yet the service fails, continue testing at the needed layer:

```bash
# Linux with curl available
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

```powershell
# Windows PowerShell
Test-NetConnection -ComputerName app.internal.test -Port 443
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

- **DNS** returns wrong IP or fails: check resolver, search suffix, hosts file, VPN/split DNS.
- **TCP SYN gets no response**: check routing, firewall, NAT, return route, or whether the endpoint port is listening.
- **TCP succeeds, TLS fails**: check SNI, certificate, CA, system clock, cipher/protocol.
- **HTTP 401/403/502/503/504**: received a response from an HTTP component; inspect authentication, policy, proxy, upstream, and application logs.

Concluding "the cable is good" does not automatically follow from a single HTTP 200, yet stable HTTP over the same failure window makes *complete link loss during that window* less plausible. Avoid generalizing results from a single URL/source host to the entire network.

## 9. Separating Physical Packet Loss, Overload Drops, and Application Errors

A "10% packet loss" statistic fails to specify **which packets** and **where it was measured**. There are at least four distinct sources:

| Location | Symptoms | Inspection Direction |
|---|---|---|
| **Media/PHY errors** | CRC/FCS, symbol/alignment errors, link flaps | Cable/connector/optics/noise/port/NIC; counters at both ends |
| **Host/NIC drops** | RX no-buffer, queue drops, CPU overload, driver issues | Host counters, CPU/IRQ/buffers, driver, and load |
| **Switch/router drops** | Output discards, queue overflow, congestion, policer | Queues/counters, utilization, QoS, uplink |
| **Missing ICMP Echo Reply** | `ping` timeouts or high loss | ICMP rate limiting/filtering, routing, host, actual loss: needs control test |

Some switches increment **output discards** when egress queues fill up even though cabling and FCS are completely clean. Conversely, rising CRC/FCS shows corrupted frames on the link without telling how many application TCP bytes were lost due to retransmissions. Never let a single metric substitute for inspecting the entire data path.

### 9.1. Using Controlled Throughput Tests for Verification

In authorized test environments, `iperf3` measures performance between **two endpoints**. It helps compare connectivity across a network segment, though measured throughput also depends on CPU, TCP window, routing, buffers, and both hosts' settings.

**Test receiver (authorized to open TCP port 5201):**

```bash
iperf3 -s
```

**Test sender:**

```bash
# Single TCP stream, 10-second test
iperf3 -c 10.10.20.50 -t 10 -P 1

# Reverse direction while keeping the same host pair to observe differences
iperf3 -c 10.10.20.50 -t 10 -P 1 -R
```

Run only when both hosts are within test scope and test traffic **will not impact other services**. Throughput tests can generate heavy load; use a lab segment or approved maintenance window. If running an `iperf3` server or generating load is not permitted, rely on counters and existing application traffic.

If one direction is slower than the other, compare RX/TX counters at both ends, queue drops, QoS, duplex, client/server processing capacity, and asymmetric paths. A 1 Gbps link speed does not mean a single TCP stream will always hit 1 Gbps; nor should `iperf3` results be labeled exact "physical bandwidth."

### 9.2. Why Can Large Frames Fail When Small Frames Succeed?

MTU/PMTU can be affected by VLAN tagging, tunnels, VPNs, or hop limits. A path may ping small packets cleanly yet stall on large payloads if Path MTU Discovery is obstructed. However, that case **does not necessarily indicate a faulty cable**.

Collect PMTU, MSS, ICMP "Fragmentation Needed" (IPv4) or "Packet Too Big" (IPv6), retransmissions, and tunnel logs before proposing MTU changes. For standard Ethernet, common IP MTU is 1500 bytes, though do not assume this for every network or tunnel.

## 10. Case Study A: Link Up Without IP Data

**Simulated context:** Host `PC-07` plugs into switch `SW-A Gi1/0/7`. Windows reports `Status Up, 1 Gbps`, yet the employee cannot open internal web apps. The host IP is `169.254.21.8` instead of the expected `10.10.20.x/24`.

**Step 1 — Verifiable Description**

```text
Source: PC-07 / Ethernet / SW-A Gi1/0/7
Symptom: Failed to get IPv4 via DHCP, assigned APIPA address 169.254.21.8
Time: 09:10 GMT+7, lasting roughly 10 minutes
Control: PC-08 on SW-A Gi1/0/8, expected same VLAN, obtains valid IP
```

**Step 2 — Verify Link and IP from Client**

```powershell
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration -InterfaceAlias "Ethernet"
Get-NetAdapterStatistics -Name "Ethernet"
```

Abbreviated sample output:

```text
Name      Status   LinkSpeed
Ethernet  Up       1 Gbps

IPv4 Address: 169.254.21.8
IPv4 Default Gateway: (none)
```

**Observation:** The driver reports the link up, and the host lacks a DHCP-assigned IPv4 configuration. **Insufficient** to infer either a damaged physical cable or a failed DHCP server.

**Step 3 — Compare Settings and Forwarding on the Switch**

Per switch logs provided by the administrator: `Gi1/0/7` is in VLAN 30 whereas the host needs VLAN 20; `Gi1/0/8` is in VLAN 20. After confirming the network diagram and expected DHCP/VLAN design, **this is plausible evidence** that the host is placed in the wrong segment.

Do not change VLANs solely by guessing from `169.254.x.x`: a similar state can arise from DHCP relay, NAC blocking, or an exhausted lease pool. Only after confirming misconfiguration does the administrator move the port to the right VLAN under change control.

**Step 4 — Verify After Change**

After the approved change, the host receives `10.10.20.25/24` and gateway `10.10.20.1`. Verify gateway ARP, routing, TCP/443, and actual application HTTP responses. If TLS/HTTP still fails, continue investigating upper layers; **do not close the incident simply because IP was obtained**.

**Lesson:** Link up and 1 Gbps were both true, yet **forwarding into the wrong VLAN** prevented the host from communicating with the intended service.

## 11. Case Study B: Link Up, Rising CRC, and Intermittent Connectivity

**Simulated context:** Linux host `PC-12` shows `enp3s0` with `Link detected: yes`, `Speed: 1000Mb/s`, `Duplex: Full`. Users observe slow file transfers; checking again 5 minutes later shows RX CRC rising and syslog recording several link down/up events.

**Step 1 — Measure and Synchronize Both Ends**

```bash
ethtool enp3s0
ethtool -S enp3s0
ip -s link show dev enp3s0
```

At the same time, the switch administrator captures `show interfaces ...`, input/FCS errors, speed/duplex, and link transitions. All values are saved with timestamps; avoid clearing counters before capturing a baseline.

**Step 2 — Separate Hypotheses**

| Hypothesis | Supporting Evidence | Distinguishing Test |
|---|---|---|
| Unstable cable/connector | CRC/link flaps rise when cable moves | Physical inspection, replace with verified cable during approved window |
| Faulty NIC or switch port | CRC/flaps stay with one element after cable swap | Swap port/device in lab, monitor counters |
| Transceiver/optical path issue | Optics report abnormal Rx power or alarms | Check optical diagnostics, connectors, remote end |
| Uplink congestion | Output queue drops rise, no CRC on access link | Check traffic/QoS/uplink and application traffic |
| Slow application/server | Link/counters clean; high HTTP time to first byte | Application logs, server-side TCP RTT/retransmissions |

**Step 3 — Controlled Comparison Test**

If an **approved** cable replacement is performed, record the change timestamp and continue measuring errors over comparable traffic. If CRC stops increasing and symptoms do not recur across multiple load intervals, the conclusion "the old cable or connector may be the cause" is strongly supported. Check history as well: if both the cable **and the port were changed simultaneously**, you cannot determine which element was responsible.

**Step 4 — Validate at the Service Layer**

Use appropriate HTTP/TCP tests, checking completion times and retransmissions rather than counters alone. Rising CRC while applications still succeed must still be addressed depending on severity, while distinguishing **data transmission symptoms** from **link quality risks**.

**Lesson:** Single-point link status is only a state snapshot; intermittent faults require **counter series over time** and correlation across both ends of the link.

## 12. Case Study C: Wi-Fi Shows Connected Yet Video Meetings Stutter

**Simulated context:** A laptop remains associated to the corporate SSID with valid IP and gateway, yet during meetings the user experiences choppy video and broken audio.

**Collect:** Current BSSID/AP, RSSI signal, channel utilization, retry rate, roaming events, packet-loss timestamps in the real-time session, AP logs, and switch uplink metrics. Compare against another laptop on the same AP and with the same laptop on a wired connection (if permitted).

If only Wi-Fi is slow while wired is stable, focus on RF/AP. If both Wi-Fi and wired devices behind the same switch are unstable, prioritize the uplink, gateway, QoS, or shared destination. If only one laptop fails across every AP, suspect its adapter/driver/supplicant or CPU overload.

**Do not use RSSI alone to assert call quality:** latency, jitter, packet loss/retry rates over time, and real-time application metrics reflect actual impact. Changing Wi-Fi channels, boosting AP transmit power, or altering band steering without data can disrupt an entire area.

## 13. Reading Logs and Packet Captures Without Drawing Wrong Conclusions

**Controlled capture example on Linux:**

```bash
# Record ARP, ICMP, and TCP/443 to the exact server on the relevant interface
sudo tcpdump -ni enp3s0 \
  'arp or icmp or (host 10.20.8.15 and tcp port 443)'
```

Align evidence sources on a shared timeline:

```text
09:10:03  Client NIC: carrier UP, Speed 1 Gbps
09:10:04  Client: ARP who-has 10.10.20.1?
09:10:05  Switch: Port Gi1/0/7 forwarding, VLAN 20
09:10:05  Gateway: no ARP Request seen from PC-07
09:10:06  Client: ARP who-has 10.10.20.1? (retry)
09:10:07  Switch: RX CRC +12 in measurement interval
```

In this illustrative example, client and gateway captures reveal a **discrepancy between sender and receiver**, while the switch reports rising CRC. You can suspect the access path, yet you must still determine which direction fails, which port owns the counter, whether VLAN/ACL blocks frames, and whether the capture ran on the right interface.

**Key pitfalls:**

- Host packet captures generally show only packets **passed by the NIC to the OS**; frames with FCS errors may already have been dropped.
- NIC offloads (checksum/segmentation/receive aggregation) can make packet captures look different from wire traffic; do not blame checksum errors without checking offloads and capture point.
- Missing ARP Requests in a capture may mean **a neighbor cache entry already exists** or the host uses IPv6; do not hastily conclude there is no traffic.
- A counter of 0 may simply mean the driver **does not expose** that metric; inspect the opposite switch port.
- Outgoing SYN packets without SYN-ACK at the source host **do not prove** the first device after the host dropped them; both the forward and return paths must be verified.

If wire-level errors are suspected, prioritize physical counters, cable/optical testers, switch logs, or specialized capture hardware capable of capturing errored frames (if available). Never capture sensitive payloads beyond authorized scope.

## 14. Quick Symptom-to-Cause Reference Table

| Verified Symptom | Priority Area to Inspect | Next Evidence |
|---|---|---|
| Admin UP but no carrier, peer switch down | Media/NIC/switch port, optics/cable | Connectors, power, module, port, state-change logs |
| Carrier UP, speed lower than expected | Hardware on both ends, auto-negotiation, cable | Capabilities, speed/duplex, wire-pair status, baseline |
| CRC/FCS increasing over time on one port | Frame quality on the adjacent link | Peer counters, optical/cable tester, control port |
| RX drops rising while CRC stays stable | Buffers/driver/CPU/QoS | Queues, CPU, NIC rings, switch discards |
| Link up, no DHCP address | VLAN/802.1X/NAC, DHCP/relay | Port VLAN, auth state, DHCP Discover/Offer, server logs |
| ARP Request leaves host but gateway never sees it | Layer 2 path, VLAN, filter, capture placement | Switch/uplink SPAN/capture, MAC learning, policy |
| Gateway ARP succeeds, TCP/443 times out | Route/firewall/NAT/TCP or destination | `ip route get`, SYN/SYN-ACK capture, firewall logs |
| TCP/443 succeeds, HTTP 503 | Proxy/backend/application | Request ID, upstream health, server logs |
| Wi-Fi associated but high retries, poor throughput | RF contention/interference, AP capacity | BSSID/channel, retries/airtime, wired comparison |
| Simultaneous link flaps on multiple ports | Switch, power/PoE, shared uplink/device | Switch/syslog timeline, power supply, uplink counters |

This table is a **guide for choosing the first test**, not a rigid "one symptom guarantees one cause" rule.

## 15. Practice Exercises with Answers

**Exercise 1.** A Windows host shows `Status Up, LinkSpeed 1 Gbps`, fails to obtain an IP, and has `169.254.31.5`. Should you replace the cable immediately?

*Hint:* Not yet. Check DHCP, VLAN, port authorization/NAC, IP configuration, server/relay logs, and compare against another host/port; verify carrier and counters at both ends. Only replace hardware when supported by matching symptoms or an authorized comparison test.

**Exercise 2.** `ethtool -S` shows `rx_crc_errors` at 5000. Can you say the link is currently failing?

*Hint:* Not from a cumulative total alone. Take before/after snapshots during the failure window, check switch-side counters, and check link-flap timestamps. If 5000 accumulated over months and is not increasing, it is not evidence of an active fault.

**Exercise 3.** The access switch shows the PC's port forwarding in the correct VLAN; pinging the gateway times out, yet gateway ARP replies properly. Can you conclude a Layer 2 fault?

*Hint:* Not yet. Successful ARP is evidence of Layer 2 exchange with the gateway. ICMP Echo may be filtered; check routing, ACLs, TCP to the actual service, gateway policy, and logs. ICMP-only failure does not mean the data plane is completely broken.

**Exercise 4.** A laptop has strong Wi-Fi signal, stable association, and high `retry` counts during peak hours. What is a reasonable inspection path?

*Hint:* Channel congestion/interference, airtime utilization, BSSID/AP, band, load, roaming, and AP uplink; compare with another host on the same AP and with wired Ethernet, measuring actual jitter/loss. Do not automatically raise transmit power or switch channels immediately.

**Exercise 5.** A port is currently `Up`, yet logs show three `Down/Up` events coinciding with dropped calls. What should you collect before intervening?

*Hint:* Timestamps from both ends, carrier changes, CRC/FCS, speed/duplex, switch/NIC logs, optics/PoE if applicable, and a control port comparison. Formulate hypotheses covering cable/connector/port/NIC/power and verify each factor under control.

**Exercise 6.** TCP handshake and TLS succeed, HTTP returns `504 Gateway Timeout`; NIC and switch show zero link errors. Should you swap the cable to fix it?

*Hint:* There is no basis for that in the given data. Check the proxy/gateway and upstream backend, timeouts, upstream DNS, TCP between proxy and server, request ID, and application logs. HTTP 504 originates at a hop already processing HTTP; client cable state has far less diagnostic value than logs at the timing-out hop.

## 16. Checklist for Completing a Link Diagnosis

- [ ] Identify source/destination, affected users, timestamps, Ethernet/Wi-Fi type, and port/SSID/BSSID.
- [ ] Distinguish **admin**, **carrier/association**, **forwarding**, and **end-to-end** states.
- [ ] Record speed/duplex/auto-negotiation or corresponding Wi-Fi metrics and their limitations.
- [ ] Collect counters at **at least two timestamps**; watch CRC/FCS, drops, carrier changes, and retries.
- [ ] Compare **both ends of the link** and uplinks, plus VLAN/STP/LACP/NAC state when authorized.
- [ ] Verify IP, gateway, ARP/NDP, and routes on the correct interface.
- [ ] When needed, test TCP/UDP, TLS, and HTTP to the **actual service** rather than relying on link LEDs or ping.
- [ ] Compare controls across ports, hosts, paths, timestamps, and load; change one variable at a time per procedure.
- [ ] Document capture points, timestamps, log sources, and the limits of each measurement.
- [ ] Write an **evidence-based** conclusion stating unknowns and post-fix verification tests.

**Key takeaway:** "Link up" is only **one piece of evidence**. Sound troubleshooting connects three questions: *did the link form*, *do frames/packets actually reach the next hop*, and *does the user's service complete*? Correlating status, counters, and traffic over time locates the failing hop before making any configuration changes.
