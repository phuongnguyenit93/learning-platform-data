# Distinguishing AP Association from IP Connectivity

In **NETWORK_TROUBLESHOOTING**, saying "the machine is connected to Wi-Fi but has no network access" is not enough to identify the root cause. The Wi-Fi icon may indicate that the machine has associated with an Access Point (**AP**) at the radio layer, while the machine still lacks a valid IP address, is missing a default gateway, receives no DNS, is blocked by an authentication policy, or cannot reach the target service. This lesson, part of the **Wi-Fi Connectivity** chapter, guides you through separating each state using evidence from the client, AP/controller, DHCP, gateway, and application.

The goal is **evidence-based isolation**, moving from symptoms and impact scope to inspecting Wi-Fi, DHCP, IPv4/IPv6, routing, DNS, TCP, TLS, and HTTP. Keep the error state intact long enough to collect logs; do not rush to toggle Wi-Fi off/on, forget the SSID, change DNS, or reboot the AP by guesswork.

> **Example conventions:** The SSID `Office-Staff`, domain `api.demo.example`, and addresses `192.0.2.10` and `198.51.100.20` are for documentation purposes only. The `192.0.2.0/24` and `198.51.100.0/24` ranges are reserved for examples, not live endpoints. Addresses in `10.24.8.0/24` represent a hypothetical private network; replace them with real addresses in an authorized test environment.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Explain separately the states of **seeing an SSID**, **associating with a BSSID**, **authenticating/installing security keys**, **having an IP configuration**, **having a path to the gateway**, and **reaching the application**.
2. Inspect on a client which AP/BSSID the Wi-Fi connection is using, signal status, IPv4/IPv6, subnet/prefix, default route, DNS servers, and expected source IP.
3. Recognize signs that a machine failed to obtain a DHCP lease, has a link-local address, has a wrong VLAN/subnet configuration, a DNS error, or a captive portal.
4. Distinguish an issue affecting a single machine, an entire SSID, one AP, one area, one VLAN, or multiple networks using control measurement points.
5. Correlate Wi-Fi, RADIUS/802.1X, DHCP, gateway, DNS, and packet logs by timestamp to form a bounded conclusion.

## 2. Why Can Wi-Fi Report "Connected" Yet Still Have No Network?

Wi-Fi and IP belong to different steps. A machine can **discover an SSID** when it sees an AP's beacon or probe response. Next, it chooses a **BSSID** (specific radio/AP identifier) and performs association and the appropriate security steps. Then it must obtain an IP configuration and valid routes; finally, the application resolves names and connects to the service.

```mermaid
flowchart TD
    A[Discover SSID / select BSSID] --> B[802.11 authentication and association]
    B --> C[Security completed and data access authorized]
    C --> D[IPv4: DHCP or static; IPv6: RA/SLAAC/DHCPv6]
    D --> E[Check subnet, default route, DNS]
    E --> F[Test gateway and appropriate target IP]
    F --> G[Test DNS, TCP/QUIC, TLS, HTTP]
    G --> H[Application uses service successfully]
```

The diagram above is an **observation workflow**, not a rigid sequence for every environment. A machine might use IPv6 without IPv4, static IP without running DHCP, DNS over a VPN, or reuse existing connections. On enterprise networks using WPA2/WPA3-Enterprise, 802.1X/EAP authentication and port authorization can determine which VLAN or policy the client receives. An OS `Connected` indicator often bundles several states and varies by version/driver, so always verify concrete telemetry.

### 2.1. Four Questions Not to Conflate

| Question | Appropriate evidence | What does it not yet prove? |
| --- | --- | --- |
| **Is it linked to the AP?** | SSID, BSSID, interface state `connected/associated`, frequency, signal, and association logs | Does not show whether DHCP, routes, DNS, or Internet work |
| **Is it authorized to exchange data?** | 802.1X/EAP success if applicable, WPA key install complete, AP/controller shows client authorized | Does not guarantee DHCP/VLAN, gateway, or applications work |
| **Does the machine have a usable IP config?** | Verified IP/prefix, lease or RA, gateway, DNS, and routes | Does not guarantee the gateway is reachable or target service responds |
| **Can it reach the target service?** | Tested exact URL/port/protocol and received expected response; server/gateway logs | Does not prove all addresses and all applications are healthy |

An SSID is a **network name** and can be broadcast by multiple APs. A BSSID is typically the MAC identifying a specific BSS. When roaming, a client can keep the SSID while switching BSSIDs; changing APs can alter link quality, VLAN path, policies, and application behavior.

### 2.2. States to Separate at the Wi-Fi Layer

- **Scan/discovery:** client sees the SSID, not yet associated. Having "Wi-Fi bars" or seeing the network name in a list does not confirm network access.
- **802.11 authentication/association:** machine joins the BSS; in some security modes, actual authentication continues after association.
- **WPA2/WPA3 security:** key establishment and/or enterprise authentication must succeed for normal data exchange. With WPA2-Enterprise, EAP over 802.1X typically involves RADIUS; WPA3-SAE uses a different security exchange than WPA2-PSK. Do not assume one simple handshake order for all methods.
- **Port/client authorized:** AP/controller allows data traffic and assigns VLAN/role/ACL. Two users on the same SSID can receive different policies.
- **IP configuration:** the OS may be connected to the AP while waiting for DHCP/RA or holding an unusable configuration.

