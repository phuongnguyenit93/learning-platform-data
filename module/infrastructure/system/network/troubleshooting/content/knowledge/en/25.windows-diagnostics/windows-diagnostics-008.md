# Using pktmon to Capture Packets and Locate Where Packets Are Dropped in the Stack

## 1. Context: The Packet Left the App, Where Did It Stop?

A Windows host runs an internal API service. Users report intermittent TCP timeouts on port 443; other times the TCP handshake completes yet the TLS handshake stalls. On the server, the application logs no corresponding request. An engineer runs ping and sees the gateway reply, `Test-NetConnection` succeeds intermittently, and `Get-NetAdapter` reports the NIC is Up. Those facts do not explain why **certain packets never reach the right processing layer**.

On Windows, a packet can traverse the NIC, NDIS miniport/filters, Hyper-V virtual switch, Windows Filtering Platform (WFP), IP/TCP/UDP stack, VPN adapters, sockets, and applications. A packet can also be observed at multiple components as it moves through the stack. **Packet Monitor (`pktmon`)** records packet observations across Windows networking components, links observations within a single trace, and logs certain packet drop events along with platform-provided locations/reasons.

The objective of this lesson is not simply “grabbing a pcap file”. Learners must determine **at which components a packet was observed, where it continued appearing, whether an explicit drop event occurred, and where evidence is insufficient to conclude**. A packet disappearing after one component might indicate a drop, yet it could also stem from capture filters, component selection, another path, offloads, or `pktmon` version limits.

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module. It reinforces diagnosing from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP—combining measurements, packet captures, and logs to pinpoint causes instead of guessing config edits.

After this lesson, you will be able to:

1. Describe a packet's path through the Windows network stack and distinguish NIC, NDIS, vSwitch, WFP, TCP/IP, VPN adapters, and sockets.
2. Inspect component IDs with `pktmon list`, select proper capture scope, and understand why one packet can appear multiple times.
3. Use `pktmon filter`, `pktmon start`, `pktmon stop`, `pktmon counters`, `pktmon format`, and `pktmon etl2pcap` matching the syntax of the target Windows build.
4. Distinguish **packet events**, **drop events**, **per-component packet copies**, **TCP retransmissions**, and **capture loss**.
5. Read component, direction, packet ID, and drop reasons when available, while recognizing limits when Windows/drivers provide no specific reason.
6. Correlate `pktmon` with `Get-NetAdapterStatistics`, `Get-NetTCPConnection`, `netstat`, Windows Event Log, Windows Firewall/WFP logs, and peer packet captures.
7. Investigate inbound/outbound, IPv4/IPv6, TCP/UDP, VPN, Hyper-V/vSwitch, and container networks separately.
8. Hand off conclusions with evidence, timestamps, components, flows, observation limits, and safe follow-up checks.

