# Distinguishing Wireless Network Limits from the Internet Path

A user reports: "Wi-Fi has full bars, yet web pages load very slowly." That statement does not tell you whether the **radio link from device to access point (AP)** is weak, the **internal network behind the AP** has an issue, or the **path from the internal network out to the Internet** is congested. Conversely, when multiple users report slow network access, you cannot immediately conclude the Internet Service Provider (ISP) is down: the machines might share one overloaded AP or an interfered radio channel.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is knowing where to place measurements to separate radio-layer limits from uplink and Internet access faults before diving into DNS, IP, routing, TCP, TLS, or HTTP. Rather than changing Wi-Fi channels, rebooting routers, or swapping DNS by guesswork, learners collect verifiable evidence.

## 1. First Know Which Segments Packets Traverse

An HTTPS session over Wi-Fi in an enterprise or home network typically follows this chain:

~~~mermaid
flowchart LR
    C["Client device\nWi-Fi client"] -->|"802.11: radio wave"| AP["AP / transmitter"]
    AP -->|"Ethernet or tunnel"| SW["Switch / LAN"]
    SW --> GW["Gateway / firewall / NAT"]
    GW --> ISP["Modem / ISP / WAN"]
    ISP --> WEB["Internet server / CDN"]
~~~

This diagram shows **functional segments**, not necessarily six separate physical boxes. A home Wi-Fi router may combine AP, switch, gateway, NAT, and modem; an enterprise setup may forward traffic through WLAN controllers, tunnels, firewalls, or proxies. Always map out the actual path of the environment under investigation.

| Link segment | Involved components | Possible symptoms | Useful observations |
| --- | --- | --- | --- |
| **Device ↔ AP over radio** | RSSI, SNR, interference, channel, PHY rate, roaming, airtime contention | Local packet loss, variable latency, speed dropping by location or time | RSSI/SNR, retry rate, channel utilization, BSSID, test to a LAN host |
| **AP ↔ LAN** | Ethernet port, PoE, VLAN, trunk, controller/tunnel, switch | One AP or SSID fails despite strong signal | Switchport status, counters, VLAN, AP/controller logs, LAN test |
| **LAN ↔ gateway** | IP, DHCP, default route, ACL, firewall, VLAN | Wi-Fi connects yet cannot reach gateway or other subnets | IP/mask/gateway, DHCP lease, ARP/ND, route table, ACL logs |
| **Gateway ↔ Internet** | NAT, WAN, ISP, external routing, DNS, proxy | LAN works fine yet cannot reach external services | Test from wired host, gateway/WAN status, NAT logs, traceroute, HTTP |
| **Internet service** | Target DNS, CDN, TLS, HTTP, application | Only one domain, API, or region is slow | DNS answer, TCP connect, TLS, HTTP status/timing, service-side logs |

**Key point:** successfully connecting to an SSID only proves the device passed some Wi-Fi steps; it does not guarantee receiving the right IP, having a default route, resolving DNS, or reaching the Internet. On the flip side, failing to reach the Internet does not by itself prove the radio signal is poor.

## 2. Four States That Should Not All Be Called "Wi-Fi Broken"

### 2.1. Cannot Find SSID or Cannot Associate with AP

The client does not see the SSID, fails to associate, or is rejected before data connectivity exists. Check whether the SSID is broadcast in that zone, whether the client supports the corresponding band/channel and security mode, whether the AP stopped transmitting or switched channels due to DFS, and what AP association logs report.

An invisible SSID is **not enough** to conclude the AP lost power: the SSID might be hidden, broadcast only on another band, or on a channel unsupported by the client. For 6 GHz networks, verify client/SSID Wi-Fi and security support per deployment design.

### 2.2. Sees AP Yet Authentication or Security Fails

A machine can receive beacons and start connecting yet fail during WPA/802.1X/EAP or key handshakes—for instance, wrong PSK password, untrusted EAP certificate, rejected account, or unreachable RADIUS from the AP. This is a **WLAN join/authentication** failure, not evidence about ISP bandwidth.

In enterprise networks, correlate **timestamp, SSID, BSSID, authorized client MAC/ID, association/EAP error codes, and RADIUS logs**. Never ask users to send passwords or export secret keys/tokens into reports.

