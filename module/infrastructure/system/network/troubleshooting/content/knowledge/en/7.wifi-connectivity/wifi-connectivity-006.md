# Correlating Roaming Events with Application Disconnect Timestamps

An employee walks from a meeting room into a hallway; the phone still displays Wi-Fi, yet the online call drops. At roughly the same timestamp, the WLAN system logs the device switching from one access point (AP) to another. **Did roaming cause the call to drop?** Or was the radio already degraded before the client switched APs, or did the application fail due to VPN, DHCP, routing, TCP/QUIC, or the server? Two nearby events establish only **temporal correlation**; confirming causation requires knowing exactly when traffic stopped, the authentication steps, and how the application detects timeouts.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. It trains the workflow of defining symptoms and impact scope, collecting Wi-Fi measurements and logs, analyzing packets, and correlating DNS, IP, routing, TCP, TLS, and HTTP to isolate incidents **before changing configurations by guesswork**. SSIDs, BSSIDs, IPs, and logs in this lesson are **simulated examples**, not live infrastructure data.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish roaming, association loss, reauthentication, IP/VLAN changes, and application session drops.
2. Explain BSSID transition events and the roles and limits of 802.11k/v/r during roaming.
3. Collect timelines from clients, AP/controller, RADIUS, gateway/VPN, and applications; convert timezones and check clock skew.
4. Recognize evidence where roaming disrupts traffic versus roaming merely occurring near an unrelated app failure.
5. Choose control tests, document confidence levels, and re-verify application experience after remediation.

## 2. Understanding State Layers Properly

### 2.1. SSID and BSSID Are Not the Same

An **SSID** is the Wi-Fi network name, e.g., `Corp-WiFi`. A **BSSID** identifies a basic service set, typically represented as a MAC address; one SSID can be broadcast by multiple APs/radios using distinct BSSIDs. A BSSID change can mean switching physical APs, switching radios, or switching BSSs on the same hardware; check inventory/controller records before concluding physical device location.

```text
SSID Corp-WiFi
    AP-A | BSSID 02:11:22:33:44:01 | 5 GHz, channel 36
    AP-B | BSSID 02:11:22:33:44:02 | 5 GHz, channel 44

Laptop initially attached to BSSID 02:11:22:33:44:01
  Walks down hallway
Laptop transitions to BSSID 02:11:22:33:44:02
```

A client may use a **private/randomized MAC** different from the label-printed adapter MAC. Devices with Wi-Fi 7 Multi-Link Operation (MLO) can maintain multiple links within a single connection, so inspect client/controller capabilities and event reporting rather than mechanically treating every BSSID change as total radio loss. The practice material here focuses on common single-link scenarios.

### 2.2. Roaming, Wi-Fi Disconnect, and Application Drop

| Event | Meaning | What cannot yet be concluded |
|---|---|---|
| **Roaming/reassociation** | Client selects or transitions to another BSSID | Whether the application lost its session |
| **Disassociation/deauthentication** | Wi-Fi association or authentication state ended | Whether the AP kicked the client or the client left voluntarily |
| **802.1X/EAP/FT success** | WLAN security step completed per configuration | That DHCP/IP, routes, DNS, and VPN are healthy |
| **IP/gateway change** | Client changed network configuration or domain | Whether the radio dropped for too long |
| **Application reports timeout/reset** | An application stream or session stopped receiving expected replies | That Wi-Fi is the cause; could be backend/proxy/VPN |

**Roaming** is usually a client-side decision. An AP/controller can supply information, policies, or transition requests, yet clients are not forced by default to obey. A BSSID change can happen fast enough that users notice nothing. Conversely, a machine staying on the same BSSID can still suffer radio interference, airtime congestion, AP uplink faults, or backend issues.

### 2.3. Layer-2 Roaming and Layer-3 Path Changes

**Layer-2 roaming** between APs in the same VLAN/subnet typically preserves source IP, gateway, and TCP/UDP sessions. During the transition, frames may pause briefly due to channel scanning, authentication, key exchange, or forwarding updates.

If the network switches to a **different VLAN/subnet**, the client may need DHCP, a new IP/gateway, routes/VPN, or new NAT state. Some controller architectures use mobility anchors/tunnels to preserve IP across APs on different uplinks. Thus there is no rule that "changing APs always changes IP," nor is "keeping the same IP" proof that roaming did not occur.

An application might drop on a 300 ms interruption if timeouts are strict, or survive several seconds via TCP retransmissions, QUIC recovery, jitter buffers, and reconnect logic. Inspect exact timeout settings and application behavior; **there is no single safe roaming threshold across all services**.

