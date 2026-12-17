# Capturing Events and Evidence Before Resetting Network Configuration

## 1. Scenario: Resetting Fixed the Symptom, Yet the Root Cause Vanished

A Windows 11 employee experiences intermittent failures accessing `https://api.example.test/health` while VPN is connected. Support wants to immediately run:

~~~powershell
ipconfig /flushdns
netsh winsock reset
netsh int ip reset
~~~

and reboot the machine. If the error temporarily clears, the team no longer knows which DNS/NRPT policy the client used beforehand, whether it received a bad DHCP lease, whether TCP SYN was blocked at VPN or firewall, whether proxy/PAC shifted, or whether Wi-Fi had just roamed off an AP. Resetting can destroy the exact state **needed for analysis**; the symptom vanishing after a reset **is not proof of root cause**.

This lesson belongs to the **Windows Diagnostics** chapter of the `NETWORK_TROUBLESHOOTING` module: practice defining symptoms and impact scope, then inspecting DNS, IP, routing, TCP, TLS, and HTTP through measurements, packet captures, and logs before guessing configuration edits.

### Learning Objectives

1. Build a **pre-intervention evidence bundle**: timestamps, IP/DHCP, DNS/cache, routes/interfaces, sockets/processes, proxy/VPN/Wi-Fi, Event Viewer, and application logs.
2. Use PowerShell, `ipconfig`, `route`, `netsh`, `Test-NetConnection`, `Resolve-DnsName`, `Get-WinEvent`, and `curl.exe` to observe without mutating network state.
3. Locate failures along DNS → IP/route → TCP → TLS → HTTP; distinguish client, VPN, Wi-Fi, firewall, proxy, and endpoint faults.
4. Select appropriate state snapshots, Windows event histories, or ETW/packet traces and recognize each source's limits.
5. Understand what flushing DNS cache, releasing/renewing DHCP, toggling adapters, Winsock/IP stack resets, or Network Reset destroy and disrupt.
6. Write timelines, falsifiable hypotheses, pick one approved change, and compare before/after metrics.
7. Preserve original artifacts, minimize sensitive data collection, and hand off a report verifiable by another team.

> **Safety:** `api.example.test` and addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are documentation examples, not assumed active endpoints. Mutating commands in this lesson are **solely for recognition and planning**—never run them unapproved on production. Collect event logs/PCAPs only on authorized devices and store them securely. Never clear event history or disable endpoint protection “to test the network”.

## 2. Nature of Evidence: Snapshots, History, Traces, and Application Logs

Do not confuse these sources:

- **Current state snapshot:** IP addresses, DHCP leases, DNS servers, route metrics, adapters, connection profiles, and TCP sessions. These can change immediately after a reconnect, renew, or reset.
- **Event history:** events recorded by Windows networking, drivers, DHCP Client, WLAN AutoConfig, VPN clients, or apps. Logs have retention limits, may be disabled, or lack fine-grained detail.
- **ETW/packet capture:** tracks packets or network events starting when the trace **was enabled**; cannot reconstruct traffic from before tracing began.
- **Application, VPN, proxy, and backend logs:** request IDs, error codes, upstream timings, policy denies; enable cross-device correlation.

| Premature change | Data likely altered or lost | Operational consequence |
| --- | --- | --- |
| `ipconfig /flushdns` | Positive/negative DNS cache entries, remaining TTLs | Forces fresh resolution, potentially masking fault temporarily |
| `ipconfig /release` and `/renew` | Old IP lease, DHCP options, DNS/gateway | Disrupts device; can sever remote support access |
| Disable/Enable adapter | Association, link state, TCP sessions, metrics | Drops Wi-Fi/VPN and active application connections |
| `netsh winsock reset` | Winsock catalog/protocol provider state | May require reboot; can impact agents/VPNs |
| `netsh int ip reset` | TCP/IP stack and certain IP settings | Depends on OS build; requires recovery/rollback |
| Network Reset in Settings | Network adapter/component configurations | Broad disruption; may require reconfiguring VPNs |
| Reboot | Volatile sockets/drivers/queues/caches/temp traces | Destroys reproduction conditions and active sessions |
| Clear Event Viewer logs | Historical records and event chronology | Degrades investigation and audit trail |

**Note:** Exact scope of each operation depends on Windows build, drivers, security agents, VPNs, and Group Policy/MDM. Never assume “this reset wipes all configs” or “this reset is 100% harmless”.

### 2.1. Decision flowchart

~~~mermaid
flowchart TD
    A["User reports network loss / DNS error / HTTPS timeout"] --> B["Record exact symptom, scope, time, and impact"]
    B --> C["Read-only snapshot: adapters, IPs, routes, DNS, sockets"]
    C --> D["Correlate event logs + VPN/Wi-Fi + application"]
    D --> E{"Need trace during reproduction?"}
    E -->|Yes, authorized| F["Run bounded ETW/packet capture then stop"]
    E -->|No| G["Isolate DNS/IP/TCP/TLS/HTTP"]
    F --> G
    G --> H["Form H1/H2 and falsifying tests"]
    H --> I{"Intervention has approval and rollback?"}
    I -->|No| J["Report limits; continue observing"]
    I -->|Yes| K["Change one variable under control"]
    K --> L["Re-measure, document conclusion, archive evidence"]
~~~

Not every outage allows lengthy investigation before recovery. During emergencies, capture **minimum viable evidence**, document which steps were skipped and why, who approved, and the exact intervention timestamp. For suspected security incidents, prioritize security/forensics procedures because reboots/resets destroy volatile evidence.

## 3. Chain of Custody and Privacy

### 3.1. Record exact timestamps, not just “failed this morning”

An intake ticket should capture:

~~~text
Ticket INC-xxxx; reporter and collector:
Local time + timezone, UTC timestamp:
First seen / last known good / latest reproduction:
Host, OS build, last boot time, user session/remote support method:
Network type Ethernet/Wi-Fi/VPN/VM; network location:
App and version; real hostname/IP:port, IPv4/IPv6:
Verbatim error, HTTP/gRPC status, request/trace ID if available:
Scope: one app, one host, one site, many users:
Operational impact and trigger conditions (load, VPN, roaming):
Actions already tried: flush, renew, reboot, updates, policy:
Collection authorization, storage path, retention, fields to redact:
~~~

If clocks across client, VPN gateway, DNS server, and backend lack a shared time reference, never align them as simultaneous events purely from printed strings. Record clock/timezone and known skew; **never change a machine's clock to make logs look aligned**.

### 3.2. Originals and analysis copies

Store authorized EVTX/ETL/PCAP/raw outputs in access-controlled storage. Create redacted copies for attaching to tickets. Exported files can be integrity-checked via SHA-256:

~~~powershell
# Run only once the file is validly exported into secure storage
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\SecureEvidence\client-system.evtx'
~~~

Hashing verifies the file **was not altered after the hash timestamp**; it does not prove logs have accurate clocks, zero gaps, or no pre-collection tampering. Record tool, log source, collector, and export time.

### 3.3. Minimize collection and limit data exposure

`ipconfig /all` can expose DNS IPs, MACs, and domains; `Get-NetTCPConnection` exposes internal remote IPs; proxy PAC URLs, SSID/BSSIDs, and VPN gateways can be sensitive. Traces can capture DNS names, cookies, tokens, Authorization headers, or plaintext payloads of unrelated services. **Never export VPN private keys, Wi-Fi passwords, or credentials.** Never upload raw traces to external public sites, and never attach unredacted security logs to public tickets.

## 4. First-Five-Minutes Snapshot Bundle: Clock, OS, Adapters, IPs

### 4.1. Timestamps and Windows build

~~~powershell
# Read-only commands; offset-aware local/UTC timestamps
[DateTimeOffset]::Now.ToString('o')
[DateTimeOffset]::UtcNow.ToString('o')
Get-TimeZone

# OS version and recent boot time
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, LastBootUpTime
$PSVersionTable.PSVersion

# Windows Time source and status when authorized
w32tm /query /status
~~~

`LastBootUpTime` helps correlate “disappeared after reboot” claims with logs, though it does not prove cause. `w32tm` shows time-source info, not absolute accuracy guarantees. Read time status without altering time services or sources during evidence gathering.

### 4.2. Interfaces, IPs, DHCP, connection profiles

~~~powershell
# Includes virtual/hidden adapters where supported by Windows
Get-NetAdapter -IncludeHidden |
  Select-Object Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed, MacAddress