> **Core principle:** `pktmon` reports packets observed or dropped at points visible to the tool and drivers. It does not by itself prove packets reached the application, does not identify external router/ISP drops outside the Windows host, and never turns a gap in a trace into proof of a drop.

Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` below are documentation data; `api.example.com` is an example hostname. Capture only on authorized hosts, interfaces, and traffic. ETL/pcapng files may contain internal addresses, hostnames, DNS metadata, and sensitive payloads.

## 2. What Is pktmon and What Does It Observe?

`pktmon` is the built-in Packet Monitor in modern Windows versions, used to observe packets and certain drop events inside network stack components. It can:

- List networking components exposed by the OS to `pktmon`.
- Filter packets by version-supported criteria such as IP address, port, and protocol.
- Capture packet events across one or more components.
- Record drop events and reason info when supplied by components/drivers.
- Export ETL traces to readable text or PCAPNG for further analysis in Wireshark.
- Display summary counters for a monitoring session per version capabilities.

**ETL** (Event Trace Log) is the native Windows trace format. ETL files can retain metadata and events that PCAPNG cannot fully represent, so preserve the original ETL per incident-evidence procedures. PCAPNG is convenient for protocol dissection in Wireshark, yet does not necessarily preserve all `pktmon`-specific metadata.

### 2.1. How does pktmon differ from Wireshark/Npcap?

| Tool | Strengths | Limits to remember |
| --- | --- | --- |
| **`pktmon`** | Tracks packets across multiple Windows components; can record drop events and component context | Depends on Windows build, drivers, component coverage, and privileges; blind to external hops |
| **Wireshark + Npcap** | Deep protocol, TCP sequence, DNS, TLS metadata, and packet detail inspection at capture interface | Usually observes one capture point; unaware of which internal components processed packets |
| **`netsh trace` / ETW** | Collects broad provider/network events useful for certain WFP, TCP/IP, WLAN, and system issues | Complex traces with many providers; requires matching profiles and decoders |
| **`Get-NetAdapterStatistics`** | Per-adapter RX/TX, error, and discard counters | Does not link packet drops directly to a flow or internal component |
| **Windows Event Log** | Driver, link, TCP/IP, WLAN, DNS, and service events | Does not log individual packet drops; provider/event availability varies |
| **TCPView / Resource Monitor** | Links processes to endpoints/sockets appropriately | Cannot pinpoint drops in NDIS/WFP/drivers |

Never expect one tool to answer every question. `pktmon` excels at **finding where packets stop inside the Windows stack**; Wireshark excels at dissecting protocol details of captured packets; socket/process logs show what the application saw.

### 2.2. Windows versions and syntax

`pktmon` syntax has evolved across Windows 10/11 and Windows Server releases. Before running commands, inspect local help:

~~~powershell
pktmon help
pktmon help list
pktmon help filter
pktmon help start
pktmon help stop
pktmon help counters
pktmon help format
pktmon help etl2pcap
~~~

Not every build shares identical subcommands, flag names, or PCAPNG export capabilities. Older builds use different invocation/conversion options; newer builds expand component/capture features. **`pktmon help` output on the exact incident machine is the authoritative syntax reference.** Record Windows edition/build and `pktmon` help/version in your report instead of copying commands blindly from another host.

## 3. Packet Path in Windows: Components to Distinguish

### 3.1. Simplified inbound (receive) path

~~~text
Network wire
   |
   v
NIC PHY/MAC
   |
   v
NDIS miniport / NIC driver
   |
   v
NDIS filters / virtual switch / VPN filter (if present)
   |
   v
Windows Filtering Platform (WFP) callouts / policy points
   |
   v
IP layer (IPv4/IPv6), routing, fragmentation/reassembly
   |
   v
TCP or UDP transport
   |
   v
Socket / AFD / Winsock
   |
   v
Application process
~~~

This is a conceptual outline, not a rigid order across all Windows builds. WFP spans multiple filtering layers; NDIS filters, Hyper-V switches, IPsec, VPNs, and offloads can alter packet paths. Some packets may be forwarded in the kernel/vSwitch without ever hitting a host user-mode socket.

### 3.2. Simplified outbound (transmit) path

~~~text
Application / Winsock
   |
   v
Socket send / TCP or UDP
   |
   v
IP routing / WFP policy / IPsec
   |
   v
Hyper-V vSwitch / NDIS filter (if present)
   |
   v
NDIS miniport / NIC TX queue
   |
   v
Network wire
~~~

When an app's `send()` call succeeds, it normally only means data entered a buffer/queue per API semantics; it **does not prove** the packet left the NIC or reached the peer. `pktmon` helps verify which components along the TX path still observed the packet.

### 3.3. Common component types

| Component / group | Role | Diagnostic clues |
| --- | --- | --- |
| **Physical NIC / miniport** | Driver interfacing with physical or virtual NIC | Link state, receive/transmit, adapter errors, driver resets |
| **NDIS filter** | Filter/driver between miniport and protocol stack | Antivirus, VPN, packet inspection, teaming, filter drivers |
| **Hyper-V virtual switch** | Switches packets among VMs, host vNICs, and uplinks | Port policy, vSwitch extensions, VM network adapters |
| **Virtual NIC / vEthernet** | Virtual adapter for host/VM/containers | Packets between VM/host/vSwitch, not physical wire |
| **VPN/IPsec component** | Encapsulation, decapsulation, encryption, policy | Distinct inner/outer tuples, tunnel state, crypto path |
| **WFP layer/callout** | Firewall, IPsec, security product, filtering policy | Packets may be blocked at filtering layer; needs extra policy/logs |
| **TCP/IP stack component** | IP routing, transport, protocol processing | Packets may reach IP yet never reach a socket |
| **Loopback/virtual path** | Local or inter-process/VM traffic | Does not necessarily traverse a physical NIC |

Exact names and IDs come from **the capturing host itself**. Never assume component ID 4 on a laptop matches component ID 4 on another server; IDs can shift across adapters, drivers, Hyper-V topologies, VPNs, and reboots.

### 3.4. A packet can appear multiple times

`pktmon` can record the same packet at the NIC, NDIS filter, vSwitch, and TCP/IP component as it traverses the stack. These are **observations/copies of the same packet along the processing path**, not necessarily retransmissions or duplicate wire frames.

~~~text
Packet P-100
   |
   +-- observed at NIC component
   |
   +-- observed at NDIS filter
   |
   +-- observed at TCP/IP component
   |
   +-- delivered / dropped / forwarded
~~~

Seeing the same packet ID across multiple components helps reconstruct its path **within a single trace/session**. Never use packet IDs as global identifiers across separate ETL files, hosts, or capture runs. When exported to PCAPNG, correlation metadata may look different or less complete than in ETL.

## 4. Distinguishing Packet Events, Drop Events, and Missing Captures

These three states are frequently confused:

1. **Packet event:** `pktmon` observed the packet at a component. Does not prove the application received it.
2. **Drop event:** `pktmon` recorded a component dropping the packet, potentially with component/reason details. This is the strongest evidence for pinpointing drop location, though you must still identify the policy/driver making that decision.
3. **Packet absent at a later component:** merely a gap in the trace. Could mean a drop, component omitted from capture, filter mismatch, alternate path, capture truncation/loss, or an event unrecorded by that build/driver.

### 4.1. Valid interpretation example

~~~text
Observed packet ID 100 at NIC
Observed packet ID 100 at NDIS filter
Drop event packet ID 100 at WFP-related component

Defensible conclusion:
  Packet was observed at NIC and NDIS filter,
  then pktmon logged a drop event at a WFP-related component.
  Check policy/filter/provider to identify the rule/callout.

Avoid writing:
  NIC is broken; or firewall rule X definitely blocked it,
  when the trace does not identify the rule.
~~~

### 4.2. Why drop reasons can be unclear

Drop reasons depend on the component/driver and where the packet was discarded. Some places emit detailed reasons; others log generic categories, numeric codes undecoded by the current build, or no `pktmon`-visible drop event at all. Third-party security products, NDIS filters, and WFP callouts may also use proprietary metadata.

If output shows Unknown, Unspecified, a numeric code, or no reason:

- Preserve the original ETL and record the verbatim output.
- Record component ID/name, direction, packet ID, tuple, and timestamp.
- Correlate Windows Firewall/WFP logs, VPN/security agent logs, and adapter/driver events.
- Compare captures upstream/downstream or at the peer.
- Report **observed drop location** with **drop cause undetermined**.

Never translate a numeric code using a mapping copied from a different Windows version.

## 5. Preflight: Verify Build, Privileges, and Scope

### 5.1. Record OS and pktmon details

~~~powershell
# Read Windows build and PowerShell version
Get-ComputerInfo |
  Select-Object WindowsProductName, WindowsVersion, OsBuildNumber

$PSVersionTable.PSVersion

# Verify pktmon availability and read local help
Get-Command pktmon
pktmon help
~~~

Some Windows Server/Core installations or minimal images differ in capabilities/commands; `pktmon` missing from `PATH` does not prove Windows networking lacks other packet monitoring methods.

### 5.2. Administrator privileges required for capture

Listing some statuses may not require elevation, yet capturing packet/component events and reading certain logs/counters normally requires an **elevated PowerShell/Command Prompt**. If you hit Access Denied, record the exact error and ask an authorized admin to run it within approved scope; never try to bypass UAC or security boundaries.

### 5.3. Lock down the incident window

~~~powershell
Get-Date -Format o
Get-Date -AsUTC -Format o
Get-CimInstance Win32_OperatingSystem |
  Select-Object LastBootUpTime, Caption, Version, BuildNumber
~~~

Record timezone, boot time, user reproduction window, and clock offset against servers/peers. Windows event timestamps and packet capture timestamps must share a consistent time reference; never claim microsecond packet ordering between two hosts without checking clock sync.

### 5.4. Identify adapters, routes, and endpoints

~~~powershell
# Existing adapters; Name and LinkSpeed reflect local link state only
Get-NetAdapter |
  Format-Table Name, InterfaceDescription, Status, LinkSpeed

# Interface IP, DNS, and default gateway
Get-NetIPConfiguration

# Route tables and path selection to server
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Find-NetRoute -RemoteIPAddress 198.51.100.20
~~~

`Find-NetRoute` availability depends on Windows/NetTCPIP module; if absent, inspect route tables and `Test-NetConnection -DiagnoseRouting` if supported. A current route lookup does not necessarily reflect routes/metrics at incident time, VPN policy routes, or container/process paths.

## 6. Listing Components and Selecting Capture Points

### 6.1. pktmon list

~~~powershell
# List network components observable by pktmon on this host
pktmon list
~~~

Output typically includes component ID, name/type, and descriptions depending on build. Scan the list to identify:

- The physical adapter carrying the traffic.
- Virtual NICs or `vEthernet` if VMs/Hyper-V are involved.
- VPN adapters/NDIS filters if clients connect over VPN.
- TCP/IP or network stack components exposed by the build.
- vSwitches/bridges/extensions if virtualization is active.

**Do not capture all components out of habit** when inspecting a single interface, as traces grow large rapidly. Conversely, if locating where packets drop between layers, capturing only the NIC loses downstream comparison points. A short, narrowly filtered capture with `--comp all` can be useful on a first pass, then narrow components once the path is clear.

### 6.2. Component IDs are local to host and time

Record a mapping table before capturing:

| Output ID | Component name | Type | Role in flow | Selected? |
| --- | --- | --- | --- | --- |
| Actual ID | Ethernet adapter | NIC/miniport | Wire-facing interface | Yes/No |
| Actual ID | vEthernet / vSwitch | Virtual | Host/VM path | Yes/No |
| Actual ID | VPN/filter component | NDIS/filter | Tunnel/security path | Yes/No |
| Actual ID | TCP/IP-related component | Stack | IP/transport processing | Yes/No |

Fill “Actual ID” from `pktmon list` during the incident—never copy IDs from another machine. Recreating adapters, updating drivers, reconnecting VPNs, or modifying vSwitches can alter the component map.

### 6.3. Do not confuse physical adapters with VPN/virtual adapters

Example:

~~~text
App → TCP/IP → VPN virtual adapter
                  |
                  +-- inner packet: 10.20.0.10 → 10.30.0.20:443
                  |
                  v
              VPN encryption/filter
                  |
                  +-- outer packet: 198.51.100.10 → 203.0.113.10:UDP/4500
                  |
                  v
              Physical Ethernet/Wi-Fi NIC
~~~

Capturing on the physical NIC may show only outer VPN packets, while the virtual adapter sees the inner IP flow. An inner packet will not match a backend-IP filter on an outer interface. To locate where packets stop, map both **inner and outer flows** and record their respective components/adapters.

## 7. pktmon Filters: Capture Only Target Traffic

`pktmon` uses its own capture filters. Flag names and criteria combinations vary across Windows builds; check local help before adding filters:

~~~powershell
pktmon help filter
pktmon help filter add
pktmon filter list
~~~

### 7.1. Filtering by endpoint and port

Example syntax supported on several builds:

~~~powershell
# Example filtering by target service IP address and port
pktmon filter add -i 192.0.2.10 -p 443

# Example DNS port if incident involves resolver
pktmon filter add -p 53

# Verify actual configured filters
pktmon filter list
~~~

Do not assume `-i` matches only source or only destination; verify local help and test with lab traffic. When specifying direction or protocol explicitly, use the exact options supported by `pktmon help filter add` on that machine. Never paste `tcpdump` syntax into `pktmon`.

### 7.2. Filter state is machine-wide

`pktmon` filters are host-global tool configuration, not private to one user or PowerShell window. Before adding or removing filters:

1. Run `pktmon filter list` to save existing state per procedure.
2. Check whether someone else is running a capture/monitor.
3. Add narrow filters for authorized endpoints/ports.
4. Re-check `pktmon filter list` and verify filters match reproduction traffic.
5. Do not run `pktmon filter remove` to wipe all filters without owner approval and saving prior config.

Some builds support removing filters by name/ID; check installed help. If only global removal exists, use it only within a coordinated exclusive diagnostic session.

### 7.3. Overly narrow filters can hide evidence

For example, filtering solely for destination TCP 443 can miss:

- Preceding DNS UDP/TCP 53 queries.
- ICMP Fragmentation Needed or ICMPv6 Packet Too Big.
- VPN outer UDP/ESP traffic rather than inner TCP 443.
- TCP SYN-ACK/replies if a filter matches only one direction.
- Proxy/backend packets when NAT or a connection proxy creates a new tuple.
- IPv6 flows when filtering only an IPv4 address.

When suspecting PMTU, VPN, DNS, or WFP filtering, widen capture filters just enough for ICMP/outer interfaces and both directions. Never run multi-hour full captures when a 15–30 second capture reproduces the symptom.

## 8. Capturing Packets with pktmon: Bounded Workflow

### 8.1. Create an output directory outside the repo

Example using a temporary incident directory:

~~~powershell
$CaptureDir = Join-Path $env:TEMP 'Pktmon-Incident'
New-Item -ItemType Directory -Path $CaptureDir -Force | Out-Null
~~~

This is an example for operators on an authorized Windows host, not a repository file. Pick a volume with sufficient space, proper ACLs, and short retention per policy.

### 8.2. Start a short capture

Common syntax on modern Windows:

~~~powershell
# Run in elevated PowerShell after verifying help/filters/components.
# --comp all increases component coverage; filters must be narrow.
# --pkt-size 128 limits captured packet bytes per version support.
pktmon start --capture --comp all --pkt-size 128 --file-name (Join-Path $CaptureDir 'incident.etl')
~~~

If targeting a single component, replace `all` with a **verified component ID from `pktmon list`**. When locating drop points, capturing multiple relevant components is usually more informative than a single NIC.

**Packet size:** `128` is only a header-limited example. Packets with VLANs, IPv6 extension headers, encapsulation, TCP options, or tunnel headers may need more bytes to decode completely. Some builds support `--pkt-size 0` for full packets; use only when approved and payload is truly needed. Full captures can expose credentials, tokens, personal data, and application payloads.

### 8.3. Reproduce once and stop

~~~powershell
# After starting, reproduce the exact user action within the agreed window.
# Record timestamps right before and after:
Get-Date -Format o

# ... user runs one authorized test request ...

Get-Date -Format o

# Stop capture to flush the trace
pktmon stop
~~~

Never leave captures running indefinitely. A tight timestamped window with one clean reproduction separates the target flow from background noise. If reproduction fails to occur, explicitly note the capture did not cover the event rather than declaring “no packet drops”.

### 8.4. Check pktmon counters

~~~powershell
pktmon counters
~~~

`pktmon counters` prints counters per version capabilities and monitor state. Check help for counter scope/reset semantics. Take before/after snapshots if supported, and never treat total `pktmon` counters as per-application counters without matching filters/scope. `pktmon counters` does not replace `Get-NetAdapterStatistics`, driver counters, or Windows event logs.

## 9. Converting ETL to Text and PCAPNG

### 9.1. Keep the original ETL file

Once `pktmon stop` completes, verify the ETL file exists, has reasonable size, and carries the right timestamp. ETL is the authoritative source for `pktmon` drop/component metadata. Do not discard ETL and keep only PCAPNG when proving drop location.

### 9.2. Export readable text for components/drops

Supported by several builds:

~~~powershell
pktmon format (Join-Path $CaptureDir 'incident.etl') -o (Join-Path $CaptureDir 'incident.txt')
~~~

Text output makes packet records, components, directions, packet IDs, and recorded drop information easy to inspect. Exact layout/labels vary by build. Never edit the original ETL; store the text export alongside tool/version metadata.

### 9.3. Convert to PCAPNG for Wireshark

On builds supporting the `etl2pcap` subcommand:

~~~powershell
pktmon etl2pcap (Join-Path $CaptureDir 'incident.etl') --out (Join-Path $CaptureDir 'incident.pcapng')
~~~

Older builds use different subcommands or flags (e.g., `pcapng` and `-o`). Check `pktmon help etl2pcap` or equivalent help before running. Never just rename `.etl` to `.pcapng`; that does not convert the format.

PCAPNG helps inspect Ethernet/IP/TCP/UDP, sequence/ACKs, DNS/TLS metadata, packet timestamps, and exported frames. However, `pktmon`-specific metadata on **drop reasons/components/packet IDs** may not survive or display identically as in ETL text. When answering “which component dropped it”, cross-check the original ETL.

### 9.4. Correlating in Wireshark

Useful display filters after conversion (if recognized by the dissector):

~~~text
ip.addr == 192.0.2.10
tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
dns
tls.handshake.type == 1
icmp || icmpv6
~~~

These are **Wireshark display filters**, not `pktmon` or `netsh trace` filter syntax. If packets fail to decode, check link type, truncation, protocol, IP family, and version. `tcp.analysis.retransmission` is a Wireshark heuristic over captured packets, not a `pktmon` drop reason.

## 10. Reading pktmon Traces: Component, Direction, Packet ID, and Drop Reason

### 10.1. Four fields to record

| Field | Question | Notes |
| --- | --- | --- |
| **Timestamp** | When did the packet/drop occur? | Compare with app logs and peer clocks; note timezone/uncertainty |
| **Component ID/name** | Where was the event logged? | Mapped from `pktmon list` on the exact host |
| **Direction** | Inbound or outbound relative to component? | Representation depends on component/path; verify help/output |
| **Packet ID / drop reason** | Which observations belong to one packet? Why was it dropped? | Trace-local ID; reason may be generic or driver-dependent |

### 10.2. Illustrative trace example

~~~text
Time             Component              Direction  Packet ID  Event
10:01:02.100     Ethernet NIC            RX         0x120      Packet
10:01:02.101     NDIS filter             RX         0x120      Packet
10:01:02.102     TCP/IP-related          RX         0x120      Packet

10:01:03.200     Ethernet NIC            RX         0x121      Packet
10:01:03.201     NDIS filter             RX         0x121      Packet
10:01:03.202     WFP-related component   RX         0x121      Drop: reason reported
~~~

This is a **hypothetical snippet** illustrating how to read traces, not a fixed `pktmon` output format. For packet `0x120`, the trace shows observations across selected components. For packet `0x121`, a drop event was logged at the WFP-related component. Inspect WFP providers/filters to identify the specific policy; never guess a firewall rule name if the ETL lacks it.

### 10.3. Packet path and stopping points

~~~text
NIC (RX)
  |
  v
NDIS filter
  |
  v
vSwitch / VPN / WFP (depending on topology)
  |
  v
IP/TCP stack
  |
  v
Socket
  |
  v
Application

If a DROP event exists:
  component + direction + reason + timestamp
  is direct evidence of where the drop was recorded.
~~~

If a packet appears at the NIC yet not at TCP/IP, an intermediate component/filter/vSwitch/WFP may have dropped it—but only if **all relevant components were selected**, capture filters matched the packet, the trace had no drops, and the path was verified. Without an explicit drop event, the accurate statement is **“packet observed at A; no corresponding observation at B in this trace”**, not “B dropped it”.

### 10.4. Multiple records for one packet are not wire duplicates

`pktmon` can record a packet at multiple components; exported PCAPNG may show multiple frames/copies with different component/interface metadata depending on build. To distinguish:

- Compare packet IDs in ETL, timestamps, components, and packet contents.
- Compare tuples, IP IDs/fragments, TCP sequence/ACKs, and payload lengths.
- Check direction and interface.
- Cross-check a NIC wire capture or peer capture if you need to know whether frames were actually transmitted twice on the wire.

TCP retransmissions repeat a sequence range after a delay; packet copies at NIC and NDIS at the same instant are not retransmissions. Never count every exported `pktmon` frame as on-wire packet volume.

### 10.5. Drop reason is component evidence, not the full root cause

For example, a WFP drop event suggests filtering, yet to identify the exact rule/provider:

1. Record component, layer/context, and verbatim reason from ETL.
2. Correlate Windows Defender Firewall profiles/logs and effective policy.
3. Inspect WFP callouts, security agents, VPNs, and endpoint protection.
4. Match endpoint/port/protocol/direction and timestamp.
5. If needed, capture dedicated WFP/ETW diagnostics per approved procedure.

A drop event at NIC/NDIS can implicate drivers, adapters, or filters; still inspect driver counters, adapter event logs, and vendor docs. Never convert a generic drop reason into “Windows Firewall blocked it”.

## 11. Correlating Packets with Adapter Statistics and Drivers

`pktmon` shows per-component packet/drop events; adapter statistics provide another view of interface traffic, errors, and discards. Both sources must align by **adapter, time, and direction**.

### 11.1. Reading adapter statistics

~~~powershell
# Pick exact adapter from Get-NetAdapter; do not guess names
Get-NetAdapterStatistics -Name 'Ethernet' | Format-List *

# Query all adapters to compare virtual/physical interfaces
Get-NetAdapterStatistics | Format-Table Name, ReceivedBytes, ReceivedUnicastPackets, ReceivedDiscardedPackets, ReceivedPacketErrors, OutboundBytes, OutboundUnicastPackets, OutboundDiscardedPackets, OutboundPacketErrors
~~~

Property availability and names vary by Windows build, NIC driver, and adapter type. Use `Format-List *` to check real exposed fields; do not assume every adapter reports all errors/discards.

### 11.2. Interpreting counter groups

| Common counter | General meaning | Caution |
| --- | --- | --- |
| `ReceivedBytes` / `OutboundBytes` | Bytes counted by adapter statistics per direction | Not equal to application goodput |
| `ReceivedUnicastPackets` / `OutboundUnicastPackets` | Unicast packets per adapter accounting | May exclude broadcast/multicast |
| `ReceivedDiscardedPackets` | Packets discarded on receive path per driver/OS accounting | Does not specify reason or component |
| `ReceivedPacketErrors` | Receive errors per adapter statistics | Not always equivalent to CRC/FCS |
| `OutboundDiscardedPackets` | Packets discarded on transmit path per accounting | Can be queue/resource/driver; do not assume firewall |
| `OutboundPacketErrors` | Transmit errors per adapter statistics | Correlate NIC/driver/switch and direction |

Virtual adapters can report different counters than physical adapters; counters typically accumulate since boot or driver init. Take two snapshots T0/T1, compute deltas, and verify the interface did not recreate/restart in between.

### 11.3. Comparing with pktmon components

Example:

~~~text
pktmon:
  packet P-120 observed at virtual adapter and vSwitch
  drop event at a subsequent component

Get-NetAdapterStatistics:
  physical Ethernet RX/TX bytes keep rising
  discard counter unchanged

Inference:
  Drop event likely occurred along the virtual/filter path
  before reaching physical adapter accounting.
  Verify component mapping and packet direction.
~~~

This is a simulated example. Not every packet drop increments adapter discard counters, nor does every counter increment correspond to a `pktmon` drop event.

### 11.4. Safe counter delta capture

~~~powershell
$T0 = Get-Date
$Before = Get-NetAdapterStatistics -Name 'Ethernet'

# Reproduce one authorized action within the agreed window.
# Wait an appropriate interval; do not flood traffic.
Start-Sleep -Seconds 10

$T1 = Get-Date
$After = Get-NetAdapterStatistics -Name 'Ethernet'

[pscustomobject]@{
    StartTime = $T0.ToString('o')
    EndTime = $T1.ToString('o')
    RxBytesDelta = $After.ReceivedBytes - $Before.ReceivedBytes
    RxDiscardDelta = $After.ReceivedDiscardedPackets - $Before.ReceivedDiscardedPackets
    RxErrorDelta = $After.ReceivedPacketErrors - $Before.ReceivedPacketErrors
    TxBytesDelta = $After.OutboundBytes - $Before.OutboundBytes
    TxDiscardDelta = $After.OutboundDiscardedPackets - $Before.OutboundDiscardedPackets
    TxErrorDelta = $After.OutboundPacketErrors - $Before.OutboundPacketErrors
}
~~~

This script is a read-only template; adjust properties for your adapter. If a property is absent, stop and inspect `Format-List *` instead of substituting a similar-looking field. Negative deltas indicate a counter reset or interface recreation—never take `abs()` to hide it.

## 12. TCP, UDP, and Sockets on Windows

`pktmon` shows which components packets traversed; socket views verify whether the TCP/UDP stack created or delivered data to an application endpoint.

### 12.1. Inspecting TCP connections

~~~powershell
# Established TCP connections
Get-NetTCPConnection -State Established |
  Sort-Object RemoteAddress, RemotePort |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Focus on destination port 443
Get-NetTCPConnection -RemotePort 443 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Fallback netstat if NetTCPIP module is unavailable
netstat -ano
netstat -s -p tcp
~~~

`OwningProcess` is a PID, not an app name; to map when authorized:

~~~powershell
Get-Process -Id 1234
~~~

Replace the PID with the actual value from output. Avoid sharing full connection/process lists broadly, as they expose internal IPs, service ports, and process names.

### 12.2. Aggregate TCP statistics

~~~powershell
# If NetTCPIP cmdlet is provided by the Windows build
Get-NetTCPStatistics | Format-List *

# TCP statistics from netstat
netstat -s -p tcp
~~~

Fields such as segments received/sent/retransmitted or connection failures are **OS-wide aggregate counters**. They do not bind directly to one process or a `pktmon` packet ID. Take deltas over the exact window and correlate with per-flow packet traces.

### 12.3. UDP endpoints and sockets

~~~powershell
# UDP listeners/endpoints
Get-NetUDPEndpoint |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, OwningProcess

# UDP protocol statistics
netstat -s -p udp
~~~

UDP lacks TCP handshakes, sequence/ACKs, or automatic TCP-style retransmissions. Packets reaching the NIC yet unread by the app may reflect WFP, IP/UDP validation, socket binding, receive buffers, process scheduling, or wrong port arrival.

### 12.4. Listen sockets and backlogs

~~~powershell
# TCP listeners
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Format-Table LocalAddress, LocalPort, State, OwningProcess

# Connections and states for the port under investigation
Get-NetTCPConnection -LocalPort 443
~~~

A listener existing does not prove its accept queue isn't full or the app is keeping up. If `pktmon` shows SYN entering the host yet clients fail the handshake, check SYN-ACKs, Windows Firewall/WFP, TCP statistics, app listeners, CPU, and Event Logs. Never raise backlog/registry limits solely due to connect timeouts.

### 12.5. TCP retransmissions do not pinpoint which hop dropped packets

If netstat TCP retransmitted rises and Wireshark shows repeated sequence ranges, TCP recovery is occurring. Packets may be dropped on LAN/WAN, by host/driver/filters, ACKs may be lost, packets reordered, or captures incomplete. `pktmon` can locate some drops **within the Windows stack**, yet once packets leave the physical NIC without reaching the peer, peer/gateway captures or telemetry are needed to isolate off-host hops.

## 13. Windows Event Log, Firewall, and WFP

### 13.1. Reading System logs by time window

~~~powershell
$Start = Get-Date '2026-12-08 10:00:00'
$End = Get-Date '2026-12-08 10:05:00'

Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    StartTime = $Start
    EndTime = $End
} |
Where-Object {
    $_.ProviderName -match 'NDIS|Tcpip|Netwtw|e1|NetAdapter|Kernel-PnP'
} |
Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

Provider names vary by driver vendor, Windows build, and hardware. The filter above is only an example; inspect the full System log in the incident window if providers are unknown. Event IDs likewise lack a universal mapping across all NICs.

### 13.2. Checking Windows Defender Firewall status

~~~powershell
Get-NetFirewallProfile |
  Format-List Name, Enabled, LogFileName, LogBlocked, LogAllowed

netsh advfirewall show allprofiles
~~~

These are read-only status checks. Firewall logging may be disabled, redirected, or miss certain drop types. Seeing no entry in `pfirewall.log` does not prove WFP didn't block: third-party callouts, IPsec, security agents, and other WFP layers still operate.

### 13.3. WFP is more than a single Windows Firewall rule

Windows Filtering Platform is Windows's filtering framework; Windows Defender Firewall is one consumer, while security/VPN products install their own callouts/providers. A drop event in a WFP-related component does not necessarily correspond to an inbound/outbound rule visible in the GUI.

When suspecting WFP:

1. Record packet tuple, direction, component, timestamp, and drop reason from ETL.
2. Check firewall profile and logging config.
3. Correlate VPN/endpoint protection/EDR/antivirus logs in the same window.
4. When approved, collect WFP state/diagnostic traces per Windows build docs.
5. Have owners identify the exact filter/callout/provider before modifying policy.

Some hosts support reading WFP state:

~~~powershell
netsh wfp show state
~~~

Output can be huge and expose sensitive details about providers, filters, layers, and policies. Export/store only in restricted locations; check `netsh` help locally before passing output-file flags. Never run firewall resets or delete WFP filters to test.

### 13.4. Distinguishing firewall blocks from application rejects

| Trace / signal | Hypothesis | Verification needed |
| --- | --- | --- |
| `pktmon` logs drop at WFP component with filtering reason | WFP policy/callout likely discarded packet | WFP provider/filter and policy logs |
| SYN reaches TCP stack, host replies RST | No listener or active stack/policy reject | Listener state, process logs, WFP |
| TCP handshake finishes, HTTP returns 403/429 | Application/auth/API policy | Web/API access logs; not a packet drop by default |
| SYN leaves client NIC with no reply | Off-host drop or broken return path | Gateway/server capture, routes, two-ended firewall logs |
| TLS handshake fails post-TCP established | TLS/certificate/protocol policy | Schannel/app logs, server cert/ALPN |

Do not call every timeout a “firewall block”. HTTP 403 is an application response; TCP RST is a transport event; a WFP drop event is a host filtering event. All three require distinct evidence.

## 14. DNS, Routing, TCP, TLS, and HTTP: Where Does pktmon Fit?

`pktmon` locates packets inside the Windows stack, so tie it to the right protocol question.

### 14.1. DNS: did query packets reach the adapter and stack?

~~~powershell
# Current adapter DNS config
Get-DnsClientServerAddress

# Client DNS cache
Get-DnsClientCache

# Query test hostname within authorized scope
Resolve-DnsName api.example.com
~~~

If DNS queries do not appear in `pktmon`:

- Cache may have answered locally without sending packets.
- DNS client may use another resolver/interface, VPN split DNS, or NRPT.
- Queries may use DoH/DoT or a proxy/local resolver instead of plaintext UDP/TCP 53.
- Filters/components excluded the packet.
- Queries occurred outside the capture window.

If `pktmon` sees queries at the NIC with a drop event at WFP/NDIS, check the matching policy/provider. If queries leave the NIC without replies returning, check resolver, routes, and resolver/gateway captures. Never blame the DNS server solely from missing reply packets in a single capture.

### 14.2. Routing and interface selection

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetIPInterface
Find-NetRoute -RemoteIPAddress 198.51.100.20

# Basic TCP reachability to an authorized endpoint
Test-NetConnection 198.51.100.20 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` checks basic reachability/TCP connect; it does not measure HTTP status, TLS trust, throughput, or end-to-end packet loss. VPNs, interface metrics, policy routing, IPv6 preference, and route caches can shift paths from naive predictions.

