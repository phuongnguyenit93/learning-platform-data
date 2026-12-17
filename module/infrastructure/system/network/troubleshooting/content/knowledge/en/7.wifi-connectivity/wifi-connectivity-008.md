# Comparing Wired and Wi-Fi Connections Under Equal Conditions

## Learning Objectives

After this lesson, you can:

- Design a controlled comparison between **wired Ethernet** and **Wi-Fi** from the same device, to the same service, within a close time window.
- Identify conditions that must stay identical or have their differences explicitly documented: application, target, DNS, VLAN, route, IP family, VPN, proxy, authentication, background load, and measurement point.
- Collect link speed, RSSI, BSSID, band/channel, noise data when available, latency, packet loss, retransmissions, and DNS/TCP/TLS/HTTP timings.
- Distinguish **wireless access** faults from DHCP, DNS, routing, ACL, gateway, AP uplink, or remote application faults.
- Write bounded conclusions based on evidence and produce reproducible logs, avoiding changing channels, disabling security, or editing network configs by guesswork.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The module's core method moves from symptoms, impact scope, and measurements to isolating DNS, IP, routing, TCP, TLS, and HTTP. Comparing against a wired connection helps identify **which access path is associated with the fault**; it does not automatically prove weak Wi-Fi signal or a broken access point (AP).

## 1. Ask the Right Comparison Question Before Measuring

Start with a testable statement:

> "Same laptop, same account, same URL, close in time: access over Ethernet succeeds while over Wi-Fi it is slow or fails. What differs between the two paths?"

Simple diagram:

```text
                   +-- Ethernet NIC -- cable -- Switch ----+
Laptop / app       |                                       |-- Gateway -- DNS / service
                   +-- Wi-Fi NIC ~~~~ AP -- uplink --------+
```

On real networks, the two branches may differ in **VLAN, IP subnet, DNS resolver, gateway, NAT, ACL, VPN, proxy, or Internet path**. Therefore, the careful interpretation is:

- **Observation:** requests over Ethernet succeed; requests over Wi-Fi fail.
- **Preliminary conclusion:** the issue correlates with the access path or policies tied to Wi-Fi.
- **Cannot yet be concluded:** the root cause is RF signal; the AP is faulty; the server is definitely healthy.
- **Next step:** compare IP/DNS/route/policy and radio link telemetry to find differences capable of explaining the outcome.

**"Under equal conditions" is a goal of variable control**, not a claim that two physical paths are identical. Switching Ethernet to Wi-Fi inherently changes adapter and access path, often dragging along secondary conditions. Hold controllable variables steady and document everything that cannot stay constant.

### 1.1. Four Result Layers to Separate

| Layer to inspect | How might Ethernet and Wi-Fi differ? | Observed metrics |
| --- | --- | --- |
| **Link/access** | Cable, NIC, switch port vs. association, RSSI, AP, channel, and airtime | Link up/down, speed/duplex, signal, PHY rate, retries, channel utilization, roaming |
| **IP and policy** | DHCP, IP/subnet, gateway, VLAN/SSID, 802.1X, ACL, DNS, IPv4/IPv6 | Lease, routes, DNS servers, source IP, gateway reachability |
| **Transport and security** | RTT/loss, MTU, NAT, TCP retransmissions, QUIC, TLS interception, proxy/VPN | TCP connect, handshake, TLS verify, captures, gateway logs |
| **Application** | Actual endpoint, HTTP version, session, cache, API, backend | HTTP status, time to first byte, request ID, verbatim errors |

A Wi-Fi link showing "Connected" only confirms some level of attachment to the wireless network. It **does not prove** DHCP, DNS, routing, TCP, TLS, and HTTP are clear. Similarly, Ethernet showing 1 Gb/s is merely nominal link speed, not guaranteed API download speed.

## 2. Designing a Controlled Test

### 2.1. Use the Same Endpoint and Same Application