Get-NetIPConfiguration -Detailed

Get-NetIPAddress |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, IPAddress, PrefixLength, PrefixOrigin, SuffixOrigin, AddressState

Get-NetIPInterface |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ConnectionState, Dhcp, InterfaceMetric, NlMtu

Get-NetConnectionProfile

# Read legacy network state; DO NOT release/renew at this step
ipconfig /all
~~~

Save **`InterfaceIndex`, IP family, prefix, gateway, DHCP enabled, DNS, metric, and link state** for the exact interface. A machine may hold Ethernet, Wi-Fi, Hyper-V `vEthernet`, WSL, VPN TAP/TUN, and security adapters; never pick an interface purely because its name starts with “Ethernet”.

### 4.3. Routes, neighbor table, counters

~~~powershell
Get-NetRoute | Sort-Object InterfaceIndex, DestinationPrefix |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric, PolicyStore

route print -4
route print -6

Get-NetNeighbor |
  Select-Object InterfaceIndex, IPAddress, LinkLayerAddress, State

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedUnicastPackets, SentUnicastPackets, ReceivedDiscardedPackets, OutboundDiscardedPackets
~~~

Some counters are absent on specific drivers/builds or accounted differently; null **does not equal 0**. To see whether discards rise during failures, take **Snapshot 1 and Snapshot 2** across a known interval on the same adapter and compute deltas. Cumulative counters since boot do not by themselves explain a brand-new outage.

### 4.4. APIPA address example before renewing

~~~text
Adapter: CorpWiFi (InterfaceIndex 19)
IPv4: 169.254.42.11/16
DHCP enabled: Yes
Default gateway: none
DNS servers: missing/unexpected
Wi-Fi association: connected
~~~

This is evidence of **no valid DHCP configuration on that interface at measurement time**; causes include DHCP server/relay, VLAN/AP, lease renewal, NIC driver, policy, or L2 link. If renewing assigns `10.40.7.123`, the original state is gone. Collect **DHCP/WLAN event history** concurrently before renewing, and never conclude “DHCP server dead” solely from `169.254`.

## 5. Wi-Fi, VPN, Hyper-V/WSL, and Multiple Network Egresses

### 5.1. Adapter Up does not prove the app works

~~~powershell
Get-NetAdapter -IncludeHidden |
  Sort-Object InterfaceIndex |
  Format-Table Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed -AutoSize

Get-NetAdapter |
  Select-Object Name, DriverVersion, DriverDate, DriverFileName
~~~

`Status=Up` reflects link-level state and driver visibility; it **does not prove** DNS, TCP/443, TLS, HTTP, or proxy health. The machine may route VPN traffic through a different adapter than the Wi-Fi card the operator just pinged.

### 5.2. Wi-Fi data before disabling/enabling the card

~~~powershell
netsh wlan show interfaces
netsh wlan show profiles
~~~

Note SSID, BSSID, signal, channel/band, association, authentication, roam timestamps, and driver events. Profile names can be sensitive; never export cleartext Wi-Fi keys. Avoid `netsh wlan delete profile` or “Forget network” before preserving evidence and a reconnection plan.

### 5.3. VPN and split tunneling

~~~powershell
# Covers Windows-managed VPN profiles only
Get-VpnConnection

# Check default routes and interface DNS servers/metrics
Get-NetRoute | Where-Object DestinationPrefix -in '0.0.0.0/0', '::/0'
Get-DnsClientServerAddress
~~~

`Get-VpnConnection` does not necessarily display third-party VPN agents. For corporate VPN clients, gather **adapter status, agent logs, route/split-DNS policies, and tunnel up/down timestamps** from supported tools. Never dump saved credentials, VPN keys, or confidential configs into tickets.

### 5.4. Windows host differs from WSL2/VM contexts

Windows can run `vEthernet` and NAT/virtual switches; apps inside WSL2 or VMs run separate network stacks, resolvers, and routes. Host `Get-NetIPConfiguration` **does not describe** guest namespaces/routes. Packets at a guest `veth`/virtual adapter and host physical NIC may be captured twice, sometimes pre-/post-NAT or encapsulation—never double-count them as two HTTP requests.

### 5.5. Route metrics require checking the exact destination

~~~text
0.0.0.0/0 via 192.0.2.1 ifIndex 19 Wi-Fi interfaceMetric 40
0.0.0.0/0 via 10.30.0.1 ifIndex 42 VPN  interfaceMetric 10
10.40.0.0/16 via VPN ifIndex 42
~~~

Routing uses **longest-prefix match** alongside route/interface metrics, address family, and policies/source rules. A specific `/16` route beats another default route. **Do not infer solely from the “VPN Connected” label**; obtain the real backend IP the app targets and the route to that IP within the active time window.

## 6. DNS: Capture Cache/NRPT/Split DNS Before Flushing

### 6.1. Snapshot intact DNS state

~~~powershell
Get-DnsClientServerAddress |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses

Get-DnsClient |
  Select-Object InterfaceAlias, InterfaceIndex, ConnectionSpecificSuffix, RegisterThisConnectionsAddress

Get-DnsClientCache

# Legacy read-only cache view
ipconfig /displaydns