### 14.3. TCP handshake

In ETL/PCAPNG, correlate:

~~~text
Client → Server: SYN
Server → Client: SYN-ACK
Client → Server: ACK
~~~

If `pktmon` shows SYN on NIC RX yet dropped at an internal component, that is host-side evidence. If SYN appears on outbound NIC yet not on the server, capture at server/gateway. If SYN-ACK reaches NIC yet fails to reach TCP/IP, locate the component/filter drop. If handshake completes yet the app never accepts, check listener/worker/backlog.

### 14.4. TLS: packet transport can be healthy while handshake fails

TCP established only proves transport connection state. TLS can fail over certificate chains, hostname/SNI, TLS version/cipher policies, Schannel, mTLS, proxy interception, or clock skew. `pktmon` helps verify whether `ClientHello`/`ServerHello` packets traverse the stack or get dropped; **it cannot decrypt TLS application data by itself**.

Windows Schannel/application logs and proxy logs are typically required to inspect encrypted validation alerts. Never disable certificate validation, TLS inspection, or mTLS “to test easier”.

### 14.5. HTTP/gRPC: application responses differ from packet drops

Once TCP/TLS succeeds and encrypted app data flows, `pktmon` cannot read HTTP statuses inside encrypted payloads. Correlate:

- IIS/HTTP.sys, reverse proxy, or API gateway access/error logs.
- Request/correlation/trace IDs.
- HTTP status, TTFB, upstream connect/response times.
- gRPC method, deadline, status/trailers in endpoint logs.
- Application workers, thread pools, databases, and dependency metrics.