## 3. "Having" an IP Address Does Not Mean It Is "Right"

When reading `ipconfig` or `ip addr`, ask **what type the address is, where it came from, and whether an appropriate route exists**.

| Observation | Possible meaning | Next step |
| --- | --- | --- |
| No IPv4 shown on Wi-Fi interface | IPv4 not received/configured, IPv4 disabled, or no lease | Check DHCP and interface configuration; check IPv6 separately |
| IPv4 `169.254.x.x/16` | Link-local IPv4 self-assigned when no suitable address is available; on many systems, indicates DHCP failed to issue a lease | Correlate lease, DHCP Discover/Offer, VLAN, and DHCP relay; link-local can still communicate locally |
| IPv4 `10.24.8.37/24` | Hypothetical private IPv4 present; not yet enough to confirm the right subnet | Compare scope, gateway, lease server, IP conflict, and routes |
| Valid IPv4 but no default route | Can communicate within subnet but lacks a path outside the subnet | Check DHCP router option, static routes, and policies |
| IPv6 `fe80::/10` present | IPv6 link-local present, normally active on any IPv6-enabled interface | Does not prove global IPv6 or a default router exists |
| Global/ULA IPv6 present | Machine has non-link-local IPv6; not guaranteed to have a route to target or DNS | Check RA/default route, prefix, firewall/ND, and DNS |
| Valid IP and default gateway, yet no access | Still possible to have ARP/ND, VLAN, gateway, ACL, DNS, or service faults | Test along the exact route and protocol |

**APIPA is not equivalent to "having no IP".** On Windows, `169.254.0.0/16` typically appears when link-local IPv4 is used after failing to receive a valid DHCP configuration. This address can communicate with hosts in the same link-local domain, though it generally cannot reach routed enterprise networks. Nor should you assume every device using `169.254/16` is broken: some specialized systems intentionally use link-local addressing.

**IPv6 may work even when IPv4 fails.** If a machine lacks only an IPv4 lease while holding valid IPv6, IPv6-capable applications may still run. Conversely, IPv4-only applications will fail. Never conclude "there is no network" just because `ipconfig` does not show the expected IPv4 address.

## 4. Preparing Evidence Before Taking Action

A minimal record should include:

1. **Symptom:** which application/URL fails, exact error (`No Internet`, timeout, DNS failure, `Connection refused`, TLS error, or HTTP status code)?
2. **Timing:** start/end times, timezone, intermittent or continuous; synchronize user machine and controller clocks when comparing logs.
3. **Scope:** one device or many; same SSID/BSSID, same AP/area, same user/role, same VLAN, one OS/model or all.
4. **Radio connection:** SSID, BSSID, band/channel, signal strength, link speed, roaming/disconnection events; avoid exposing personal MAC addresses where unnecessary.
5. **IP configuration:** IPv4/IPv6, subnet/prefix, DHCP lease server and duration, default gateway, DNS servers, whether VPN/proxy is active.
6. **Control:** same laptop on another SSID (when permitted), another laptop on the same SSID/BSSID, or a wired client in the same VLAN/service network.
7. **Errors and tests:** each command, raw output, measurement point, controlled variables, and next hypothesis.

To ensure comparable tests, capture data while **the issue is actively occurring**. Disabling Wi-Fi, forgetting the SSID, swapping AP/uplink cables, or running DHCP renew upfront can erase traces and prevent finding the root cause. If an emergency change is required to restore service, save minimal baseline outputs and log the exact action and timestamp.

## 5. Checking Windows: Is Wi-Fi Associated or Is IP Ready?

The commands below read status in Windows PowerShell. The interface name is often `Wi-Fi` but can vary; verify the actual name with `Get-NetAdapter`. Output depends on Windows version and privileges.

### 5.1. Wi-Fi Layer: SSID, BSSID, Signal, and State

```powershell
netsh wlan show interfaces
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription
```

In `netsh wlan show interfaces`, record present fields such as `State`, `SSID`, `BSSID`, `Radio type`, `Channel`, `Signal`, and `Receive/Transmit rate`. `State : connected` is driver-reported evidence that the machine is attached to the Wi-Fi network; it **does not confirm** an IP address, DNS, or Internet access.

`LinkSpeed` or TX/RX rates report **negotiated/estimated Wi-Fi link speed**, not actual HTTP throughput, and do not guarantee the AP uplink works. Signal percentage does not scale linearly to dBm and varies across adapters and drivers.

### 5.2. IP Layer: Lease, Gateway, DNS, and Routes

```powershell
ipconfig /all
Get-NetIPConfiguration -InterfaceAlias "Wi-Fi"
Get-NetIPAddress -InterfaceAlias "Wi-Fi"
Get-DnsClientServerAddress -InterfaceAlias "Wi-Fi"
Get-NetRoute -InterfaceAlias "Wi-Fi"
```

Read selectively:

- **IPv4 Address/IPv6 Address, PrefixLength/Subnet Mask:** Is the IP in the expected network? Is there a link-local address instead of the expected DHCP IP?
- **DHCP Enabled, DHCP Server, Lease Obtained/Expires:** Does the client use DHCP, which server issued it, and is the lease valid? If using a static IP, do not look for DHCP failure as the default cause.
- **Default Gateway:** Is there an appropriate default gateway for IPv4/IPv6? For local same-subnet communication only, a default route might not be required.
- **DNS Servers:** Having a resolver address does not ensure it responds. The machine might use VPN/DoH or a different DNS setting from the displayed resolver.
- **Routes/metrics:** VPN, Ethernet, or virtual adapters may provide higher-priority routes than Wi-Fi. Thus, a valid IP on Wi-Fi does not prove application requests traverse Wi-Fi.