Prefer using the **same laptop**, same OS, same account, same tool version, and same URL and method (e.g., `GET https://api.example.com/health`). When switching connections, run tests close together in time to minimize noise from system load, deployments, DNS shifts, or server overload.

Conditions to keep steady:

1. Host, CPU/background load, OS version, application, and timeout flags.
2. FQDN, scheme, port, HTTP method/path, required headers, auth session, and matching HTTP/TLS version where possible.
3. An internal test target or server in the same region plus a real application target; record the actual connected IP on **every run**.
4. Request frequency and count, test duration, transfer direction, and payload size.
5. Laptop position near AP, orientation/shielding, and movement state; record relative distance and obstacles if any.
6. VPN, proxy, endpoint firewall, power-saving mode; if anything changes due to adapter or policy, note it explicitly.

If Ethernet sits in VLAN 10 while the SSID puts you in VLAN 20, you changed both **access path and network policy**. End-to-end experience can still be compared, yet isolating the radio layer requires additional telemetry across the AP/uplink and gateway.

### 2.2. Confirm Traffic Actually Uses the Intended Adapter

When Ethernet and Wi-Fi are both enabled, the OS may prefer one default route; a test supposedly "testing Wi-Fi" may still ride Ethernet. Never judge by the Wi-Fi icon on the taskbar.

On Linux, check:

```bash
date --iso-8601=seconds
ip -br addr
ip route
ip route get 203.0.113.20
```

On Windows PowerShell:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

`ip route get` shows the kernel's chosen path and source IP to the **specified IP**; `Test-NetConnection` reports TCP connection testing, yet you must still verify which interface and source IP were actually chosen. If DNS returns multiple IPs or IPv6, record the destination IP used in each run.

In authorized test environments, you can briefly isolate one adapter from the path or use tools supporting interface/source binding, verifying via routes/captures. **Never disable an adapter carrying a remote management session or operate disruptively on production** if you risk losing access. Binding a source IP also does not ensure DNS/proxy/routes all follow; always verify where traffic exits.

### 2.3. Use an A–B–A Sequence to Catch Time-Based Effects

A single wired run followed by a single Wi-Fi run is easily skewed by load fluctuations. Recommended sequence:

```text
A1 = Ethernet, time T1 -> record full results
B1 = Wi-Fi,    time T2 -> record full results
A2 = Ethernet, time T3 -> record full results
B2 = Wi-Fi,    time T4 -> record full results if needed
```

If Ethernet A1 and A2 both succeed while B1/B2 consistently fail, you have stronger evidence implicating the Wi-Fi access path. Even then, you must distinguish RF, SSID/VLAN, DHCP, DNS, firewall, or AP backhaul. If A1 passes yet A2 also fails, the problem may be time- or server-related rather than Wi-Fi alone.

Run enough samples to catch intermittent faults without generating heavy load. Against an overloaded service, test a lightweight read endpoint and document request limits. When load-testing rules exist, honor permitted rates.

## 3. Collecting Link Telemetry on Each Side

### 3.1. Ethernet: Link Speed and Error Counters

**Linux**, replacing `enp2s0` with the actual interface:

```bash
ip -br link show dev enp2s0
sudo ethtool enp2s0
ip -s link show dev enp2s0
```

Record operational speed, duplex, auto-negotiation, link detected, and RX/TX error/drop counters over time. If needed, `ethtool -S enp2s0` provides driver/NIC stats where supported. `1000Mb/s Full` is nominal PHY speed; if throughput tests reach only 100 Mb/s, also check application, CPU, disk, and destination-path limits.

**Windows**:

```powershell
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetAdapterStatistics -Name "Ethernet"
```

Adapter names depend on the machine. If the cable shows carrier loss, rising CRC/FCS errors, or unexpected speed downgrade, inspect **both the NIC and switch port**. Never treat wired Ethernet as a "clean baseline" if the cable or switch port itself is failing.

### 3.2. Wi-Fi: Association, BSSID, Band, RSSI, and Bitrate

On Linux using NetworkManager or wireless tools:

