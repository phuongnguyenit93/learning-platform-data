# Packet Capture Evidence in Investigations: Collection, Preservation, Analysis, and Grounded Conclusions

## 1. Why Is Packet Capture Used as Evidence?

During a network incident, a dashboard may report "TCP timeout," a firewall log `ALLOW`, and an IDS emit an alert, yet none of those definitively answers **which exact packets actually traversed an observation point**. A **packet capture** supplies packets or partial packets recorded by a sensor alongside metadata such as timestamps, capture interface, and packet lengths where formats/tools support. This provides actionable evidence to test hypotheses regarding **DNS, TCP, UDP, ICMP, TLS, routing, retransmissions, handshakes, protocol anomalies, and data exchanges**.

Hypothetical incident example:

```text
10:03:11  Monitoring: API reports timeout calling payment provider.
10:03:12  Firewall: rule permits TCP/443 to provider address.
10:03:12  Client PCAP: SYN emitted, no returning SYN-ACK seen.
10:03:13  Gateway PCAP: SYN exits uplink interface.
10:03:14  Provider-side logs: no matching request found.
```

From the client PCAP, you **can confirm** several TCP SYNs were observed and no SYN-ACK appeared within capture scope; you **cannot yet assert** the provider received SYN or actively blocked it without path/destination evidence. Drawing that line is the core of disciplined investigation.

**Packet capture evidence** is a set of packet records and metadata generated, collected, stored, protected, and analyzed under an auditable workflow. PCAP is not automatically "the complete truth of the entire network"; it reflects **only what a specific sensor observed under specific conditions**.

Within **SECURITY_NETWORK_SECURITY**, this lesson connects **TCP/IP, segmentation, firewalls, VPNs, DNS, TLS, IDS/IPS, network monitoring, and cloud/Kubernetes networking** directly to incident response.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **packet evidence, flow logs, IDS alerts, application logs, and host/process evidence**.
2. Plan captures with defined **scope, authorization, timeframe, interfaces, and stop criteria**.
3. Understand limitations imposed by **SPAN/TAP, offloads, asymmetric routing, snaplen, capture drops, timestamps, and TLS/QUIC encryption**.
4. Preserve PCAP/PCAPNG with **hashes, chain of custody, read-only working copies, retention, and access controls**.
5. Use **`tcpdump`, Wireshark, TShark, `editcap`/`capinfos`** within authorized defensive and investigative scopes.
6. Analyze DNS, ARP/ND, TCP, UDP/ICMP, TLS, and HTTP/QUIC within evidential limits.
7. Correlate packets with **NAT, proxies, VPNs, IAM, EDR, Kubernetes/CNI, SIEM, and application logs**.
8. Write conclusions separating **observed, corroborated, inferred, and unknown**, with explicit confidence levels.

## 2. PCAP Is Direct Observation, Not Omniscient Observation

A packet traverses multiple locations:

```mermaid
flowchart LR
    C["Client"]
    FW["Firewall / NAT"]
    VPN["Tunnel / WAN"]
    S["Server"]
    A["Capture A: client NIC"]
    B["Capture B: firewall inside"]
    D["Capture C: firewall outside"]
    E["Capture D: server NIC"]
    C --> FW --> VPN --> S
    A -. "Observe" .-> C
    B -. "Observe before translation" .-> FW
    D -. "Observe after translation" .-> VPN
    E -. "Observe" .-> S
```

This diagram is illustrative, not a mandatory topology. Client captures can see packets **before NIC transformations**; firewall captures see pre/post-NAT; WAN captures often see only **encrypted tunnels**; server captures see flows behind load balancers.

### 2.1. Scope of a Conclusion

| Observation | Supported Conclusion | Unsupported Conclusion |
|---|---|---|
| SYN appears in client PCAP | Client stack/sensor observed SYN in capture | Server definitely received SYN |
| SYN-ACK appears at client | Matching SYN-ACK reached measurement point | Application accepted the request |
| TCP RST in capture | An RST packet was observed | Destination endpoint definitely generated RST despite middleboxes |
| DNS response carries A/AAAA | Resolver returned addresses at that time | Client definitely connected to that IP |
| TLS handshake completed | Protocol formed a channel per metadata | Principal is authorized to read all data |
| TLS Application Data | Encrypted data transferred per protocol | Knows HTTP contents without keys/endpoint logs |
| Packet missing from file | Sensor has no record within capture scope | Packet never existed on any path |
| HTTP response in cleartext PCAP | HTTP contents visible at measurement point | User holds business permission or proxy didn't modify request |

### 2.2. Difference Between Packets and Business Actions

One TCP flow can carry many HTTP/2 requests; one HTTP request can trigger multiple services and DB operations. **Packet-level evidence verifies protocol activity**, whereas proving **business impact or data exfiltration** requires app/DB/SaaS/cloud data-plane audits.

## 3. Evidence Hierarchy: Packets, Flows, Alerts, Applications

| Type | Information Provided | Limitations |
|---|---|---|
| **Full packet capture** | Headers, visible payload bytes, packet sequences, timestamps | Misses traffic on wrong vantage or capture drops; TLS encrypted |
| **Truncated packet capture** | Leading bytes up to snaplen; headers usually intact | Lacks payloads/trailers; may break deep-layer parsing |
| **NetFlow/IPFIX/sFlow** | 5-tuples, volumes, times, sampling per exporter | No packet bytes; sampling/aggregation |
| **Firewall sessions/logs** | Rules/verdicts, zones/interfaces, session state | Allow does not ensure server received or app processed |
| **IDS/IPS alerts** | Signature/behavior suspicion and engine action | Alerts do not automatically confirm compromise |
| **DNS/proxy logs** | Target names/URLs/CONNECT and policies where visible | Caches, TLS/QUIC, direct bypasses, spoofed headers |
| **EDR/process** | Processes and execution context | Doesn't prove packets traversed a specific network interface |
| **Application/API audit** | Request/action/user/outcome | May lack network path; config/tampering risks |
| **Cloud/SaaS data-plane audit** | Resource/object/tenant operations and results | Does not record generic TCP packets |

**Strong conclusions combine multiple independent layers.** When PCAPs and application logs conflict, check **clocks, NAT, proxies, retries, packet loss, sampling, and sensor coverage** before deciding which source is "right."

## 4. Legal, Authorization, and Necessity Principles

Packet capture can collect **personal data, credentials, cookies, emails, customer records, API payloads, or third-party data**. Even metadata like DNS/IPs exposes user behavior and infrastructure maps.

Before collecting:

- Verify **assets, networks, user populations, and activities fall within authorized scope**.
- Document **investigative purpose**, approval source, incident/change ID, and owner.
- Define minimal **capture points, filters, snaplen, duration, and retention** needed to answer the question.
- Restrict access and PCAP storage via **encryption and audit controls**.
- Account for **laws, contracts, privacy rules, sensitive data, and user rights**.
- Never casually decrypt TLS or collect cookies/passwords. Access raw data only with valid grounds and authority.
- When **forensic/legal holds** apply, follow internal processes and coordinate with specialized teams.

**This lesson uses only lab scenarios, dummy data, and commands for authorized systems.** Never run captures on third-party networks or collect out-of-scope private traffic.

### 4.1. Investigative Goal Dictates Evidence Granularity

For **TCP handshake** faults, header-only capture often suffices. For **HTTP payload framing** bugs in unencrypted labs, full packets may be needed. For **production TLS**, full capture still hides payloads while raising storage/exposure risks—prefer endpoint/application logs or selective metadata.

## 5. Capture Planning: Write the Question Before Pressing Start

A good capture answers **one specific question**:

```yaml
# Academic template, not a runtime configuration file.
case_id: IR-NET-LAB-012
question: "Client sends SYN, but does the server receive it?"
authorization: "approved-staging-network-owner"
network_scope: "segmented test VPC"
capture_points:
  - client-test-vm
  - firewall-inside-interface
  - server-test-vm
traffic_scope:
  source: "test-client"
  destination: "test-api"
  protocols: [tcp, icmp]
capture_window_utc: "2026-11-28T08:00:00Z/2026-11-28T08:10:00Z"
snaplen: 128
storage: "encrypted-restricted-evidence-vault"
capture_owner: network-incident-team
expected_safeguards:
  - time_sync_health_recorded
  - capture_drop_stats_recorded
  - sha256_after_stop
  - raw_copy_read_only
  - access_audit_enabled
```

### 5.1. Six Pre-Capture Questions

1. **What must be confirmed?** E.g., did TCP establish, or what did DNS return?
2. **Where to capture?** Client, firewall, TAP/SPAN, proxy, tunnel endpoint, or server?
3. **When to capture?** Window matching alert/reproduction; are clocks synced?
4. **What to capture?** Host/subnet/protocol/port/flow, capture filter, and snaplen.
5. **Who is authorized to read?** Data types and principals potentially captured in the file.
6. **How is evidence stored/handed off?** Hashing, storage, retention, chain of custody.

### 5.2. Scoping Down Reduces Data Exposure

Never default to `-i any -s 0` indefinitely in production. Unbounded full captures across all interfaces create **I/O, CPU, disk pressure, and out-of-scope data collection**. Use intentional filters and snaplen for 5-tuples/handshakes; expand only with approvals and capacity.

## 6. Choosing Vantage Points: Host, TAP, SPAN, Firewall, and Tunnel

| Vantage | Strengths | Limitations |
|---|---|---|
| **Client host** | Sees client stack and protocols before/around some offloads | Does not prove packets hit the wire |
| **Server host** | Sees what server stack receives at capture hook | May sit behind load balancer/TLS proxy |
| **Network TAP** | Copies link traffic cleanly, independent of switch mirror config | Placement, link speed, full duplex, loss/visibility |
| **SPAN/mirror port** | Flexible deployment on switches/cloud mirrors | Mirror congestion, drops, asymmetric paths, VLAN handling |
| **Firewall inside/outside** | Compares pre/post-policy and NAT | Misses alternate routes or app business outcomes |
| **Load balancer/reverse proxy** | Sees client/backend hops and TLS termination context | Two separate TCP sessions; source IP rewritten |
| **VPN/IPsec endpoint** | Can inspect inner packets post-decryption at authorized endpoint | WAN captures see only encrypted tunnels |
| **Cloud traffic mirroring** | Collects traffic from supported interfaces/resources | Cost, filters, encapsulation, service constraints |
| **Kubernetes node/CNI** | Attaches Pod/namespace and policy verdicts per plugin | `hostNetwork`, same-node, Service NAT, offloads |

### 6.1. SPAN vs. TAP

**SPAN** duplicates frames from configured sources to a mirror target port. Feeding multiple sources into a lower-bandwidth port risks **packet drops from oversubscription**. Switch mirrors can also alter VLAN tags or special frames depending on hardware.

**TAPs** capture traffic on a specific link segment, yet **never guarantee whole-network coverage**: alternate paths or under-provisioned sensors still drop packets. Evaluate duplex/aggregation, link speed, physical/logical interfaces, and drop stats.

### 6.2. Both Sides of NAT or Firewall Hold Special Value

```mermaid
flowchart LR
    C["10.0.1.10:53124"]
    F["NAT gateway"]
    I["198.51.100.20:443"]
    C -->|"Capture inside: original tuple"| F
    F -->|"Capture outside: translated source"| I
```

Knowing only a post-NAT public source IP cannot identify a specific host. When authorized, correlate **translation logs, packet tuples, ports, timestamps, and gateway/session IDs**.

### 6.3. Asymmetric Paths

Requests and responses can traverse **different interfaces or regions**. A capture showing TCP SYN without SYN-ACK may mean the reply **took another path**, not that the server stayed silent. Concluding requires extra capture points or routing/session logs.

## 7. Nature of PCAP and PCAPNG Files

**PCAP (classic pcap)** stores sequential packet records with a global header and per-packet headers, recording **timestamps, captured length, original packet length**, and packet bytes as supported.