Next, test layer by layer, replacing example hostnames/addresses with authorized targets:

```powershell
# Test the actual assigned gateway in the environment, e.g., hypothetical 10.24.8.1
Test-NetConnection 10.24.8.1 -InformationLevel Detailed

# Test exact service TCP port if permitted
Test-NetConnection api.demo.example -Port 443

# Verify DNS; distinguish A and AAAA
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA

# Test HTTPS response using the real curl executable
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

**Limitations of these tests:** ping/ICMP may be blocked, so `PingSucceeded: False` does not confirm the gateway is down; check ARP/ND, exact TCP port, and gateway logs. `TcpTestSucceeded: True` only confirms TCP setup to the tested endpoint, not TLS/HTTP. A `curl.exe` failure due to DNS differs from a TCP timeout; preserve the full error text.

### 5.3. Inspecting Wi-Fi Events Instead of Rebooting Immediately

On Windows, Event Viewer and WLAN diagnostics can provide association/disconnection events, roaming reasons, and authentication status. `netsh wlan show wlanreport` (where available and permitted) generates an HTML Wi-Fi session report; the report may contain sensitive information. Check the file path returned by the command and share only authorized portions. For 802.1X, correlate client events with time-aligned RADIUS/controller logs.

Do not run `ipconfig /release`, `ipconfig /renew`, or `netsh wlan delete profile` before saving evidence: they alter connection state, may cause disruption, and destroy reproducibility.

## 6. Checking Linux: Separating Association from DHCP and Routing

The Wi-Fi interface name is typically `wlan0` or `wlp2s0`. Examples use `wlan0`; substitute the actual name.

### 6.1. Association and Radio Quality

```bash
# List available interfaces
ip -br link

# Depends on iw and driver support
iw dev wlan0 link

# If the machine uses NetworkManager
nmcli device status
nmcli -f GENERAL,IP4,IP6 device show wlan0
```

`iw dev wlan0 link` typically displays `Connected to <BSSID>`, SSID, frequency, signal (dBm), and bitrate. If it reports `Not connected`, the problem lies before the IP layer; check SSID, signal, password/auth method, roaming, and logs. If the link is up, proceed to read IP details: **do not stop diagnosis at "Connected to..."**.

A less negative dBm RSSI usually indicates stronger received signal (e.g., `-55 dBm` is stronger than `-75 dBm`), though sufficient thresholds depend on noise floor, SNR, band, traffic, and device. Good RSSI can still suffer co-channel interference, high retries, or busy airtime. A tool unable to retrieve radio statistics cannot prove a clean RF environment.

### 6.2. IPv4/IPv6, DNS, Routes, and Neighbors

```bash
ip -4 addr show dev wlan0
ip -6 addr show dev wlan0
ip -4 route
ip -6 route
ip neigh show dev wlan0

# If using systemd-resolved
resolvectl status

# Local route that will be chosen to an example target IP (does not prove end-to-end reachability)
ip route get 198.51.100.20
```

With NetworkManager, `nmcli device show wlan0` may show the IPv4 lease, gateway, DNS, and manager IP settings; output depends on the backend. Not seeing a DHCP field in `nmcli` does not prove there is no lease if the machine uses `systemd-networkd` or another method.

`ip neigh` displays ARP (IPv4) and Neighbor Discovery (IPv6) cache states. A `FAILED` entry after an appropriate reachability attempt may suggest failure to resolve the neighbor's MAC; however, `STALE` does not equal an error, and missing entries prior to traffic are normal. Machines using VPN/proxy or a different default route may not need ARP for an application IP.

### 6.3. Testing the Right Layer at the Right Measurement Point

```bash
# Use only the actual gateway in the lab, e.g., 10.24.8.1
ping -c 3 10.24.8.1

# DNS in the context of the resolver the machine uses
getent ahosts api.demo.example

# If dig is available, query A/AAAA explicitly
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer

# Test TCP and HTTP(S) for an authorized endpoint
curl -v --connect-timeout 3 --max-time 10 \
  https://api.demo.example/health
```

`getent` reflects NSS-based resolution on many Linux systems, whereas `dig` typically queries DNS according to tool configuration; results can diverge when hosts files, mDNS, caches, DNS-over-HTTPS, or other policies intervene. To diagnose DNS accurately, know **which resolution mechanism the application uses**.

### 6.4. Wi-Fi and DHCP Connection Logs

```bash
# If NetworkManager and systemd-journald are used
journalctl -u NetworkManager --since "2026-12-08 09:00:00" \
  --until "2026-12-08 10:00:00"

# Kernel logs for Wi-Fi/driver if logged
journalctl -k --since "2026-12-08 09:00:00" \
  --until "2026-12-08 10:00:00"