```bash
date --iso-8601=seconds
nmcli device status
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list
iw dev
iw dev wlan0 link
```

Commands are illustrative; substitute the real wireless interface for `wlan0` and verify installed tools/drivers. `iw dev wlan0 link` usually shows SSID, BSSID, frequency, signal dBm, and TX/RX bitrates if exposed by the driver. `nmcli ... wifi list` lists scanned APs; **do not confuse the entire scan list with the connected AP**. Use the "connected" info to log the active BSSID.

On Windows:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed -AutoSize
netsh wlan show interfaces
Get-NetIPConfiguration
```

`netsh wlan show interfaces` typically reports SSID, BSSID, Radio type, Channel, Signal, and receive/transmit speeds in Mbps depending on adapter/driver. Windows `Signal` percentage is a relative display; do not convert it linearly to dBm. When exact RSSI/SNR values are needed, pull them from the driver, AP, or managed WLAN controller.

**Fields to record on every Wi-Fi test:**

| Field | Meaning during investigation |
| --- | --- |
| **SSID / security / 802.1X state** | Whether on the intended network and authenticated; whether captive portal applies. |
| **BSSID and AP** | Specific serving radio/AP, enabling controller correlation and roaming tracking. |
| **Band / channel / channel width** | Identifies 2.4 / 5 / 6 GHz, width, and potential interference/overlap. |
| **RSSI (dBm)** | Received signal strength; values closer to 0 are stronger (e.g., -50 dBm is stronger than -75 dBm). |
| **SNR (dB), noise, channel utilization** | Signal quality relative to noise and airtime occupancy if reported by hardware. |
| **TX/RX PHY rate, MCS, spatial streams** | Instantaneous modulation/link rate, varying with conditions; **not** application speed. |
| **Retries, packet errors, roam/disconnect events** | Indicators of RF quality, access collisions, or AP handoffs needing time correlation. |

Never enforce one rigid RSSI threshold across all devices. At the same RSSI, link quality can differ due to noise, channel utilization, 802.11 standard, antennas, spatial streams, placement, channel, and AP/client capabilities. Good RSSI **does not guarantee** free airtime or a healthy AP uplink.

### 3.3. Do Not Mix Up "Link Rate" and "Throughput"

Suppose Wi-Fi reports `Transmit rate: 866 Mbps` and Ethernet reports `LinkSpeed: 1 Gbps`. You cannot conclude Ethernet is faster in exact proportion 1000/866. Wi-Fi shares the radio medium with overhead, contention, changing MCS, and retries; full-duplex Ethernet also has overhead and can bottleneck at intermediate hops. Measure **actual controlled throughput to the same server**.

Likewise, an Internet speed test depends on CDN, ISP, routing, and test server; it cannot isolate Wi-Fi radio quality on its own. Include both a LAN measurement to a controlled `iperf3` server and a test against the target application service.

## 4. Test Workflow from LAN to HTTP

### Step 1 — Log Timestamps and IP Config Before Each Run

Both Ethernet and Wi-Fi need separate records: IPv4/IPv6, subnet, gateway, DNS servers, routes, proxy, VPN, and SSID/BSSID (for Wi-Fi). Record ISO 8601 timestamps with timezone, e.g., `2026-12-08T10:15:30+07:00`, noting whether the client clock is synchronized.

On Linux:

```bash
date --iso-8601=seconds
ip -br addr
ip route
ip -6 route
resolvectl status
```

`resolvectl` exists only if the environment uses `systemd-resolved`. Otherwise, use the equivalent resolver tool and document the actual DNS used by the app. With split DNS, the global DNS list is not necessarily the resolver applied to every domain/interface.

On Windows:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Do not assume IP, DNS, or gateway must match between the two NICs. If they differ, treat that as a **confounding observed variable** that must be documented to understand the cause.

### Step 2 — Separate DNS from Destination IP Reachability

Capture the domain name and A/AAAA records per pass:

```bash
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
```

On Windows:

```powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
```

Note that `dig` queries DNS directly while `getent` follows other hostname resolution sources like hosts/NSS. Compare resolver, records, timing, and the **actual IP connected by the application**. If Ethernet and Wi-Fi DNS return different IPs, comparing HTTP times may compare two different backends/CDNs.

To isolate a specific target IP when connecting directly (no proxy), `curl --resolve` can preserve hostname and TLS SNI while pinning the IP. That test **deliberately bypasses DNS address selection for the test request**, so never cite it as proof DNS works properly on that adapter.

### Step 3 — Measure to the Default Gateway or Nearest LAN Hop

From the adapter under test after verifying routes, ping the **actual gateway of that exact adapter**; never assume both networks share a gateway.

```bash
ping -c 20 -W 1 192.0.2.1
```

Windows:

```powershell
ping -n 20 192.0.2.1
```

`192.0.2.1` is an example IP—substitute the active gateway. Record sent/received counts, min/avg/max RTT, jitter, timestamps, and test conditions. If ICMP is blocked or rate-limited, lost ping replies **do not prove** packet loss for TCP/HTTP.

A Wi-Fi test to the gateway measures **the path from client across radio/AP plus the path to the gateway**, rather than isolating radio completely; the gateway may be distant or control-plane loaded. You can also ping the AP management IP if architecture allows, though APs may rate-limit ICMP and management ICMP does not fully represent data-plane forwarding.

### Step 4 — Measure TCP/TLS/HTTP to the Same Endpoint

On each pass, run the identical command with the **same URL**, timeouts, and HTTP version if comparing TCP/TLS directly. For example, on Linux/macOS with `curl` write-out support:

```bash
date --iso-8601=seconds
curl --http1.1 -sS --connect-timeout 5 --max-time 15 -o /dev/null \
  -w 'ip=%{remote_ip} local=%{local_ip} http=%{http_code} dns_s=%{time_namelookup} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.com/health