**PCAPNG (pcap next generation)** uses structured **blocks**—Section Header Block, Interface Description Block, Enhanced Packet Block, and options—describing **multiple interfaces, timestamp resolutions, comments, interface metadata, and extra blocks**.

| Property | Classic PCAP | PCAPNG |
|---|---|---|
| Packet data and timestamps | Yes | Yes |
| Link-layer type | Typically in global header | Per-interface metadata |
| Multiple capture interfaces per file | Format-limited | Explicitly supported |
| Extensible metadata/options | Limited | Flexible |
| Tool compatibility | Broad, version-dependent | Supported by most modern tools |
| Forensic suitability | Depends on preservation workflow | Depends on preservation workflow |

**PCAPNG does not automatically provide chain of custody**, and **classic PCAP is not inherently more trustworthy simply for being older**. Evidentiary value depends on provenance, workflow, completeness, timestamps, and integrity. PCAPNG comments can also be edited—never treat them as immutable signatures.

### 7.1. Link-Layer Types and Decoding

A PCAP may hold Ethernet frames, while loopback/tunnel captures use **cooked capture, raw IP, or other link-layer formats**. Parsers must never assume every packet starts with a 14-byte Ethernet header; check `linktype`/interface metadata.

### 7.2. Packet Length vs. Captured Length

A 1,500-byte wire packet captured with 96-byte snaplen displays:

```text
Original packet length: 1500 bytes
Captured packet length: 96 bytes
```

Insufficient bytes remain to judge truncated contents. "Missing bytes" reflects **intentional snaplen**, not post-capture tampering.

### 7.3. File Format Does Not Prove Origin

A `.pcap` or `.pcapng` file can be **generated or edited by software**. Claiming "collected from interface X at time Y" requires **acquisition records, provenance, collector/source logs, and integrity validation** beyond the file extension.

## 8. Timestamps, Clock Synchronization, and Precision

In captures, timestamps are applied at the **driver, kernel, NIC, hardware, or software path** depending on platform. Separate:

- **Clock correctness:** is the sensor clock aligned with real wall-clock time?
- **Timestamp resolution:** storage granularity (microseconds/nanoseconds), which does not guarantee accuracy.
- **Timestamp accuracy:** deviation from the exact instant the packet crossed the measurement point.
- **Ordering:** packets arriving closely across multicore/queues or multiple interfaces.
- **Event time vs. analysis time:** when packets were captured differs from when Wireshark opened the file.

### 8.1. Identical Flows Across Two Sensors Carry Different Timestamps

```text
Sensor A: 10:00:00.001800 UTC  SYN sent
Sensor B: 10:00:00.004100 UTC  SYN observed
Difference: 2.3 ms observed
```

This difference **is not automatically one-way network latency** until clock offsets, capture scheduling, and mirror buffering are checked. Measuring true one-way delay demands tight synchronization and exact knowledge of capture points.

### 8.2. Timestamps in Wireshark

The UI displays **absolute, relative, time since previous captured packet, or time since previous displayed packet**. Switching display modes changes rendered numbers without modifying packet bytes. Reports should cite **UTC absolute timestamps**, timezone, resolution, and known offsets.

### 8.3. Causes of Timeline Distortion

- Unsynchronized NTP/PTP or VM host clock drift.
- Delays added by mirrors or packet brokers.
- Multi-interface PCAPNG with differing timestamp resolutions/offsets.
- Re-sorted/merged files losing original arrival ordering.
- Timezone conversion or date formatting mistakes in reports.

When combining multi-source timestamps, preserve **raw timestamps, source offset estimates, capture intervals, tool/view options, and transformation history**.

## 9. Packet Loss, Snaplen, Offloads, and False "Loss" Signals

Capture loss occurs at **NICs, ring buffers, drivers, kernels, packet sockets, userspace collectors, disks, switch SPANs, or network mirrors**.

### 9.1. Packet Drop Counters

`tcpdump` reports packets captured, received by filter, and dropped by kernel per platform rules. Counters **miss upstream drops** ahead of the sensor (e.g., SPAN oversubscription). Zero `kernel dropped` does not prove a lossless capture.

### 9.2. Snaplen

`snaplen` caps maximum saved bytes per packet. Small snaplens trim risk/cost, yet can truncate **TLS handshake metadata, encapsulation layers, HTTP headers, or payloads**. Always compare captured length against original length and note truncation limits.

### 9.3. NIC Offloading

**Checksum offload, TCP segmentation offload (TSO), generic segmentation offload (GSO), generic receive offload (GRO), and large receive offload (LRO)** cause host-captured packets to **differ from wire frames**:

- Wireshark flags **TCP checksum incorrect** on outbound packets awaiting NIC offload.
- Host packets appear larger than MTU before late NIC segmentation.
- Receive coalescing merges multiple wire packets into one host buffer.

Never blame the network from bad checksums in host captures without checking offload settings and capture points. **Never disable production offloads** just to alter display output, as performance can degrade.

### 9.4. VLANs, Tunnels, and Encapsulation

Switches/NICs can strip/insert **802.1Q tags**. Overlays like **VXLAN, Geneve, GRE, IP-in-IP, IPsec, WireGuard**, and cloud mirroring stack headers. Separate **outer/inner tuples** and termination points rather than attributing outer gateway IPs to end applications.

### 9.5. Capture Drops Differ from Network Packet Loss

A missing packet in PCAP may simply be **lost visibility**. Never automatically claim wire loss. Proving network loss requires sender/receiver captures, sequences/ACKs, retransmissions, routes, and sensor health data.

## 10. Safe Collection with `tcpdump` on Linux

These commands are **strictly for labs, staging, or authorized interfaces/assets**. Never collect out-of-scope private traffic. Root/capture capabilities are sensitive privileges.

### 10.1. List Interfaces

```bash
tcpdump -D
```

Interface `eth0` below is illustrative; identify the right interface from topology. Avoid defaulting to `-i any`, which widens scope and introduces duplicate/cooked link-layer semantics.

### 10.2. Capture Scoped Lab Traffic

```bash
# Run only on authorized test hosts/networks.
# Keeps leading bytes, limiting unnecessary payload capture.
sudo tcpdump -i eth0 -nn -s 128 -U \
  -w incident-lab-client.pcap \
  'host 198.51.100.25 and (tcp or udp or icmp)'
```

- `-i eth0` picks the interface.
- `-nn` disables name/service resolution in display.
- `-s 128` caps saved bytes per packet; may omit deep headers.
- `-U` requests packet-buffered writes where supported.
- `-w` writes binary file instead of printing payloads.
- The quoted expression is a **libpcap/BPF capture filter**.

Where authorized investigations require full payloads, `-s 0` requests max snaplen, requiring **privacy/storage review** and still not decrypting TLS.

### 10.3. Stop and Record Metadata

Stop cleanly (typically Ctrl+C). Record **tool/version, command/filter, interface, start/end UTC, captured/received/dropped stats, time-sync health, and path context**. Hash the file only **after capture stops and flushes**.

### 10.4. Ring Buffers Are Not Evidence Vaults

`dumpcap`/`tcpdump` support rotating ring buffers where old segments **get overwritten**. When an incident occurs, preserve **relevant segments**, ordering, timestamps, capture metadata, and per-segment hashes before rotation overwrites them.

## 11. BPF Capture Filters vs. Wireshark Display Filters

| Goal | Capture Filter (libpcap/BPF) | Display Filter (Wireshark/TShark) |
|---|---|---|
| Single IP | `host 198.51.100.25` | `ip.addr == 198.51.100.25` |
| TCP/443 | `tcp port 443` | `tcp.port == 443` |
| UDP/53 | `udp port 53` | `udp.port == 53` |
| DNS | `port 53` on standard ports | `dns` via dissector |
| ICMPv4 | `icmp` | `icmp` |
| ICMPv6 | `icmp6` | `icmpv6` |
| SYN without ACK | `tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn` | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |

### 11.1. Capture Filters Discard Upfront

Packets **failing the capture filter never enter the file**. Display filters cannot resurrect them. Filtering only `tcp port 443` discards **DNS, ICMP errors, IPv6, or fallback traffic**. BPF behavior also depends on **linktype, encapsulation, and platform**.

### 11.2. Display Filters Subset Saved Records

```text
tcp.analysis.retransmission
dns.flags.rcode != 0
tcp.flags.reset == 1
ip.addr == 198.51.100.25
```

These are **Wireshark display filters**, not shell commands or `tcpdump` capture filters. Field availability/behavior varies across Wireshark versions/dissectors.

### 11.3. Filters Can Skew Investigations

Seeing zero ICMP in a TCP-only capture proves nothing about network ICMP. Document initial capture filters and **all display filters applied when taking screenshots or exporting packet lists**.

## 12. Analyzing Working Copies with Wireshark/TShark

Workflow:

1. Lock the original in write-restricted storage.
2. Hash and create a **working copy**; verify copy hash if needed.
3. Filter, reassemble, and export solely from the working copy.
4. Record **tool versions, filters, commands, timestamps, derived artifacts, and hashes**.
5. Reference packet/frame numbers paired with **source evidence ID**, never screenshots alone.

### 12.1. Inspect Metadata

```bash
capinfos incident-lab-client.pcap
```

Output varies by version, showing **file type, link encapsulation, packet count, capture duration, size, and data rates**. File metadata never proves sensor completeness or clock accuracy.

### 12.2. Print Fields Without Payloads

```bash
tshark -r incident-lab-client.pcap \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.flags
```

For IPv6 or UDP packets, TCP/IPv4 fields print blank—this is normal, not corruption. Include matching fields.

### 12.3. Inspect TCP SYN Packets

```bash
tshark -r incident-lab-client.pcap \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e tcp.stream
```

This is a **read-only file command** generating zero traffic. Field names vary by version; document the version used.

### 12.4. Caution with "Follow Stream"

**Follow TCP/HTTP Stream** exposes **cookies, credentials, tokens, or PII** in cleartext or authorized decrypted traffic. Inspect/export only under authorization, never pasting raw payloads into public tickets.

## 13. Hashing, Chain of Custody, and Integrity

**Cryptographic hashes** verify bytes have not changed relative to a recorded digest. SHA-256 is standard for verifying PCAP/PCAPNG integrity.

### 13.1. Preservation Steps

1. Stop capture and confirm file is cleanly closed.
2. Record **path/name, size, acquisition time, tool/version, interface, filter/snaplen, capture owner**.
3. Compute **SHA-256** on the original.
4. Move original into **restricted evidence storage** with access auditing/integrity controls.
5. Create a working copy; verify integrity across transfers/copies.
6. Log **every acquisition, transfer, access, transformation, and export**.
7. Enforce retention/legal holds per policy.

### 13.2. Computing Hashes (Read-Only)

Linux:

```bash
sha256sum incident-lab-client.pcap
```

Windows PowerShell:

```powershell
Get-FileHash -LiteralPath '.\incident-lab-client.pcap' -Algorithm SHA256
```

Compute hashes on **real closed files**, never copy dummy values from docs. Modifying even a PCAPNG comment changes the hash.

### 13.3. Chain-of-Custody Record

| Field | Purpose |
|---|---|
| Evidence/case ID | Identification and case linkage |
| Collector/authorization | Who collected under which approval |
| Capture point/interface | Location and network scope |
| Start/end UTC | Collection timeframe |
| Capture tool/version/command | Reproducibility |
| Filter/snaplen/linktype | Coverage and limitations |
| Drop/clock status | Data quality |
| File type/bytes/hash | Integrity and format |
| Storage/retention | Access governance |
| Custody/analysis log | Who handled it and created derived artifacts |

### 13.4. Hashing Does Not Prove Historical Authenticity

Identical hashes **do not prove** packets came from source X, clocks were accurate, captures were lossless, or no tampering occurred **prior to initial hashing**. Forensic weight rests on **capture provenance, source integrity, and documented custody**, not a SHA-256 string alone.