## 3. AP Transition Process and Supporting Mechanisms

A generalized sequence, varying by security and WLAN design:

```text
Client exchanging data via AP-A
             |
RSSI/SNR degrades, retries/load rise, or policy favors another BSS
             |
Find/evaluate AP-B (possibly learned via 802.11k/v)
             |
Authentication / reassociation with AP-B
             |
Complete security keys, update forwarding/controller
             |
Verify IP, gateway, route, VPN still work
             |
Application continues or must reconnect
```

Some scanning or authentication steps can happen before the client stops using the old AP. Therefore, **the duration from roam-start log to roam-complete log does not necessarily equal the exact duration of application packet loss**.

### 3.1. 802.11k, 802.11v, and 802.11r

| Standard/feature | Primary role | What must not be inferred |
|---|---|---|
| **802.11k** | Provides measurements/neighbor reports helping clients discover candidate APs | Does not force switching or guarantee fast scanning |
| **802.11v BSS Transition Management (BTM)** | AP/controller can suggest another BSSID | A BTM request does not prove the client actually roamed |
| **802.11r Fast BSS Transition (FT)** | Reduces key/authentication exchange overhead when moving between supporting BSSs | Does not fix RF interference, wrong VLAN, DHCP, VPN, routing, or backend timeouts |

**WPA2/WPA3-Enterprise** networks may use 802.1X/EAP, RADIUS, PMK caching, or FT depending on design; not every roam triggers a full EAP exchange. Personal networks also have security steps to complete. Legacy or IoT devices can be incompatible with some FT configs, so never toggle `802.11r` across the board merely because an app drops while moving.

### 3.2. Timestamps to Distinguish

- `T_radio_degraded`: signal/airtime quality begins deteriorating.
- `T_last_good_packet`: last confirmed application packet or probe.
- `T_roam_start`: timestamp when the system detects/begins a BSS transition.
- `T_assoc_complete`: association/keys complete per logs.
- `T_first_good_packet`: traffic resumes at the observation point.
- `T_app_error`: application logs error/timeout.
- `T_app_recovered`: user regains actual functional use.

These milestones **do not necessarily coincide**. For example, a WebSocket heartbeat may log a timeout at 09:15:05 even though packets first stopped at 09:15:00. Distinguish when **the fault occurred**, when it **was detected**, and when it **was logged**.

## 4. Collecting Four Sources of Evidence

| Source | Information to save | Question it helps answer |
|---|---|---|
| **Client/driver** | SSID, old/new BSSID, channel, RSSI/SNR if available, roam/disconnect, driver version | Did BSSID actually change or was link lost? |
| **AP/controller/RADIUS** | Association/reassociation, deauth reason, EAP/FT, RADIUS latency, retries, BTM, VLAN | Was the gap in radio, security, or forwarding? |
| **IP/gateway/DHCP/VPN** | Pre/post IP, subnet, gateway, ARP/NDP, routes, DHCP lease, VPN renegotiation | Did changing APs alter the IP path or tunnel? |
| **Application and traffic** | TCP retransmits, UDP/QUIC loss, WebSocket timeout, call jitter, HTTP, backend logs | When did the user lose function and why? |

### 4.1. Synchronizing Timestamps

Use timestamps with **date and timezone**, e.g., `2026-12-08T09:15:04.250+07:00`. Controllers may log in UTC, Windows displays local time, RADIUS uses server timezone, and apps may log internal clocks. Convert to a common reference frame, check NTP/clock skew, and note each source's resolution. If clocks are skewed by 4 seconds while downtime is 500 ms, unsynchronized log order cannot establish causation.

Note that controllers sometimes log the time an **event was received** after the frame was transmitted; application errors may also be buffered before writing to logs. Preserve raw logs and annotate `timestamp semantics`.

### 4.2. Example Timeline

Illustrative data:

| Time (GMT+7) | Source | Event |
|---|---|---|
| 09:15:00.000 | Client | Associated with AP-A |
| 09:15:00.200 | Packet probe | Gateway stops replying |
| 09:15:00.450 | WLAN | Reassociation to AP-B starts |
| 09:15:03.200 | WLAN | Auth/keys on AP-B complete |
| 09:15:03.450 | Packet probe | Gateway replies again |
| 09:15:05.100 | App | WebSocket heartbeat timeout |
| 09:15:05.600 | App | Begins reconnect |

This sequence **is consistent** with traffic dropping during an AP transition and the app reporting timeout slightly later. It does not yet prove whether packets dropped due to RF, 802.1X, a VLAN change, or the gateway. With periodic probes, the interval from last reply to first reply is only an **observation window**, not a millisecond-exact downtime measurement.