```

The example pins HTTP/1.1 over HTTPS to compare the same TCP/TLS branch. If the real app uses **HTTP/3 over QUIC/UDP**, test that protocol separately; TCP/HTTP1.1 results do not fully describe HTTP/3. If the client uses a proxy, keep proxy settings identical and documented on both runs; when `curl` goes through a proxy, `remote_ip` may be the proxy IP. Avoid putting tokens, cookies, and sensitive headers into outputs/tickets.

Interpreting timings:

- `time_namelookup`: cumulative time to finish name resolution if performed; affected by cache/proxy.
- `time_connect`: time from start until TCP connect finishes; not pure RTT.
- `time_appconnect`: cumulative time until TLS handshake completes where applicable, **not isolated TLS duration**.
- `time_starttransfer`: time to first response byte, encompassing all earlier steps.
- `time_total`: total request duration; not server processing time alone.
- `http_code=000` on connection failure is **not** a server-sent HTTP status.

Also record **exit code**, verbatim error, URL/method, attempt count, source/destination IPs, and request ID if returned. Receiving HTTP 503 means an HTTP response arrived—fundamentally different from a TCP connect timeout.

### Step 5 — Compare Throughput to the Same Internal Server When Authorized

If a **dedicated iperf3 test server** exists and load generation is permitted, use the same IP/port, TCP stream count, duration, and direction, selecting the intended source adapter each time and verifying the route:

```bash
# Client -> server direction, max 10 seconds in controlled practice
iperf3 -c 192.0.2.100 -t 10 -P 1