HTTP 502/504 can be returned by a proxy when an upstream is slow; do not assume Windows dropped packets. Conversely, WFP dropping packets ahead of the socket leaves zero request logs in the app. Correlate both sources.

## 15. Hyper-V, vSwitch, VPN, and Container Networks

### 15.1. Hyper-V host and VM

~~~text
VM application
    |
VM virtual NIC
    |
Hyper-V virtual switch
    |             |
    |             +-- Host vNIC (vEthernet)
    |
Physical uplink NIC
    |
External network
~~~

Packets may be observed at the VM vNIC, vSwitch extensions, host vNIC, and physical uplink. Capturing only the physical NIC misses VM-to-VM traffic switched locally on the vSwitch. Capturing only the host vNIC misses direct VM-to-VM virtual paths.

Read-only status commands when authorized:

~~~powershell
Get-VMSwitch
Get-VMNetworkAdapter -All
Get-NetAdapter -IncludeHidden
~~~

Availability depends on the Hyper-V role/module and permissions. Never modify switch extensions, VLANs, port ACLs, or VM network adapters during diagnosis.

### 15.2. VPN: distinguishing inner and outer packets

~~~text
Inner flow:
  10.20.0.10:53000 → 10.30.0.20:443/TCP

VPN encapsulation:
  encrypted inner packet