## 5. Hypothesis-Driven Isolation Workflow

**Step 1: Lock down symptoms.** Record which application fails (video call, SSH, VPN, WebSocket, API), error code, time, whether only while moving or also when stationary, and whether one machine or a driver/SSID/AP group is affected. Does Ethernet fail too? Recent WLAN, RADIUS, DHCP, VPN, firmware, or app changes are clues, not proven causes.

**Step 2: Pick controls.** Compare the moving failing machine across AP-A/AP-B against a stationary machine on the same service, the same device held stationary, or a different device/driver on the same SSID. Note differences in VPN, DNS, account, and protocol to avoid apples-to-oranges comparisons.

**Step 3: Collect logs without disturbing the fault.** Read BSSID/SSID, security state, IP/gateway loss times, client WLAN logs, and AP/controller logs. Do not restart adapters, delete Wi-Fi profiles, or change channels/APs over an unverified indicator.

**Step 4: Build the timeline.** Compute BSSID switch duration, packet loss window, time from first packet loss to app timeout, and time to app recovery. Compare against actual heartbeat/keepalive settings.

**Step 5: Check the first diverging hop.** Progress from radio/association → security → AP uplink/VLAN → IP/gateway/DNS/VPN → TCP/QUIC/TLS/HTTP. Collect additional logs/captures at that hop and compare with controls.

**Step 6: Verify the solution.** Once evidence justifies changing RF policy, FT, VLAN mobility, DHCP, or app timeouts via change control, test multiple roaming passes and other device groups on the same SSID. Success must be based on **users keeping sessions or recovering as expected**, not merely a "roam success" log entry.

## 6. Windows: Inspecting BSSID, Roaming, and WLAN Logs

On the affected Windows machine, run these read commands in PowerShell/CMD:

```powershell
# Current SSID, connected BSSID, channel, signal, and radio state
netsh wlan show interfaces

# Wi-Fi features and security modes supported by driver
netsh wlan show drivers

# Nearby BSSID list at measurement time
netsh wlan show networks mode=bssid

# IP address, gateway, DNS, and routes
Get-NetIPConfiguration
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
route print
```

`netsh wlan show interfaces` shows the **currently connected BSSID**, not BSSID history prior to the incident. Capture multiple timestamped samples or rely on AutoConfig/controller logs. The `Signal` field displays an OS-converted percentage and must not be assumed equal to dBm RSSI.

### 6.1. WLAN-AutoConfig Logs

```powershell
# Retrieve up to 100 recent events and timestamps on Windows
Get-WinEvent -LogName 'Microsoft-Windows-WLAN-AutoConfig/Operational' -MaxEvents 100 |
  Select-Object TimeCreated, Id, Message
```

Read the `Message` text of connect, disconnect, association, authentication, and driver-supplied reason events. Do not rely on Event ID alone, as logging varies by OS/driver. Logs may require read privileges or may have rotated; missing logs do not prove the client did not roam.

`netsh wlan show wlanreport` can **generate an HTML report** of connection history on the machine. Because this writes files and the report can contain internal SSIDs/BSSIDs, run it only if permitted by your organization's collection policy.

### 6.2. Verifying Gateway and Application

```powershell
# Simulated gateway and target in documentation
ping -n 4 10.20.30.1

# Test TCP/443 to real service when DNS is valid
Test-NetConnection -ComputerName app.internal.test -Port 443

# Actual TLS/HTTP; curl.exe avoids old PowerShell alias
curl.exe -v --connect-timeout 5 --max-time 15 https://app.internal.test/health
```

`ping` proves only that ICMP probes received replies—it does not test video/QUIC or WebSocket services. `Test-NetConnection` succeeding confirms a TCP handshake to the responding endpoint, not TLS/HTTP. A four-packet ping can miss brief outages of a few hundred milliseconds.

## 7. Linux: Viewing BSSID, Supplicant, and Kernel Logs

Replace `wlan0` with the actual interface (e.g., `wlp2s0`). Machines may manage Wi-Fi via NetworkManager, iwd, or wpa_supplicant; use commands matching the active service.

```bash
# Current frequency, BSSID, SSID, signal, and bitrate
iw dev wlan0 link

# Nearby networks and interface info (if NetworkManager is present)
nmcli device status
nmcli device wifi list ifname wlan0

# Addresses, routes, and neighbors
ip -br addr show dev wlan0
ip route
ip route get 10.20.30.1
ip neigh show dev wlan0
```