```

Look for authentication timeouts, disassociation/deauthentication, 4-way handshake failures, DHCP no offer, failed address assignment, reconnects, or BSSID changes. Service names and logs vary by system: systems using `wpa_supplicant`, `iwd`, or `systemd-networkd` have different log sources. Do not automatically label every `deauth` line as a wrong password; it could be roaming, an AP restart, or policy.

## 7. Four Steps of DHCPv4 and Recognizing "Associated Without IPv4"

In common DHCPv4 networks, the client must receive parameters such as IP/prefix, gateway, and DNS. The basic exchange is commonly called **DORA**:

```mermaid
sequenceDiagram
    participant C as Wi-Fi client
    participant A as AP / VLAN
    participant D as DHCP server or relay
    C->>A: DHCPDISCOVER (UDP 68→67, usually broadcast)
    A->>D: Forwarded via network/VLAN; relayed if different subnet
    D-->>A: DHCPOFFER (proposed address and options)
    A-->>C: Offer
    C->>A: DHCPREQUEST (select/request lease)
    A->>D: Forward Request
    D-->>A: DHCPACK (confirm lease) or NAK
    A-->>C: ACK / NAK
```

This is a simplified diagram for new lease allocation. Depending on client state (renew/rebind), DHCP may use unicast or a different exchange. Bridged APs typically forward frames at L2; DHCP relay usually resides on the L3/gateway device, **not by default on the AP**. If an SSID maps to a separate VLAN and the server is on another subnet, the relay must function properly.

| Observation while waiting for DHCPv4 | Hypothesis to verify | Next evidence |
| --- | --- | --- |
| No DISCOVER observed leaving client | DHCP client, interface, 802.1X unauthorized, driver, or capture point missing frames | Client logs, IP mode state, and proper packet capture |
| Client sends DISCOVER, receives no OFFER | Broadcast blocked/wrong VLAN, broken DHCP relay, server unresponsive, pool exhausted, or return packet lost | Pcap at client and gateway/relay/server; DHCP server logs |
| OFFER seen but no REQUEST | Client rejects offer, unusual policy/options, or incomplete capture | Check DHCP state machine and client logs |
| REQUEST sent but no ACK | ACK lost, server denied/unresponsive, relay error | Server logs with suitably redacted transaction ID/MAC; two-sided pcap |
| ACK received but machine does not use IP | Lease/config rejected by client, IP conflict, network manager, or policy | DHCP client logs, duplicate address detection/ARP, address table |
| Lease valid but cannot reach gateway | ARP/VLAN/policy, wrong gateway, ACL, or L2 instability | Routes, neighbor/ARP, gateway logs, AP/client role |

**Example:** a laptop shows SSID `Office-Staff`, the 3rd-floor AP's BSSID, and `State: connected`; `ipconfig /all` shows IPv4 `169.254.57.31` with no IPv4 default gateway. This is evidence that **a radio link exists without the expected routed IPv4 configuration**. Check DHCP leases and the DHCP path over the SSID/VLAN. You cannot conclude the DHCP server itself is broken because the fault could also lie in 802.1X authorization, VLAN, DHCP snooping, relay, or the return path of the offer.

If **one machine** fails while others on the same AP/SSID obtain valid leases, prioritize client logs, MAC/client policy, network adapter, profile, and IP conflict. If **every machine in one VLAN** fails to get a lease while other VLANs work, compare SSID→VLAN mapping, relay, DHCP scope, and per-VLAN policies.

## 8. IPv6: Link-Local, Router Advertisement, and Default Route

IPv6 does not necessarily require DHCPv6 to obtain an address and default gateway:

- A **link-local** address `fe80::/10` normally appears for on-link communication; by itself it does not prove connectivity to other IPv6 networks.
- Routers can send **ICMPv6 Router Advertisement (RA)** messages advertising prefixes and the default router. Clients can self-configure IPv6 via **SLAAC** when suitably configured.
- DHCPv6 can supply addresses and/or options like DNS depending on network design, but the **IPv6 default gateway is learned via RA**, not via a standard DHCPv6 default-gateway option.
- Neighbor Discovery (NS/NA) replaces several ARP functions in IPv6 and directly affects gateway/neighbor reachability.
- Improperly blocking ICMPv6 via policy can break Neighbor Discovery / Path MTU Discovery and disrupt IPv6 connectivity despite having an address.

On Linux:

```bash
ip -6 addr show dev wlan0
ip -6 route show
ip -6 neigh show dev wlan0
```

On Windows:

```powershell
Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias "Wi-Fi"
Get-NetRoute -AddressFamily IPv6 -InterfaceAlias "Wi-Fi"
```

If you see IPv6 `fe80::...` with no appropriate global/ULA address and no IPv6 default route, that does not affect **IPv4-only** applications as long as IPv4 is valid. When two machines on the same SSID behave differently, check whether applications pick IPv4 or IPv6 (Happy Eyeballs and A/AAAA DNS records can yield different results). Never treat "having IPv6" as automatically having Internet access.

## 9. Once You Have an IP: Check Gateway, DNS, and Application in Order

When addressing, prefix, default route, and DNS look reasonable, you still must verify **usability**. One approach is testing authorized endpoints under identical conditions across layers:

```mermaid
flowchart TD
    A[Wi-Fi reports connected] --> B{Valid IP/prefix?}
    B -->|No| C[DHCPv4 or IPv6 RA/SLAAC/DHCPv6; VLAN/802.1X]
    B -->|Yes| D{Default route present when leaving subnet?}
    D -->|No| E[DHCP router option, RA, route/VPN config]
    D -->|Yes| F[Test reachability to next hop and target IP]
    F --> G{Reaches desired IP/port?}
    G -->|No| H[Neighbor/ARP, ACL, NAT, route, and TCP/UDP]
    G -->|Yes| I{Resolves hostname via DNS?}
    I -->|No| J[Resolver, split DNS, DoH, and cache]
    I -->|Yes| K[Test TLS/HTTP, auth, captive portal, app logs]