Outer flow:
  198.51.100.10:500 → 203.0.113.10:4500/UDP
~~~

On the VPN virtual adapter you may see inner tuples; on the physical NIC you may see only the outer peer. The `pktmon` component map helps show whether packets were observed before/after a filter or tunnel component if drivers expose those hooks. Never assume packet IDs stay identical between inner packets and outer encapsulated packets.

### 15.3. Containers and HNS/virtual networks

Windows containers can use Hyper-V isolation, process isolation, HNS, vSwitches, NAT, or overlays. Packet paths vary by mode and host config. A single `vEthernet` interface on the host does not necessarily represent all container traffic. Identify:

- Container ID/workload and isolation mode.
- HNS networks/endpoints, vSwitches, and matching adapters per permissions.
- Pre-/post-NAT IPs and ports.
- Host vs. container/VM boundary capture points.
- Windows Firewall, HNS, vSwitch, and security extension policies.

Do not read or export entire multi-tenant endpoint/network configurations when troubleshooting a single workload.

### 15.4. When a component is absent from pktmon list

Drivers/OS may not expose the component, it may not support capture, virtual paths may be offloaded, or the build lacks a provider. **Absence from the list does not prove the component is absent from the packet path.** Use Hyper-V/HNS/VPN vendor telemetry or two-sided boundary captures when needed.

## 16. Guided Diagnostic Scenarios

### Scenario A — SYN reaches NIC yet dropped at WFP

**Context:** Client cannot connect to TCP 443 on Windows Server.

**Evidence:** `pktmon` trace records SYN at physical NIC and NDIS component, followed by a drop event at a WFP-related component. Windows Firewall/WFP diagnostics at the same timestamp identify the filter/provider to investigate.

**Assessment:** Evidence shows packets were dropped along the host's WFP path. Verify the exact filter/callout and policy owner; never name a specific inbound firewall rule solely from the generic component name.

### Scenario B — SYN-ACK sent yet never leaves the right interface

**Context:** Server has a listener, client times out, and `pktmon` sees SYN reach the server.

**Evidence:** Trace shows SYN entering TCP/IP, server emitting SYN-ACK, outbound packet appearing at TCP/IP, followed by a drop event at a filter/virtual-path component ahead of the physical NIC. Adapter TX byte counters do not increase accordingly.

**Assessment:** Suspect the host outbound path post-TCP/IP. Check component/drop reason, VPN/NDIS/WFP filters, and route/interface selection; capture on the peer to confirm SYN-ACK never reached the client.

### Scenario C — Packet absent at later component with no drop event

**Context:** Packet appears at NIC yet not at TCP/IP in the ETL.

**Evidence:** Component capture selected only NIC and one other component; filters were narrow on port and omitted ICMP or inner/outer VPN paths.

**Assessment:** Cannot conclude a drop yet. Missing components or narrow filters may have hidden the packet. List components, widen scope safely, and re-test.

### Scenario D — One packet appears multiple times, not retransmissions

**Context:** PCAPNG exported from `pktmon` shows multiple identical-looking frames.

**Evidence:** ETL shows the same packet ID at NIC, NDIS filter, and vSwitch within microseconds; tuples and TCP sequences match.

**Assessment:** These are observations of one packet across components, not automatically on-wire duplicates. Check ETL packet IDs and NIC/peer captures before counting retransmissions.

### Scenario E — VPN inner flow lost while outer tunnel runs

**Context:** App over VPN times out; physical NIC still exchanges UDP 4500 packets both ways.

**Evidence:** Outer tunnel traffic continues, yet traces on the virtual adapter/inner path show drop events or packets failing to reach TCP/IP; VPN client logs record matching policy/session events.

**Assessment:** Outer tunnel liveness does not guarantee inner packets reach sockets. Check VPN components, policy, routes, MTU, and inner/outer mappings. Never blame ISP drops solely because the app receives nothing.

### Scenario F — Hyper-V VM invisible in physical capture

**Context:** Two VMs on the same host communicate, yet captures on the physical uplink show zero packets.