`iw dev wlan0 link` after a user reports an error is only an **instantaneous snapshot**; the client may have already settled on AP-B while the failure occurred earlier on AP-A.

### 7.1. Monitoring Wi-Fi Transitions and Logs

```bash
# Watch roaming / connection events (if supported by iw)
iw event -t

# NetworkManager log window on machines using this service
journalctl -u NetworkManager --since "2026-12-08 09:10:00" \
  --until "2026-12-08 09:20:00"
```

If using `iwd`, read `journalctl -u iwd`; for `wpa_supplicant` managed as a service, read `journalctl -u wpa_supplicant` when present. Driver logs may live in `journalctl -k`. Event names and verbosity vary by driver/distro; align timelines to the same timezone as the controller.

When `wpa_supplicant` exposes a control socket:

```bash
# Read-only connection and security status
wpa_cli -i wlan0 status
```

`wpa_state=COMPLETED` reflects WLAN security state per the supplicant, **not** that IP, routes, or Internet work. Events like `CTRL-EVENT-CONNECTED`, `CTRL-EVENT-DISCONNECTED`, `CTRL-EVENT-ASSOC-REJECT`, and EAP/FT events (if logged) help reveal what the client did. Never restart NetworkManager, delete profiles, flush leases, or toggle the radio before saving evidence, as those actions create new events that mask the original symptom.

## 8. Controller, AP, and RADIUS: Finding the Slow Step

Client logs describe only what **the client perceived**. AP/controller or RADIUS logs often give clearer visibility into association, keying, and policy. Vendors name fields differently; avoid comparing metrics without knowing definitions.

| Log group | Fields to capture | Isolation question |
|---|---|---|
| Association/reassociation | Client ID/MAC, SSID, BSSID, old/new AP, success/fail, timing | Did it actually switch BSS or reconnect to the same AP? |
| Security/802.1X/FT | EAP/RADIUS latency, reject, timeout, key cache, and FT state | Was the data drop in authentication/keying or elsewhere? |
| Deauth/disassoc | Sender, reason code, timestamp, AP/client logs | Did the client leave voluntarily or did AP/policy reject it? |
| Steering | BTM request/response, neighbor report, band steering, load | Did the client accept the AP's suggestion? |
| RF | RSSI, SNR, noise, retries, airtime, and channel utilization | Did radio quality drop before or after roaming? |
| Mobility/data path | VLAN, mobility anchor, IP, AP uplink, DHCP, policy | Did association finish while IP lost its path? |

Some `roam time` records measure from BTM request to reassociation; others measure from disconnect to key install. Never treat those numbers as **packet loss duration** without knowing how they are measured.

RSSI is received signal power in dBm: `-55 dBm` is typically stronger than `-75 dBm`, yet **good RSSI does not guarantee a good link**; interference, SNR, retries, airtime congestion, and uplink still apply. Client-seen signal can differ from AP-seen signal because radios and antennas differ on each side.

Reason codes in deauth/disassoc logs are **clues**, not instant proof that "the AP kicked the client." Clients can depart voluntarily, hit driver bugs, lose signal, or trigger controller policy. Correlate logs from both ends and identify who sent the frame.

## 9. Packet Capture: Observing Packets Beyond Connection Logs

### 9.1. Capture Location Determines Evidentiary Value

| Location | Visible | Insufficient to prove |
|---|---|---|
| Client IP interface | TCP retransmits, UDP, DHCP, ARP, ICMP, standard DNS | 802.11 management frames like roam, deauth |
| Monitor mode on right channel | Association, reassociation/deauth frames, BSSID, some radio retransmissions | Packets on AP-B if AP-B uses a different channel |
| AP/controller | RF/association/roaming, client state, and policy | Exact app timeout time without app logs |
| AP uplink/switch/gateway | VLAN, ARP/ND, IP/TCP/UDP behind AP | Direct radio cause |
| Server/proxy | Connections and HTTP/TLS request handling | Whether the client roamed |

Client captures normally reflect frames after the driver translates Wi-Fi into Ethernet/IP. Thus **not seeing reassociation in ordinary `tcpdump` does not mean no roaming happened**. Monitor-mode capture requires hardware support, the right channel, and proper authorization; avoid switching channels or enabling monitor mode on a production machine actively serving traffic.

### 9.2. Controlled Packet Capture Commands

```bash
# Observe packets to gateway or service port; select the right interface
sudo tcpdump -ni wlan0 \
  'arp or icmp or icmp6 or (udp port 53) or (tcp port 443) or (udp port 443)'
```