### 2.3. Associated with Wi-Fi Yet Lacks Valid IP/Gateway

Applications may report "Connected, no Internet" even though the radio works. Check DHCP, IP, subnet mask/prefix, default gateway, DNS servers, and VLAN/SSID mapping. For example, a self-assigned `169.254.x.x` address in an IPv4 environment usually signals failure to get IPv4 config via DHCP, though confirm whether link-local is intentionally used. **DHCP is typically a LAN service**, and can fail due to VLAN, DHCP relay, or DHCP server rather than RF.

### 2.4. Has IP and Gateway Yet Internet Is Slow or Unreachable

Only now is there a basis to compare the **local path** and the **Internet path**. High latency to a public destination may stem from uplink, ISP, or target server; it can also start with radio errors forcing repeated packet retransmissions. Take at least one measurement on each side of the boundary rather than testing just one website.

## 3. True Limits of Wi-Fi Radio

Wi-Fi is a shared, **half-duplex** medium on a typical radio channel: multiple stations contend for airtime, and each frame may need retransmission if no timely ACK arrives. Consequently, the OS-displayed "link" speed does not equal application download speed, and "full bars" do not measure the quality of every data frame.

### 3.1. Reading Signal, Noise, and Channel Usability

| Metric | Meaning | Limits when drawing conclusions |
| --- | --- | --- |
| **RSSI** (usually shown in dBm) | Signal level received by client from AP or vice versa | Strong does not ensure low noise, low retries, or good Internet |
| **Noise floor** (dBm) | Estimated background noise measured by the device | Chipset/driver dependent; many devices do not report reliably |
| **SNR** (dB) | Signal margin over noise; higher is usually favorable | Does not fully reflect co-channel clients contending for airtime |
| **PHY/link rate** (Mb/s) | Modulation/coding link rate at measurement instant | Not TCP/HTTP throughput; overhead, contention, and retransmissions apply |
| **Retries / retransmissions** | 802.11 frames resent at MAC layer without ACK | Increases can stem from attenuation, interference, hidden nodes, or contention; needs more metrics |
| **Channel utilization / airtime** | Channel busyness; APs sometimes include external traffic | Different vendors use different formulas and sampling periods |
| **BSSID / channel / band** | Which AP radio and channel the client is using | One SSID can span many APs/bands; SSID alone does not pinpoint attachment |
| **MCS, NSS, channel width** | Modulation/coding, spatial streams, channel width | High values do not ensure real throughput under interference or limited client support |

Some operational guides cite rules of thumb like RSSI around **−67 dBm** for stability-sensitive apps, or below **−75 dBm** as a cue to review coverage. These are only **reference guidelines**, not absolute rules: apps, bands, devices, noise, link direction, and vendor measurements vary. A **less negative** dBm value (e.g., −55 dBm) represents a stronger signal than −75 dBm.

Do not infer exact SNR from RSSI alone without a reliable noise reading. When a client stands close to the AP yet retries and channel utilization rise together, boosting transmit power rarely resolves a channel-contention bottleneck.

### 3.2. Distinguishing Bands, Channels, and Channel Width

- **2.4 GHz:** often penetrates obstacles better in many settings, yet has few non-overlapping channels and is prone to Bluetooth, consumer gear, and neighboring WLANs.
- **5 GHz:** offers more channels and often higher throughput potential, though real range depends on obstacles, transmit regulations, and devices. Some channels carry DFS requirements where APs may switch channels.
- **6 GHz:** adds spectrum for Wi-Fi 6E/7-capable devices where permitted locally; range, channels, and security requirements cannot be assumed from shared 2.4/5 GHz SSIDs.
- **20/40/80/160 MHz channel width:** wider channels can raise PHY rates under good conditions, yet consume more spectrum, raise overlap risk with neighbors, and cut channel reuse. Never enable 80/160 MHz automatically to "speed things up" in high-AP-density areas.

**Roaming:** as users move, clients decide when to switch BSSIDs per their algorithms, optionally aided by 802.11k/v/r if supported and configured on both sides. Brief packet loss during roaming does not mean the ISP dropped. Record old/new BSSIDs, timestamps, RSSI, and AP/controller logs to verify.

## 4. Measure from the Failing Device Before Leaving Wi-Fi