# Server -> client direction, as a separate test
iperf3 -c 192.0.2.100 -t 10 -P 1 -R
```

`192.0.2.100` is an example IP. Never run `iperf3` across WAN or an already overloaded system; TCP saturation tests can impact other users. Test on a monitored LAN in an approved window, logging speed, TCP retransmissions, direction, and AP/switch utilization. `iperf3` figures cannot be applied directly as Internet or HTTP throughput if target paths differ.

To separate radio from AP uplink, collect metrics **at the AP/controller and uplink switchport**—such as airtime/channel utilization, retry %, association events, uplink errors/drops, and VLAN/policy; one end-to-end `iperf3` run alone cannot identify which device is the bottleneck.

## 5. Interpreting Common Comparison Pairs

| Controlled observation | Priority hypothesis | What else to collect? |
| --- | --- | --- |
| Ethernet good; Wi-Fi loses association or drops immediately. | WLAN auth, signal, roaming, AP/driver/802.1X. | BSSID, RSSI, association/deauth events with reason codes, AP/controller logs. |
| Wi-Fi joins SSID yet lacks IP/gateway; Ethernet gets IP normally. | DHCP, VLAN/SSID mapping, relay, 802.1X authorization, policy. | DHCP Discover/Offer/Request/Ack if applicable; lease, VLAN, AP/SSID policy, and switch uplink. |
| Wi-Fi has IP and gateway yet only DNS fails. | Different resolver, split DNS, ACL to DNS, captive portal, per-SSID policy. | Actual DNS servers, query/rcode, resolver logs, target DNS IP, and path to resolver. |
| Wi-Fi RTT/loss rises on hop to gateway alongside high retries/airtime; Ethernet clean. | RF, contention/interference, roaming, AP, or Wi-Fi uplink. | Per-AP/channel RF metrics, client retries, uplink switch counters, multi-spot/time comparisons. |
| Wi-Fi to gateway fine yet TCP/443 times out; Ethernet connects. | Different route, NAT/ACL, proxy/VPN, DNS→IP, MTU, or post-gateway path. | FQDN/remote IP, 5-tuple, routes, firewall/LB logs, and two-sided captures. |
| Both paths fail DNS/TCP/HTTP simultaneously to the same target IP. | Shared component such as backend, upstream, Internet, shared DNS. | Compare across multiple clients/networks, gateway/upstream state, server logs. |
| Ethernet drops to 100 Mb/s / FCS errors; Wi-Fi good. | Wired cable/NIC/switchport issue. | Speed/duplex/autoneg on both ends, counter deltas, link transition logs. |
| HTTP 502/503 occurs only on Wi-Fi after TCP/TLS complete. | Source-based gateway/ACL/upstream or routing/backend. | Request ID, Host/SNI, remote IP, upstream logs, per-subnet/SSID policy. |
| Wi-Fi slow at peak hours with good RSSI yet high channel utilization/retries. | Airtime contention, client density, co-channel interference, radio config. | Controller time series, channel width, AP load, location, and retry rate. |
| Wi-Fi good while stationary yet drops when moving. | Roaming/802.11r/k/v, BSSID change, auth rekey, coverage. | BSSID timeline, reassociation, authentication events, outage duration. |

RF evidence is strong only when **time-aligned correlation** links symptoms to radio data while ruling out VLAN/DNS/route/uplink. A single low RSSI number is insufficient. If multiple clients on one AP have issues while other APs on the same SSID are fine, prioritize comparing that AP, its channel, and its uplink, while still checking for differing policies/controllers.

## 6. Analysis Example: Ethernet Stable, Wi-Fi Times Out

### 6.1. Hypothetical Context

A user reports at `2026-12-08T10:15:00+07:00` that `https://api.example.com/health` works normally over Ethernet yet often fails on Wi-Fi. The same laptop is used with one Ethernet port and one Wi-Fi adapter. Both paths are tested sequentially, verifying the route to the selected IP on each pass.

Addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and the name `api.example.com` are **documentation data**. In practice, use real IPs/hostnames on authorized systems.

### 6.2. Control Dataset