```

**Interpreting gateway tests:** if the gateway does not reply to ping yet ARP/ND has a neighbor entry and TCP connections to internal services succeed, ICMP may simply be blocked or deprioritized. Do not declare "L2 loss" from ping timeout alone. Conversely, a successful gateway ping does not prove DNS or Internet health.

**Interpreting DNS tests:** `Resolve-DnsName`/`dig` returning an IP does not prove the IP is routable, the TCP port is open, or TLS is valid. If DNS fails only on Wi-Fi while working wired, inspect DHCP scope/RA DNS options, split DNS, VPN, and endpoint policy. Do not replace internal DNS with public DNS when the environment uses private zones: doing so may stop internal names from resolving.

**Interpreting HTTP tests:** HTTP `200` on a test page only confirms that endpoint responded; `302` may be a captive portal redirect, `401/403` may be authentication or policy, and `502/504` may be gateway/upstream. If HTTPS fails while DNS/TCP are fine, check TLS hostname/SNI, certificates, system clock, and proxy. Browsers may use their own proxy or DoH, causing behavior to differ from the CLI.

### 9.1. Do Not Let VPN or Cellular Mask the Broken Path

Laptops often have Ethernet, Wi-Fi, VPN, and virtual adapters active simultaneously; phones may fall back to cellular data when Wi-Fi lacks Internet access. A successful HTTP test while the Wi-Fi icon is visible **does not prove the request went over Wi-Fi**.

Record the route, interface, source IP, and actual proxy settings used by the test. On an authorized client, compare using tools that support binding an interface/source IP when you understand the implications; do not turn off corporate VPN or disable someone else's cellular network unilaterally. If errors occur only when VPN is enabled, inspect split tunneling, DNS policy, route priority, and security rules.

## 10. Radio Issues Can Still Cause Intermittent IP Failures

Having previously obtained an IP does not mean the Wi-Fi link stays stable. A laptop can retain a DHCP lease while dropping radio connectivity or roaming between APs, causing timeouts and packet loss.

| Wi-Fi symptom | How can it affect IP/applications? | What to check |
| --- | --- | --- |
| Weak RSSI, poor SNR | 802.11 retransmissions, fluctuating rates, lost frames | RSSI/SNR/PHY rate and retries over time; do not use a single rigid threshold |
| Co-channel interference, busy airtime | High latency even with strong signal | Channel utilization, retries, client count, AP logs |
| Roaming to another BSSID | Brief interruption or VLAN/role change under inconsistent design | Roam timestamps, BSSID, auth/802.1X, IP/route before & after |
| AP loses uplink while still broadcasting SSID | Client stays associated but cannot reach DHCP/gateway | Uplink logs, switch port, DHCP path, AP/controller |
| AP client isolation / ACL | Machine gets an IP but cannot reach certain targets or neighbors | SSID/role policy, drop logs; identify blocked traffic |
| Repeated deauthentication/disassociation | Sessions drop, DHCP/apps must recover | Reason codes, controller logs, driver, 802.1X, power events |
| DFS channel change / radio restart | Client switches channel / brief radio outage or reassociation | Channel events and AP/client timestamps |

**Do not equate good RSSI with good IP connectivity.** A link can have strong signal yet land on the wrong VLAN or a down DHCP server. Conversely, weak signal can disrupt DHCP so a capture shows only repeated Discovers; the root cause may be radio loss rather than the DHCP server.

## 11. Inspecting AP/Controller, VLAN, RADIUS, and DHCP

When you have operational access or are handing off to the network team, request the same time-aligned set of evidence:

| Component | Data to correlate | Meaning |
| --- | --- | --- |
| Client & Wi-Fi adapter | SSID/BSSID, assoc/auth result, reconnect, roaming, driver logs | Confirms which steps the client passed |
| AP/controller | Association state, client authorized, WLAN/SSID policy, RSSI/SNR/retry, radio/uplink | Can the client pass traffic through the AP? |
| RADIUS/802.1X (if present) | EAP success/failure, reason, session identifier, VLAN/role attributes | Were access, VLAN, and policy granted properly? |
| Switch/uplink | Port state, VLAN tagging/allowed VLANs, CRC, uplink errors, DHCP snooping | Does SSID traffic reach the gateway on the right path? |
| DHCP relay/server | Transaction ID, suitably protected client identity, scope, pool, Discover/Offer/Request/ACK, relay/logs | Which hop did the lease fail at? |
| Router/Firewall | ARP/ND, routes, VLAN interface, policy deny, NAT, IPv6 RA | Does IP have appropriate reachability/path? |
| DNS resolver | Request/response, timeouts, split-horizon, forwarder | Are domains resolving properly in this network? |
| Application/proxy | TCP/TLS/HTTP status, request ID, upstream errors, captive portal redirect | Which layer does the actual error occur at? |

**WPA2-Enterprise example:** a client associates over radio and begins EAP, but RADIUS returns a reject. The client might briefly display transitional Wi-Fi states depending on the driver, yet is not permitted data access as authenticated. Conversely, EAP success can assign an unintended dynamic VLAN, leaving the client authenticated without receiving an IP in the expected scope. You must check **both auth result and actual VLAN/role**.

A "guest" policy may permit only DNS/DHCP/captive portal before login, then change ACL/role after completion. In that state, DNS and DHCP work normally while HTTPS to internal endpoints is blocked **by design**; do not alter IP configuration to solve an access-permission issue.

## 12. Capturing Packets in the Right Place to Separate Wi-Fi and IP Failures

Only capture packets on machines, APs, or systems you are authorized to access. Pcap files may contain MACs, IP addresses, DHCP hostnames, DNS, and sensitive data. Capture briefly during reproduction, apply appropriate filters, and store according to policy.

### 12.1. Capturing DHCPv4, ARP, IPv6 RA, and DHCPv6 on Linux

```bash
# Find Wi-Fi interface before capturing
ip -br link