This filter can capture high volume; in real environments, restrict by IP/host, duration, and authorization. Avoid capturing/sharing payloads containing personal data, cookies, or tokens. HTTP/TLS/QUIC payloads are encrypted; DNS-over-HTTPS or DNS-over-TLS do not appear as traditional UDP/53 queries.

| IP/transport observation | Priority hypothesis | Next evidence |
|---|---|---|
| Clean TCP ACKs pre-roam, heavy retransmits during roam, ACKs resume post-roam | Data loss/delay inside BSS transition window | RF logs, EAP/FT, and AP/gateway captures |
| Source IP changes after roam | VLAN/subnet change or DHCP/mobility impacted session | Compare gateway, lease, VPN, and routes |
| Gateway ARP/NDP unanswered after associating with AP-B | VLAN/forwarding/uplink/gateway | AP and gateway captures, mobility policy |
| Gateway replies to ICMP yet HTTP 503 occurs | Service/proxy/backend returning error | Request ID, backend/proxy logs |
| UDP/443 drops while TCP/443 stays healthy | Possible QUIC/NAT/policy difference | QUIC logs and UDP/443 firewall policy |
| SYN without SYN-ACK on client side | Client receives no reply at capture point | Destination-side capture and bidirectional route check |

### 9.3. Timestamped Gateway Probes

If Linux uses an iputils `ping` supporting these flags:

```bash
# Probe gateway 100 times every 0.2 seconds; run only when authorized
ping -D -n -i 0.2 -c 100 10.20.30.1
```

Depending on version, `-D` prints timestamps for received replies; lost packets do not necessarily print separate timestamp lines. A gap without replies is a **sampling window**, not exact downtime if the interval is coarse. ICMP can be filtered/rate-limited; confirm with application TCP/UDP packets before concluding path loss.

## 10. Four Timeline Scenarios and Drawing Conclusions

### 10.1. Scenario A: Outage Aligns with Reassociation Window

**Simulated output, clocks normalized to GMT+7:**

```text
09:15:00.000  Client     Video call stable on AP-A
09:15:00.200  Client     Gateway stops replying, TCP/UDP show stall signs
09:15:00.450  WLAN       Client begins reassociation AP-A → AP-B
09:15:01.200  RADIUS     EAP/FT still waiting to finish
09:15:03.200  WLAN       Association and keys with AP-B succeed
09:15:03.450  Client     Gateway replies resume
09:15:05.100  App        WebSocket heartbeat timeout; call disconnects
09:15:05.600  App        Reconnect starts
```

This evidence **aligns in time** with the hypothesis that AP transition or authentication caused an outage exceeding the app's tolerance. However, packets began dropping **before** reassociation started, so RF degradation or congestion may have triggered the issue while roaming was the recovery response. Pinpointing exact root cause requires comparing radio retries/SNR and packet timestamps with EAP, controller, and gateway captures.

If across three walks, two exhibit a 2–3 second packet gap and app drops while a stationary machine has zero errors, that is useful experimental evidence. The sample size remains small; document trial count, controls, and clock uncertainty, and do not treat correlation as sole proof.

### 10.2. Scenario B: Fast Roaming, IP Change Is the Main Issue

```text
10:02:00.100  WLAN       Roam AP-A → AP-B, completes in ~250 ms
10:02:00.500  Client     Gateway still replies
10:02:01.500  DHCP       Client changes IP 10.20.30.25 → 10.20.40.25
10:02:01.700  VPN        Tunnel reconnects due to source network change
10:02:03.000  App        HTTP/2 stream reset, user re-authenticates
```

The brief radio gap does not explain the full app session loss. Verify **SSID-to-VLAN mapping**, mobility anchor/tunnel config, DHCP leases, routes, firewalls, and VPN policies before/after roaming. Some systems intentionally switch subnets; treat it as a fault only if contrary to design or causing unexpected session loss. IP changes can break existing TCP sockets or force VPN renegotiation, while impact on QUIC and apps depends on how endpoints/stacks handle path migration.

### 10.3. Scenario C: Application Fails Before the Client Roams

```text
14:20:00.000  App        Service upstream starts returning HTTP 503
14:20:01.000  Client     Gateway ping and TCP/443 to proxy still reply
14:20:02.000  WLAN       Roam AP-A → AP-B succeeds
14:20:02.300  Client     No noticeable packet gap at gateway
14:20:10.000  App        503 continues for stationary clients too
```

HTTP 503 appeared **before the roam** and affected the control group. This strongly points to proxy/upstream/application issues. Do not propose tuning roaming or 802.11r without WLAN symptoms matching the failure scope.