**Evidence:** VM traffic appears at virtual NIC/vSwitch components with no drop reasons, and both VM logs confirm active connections.

**Assessment:** VM-to-VM traffic switches inside the virtual switch without touching the physical NIC. Capture the right virtual components rather than treating an empty physical capture as packet loss.

### Scenario G — Driver/NIC drop with rising adapter discards

**Context:** Inbound packets never reach TCP stack; users report timeouts.

**Evidence:** `pktmon` logs drops on the NIC/NDIS receive path; `Get-NetAdapterStatistics` `ReceivedDiscardedPackets` rises in the same window; driver logs record reset/no-buffer events alongside matching switch counters.

**Assessment:** Strong evidence points to the receive NIC/driver path. Investigate driver version, firmware, ring/queue telemetry, and peer switch stats; never edit drivers or ring sizes outside change control.

### Scenario H — TCP handshake completes yet HTTP 504

**Context:** Client receives 504 from reverse proxy; `pktmon` shows bidirectional TCP packets and TLS records traversing the host.

**Evidence:** No host-side drop events for the flow; proxy access logs record upstream timeout and backend logs show worker/DB delays.

**Assessment:** Packet capture does not support Windows stack drops. Shift focus to proxy/backend application path; 504 is an application-layer HTTP response.

### Scenario I — DNS UDP query dropped on host

**Context:** Windows client cannot resolve hostnames on one VLAN.

**Evidence:** `pktmon` sees the DNS query on NIC RX/TX in the matching direction with a drop event at a WFP-related component; DNS Client logs timeout. Queries from another resolver/host succeed.

**Assessment:** Evidence points to host filtering affecting specific DNS queries/responses. Identify the policy/provider and packet direction; do not change DNS servers before confirming which packets drop.

### Scenario J — Packets missing due to one-way filter

**Context:** Trace captures only outbound SYN; engineer claims the server never sent SYN-ACK.

**Evidence:** Filter matched only source IP or outbound direction; peer capture and `pktmon filter help` confirm replies lay outside filter scope.

**Assessment:** No evidence of server silence. Adjust filter per local version syntax to cover both directions and capture again briefly.

### Scenario K — Unreadable TLS alert while packets pass cleanly

**Context:** TCP established; app logs TLS certificate failure while `pktmon` records zero drops.

**Evidence:** Client Schannel/app logs report certificate validation error; trace shows handshake packets passing NIC/stack while encrypted post-handshake TLS payload cannot be decoded.

**Assessment:** Endpoint TLS failures occur without packet drops. Inspect Schannel/client/server logs and certificate chains; never disable TLS verification to “fix the network”.

### Scenario L — UDP 443 not recognized as QUIC

**Context:** `pktmon`/PCAPNG shows UDP 443, yet Wireshark filter `quic` returns nothing.

**Evidence:** UDP datagrams were captured, yet QUIC version/dissector support or Initial handshake packets fell outside the window; endpoint logs confirm the app tried HTTP/3 and fell back.

**Assessment:** UDP 443 alone does not prove QUIC, nor does an empty `quic` filter rule out QUIC. Check dissector version, capture window, Initial packets, and application telemetry.

## 17. Nine-Step Workflow from Symptom to Drop Location

~~~text
User/app symptom
      |
      v
Lock down flow: IP, port, protocol, direction, time
      |
      v
Identify adapter/route/VPN/vSwitch
      |
      v
pktmon list: map component IDs
      |
      v
pktmon filter: narrow scope, both directions
      |
      v
pktmon start: short capture, right components
      |
      v
pktmon stop: preserve original ETL
      |
      v
format / etl2pcap: inspect components and protocols
      |
      v
Correlate drop reason, adapter stats, WFP,
sockets, Event Logs, and peer captures
      |
      v
Bounded conclusion + next verification step
~~~

### Step 1 — Lock down symptom and flow

Record hostname, actual IP, port, protocol, source/destination, host-relative direction, timestamp, and verbatim error. Separate DNS timeouts, TCP connect timeouts, TLS alerts, HTTP 502/504, and UDP loss.

### Step 2 — Identify the network path

Use `Get-NetAdapter`, `Get-NetIPConfiguration`, `Get-NetRoute`, and `Find-NetRoute` if supported. Record physical/virtual adapters, VPN, Hyper-V/vSwitch, NAT, and the real active interface.

### Step 3 — Record the component map

Run `pktmon list` and save ID/name/type on the exact failing machine. Mark inbound/outbound components to watch. Never copy IDs across machines or runs.

### Step 4 — Check filters and scope

Read `pktmon help filter`/`add`, save current `pktmon filter list`, ensure criteria cover both directions plus auxiliary traffic like DNS/ICMP/VPN outer. Never delete another operator's active filters.

### Step 5 — Run a short capture

Start `pktmon` with target components, minimum sufficient packet size, and ETL path in a restricted folder. Reproduce a single action, log timestamps, and stop immediately.

### Step 6 — Analyze ETL first

Run `pktmon format` to inspect packet/drop events, component IDs/names, direction, packet IDs, and reasons. Identify explicit drop events and separate them from packets simply absent at downstream components.

### Step 7 — Export PCAPNG for protocol analysis

If supported, run `pktmon etl2pcap` and open in Wireshark. Inspect TCP handshakes/retransmissions, DNS, ICMP, TLS metadata, and tuples; preserve original ETL because PCAPNG may omit full drop/component metadata.

### Step 8 — Cross-check independently

Correlate `Get-NetAdapterStatistics`, driver/NDIS events, WFP/Firewall logs, `Get-NetTCPConnection`, `netstat`, app logs, and peer captures within the same window, noting clock offsets.

### Step 9 — Report at the exact level of evidence

State which component recorded a drop, or that packets appeared at A yet were unseen at B. Document known/unknown reasons, capture limits, competing hypotheses, and safe next probes. Never alter firewalls, VPN, NIC drivers, or routes purely as guesswork tests.

## 18. When pktmon Records Zero Packets or Drop Events

An empty trace or zero drop events **does not mean the stack is fault-free**. Systematically check whether the tool watched the wrong point, filters missed traffic, or packets never reached Windows.

### 18.1. Empty-trace troubleshooting matrix

| Symptom | Possible cause | Next check |
| --- | --- | --- |
| ETL empty / not created | Capture failed to start, missing permissions, bad flag/path, command error | Check command output/exit code, `pktmon help start`, file and permissions |
| ETL exists yet zero packets | Filter too narrow, wrong IP/port, wrong interface/component, out-of-window event | `pktmon filter list`, `pktmon list`, timestamped reproduction |
| Packets at NIC yet not expected component | Component unselected/unexposed, different vSwitch/VPN path | Expand components safely, map routes/virtual paths |
| Packet events present, zero drop events | Packets processed cleanly; drop occurred off-host or unlogged by provider | Peer/gateway capture, adapter counters, app logs |
| UDP present, no QUIC seen | Non-QUIC port, missing Initial, unsupported version/dissector | Endpoint telemetry, widen start-of-session capture |
| TCP SYN present, no SYN-ACK | Reply never arrived, one-way filter, capture drop, host silent | Check both directions, server stack, routes, firewall/WFP |
| TCP handshake done yet app sees nothing | TLS/app error, listener/worker, socket/process path | Schannel, HTTP/gRPC logs, `Get-NetTCPConnection` |
| `pktmon` logs drop with unclear reason | Driver/component omits detailed reason | Record verbatim, check driver/WFP/vendor logs |

### 18.2. Verify command output and file health

After every capture/conversion command, record:

- Exact command line and output.
- Exit code if invoked from a script/shell.
- Start/stop timestamps.
- ETL path, file size, and modified time.
- Windows version, `pktmon help`, and component map.

Do not rely solely on file existence. A small ETL may capture sparse target traffic cleanly; a huge ETL may contain mostly unrelated background noise. Inspect contents via `pktmon format` and correlate a known test action.

### 18.3. Component coverage and hardware offload

Some packet paths run through NIC hardware offloads, Hyper-V switches, vSwitch extensions, VPN drivers, or security filters that do not expose full events to `pktmon`. RSS, VMQ, checksum/segmentation offload, and NIC teaming can distribute or reshape packets before or after capture hooks. Therefore:

- Do not treat `pktmon` as an isolated physical wire tap immune to offloads.
- Correlate adapter statistics, driver counters, and peer captures.
- Document offload settings when relevant, without disabling offload just to “make traces pretty”.
- If needed, capture specialized ETW/provider traces or peer/switch mirrors when authorized.

### 18.4. Packets dropped before reaching Windows

If packets do not appear at the NIC component and adapter counters record no arrivals, traffic may never reach the host. Inspect off-host points:

- Upstream switches/VLANs/ACLs, routers, firewalls, or load balancers.
- Cloud security groups/network ACLs/virtual network paths.
- VPN underlay peers, ISP routing, or upstream policers.
- Server sending replies via a different route/interface.

At that point you need peer or gateway captures with synchronized timestamps; host `pktmon` cannot pinpoint drops on a remote router it cannot see.

## 19. Combining pktmon with Other Windows Sources

### 19.1. Data sources by question

| Question | Sources to correlate | Value |
| --- | --- | --- |
| Does adapter have link/traffic? | `Get-NetAdapter`, `Get-NetAdapterStatistics` | Link state, speed, bytes/errors/discards |
| Did driver/NIC reset or error? | System Event Log, vendor diagnostics, adapter stats | Link events, driver resets, error counters |
| Which Windows component dropped packets? | `pktmon` ETL and `pktmon format` | Component, direction, packet ID, drop reason if any |
| Is firewall/WFP policy involved? | Firewall profile/logs, WFP state/diagnostics, security logs | Provider/filter/policy context |
| Does the TCP socket exist? | `Get-NetTCPConnection`, `netstat`, process logs | State, tuple, PID |
| Is a UDP endpoint bound? | `Get-NetUDPEndpoint`, `netstat -s -p udp` | Listeners/endpoints, aggregate UDP counters |
| How did DNS client query/resolve? | `Resolve-DnsName`, `Get-DnsClientCache`, DNS Client event log | Cache, resolver config, client-side errors |
| Where did TLS handshake fail? | Schannel/Application logs, proxy/server TLS logs | Certificates, protocol, trust, alert context |
| Did HTTP/gRPC reach the app? | IIS/HTTP.sys/proxy/API/application logs | Request ID, status, TTFB, upstream timing |
| Is Wi-Fi suffering radio issues? | WLAN AutoConfig events, WLAN report, AP controller telemetry | Roaming, signal, retries, disconnects |

### 19.2. WLAN and wireless adapters

When issues occur only over Wi-Fi, `pktmon` can show packets entering the wireless adapter stack yet misses radio retries/airtime. Correlate:

~~~powershell
netsh wlan show interfaces
netsh wlan show drivers
netsh wlan show wlanreport
~~~

A WLAN report generates an HTML report containing SSID, BSSID, connection timestamps, adapters, and sensitive network info—generate/export only within authorized scope. AP/controller telemetry for RSSI/SNR, channel utilization, retry rates, and roaming may be needed to diagnose the RF path.

### 19.3. Schannel and TLS

TLS errors may appear in System/Application logs depending on configuration, version, and client/server components. Query `Get-WinEvent` within the right window and inspect provider/message rather than filtering one Event ID copied from another host. TLS 1.3 encrypts many handshake messages; `pktmon`/PCAPNG alone cannot reveal certificate validation failures without endpoint logs.

### 19.4. WFP state and firewall logs

Firewall profiles show what logging level is active; WFP state shows current filters/providers yet does not prove which filter touched a specific packet. Correlate timestamps and packet tuples from ETL with policy state, firewall logs, and vendor callout logs. If deeper WFP capture is needed, follow docs/owners for that Windows build and document trace scope; never reset firewalls or remove security agents to test.

### 19.5. Performance counters and sampling

Windows Performance Monitor tracks network interface/TCP counters, though counter names and locales vary. Discover available sets first:

~~~powershell
Get-Counter -ListSet '*Network Interface*'
Get-Counter -ListSet '*TCP*'
~~~

Once a valid local counter path is confirmed, take a short sample:

~~~powershell
# Replace counter path with an actual name from Get-Counter -ListSet.
Get-Counter -Counter '\Network Interface(*)\Bytes Total/sec' -SampleInterval 1 -MaxSamples 5
~~~

English paths in examples may not exist on localized Windows or different builds. Never copy this path and assume the counter is missing; discover via `ListSet` and record real names. A 1-second sampling interval can also miss brief microbursts.

## 20. Common Reasoning Errors

1. **Seeing no packet at a later component and concluding that component dropped it.** Requires an explicit drop event or complete capture controls.
2. **Treating every packet copy as a retransmission.** `pktmon` logs the same packet across multiple components.
3. **Treating packet ID as a global ID.** IDs are valid only within one tool trace/session.
4. **Reusing component IDs from another host.** Always pull IDs from `pktmon list` on the exact host and time.
5. **Capturing only NIC when isolating between NDIS/WFP/vSwitch.** Missing intermediate components prevents pinpointing host hops.
6. **Running `--comp all` unfiltered for hours.** Bloats files, captures sensitive data, and obscures target flows.
7. **Using one-way filters.** Drops SYN-ACK, ACK, replies, or ICMP.
8. **Filtering only TCP 443 when suspecting PMTU/VPN/DNS.** Drops ICMP, outer UDP, DNS, and proxy upstreams.
9. **Assuming UDP 443 equals QUIC.** Confirm protocol/dissector/endpoint telemetry.
10. **Assuming PCAPNG retains all drop/component metadata.** Keep original ETL as source of truth.
11. **Treating a generic drop reason as a firewall rule name.** Requires provider/filter/policy evidence.
12. **Treating `Get-NetAdapterStatistics` as per-process counters.** Those are adapter-level statistics.
13. **Treating `LinkSpeed` as end-to-end bandwidth.** Reflects only local link negotiation.
14. **Treating TCP established as TLS/HTTP success.** TCP, TLS, and apps are separate layers.
15. **Treating HTTP 403/429/502 as packet drops.** Those are app/gateway responses reaching the client.
16. **Assuming empty firewall logs mean WFP did not drop.** Providers/callouts and logging scopes vary.
17. **Assuming an empty capture means zero traffic.** Could be wrong filter, component, route, interface, or window.
18. **Ignoring VPN/Hyper-V/containers.** Inner/outer and virtual paths differ from physical NICs.
19. **Omitting Windows build/driver versions.** Component coverage, `pktmon` syntax, and reason decoding vary.
20. **Sharing ETL/pcapng files without access control.** Exposes topology, hostnames, DNS, and payloads.
21. **Leaving `pktmon` running continuously.** Consumes resources, bloats traces, and collides with peer sessions.
22. **Clearing all `pktmon` filters without checking owners.** Can break concurrent captures or shared configs.
23. **Disabling firewall/EDR/VPN to verify.** Alters security posture and is not a standard diagnostic test.
24. **Using one host capture to blame an ISP router drop.** Requires peer/gateway captures or off-host telemetry.

## 21. pktmon Report Template

~~~text
Incident ID / symptom / affected user scope: ...
Host name, Windows edition/build, PowerShell version: ...
pktmon command/help version and execution privileges: ...
Date/time/timezone, clock offset, boot time: ...
Client/server, hostname, IP family, 5-tuple, protocol: ...
Flow direction relative to host: inbound / outbound / inner / outer
Adapter/interface, physical/virtual/VPN/vSwitch role: ...
Route/interface selection and NAT/proxy mapping: ...

pktmon list component map:
  ID / component name / type / role: ...
pktmon filter list before and after: ...
pktmon start options, selected components, packet size: ...
Capture start/stop timestamps: ...
Original ETL path, file size, retention/ACL: ...
pktmon counters before/after (if used): ...

Packet ID(s), tuple, direction, and timestamps: ...
Components where packet was observed: ...
Explicit drop event? verbatim component/reason: ...
Packet missing at later component? was capture scope sufficient?: ...
ETL format output and PCAPNG export version: ...
Wireshark filters / frame numbers: ...

Get-NetAdapterStatistics T0/T1: ...
System/NDIS/TCPIP/Schannel/WLAN event logs: ...
WFP/firewall/VPN/security product evidence: ...
Get-NetTCPConnection / UDP endpoint / netstat findings: ...
DNS/TLS/HTTP/gRPC/application logs and request ID: ...
Peer/gateway comparison captures or counters: ...

Proven conclusion: ...
Remaining hypotheses / missing data: ...
Filter/component/offload/clock/trace limits: ...
Next check, owner, and required privileges: ...
Approved change / rollback / validation: ...
~~~

### 21.1. Phrasing bounded conclusions

| Evidence level | Recommended wording |
| --- | --- |
| Observation | “`pktmon` recorded packet ID `0x121` at NIC and NDIS filter at 10:01:03.” |
| Drop event | “Trace logged a drop event for packet ID `0x121` at component X, reason Y per this build's output.” |
| Insufficient | “No matching observation at TCP/IP; trace did not include enough components to confirm a drop.” |
| Correlation | “`Get-NetAdapterStatistics` discard delta rose in the same window, though not yet linked to this exact packet/flow.” |
| Verification | “After approved policy change, capturing the same flow shows zero drop events and the app completes requests; monitor further for stability.” |