# Capture DHCPv4 on host: if client/driver exposes packets
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-dhcpv4.pcap \
  'udp port 67 or udp port 68'

# ARP helps verify IPv4 next-hop mapping
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-arp.pcap 'arp'

# ICMPv6 Neighbor Discovery / Router Advertisement and DHCPv6
sudo tcpdump -i wlan0 -nn -s 0 -w wifi-ipv6.pcap \
  'icmp6 or udp port 546 or udp port 547'
```

These examples are **not meant to run concurrently as listed**; pick one target per reproduction and stop with Ctrl+C once enough data is collected. `tcpdump -i wlan0` on a client-mode adapter/driver typically sees data frames already converted by the kernel into Ethernet-like or protocol frames, and **does not guarantee seeing beacons, associations, EAPOL, or raw 802.11 management frames**. Analyzing 802.11 management frames normally requires hardware/drivers supporting monitor mode tuned to the appropriate channel/radio under an authorized workflow. Do not treat the absence of frames at one capture point as proof the packet never existed over the air.

In Wireshark, some reference **display filters**:

```text
bootp
arp
eapol
wlan.fc.type_subtype == 0x00
icmpv6.type == 134
icmpv6.type == 135 || icmpv6.type == 136
dhcpv6
dns
tcp.flags.syn == 1
```

`bootp` is commonly used for DHCPv4 in Wireshark; `wlan.fc.type_subtype == 0x00` targets Association Requests **when the capture actually contains 802.11 management frames**. Dissector versions vary; use the field names supported by your Wireshark build. Wireshark **display filters** differ in syntax from `tcpdump` BPF **capture filters**.

### 12.2. Correlating Both Sides of a Boundary

If a client sends DHCPDISCOVER without receiving DHCPOFFER, compare the client capture with captures/logs at the AP/uplink, gateway relay, and DHCP server:

```mermaid
flowchart LR
    C[Client: DHCP Discover] --> A[AP: SSID / role]
    A --> V[Switch VLAN / uplink]
    V --> R[Gateway / DHCP relay]
    R --> D[DHCP server]
    D --> R
    R --> V
    V --> A
    A --> C