## 14. Evidence Manifest: Turning Raw Files into Auditable Evidence

A bare `incident.pcap` cannot explain **who captured it, what filter ran, whether it is the original, or whether clocks were synced**. Maintain a separate version-controlled manifest tied to the incident/case.

```yaml
# Academic template; populate real hashes/sizes during authorized execution.
evidence_id: PCAP-IR-012-A
case_id: IR-NET-LAB-012
classification: restricted-network-evidence
original_filename: incident-lab-client.pcap
file_format: pcap
file_size_bytes: TO_BE_MEASURED
sha256: TO_BE_CALCULATED
capture:
  point: test-client-eth0
  collector_role: network-incident-team
  authorization_reference: approved-lab-change
  start_time_utc: "2026-11-28T08:00:00Z"
  end_time_utc: "2026-11-28T08:10:00Z"
  tool: tcpdump
  tool_version: VERIFY_ACTUAL_VERSION
  interface: eth0
  snaplen: 128
  capture_filter: "host 198.51.100.25 and (tcp or udp or icmp)"
  timestamp_source: RECORD_FROM_PLATFORM
  known_clock_offset: UNKNOWN
  capture_drops: RECORD_ACTUAL_COUNTERS
storage:
  original_store: restricted-evidence-vault
  allow_overwrite: false
  access_audited: true
limitations:
  - truncated_payload_due_to_snaplen
  - only_one_interface_observed
custody:
  - action: collected
    actor_role: authorized-responder
    time_utc: "2026-11-28T08:10:00Z"
```

Uppercase placeholders are **fields to populate**, never reported as real measured numbers. Store manifests alongside evidence with update history; where required, apply digital signatures or immutable storage.

### 14.1. Evidence Identity Differs from Filename

Multiple captures share names like `capture.pcap`. **Evidence IDs** must bind to a specific artifact with hash/size/source—never rely solely on filenames.

### 14.2. Bidirectional Traceability

Every screenshot, flow table, CSV, or packet export in a report must cite **evidence ID + packet/frame number + file/tool/version/filter**. Conversely, manifests list all derived artifacts and why they were generated.

## 15. Working Copies, Merging, Slicing, Redaction, and Derived Artifacts

Investigators routinely **slice time windows, export single TCP streams, or merge multi-sensor captures**. While valid analytically, the output **is no longer the original**.

### 15.1. Artifact Classification

| Artifact | Role | Rules |
|---|---|---|
| Original capture | Initial collected evidence | Write-protected, hashed, custody-tracked |
| Working copy | Routine analysis | Linked to original, hash-verified |
| Time-sliced PCAP | Triage subset | Record filter/time/tool/version |
| Merged PCAPNG | Multi-sensor comparison | Preserve source file IDs and clock uncertainty |
| Redacted/anonymized PCAP | Controlled sharing | Never present as raw evidence; document transforms |
| CSV/JSON packet fields | Query/chart extracts | Record dissector/version/fields and data loss |
| Screenshot | Illustration | Never replaces source file + reproducible filters |
| Reassembled stream | Segment-derived view | Note gaps/retransmissions and privacy controls |

### 15.2. Transformations Can Alter Analytical Results

Saving display-filtered packets can strip **SYN, DNS, ICMP, retransmissions, or context**. Merging/sorting alters frame numbers and ordering. Redacting IPs breaks NAT/session matching. Therefore:

1. Never edit originals directly.
2. Hash derived files upon creation.
3. Record **commands, filters, source evidence IDs, and byte offsets/packet numbers where applicable**.
4. Document how transforms affect **headers, timestamps, fields, and checksums**.
5. Never hand a redacted copy to a reviewer pretending it is the raw original.

### 15.3. External Sharing

A full PCAP may hold out-of-scope user data. Handing artifacts to partners requires **data minimization, legal/contract approval, encryption, recipient verification, retention, and secure transfer**, ideally via derived subsets containing only relevant packets.

## 16. File Validation: Integrity Differs from Decode Correctness

A file with a matching SHA-256 can still be **structurally malformed at capture time** or truncated by a full disk. Separate technical checks:

1. **Integrity check:** do file hash and size match recorded values?
2. **Format check:** do tools parse PCAP/PCAPNG headers and blocks cleanly?
3. **Capture completeness:** packet counters/drops, snaplen, timing, missing interfaces.
4. **Analytic coverage:** does sufficient traffic exist to answer the question?

### 16.1. Read-Only Command Examples

```bash
capinfos incident-lab-client.pcap
tcpdump -nn -r incident-lab-client.pcap -c 10
tshark -r incident-lab-client.pcap -q -z io,stat,60
```

The final command displays 60-second statistics when supported by TShark. **Never equate tool-read packet counts with wire packet counts** if snaplen/filters/drops/vantage constrained visibility.

### 16.2. Unclosed Files or Partial Writes

A crashing capture process or full disk leaves truncated files. Parsers may read leading packets and error at EOF. Document **readable packet count, parser errors, and trustworthy timeframe**; never patch original file tails just to silence errors without preserving an untouched original.

### 16.3. Hashing Does Not Police Analysis Integrity

An analyst who accidentally filters out packets refuting a hypothesis still keeps the original hash intact. **Reproducible queries, full context, and peer review** must complement cryptographic integrity.

## 17. PCAP Triage Workflow Before Inspecting Individual Packets

Never open a multi-GB file and randomly click "Follow TCP Stream." Start from **the investigative question and metadata**.

### 17.1. Suggested Sequence

1. Verify **evidence ID, hash, size, capture point, time window, filter, and snaplen**.
2. Verify **PCAP/PCAPNG parsing, link-layer type, packet count, and drop indicators**.
3. Check **top protocols/endpoints/conversations** relevant to the case.
4. Isolate **relevant flows/streams** matching alerts/times/resources.
5. Inspect **handshakes, DNS, ICMP, TCP sequences, TLS, and application metadata**.
6. Compare **multi-vantage** captures where available, respecting clock/translation bounds.
7. Correlate **flow/firewall/NAT/VPN/process/app/SIEM events**.
8. Formulate **hypotheses and counter-evidence**, documenting conclusions and uncertainty.

### 17.2. Initial Summary Commands

```bash
# Read authorized PCAP; generates zero traffic.
tshark -r incident-lab-client.pcap -q -z conv,tcp
tshark -r incident-lab-client.pcap -q -z endpoints,ip
```

Some statistics require protocol recognition; IPv6 conversations need matching IPv6 variants. Never label the top-byte peer an attacker without checking **business baselines and traffic direction**.

### 17.3. Record Settings in Investigation Notes

Log **Wireshark/TShark version, profile, name resolution settings, reassembly preferences, and enabled dissectors**, as these alter how UI groups flows or flags errors.

## 18. Ethernet, VLAN, ARP, and Neighbor Discovery in Evidence

Network faults often start below TCP.

### 18.1. Ethernet

Ethernet frames carry destination/source MACs, EtherType, payload, and optionally **802.1Q VLAN tags**. Host captures typically omit **preambles and FCS**, while NICs/switches handle checksums/tags outside observation hooks.

Never claim "frame lacks FCS so it is invalid" since most capture paths **strip FCS**.

### 18.2. ARP in IPv4

ARP resolves IPv4 addresses to MACs within an L2/broadcast domain. In lab PCAPs:

```text
Who has 10.0.1.1? Tell 10.0.1.10
10.0.1.1 is at aa:bb:cc:dd:ee:ff
```

Inspect **ARP requests/replies, repeated unresolved queries, and IP/MAC shifts**. Remember MAC spoofing, proxy ARP, virtual MACs, and VM mobility complicate interpretation.

### 18.3. IPv6 Neighbor Discovery (ND)

IPv6 replaces ARP with **ICMPv6 Neighbor Solicitation/Advertisement and Router Solicitation/Advertisement**. Filtering only `arp` and `icmp` misses **ND/ICMPv6**; adjust filters and understand IPv6 link-local multicast scope.

### 18.4. Analyzing Address Conflicts

When MAC/IP mappings change, cross-check **DHCP leases, switch CAM/port security, ARP/ND caches, VM migrations, and failovers**. Never label ARP spoofing from a single new MAC reply without checking baselines, approved changes, and multiple sources.

## 19. IPv4/IPv6, Fragmentation, ICMP, and MTU

### 19.1. Basic IP Fields

For IPv4, check **source/destination, TTL, protocol, flags, identification, fragment offset, and total length**. For IPv6, check **Next Header, Hop Limit, extension headers, Fragment Header when present**, and addresses.

### 19.2. Fragmentation Complicates Filtering and Decoding

Trailing IPv4 fragments **lack TCP/UDP port fields**, so port-specific BPF filters like `tcp port 443` can drop non-initial fragments. IPv6 uses a dedicated Fragment Header. Reassembly requires **all fragments and ordering**; missing fragments cause incomplete payload errors.

### 19.3. ICMP Is an Error Signal, Not Just Ping

ICMPv4/ICMPv6 carry **Destination Unreachable, Time Exceeded, and Packet Too Big** (IPv6), aiding **route failure and Path MTU Discovery** diagnostics.

When TCP times out or UDP goes unanswered, look for related ICMP errors; missing ICMP may still reflect **filtering, rate limiting, or off-path routing**, not router silence.

### 19.4. MTU and PMTUD

Large payloads hanging while small packets pass suggests **PMTUD failure**, path MTU limits, tunnel overhead, or ICMP blocking. PCAPs show **IPv4 DF, packet sizes, ICMP fragmentation-needed, or ICMPv6 Packet Too Big**, though conclusions require correlating network paths and app limits.

### 19.5. TTL/Hop Limit Does Not Identify "Who the Attacker Is"

TTL/Hop Limit hints at remaining hops, yet **initial TTLs vary by OS**, NAT/tunnels/paths shift, and capture vantages differ. Never deduce geography, OS, or intent with certainty from TTL alone.

## 20. TCP Three-Way Handshake as an Evidence Chain

A typical TCP handshake:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN seq=x
    S->>C: SYN,ACK seq=y ack=x+1
    C->>S: ACK ack=y+1