### 10.4. Scenario D: No Roaming, Poor RF

```text
15:00–15:05   Client     Remains attached to BSSID AP-A
15:02–15:04   AP         Retries and channel utilization spike
15:02:10      App        High jitter, choppy audio
15:03:00      Client     TCP/UDP still flowing, RTT and loss rise
```

This is an **RF quality** anomaly, not a roaming failure. Inspect interference, airtime, hidden nodes, channel, power, QoS, client count, driver, and AP uplink; compare with other clients on the same AP and an Ethernet machine. Root cause cannot be concluded from a single RSSI reading.

## 11. Evidence-Based Decision Table

| Confirmed observation | Priority hypothesis | What to measure next? |
|---|---|---|
| BSSID changed; packet gap aligns with long EAP/FT wait | Roam/security/RADIUS or RF | AP/AAA logs, reason codes, FT/EAP timing, and capture |
| Controller logs BTM request yet client never changes BSSID | Client declined/unsupported steering or chose another AP | BTM response, neighbor reports, client capabilities, RF |
| Signal/retries degraded **before** roaming | Coverage/interference/airtime or sticky client | Time-series RSSI/SNR/retries, AP and client controls |
| Association finishes, IP changes subnet or gateway | VLAN mapping/mobility/DHCP/VPN | VLAN/AP policy, leases, routes, tunnel logs |
| Client keeps IP yet gateway ARP/NDP gets no reply on AP-B | AP uplink, VLAN, mobility tunnel, or forwarding | AP/gateway captures, counters, VLAN/ACL |
| Gateway fine, only TCP/443 to one server times out | Routing/ACL/target TCP or return path | Two-sided SYN/SYN-ACK, firewall logs |
| TCP/TLS OK yet HTTP 401/403 | Auth/session/token/WAF | Request ID, token expiry, policy, and app logs |
| Clients across multiple APs receive HTTP 502/503/504 | Proxy/upstream/backend | Gateway/proxy logs, upstream health, and timeouts |
| Only one client model fails, other models on same AP work | Driver/client roaming/security compatibility | OS/driver version, profile, FT mode, control test |
| Many clients on one AP drop same second, AP uplink flaps | AP/switch/PoE/controller | Uplink counters, switch syslog, PoE alarms |
| No BSSID change, retries/loss rise during peak hours | RF congestion, airtime, QoS | Channel utilization, AP/client retries, load |
| Only HTTP/3/QUIC fails after switching APs | UDP/NAT/QUIC connection migration or app | QUIC logs, UDP 443 policy, pre/post IP |

This table suggests **next tests**. A network can suffer multiple issues simultaneously; cite evidence ruling out alternatives instead of forcing every symptom into one cause.

## 12. Common Reasoning Errors

1. **"Having a Wi-Fi icon means having Internet."** Association is only part of the path; IP, DHCP, DNS, routes, VPN, proxy, and servers can still fail.
2. **"Roam and call drop happened in the same minute, so roaming caused it."** You need higher-resolution timelines, synchronized logs, and packet-gap verification.
3. **"802.11r always prevents dropped calls."** FT optimizes only part of auth/keying; it cannot fix RF, uplinks, or app timeouts.
4. **"802.11v forces clients onto the new AP."** BTM is usually a suggestion; final behavior rests with the client/policy.
5. **"RSSI -55 dBm means Wi-Fi is definitely good."** Strong signal can still suffer interference, queuing/retries, poor bandwidth, and high latency.
6. **"No pings dropped, so the app cannot drop."** ICMP differs in protocol, priority, and timeout; coarse sampling misses brief outages.
7. **"A deauth line proves the AP actively kicked the client."** Check sender, reason code, client driver, and surrounding events.
8. **"No roaming frames in client tcpdump means no roaming occurred."** Host IP captures normally miss 802.11 management frames.
9. **"When the app logged timeout is when the first packet dropped."** Heartbeats and retries delay failure reporting.
10. **"IP changed after roaming so the AP is misconfigured."** L3 mobility or per-SSID/VLAN designs exist; verify expected design first.
11. **"Reboot the AP to reproduce faster."** Rebooting creates a fresh outage, hits other users, and erases clues; run only under approved testing.
12. **"Roam complete means every app has recovered."** Association confirms only WLAN state; IP paths, VPN, and sessions may still be down.
13. **"800 ms roaming definitely drops apps."** Impact depends on buffers, heartbeats, RTCP/QUIC/TCP recovery, and how time was measured.
14. **"Many clients on one AP dropped together, so they all roamed."** Shared AP uplink, PoE, controller, or DHCP can drop everyone simultaneously.
15. **"No new WLAN logs means the network had no fault."** Events may be dropped, rotated, permission-restricted, or incomplete; gather additional controls.