```

- **Discover seen at client only, not at gateway:** suspect radio frame loss, authorization/VLAN, uplink, DHCP snooping, or capture point discrepancy; measure both sides of the suspected segment.
- **Gateway sees Discover, DHCP server does not:** check relay, routes, and policies between gateway and server.
- **Server sends Offer, client does not receive:** check the return path through relay/VLAN/AP, filtering policies, radio loss, and capture point.
- **Client receives ACK yet still lacks IP:** check DHCP client state, ARP duplicate-address detection, network manager, static/VPN config, or OS ACLs.

Never conclude "the DHCP server is dead" just because one client fails to get a lease. Evidence of where packets are dropped should come from **two measurement points flanking the boundary**, with matching timestamps and client transaction IDs.

## 13. Five Common Scenarios

### Scenario A — Wi-Fi Connected, IPv4 Is `169.254.x.x`

**Hypothetical observation:** two machines on the same SSID `Office-Staff` are both associated with the AP. Machine A has IPv4 `169.254.57.31` with no IPv4 default gateway; Machine B has `10.24.8.38/24`, gateway `10.24.8.1`, and works. A's logs record a DHCP timeout.

**Inference:** A lacked a valid DHCPv4 configuration at measurement time. Because B works on the same SSID, prioritize comparing A's BSSID, 802.1X role, actual VLAN, device type, MAC policy, DHCP transaction, and radio retries before blaming the entire server. If A still has global IPv6 and a valid route, some IPv6 services may still work.

**Next step:** inspect DHCP Discover/Offer on client and network, confirm DHCP vs static profile, and compare controller client roles. After authorized remediation, verify A receives the proper lease and reaches gateway, DNS, and applications.

### Scenario B — Has IP, Wrong Subnet Gateway

**Hypothetical observation:** an AP on the same SSID assigns client A `10.25.8.42/24`, whereas design for that user role expects `10.24.8.0/24`; the received default gateway is `10.25.8.1` and internal URLs are unreachable.

**Inference:** this IP may be a **valid lease from another VLAN**, not "DHCP broken." Investigate SSID→VLAN policy, dynamic VLAN from RADIUS, AP/controller role, inter-VLAN gateway/ACLs, and routing. Do not manually set a static IP `10.24.8.x` to bypass a VLAN error in production.

**Next step:** correlate RADIUS attributes, client session, DHCP scope/logs, and uplink tagging; fix the root cause via controlled change management and re-measure on the same machine/location.

### Scenario C — Has IP, Reachable by IP, Hostname Fails

**Hypothetical observation:** a machine receives IPv4 `10.24.8.37/24`, gateway `10.24.8.1`, TCP/443 to an authorized test endpoint IP succeeds, yet `Resolve-DnsName api.demo.example` reports timeout or `SERVFAIL`.

**Inference:** reachability to the specific IP/port exists; investigate resolver, DHCP DNS options, VPN split DNS, DNS/DoH policy, and upstream DNS. Do not equate hostname resolution failure with Wi-Fi association failure.

**Next step:** test the same hostname from a control client on the same network, compare resolvers, UDP/TCP/53 or DoH paths per deployment, DNS server logs, and caches.

### Scenario D — Browser Reports "No Internet" While Login Page Appears

**Hypothetical observation:** client is associated, has an IP lease, DNS, and default gateway; opening HTTP to an authorized test page redirects to a captive portal, or traffic is blocked until terms are accepted.

**Inference:** radio and IP layers are working well enough to reach the portal. The "No Internet" status may reflect OS connectivity probes or a policy withholding Internet access; do not equate it with a DHCP fault. When browsing HTTPS directly, a portal may be unable to redirect cleanly due to TLS, causing browser timeouts/errors.

**Next step:** verify authentication/registration requirements through the legitimate portal, controller/ACL logs, and retest the same endpoint after authorization is granted. Do not attempt to bypass a captive portal or ACL.

### Scenario E — Valid IP, Drops Only While Moving

**Hypothetical observation:** a machine keeps the same IPv4 lease before and after walking between two areas, yet logs show BSSID changes and repeated deauth/reassoc; applications time out for several seconds after roaming.

**Inference:** the issue may relate to roaming, 802.1X reauthentication, band/channel, firmware, inconsistent VLAN policy, or L2 uplink. An unexpired lease does not prove data can flow continuously.

**Next step:** compare roam timestamps, radio RSSI/SNR/retries, client logs, controller events, and pre-/post-roam VLAN/role; measure HTTP/TCP over time. Avoid just changing DNS when symptoms follow BSSID transitions.

## 14. Quick Symptom-Based Triage Table

| Client symptom | First item to check | Plausible diagnostic branch |
| --- | --- | --- |
| SSID not found | Scan, band, AP radio, coverage, SSID broadcast policy | Radio/SSID or device compatibility |
| Sees SSID, fails to associate | Association/auth failure, WPA security, BSSID, and client logs | 802.11, WPA/EAP/802.1X, policy |
| Associated, 802.1X keeps failing | EAP state, client and RADIUS logs, certificate/account | Authentication and authorization |
| Associated, missing DHCP IPv4 | IP mode, DHCP Discover/Offer, VLAN, relay, scope | DHCP/IP or L2/ACL path for DHCP |
| Has `169.254/16` | Lease/gateway, DHCP capture, and separate IPv6 status | Do not infer the entire IP stack stopped |
| Valid IP, missing default route | DHCP router option, IPv6 RA, routing policy/VPN | Configuration/routing |
| Gateway unreachable via ping | ARP/ND, routes, ICMP policy, and testing target service port | Do not rush to conclude link loss |
| Target IP/port works, domain fails | DNS resolver and application resolution mechanism | DNS / split DNS / DoH |
| DNS/TCP work, HTTPS fails | TLS handshake, certificate, SNI, proxy | TLS or policy |
| HTTP redirects to portal or returns `403` | Controller session, auth/ACL/WAF | Captive portal, access permissions |
| Fails only when roaming | BSSID transition, reauth, radio, and uplink | Roaming / role / coverage |
| Many clients on one AP fail together | AP uplink, DHCP VLAN path, radio, PSU/PoE | Common element at the AP/area |

## 15. Report Template, Practice, and Self-Assessment

### 15.1. Handoff Report Template

```text
Incident ID and time (with timezone):
Application symptom / URL / error type:
Client OS, adapter, driver, VPN/proxy:
SSID / BSSID / AP / band / channel / RSSI:
Association state / security method / authorized role:
IP mode (DHCP/static), IPv4/prefix, IPv6/prefix:
DHCP server, lease time, transaction ID where relevant:
Default route, gateway, route metrics:
DNS servers and A/AAAA results:
Gateway and target IP/port tests:
TCP/TLS/HTTP tests and error codes:
Comparison with other machines / APs / SSIDs:
Controller/RADIUS/DHCP/gateway logs and timestamps:
Pcap capture points and observation limitations:
Supported / refuted hypotheses:
Authorized changes made and re-measurement method:
Unproven items and next leads:
```

### 15.2. Practice 1 — Proving Wi-Fi and IPv4 Are Separate States

In an authorized lab environment, collect `netsh wlan show interfaces` with `ipconfig /all` (Windows) or `iw dev wlan0 link` with `ip -4 addr` (Linux). Suppose the Wi-Fi tool reports associated while IPv4 is `169.254.x.x`. Describe **what is proven**, **what is not proven**, and identify two next points to look for DHCP Discover/Offer.

**Hint:** association exists per the driver; the designed routed IPv4 address has not been issued. It is not yet known whether AP/VLAN, relay, or server caused the failure; client logs/captures at both the client and gateway/relay are needed. Check IPv6 to avoid asserting all IP connectivity is down.

### 15.3. Practice 2 — Per-AP or Per-Client Scope?

Suppose three machines share an SSID: A/B on BSSID 1 have no DHCP lease; C on BSSID 2 in the same area has a valid IP. Form at least three hypotheses and one discriminating piece of evidence for each.

**Hint:** (1) AP/BSSID 1's uplink/VLAN mapping has an issue → compare switch trunk and controller WLAN mapping; (2) high radio loss/retries on AP 1 → inspect RSSI/SNR/retries and two-sided DHCP capture; (3) wrong per-AP/group client role policy → compare RADIUS/client role and DHCP scope. If both APs still share a DHCP relay, verify the actual path boundary.

### 15.4. Practice 3 — IPv6 Working While IPv4 Lacks DHCP

A machine has only link-local IPv4, has global IPv6 and an IPv6 default route, and reaches an IPv6-only service successfully. Can you conclude "the machine has no IP connectivity"?

**Hint:** No. The machine has IP connectivity over IPv6 for that test; the fault may be limited to IPv4. Inspect DHCPv4, the IPv4 path, and the protocol requirements of the affected application.

### 15.5. Practice 4 — Has IP but Stuck at Captive Portal

A client gets valid IP/gateway/DNS, HTTP tests redirect to a guest login page, and HTTPS to an internal app times out. Explain why DNS should not be changed first and what evidence to look for.

**Hint:** DHCP/DNS may already be working while policy restricts access beyond the portal. Inspect controller session, captive portal state, VLAN/ACL, and deny logs. Authenticate legitimately through the portal and retest.

### 15.6. Practice 5 — Explaining Missing DHCP Packets

A client pcap has DHCPDISCOVER, the relay shows the same transaction, yet the server has no log/pcap of receiving it. Can you conclude the client lost Wi-Fi or the DHCP server is "dead"?

**Hint:** Not yet. The frame reached the relay per existing evidence, so check relay configuration, the relay→server path, policies, and server capture point. Verify transaction ID/relay address and timestamps; do not blame Wi-Fi signal from this observation.

### 15.7. Self-Check Questions

1. **Does an SSID appearing in the list mean the machine is connected to the AP?** No. It only proves the client sees the network to select from.
2. **If `netsh wlan show interfaces` says Connected, is DHCP done?** No. You must inspect IP, lease, gateway, and DNS on the interface.
3. **A machine has only `fe80::`, with no IPv4 or default route; is that enough to conclude IPv6 Internet works?** No. Link-local IPv6 operates only on the local link; proper configuration and routes are needed for off-link targets.
4. **Is `169.254.x.x` "no IP"?** No; it is link-local IPv4. In a network designed for routed DHCP, it suggests the expected lease has not been obtained.
5. **Does a failed gateway ping prove the wrong VLAN?** No. ICMP may be blocked; compare ARP/ND, routes, application ports, and logs.
6. **Does an HTTP `200` while VPN is enabled prove traffic traversed Wi-Fi?** No. Verify the interface, source IP, route/proxy, and actual endpoint.
7. **If a machine has valid IPv4/gateway yet hostnames fail, what takes priority?** The resolver and DNS mechanism used by the app; compare DNS servers, split DNS, logs, and A/AAAA results.
8. **Why is knowing the BSSID rather than just the SSID important?** Multiple APs share an SSID; BSSID isolates the exact AP/radio, roaming, uplink, and per-attachment policy.

## 16. Completion Criteria for a Wi-Fi → IP Diagnostic Session

A handoff-ready report must answer in order:

1. Is the client actually **associated/authorized** with the AP or just seeing the SSID? Based on which logs/counters and timestamps?
2. Does the client have an **appropriate IPv4 and/or IPv6 configuration**—lease/RA/default route, gateway, and DNS per design?
3. Is the fault scope **one client, BSSID/AP, SSID, VLAN, or multiple networks**? Which control measurements support that?
4. Is the failure observed at **radio/auth, DHCP/RA, neighbor, route, DNS, TCP/TLS, or HTTP**? What are the evidence and observation limits?
5. Have client, AP/controller, RADIUS, DHCP, gateway, and application logs been **correlated by time and flow**?
6. After an authorized change, does the original machine reconnect to the same SSID/BSSID or equivalent test conditions, obtain the proper IP, and reliably reach the **exact failing application**?

A high-quality conclusion looks like: **"The client associated with BSSID X per driver logs; at the time of failure it lacked designed DHCPv4 IPv4, holding only link-local IPv4. The client sent DHCPDISCOVER, but no OFFER was observed at the client capture point; it is not yet determined whether packets dropped at radio, VLAN, relay, or server."** This is far more accurate than "Wi-Fi is weak" or "DHCP server is broken" without further evidence.

In **NETWORK_TROUBLESHOOTING**, remember: **AP connection ≠ IP connection ≠ application access**. Separating each state via IP, routes, DNS, logs, and packets identifies the true failing hop, avoids guesswork config edits, and produces reproducible diagnostics.