```

States to separate in captures:

| Observation | Supported Inference | Insufficient to Conclude |
|---|---|---|
| One or more SYNs | Source attempted TCP setup | Server received SYN |
| SYN followed by SYN retransmissions | No matching reply observed at stack/vantage | Destination intentionally blocked or attack |
| SYN-ACK | Point observed reply from matching address/tuple | Application authenticated user |
| RST replying to SYN | Connection refused/reset per observation | Actual server generated RST when middleboxes exist |
| Three-way handshake completes | TCP established per observed packets | HTTP/gRPC/TLS/business action succeeded |
| FIN/ACK | Orderly close signal | App finished processing all requests |
| Mid-session RST | Session reset | Definitely malicious injection |

### 20.1. Comparing Both Sides on Connection Failure

```text
Client capture: SYN SYN SYN
Server capture: no matching SYN
Gateway capture: SYN observed on inside, not on outside
```

This points toward a gateway/route/filter issue, subject to checking **capture coverage and NAT**. If gateway outside sees SYN while server capture does not, loss could sit on the intermediate path; pinpointing a specific router still needs evidence.

### 20.2. TCP Options

MSS, window scaling, SACK permitted, and timestamps aid **throughput, reordering, and MTU** diagnostics, yet option presence does not prove exact OS fingerprinting or exploits.

## 21. TCP Retransmissions, Duplicate ACKs, Out-of-Order, and Zero Window

Wireshark emits labels such as:

```text
TCP Retransmission
TCP Fast Retransmission
TCP Dup ACK
TCP Out-Of-Order
TCP Previous segment not captured
TCP ZeroWindow
TCP Window Full
```

These are **analysis heuristics** derived from observed packet sequences, not TCP header flags. Output depends on completeness, capture direction, and preferences.

### 21.1. What Does a Retransmission Prove?

If a sender resends an earlier sequence range, it is a **retransmission indicator at that vantage**. Causes include:

- Original packet lost in transit.
- Return ACK lost or delayed.
- Reordering, congestion, network jitter.
- Capture sensor dropped the packet/ACK.
- Normal TCP stack recovery algorithms.

**Never conclude "network drops 10% of packets" from Wireshark retransmission counts** without inspecting sender/receiver views, duplicate observations, and capture drops.

### 21.2. Duplicate ACKs and SACK

Duplicate ACKs/SACK blocks show the receiver holds non-contiguous sequence ranges; combine **sequence numbers, advertised windows, ACK numbers, and timestamps** to test loss vs. reordering hypotheses.

### 21.3. Zero Window

`TCP ZeroWindow` reflects the receiver advertising a 0 window, often tied to **applications failing to drain buffers** or performance stalls. Never assume a network block when receive windows hit zero.

### 21.4. Missing ACKs Trigger False Warnings

A mirror sensor seeing **only one direction** emits different retransmission/out-of-order flags than bidirectional captures. Check **capture point, bidirectional visibility, `tcp.analysis.lost_segment`, drop stats, and packet numbers** before concluding.

## 22. TCP Stream Reassembly and Limits When Proving Application Data

TCP is a byte stream; application message boundaries need not align with packet boundaries. One HTTP request can span many TCP segments, or multiple requests share one connection.

### 22.1. Reassembly Is Inferred

Wireshark/TShark build streams using **TCP sequence numbers, out-of-order/retransmission handling, and dissector logic**. Missing segments or short snaplens leave **holes** or corrupt upper-layer parsing.

### 22.2. TCP Stream Index Is Not an Identity

`tcp.stream == 4` is only an **internal dissector index within the open file/session**. Slicing or merging files shifts numbers. Cite **evidence ID + packet numbers + tuple + time + analyzer version**, never stream index alone.

### 22.3. HTTP in Cleartext Labs

In authorized unencrypted HTTP, PCAPs expose **method, path, `Host`, headers, body, and status**. Yet:

- `200 OK` does not prove proper authorization; the body may be a login redirect or error page.
- Proxies rewrite headers or split requests into two network legs.
- Cookies/`Authorization` headers are secrets—never publish raw.
- Gaps/fragmentation/compression yield incomplete payload views.

### 22.4. HTTPS, HTTP/2, and Multiplexing

For TLS, passive captures see encrypted records and connection metadata. HTTP/2 multiplexes concurrent streams on one TCP connection, so **one TCP flow does not equal one HTTP request**. Use endpoint/proxy/app logs for routes, user identities, and business actions without authorized decryption.

## 23. DNS in PCAPs: Queries, Responses, Caches, and Time-Aware Attribution

DNS shows which domains clients queried and separates resolution failures from network path faults.

### 23.1. Typical DNS Transaction

```text
Client -> Resolver: Query A api.partner.example.com
Resolver -> Client: Response NOERROR, A 198.51.100.25
Client -> 198.51.100.25: TCP SYN
```

Three consecutive events support the hypothesis that the client used the DNS IP, yet still require **source process, resolver context, cache/TTL, and flow identity**. A DNS response alone does not prove the client connected to that address.

### 23.2. Key Fields to Inspect

| Field | Question |
|---|---|
| Transaction ID | Do query and response align within scope? |
| QNAME/QTYPE | Which name and record type did the client ask for? |
| RCODE | NOERROR, NXDOMAIN, SERVFAIL, or other error? |
| Answer records/TTL | Returned addresses and expected cache lifetime? |
| Query/response timestamps | Observed RTT, bounded by sensor clocks? |
| Source/resolver IP/port | Who queried, who answered? |
| EDNS(0)/TCP | Payload size, truncation, retries/fallback? |
| DNSSEC-related fields | Validation/AD-flag context present? |

### 23.3. DNS Over UDP and TCP

DNS uses more than UDP/53. TCP/53 handles **large replies, truncation fallbacks, authorized zone transfers, and protocol needs**. Capturing UDP/53 alone misses related flows.

### 23.4. Missing DNS Queries

Reasons include **OS/app caches, local resolvers, NodeLocal DNSCache, DoH/DoT, hardcoded IPs, proxy DNS resolution, or lookups predating the capture window**. Missing DNS in a file **does not prove** the client bypassed DNS.

### 23.5. DNS Tunneling Hypothesis

High unique/long QNAME counts and unusual cadence can suggest encoded subdomain data, yet **telemetry, TXT verification, CDNs, and search-suffix retries** mimic this. Verify via process/endpoint data, domain ownership, request context, and data-access audits.

### 23.6. DNS History Reliability

Never run `nslookup` today to retroactively explain a days-old flow. DNS answers shift with **TTL, CDN, split-horizon, resolver, and time**. Retain historical DNS logs with timestamps/sources in SIEM for attribution.

## 24. TLS Evidence: Seeing a Handshake Does Not Mean Seeing the App

TLS protects contents and authenticates peers per config. Passive TLS captures **cannot read HTTP request bodies, cookies, or credentials**. This protects privacy while bounding network-sensor visibility.

### 24.1. Usable Signals

- Source/destination, protocol/port, packet lengths/timings.
- Visible TLS ClientHello metadata: offered versions, cipher suites/extensions, unhidden SNI.
- Client-offered ALPN when handshake metadata is observable.
- Handshake completion/alerts as determinable by vantage and protocol.
- TLS record sizes/directions—**not cleartext HTTP**.
- Endpoint logs covering **negotiated protocols, certificate validation, and authenticated clients**.

### 24.2. TLS 1.3 and Certificate Visibility

In TLS 1.3, **most handshake messages including server certificates are encrypted once handshake keys derive**. Passive PCAP observers often cannot view the server certificate. Never report "PCAP proves CA/certificate X" when those fields aren't visible; use **client/server/proxy logs or authorized session secrets**.

### 24.3. SNI and ECH

SNI exposed hostnames in earlier ClientHellos, yet **Encrypted ClientHello (ECH)** conceals real names where supported. Visible SNI also never proves **SaaS tenant, user identity, or HTTP route**.

### 24.4. `SSLKEYLOGFILE` and Lab Decryption

Some TLS clients/apps export **session secrets** to decrypt captures in Wireshark. These secrets are **extremely sensitive**:

- Use solely in **labs or explicitly approved investigations**.
- Never paste TLS secrets into tickets, Git repos, or broad-access SIEMs.
- Never harvest secrets from out-of-scope user devices/apps.
- Protect key material with encryption, scoped retention, and audits.
- Label decrypted views as **derived analysis**, separate from original PCAPs and secret sources.

**Server certificate private keys alone cannot decrypt modern forward-secret TLS sessions**, especially TLS 1.3. Never demand exporting production private keys without extraordinary justification and controls.

### 24.5. TLS Failure Analysis

Failures stem from **cert hostname/CA trust, expired certs, unsupported TLS versions/ciphers, SNI routing, mTLS client certs, ALPN mismatches, or middleboxes**. PCAP isolates the failing handshake stage, yet **client/server TLS error logs** are normally needed for the exact validation reason.

## 25. UDP, QUIC, and HTTP/3: Never Force TCP Logic Mechanically

UDP lacks TCP three-way handshakes and sequence/ACK semantics. Seeing an outbound UDP datagram at the sender does not prove receipt/processing; check **responses, destination captures, app logs, or ICMP errors**.

### 25.1. QUIC

QUIC runs over UDP with built-in encryption and connection management. HTTP/3 runs over QUIC where supported, commonly on **UDP/443**.

Key points:

- **QUIC Connection IDs** keep logical connections alive across address/port changes (connection migration).
- 5-tuples can change mid-connection—do not count each change as a separate session.
- QUIC packets expose headers/metadata while protecting payloads/application data.
- Never apply Wireshark `tcp.analysis.retransmission` to QUIC.
- Correlate **QUIC-aware endpoint/server telemetry**, handshakes, and transport logs where available.

### 25.2. QUIC Initial and Decryption Limits

Dissectors parse certain QUIC Initial fields per spec, yet this **does not grant visibility into HTTP/3 contents**. Never assume dissecting Initial handshake frames recovers request bodies.

### 25.3. UDP Anomalies Are Not Automatically Exfiltration

UDP/443 can be legitimate HTTP/3; DNS, VPNs, real-time media, and telemetry also use UDP. Evaluate UDP alerts against **baselines, destinations, applications, volumes, and policies**, not protocol numbers alone.

## 26. VPNs, Tunnels, and Overlays: Outer Traffic Differs from Inner Traffic

On an Internet/WAN capture, a VPN often exposes only **outer packet metadata**:

```text
Remote client public IP
  -> VPN gateway public IP
  encrypted tunnel payload
```

At an authorized decryption vantage (VPN endpoint, virtual interface, or target service):

```text
VPN-assigned private IP
  -> internal application server
  inner TCP/UDP packets
```

### 26.1. Do Not Conclude from Outer IPs

One VPN gateway serves many users/sessions. WAN captures show **tunnel endpoints**, not the **inner request's** source address or user.

### 26.2. Tunnel Types

**IPsec/ESP, WireGuard, GRE, VXLAN/Geneve, IP-in-IP, and service mesh overlays** stack headers. Not all encrypt payloads; **encapsulation** and **confidentiality** are separate properties.

### 26.3. VPN Attribution

Correlate **user/device/session IDs, assigned tunnel IPs, start/end times, client/public NAT mappings, VPN gateway logs, and inner packet captures**. When tunnel IPs rotate, historical mappings are mandatory.

### 26.4. TLS Termination at Load Balancers

Client→LB and LB→backend are often **two independent TCP/TLS connections** with distinct tuples. Sequence numbers and TLS session IDs will not match. Link business requests via **LB access logs, trusted request/trace IDs, and backend audits**.

## 27. NAT, Proxies, and Load Balancing: Avoid Misattributing Sources

Pre- and post-SNAT connections look like:

```text
Inside:
  10.42.17.8:53124 -> 198.51.100.25:443

Outside:
  203.0.113.10:61005 -> 198.51.100.25:443
```

Public IPs here are documentation addresses. To join both views:

- Match **protocol, pre/post source/dest IP/port, gateway/session IDs, and timestamps**.
- Account for clock offsets and aggregation/capture drops.
- Check whether single or multiple DNAT/SNAT stages occurred.
- Never join solely by `src_ip`, since public NAT IPs serve many clients.
- Watch for port reuse over time.
- With proxies, expect **connection pooling, multiplexing, or TLS termination**, not simple NAT.

### 27.1. An IP Is Not a User

One NAT IP can mask an entire Pod fleet, VMs, or VPN pool. **Never identify a user/process from an IP alone.** Link via VPN identities, host processes, Pod UIDs, or API principals with time-bounded evidence.

### 27.2. Load Balancing

Clients see a **virtual IP**, while backend captures see the **LB/proxy or node source IP**. TCP pass-through or Direct Server Return behaves differently. Understand **LB mode, SNAT settings, PROXY protocol, trusted client-IP forwarding, and backend routing**.

### 27.3. Trusted Headers

HTTP `X-Forwarded-For`/`Forwarded` aid attribution only when **trusted proxy chains** are secured and client-supplied values are stripped/overwritten per policy. Unvalidated headers are not network evidence.

## 28. Packet Capture in Kubernetes and Container Networking

Pods normally isolate **network namespaces** while containers inside one Pod share networking (not always PID namespaces). Node dataplanes/CNIs, kube-proxy or eBPF, Services/EndpointSlices, overlays, and service meshes all reshape packet paths.

### 28.1. Observable Vantages

| Capture Point | What May Be Seen | What to Check |
|---|---|---|
| Pod network namespace | Pod TCP/UDP within scope | Same-Pod containers, sidecars |
| Node host interface | Pod egress pre/post-NAT per path | Multi-Pod sharing, offloads |
| CNI/eBPF observer | Flow identity/policy verdicts per plugin | Implementation/coverage |
| Service mesh sidecar | Upstream/downstream sessions | TLS termination, workload identity |
| Cloud VPC mirror/flow | Node/ENI/overlay metadata | Lacks Pod UID natively |
| Destination Pod/service | Post-Service-routing traffic | Source IP preservation/SNAT |

### 28.2. Pod IP Lifecycle

Pods restart and IPs are recycled. Tie PCAPs to workloads via:

```text
cluster ID + node ID + Pod UID
  + Pod IP allocation interval
  + container ID / process if available
  + capture timestamp
  + CNI/Service translation context