## 13. Practice: Merging Three Log Types During a Shift

**Simulated context:** LAP-17 is on `Corp-WiFi` and walks from AP-A (BSSID `02:11:22:33:44:01`, channel 36) to AP-B (`02:11:22:33:44:02`, channel 44). An online call drops mid-hallway. Another laptop sitting still under AP-A has no error.

### 13.1. Pre-Reproduction Collection Sheet

Record date, time, and timezone for client/controller, RADIUS, and application; check NTP sync. Collect OS/driver version and security mode; capture BSSID, channel, signal, IP/gateway/VLAN before and after. Save AP/AAA logs, app heartbeat/reconnect logs, client packets, and gateway packets if needed. Repeat several walks through the failing zone; record which passes lost sessions and which did not.

### 13.2. Illustrative Dataset

```text
09:42:10.000   Client       Using BSSID AP-A
09:42:10.300   AP-A         RSSI/SNR worsening, retries rising
09:42:11.100   Client       Last gateway probe answered
09:42:11.400   Controller   BTM request steering toward AP-B
09:42:13.800   Controller   Reassociation AP-B and keys complete
09:42:14.000   Client       Gateway replies resume
09:42:14.900   App          Video call disconnect: heartbeat timeout
09:42:15.600   App          Reconnect succeeds
```

**Observation:** the packet gap aligns with the AP switch, and RF had already degraded **before** the BTM event. Do not blame BTM unless packets are proven to drop after policy intervention.

**Three distinguishable hypotheses:**

- **H1: RF degraded prior to roam.** Inspect RSSI/SNR, retries, airtime, last-good packet, and roam start time.
- **H2: Slow FT/EAP/reassociation.** Inspect keying timestamps, RADIUS response, client capabilities, and control roams.
- **H3: IP forwarding/AP-B differs from AP-A.** Compare IP/gateway/VLAN, ARP/ND, policies, and captures on AP-B and uplink.

If only the app disconnect log exists, **collect more evidence** rather than ranking H1/H2/H3 by gut feeling.

### 13.3. Writing a Conclusion with Confidence Bounds

Appropriate conclusion example:

> In two of three test walks under matching conditions, LAP-17 experienced a ~2–3 second gateway reply gap around transitioning from AP-A to AP-B. The application logged a heartbeat timeout afterward. The controller reported completed reassociation, yet logs are insufficient to separate scan duration, RF loss, FT/EAP, and forwarding updates. There is basis to suspect the WLAN gap contributed to the app drop; there is not yet enough evidence to decide which setting to change. Next steps are correlating AP/RADIUS logs and gateway-side captures while comparing against a stationary client.

Once root cause is proven and a change is approved, test **multiple real roaming passes**, packet gap duration, call retention, and other device groups on the same SSID. One ping or one `roam success` log is insufficient to close an incident.

## 14. Another Scenario: VPN Loses 12 Seconds Despite a 400 ms Radio Roam

**Simulated context:** a laptop switches APs on the same VLAN, keeping IP `10.20.30.25`. Gateway probes show a ~0.4 second gap, yet the VPN spends 12 seconds reconnecting and a SaaS app logs the user out.

Here you must separate **radio non-transmission time** from **VPN/application recovery time**. Inspect tunnel keepalive/DPD, IKE/TLS reconnect, post-event routes, and DNS; check app session/cookies and proxy logs. A brief gap can **trigger** lengthy timeout/reconnect cycles, yet you cannot label the full 12 seconds "roaming time."

Useful control: test internal LAN functions over Wi-Fi on the same laptop while the VPN is down; if policy permits, compare apps with and without the VPN path. Never turn off VPN or weaken protections just to make test numbers look prettier.

## 15. Roaming Incident Report Template