| Metric | A1 Ethernet 10:15 | B1 Wi-Fi 10:17 | A2 Ethernet 10:20 |
| --- | --- | --- | --- |
| Adapter/source IP | `enp2s0` / `192.0.2.25` | `wlan0` / `198.51.100.25` | `enp2s0` / `192.0.2.25` |
| FQDN/remote IP | `api.example.com` / `203.0.113.20` | Same FQDN/IP | Same FQDN/IP |
| Default gateway | `192.0.2.1` | `198.51.100.1` | `192.0.2.1` |
| DNS resolver | Resolver-A | Resolver-B | Resolver-A |
| Link | 1 Gb/s Full | SSID Office, BSSID radio-1, RSSI -72 dBm | 1 Gb/s Full |
| Gateway ping | 0/20 lost | 3/20 lost | 0/20 lost |
| HTTP GET, 5 runs | 5/5 HTTP 200 | 3/5 TCP timeout; 2/5 HTTP 200 | 5/5 HTTP 200 |
| Wi-Fi controller | N/A | Retries elevated in test window | N/A |

**Interpretation:** Wi-Fi experience was worse than Ethernet during the measurement window. Evidence points toward inspecting radio/AP or uplink due to gateway ping loss and elevated retries, yet the two paths used **different gateways, subnets, and DNS resolvers**. It is not yet proven the fault is RF. Correlate BSSID, channel utilization, AP logs, and uplink switchport stats, verify whether gateway loss aligns with TCP errors, and inspect policy/routing differences between the two subnets.

**Next test:** hold the laptop in the same spot, repeat Wi-Fi tests on the same BSSID and to a controlled LAN server; capture simultaneous retries/channel utilization and AP/switch uplink errors. You may test near the AP after establishing baseline, though **that introduces a new changed variable (position/signal)**; never merge it with initial A/B runs as if conditions were identical.

### 6.3. Separating Three Outwardly Similar Cases

**Case 1 — Weak Wi-Fi near or far from AP:** packet loss climbs as the client moves away, RSSI shifts noticeably, retries rise simultaneously, and performance improves near the AP under controlled testing. The RF hypothesis is supported; still inspect the AP uplink before confirming.

**Case 2 — Wi-Fi assigned wrong DNS:** Wi-Fi has good RSSI, gateway ping and IP-based TCP connect work, yet DNS queries return `SERVFAIL` or unsuitable addresses; Ethernet uses a different resolver. Focus on DHCP/DNS/per-SSID policy rather than changing antennas.

**Case 3 — Failing AP uplink:** multiple clients on the same AP have stable Wi-Fi association, yet the AP's uplink switchport logs link flaps or FCS errors at the exact time; clients on other APs are fine. Check cable, switch port, PoE, VLAN/trunk, or AP hardware. Client RSSI can still look good, so never ignore the wire behind the AP.

## 7. Confounding Factors and How to Handle Them

| Factor | Why does it skew comparison? | How to control or document |
| --- | --- | --- |
| **Both Ethernet and Wi-Fi active together** | OS may route all requests through the preferred interface. | Check routes, source IP, captures; switch adapters only under control when permitted. |
| **Different subnet/VLAN/gateway** | Leads to different routes, policies, QoS, and NAT. | Log each config; conclude only by network branch, not directly RF. |
| **DNS/cache/IPv6** | Two runs may pick different destination IPs or IP families. | Log A/AAAA, remote IP, resolver, run index; pin IP in specialized tests if needed. |
| **VPN/proxy/captive portal** | One adapter may be forced through a tunnel or separate HTTP proxy. | Log proxy/VPN/SSID policies; verify with the real app, keeping consistent. |
| **802.1X/WPA/roaming** | SSID connected yet IP unauthorized or switching APs. | Collect auth/association/rekey logs and BSSID timeline. |
| **MAC randomization** | Wi-Fi MAC differs from hardware and Ethernet MACs. | Log active MAC, correlate DHCP/controller; do not infer identity from MAC. |
| **2.4/5/6 GHz bands and channels** | Differ in coverage, interference, device support, and speed. | Log channel/band/width/BSSID; change one setting at a time if needed. |
| **Wi-Fi airtime and other clients** | Load/interference fluctuates even while the client sits still. | Log channel utilization, client count, and retries in the measurement window. |
| **Power saving/driver** | Adapter alters behavior on battery, sleep, or firmware. | Log power mode/driver; avoid changing multiple settings at once. |
| **AP uplink/PoE/switch** | AP port can congest or drop link despite clean RF. | Collect switchport errors/drops/PoE events and AP logs. |
| **TCP retries, connection reuse, and HTTP/3** | Two runs may use different protocols or pooled connections. | Fix HTTP version/method/timeout; log QUIC/TCP and request IDs. |
| **Server load/deployments mid-test** | A/B may differ due to time, backend, or cache. | Interleave A–B–A, use the same target, correlate server logs. |