For meaningful comparisons, log **device, SSID, BSSID, band/channel, location, time, IP/gateway, app type, and error symptom**. If multiple APs share an SSID, log the BSSID; moving between APs mid-test can skew results.

### 4.1. Windows

In PowerShell or Command Prompt:

~~~powershell
# View current SSID, BSSID, radio, channel, signal, and link speeds:
netsh wlan show interfaces

# View IP, gateway, DHCP, DNS across adapters:
ipconfig /all

# View routing table when confirming default route:
route print

# After confirming the real gateway IP, e.g., 192.0.2.1:
ping -n 20 192.0.2.1

# Test DNS and TCP/HTTPS connectivity:
Resolve-DnsName example.com
Test-NetConnection -ComputerName example.com -Port 443
curl.exe -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

`192.0.2.1` belongs to a documentation range and **must be replaced with the actual gateway** before running. `netsh wlan` displays signal as a percentage on many Windows builds; that percentage cannot be converted accurately to dBm RSSI across all chipsets. Do not rely on that value alone to judge radio quality good or bad.

### 4.2. Linux with NetworkManager or iw

~~~bash
# Identify the actual Wi-Fi interface; name might be wlan0, wlp2s0, ...
nmcli device status
ip -br address
ip route

# Replace wlan0 with the identified interface:
iw dev wlan0 link

# Some drivers expose statistics for the associated station:
iw dev wlan0 station dump

# Confirm reachability to the real gateway found in ip route:
ping -c 20 -i 0.5 192.0.2.1

# Test DNS and HTTPS transaction independently:
getent ahosts example.com
curl -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

`iw` requires driver/nl80211 support and may be absent in containers or other hosts. Client-side `station dump` may not expose all retry or noise counters, whereas the AP side often holds richer telemetry. `nmcli` exists only when NetworkManager is used. If tools are missing or permissions restricted, document **measurement limitations**; do not treat missing tooling as a network fault.

On macOS or mobile devices, OS-provided Wireless Diagnostics or Wi-Fi tools can be combined with IP, gateway, and AP logs. Never assume phones always expose detailed RSSI, channels, or retry counts.

### 4.3. Avoiding Wrong Conclusions from Local Measurements

| Measurement | What it actually observes | What it does not prove |
| --- | --- | --- |
| Seeing SSID | Beacons/probe responses within client reception range | Successful auth, IP assignment, or working DHCP/DNS/Internet |
| Wi-Fi "connected" | Client completed some OS-reported link/security steps | That gateway, routes, WAN, or DNS are healthy |
| `ping` gateway | One ICMP flow reached gateway and replied during test | That all traffic, TCP/UDP, and Internet work; gateway may rate-limit ICMP |
| `ping` 1.1.1.1 or public IP | ICMP to the chosen external IP | That DNS, HTTPS, and all services work; target may block/limit ICMP |
| `curl` to a URL | HTTP(S) transaction over the client's active path at test time | That all of the Internet works or fails; URL may hit CDN/proxy |
| Internet speed test | End-to-end throughput to test server across Wi-Fi, LAN, WAN, ISP | Which exact segment is bottlenecked |

**Rule:** a slow end-to-end measurement says **there is a bottleneck on one or more hops**, not which hop it is.

## 5. Designing Tests to Separate Radio from the Internet Path

Ideally, have **one wired LAN test server** (in an appropriate network segment), **one wired client sharing the same gateway/WAN**, and **the failing Wi-Fi client**. Keep timing and system load close to avoid skew from peak hours.

~~~mermaid
flowchart TB
    WF["Wi-Fi client"] -->|"Test A: to LAN server"| LAN["Wired LAN server\ncontrolled endpoint"]
    WF -->|"Test B: to Internet"| NET["Internet endpoint"]
    WD["Wired client\nsame VLAN/egress path if possible"] -->|"Test C: to Internet"| NET
    AP["AP, Ethernet uplink, switch"] -. "A/B may traverse" .-> WF
    GW["Gateway, firewall, ISP"] -. "B/C traverse" .-> NET
~~~

To avoid mistakes, remember **Test A** from the Wi-Fi client to the wired LAN server still traverses the AP and internal Ethernet/switch path, not air alone. If Test A is slow, you must still separate RF from AP uplink, VLAN, switch, or the LAN server itself. Still, Test A is valuable because it **bypasses WAN/ISP** when the server sits properly on the LAN.