# If cmdlet/module supported, inspect Name Resolution Policy Table
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientCache` may miss DNS lookups made by browsers using Secure DNS/DoH, apps with private caches, or proxies resolving remotely. TTLs may expire while you investigate. **Capture the cache before running `ipconfig /flushdns`**, especially negative cache entries and split-DNS names. Never fabricate a pre-flush cache snapshot after flushing has already occurred.

### 6.2. Querying A/AAAA and specific servers

~~~powershell
# Run only with authorized names and servers in permitted environments
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Resolve-DnsName -Name api.example.test -Type A -Server 192.0.2.53

nslookup api.example.test
~~~

`Resolve-DnsName -Server`/`nslookup` may bypass the app's hosts/NSS/cache/NRPT/proxy path. NXDOMAIN from public DNS does not disprove a private name in VPN split DNS. Correlate **queried server, record type, response code, search suffix, timestamp, VPN state, and actual remote IP**.

### 6.3. Why VPN reconnects easily alter DNS

~~~text
10:00 VPN on:
  private api.example.test -> 10.40.9.20
  corporate DNS/NRPT selects internal resolver

10:05 VPN disconnect:
  app may use cached IP, public DNS, or error

10:06 VPN reconnect:
  DNS server/route/NRPT state or app cache may differ
~~~

Simply flushing cache can temporarily mask or expose the symptom without proving VPN split DNS is healthy. Capture the VPN timeline and resolver context **first**, then test individual hypotheses.


## 7. Checking Routes, TCP Sessions, and Paths: From “Won't Open” to a Specific Hop

### 7.1. Identify the real endpoint, not just the FQDN

A hostname can return IPv4/IPv6, rotating CDN edges, or be forwarded via a proxy. To isolate, record **actual remote IP:port, source IP/interface, protocol, and time window**, along with VPN state. Pinging a gateway does not test the TCP path to a backend.

~~~powershell
# Replace illustrative hostname with authorized real hostname
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# Read full route tables by address family without editing config
route print -4
route print -6

# Use an appropriate test target if ICMP/path verification is needed
ping -4 -n 8 203.0.113.30
tracert -d 203.0.113.30
~~~

`Test-NetConnection -Port` tests TCP connection (per tool semantics), **not TLS certificates, HTTP Host, proxies, or application backend health**. Windows `ping -n` specifies **packet count**, unlike Linux `ping -n` which selects numeric output. ICMP can be rate-limited/deprioritized, so missing replies at an intermediate hop in ping/`tracert` do not prove transit packet loss.

### 7.2. TCP states linked to owning processes

~~~powershell
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Convenient cross-check with PIDs; does not attach request IDs
netstat -ano
~~~

A `SynSent` snapshot can miss very brief connection failures, or show unrelated apps simultaneously. Use PID/process identity, timestamps, remote tuples, and app logs to correlate accurately. An HTTP client behind a proxy has the **proxy** as its TCP remote peer, not the origin server; never treat the direct origin route as the app's route.

### 7.3. Distinguishing failures before and after the TCP handshake

| Evidence | Next check to prioritize | What CANNOT be concluded yet |
| --- | --- | --- |
| DNS query fails / NXDOMAIN | Resolver, VPN NRPT, cache, DoH, split DNS | Server TCP is down |
| IP lacks default/specific route | DHCP/IP, family routing, VPN metric | Backend firewall drops packets |
| SYN sent yet no SYN-ACK | ACLs, return path, NAT, server backlog, capture filter | Only server or only client is at fault |
| RST immediately after SYN | Port/listener, policy reject, LB/proxy RST | Packet loss |
| TCP Established, TLS alert | SNI, cert, TLS version, mTLS, proxy | Windows IP route is wrong |
| HTTP 401/403 | Auth/policy/app | Resetting Winsock will fix it |
| HTTP 502/504 | Proxy upstream/backends, proxy's own DNS, timeouts | Laptop DNS is definitely wrong |
| High p99 RTT on Wi-Fi roam | Radio/driver/queues/QoS | DNS is the sole cause |

### 7.4. Port probes do not replace application tests

An endpoint on 443 can accept TCP yet fail the TLS handshake on wrong SNI. HTTP/2 gRPC multiplexes streams and can hit deadlines even while TCP remains Established. Once TCP succeeds, inspect TLS/HTTP/app logs instead of blaming “Network Reset”.

## 8. Proxies, TLS, HTTP, and Browsers: Evidence Outside the IP Stack

### 8.1. WinHTTP and user proxies differ

~~~powershell
# WinHTTP system/service proxy (depends on application)
netsh winhttp show proxy

# Per-user Internet Settings; may expose PAC URL so store securely
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' |
  Select-Object ProxyEnable, ProxyServer, AutoConfigURL
~~~

A service may use WinHTTP, browsers use user proxy/PAC, VPN clients inject extensions/proxies, and apps use `HTTPS_PROXY`/`NO_PROXY` or proxy-side DNS. **Never claim `netsh winhttp show proxy` returning Direct access means no app uses a proxy.**

Before running `netsh winhttp reset proxy`, confirm whether the target app uses WinHTTP or another mechanism, check GPO/MDM control, and prepare a rollback plan.

### 8.2. cURL measures phase milestones, not OWD

~~~powershell
# Use curl.exe rather than the PowerShell alias; URL is illustrative only
curl.exe --connect-timeout 3 --max-time 12 -sS -o NUL -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' 'https://api.example.test/health'
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are typically **cumulative timestamps from transfer start** (seconds), **not independent durations to add together**. HTTP/2 connection reuse, TLS resumption, proxies, or HTTP/3 alter phase semantics. `curl.exe` probes may bypass the real app's browser proxy, cookies, or corporate trust.

To test a specific destination IP while preserving HTTPS Host/SNI against an authorized endpoint:

~~~powershell
curl.exe --resolve 'api.example.test:443:203.0.113.30' --connect-timeout 3 --max-time 12 -sS -o NUL -w 'remote=%{remote_ip} code=%{http_code} total=%{time_total}\n' 'https://api.example.test/health'
~~~

Never use `-k` to skip certificate validation as a “network fix”. Certificate mismatches are **TLS/SNI/trust evidence** to preserve, not errors to ignore. Never paste `curl -v` output containing Authorization/Cookie tokens into unsecured tickets.

### 8.3. Chrome/Edge, browsers, and apps have distinct resolvers

Browsers may run Secure DNS/DoH, private DNS caches, service workers, HTTP/3/QUIC, PAC/proxies, and session reuse. Windows `Get-DnsClientCache` may omit browser lookups. If the browser fails while `Resolve-DnsName` passes, inspect **organization-approved browser network diagnostics**, proxy logs, and actual remote connections rather than assuming Windows DNS Client cache is broken.

### 8.4. Record HTTPS status codes verbatim

| State | Suggested meaning | Next check |
| --- | --- | --- |
| TLS certificate verify failure | Trust chain, clock/cert validity, TLS interception, SNI | Cert chain, proxy/security agent, time source |
| TLS handshake reset | TLS policy/cipher/version, mTLS, firewall/proxy | Client/server TLS logs, handshake capture |
| HTTP 301/302 loop | Redirect logic, proxy, cookies, scheme | Redacted Location headers, server logs |
| HTTP 401/403 | Auth, identity, policy, WAF | Request ID, auth logs |
| HTTP 408/504 | Request/proxy timeout, upstream delay | Upstream timing, TCP RTT/loss, backend logs |
| HTTP 502 | Gateway/backend upstream connect/TLS/HTTP failure | Proxy upstream logs and endpoint trace |
| gRPC `DeadlineExceeded` | End-to-end RPC deadline, queue/retry/flow control | gRPC request trace, server status, HTTP/2 |
| TCP connect refused | RST/no listener/policy | Port/listener, LB state, wire evidence |

**Preserve verbatim error text** and timestamps before resetting, because a UI “network error” can actually be a TLS cert error, captive portal, auth error, or backend status.

## 9. Event Viewer: Finding the Right Channels and Slicing the Time Window

### 9.1. What do event logs answer?

Event Viewer / Windows Event Logs can record:

- NIC driver link resets, hardware warnings, device power/sleep transitions.
- Wi-Fi connect/roam/disconnect and authentication failures.
- DHCP Client lease attempts/renews/declines/timeouts.
- DNS Client resolver warnings when the channel is enabled.
- VPN/RAS/WinHTTP or service-specific failures (varies by Windows and software).
- TCP/IP stack, Windows Filtering Platform, and firewall/audit events **when providers/logs are enabled**.
- Service lifecycles, system reboots, time adjustments, patch/driver installs.

**Not every DNS query or TCP drop emits an Event Viewer entry.** Channels may be disabled, ETW providers may emit only during active sessions, and audit policies may be off; “no events seen” does not mean “no error occurred”.

### 9.2. Discover available channels instead of hardcoding names

~~~powershell
# List log/channels only; * is a wildcard pattern
Get-WinEvent -ListLog '*DNS*'
Get-WinEvent -ListLog '*Dhcp*'
Get-WinEvent -ListLog '*WLAN*'
Get-WinEvent -ListLog '*Network*'

# Check metadata of logs guaranteed on standard hosts
Get-WinEvent -ListLog 'System'
Get-WinEvent -ListLog 'Application'
~~~

Channels like `Microsoft-Windows-DNS-Client/Operational`, `Microsoft-Windows-WLAN-AutoConfig/Operational`, or `Microsoft-Windows-Dhcp-Client/Admin` exist on certain versions, yet **are not guaranteed present, enabled, or populated on every host**. Check `IsEnabled`, `RecordCount`, and read permissions; if a channel does not exist, do not report “Windows had zero DNS errors”.

### 9.3. Extract a time window with PowerShell

~~~powershell
# Example: read the last 2 hours in System, capped by event count
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -MaxEvents 200 |
  Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, RecordId, Message
~~~

This command is **read-only**, and capping at 200 events can miss relevant records on chatty hosts. During a real incident, narrow by provider/Event IDs **after discovery** and capture completely around the failure window rather than truncating arbitrarily and claiming no events existed.

Once a channel is confirmed present:

~~~powershell
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-DNS-Client/Operational'; StartTime=$since} -MaxEvents 200 |
  Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, RecordId, Message
~~~

An **`Event ID` is meaningful only together with `ProviderName` + `Channel` + OS/build**. The same numeric ID across two providers can mean completely different things, nor are semantics guaranteed identical across all Windows releases.

### 9.4. Export original EVTX before resetting or log rotation

With authorization, an existing directory, and adequate disk space:

~~~powershell
# CREATES evidence files: example only; do not run without permission/secure storage
wevtutil epl System 'C:\SecureEvidence\System-before.evtx'
wevtutil epl Application 'C:\SecureEvidence\Application-before.evtx'

# Only after verifying the channel name exists on the target host
wevtutil epl 'Microsoft-Windows-DNS-Client/Operational' 'C:\SecureEvidence\DNSClient-before.evtx'
~~~

`wevtutil epl` **exports a copy** of the log without deleting the source. Conversely, `wevtutil cl` **clears the log**—never use it during evidence preservation. If export fails due to permissions, log the blocker and ask an authorized team rather than weakening audit security.

### 9.5. Log policies, missing data, and Security/WFP

Some firewall/WFP drop logs appear only when matching audit policy is enabled; seeing zero 5152/5157 events on another host is normal. Never turn on verbose host-wide logging “just once to try” without evaluating CPU, disk, and privacy impact. When WFP/EDR/Defender for Endpoint blocks flows, **centralized security logs** from security ops may be required rather than local events.

## 10. Building a Timeline: Aligning Event Logs and Packet/App Events

Hypothetical data example:

~~~text
09:58:22+07:00  WLAN event: device roamed AP A -> AP B
09:58:23+07:00  DHCP Client: renewal attempt / no expected reply
09:58:24+07:00  ipconfig snapshot: IPv4 169.254.x.x, no gateway
09:58:26+07:00  App error: connect to api.example.test:443 fails
09:59:03+07:00  WLAN re-association successful
09:59:05+07:00  DHCP new lease and gateway assigned
09:59:06+07:00  HTTPS success on same URL
~~~

If real logs/counters match this sequence, the **Wi-Fi association/roam + DHCP state** hypothesis is much stronger than “Winsock broken”. Still verify the right adapter, server metrics, and timestamps; log sequence alone **does not automatically prove causality**.

### 10.1. Columns to include in a timeline

| Time (offset-aware) | Source | Observation | Flow/adapter | Supported hypothesis | Confidence |
| --- | --- | --- | --- | --- | --- |
| 09:58:22+07 | WLAN channel | AP transition | ifIndex 19, redacted BSSID | Link changed before timeout | Event recorded |
| 09:58:24+07 | ipconfig snapshot | APIPA, missing gateway | ifIndex 19 | DHCP/path fault | Single snapshot |
| 09:58:26+07 | App trace | Connect timeout | destination IP:443 | User impacted | Has request ID |
| 09:59:05+07 | DHCP event | New lease | ifIndex 19 | Config recovered | Event recorded |
| 09:59:06+07 | HTTPS probe | HTTP 200 | same origin/path | Temporary recovery | Single request, not SLA |

**Matching clock strings do not guarantee simultaneous events.** Check clock sync, Windows time steps, logging lag, event providers, and request IDs. VMs and VPN gateways can have skewed timezones/clocks.

### 10.2. Formulate falsifiable H1/H2 hypotheses

Example:

- **H1:** Wi-Fi roaming dropped L2/DHCP lease → missing default route. Prediction: link/DHCP events precede the error, adapter state/route vanish, and recovery follows re-association.
- **H2:** Bad negative DNS cache returned NXDOMAIN → TCP never tried. Prediction: adapter/gateway stay healthy, DNS Client cache/errors match the hostname, and routing/TCP to a pinned IP still works.

If capturing at failure time shows **no default route**, H1 strengthens and H2 cannot explain everything. If adapter routes stay healthy and DNS fails cleanly ahead of any TCP SYN, investigate H2. Never flush DNS or disable adapters **before collecting these discriminating signals**.

## 11. Firewall, WFP, IPsec, and Endpoint Security: Capture Before Resetting Policy

### 11.1. Snapshot firewall profiles and real connections

~~~powershell
# Read-only profile state
Get-NetFirewallProfile |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction, LogAllowed, LogBlocked

# Scope rule inspection; e.g. sample active policy rules
Get-NetFirewallRule -PolicyStore ActiveStore |
  Select-Object -First 40 DisplayName, Enabled, Direction, Action, Profile, PolicyStoreSourceType
~~~

Rule data can be huge and complex: **port/address/application filters live on separate filter objects**, so rule names alone cannot confirm a packet was blocked. `Get-NetFirewallRule -PolicyStore ActiveStore` shows active policy rules where supported, yet WFP callouts, EDR/VPN drivers, IPsec, and external firewalls may also participate.

Never run `netsh advfirewall reset` or disable Windows Defender Firewall casually to test: it is a broad security change that masks GPO/MDM policy and creates unnecessary risk.

### 11.2. Windows Filtering Platform and external event sources

WFP underpins multiple firewall and security components. Depending on audit policies and channels, block events may exist; seeing zero events never proves no WFP drop occurred. In environments with EDR/VPN DLP, inspect **central agent logs/management portals** per permissions; never uninstall agents or disable drivers.

### 11.3. Match direction and network compartment

With VPNs, Hyper-V, and containers/WSL, packets traverse virtual/physical adapters, NAT, host policies, VPN tunnels, and external appliances. A host firewall snapshot does not reveal **the entire end-to-end path**; pick capture points and address translations matching the real flow.

## 12. When ETW or Packet Traces Are Needed, and How to Preserve Them

### 12.1. Snapshots cannot answer every question

A `Get-NetTCPConnection` at 10:01 will miss a `SYN-SENT` that failed in 200 ms at 10:00. To verify outbound DNS queries, SYN retransmissions, TLS handshake resets, or firewall drops within a tight window, **tracing can help**. Still, ETW/packet traces only see events after starting and depend on providers, snaplen, drop counters, and hook placement.

### 12.2. Check capabilities and scope first

~~~powershell
# Inspect support only; does not start tracing
netsh trace show scenarios
pktmon help
~~~

`netsh trace` is Windows's ETW/network diagnostic facility; `pktmon` is the built-in Packet Monitor on many Windows releases, with syntax/features varying by version. Wireshark/Npcap may also be organization-approved. **Never install new packet capture drivers, enable promiscuous mode, or capture all production traffic without approval.**

### 12.3. Bounded ETW trace example, when approved

~~~powershell
# STATE-CHANGING TRACE COMMAND CREATING FILES; run only by authorized admins.
# C:\SecureEvidence must already exist with verified ACLs and disk space.
netsh trace start scenario=InternetClient capture=yes report=no tracefile='C:\SecureEvidence\client-net.etl' maxsize=256

# Reproduce ONE specific authorized failure, recording clock/request ID

# Stop trace to finalize file and prevent unbounded runs
netsh trace stop
~~~

Exact options and coverage depend on Windows release and scenario; check `netsh trace start help` on the real host. `capture=yes` adds overhead and records sensitive traffic into potentially large ETL files; **estimate disk, CPU, retention, scope, and always stop the trace**. Even an `InternetClient` trace does not guarantee capturing all WFP/driver events or all VM/VPN packets; document limits.

**Never run `start` repeatedly while a trace is already active.** Record trace state and start/stop times in the incident log; power loss or reboots can leave traces incomplete.

### 12.4. PktMon, Npcap, and Wireshark

`pktmon` can inspect packet/flow/drop metadata across Windows networking components depending on OS build. Before running, check local `pktmon help`, select narrow filters, and bound capture duration. Npcap/Wireshark see different adapters, so remember:

- A flow over VPN/Hyper-V/WSL produces **inner packets** on virtual adapters and **outer/NAT packets** on physical adapters; never double-count them as two HTTP requests.
- NIC checksum/segmentation offloads make host-captured checksums and packet sizes differ from the wire.
- TLS encrypts payloads; packet captures do not decrypt credentials, HTTP/2 frames, or QUIC requests automatically.
- SPAN/mirroring/sampling and local capture drops can leave packets missing.
- Client traces never prove the server received packets; obtain server-side or middlebox evidence.

### 12.5. Capture to match the hypothesis and stop once answered

| Hypothesis | Where to measure | Signals to check | Caution |
| --- | --- | --- | --- |
| DNS query gets no reply | Windows DNS client/adapter + DNS server | Query, reply, retries, resolver policy | DoH/DoT does not use UDP/53 |
| TCP SYN lost | Physical/VPN adapter + server ingress | SYN, SYN-ACK, RST, retransmits | NAT/routing changes tuples |
| TLS handshake fails | Client + proxy/server logs | Visible ClientHello/SNI, alerts, handshake end | Encrypted payload, privacy |
| HTTP 504 | Client + reverse proxy/backend | Request ID, upstream connect/timeout | HTTP 504 is a gateway response |
| VPN reconnect drops | VPN adapter, physical adapter, agent logs | Tunnel events, outer/inner flows | Encrypted outer differs from inner |
| Wi-Fi link drops | WLAN events, AP/controller stats, authorized capture | Roams, disconnects, retries, radio noise | IP traces miss Wi-Fi L2 retries |

**A packet missing from a trace does not prove a firewall drop** if the capture point was wrong, filters missed it, the collector dropped frames, or traffic took another interface.


## 13. How Levels of “Network Reset” Differ, and When Any Is Justified

### 13.1. Priority order: smallest possible change

There is no universal “reset network” fix for every fault. These actions have **very different scopes**:

| Action | Relative impact | When it is justified | What must be saved first |
| --- | --- | --- | --- |
| Re-run **diagnostic probes** (no reset) | Low; generates small probe traffic | Need to confirm DNS/TCP/HTTPS | Target, timestamp, response, actual IP |
| `ipconfig /flushdns` | Clears Windows DNS Client resolver cache | Verified stale/negative Windows DNS cache, with approval | Cache entries, TTLs, DNS/NRPT config, prior outputs |
| DHCP `/release`, `/renew` | Drops/reacquires dynamic IP lease per interface | Proven bad DHCP lease/gateway/DNS, with backup management path | Full `ipconfig /all`, DHCP/WLAN events, routes/profiles |
| VPN reconnect | Tears down/rebuilds tunnel, routes, split DNS | Agent/tunnel fault isolated from app DNS or backend | VPN status, logs, adapters/routes, re-auth plan |
| Disable/Enable NIC | Resets link/driver state, drops sockets | Proven stuck NIC/driver, with permission and local/alt access | Link/driver/WLAN events, counters, IP/routes, traces |
| `netsh winsock reset` | Resets Winsock catalog | Substantiated Winsock provider/catalog corruption | Provider state, app/VPN/security agent details, config backup |
| `netsh int ip reset` | Resets parts of TCP/IP stack/config | Specific TCP/IP stack corruption; backup/rollback ready | IPs/routes/interfaces/policies/driver details |
| Windows Network Reset | Broadly reinstalls/resets adapters & components | Narrow steps failed, explicit approval obtained | Full snapshot, VPN/vSwitch recovery plan, access recovery |
| Reinstall NIC/VPN driver | Replaces kernel/driver component | Driver bug proven by event/vendor logs | Driver version, device ID, installer/rollback package |

This table is **not a checklist to run top-to-bottom**. If evidence shows a backend HTTP 503 or expired certificate, **no client reset action is justified**. If security incident indicators exist, notify security before destroying volatile evidence.

### 13.2. Why flushing DNS is not a universal fix for DNS issues

`ipconfig /flushdns` clears only the **Windows DNS Client cache**—it cannot fix broken DNS servers, routers, VPN split-DNS policies, NRPT, TLS certificates, browser DoH caches, or server-side DNS. Clearing a negative cache entry may make it vanish briefly, yet if the nameserver remains unreachable, failures return.

Before considering a flush, record name/type/TTL, real resolver query output, per-interface DNS servers, and VPN status. Afterward, verify effectiveness by **re-testing the exact same FQDN, IP family, and interface/VPN context**, rather than just seeing a browser reload a page.

### 13.3. DHCP renew can cut off your remote support session

If your support session runs over the failing NIC, `ipconfig /release` can drop the IP immediately and sever remote access. Before running it, confirm local login availability, VPN re-auth capability, DHCP server reachability, an alternate management path, and operator authorization. Save gateway, lease times, DNS options, route table, and DHCP events beforehand.

### 13.4. Winsock/IP reset does not fix HTTP or certificate errors

`netsh winsock reset` and `netsh int ip reset` are **impactful system operations**, typically requiring elevated privileges and a reboot to finish. They cannot fix a proxy returning 502, invalid TLS certificates, auth failures, or an upstream router dropping SYN. On endpoints managed by GPO/MDM/EDR/VPN, resets may collide with policy or require agent repair; involve the change owner and get approval.

Never run these commands at the top of a helpdesk checklist simply because “the network looks flaky”.

### 13.5. Network Reset is a broad intervention, not an analysis tool

Windows Network Reset reinstalls/resets adapters and network-related settings. On corporate laptops, it can disrupt Wi-Fi profiles, VPNs, 802.1X, Hyper-V/virtualization, corporate security stacks, and remote access. Before using it, ensure **config backups/inventory, admin rights, profile recovery plans, alternate admin paths, and downtime approval**. Never assume VPNs, proxies, or drivers will auto-recover cleanly afterward.

## 14. Re-Measuring Before/After: Correlation vs. Causation

### 14.1. Same test, same conditions

A “reset fixed it” case is meaningful only when:

- Before/after tests target **the same hostname or IP, protocol/port, and IP family**, or differences are explicitly noted.
- **Source adapter/VPN/proxy states** are comparable and time windows are documented.
- Success counts, timeouts, DNS answers, TCP connects, TLS/HTTP responses, and latency distributions are recorded.
- Concurrent **independent server/network changes** are checked (DHCP recovery, AP roam, incident resolved).
- A tiny `ping` is never used to declare high-load or proxied HTTP/gRPC apps healthy.

### 14.2. Hypothetical comparison table

| Item | Before change | After change | What can be stated |
| --- | --- | --- | --- |
| Client IP | APIPA `169.254.42.11` | DHCP `10.40.7.123` | Lease changed |
| Default gateway | Empty | `10.40.7.1` | Route appeared |
| DNS server | None | `10.40.0.53` | DHCP/DNS config changed |
| DNS A/AAAA | Error | Internal A record | Resolution works post-change |
| HTTPS request | Connect timeout | HTTP 200 | Service succeeds now |
| WLAN/driver events | Disconnected before error | Stable after reconnect | Supports link/DHCP hypothesis; does not prove root cause |
| Server-side logs | Not collected | HTTP 200 | Lacks server-side evidence from before |

These results **do not automatically prove** a Winsock reset was the right cure. If DHCP succeeded right after an AP/controller recovered, both events coincided. Inspect timestamps and additional probes.

### 14.3. Understand “one change at a time” realistically

In production, restarting an adapter simultaneously triggers DHCP renew, route recomputation, VPN reconnect, and DNS refresh. Even clicking one button induces **multiple internal state transitions**. Document all accompanying state changes instead of claiming an isolated single-variable test.

### 14.4. Compare counter deltas rather than cumulative totals

Suppose at 10:00 an adapter reports `ReceivedDiscardedPackets=120` and at 10:05 `150`; discards over those 5 minutes equal \(150 - 120 = 30\) on the same driver/interface. If the adapter was reset/restarted in between, counters may zero out or change semantics—**never subtract across a reset** as if monotonic.

For ping/TCP/app probes, track sample counts/durations and include timeouts. Assessing p95/p99 requires adequate sample sizes; 3 passing probes after a reset do not guarantee all-day stability.

## 15. Matrix for Separating Faults Without Resetting First

| Symptom | Priority additional measurement | Do NOT touch immediately |
| --- | --- | --- |
| Windows `169.254.x.x`, no gateway | DHCP/WLAN/System events, link/VLAN, adapter snapshot | Winsock / certificates |
| Valid IPv4 yet NXDOMAIN for private name | VPN split DNS, DNS/NRPT/cache, A/AAAA, resolver | Default route / adapter |
| `Resolve-DnsName` OK, browser errors | Browser DoH/cache, PAC/proxy, TLS, session | Windows DNS cache by default |
| VPN connected, only private API fails | Actual route, VPN policy/agent logs, proxy/SNI | Wi-Fi NIC reset |
| DNS + TCP connect OK, TLS cert fails | System clock, SNI, trust chain, TLS intercept | IP stack reset |
| TCP connects, HTTP 502 | Edge proxy/upstream logs, request ID, backend | Release/renew DHCP |
| Wi-Fi drops while roaming | WLAN AutoConfig history, AP metrics, DHCP/link changes | Delete WLAN profiles |
| One process fails, other apps OK | `OwningProcess`, proxy env, service identity, ACLs | Machine-wide Network Reset |
| IPv6 fails, IPv4 OK | AAAA, IPv6 routes/RA/ND/PMTU/firewalls | Disable all IPv6 arbitrarily |
| No WFP events visible | Audit policy, agent logs, firewall counters, capture | Disable firewall to test |
| Remote session drops after renew | DHCP/route/VPN changes, recovery contact | Keep resetting remotely |
| Temporarily fixed by reboot yet recurs | Pre-reboot evidence, driver/lease/policy timeline | Daily reboot loop |

## 16. Eight Real-World Investigation Cases With Controlled Checks

### Case A — Windows APIPA after moving meeting rooms

**Symptom:** After roaming to another Wi-Fi AP, user cannot open intranet; `ipconfig /all` shows `169.254.42.11/16` and an empty gateway.

**Evidence to capture before renew:** Wi-Fi BSSID/association, contemporaneous DHCP Client events, adapter `InterfaceIndex`, link speed/counters, and SSID/VLAN mapping on the controller if authorized. `route print -4` lacks a proper default gateway.

**Hypotheses:** AP/VLAN/DHCP relay, DHCP server reachability, or client renewal failure. Test: compare DHCP discover/offer timelines across client/AP/server, compare with a peer on the same VLAN, and verify link stability. **Do not** run Winsock reset as step one. If renewing is necessary to restore service, save minimal evidence and log the exact renew timestamp.

### Case B — Wrong VPN split DNS; flushing DNS only hides symptoms

**Symptom:** Private FQDN resolves when VPN first connects; after reconnect, app reports NXDOMAIN while Internet still works.

**Evidence:** `Get-DnsClientServerAddress` differs between Wi-Fi/VPN, `Get-DnsClientNrptPolicy`, positive/negative cache entries and TTLs; VPN client logs show tunnel state transitions and DNS server changes before/after.

**Hypotheses:** Split DNS/NRPT or app resolver cache out of sync with VPN state. Test: query via an authorized corporate server, compare real app DNS path/remote IP and VPN routes. Flushing cache may serve as an **approved narrow recovery step** after snapshotting, not proof NRPT was right.

### Case C — Proxy/PAC fault while direct curl succeeds

**Symptom:** Corporate browser/app hits HTTPS timeout, while `Test-NetConnection target:443` and direct `curl.exe` succeed.

**Evidence:** User proxy PAC URL, WinHTTP proxy state, app proxy logs/targets, PAC decision, and backend/request IDs. Browser TCP sockets point to the **proxy IP**, not origin.

**Hypotheses:** Proxy selection, PAC script, proxy pool, auth, or proxy-side DNS. Test: test with a client in **the same proxy context** when authorized, not only direct paths. **Never** delete proxy configs/GPOs or reset Winsock to “fix” a broken proxy upstream.

### Case D — HTTP 504 while client network path is healthy

**Symptom:** App returns 504 after ~30 seconds; ping/TCP to the front proxy are stable.

**Evidence:** `curl.exe` shows low `time_connect` and high `time_starttransfer`; reverse proxy logs show upstream timeout for that request ID, and backend traces show queue/DB timeouts. Client TCP succeeded.

**Hypotheses:** Backend/proxy upstream bottleneck, not client Winsock. Test: correlate proxy upstream connect/TTFB and backend timings on the same request ID; check packet loss only if TCP retries appear. **Never** reset client networking simply because 504 appeared.

### Case E — Wi-Fi roam followed by DHCP renew disrupts app

**Symptom:** Moving between floors causes gRPC `DeadlineExceeded` and a brief Wi-Fi disconnect.

**Evidence:** WLAN AutoConfig logs show roam/reassociate, DHCP Client events occur nearby, NIC driver/System events and app timestamps match the window; RTT is normal once Wi-Fi settles.

**Hypotheses:** L2 association/roaming/802.1X or power-saving/driver ahead of DNS/TCP. Test: AP/controller telemetry, Wi-Fi signal/counters, and comparison over Ethernet under the same conditions. If an adapter restart is needed, get approval and log downtime; never delete Wi-Fi profiles before grabbing logs.

### Case F — IPv6 fails while IPv4 works

**Symptom:** App intermittently times out on a dual-stack FQDN. `Resolve-DnsName` returns A and AAAA, `ping -4` succeeds, yet `Test-NetConnection`/sockets over IPv6 fail.

**Evidence:** `route print -6`, interface IPv6 addresses, ND/RA state, DNS A/AAAA answers, and app remote peer; IPv6 PMTU/firewalls may differ. Default route snapshots also document Happy Eyeballs/IPv4 fallback behavior depending on the app.

**Hypotheses:** IPv6 path/RA/DNS selection/PMTU or policy, not whole-stack corruption. Test: test IPv4 and IPv6 separately on the target service/port; never disable IPv6 system-wide as a workaround before understanding dependencies.

### Case G — VM/WSL2 loses network while Windows host stays online

**Symptom:** Windows host reaches the Internet cleanly; apps inside WSL2/VM report DNS/TCP timeouts after a VPN change.

**Evidence:** Windows `vEthernet`/HNS/Hyper-V adapter states and routes, guest IP/`resolv.conf`/routes, VPN adapter/agent logs, NAT mappings, and packets on guest and host. Host TCP sessions do not represent guest flows.

**Hypotheses:** Guest-specific DNS, virtual switch/NAT, VPN split-tunneling, or host firewall for guest traffic. Probe in the exact guest context and virtual adapter boundary. **Never** run Windows Network Reset, which can break all virtualization before isolating the fault.

### Case H — WFP/EDR block evidence erased by reboot

**Symptom:** Only one endpoint agent cannot connect to TCP/443 after a policy push; ping and DNS still work.

**Evidence to preserve:** Security agent version/policy timestamp, Windows Firewall profiles/active rules, WFP/security events if audited, TCP SYN/RST traces, and EDR portal logs. A control host in the same subnet/OS still connects.

**Hypotheses:** Endpoint policy/agent callout block or mTLS proxy policy, not generic Internet loss. Test via controls managed by the security team; never disable Defender/EDR or clear logs. If an active security incident is suspected, **the security team dictates** collection order and remediation.


## 17. Ten Practice Exercises With Solutions

### Exercise 1 — Building an evidence bundle before DHCP renew

Ticket: a Wi-Fi laptop at 10:04 has `169.254.25.8/16` and no gateway; staff propose `ipconfig /release` and `/renew`.

**Prompt:** List at least eight sources of information to inspect/save first.

**Solution:**

1. Local/UTC timestamps, timezone, and verbatim ticket symptoms.
2. `ipconfig /all`; current interface index/alias and DHCP lease/config.
3. `Get-NetIPConfiguration -Detailed`, `Get-NetIPAddress`, and `Get-NetIPInterface`.
4. `Get-NetRoute`/`route print -4`: confirm whether a default gateway exists.
5. `Get-DnsClientServerAddress` and DNS cache where relevant.
6. `netsh wlan show interfaces`: association, BSSID/channel/signal.
7. DHCP Client/WLAN AutoConfig/System event channels during the failure window.
8. NIC driver version, interface counters, and link state.
9. A control machine on the same Wi-Fi/VLAN and DHCP server/relay logs if authorized.
10. Local access / alternate remote support fallback plan before renewing.

**Do not conclude DHCP server is dead** solely from APIPA: could be Wi-Fi, VLAN, relay, client driver, or authorization.

### Exercise 2 — Does “Flush DNS fixed it” prove the root cause?

Data:

~~~text
09:00 VPN connected, api.example.test -> 10.40.9.20
09:10 VPN disconnected
09:11 App reports NXDOMAIN
09:12 ipconfig /flushdns executed
09:13 VPN reconnect
09:14 App resolves private IP again and succeeds
~~~

**Question:** Can you state “Windows cache was the root cause”?

**Solution:** **No.** Flush and VPN reconnect happened back-to-back, with no pre-flush cache/server/NRPT/app DNS query path recorded. Next reproduction, capture VPN status, resolver policy, DNS cache/TTLs, and app resolver logs **before** intervening. Success after two simultaneous changes is mere correlation and cannot separate H1 (stale cache) from H2 (VPN split DNS restored).

### Exercise 3 — DNS succeeds yet HTTPS is not guaranteed

~~~text
Resolve-DnsName A api.example.test -> 203.0.113.30
Test-NetConnection api.example.test:443 -> TcpTestSucceeded=True
curl.exe -> certificate verify failed
~~~

**Question:** Where does the fault lie? Should you reset TCP/IP?

**Solution:** DNS resolution and TCP connection succeeded **in the probe context**, while TLS trust/SNI/chain/system clock/proxy interception or mTLS failed. Capture verbatim TLS error, certificate chain, Windows clock, and proxy/TLS endpoint. **Never** reset the IP stack or run `curl -k` as a production fix.

### Exercise 4 — Competing routes after enabling VPN

~~~text
Client app destination: 10.40.9.20:443
Default route via Wi-Fi 192.0.2.1
Specific route 10.40.0.0/16 via VPN interface 42
VPN status: connected
~~~

**Question:** Does the Wi-Fi default route mean the app uses Wi-Fi?

**Solution:** **No**; `10.40.0.0/16` is a **longest-prefix match** over `0.0.0.0/0`, so it wins for that destination when valid, subject to metrics, policies, and real process/source path. Inspect `Get-NetRoute`, `InterfaceIndex`, IP family, app proxy, and VPN tunnel state without disabling Wi-Fi to guess.

### Exercise 5 — Recognizing Event Viewer retention impact

Ticket reports a failure at 09:00; at 15:00 a technician reads `Get-WinEvent -MaxEvents 30` on `System` and sees zero DHCP errors.

**Question:** Can you conclude DHCP had no errors?

**Solution:** **No.** The newest 30 events might cover only 14:59–15:00; the DHCP channel may be separate, disabled, or overwritten by retention. Query the exact provider/channel and time window, check `IsEnabled`/record count, and check DHCP server and WLAN logs; if historical logs rolled off, report missing evidence rather than claiming no events occurred.

### Exercise 6 — Setting up a safe bounded trace

A VPN client intermittently fails internal access. The team asks for a capture to inspect SYN and DNS. The operator is authorized to capture on an approved test host.

**Prompt:** List at least eight steps.

**Solution:**

1. Define target DNS name/IP/port, time window, payload policy, and collection approval.
2. Check disk quota, CPU, file retention, and data sensitivity.
3. Save snapshots of IPs/routes/DNS/cache/VPN/proxy beforehand.
4. Check ETW scenarios or `pktmon` version, picking exact capture points.
5. Record start timestamp and request/test ID—**never capture all day**.
6. Reproduce one authorized request.
7. Stop the trace and verify file completeness with no leftover running session.
8. Save EVTX/app/VPN logs from the same window and flow.
9. Check for missing packets/capture drops and NAT/outer-tunnel representation.
10. Archive originals, hash post-export, and share only redacted excerpts.

Never publish TLS tokens, VPN credentials, or unnecessary payloads.

### Exercise 7 — TCP Established yet HTTP 504

~~~text
Test-NetConnection TCP/443: success
curl time_connect=0.025 s
curl time_starttransfer=30.040 s
HTTP status=504
Proxy log: upstream request timed out after 30 s
~~~

**Question:** Where is the fault, and what is the next step?

**Solution:** Client→proxy TCP works; 504 is a **proxy/gateway response**, without yet pinpointing which backend caused the timeout. Prioritize request IDs, proxy upstream connect/TLS/TTFB, backend logs, pools/queues, and packet loss between proxy→backend if indicated. Resetting client Winsock has no supporting evidence.

### Exercise 8 — Proving post-change improvement without misreading counters

~~~text
10:00 ReceivedDiscardedPackets=120
10:10 ReceivedDiscardedPackets=150
10:11 Adapter disabled and enabled
10:12 ReceivedDiscardedPackets=0
10:20 ReceivedDiscardedPackets=4
~~~

**Question:** May you report “before reset 30 drops, after reset dropped to 4”?

**Solution:** Pre-reset delta was \(150 - 120 = 30\) over 10 minutes if counters are reliable; post-reset shows 4 over 8 minutes, yet **duration, traffic load, and counter lifecycle are not equivalent**. Normalize by rate/packet count/load and verify counter semantics. Never compute \(4 - 150 = -146\) as “negative drops”. Measure app success/timeouts over matching time windows.

### Exercise 9 — Ordering checks without admin rights

Support staff lack rights for `wevtutil epl` on Security logs, cannot run `netsh trace`, and cannot alter firewalls. The browser fails while `Test-NetConnection` passes.

**Solution:** You can still gather valid evidence: timestamps, `ipconfig /all`, DNS cache/config if permitted, `Get-NetRoute`, `Test-NetConnection`, `curl.exe` with error codes, redacted user proxy/PAC settings, accessible Event Viewer channels, and app request IDs. Document **restricted privileges** and submit an approved request to admin/security teams for deeper exports; never bypass UAC, disable EDR, or escalate privileges yourself.

### Exercise 10 — Incident response decides against immediate reset

A laptop has network timeouts, yet EDR alerts on unusual connections and the security team is investigating; the user demands “reset the network so it stops being slow”.

**Solution:** Follow the established **security incident** workflow. Rebooting, resetting, or reinstalling drivers destroys volatile process/socket evidence and network traces. Coordinate with security/forensics, collect minimal valid evidence, and evaluate containment and handling authority. Never disable firewalls/EDR or wipe logs for speed.

## 18. First-15-Minutes Investigation Checklist When Access Is Available

This is a **reference workflow for enterprise support**, not a rigid SLA forcing completion inside a fixed timer.

### Phase 1 — Lock down symptoms and environment

Record timestamps, verbatim error messages, URL/IP/port, app version, user scope, Wi-Fi/VPN/proxy, actions already taken, OS build, and last boot time. Formulate two competing hypotheses upfront to avoid scattershot collection.

### Phase 2 — Read-only snapshot

~~~powershell
[DateTimeOffset]::Now.ToString('o')
ipconfig /all
route print -4
route print -6
Get-NetAdapter -IncludeHidden | Select-Object Name, InterfaceIndex, Status, LinkSpeed
Get-DnsClientServerAddress
Get-DnsClientCache
netsh winhttp show proxy
~~~

If a cmdlet is missing on that OS or denied by permissions, log the exact error and constraint. **Never install modules/drivers or alter policy just to make a command run.**

### Phase 3 — Narrow layer-by-layer reproduction

1. DNS: `Resolve-DnsName` for A and AAAA, plus real resolver path.
2. Route/adapter: `Get-NetRoute`, `InterfaceIndex`/metrics/VPN state.
3. TCP: `Test-NetConnection -Port` and `Get-NetTCPConnection` by PID.
4. TLS/HTTP: `curl.exe` timings/status, SNI/cert/error message.
5. Event history: DHCP/WLAN/DNS/driver/System logs for the exact window.
6. If insufficient: request authorization for bounded ETW/packet capture.

### Phase 4 — Classify results and present options

~~~mermaid
flowchart TD
    A["Save symptom, clock, IP/adapter/DNS/route"] --> B{"Does target name resolve in right context?"}
    B -->|No| C["Resolver/NRPT/VPN/cache/DoH"]
    B -->|Yes| D{"Valid route and TCP connect?"}
    D -->|No| E["Adapter/DHCP/route/VPN/ACL/SYN"]
    D -->|Yes| F{"Do TLS/HTTP succeed?"}
    F -->|No| G["SNI/CA/mTLS/proxy/backend"]
    F -->|Yes| H["Measure app loss/latency/load/retries"]
    C --> I["Select evidence-backed falsifying probe"]
    E --> I
    G --> I
    H --> I
    I --> J["Narrowest approved change, re-measure"]
~~~

### Phase 5 — Change only when prerequisites are met

Before any action, confirm authorized owner, scope, affected users, disruption level, rollback, alternate access path, preserved evidence, and post-change metrics. If blocked, report **`BLOCKER`: missing permissions / log channel disabled / security incident / cannot reproduce** instead of declaring “Windows broke its network stack”.

## 19. Read-Only PowerShell Snapshot Template for Controlled Evidence Archival

The snippet below illustrates building an **evidence bundle with read-only commands** written into a pre-created, pre-authorized secure folder. Writing files itself is a state action: run only with permission, sufficient disk space, and policy compliance. Contains zero reset commands.

~~~powershell
# EXECUTE ONLY ON AUTHORIZED HOSTS WITH A PREPARED SECURE DIRECTORY
$out = 'C:\SecureEvidence\INC-Example'
if (-not (Test-Path -LiteralPath $out -PathType Container)) {
    throw 'Evidence directory not prepared; ask authorized owner to create it.'
}

# Capture clock and OS details as text
@(
    [DateTimeOffset]::Now.ToString('o')
    [DateTimeOffset]::UtcNow.ToString('o')
    (Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, LastBootUpTime | Out-String)
) | Out-File -LiteralPath (Join-Path $out 'clock-os.txt') -Encoding utf8

# Network configuration snapshots
ipconfig /all | Out-File -LiteralPath (Join-Path $out 'ipconfig-before.txt') -Encoding utf8
route print -4 | Out-File -LiteralPath (Join-Path $out 'route4-before.txt') -Encoding utf8
route print -6 | Out-File -LiteralPath (Join-Path $out 'route6-before.txt') -Encoding utf8

Get-NetAdapter -IncludeHidden |
    Select-Object Name, InterfaceDescription, InterfaceIndex, Status, LinkSpeed |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'adapters-before.csv')

Get-DnsClientServerAddress |
    Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, ServerAddresses |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'dns-servers-before.csv')

# Bound recent logs; if access denied, document blocker instead of bypassing
$since = (Get-Date).AddHours(-2)
Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$since} -MaxEvents 200 |
    Select-Object TimeCreated, ProviderName, Id, RecordId, LevelDisplayName, Message |
    Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $out 'system-events-before.csv')

# Verify checksums post-export; do not transmit externally
Get-ChildItem -LiteralPath $out -File |
    Get-FileHash -Algorithm SHA256 |
    Select-Object Path, Hash
~~~

**Script limits:** On busy hosts, `-MaxEvents 200` may miss older events in the 2-hour window; `ServerAddresses` may serialize awkwardly as an array in CSV; permissions may block some fields. This snippet does not replace **native EVTX exports** or collect full DNS/VPN/HTTP/packet telemetry for every incident. Use output as a baseline and expand **by hypothesis**, never claiming the script proves all network layers were checked.

In remote PowerShell administration, verify whether commands execute **on the real client or an admin jump host**, delegated rights, and which machine owns `C:\SecureEvidence`. Never save outputs to public shares or user Desktops where privacy policies prohibit.

## 20. Before/After Evidence Handoff Report Template

~~~text
INCIDENT ID:
Collector / privileges / local+UTC collection time:
Device, Windows edition/build, driver/VPN/security agent versions:
Affected users/apps, scope, and severity:
Last-known-good, first-bad, and reproduction timestamps:
URL/service, FQDN, actual A/AAAA, remote IP:port/protocol:
Wi-Fi/Ethernet/BSSID/SSID (redacted), InterfaceAlias/Index:
VPN/virtual adapter/Hyper-V/WSL context and routes:
IPv4/IPv6 addresses, prefix, DHCP flags, lease/gateway/DNS:
Route table/metrics and actual source path:
DNS Client cache records, TTL/negative cache, NRPT/split DNS:
WinHTTP proxy and app/user/PAC context (secrets redacted):
TCP OwningProcess, local/remote tuple, SYN/RST/retries:
TLS SNI/cert/ALPN/CA/mTLS, error message:
HTTP/gRPC status, curl DNS/connect/TLS/TTFB/total:
DHCP/WLAN/DNS/System/Security channels actually enabled:
Event IDs + ProviderName + Channel + RecordId + TimeCreated:
Permission errors/limits when querying Event Viewer:
ETW/pcap filename, start/stop, scenario, snaplen, capture loss:
VPN/CNI/endpoint security/proxy logs and request/trace IDs:
Time-sync quality/clock steps/timezones:
H1 observations and falsifying tests:
H2 observations and falsifying tests:
Missing data, negative evidence, and confidence level:
Original EVTX/ETL/pcap/text paths, SHA-256, retention/access:
Before metrics table: success/loss/latency/actual endpoint:
Proposed change, approval, impact, rollback:
Change timestamp, executor, and accompanying state changes:
After metrics table under equivalent conditions:
Conclusion: root cause verified vs. temporary recovery:
Monitoring plan if issue recurs / owner:
~~~

Example tight conclusion:

> “Before DHCP renew, Wi-Fi interface `ifIndex` 19 held an APIPA address with no default route; WLAN AutoConfig logged association loss at 09:58:22 and DHCP Client failed to acquire a lease in that window. After AP recovery and an approved renew, the client obtained an IP/gateway and HTTPS succeeded. **Fault on the DHCP server itself is not yet proven**; correlate AP/controller and DHCP relay logs.”

This phrasing is far more valuable than “Reset network, error gone” because it **preserves suspected cause, evidence, timestamps, limits, and follow-up ownership**.

## 21. Twenty Misconceptions That Destroy Evidence

| Rushed claim | Corrected understanding |
| --- | --- |
| “Reset fixed it, so Winsock was broken.” | Reset changed many variables; it only shows symptoms shifted |
| “No Event Viewer record means no error.” | Channel, auditing, retention, or permissions may be missing |
| “Event ID 1001 always means the same network fault.” | Must pair with `ProviderName`, Channel, and OS build |
| “Starting a trace after recovery will show earlier packets.” | Traces record only from start time unless prior telemetry exists |
| “Flush DNS cache is a zero-impact test.” | Deletes diagnostic data and alters resolver state |
| “DHCP renew is always safe over a remote session.” | Can drop IP and sever management access |
| “Adapter Up means Internet is healthy.” | Link state proves nothing about routes/DNS/TCP/TLS |
| “Gateway ping works so backend must work.” | Different destination, path, protocol, and policy |
| “Traceroute intermediate hop shows 50% loss so packets drop end-to-end.” | Routers may rate-limit or deprioritize ICMP |
| “`Resolve-DnsName` OK means browser DNS matches.” | Browser DoH/cache/proxy may diverge |
| “NXDOMAIN from public DNS proves private name is broken.” | Split DNS/NRPT provides a different resolver view |
| “`Get-VpnConnection` empty means no VPN in use.” | Third-party VPNs use their own tools/agents |
| “WinHTTP Direct means no app uses a proxy.” | Per-user PAC, env vars, and embedded proxies differ |
| “TCP/443 connected means HTTP is healthy.” | TLS, HTTP, auth, or upstreams/backends can still fail |
| “HTTP 504 means laptop lost Internet.” | Gateway likely timed out reaching upstream |
| “Wi-Fi BSSID change is definitely root cause.” | May be normal roaming; correlate DHCP/app/timestamps |
| “One large NIC discard counter proves active loss.” | Need same-adapter/window delta and driver semantics |
| “`pktmon`/Wireshark sees no SYN so firewall blocked it.” | Wrong interface/filter, tunnels, or capture drops can hide it |
| “Disabling firewall/EDR to test is low risk.” | Alters security controls and can destroy evidence |
| “Network Reset never affects VPN/Hyper-V.” | Can wipe adapters/configs; needs a recovery plan |

## 22. Final Checklist Before Any Reset Action

- Recorded **local+UTC timestamps**, verbatim symptoms, last-known-good, and actions already taken?
- Defined **scope** (one process/host/VLAN/site vs. multiple users) and checked both IPv4 and IPv6?
- Collected **interface identity, IP, DHCP, DNS/cache/NRPT, routes/metrics, socket PID, and proxy/VPN state**?
- Checked **actual available WLAN/DHCP/DNS/System/Application event channels**, matching time windows and providers rather than guessing from Event IDs alone?
- Correlated **request ID, TCP result, TLS handshake/HTTP status** to pinpoint the failing layer?
- Verified **clock/timezone/trace coverage** across client, VPN, proxy, and server logs?
- Evaluated whether a **packet/ETW trace during reproduction** is needed, authorized, and within disk/retention limits?
- Documented **negative evidence** and limitations (“no logs” / “capture drops” / “missing privileges”)?
- Preserved original EVTX/ETL/PCAP/text artifacts with restricted ACLs and checksums where needed?
- Confirmed this is not a **security incident** requiring security team escalation instead of resetting?
- Verified the planned reset **targets a single supported hypothesis** rather than mutating everything at once?
- Confirmed authorized operator, approval, backup, alternate access path, rollback, and post-change verification criteria?
- If the issue self-healed mid-investigation, avoided claiming “the reset command fixed the root cause” without controls?

## 23. Summary

**Effective Windows diagnostics begins by preserving evidence, not resetting.** Every DNS flush, DHCP renew, VPN reconnect, adapter toggle, Winsock/IP reset, Windows Network Reset, or reboot can erase or alter clues of the original fault.

Operators should preserve five core evidence groups: **(1) timestamps and scope**, **(2) adapter–IP–route–DNS–cache–proxy/VPN–socket state**, **(3) Event Viewer and device history**, **(4) properly timed ETW/packet captures when needed**, and **(5) DNS/TCP/TLS/HTTP/proxy/backend logs with request IDs**. Not every source will always be available; state limits explicitly instead of extrapolating from missing data.

A change is justified only with a **supporting hypothesis, assessed risk, authorization, and rollback**, paired with before/after measurements under matching conditions. Temporary relief after a reset or a single successful HTTP response does not constitute root-cause diagnosis.

**Final principle:** before resetting Windows network configuration, answer: **“Have I saved everything needed to prove whether this fault belongs to DNS, IP/DHCP, routing/VPN, TCP/firewall, TLS, HTTP, or the application—and what evidence will the upcoming reset destroy?”** If you lack an answer, capture state, timelines, and discriminating probes first, then apply controlled change.