## 8. Sample Ethernet vs. Wi-Fi Measurement Report

The YAML template below is a **hypothetical example** for on-call responders to record measurements and conclusion bounds; it is not live system telemetry.

```yaml
incident_id: NET-20261208-047
topic: "Comparing Ethernet and Wi-Fi to internal API"
symptom: "Intermittent timeouts on Wi-Fi; Ethernet stable"
impact: "One laptop; other clients not yet verified"
client:
  asset: "laptop-lab-07"
  app: "curl HTTP/1.1 GET /health"
  vpn: "none"
  proxy: "none during test"
destination:
  fqdn: "api.example.com"
  remote_ip: "203.0.113.20"
  transport: "TCP"
  port: 443
test_design:
  sequence: ["ethernet-A1", "wifi-B1", "ethernet-A2"]
  control: "same laptop, URL, method, tool, and timeout"
  changes: "adapter and access path; subnet/gateway/resolver differ per network"
  max_requests_per_round: 5
samples:
  - id: "ethernet-A1"
    timestamp: "2026-12-08T10:15:00+07:00"
    interface: "enp2s0"
    local_ip: "192.0.2.25"
    gateway: "192.0.2.1"
    dns: "Resolver-A"
    link: "1000 Mb/s Full"
    gateway_loss: "0/20"
    app_result: "5/5 HTTP 200"
  - id: "wifi-B1"
    timestamp: "2026-12-08T10:17:00+07:00"
    interface: "wlan0"
    local_ip: "198.51.100.25"
    gateway: "198.51.100.1"
    dns: "Resolver-B"
    ssid: "Office"
    bssid: "recorded separately in controller log"
    rssi_dbm: -72
    gateway_loss: "3/20"
    app_result: "2/5 HTTP 200, 3/5 TCP timeout"
  - id: "ethernet-A2"
    timestamp: "2026-12-08T10:20:00+07:00"
    interface: "enp2s0"
    local_ip: "192.0.2.25"
    gateway: "192.0.2.1"
    dns: "Resolver-A"
    gateway_loss: "0/20"
    app_result: "5/5 HTTP 200"
observations:
  - "Wi-Fi had gateway loss and elevated retries in the same window"
  - "The two networks use different VLAN/gateway/DNS; RF is not yet fully isolated"
hypothesis: "Fault relates to Wi-Fi/AP branch or separate policy/path"
missing_evidence:
  - "Missing channel utilization and AP uplink capture"
  - "Not yet compared with another Wi-Fi client on the same BSSID"
changes_made: "no AP, DNS, or firewall changes"
next_test: >-
  Collect per-BSSID retries/channel utilization, switch uplink logs, and
  path to gateway; repeat from same spot with a control client.
owner: "WLAN team with LAN and application teams"
```

In real incidents, include **request IDs, command transcripts, exit codes, capture locations, timezone-aware timestamps, and both good/bad runs**. When Wi-Fi uses personal identities, retain minimal authorized fields; never post PSKs, tokens, cookies, or user data in broad tickets.

## 9. Common Mistakes

**"Wi-Fi is slow, Ethernet is fast, so signal must be weak."** Insufficient. You must compare SSID/VLAN, DHCP, DNS, routes, VPN/proxy, AP uplink, load, and RF metrics in the same window.

**Running an Internet speed test only once.** Results are skewed by CDN/ISP/target and timing; add controlled gateway/LAN tests and real application checks.

**Switching adapters without checking routes.** Having two active cards can send a Wi-Fi test out over Ethernet. Record actual interface/source IP and target destination.