### 5.1. Using iperf3 When a LAN Server Exists and Traffic Generation Is Authorized

Example on an operations-approved **wired LAN server**:

~~~bash
# On the LAN test host: start TCP iperf3 listener (default port 5201).
iperf3 -s
~~~

From the Wi-Fi machine:

~~~bash
# 192.0.2.20 is an illustrative IP for the wired LAN server.
# TCP tests can consume substantial bandwidth: run only in approved windows.
iperf3 -c 192.0.2.20 -t 10

# Test server -> client direction to check directional asymmetry:
iperf3 -c 192.0.2.20 -t 10 -R
~~~

Before running, replace the example IP with the real address, verify TCP port 5201 is permitted, and confirm the server is not bottlenecked by CPU, NIC, disk, or connections. In crowded user environments, max-throughput tests can disrupt others; test only in approved windows and limit duration or bandwidth appropriately. **iperf3 TCP results reflect test-stream throughput** affected by TCP, CPU, drivers, and LAN path—not pure PHY/radio speed.

Also test from a wired client to the **same LAN server**, with the same tool and timing. If both clients are slow to the server, suspect the server, switch, or LAN before blaming RF. If the wired machine gets normal speed while Wi-Fi is low alongside high retries/channel utilization, evidence leans toward Wi-Fi/AP. Testing both directions separates client/AP transmit differences or asymmetric uplinks.

### 5.2. Comparing Internal Latency and Internet Latency

~~~bash
# Run on Linux after confirming the real gateway:
ping -c 30 -i 0.2 192.0.2.1

# Internet target only when permitted by policy and actually answering ICMP:
ping -c 30 -i 0.2 1.1.1.1

# Measure DNS, TCP, TLS, TTFB, and HTTP code of an HTTPS transaction:
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 5 --max-time 20 https://example.com/
~~~

Example gateway IPs must be replaced per system. `1.1.1.1` is Cloudflare's public DNS service address, used here solely as an **ICMP check target when authorized and responsive**; do not infer DNS works from pinging that IP. `curl` timings are **cumulative from the start of the transaction**, not isolated phase durations; if proxies, redirects, connection reuse, or HTTP/3 apply, interpret according to the actual connection.

Never compare gateway ping latency against Internet ping latency alone and declare the ISP slow: ICMP can be prioritized differently, and paths to the two targets differ. Focus on **trends, packet loss, jitter, and control tests**, paired with real application protocol logs.

### 5.3. The Most Important Comparison Matrix

| Wi-Fi → wired LAN server | Wired client → LAN server | Wi-Fi → Internet | Wired client → Internet | Priority investigation direction |
| --- | --- | --- | --- | --- |
| Slow | Good | Slow | Good | Wi-Fi/AP-uplink path to LAN; check RSSI/SNR, retries, channel, AP Ethernet, client |
| Good | Good | Slow | Slow | Gateway, WAN/ISP, proxy, DNS, or external service (if sharing egress) |
| Good | Good | Slow | Good | Wi-Fi client differences in DNS, proxy, VPN, per-SSID/VLAN/NAT policy, or RF fluctuations missed in LAN test |
| Slow | Slow | Slow | Slow | LAN test server itself may bottleneck internal test; also check shared LAN, gateway, and system load |
| Good | Good | Good | Good | Fault may have cleared, be intermittent, or be limited to a specific endpoint/app; need timestamps and app logs |

**Prerequisite:** conclusions in this table hold only if clients share the same VLAN/egress policy or differences are documented; the LAN server is healthy; and tests use comparable load and timing. For example, if Wi-Fi is on a guest SSID while the wired machine sits in an internal VLAN with a different firewall, the two Internet paths are **not truly equivalent**.

## 6. When the Issue Is Wi-Fi: Pinpointing the Radio Limit Type

Do not jump straight to changing channel config. Record RF metrics **at the moment of failure**, on the **exact BSSID** serving the client:

1. **Weak coverage:** poor RSSI, low SNR, lower MCS/link rate, errors rising with distance from AP or through walls. Compare closer to the AP while keeping the same BSSID if possible.
2. **Busy channel / high client density:** RSSI may be strong yet channel utilization and airtime wait times are high, with retries/latency climbing during peak hours. Check active client count, heavy apps, and AP/controller channel stats.
3. **Interference / overlap / hidden node:** elevated retries and falling throughput, potentially differing across 2.4/5/6 GHz. Interference does not always show in client noise floor; correlate spectrum/channel data, AP logs, and multi-time measurements.
4. **Unstable roaming:** brief disconnects when the client switches BSSIDs, IP/VLAN changes, or 802.1X checks during roams. Collect timestamps and roam events; compare while stationary as a control.
5. **Single-device issue:** driver, firmware, standard/channel support, battery saver, or device-specific VPN/proxy. Compare at the same spot and SSID/BSSID with another client; never blame the AP because one laptop is slow.
6. **AP or AP uplink:** uplink port negotiated at low speed, CRC errors, packet drops, insufficient PoE power, AP reboots, or flaky controller tunnels. Wi-Fi signal can still look strong because the radio runs while LAN forwarding falters.

When an AP reports high retries, concluding RF is the cause requires checking the **metric source and window**. Cumulative retry counters since boot do not reflect the failure window alone without computing deltas over time or frame ratios.

## 7. When RF Is Good Yet Internet Access Fails

Once internal flows to the LAN server are proven healthy, walk through the layers:

### 7.1. IP, DHCP, Gateway, and Routing

- **Are IP/prefix, gateway, and DNS right?** Wrong DHCP scope or VLAN can block outbound access despite completed Wi-Fi association.
- **Do ARP/Neighbor Discovery to the gateway work?** In IPv4, failing to resolve the gateway MAC points to VLAN, client isolation, ACLs, or LAN issues rather than WAN.
- **Does the default route point to the intended gateway/VPN?** Split-tunnel/full-tunnel VPNs or multiple adapters with default routes can alter a client's egress path.
- **Does the SSID enforce captive portal or client isolation?** Guest SSIDs may block LAN, require portal acceptance before Internet access, or apply identity ACLs; that is intentional policy, not necessarily an RF failure.

### 7.2. DNS vs. IP Connectivity

~~~bash
# Query DNS through the resolver configured on the Linux client:
getent ahosts example.com

# If dig is installed, inspect A/AAAA answers and DNS response codes:
dig example.com A
dig example.com AAAA

# Trace HTTPS transaction to hostname (covers DNS, TCP/TLS, and HTTP):
curl -v --connect-timeout 5 --max-time 15 https://example.com/
~~~

If hostname resolution fails while IP connectivity to a known target works, suspect DNS or application/proxy policy; never swap to public DNS immediately on corporate networks due to split DNS, DNSSEC, internal rules, or policies allowing only designated resolvers. `dig` and applications may use different resolution paths (`/etc/hosts`, DoH, proxy, or cache), so test from the failing application itself.

If DNS returns valid answers yet TCP fails to connect, check gateway, NAT/ACL/firewall, WAN path, and upstream status. Remember that Internet ping failure does not prove HTTPS cannot connect.

### 7.3. Checking TCP, TLS, HTTP, and External Targets

A transaction may exhibit:

- **TCP timeout:** path to IP:port did not complete; check egress firewall, NAT, routing, ISP issues, or destination host.
- **TLS certificate verify failed:** TCP likely connected, and failure lies in TLS verification, certificates, or HTTPS-intercepting proxies; never use verification-skip flags as a workaround.
- **HTTP 401/403:** server or gateway received the request and denied it by auth/policy; this is not evidence of weak signal.
- **HTTP 502/504:** proxy/gateway had trouble reaching upstream or waiting for a reply; inspect request IDs and gateway/backend logs.
- **HTTP 200 yet slow:** TTFB, large payloads, caching, server/CDN, traffic load, or proxies can all contribute. Compare with another endpoint and a wired client on the same WAN.

On public Wi-Fi, captive portals may return redirects or block certain URLs pre-login; browsers may display "No Internet" even while the AP link is fine. Record **which component returned the message**.

## 8. Four Quantified Diagnostic Scenarios

### Scenario A — Strong Signal Yet Wi-Fi Remains Slow