```

Never run `kubectl get pods` today to attribute packets from days ago without historical inventory.

### 28.3. NetworkPolicy and Evidence

A `NetworkPolicy` object states **intended configuration**, whereas packet captures and CNI policy verdicts show **enforced behavior**. If traffic appears to bypass a deny policy, inspect **additive policies, selectors, `hostNetwork`, CNI enforcement, DNS/node-local paths, and capture position**.

### 28.4. Service ClusterIP

Traffic to a Service VIP gets DNATed to a backend Pod IP; pre- and post-translation sensors show different tuples. Never count them as two business requests or blame all node-NAT traffic on one Pod without mappings.

## 29. Cloud Networking: When PCAP Suffices vs. When Cloud Audits Are Needed

Cloud infrastructures span Internet NAT, private endpoints, peering/transit, load balancers, VPN/Direct Connect/ExpressRoute, serverless networking, and internal provider API paths.

### 29.1. AWS

Traffic mirroring/capture supports specific ENI/instance/resource types per feature; **VPC Flow Logs** provide scoped, aggregated flow metadata, not full payloads. Use **CloudTrail management/data events, Network Firewall/VPC endpoint logs, and instance/process logs** to verify API callers and policy changes.

### 29.2. Google Cloud

**Packet Mirroring** and VPC Flow Logs carry scope and product constraints; Cloud NAT, firewall logs, Cloud Audit Logs/Data Access, and VPC Service Controls supply complementary evidence. Capturing a flow at a VM never proves which **target bucket/tenant resource** was accessed.

### 29.3. Azure

Depending on service/config, use **Network Watcher packet capture**, Azure Firewall/Virtual Network Flow Logs, and resource diagnostic/Activity Logs. Never assume every managed service supports VM-style mirroring or that legacy NSG Flow Logs apply to new deployments.

### 29.4. Private Endpoints and Multi-Tenancy

An HTTPS connection to a provider via private endpoint can have **valid network reachability** while targeting an **unauthorized account/bucket/tenant**. Captures neither decrypt nor reveal ownership; use **IAM/resource/endpoint policies and data-plane audits**.

### 29.5. Cloud Acquisition Provenance

When using cloud packet mirroring, record **resource IDs, VPC/VNet/project/subscription, mirror source/filter/target, encapsulation, capture timestamps, region, cloud account principal, and changes**. Mirroring setup itself is an auditable control-plane event.

## 30. Linking PCAPs with IDS/IPS, Zeek, NetFlow, and SIEM

An IDS alert identifies **which flow to open**; PCAP verifies sequence/packet data; endpoint logs confirm outcomes. Workflow:

```mermaid
flowchart TD
    ALERT["IDS/SIEM alert"]
    FLOW["Identify sensor, tuple, time, flow ID"]
    PCAP["Find relevant PCAP evidence"]
    QUAL["Check capture quality and hash"]
    ANALYZE["Protocol analysis + hypotheses"]
    CORR["Correlate host/app/IAM/NAT"]
    REPORT["Evidence-backed conclusion"]
    ALERT --> FLOW --> PCAP --> QUAL --> ANALYZE --> CORR --> REPORT
```

### 30.1. Suricata EVE and Packet Evidence

Suricata events record `flow_id`, signature ID/revision, src/dst, timestamp, engine action, and metadata. **`flow_id` is scoped to that sensor/event context**, not a global join key across appliances. Record sensor ID, time, and tuple.

### 30.2. Zeek Connection UID

Zeek `uid` links Zeek protocol logs for one connection within scope, yet is not a **VPN session ID, authenticated user ID, or application request ID**. PCAP checks what Zeek saw, while logging/capture drops and dissectors can still create discrepancies.

### 30.3. NetFlow/IPFIX

NetFlow/IPFIX records 5-tuples/bytes/timings per exporter, yet **sampling and aggregation** cause flow counts to differ from packet captures. Never expect flow logs to hold payloads or user identities.

### 30.4. SIEM Correlation Requires Provenance

When ingesting packet summaries into SIEM, include:

- Evidence ID/hash.
- Source sensor/vantage point.
- Capture time window/clock quality.
- Packet numbers/5-tuple/flow ID.
- Analysis tool/version/filter.
- Derived indicators with confidence.

**Never ship raw full PCAPs containing secrets to SIEM when metadata suffices.** Keep raw files in the evidence vault; store access-controlled references in SIEM.

## 31. Linking Packets to Processes, Identities, and Application Actions

Wire packets normally omit **process names, OS users, Kubernetes ServiceAccounts, IAM principals, or business objects**. Combine:

| Need to Know | Supplementary Evidence |
|---|---|
| Which process opened TCP connect | EDR, host audit, socket/process execution IDs |
| Which user held VPN IP | VPN/IdP session logs with time interval |
| Which Pod owned IP | Orchestrator lifecycle + CNI/node mapping |
| Which SaaS tenant/recipient | SaaS/API audits, identity/account logs |
| Which cloud storage object was written | Data-plane operation logs and resource policies |
| Which API route was called | Gateway/app logs, trusted trace/request IDs |
| Which file was read | OS/app/DB file/object access audits |
| Which firewall rule matched | Firewall session/policy logs |

### 31.1. Socket/Process Association Must Be Time-Aware

PIDs and ephemeral source ports get reused. Join on **host/container/process execution ID + tuple + time interval**. Never inspect today's active sockets to blame a past connection without historical data.

### 31.2. Application-Level Evidence

A server receiving TLS bytes does not prove business authorization. Confirm **authentication, authorization, object-level access, action outcome, and transaction ID** via application logs or database/cloud API audits.

### 31.3. What Does "No Data Transfer Observed" Mean?

If a PCAP is encrypted or missing packets, you cannot conclude zero sensitive transfer occurred. State **"no payload contents observed within capture scope"**, then cite other checked logs and confidence.

## 32. Building Evidence-Backed Timelines and Confidence Tiers

Timelines break easily when merging packets, firewall session logs, VPN logs, EDR events, and cloud API audits across **differing clock skews and aggregation windows**.

### 32.1. Minimal Timeline

```text
08:00:00.011  DNS response observed at client capture
08:00:00.030  Client SYN observed at client capture
08:00:00.034  SYN observed at firewall inside interface
08:00:00.040  SYN observed at firewall outside after NAT
08:00:01.032  Client SYN retransmission observed
08:00:02.050  Application timeout log
```

Never insert "remote server dropped SYN" just because SYN-ACK wasn't seen. Never treat timestamp differences between two captures as exact without evaluating clocks.

### 32.2. Evidence Confidence Tiers

| Tier | Description | Phrasing |
|---|---|---|
| **Observed** | Packet/log appears directly in provenance-backed source | "Capture A observed SYN..." |
| **Corroborated** | Multiple independent sources support finding | "Gateway B also saw matching post-NAT packet..." |
| **Inferred** | Deduction involving unverified assumptions | "Reply likely traversed an alternate path..." |
| **Unknown** | Missing required data | "No capture exists at remote server..." |
| **Contradictory** | Evidence appears to conflict | "Flow log shows ACCEPT while PCAP lacks ACK; verify scope..." |

**Uncertainty is not investigative failure**: stating unknowns and proposing targeted follow-up prevents damaging responses.

### 32.3. Event Time vs. Ingest Time

Packet timestamps mark sensor receipt; SIEM ingest times lag. Flow logs aggregate intervals. For millisecond timelines, state **timestamp precision and confidence intervals**.

## 33. Case Record Template: Every Claim Traces to Evidence

```yaml
# Academic incident case summary; not a real incident file.
case_id: IR-NET-LAB-012
question: "Client cannot reach API; is a firewall blocking?"
environment: authorized-staging
observations:
  - claim: "Client emitted TCP SYN"
    evidence_id: PCAP-IR-012-A
    packet_refs: [14, 18, 27]
    confidence: observed
  - claim: "Gateway inside saw matching packet"
    evidence_id: PCAP-IR-012-B
    packet_refs: [51]
    confidence: corroborated
unknowns:
  - "No capture at upstream destination"
  - "Inter-sensor clock skew unmeasured"
not_concluded:
  - "Remote server actively blocked"
  - "Application request reached server"
next_actions:
  - "Verify outside firewall policy/NAT session evidence"
  - "Obtain authorized destination-side observation"
artifacts:
  - id: PCAP-IR-012-A
    sha256: VERIFY_FROM_ACTUAL_FILE
  - id: PCAP-IR-012-B
    sha256: VERIFY_FROM_ACTUAL_FILE