**Treating Signal percentage as speed.** Windows Signal or RSSI does not equal throughput; MCS, channel utilization, interference, and retransmissions govern real results.

**Seeing ping loss and declaring the link dead.** ICMP can be rate-limited, or the gateway control plane busy. Check TCP/applications and AP/switch stats rather than ping alone.

**Changing multiple settings at once.** Altering channel, channel width, DNS, power mode, and DHCP policy together makes it impossible to tell which factor improved things. Test one hypothesis at a time with baseline and rollback.

**Testing only while stationary.** Faults may stem from roaming, dropped auth, BSSID changes, or coverage gaps. Record location, time, AP handoffs, and rekey events when faults happen while moving.

## 10. Applied Exercises

### Exercise A — Two Networks on Different Subnets

**Prompt:** A laptop on Ethernet in VLAN 10 uses gateway X, and on Wi-Fi in VLAN 20 uses gateway Y; Ethernet calls the API cleanly while Wi-Fi hits TCP timeouts. The responder concludes "the radio is faulty."

**Task:** What is the accurate current conclusion? Name at least five pieces of missing data to add.

**Guided answer:** There is correlation with the **Wi-Fi branch or differing policy/path**. Collect source IP/subnet, gateway, routes, DNS resolver and actual API IP, per-VLAN ACL/NAT policies, BSSID/RSSI/airtime, firewall logs, and AP uplink captures. Verify exact TCP/443 behavior before blaming the radio.

### Exercise B — Good RSSI Yet Low Throughput

**Prompt:** RSSI is -48 dBm and PHY rate shows high, yet Wi-Fi achieves only 25 Mb/s to a LAN server while Ethernet gets 700 Mb/s. The controller reports high channel utilization and heavy retries during the test.

**Guided answer:** Good RSSI does not guarantee idle airtime. Prioritize investigating contention/interference, client count, channel, channel width, and AP uplink; compare using the same server, direction, and time window. Do not declare the AP broken or swap antennas from throughput disparity alone.

### Exercise C — HTTP Error on Both Ethernet and Wi-Fi

**Prompt:** In an A–B–A test, both paths resolve the same IP, complete TCP/TLS, and receive HTTP 503, while proxy logs record upstream unhealthy.

**Guided answer:** Data supports a shared gateway/upstream/application branch rather than a separate RF fault. Hand off request IDs, HTTP status, timestamps, and health logs to the proxy/backend team; keep monitoring impact by source rather than changing Wi-Fi channels to fix HTTP 503.

### Exercise D — Fails Only When Changing Rooms

**Prompt:** In meeting room A, Wi-Fi is stable; walking down the hallway to room B, the app disconnects for 3–5 seconds, whereas desk Ethernet is always stable.

**Guided answer:** Measure BSSID/roam history, RSSI/SNR/PHY rate by position, 802.1X reauthentication, controller/client logs, and target AP health. Test stationary controls in A and B, then walk a controlled route. Do not jump immediately to "missing AP," as roaming/auth or VLAN changes can also cause this.

### Exercise E — Laptop with Two Active Interfaces

**Prompt:** The tester sees the Wi-Fi icon lit, runs `curl` successfully, and logs "Wi-Fi is fine." Yet the routing table shows the default route prefers Ethernet.

**Guided answer:** The test does not prove traffic traversed Wi-Fi. Verify source IP/interface via routes/captures; repeat after ensuring the tested connection actually flows over wireless. Document the verification method carefully and avoid dropping remote admin connections.

## Key Takeaways

**Comparing Ethernet and Wi-Fi is an isolation test, not a standalone radio-quality measurement.** For reliable conclusions, use the same laptop and application, interleave runs closely in time, confirm which adapter traffic actually traversed, record DNS/IP/routes/policy/BSSID, and collect TCP/TLS/HTTP timings alongside radio metrics. Only when multi-layer evidence converges on RF, AP, or uplink should you choose the corresponding remediation; if the two branches differ in VLAN or gateway, account for those differences before changing configurations.