**Hypothetical observation:** Laptop sits a few meters from AP with RSSI −55 dBm; wired machine on same VLAN hits 200 Mb/s to Internet; laptop to wired LAN server gets only 12 Mb/s. Controller logs high channel utilization and sharp retry spikes at peak hours with many clients on the same 2.4 GHz channel.

**Sound conclusion:** bottleneck occurs **before WAN**, within the Wi-Fi/AP domain or near-side LAN; airtime/retry metrics match a contended-channel hypothesis. Data is not yet sufficient to pick a specific new channel. Inspect client counts, per-channel load, BSSID, AP uplink, and run a controlled test on another band to confirm.

### Scenario B — Wi-Fi LAN Fine, Wired Machines Also Cannot Reach Internet

**Hypothetical observation:** Both Wi-Fi and wired clients achieve normal throughput to the LAN server; neither can establish TCP to an external service; the gateway dashboard reports WAN interface down at the exact timestamp.

**Sound conclusion:** internal access works in these tests; the fault aligns with the WAN/gateway or upstream path. Check the WAN port, gateway/ISP logs, routing, and NAT before touching radio settings. If only one external target fails, rule out a destination service outage rather than declaring the entire ISP down.

### Scenario C — Only Guest Wi-Fi SSID Cannot Reach an API

**Hypothetical observation:** Internal LAN server access is blocked by design on the guest SSID; general websites work over Wi-Fi. A corporate API returns HTTP 403 on guest Wi-Fi yet HTTP 200 from staff LAN. RSSI is good, retries are low, and HTTPS reaches the gateway.

**Sound conclusion:** policy/authorization or firewall/WAF differences by source network are more suspect than RF. Never use tests to blocked LAN servers to evaluate Wi-Fi speed; use an authorized test endpoint in the same security zone and correlate request IDs with gateway logs.

### Scenario D — Drops When the User Moves

**Hypothetical observation:** Laptop is on a VoIP call; audio cutouts match BSSID transitions from AP-1 to AP-2. WAN port and wired machines show zero drops; AP-1 RSSI dropped prior to roaming, and logs show slow reauthentication.

**Sound conclusion:** issue relates to roaming and WLAN/authentication handling. Check coverage overlap, 802.1X policy, 802.11k/v/r support, and client drivers; never reflexively switch ISPs or disable security features.

## 9. Measurement Mistakes That Mislead Diagnosis

| Flawed measurement | Why it misleads | Better approach |
| --- | --- | --- |
| Comparing today's Wi-Fi speed with last week's LAN speed | Different times, load, test servers, ISP, and configs | Measure Wi-Fi/LAN close together against the same endpoint and log conditions |
| Looking only at Wi-Fi bars | Misses contention, retries, uplink, or WAN | Log RSSI/SNR, BSSID, channel, retries; test both LAN and Internet |
| Pinging one public IP with no reply and calling Internet down | ICMP may be rate-limited/blocked | Test HTTPS/TCP and compare multiple known targets |
| Using an Internet speed test to blame Wi-Fi | Test spans radio, LAN, WAN, and test server | Test to a wired LAN server to isolate WAN, then compare with a wired client |
| Using an admin-VLAN wired host as a control for guest SSID | ACLs, proxy, NAT, and routing differ | Match egress policy where possible; document unavoidable differences |
| Capturing on laptop and seeing no 802.11 retries | Normal drivers/captures often see decrypted Ethernet without radiotap | Use AP/controller stats or authorized monitor-mode capture |
| Checking retry or RSSI snapshots only after the fault passes | Loses the failure-time window | Timestamp data, collect time series, reproduce under control |
| Changing DNS, channel, power, and rebooting AP simultaneously | Impossible to know which change affected the fault | Keep baseline, test one hypothesis, change one variable with approval |

Note: captures on a client Wi-Fi interface in managed mode may see only post-driver IP/Ethernet packets; observing beacons, management frames, retry bits, or 802.11 handshakes typically requires monitor-mode-capable hardware/drivers/captures and proper permissions. When capturing, limit duration and filters and protect data since captures can contain MACs, metadata, or sensitive info.