```

### 33.1. Reproducible Evidence Citations

Strong statement:

> "PCAP-IR-012-A, packet 14, on authorized client interface at 08:00:00.030 UTC shows TCP SYN to test API; packets 18 and 27 repeat the same sequence range, matching a retransmission hypothesis. Capture A had snaplen 128 and reported zero kernel drops, though SPAN/alternate paths remain unexcluded."

Weak statement:

> "Network definitely dropped packets because Wireshark highlighted rows black."

Wireshark coloring rules aid visual scanning, **never standalone root-cause proof**.

### 33.2. Tool Versions and Filters

Reports should record Wireshark/TShark versions, display filters, stream reassembly preferences, name-resolution state, source file hashes, and transformations altering frame numbers. Different versions/settings can label packets differently.

## 34. Case Study 1: TCP Timeout Through Firewall with Unknown Loss Point

### 34.1. Context

An app-subnet client calls partner HTTPS. Monitoring reports timeouts; firewall logs show allow.

| Capture Point | Observation |
|---|---|
| Client | SYN at t=0; subsequent retransmissions; no SYN-ACK |
| Firewall inside | SYN matches original tuple |
| Firewall outside | SYN matches destination, source SNATed |
| Partner endpoint | No valid capture available |

### 34.2. Valid Conclusions

- **Client initiated TCP handshake** per PCAP.
- **Gateway inside/outside saw SYN**, indicating traversal past that enforcement point per capture/time.
- **Client received no SYN-ACK within the capture window**.

Insufficient to prove whether the partner blocked it, where the Internet dropped packets, or whether the partner app failed.

### 34.3. Next Steps

- Verify NAT sessions, routing, and security policies matching flow and timestamp.
- Check **return path and asymmetric routing**.
- If feasible and authorized, obtain destination-side capture or network provider logs.
- Check capture quality (drops, SPAN, time sync).
- Compare against a healthy flow across the same boundary.

### 34.4. Common Pitfall

Reading firewall `ALLOW` and concluding "the server must have replied" **confuses a policy verdict with end-to-end delivery**.

## 35. Case Study 2: High TCP Retransmissions After Path Change

### 35.1. Context

A Java app reports rising latency after WAN failover. Wireshark flags heavy `TCP Retransmission`, `Dup ACK`, and `Out-Of-Order`.

### 35.2. Competing Hypotheses

1. **Actual packet loss/congestion** on the new link.
2. **Asymmetric capture**: sensor sees one direction or suffers SPAN loss.
3. **Packet reordering** from ECMP/tunnels/queue scheduling.
4. **NIC GRO/TSO/offload artifacts** at the capture host.
5. **Application receiver flow control** or slow consumer triggering zero window.

### 35.3. Layered Analysis

- Check **capture drops, vantage, offloads**, and timestamps/clocks.
- Compare **sender vs. receiver captures** on the same connection by seq/ACK.
- Inspect duplicate ACK/SACK/window advertisements and TCP RTT estimates if complete.
- Check interface errors, loss metrics, queue saturation, and router paths.
- Inspect **app threads/GC/DB latency** if zero windows or slow server reads appear.

### 35.4. Conditional Conclusion

If sender retransmits segments while **receiver captures never saw the originals**, that strongly supports **loss along the path between points** over a single capture. If receiver got originals yet sender missed ACKs, check **return-path loss** or sensor gaps.

### 35.5. Lesson

**Wireshark heuristics are not standalone measurements of end-to-end packet loss.** Combine multi-vantage evidence and network counters instead of tweaking MTU/offloads blindly.

## 36. Case Study 3: DNS NXDOMAIN Surge — Tunneling or Resolution Bug?

### 36.1. Context

SIEM flags long QNAMEs and rising `NXDOMAIN` from a Pod. NDR alerts "possible DNS exfiltration."

### 36.2. Two Hypotheses

- **H1 — DNS exfiltration:** compromised process encodes payloads into subdomain labels toward an unapproved domain.
- **H2 — Resolver/client misconfiguration:** search domains/`ndots`, bad hostnames, or SDK retries emit nonexistent queries.

### 36.3. Using PCAP Properly

1. Confirm the **exact Pod/host/NodeLocal DNS path** at alert time.
2. From authorized PCAPs, read QNAME/QTYPE/RCODE, timestamps, and request-response pairs.
3. Compare source process/runtime events and recent deployments.
4. Check traffic to unfamiliar resolvers or monitored DoH/DoT per policy.
5. Separate queries repeating **search suffixes** from unique baseline-breaking labels.
6. Seek data-access/API export evidence alongside DNS patterns before asserting impact.

### 36.4. What to Avoid

Never dump all raw QNAMEs (potentially holding PII/secrets) into tickets, and never treat "very long domain" as confirmed exfiltration.

### 36.5. Lesson

PCAP shows DNS exchanges at a vantage; **intent and data impact** require app/host/data logs and business context.

## 37. Case Study 4: Large Outbound HTTPS Bytes — Data Exfiltration?

### 37.1. Context

A private VM sends heavy TLS traffic to a cloud object-storage provider. Firewall allows TCP/443, IDS notes byte spike, and SIEM flags potential exfiltration.

### 37.2. What PCAP Supports

- Which IP/port was contacted and when.
- TCP handshakes, retransmissions, and observed packet directions/volumes.
- Limited TLS metadata per version/config; never cleartext objects.
- NAT/proxy paths or endpoints with multi-point captures.

### 37.3. What Requires Other Evidence

| Question | Additional Source |
|---|---|
| Which process opened connection? | Host process/EDR/socket timeline |
| Which identity called cloud API? | IAM/data-plane audit |
| Which account/bucket received writes? | Storage API/resource logs |
| Was the data sensitive? | Data classification, app/DB audits |
| Was the job approved? | Change/backup inventory, owner |
| Did the upload actually succeed? | API outcome/object audit |
| Were privileges abused? | Resource/endpoint/IAM policies and incident timeline |

### 37.4. Valid Conclusion

"Observed high outbound TLS volume" is an **investigative lead**. If cloud data logs show writes to an **unapproved tenant/account** by a specific principal, a policy-violation conclusion becomes grounded. Even then, separate **misconfiguration, insider misuse, and external compromise**.

### 37.5. Lesson

**PCAP does not prove exfiltration** simply from high byte counts or unfamiliar destinations; confirming data left the organization requires **data-layer and identity evidence**.

## 38. Case Study 5: TLS Handshake Failure After Certificate Rotation

### 38.1. Context

After rotating an internal certificate, a Java client logs TLS handshake failures. Firewall allows the flow while API calls fail.

### 38.2. Signals to Collect

- Client PCAP showing whether TCP established and whether TLS records/alerts appeared.
- Endpoint/client logs capturing **certificate validation errors, truststore, SNI, ALPN, protocol/cipher negotiation**.
- PKI/cert inventory showing **SANs, chain, expiry, EKU, CA trust anchors**.
- Proxy/LB logs if TLS terminates across multiple hops.
- Deployment/rotation timeline.

### 38.3. TLS 1.3 Limitation

Do not demand passive PCAPs show the **cleartext server certificate chain** in TLS 1.3. Rely on logs or authorized client-side inspection. If the fault is an outdated Java truststore, packet traces merely support protocol diagnosis rather than serving as the sole source.

### 38.4. Lesson

**Firewall allow does not guarantee TLS trust**, and TLS handshake completion does not grant API business authorization.

## 39. Case Study 6: Suspected Kubernetes NetworkPolicy Bypass

### 39.1. Context

A team deploys a default-deny egress `NetworkPolicy` in namespace `payments`. Cloud flow logs still show outbound node traffic to an unallowlisted service.

### 39.2. Possibilities

- Another `NetworkPolicy` grants **additive allow** to the Pod.
- The CNI does not enforce the policy as assumed.
- Traffic came from a **`hostNetwork` Pod, node agent, or sidecar**, not the app.
- Node flow logs show only **SNAT source**, obscuring Pod identity.
- Packets hit a private endpoint/Service route differently than expected.
- Logs arrived delayed or came from a Pod predating the policy rollout.

### 39.3. Verification

1. Pinpoint source node, Pod UID, container/process, and time interval.
2. Inspect policy intent, namespace/Pod selectors, and CNI verdict logs.
3. Capture at Pod/node if authorized and feasible.
4. Reconcile Service/EndpointSlice, NAT, routing, and `hostNetwork`.
5. Run a **controlled negative connectivity test to a synthetic destination** in staging.

### 39.4. Conclusion

"Node emitted traffic" **does not prove** the app Pod bypassed `NetworkPolicy`. Attribution must reach the Pod/container/process or be marked undetermined. Never widen rules or disable CNI based on an untested inference.

## 40. Incident Response Playbook Using Packet Capture

### Phase A — Triage and Protecting Scope

1. Identify **incident/case owner, severity, assets, network boundary, and investigative question**.
2. Verify capture authorization, data sensitivity, and approver.
3. Check for **already-recorded PCAPs** on sensors; preserve relevant segments before ring buffers overwrite them.
4. Choose **capture points and filters** matching hypotheses; avoid capturing every production interface unnecessarily.
5. Record UTC start/end, NTP status, tool/version, expected capture drops, and log coverage.

### Phase B — Acquisition

- Capture within approved scope, monitoring CPU, memory, packet rates, and disk.
- Across multiple sensors, assign **distinct capture IDs** rather than assuming synchronized clocks.
- Document topology/routing/NAT/LB/overlay configs at incident time as permitted.
- Stop cleanly and confirm file stability; archive counters/drops.
- Hash original, store in restricted evidence vault, and log custody.

### Phase C — Analysis

1. Check format, size, snaplen, linktype, completeness, and timestamps.
2. Isolate flows/packets per specific question.
3. Apply protocol analysis: TCP/UDP/DNS/ICMP/TLS/QUIC.
4. Compare multiple vantages where available.
5. Correlate firewall/IDS, VPN, NAT, EDR, SIEM, IAM, and app/cloud audits.
6. Test **hypotheses and counter-evidence**, avoiding stopping at the first confirming event.
7. Explicitly document what **PCAP cannot confirm**.

### Phase D — Containment

Act solely under incident commander authority and confidence levels:

| Action | When Appropriate | Risk If Applied Wrongly |
|---|---|---|
| Block specific destination/port | Confirmed unauthorized traffic | Shared IPs/SaaS/CDNs suffer collateral impact |
| Revoke tokens/sessions | Indicators of identity abuse | Long-lived flows/caches need checks |
| Isolate endpoint/Pod | Suspected compromise with solid proof | Service disruption, volatile evidence loss |
| Adjust firewall/NAT routes | Confirmed bypass or wrong path | Asymmetric routing/outage |
| Pause data export job | Policy violation/data risk | Interrupts legitimate backups or workflows |
| Extend bounded capture | Insufficient verification data | Privacy/cost/storage and performance impact |

**Never delete Pods/VMs or kill services arbitrarily before preserving volatile evidence**, unless emergency containment is authorized.

### Phase E — Recovery and Post-Check

- Fix root cause: network config, certificates, app code, IAM, or compromise remediation.
- Run post-change positive and negative flow tests.
- Confirm logs/captures/alerts survived route/agent updates.
- Record outcomes, evidence IDs, attribution confidence, and limitations.
- Retain captures per retention/legal hold; purge redundant copies safely.
- Add regression tests and update path diagrams/monitoring.

## 41. Evidence Reporting: Writing for Independent Verification

Reports must never consist of Wireshark screenshots paired with conclusions. Reference structure:

| Section | Required Contents |
|---|---|
| Executive finding | What was proven and confidence tier |
| Investigation question | Business/security question addressed |
| Scope & authorization | Assets, networks, timeframe, approvals |
| Capture methodology | Sensor/interface, TAP/SPAN/host, filter, snaplen, tool/version |
| Evidence inventory | IDs, original file type/size/hash, custody |
| Capture quality | Drop counters, offloads/clocks/sampling/gaps/one-sided visibility |
| Observations | Packet/frame refs, timelines, fields, direct outcomes |
| Corroboration | Firewall, NAT, EDR, SIEM, app/cloud API logs |
| Competing hypotheses | Alternatives and refuting evidence |
| Uncertainties | Missing data, encrypted payloads, unobserved routes |
| Conclusion | Strictly what evidence supports |
| Recommended action | Scoped remediation, tests, follow-up |
| Derived artifacts | CSVs, filtered PCAPs, charts, screenshots, transformations |

### 41.1. Calibrated Conclusion Example

> "In PCAP A captured at the client, three TCP SYN packets to the test endpoint appeared between 08:00:00–08:00:03 UTC with no matching SYN-ACK. Gateway outside PCAP B shows the SNATed SYN traversing that point. Neither destination-host capture nor reliable return-path evidence exists. Conclusion: attempts exited the gateway; drop point or reason for remote silence remains undetermined."

This cleanly separates **observation, correlation, and limitations**, avoiding "firewall is 100% healthy" or "partner intentionally blocked."

### 41.2. Evidence Table with Packet Refs

| Claim ID | Evidence/Packet | Observation | Confidence |
|---|---|---|---|
| OBS-01 | PCAP-A frame 14 | TCP SYN src test-client → dst test API | observed |
| OBS-02 | PCAP-A frames 18, 27 | Repeated SYNs on same flow/sequence range | observed |
| OBS-03 | PCAP-B frame 51 | Post-NAT SYN observed by sensor B | corroborated if tuple/time match |
| UNK-01 | No server-side capture | Unknown if packet reached destination | unknown |
| UNK-02 | Clock offsets unmeasured | Inter-sensor skew uncertain | unknown |

This is an **illustrative table**, not real frames. Real reports must reference **hashed files**, time windows, and analyzer settings.

### 41.3. Separating "Evidence Supports" from "Root Cause Confirmed"

Clean captures can pinpoint drops between two points, yet explaining **why** (SG deny, ACL, blackhole route, L2 loss, hardware bug, upstream QoS) usually requires extra configs/logs/telemetry. Never equate a localized drop with a specific root cause without proof.

## 42. Forensic Readiness: Preparing Before Incidents Hit

Once an incident happens, packets may already be lost permanently without pre-existing capture/retention. To prepare:

- Inventory **critical network boundaries** and low-impact capture points.
- Define approved personnel/tools, emergency capture SOPs, and access controls.
- Synchronize sensor clocks and monitor drift.
- Size retention/rotation to **preserve incident windows** before overwriting.
- Monitor packet drop counters, disk/CPU, and capture agent health.
- Integrate **firewall, DNS, NAT, VPN, endpoint, cloud API, and app audits** for attribution.
- Define data classification/privacy; keep excess payloads out of SIEM.
- Maintain evidence vaults, SHA-256 hashing, transfer manifests, and custody workflows.
- Periodically verify file restore/readback, not merely "capture daemon running."

### 42.1. On-Demand vs. Continuous Capture

| Approach | Advantages | Trade-Offs |
|---|---|---|
| **On-demand** | Lower cost/privacy footprint, incident-scoped | Misses events preceding activation |
| **Continuous metadata capture** | Retains flow/protocol history cheaply | Lacks full packet/payload detail |
| **Selective full packet capture** | Deep forensics in high-risk zones | Heavy storage, privacy, performance demands |
| **Ring-buffer full capture** | Keeps rolling recent window | Older segments overwrite unless archived |
| **Cloud traffic mirroring** | Central visibility on supported cloud resources | Mirror overhead/cost/coverage gaps |

**No single model fits all.** Choose based on sensitivity, architecture, compliance/privacy, and evidentiary needs.

### 42.2. Drill Workflow

In lab/staging:

1. Generate valid flows using a **controlled client/server**.
2. Capture at two points with timestamps.
3. Induce a controlled fault, e.g., blocking a test port via approved change.
4. Collect original files and hashes.
5. Verify expected packets/ICMP errors per topology.
6. Document limitations if sensors see one direction only.
7. Restore connectivity and verify service availability.

Never generate attack traffic against external systems to test evidence pipelines.

## 43. STRIDE: Threat Modeling Packet Capture Evidence Itself

| STRIDE | Scenario | Impact | Mitigation |
|---|---|---|---|
| **Spoofing** | Fake file named like firewall capture | False attribution | Acquisition manifests, authenticated sources, independent logs |
| **Spoofing** | Spoofed source IP/MAC | Blames wrong device/user | NAT/VPN/host/session corroboration |
| **Tampering** | Packet bytes/headers edited pre-review | Wrong conclusions | Hash at close, custody, protected originals |
| **Tampering** | Analyst edits filtered copy claiming raw | Removes counter-evidence | Derived-file labeling, raw refs |
| **Repudiation** | Unknown who moved file in storage | Broken audit/custody | Access and transfer logs |
| **Repudiation** | Missing clock/sensor config | Unreproducible timeline | Metadata/commands/counters |
| **Information disclosure** | PCAP holds cookies/secrets or client data | Secondary privacy breach | Minimal scope, encryption, RBAC, redacted copies |
| **Information disclosure** | Full PCAP shared via ticket/IM | Out-of-scope data leak | Secure vault links, permissions |
| **Denial of Service** | Full capture fills production disk/CPU | Outage or lost evidence | Sizing, filters, ring caps, monitoring |
| **Denial of Service** | SPAN traffic oversubscribed | Silent packet loss | Drop counters, capacity testing |
| **Elevation of Privilege** | Over-privileged capture agent on host | Attacker abuses sensor | Hardening, least privilege, patching |
| **Elevation of Privilege** | Viewer holds write access to originals | Covers tracks | Write-protected vault, separation of duties |

### 43.1. Blind Spots Adversaries Can Exploit

- Shifting traffic to **IPv6/QUIC/private endpoints** outside capture scope.
- Routing through **VPNs/NAT/proxies** so public IPs hide users.
- **TLS encryption**, limiting sensors to metadata.
- Exploiting **short snaplens, sensor drops, or clock skew**.
- Disabling log/API telemetry during the incident.
- Captures holding valid hashes yet **missing origin/control-plane change logs**.

These do not prove attacks by themselves; they are **coverage hypotheses to test**. Investigations must openly state blind spots rather than assuming absence equals non-occurrence.

## 44. Acceptance Matrix: Verifying Files and Investigation Methods

| Test Case | Expected | Evidence |
|---|---|---|
| Capture has owner and approval | Scope clearly defined | Manifest/change ID |
| Right interface | Lab traffic present | Interface/`tcpdump` metadata |
| Overly narrow capture filter | Missing context documented | Filter description |
| Snaplen 96 on large payload | Truncated length detected | Orig/captured lengths |
| Full snaplen in authorized lab | Sufficient payload captured | Size/scope audit |
| UTC capture start/end | Clear timeline | Acquisition record |
| Clock skew between 2 sensors | Avoids false one-way latency | Time-sync evidence |
| SPAN oversubscription | Flags capture quality risk | Port/sensor counters |
| TAP on right segment | Sees expected path flows | Topology and lab flow |
| Offload bad checksum artifact | Avoids false wire-corruption claim | Host vs. wire capture |
| TSO/GRO packet size | Explains >MTU segments | Offload context |
| Stripped VLAN tags | Avoids baseless wrong-VLAN claims | Interface/switch config |
| Loopback linktype PCAP | Dissector parses cleanly | `capinfos`/linktype |
| Multi-interface PCAPNG | Handles per-interface metadata | File metadata |
| Corrupted PCAP header | Reports parse error, keeps original | Validation output |
| Truncated tail file | Notes partial evidence | Parser error + file size |
| Active capture still writing | Not hashed as final original | Capture status |
| Original hashed after closing | Real SHA-256 saved | Evidence manifest |
| Working copy hashed | Matches original on intact copy | Transfer audit |
| Derived filtered file | Own source/transform/hash | Artifact register |
| Redacted share copy | Not masquerading as raw | Approval and redaction notes |
| Raw evidence read-only | Analyst cannot alter | Access test |
| Custody transfer | Actor/time/receiver logged | Chain-of-custody log |
| Ring buffer near overwrite | Incident window preserved | Segment IDs/hashes |
| Client-side TCP SYN | Avoids claiming remote receipt | Packet references |
| Outside gateway TCP SYN | SNATed tuple correlated | NAT log + pcap |
| Asymmetric return path | Avoids claiming missing ACK = definite drop | Path evidence |
| TCP retransmission | Separates capture loss from wire loss | 2-sided captures |
| TCP zero window | Inspects app receiver/flow control | ACK/window analysis |
| IPv4 fragments | Accounts for missing ports on trailers | Fragment fields |
| IPv6 Neighbor Discovery | Captures ICMPv6 properly | `nd` display filter |
| ICMP Packet Too Big | Supports PMTUD hypothesis | ICMPv6 and MTU context |
| DNS query without connect | Avoids fabricating connections | DNS + TCP trace |
| NodeLocal DNS cache | Notes central DNS visibility gap | Node/CNI logs |
| TLS 1.3 encrypted cert | Avoids claiming cleartext cert seen | TLS endpoint logs |
| QUIC UDP/443 | Avoids TCP heuristics | QUIC-aware dissection |
| Proxy TLS termination | Separates two TCP connections | LB/Proxy app logs |
| VPN outer vs. inner | Avoids equating tunnel IP with user app IP | Session/inner captures |
| Recycled Kubernetes Pod IP | Maps by Pod UID/time | Cluster audit |
| Cloud private API | Verifies resource/tenant via data audit | IAM/API logs |
| IDS alert + PCAP | Signature alone != compromise | Endpoint outcome |
| Large TLS bytes | Avoids claiming exfil contents | App/storage audit |
| Sensor misses reverse traffic | Records one-sided coverage | Capture geometry |
| SIEM timestamp differs from PCAP | Uses source times and clock offsets | Event correlation |
| Complete evidence chain | Report independently reproducible | Hashes/commands/versions/refs |
| Privacy review | Zero secrets in tickets | Retention/access audit |
| Incident remediation test | Allowed and denied flows behave right | Positive/negative tests |

### 44.1. How to Grade PASS

A test passes only with **observed results, exact evidence references, and stated limits**. "TCP timeout logged" does not pass "firewall dropped packets"; check device verdicts/placement or multi-point evidence.

### 44.2. Sample Test Record

```yaml
# Test record in authorized lab, not a test runner.
test_id: PCAP-EVIDENCE-012-NAT
environment: authorized-staging
question: "Are pre- and post-SNAT tuples correlated accurately?"
source: controlled-test-client
destination: controlled-test-api
expected:
  inside_capture_present: true
  outside_capture_present: true
  nat_translation_time_match: true
  original_files_hashed: true
  capture_quality_documented: true
  no_sensitive_data_collected: true