Never write “Windows Firewall blocked it” when you only know a WFP-related component dropped it; never write “NIC broken” just because packets missed TCP/IP; never write “packet does not exist” when capture filters excluded it.

## 22. Self-Check Questions

**Q1.** How does `pktmon` differ fundamentally from Wireshark when investigating packet drops inside Windows?

**Answer:** `pktmon` can log packet/drop events across multiple Windows components with component context; Wireshark mainly dissects packets captured at a single tap point without knowing internal stack processing.

**Q2.** Why can the same packet appear multiple times in a `pktmon` trace?

**Answer:** A packet may be observed at the NIC, NDIS filter, vSwitch, and TCP/IP components. Those entries are observations/copies of the same packet, not necessarily wire retransmissions.

**Q3.** Can component IDs from a laptop be reused on another server?

**Answer:** No. Always obtain IDs from `pktmon list` on the exact target host and capture session; topology/adapters/drivers change IDs.

**Q4.** Does seeing no packet at the TCP/IP component prove NDIS dropped it?

**Answer:** No. The component may not have been captured, filters may have dropped it, traffic took another path, trace dropped events, or the driver omitted it. You need an explicit drop event or complete-scope capture.

**Q5.** Does a WFP drop event automatically reveal the Windows Firewall rule name?

**Answer:** No. You need WFP provider/filter/policy logs or diagnostics to map the specific callout/rule.

**Q6.** Why preserve the original ETL after exporting PCAPNG?

**Answer:** ETL retains `pktmon` metadata such as component/drop reason/packet ID that PCAPNG export may omit or represent differently.

**Q7.** Should `pktmon start --comp all` run for hours?

**Answer:** Not by default. Capturing all components bloats files, consumes resources, and captures sensitive data. Use narrow filters, short windows, and needed components.

**Q8.** Is `--pkt-size 128` always enough to decode every packet?

**Answer:** No. VLANs, IPv6 extension headers, TCP options, tunnel encapsulations, and protocol headers can exceed 128 bytes. Choose packet size for your diagnostic goal and privacy limits.

**Q9.** Does `pktmon filter add -p 443` definitely match only TCP 443?

**Answer:** Never assume without checking local version help. Port filters may match multiple transports; verify exact criteria/protocol semantics on that machine.

**Q10.** Why avoid running `pktmon filter remove` right at the start?

**Answer:** Filters are host-global state and may belong to another active diagnostic session. Save current filters, check owners, and clear only per approved workflow.

**Q11.** `pktmon` sees SYN at the NIC and a drop event at a WFP component. What can you conclude?

**Answer:** Evidence shows the packet was dropped along the host's WFP-related path at that timestamp. Additional provider/filter/policy evidence is needed to identify the exact rule/callout and root cause.

**Q12.** `pktmon` sees SYN-ACK at TCP/IP yet not at NIC TX. Where should you inspect?

**Answer:** Components between TCP/IP and physical NIC, routes/virtual adapters, WFP/NDIS filters, vSwitch, and drivers. Check component maps/drop events and peer captures.

**Q13.** Can `Get-NetAdapterStatistics` link discarded packets to a specific process?

**Answer:** No. Those are adapter-level statistics. You need `pktmon` flow/packet correlation, socket/process data, and other telemetry.

**Q14.** Does `Get-NetTCPConnection` `State Established` prove an HTTP request succeeded?

**Answer:** No. It only reflects TCP state. TLS, HTTP/gRPC, and app outcomes require upper-layer logs/telemetry.

**Q15.** Does UDP 443 failing to match a `quic` filter prove no QUIC occurred?

**Answer:** No. Initial packets may be missing, dissector/version unsupported, capture started late, or packets truncated. Check endpoint telemetry and full-session windows.

**Q16.** Does a physical NIC capture missing inner VPN IPs mean the VPN failed to forward packets?

**Answer:** No. The physical NIC normally sees outer encrypted tunnel packets; inner flows appear on the VPN virtual adapter or post-decapsulation.

**Q17.** Is it abnormal for two VMs on the same vSwitch to communicate without packets appearing on the physical NIC?

**Answer:** Not necessarily. VM-to-VM traffic can switch locally inside the virtual switch without traversing the physical uplink.

**Q18.** Why record Windows build and driver versions?

**Answer:** `pktmon` syntax, component coverage, drop-reason decoding, adapter statistics, and provider/event availability depend on Windows build and drivers.

**Q19.** Does a firewall log with zero block entries prove WFP didn't drop anything?

**Answer:** No. Logging may be disabled/limited; third-party WFP callouts, IPsec, and security products can process packets outside that log.

**Q20.** Does `Test-NetConnection` succeeding prove TLS and HTTP succeed?

**Answer:** No. It tests reachability/TCP connect at a basic level without checking certificate trust, HTTP status, throughput, or backend processing.

**Q21.** Can a packet ID correlate two ETL files across two separate hosts?

**Answer:** No. Packet IDs are not global identifiers. Correlate via tuples, sequence/ACKs, timestamps, NAT mappings, and request/trace IDs.

**Q22.** If ETL omits drop reason, may you infer the reason from the component name?

**Answer:** No. Record reason/unknown verbatim, check driver/WFP/vendor logs, and report the drop location with cause undetermined.

**Q23.** Is a TCP retransmission in Wireshark a `pktmon` drop event?

**Answer:** No. Retransmission is a transport-layer analysis based on sequence/timing; a drop event is an explicit component discard recorded by `pktmon`.

**Q24.** If packets appear on outbound NIC yet never reach the server, can `pktmon` name which ISP router dropped them?

**Answer:** No. You need captures/telemetry at the gateway, peer, or ISP. Host `pktmon` observes only the host's Windows stack.

**Q25.** What should you check for HTTP 504 when TCP/TLS packets pass cleanly?

**Answer:** Proxy access/error logs, upstream timings, backend health/worker/DB logs, and request IDs. HTTP 504 is an application-layer response, not proof of Windows packet drops.

## 23. Comprehensive Lab Exercise

Practice in an **authorized Windows lab or machine**, with a test client, internal server, and reproducible TCP 443 flow. Never capture broad production traffic, disable firewall/EDR/VPN, or clear peer filters.

### Task A — Build a component map

Run `pktmon list` and `Get-NetAdapter`. Create a table of component ID/name/type, marking physical NICs, vEthernet/vSwitches, VPN adapters, and exposed stack components. Explain why component IDs from two machines cannot be compared directly.

### Task B — Capture a short flow

Read `pktmon help filter`/`start`/`stop`. Save initial `pktmon filter list`, add matching IP/port filters, and verify. Start a short capture with needed components and approved packet size; reproduce one connection; stop and preserve original ETL. Record timestamps, commands, outputs, and file size.

### Task C — Trace a packet

Export text with `pktmon format`. Pick one packet identifiable by tuple/time/packet ID. Record every component where it appears, direction, and drop event if any. If absent at a later component, list at least three explanations besides packet drop.

### Task D — Convert to PCAPNG and analyze TCP

If supported by your build, convert ETL to PCAPNG. Open in Wireshark and check SYN/SYN-ACK/ACK, TCP resets/retransmissions, and TLS ClientHello. Compare frame timestamps with ETL; explain why Wireshark packet copies are not necessarily retransmissions.

### Task E — Correlate adapters/sockets/logs

Collect `Get-NetAdapterStatistics` twice in the same window, `Get-NetTCPConnection`, `netstat` TCP statistics, and System Event Log. Compare counter deltas with `pktmon`. Explain why adapter-level statistics are not per-process counters and TCP established does not prove HTTP success.

### Task F — Distinguish WFP drop from application reject

The instructor provides two simulated traces: one with a WFP drop event, and one with a completed TCP handshake plus HTTP 403/504 in application logs. Classify each trace, identify which logs to inspect, and write a conclusion separating filtering from application responses.

### Task G — Write the report

Use the Section 21 template. Ensure the report includes:

- Flow, direction, interface/component map, and time window.
- Before/after filters, capture scope, packet size, ETL, and PCAPNG.
- Packet IDs/components/drop reasons or observation limits.
- Correlated adapter/socket/WFP/application evidence.
- One competing hypothesis and a falsifying measurement.
- Permissions/owner for next steps, retention, and data redaction.

**Passing criteria:** Learner clearly separates **packet events**, **drop events**, **unobserved packets**, **multi-component packet copies**, **TCP retransmissions**, and **application errors**; states only conclusions actually supported by `pktmon` data without turning capture gaps into drop proof.