## 10. Field-Ready Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Log user, device, location, SSID/BSSID, timestamp"] --> B{"Visible and able to associate Wi-Fi?"}
    B -- "No" --> B1["Check signal, channel, client support, assoc/auth logs"]
    B -- "Yes" --> C{"Valid IP, DNS, gateway, routes?"}
    C -- "No" --> C1["Check DHCP, VLAN/SSID mapping, ACL, client config"]
    C -- "Yes" --> D["Test to wired LAN server + check RF/AP uplink"]
    D --> E{"Is local LAN stable?"}
    E -- "No" --> E1["Separate RF, AP uplink, switch/VLAN, LAN server via controls"]
    E -- "Yes" --> F["Compare Internet from Wi-Fi vs wired host on same egress"]
    F --> G{"Both failing/slow?"}
    G -- "Yes" --> G1["Check gateway, WAN/ISP, NAT/DNS/proxy, external endpoint"]
    G -- "No" --> H["Check SSID policy, VPN, client DNS, proxy, IPv4/IPv6, Wi-Fi jitter"]
    B1 --> Z["Collect logs, packets, metrics; prove hypothesis before config changes"]
    C1 --> Z
    E1 --> Z
    G1 --> Z
    H --> Z
~~~

Minimum recording sheet:

~~~text
Time / timezone / affected user or device:
Physical location / SSID / BSSID / band / channel:
AP/controller, relevant firmware or driver (if known):
RSSI/SNR (if measurable), retries, channel utilization, client count:
IP/prefix / gateway / DNS / DHCP / VPN / proxy:
Path AP -> LAN -> gateway -> WAN/ISP:
Results to gateway and wired LAN server:
Control results from wired client (same egress policy?):
DNS/TCP/TLS/HTTP results to external target, timing, and request ID:
What is proven / remaining hypotheses:
Next measurement / authorized change / verification criteria:
~~~

## 11. Practice Exercises and Answers

1. **Machine connects to SSID, strong RSSI, no valid IPv4:** what should you check first?  
   **Answer:** check DHCP, IP/gateway config, VLAN mapping, and DHCP exchange logs. Radio association is not evidence of a WAN fault; do not change channels before seeing an RF issue.

2. **To wired LAN server hits only 8 Mb/s, wired host on same LAN hits 300 Mb/s, Wi-Fi retries spike:** what do you suspect?  
   **Answer:** a bottleneck on the Wi-Fi client/AP link or AP uplink; inspect RSSI/SNR, airtime/channel, driver, BSSID, and AP Ethernet port. The control alone is not enough to blame radio interference exclusively.

3. **Both Wi-Fi laptop and wired desktop load two external sites very slowly while LAN access is fine:** where do you look first?  
   **Answer:** gateway/WAN/ISP, NAT, DNS/proxy, or external routing, with extra measurements/logs to differentiate. A radio-fault hypothesis is weaker if a wired client sharing egress is also slow.

4. **Only one website fails to open while others work normally, identically on Wi-Fi and wired:** should you conclude the Internet is broken?  
   **Answer:** not yet. Check DNS for that hostname, TCP/TLS/HTTP, proxy/CDN, and destination service health. It may be an application fault or specific route to that endpoint.

5. **Walking from room A to B, call drops for 2 seconds while BSSID changes:** what is the next evidence to gather?  
   **Answer:** roam timestamps, RSSI of both APs, authentication logs, and support for roaming mechanisms; compare against stationary tests. A matching roam event is strong evidence, yet logs are needed to separate RF, 802.1X, or client behavior.

6. **Device shows 90% Wi-Fi signal yet speed to a LAN machine is low:** is this contradictory?  
   **Answer:** no. Signal reflects only one aspect of the link; airtime contention, retries, AP uplink, or the client itself can limit throughput. Check channel utilization, PHY rate, retries, upload vs download results, and wired LAN.

## 12. Key Takeaways

To separate wireless limits from the Internet path, **place tests on both sides of the boundary**: Wi-Fi client → wired LAN (to minimize WAN influence), and Wi-Fi/wired client → Internet (to compare gateway/WAN/ISP). Then use RSSI, SNR, retries, channel utilization, AP/controller logs, IP/DNS/route state, and TCP/TLS/HTTP timings to isolate where things break.

Strong signal does not guarantee good speed; slow Internet does not mean weak radio; clean LAN access does not guarantee working DNS, NAT, or external services. The value of a diagnostic conclusion lies in **measurement source, tested hop, timing, controls, and evidence limits**—not how fast you reboot gear or tweak settings.