evidence:
  - inside_capture_id
  - outside_capture_id
  - nat_session_log_ref
  - hash_manifest
result: PENDING
```

## 45. KPIs and Quality of a Packet Evidence Program

The goal is not "collect as many bytes as possible," but **accurate, scoped, traceable evidence without introducing new risk**.

| KPI / SLI | Meaning | Common Misunderstanding |
|---|---|---|
| **Capture authorization coverage** | Every activity has clear scope/owner | Host admin rights != permission to sniff all traffic |
| **Critical-path capture readiness** | Ability to observe key paths when needed | Sensor deployed yet sitting off-path |
| **Packet capture drop indicators** | Tracking loss at measurement points | Kernel drops=0 != zero SPAN drops |
| **Clock health** | Inter-sensor timeline alignment quality | Nanosecond resolution != nanosecond accuracy |
| **Snaplen appropriateness** | Enough headers/payload for approved hypothesis | Always capturing full snaplen in production |
| **Evidence hashing coverage** | % of originals hashed post-capture | Hash proves origin/timestamp automatically |
| **Custody completeness** | Collection/transfer/reads logged | Filename alone suffices for identity |
| **Raw vs. derived separation** | Originals untouched by filtered/redacted copies | Merged file treated as original |
| **Reproducible analysis rate** | Conclusions cite packet refs/tools/filters | Screenshots suffice for verification |
| **Multi-vantage coverage** | Critical paths support dual-sided comparisons | One sensor sees the whole network |
| **Identity attribution quality** | Network sources mapped to Pod/user/host at event time | Attributing NAT IP directly to a user |
| **Confirmed vs. inferred claims** | Case reports explicitly tag uncertainty | Sounding certain to look professional |
| **False root-cause conclusions** | Wrong attributions caught in post-review | Counting all retransmissions as wire loss |
| **Privacy/retention compliance** | No over-collection, over-retention, or leaks | Keeping payloads indefinitely |
| **Time to preserve evidence** | Incident window saved before ring overwrite | Measuring only time to open Wireshark |
| **Capture performance impact** | Monitoring CPU/disk/bandwidth during capture | Investigation triggering a new outage |

### 45.1. Measure Coverage by Investigative Questions

Knowing whether packets exited a firewall needs more than a **client** sensor. Knowing which **process** ran requires endpoint telemetry, not raw PCAPs. KPIs should measure **ability to answer real incident questions**, not gigabytes of stored PCAPs.

### 45.2. Peer-Review Practice

A second analyst using **original hashes + packet numbers + tool/version/filter** must reproduce observations without taking the first analyst's word. When conclusions diverge, examine **dissector settings, dropped packets, clock assumptions, and missing context**.

## 46. Common Misconceptions About PCAP Evidence

1. **"Having a PCAP file means complete evidence."** Only shows traffic within sensor/filter/time bounds.
2. **"Not seeing a packet means it never existed."** Could be off-path, snaplen, filter, or drops.
3. **"PCAPs always save full payloads."** May be truncated or encrypted.
4. **"PCAPNG guarantees legal admissibility."** Still needs provenance, hashing, and custody.
5. **"Matching SHA-256 proves captures were never altered."** Doesn't cover pre-hash tampering.
6. **"Renaming to `.pcap` proves valid format."** Requires format validation.
7. **"A Wireshark screenshot replaces the evidence file."** Lacks raw context and reproducibility.
8. **"Follow TCP Stream is always safe."** Can expose tokens/PII.
9. **"Capture filters and display filters are identical."** Capture filters govern saved bytes.
10. **"Applying a display filter deletes packets from the original."** Display filters change views only, unless exporting a new file.
11. **"A merged capture is an original."** It is a transformed derived artifact.
12. **"Hashing while `tcpdump` is still writing gives the final hash."** File contents keep changing.
13. **"Zero kernel dropped packets means 100% fidelity."** SPAN/mirror/offloads still constrain visibility.
14. **"SPAN mirrors every packet on a switch."** Scope, config, and bandwidth impose limits.
15. **"A TAP sees the organization's entire Internet traffic."** Only sees the exact link tapped.
16. **"Host PCAP packets larger than MTU prove broken MTU."** Offloads alter host packet sizes.
17. **"Bad TCP checksums always mean wire corruption."** Checksum offload explains most cases.
18. **"Missing VLAN tags mean the switch didn't tag frames."** Stripping/driver offloads hide tags.
19. **"Retransmission count equals lost wire packets."** ACK loss, reordering, or capture gaps occur.
20. **"Wireshark `TCP Retransmission` is a header flag."** It is an analyzer heuristic.
21. **"Client-side TCP SYN proves server receipt."** Requires destination/path evidence.
22. **"TCP RST definitely came from the server app."** Middleboxes inject/emit resets.
23. **"TCP handshake success proves HTTP request success."** TLS/app/auth layers still run.
24. **"TCP ZeroWindow means firewall block."** Normally reflects receiver flow control.
25. **"No ICMP means no routing error."** ICMP may be filtered, rate-limited, or off-path.
26. **"IPv4 ARP suffices for IPv6 investigations."** IPv6 uses ND/ICMPv6.
27. **"DNS A response proves the client connected to that IP."** Caches, proxies, and preferences intervene.
28. **"Today's DNS record explains last week's flow."** TTL/CDN/split-horizon shift answers over time.
29. **"Long DNS QNAME definitely means tunneling."** Many benign services use long names.
30. **"TLS 1.3 certificates are always cleartext in passive captures."** Handshake fields after ServerHello are encrypted.
31. **"Server private key decrypts all TLS traffic."** Forward secrecy/TLS 1.3 prevents that.
32. **"Having `SSLKEYLOGFILE` grants permission to use secrets."** Requires strict authorization and protection.
33. **"SNI proves the HTTP URL/tenant."** SNI/ECH and multi-tenancy impose limits.
34. **"High HTTPS bytes prove data exfiltration."** Requires data resource/action/outcome audits.
35. **"UDP/443 is malicious traffic."** QUIC/HTTP/3 uses it legitimately.
36. **"Apply `tcp.analysis` to QUIC like TCP."** QUIC transport semantics differ completely.
37. **"One 5-tuple equals one business transaction."** Keep-alive, multiplexing, and proxy pooling reuse tuples.
38. **"Public NAT IP identifies one user."** NAT is shared; temporal mappings are required.
39. **"Outer VPN IP is the inner app IP."** Tunnels hide inner addresses.
40. **"Current Pod IP belongs to last week's event Pod."** IPs recycle and Pods reschedule.
41. **"`NetworkPolicy` object proves CNI blocked traffic."** Needs dataplane/test evidence.
42. **"Central firewall sees all Kubernetes east-west traffic."** Same-node/private paths bypass it.
43. **"Cloud VPC flow logs equal full PCAPs."** Usually aggregated flow metadata only.
44. **"Private endpoint proves the bucket belongs to the right org."** Requires IAM/resource/data-plane logs.
45. **"IDS signature match confirms successful exploit."** Needs target/EDR/app evidence.
46. **"Absent packet in server capture proves firewall block."** Check sensor quality/path first.
47. **"Summing bytes across multi-hop captures gives total exfil."** Double-counts the same flow.
48. **"Nanosecond timestamp resolution means nanosecond accuracy."** Clocks and placement govern accuracy.
49. **"Must decrypt all user HTTPS to investigate."** Privacy, authorization, and endpoint logs matter.
50. **"Once the firewall is fixed, delete evidence files immediately."** Follow incident retention and custody rules.
51. **"Every tool parses every PCAP identically."** Dissectors, versions, and settings vary.
52. **"Lacking captures means no incident occurred."** State insufficient evidence when warranted.

## 47. Self-Check Questions and Practice Exercises

**Question 1.** Why can PCAP serve as strong evidence for a TCP handshake yet fail to verify database record read authorization?

**Question 2.** Distinguish packet capture, NetFlow/IPFIX, firewall session logs, IDS alerts, EDR process events, and cloud data-plane audits.

**Question 3.** A client capture shows SYN with no SYN-ACK. State at least five hypotheses and what evidence separates them.

**Question 4.** Explain the differences among SPAN, TAP, host capture, cloud traffic mirroring, and VPN endpoint capture.

**Question 5.** Distinguish timestamp resolution, display precision, accuracy, and clock skew; why can't two unsynchronized PCAPs compute one-way latency?

**Question 6.** What does captured length 96 with original length 1500 indicate? Does it imply tampering?

**Question 7.** Give three offloading cases where host packet views differ from wire frames.

**Question 8.** When seeing `TCP checksum incorrect`, what should you verify before claiming corrupted packets?

**Question 9.** Compare classic PCAP and PCAPNG on interface metadata, link-layer types, and timestamps. Does either guarantee chain of custody automatically?

**Question 10.** Why doesn't a SHA-256 hash replace capture authorization or provenance?

**Question 11.** Explain capture filters vs. display filters; how does bad filtering hurt completeness?

**Question 12.** A Wireshark capture contains only TCP/443 traffic. Can you conclude zero ICMP errors or DNS queries occurred?

**Question 13.** Which TCP events separate resets, handshake timeouts, receive-window exhaustion, and retransmissions?

**Question 14.** Why can retransmission flags mislead in one-directional captures?

**Question 15.** Which PCAP evidence helps analyze Path MTU Discovery in IPv4 and IPv6?

**Question 16.** Does a DNS A response at t=0 prove an HTTPS connection at t=2s to that IP came from that hostname lookup?

**Question 17.** In TLS 1.3, why don't passive captures reliably show the server certificate? Which sources substitute?

**Question 18.** Why doesn't a successful TLS session prove user business authorization?

**Question 19.** What challenge does QUIC connection migration pose for 5-tuple-only investigations?

**Question 20.** When traffic traverses a VPN, how do WAN and virtual tunnel interface captures differ?

**Question 21.** An outside firewall PCAP sees a public NAT IP. Which records attribute the real Pod/process?

**Question 22.** Why doesn't node egress traffic in Kubernetes always prove an app Pod bypassed `NetworkPolicy`?

**Question 23.** A PCAP shows 100 MB of TLS to a storage API. Which data-plane events assess exfiltration?

**Question 24.** List conditions for exporting a redacted PCAP to a partner while preserving chain of custody.

**Question 25.** Write two concluding sentences: one separating observation from inference, and one stating limitations when destination capture is missing.

### 47.1. Exercise A — Capture Planning

On an authorized lab network, design an **acquisition plan** for an HTTP timeout fault. Specify question, two capture points, filters, snaplen, duration, approval, disk sizing, and how originals are preserved.

### 47.2. Exercise B — PCAP Metadata and Hashing

Use a legitimate synthetic/public training PCAP. Identify file type/linktype, packet count, timestamp range, captured/original lengths, compute SHA-256, and draft a manifest **without altering the original file**.

### 47.3. Exercise C — BPF vs. Display Filters

Pick a lab flow. Write a BPF capture filter matching address/protocol and a Wireshark display filter checking SYN. Explain why dropped traffic **cannot be recovered** if excluded at capture time.

### 47.4. Exercise D — TCP Handshake

In staging, capture client/server during healthy API calls. Mark SYN, SYN-ACK, and ACK; then induce a timeout via a **controlled test policy** and compare—never alter production firewalls.

### 47.5. Exercise E — Multi-Vantage NAT

From two captures and synthetic NAT session logs, correlate original and translated tuples by time/ports/protocol; show a case where a shared public IP prevents single-user attribution.

### 47.6. Exercise F — Retransmissions and Capture Quality

Analyze a synthetic capture with retransmissions, a one-sided capture, and a packet-drop capture. Compare Wireshark labels and mark where **network packet loss proof is insufficient**.

### 47.7. Exercise G — DNS and ICMP

Observe DNS queries/responses and ICMP errors in the lab. Show how to distinguish resolver failure, routing failure, firewall drop, and application exceptions.

### 47.8. Exercise H — TLS/HTTP/3

Send synthetic traffic to an owned server to distinguish TCP+TLS vs. UDP+QUIC. Record visible metadata, encrypted fields, and dissector limits—**never collect others' session secrets**.

### 47.9. Exercise I — Kubernetes

In an authorized staging cluster, map Pod UID/IP/node, `NetworkPolicy`/CNI, and capture locations. Test one allowed and one denied flow to a synthetic endpoint, verifying **time-aware source identity**.

### 47.10. Exercise J — Data Exfil Investigation

Using a synthetic dataset of TLS PCAPs, firewall flows, and cloud storage audits, distinguish an authorized upload to an approved bucket from an unapproved cross-tenant upload. Separate **network observation** from **confirmed data operation**.

### 47.11. Exercise K — Chain of Custody

Draft an evidence manifest, chain-of-custody table, working copy, and filtered/derived artifact. Explain which edits change hashes and why hashes do not prove capture points.

### 47.12. Exercise L — Incident Report

Using a TCP timeout or DNS anomaly case, write a report with **evidence IDs, packet numbers, confidence, competing hypotheses, unknowns, decisions, and recommended next captures/tests** without relying on screenshots alone.

## 48. Summary

**Packet capture provides valuable evidence for investigating network activity observed at a specific measurement point**, especially for handshakes, DNS, ICMP, routing, MTU, retransmissions, proxy/TLS metadata, and protocol interactions. Yet a PCAP is **never a complete recording of the entire network**, cannot identify users/processes on its own, cannot prove business authorization, and does not decrypt TLS/QUIC by default.

Using packet capture as **trustworthy evidence** requires executing the full lifecycle:

1. **Approval and planning:** investigative question, scope, vantage points, filters, snaplen, duration, and privacy.
2. **Controlled collection:** TAP/SPAN/host/cloud mirrors, timestamps/sync, packet drops, offloads, protocols/link types.
3. **Preservation:** originals/working copies, SHA-256, manifests, chain of custody, access audits, retention, and derived transforms.
4. **Methodical analysis:** protocol timelines and multi-vantage comparisons; separating observed packets from destination outcomes.
5. **Multi-layer correlation:** firewalls/NAT/VPN/DNS, IDS/IPS/Zeek, host/EDR, Kubernetes/cloud, and app/API/data-plane audits.
6. **Conclusions and response:** tagging **observed, corroborated, inferred, unknown**; scoped remediation and testing.

A strong investigative report never simply says "Wireshark showed errors"; it specifies **which file, which packets, which measurement point, confidence level, ruled-out hypotheses, and what remains unproven**. That turns packet capture from an ad-hoc diagnostic trick into an **auditable, accountable evidence workflow**.

**Further reading references:** NIST SP 800-86 (*Guide to Integrating Forensic Techniques into Incident Response*); NIST SP 800-61 (current Incident Response Guidelines); NIST SP 800-92 (*Guide to Computer Security Log Management*); NIST SP 800-207 (*Zero Trust Architecture*); RFC 791 (IPv4), RFC 8200 (IPv6), RFC 9293 (TCP), RFC 8446 (TLS 1.3), RFC 9000 (QUIC), RFC 9114 (HTTP/3); Wireshark *User's Guide* and documentation for `tcpdump`, `libpcap`, `dumpcap`, `capinfos`, `editcap`, and `mergecap` per version; Wireshark pcap/pcapng specifications; Suricata EVE JSON and Zeek logging documentation; AWS VPC Flow Logs/Traffic Mirroring/CloudTrail, Google Cloud Packet Mirroring/VPC Flow Logs/Cloud Audit Logs, Azure Network Watcher packet capture/Virtual Network Flow Logs; Kubernetes NetworkPolicy/CNI, CoreDNS/NodeLocal DNSCache; MITRE ATT&CK Discovery, Lateral Movement, Command and Control, and Exfiltration; and organizationally approved forensic evidence handling, privacy/data retention, and incident response procedures.