| Field | Example entry |
|---|---|
| Incident / timestamp | INC-WIFI-014, 2026-12-08 09:42 GMT+7 (simulated) |
| Client / OS / driver | LAP-17, actual version measured on host |
| SSID / old → new BSSID | Corp-WiFi, `02:11:22:33:44:01` → `02:11:22:33:44:02` |
| AP/radio/channel | AP-A ch36 → AP-B ch44, 5 GHz |
| Pre/post IP/gateway/VLAN | `10.20.30.25`, `10.20.30.1`, VLAN30, unchanged |
| WLAN milestones | BTM 09:42:11.400; keys complete 09:42:13.800 |
| Data milestones | Observed gateway gap ~2–3 seconds |
| Application milestones | Video call timeout 09:42:14.900, reconnect afterward |
| Time sync | Verified UTC/GMT+7; unknown skew must be stated explicitly |
| Control | Stationary laptop on AP-A maintained the call |
| Hypothesis | RF/roam or security caused gap exceeding heartbeat |
| Missing data | Breakdown of EAP/FT timing, pre-roam RF, gateway packets |
| Next test | Collect logs/captures during walks under identical conditions |
| Closure criteria | App keeps session across roams; other client groups undegraded |

When sharing reports, protect MAC/BSSIDs, internal SSIDs, user identities, accounts, tokens, and payloads per organizational policy. Retain necessary milestones, IP/ports, and session IDs to substantiate hypotheses without over-collecting.

## 16. Practice Exercises with Answers

**Exercise A.** The controller logs `roam complete` at 09:15:02, and the app logs a WebSocket timeout at 09:15:07. Can you conclude roaming took 5 seconds?

*Answer:* No. That is the gap between two logged events; the app may detect timeouts late. You need roam start, key completion, last/first packet times, and heartbeat thresholds.

**Exercise B.** After switching APs, a client changes from `10.20.30.25` to `10.20.40.25` and VPN reconnects. What do you check first?

*Answer:* SSID/VLAN policy, mobility tunnels, DHCP, gateway, IP, routes, and VPN logs before/after; verify whether the subnet change matches design.

**Exercise C.** The controller logged a BTM request yet the BSSID did not change. Can you conclude the AP's roam request failed?

*Answer:* Not yet. The client may have declined, lacked support, not met RF thresholds, or picked a better AP. Inspect the BTM response and client capabilities.

**Exercise D.** Windows logs many roams yet no application fails. Should you disable 802.11r to stop roaming?

*Answer:* No. Normal roaming maintains coverage; do not alter security mechanisms without evidence of a fault. Monitor outage duration, frequency, and user needs.

**Exercise E.** The client keeps its BSSID, retries rise, and audio stutters when many people use the AP.

*Answer:* There is no evidence of roaming. Investigate channel utilization/airtime, interference, QoS, AP uplink, and drivers, and compare with wired Ethernet.

**Exercise F.** The controller logs deauth right before the app drops; is that enough to conclude the AP actively kicked the client?

*Answer:* No. You need message sender, reason code, client logs, radio stats, and full policy; the event may result from the client roaming on its own.

**Exercise G.** Clients across multiple APs receive HTTP 503, gateway ping is fine, and only one device is walking between APs.

*Answer:* Prioritize proxy/backend/service, request IDs, and health checks; one client roaming does not explain multi-AP scope.

**Exercise H.** Client and controller clocks differ by 4 seconds while the measured packet gap is only 1 second.

*Answer:* You cannot yet use log order to infer causation. Synchronize or correct for clock skew, or rely on shared events/captures with reliable timestamps.

## 17. Diagnostic Completion Checklist

- [ ] Recorded **specific application**, error message, timestamp, and affected devices/groups.
- [ ] Captured SSID, old/new BSSIDs, AP/radio/channel, and actual transition time.
- [ ] Distinguished association loss, 802.1X/EAP/FT, VLAN/IP changes, and app session drops.
- [ ] Collected client logs and AP/controller logs in the same window; RADIUS if relevant.
- [ ] Synchronized timestamps, timezones, clock skew, and how each log records events.
- [ ] Measured actual **IP/transport data loss** duration rather than relying solely on "Connected" status.
- [ ] Checked pre/post roam: IP, gateway, ARP/NDP, DHCP, DNS, VPN, and routes where needed.
- [ ] Included a stationary control or different path/driver/AP, documenting test conditions.
- [ ] Collected app logs for heartbeats, timeouts, reconnects, and TCP/QUIC/TLS/HTTP if relevant.
- [ ] Separated **roaming causing interruption** from RF degrading pre-roam and unrelated backend errors.
- [ ] Any RF, FT, steering, mobility, or app timeout changes are evidence-based and re-tested post-change.
- [ ] Closed only when **users retain or recover sessions as expected** across walks and other client groups remain unaffected.

**Key takeaway:** Correlating roaming with application disconnects is a problem of **causation across time and network layers**. Align pre/post BSSIDs, the actual packet-loss interval, when auth/IP recovered, and application timeout rules. A roam event may be the cause, a reaction to poor RF, or merely a coincidence near a backend failure. Measurement and controls determine the right fix.
