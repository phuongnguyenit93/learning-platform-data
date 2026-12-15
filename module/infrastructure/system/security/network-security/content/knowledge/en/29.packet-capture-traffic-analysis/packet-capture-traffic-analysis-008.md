# BPF Filters and Limiting Collected Data During Packet Capture

An operations team needs to determine why an internal API intermittently drops connections to its database. On a server handling thousands of concurrent connections, recording all traffic via packet capture for an hour could generate gigabytes of PCAPs holding system addresses, DNS queries, session tokens, unencrypted protocol payloads, and unrelated user data. Conversely, filtering strictly on one TCP port too early could miss DNS, ICMP MTU errors, or fragmented TCP packets.

A **BPF capture filter** selects packets matching an expression at collection time. Yet **filtering packets** does not guarantee the captured data is minimal, complete, de-identified, or free of personal information. You must combine **purpose-driven filtering, proper observation points, limits on duration/packet count/snaplen, packet-loss verification, and PCAP lifecycle governance**.

This lesson belongs to the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects with network segmentation, firewalls, VPNs, IDS/IPS, DNS, TCP/IP, TLS, monitoring, threat modeling, and data protection across on-premises, cloud, or Kubernetes networks.

**Core principle:** capture **enough for the approved technical question**, **never capture broadly just because the tool allows it**, and always evaluate both **accuracy and remaining sensitive data** after applying capture filters.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **Berkeley Packet Filter (BPF)** in capture contexts, distinguishing **classic BPF (cBPF)**, eBPF, and display filters.
2. Write capture filters by **host, network, direction, protocol, port, and port range** combined with logical operators.
3. Properly interpret **parentheses, `and`/`or`/`not`**, peer-port relationships, and IPv4/IPv6 condition scoping.
4. Distinguish **input filtering during capture** from **post-capture display/analysis filtering**, understanding impacts on evidence completeness.
5. Design collection scope by **interface, network vantage, duration, packet count, snaplen, and file size/rotation**.
6. Spot blind spots caused by **VLANs, tunnels, NAT, TCP/UDP fragmentation, IPv6 extension headers, offloads, SPAN/TAP, and encryption**.
7. Safely use illustrative `tcpdump` and `tshark` commands in authorized environments, reading counters and PCAP files.
8. Recognize that **snaplen and capture filters are not data anonymization controls**; govern PCAPs via permissions, encryption, retention, and deletion workflows.
9. Build **positive/negative tests** and checklists before running a capture session for troubleshooting or incident investigations.

## 2. Where Does Packet Capture Sit in Network Observability?

A packet capture records packets seen at a specific **vantage point**. Operating systems, NICs, virtual switches, tunnels, cloud mirroring, or TAP/SPAN appliances feed packets to the collector.

~~~mermaid
flowchart LR
    SRC["Client / workload"] --> NET["Router, firewall, NAT, tunnel, switch"]
    NET --> DST["Server / service"]
    NET -.->|"SPAN/TAP/mirror per architecture"| SENSOR["Capture sensor"]
    SENSOR --> BPF["Capture filter: BPF predicate"]
    BPF --> BUF["Buffer / capture engine"]
    BUF --> PCAP[("PCAP/PCAPNG file")]
    PCAP --> DISP["Display filter / analysis"]
    DISP --> REPORT["Evidence-backed conclusion"]
    GOV["Approval, minimization, access & retention"] -.-> SENSOR
    GOV -.-> PCAP
~~~

**Diagram note:** capture can occur directly on a host/server, inside a container/VM, at a switch mirror, or at another network point—packets do not always pass through a box labeled "sensor." Capture filters execute at a stage supported by the platform/libpcap/driver; execution location impacts how many packets reach userspace, yet **never recovers packets the sensor never saw**.

### 2.1. Four Questions to Answer Before Picking a Filter

| Question | Example | Risk If Skipped |
|---|---|---|
| **What symptom are we looking for?** | TCP handshake timeout to database | Captures unrelated traffic or drops needed clues |
| **Where are we observing?** | API host NIC, Kubernetes node, or database side? | NAT, tunnels, and offloads alter visible IPs/ports |
| **How much detail is needed?** | Only TCP flags/timestamps or TLS/application payload? | Too short snaplen lacks evidence; too long exposes data |
| **What are limits and authorization?** | 60 seconds, specific app, owner, and PCAP vault | Exceeding capture scope, leaking, or over-retaining evidence |

Often, **flow logs, eBPF network telemetry, application tracing, or firewall counters** answer the question without capturing raw packet payloads.

## 3. What Is BPF? How Does Classic BPF Differ from eBPF?

**BPF (Berkeley Packet Filter)** originated as an in-kernel packet filtering model. In `libpcap`/`tcpdump`, operators write readable **filter expressions** like `tcp port 443 and host 192.0.2.10`. The tool compiles the expression into a filter program for the capture backend.

### 3.1. Classic Capture Filters

Core characteristics:

- Inspects **identifiable packet fields** such as protocol, IP, port, MAC address, or byte offsets.
- Decides whether to **keep or discard** packets for the capture pipeline per execution environment.
- Shrinks packets copied/saved/read, helping narrow investigative scope.
- Not a connection-state analyzer, DLP engine, stream reassembler, or TLS decryptor.
- Exact semantics depend on **link-layer type, backend, and compiler/filter engine capabilities**.

Throughout this document, **"BPF filter" defaults to classic libpcap/tcpdump capture filters**, unless stated otherwise.

### 3.2. eBPF Is Not Synonymous with This Filter

**eBPF** runs verified programs across various Linux hooks and related subsystems, supporting **networking, observability, tracing, security enforcement**, and more.

| Aspect | cBPF/libpcap Capture Filtering | eBPF (General) |
|---|---|---|
| Typical purpose | Select packets for a capture session | Run programs across diverse hooks |
| Operator input | Expressions like `host`, `port`, `net`, `tcp` | Bytecode/programs per framework and verifier |
| Complex state | Does not track session/flow state by default | Can maintain maps/state by design |
| Observed data | Packet headers/fields at capture point | Packets, sockets, processes, kernel events per hook |
| Privileges & safety | Needs capture rights and PCAP protection | Needs strict controls over loading programs and reading maps |
| Interchangeability | Does not create a host firewall or network-policy engine | Does not turn arbitrary eBPF programs into libpcap filters |

A CNI/EDR using eBPF for **security policy enforcement** has completely different semantics from `tcpdump 'tcp port 443'`. Never assume "BPF" implies L7 filtering, identity awareness, or decryption without checking the product.

### 3.3. Capture Filters vs. Display Filters

| Attribute | **Capture filter** | **Display filter** |
|---|---|---|
| Timing | Before/as packets enter capture dataset | After capture or when opening file |
| Purpose | Restrict saved packets | Filter displayed/analyzed subset of saved packets |
| Common syntax | libpcap: `tcp port 443` | Wireshark/TShark: `tcp.port == 443` |
| Shrinks PCAP file upfront? | **Yes**, if applied properly on active path | **No**, when used solely for display |
| Recover packets dropped by capture filter? | No | No |
| Impact on raw file sensitivity | Reduces written data, yet never guarantees anonymity | Raw file retains everything captured |

**Trap:** in Wireshark, `tcp.port == 443` is a **display filter**, not a `tcpdump` capture expression. In TShark, `-f` sets the **capture filter**, whereas `-Y` sets the **display filter**; mixing them up can capture far wider than intended.

## 4. Basic BPF Capture Filter Syntax

Filters combine **primitive qualifiers** for **direction**, **type**, **protocol**, and logical operators.

| Type | Example | Meaning |
|---|---|---|
| Host | `host 192.0.2.10` | Packet has matching source or destination IP |
| Source host | `src host 192.0.2.10` | Source address equals this host |
| Destination host | `dst host 198.51.100.20` | Destination address equals this host |
| CIDR | `net 198.51.100.0/24` | Packet matches CIDR network per IP semantics |
| Source CIDR | `src net 198.51.100.0/24` | Source resides in CIDR |
| Port | `port 443` | Either endpoint matches port, within recognized protocols |
| Destination TCP | `tcp dst port 443` | TCP with destination port 443 |
| Source UDP | `udp src port 53` | UDP with source port 53 |
| Port range | `tcp portrange 8000-8100` | Either TCP port sits in range |
| Protocol | `tcp`, `udp`, `icmp`, `icmp6`, `arp` | Protocol per supported decode/link type |
| IPv4/IPv6 | `ip`, `ip6` | Matches IPv4 or IPv6 packets |
| Layer 2 | `ether host 02:00:00:00:00:01` | Source/dest MAC where link type supports |
| VLAN | `vlan` | Matches VLAN encapsulation when tags persist and decoder supports |

**The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` here are documentation addresses**, never targets for unauthorized capture outside labs.

### 4.1. Combining `and`, `or`, `not`

~~~text
# Only from host A to host B over TCP/443.
src host 192.0.2.10 and dst host 198.51.100.20 and tcp dst port 443

# Both TCP/443 and UDP/443 to the same destination host.
dst host 198.51.100.20 and (tcp dst port 443 or udp dst port 443)

# Capture DNS queries and responses over UDP/TCP port 53 across hosts.
(udp port 53 or tcp port 53)

# Capture IPv4 or IPv6, still requiring testing for extension headers/tunnels.
(ip or ip6) and tcp port 443
~~~

**Use explicit parentheses** whenever mixing operators. Never rely on operator precedence memory to write expressions that might record unrelated services.

### 4.2. A Logic Mistake That Captures Too Broadly

~~~text
# ERROR-PRONE: missing parentheses, host condition may not constrain the OR branch.
host 192.0.2.10 and tcp port 443 or udp port 53

# CLEAR INTENT: capture TCP/443 or UDP/53 only when involving host A.
host 192.0.2.10 and (tcp port 443 or udp port 53)
~~~

In the first expression, `udp port 53` can match DNS traffic from **completely unrelated hosts** outside scope. Both expressions still require checking **source/destination direction** if the goal is solely traffic from host A to server B.

### 4.3. `host` and `port` Match Both Directions

~~~text
# Capture both send and receive directions of a TCP/443 flow involving host A:
host 192.0.2.10 and tcp port 443

# Only packets from A to B with destination port 443:
src host 192.0.2.10 and dst host 198.51.100.20 and tcp dst port 443
~~~

Two distinct investigative questions:

- If you only need **outbound requests**, source/destination filters may fit.
- If you need **handshakes, resets, retransmissions, or response timing**, capture **both directions** or capture from both ends.

Seeing outbound packets without return traffic **does not prove the server failed to respond**; replies may traverse another path or have been excluded by the capture filter.

## 5. Tie Capture Filters to Technical Goals

### 5.1. Checking a TCP Handshake to an API

**Question:** does client A receive SYN/ACK from server B over TCP/443?

~~~text
host 192.0.2.10 and host 198.51.100.20 and tcp port 443
~~~

This preserves **both directions** between both hosts if addresses aren't NATed and TCP headers decode cleanly. You can narrow further with **TCP flags filters** to verify SYNs only, yet avoid dropping ACK/RST/retransmissions when diagnosing slow connections.

### 5.2. Observing a Host's DNS Resolution

~~~text
host 192.0.2.10 and (udp port 53 or tcp port 53)
~~~

This **does not** cover DNS-over-HTTPS (usually TCP/443), DNS-over-TLS (usually TCP/853), DNS-over-QUIC, or in-app resolver logic. Never conclude "no DNS occurred" just because UDP/53 is empty.

### 5.3. Checking Services Using Both TCP and QUIC

~~~text
host 192.0.2.10 and (tcp port 443 or udp port 443)
~~~

Packets on UDP/443 **may** carry QUIC/HTTP/3, though port alone does not prove the protocol. Capture filters also **cannot read URLs, users, TLS SNIs, or plaintext requests** inside encrypted traffic.

### 5.4. Capturing ICMP Related to Slow Connections

~~~text
host 192.0.2.10 and (tcp port 443 or icmp or icmp6)
~~~

**Critical limitation:** an ICMP error from an intermediate router carries the **router's source IP**, not client A/server B, so `host A` can filter out the very ICMP packet you need (depending on whether `host A` appears in the outer IP header vs. quoted inner header—standard BPF `host` checks outer headers). In authorized labs, consider a **second brief targeted capture** solely for ICMP/ICMPv6 on the interface rather than opening unbounded full capture.

## 6. TCP Flags and Byte-Offset Filters: Powerful Yet Error-Prone

Classic BPF can inspect bytes/fields inside packet headers:

~~~text
# Select TCP packets with the SYN bit set, including SYN and SYN-ACK.
tcp[tcpflags] & tcp-syn != 0

# Only when SYN is set and ACK is unset (initial SYN flags).
tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn
~~~

**Warnings:**

- Header-offset filters depend on parser/link type, IP fragmentation, and IPv6 extension header handling.
- SYN without ACK **does not prove a brand-new connection** or an attack; it could be a retransmission.
- Avoid capturing only SYN and discarding SYN/ACK/RST/ICMP when diagnosing two-way connectivity.
- `tcpdump` optimizations and BPF code generation vary by OS/libpcap.

### 6.1. Port Filtering Is Not a Stateful Firewall

Classic capture filters lack **full TCP stream state**, do not know user authentication, do not reassemble TLS payloads, and cannot inspect `HTTP GET /admin` inside encrypted streams.

Never treat capture filters as **access control**. Blocking unauthorized connections requires firewalls, CNI NetworkPolicy, ACLs, WAFs, mTLS/authorization, or dedicated enforcement points.

## 7. Filtering Too Early Can Destroy Evidence

Display filters can be adjusted **without touching the original PCAP file**. Capture filters discard packets **before writing**, leaving **zero way to recover dropped packets from that file**.

Example investigating an HTTPS fault:

| Overly Narrow Filter | Evidence at Risk of Loss |
|---|---|
| Only `tcp port 443` | DNS, UDP/443 QUIC, ICMP/ICMPv6 errors, route changes |
| Only `dst port 443` | Server SYN/ACK, responses, RSTs where source port is 443 |
| Only pre-NAT client IP | Traffic seen at capture points behind NAT |
| Only IPv4 | IPv6 Happy Eyeballs/fallback paths |
| Only outer TCP at tunnel endpoint | Inner workload traffic or encapsulated protocols |
| Only packets with SYN bit | Application stalls, window updates, data retransmissions |
| Only one interface | Asymmetric traffic on another NIC/namespace |

### 7.1. A Useful Two-Tier Scope

1. **Primary collection scope:** bounded by approved interface, host/service, duration, snaplen, and authorization.
2. **Conditional expansion:** expand to related protocols/paths (DNS, ICMP, router/NAT side) only when initial evidence warrants and approval is granted.

This balances **minimization** with **completeness**. Never capture all raw payloads by default claiming "forensics needs everything": expansion requires justification, deadlines, an owner, and secure storage.

## 8. Data Minimization: Control Multiple Dimensions

**Capture filters are only one limiting dimension.** Evaluate at least:

| Dimension | Tool / Control | Limitations to Understand |
|---|---|---|
| **Location** | Correct host/NIC/network namespace/SPAN port | Wrong vantage misses packets entirely |
| **Target** | `host/net/port/protocol` BPF | Cannot filter user/tenant/HTTP body when encrypted |
| **Duration** | Capture window, stop condition | Faults outside window leave zero evidence |
| **Packet count** | Packet count limit | Cap may trigger before the fault occurs |
| **Packet length** | Snaplen `-s` | May fail to drop all payloads or cut needed headers |
| **Storage** | File rotation/size quota | Rotation can overwrite evidence or halt early |
| **Field scope** | Flow-only/metadata telemetry instead of PCAP | Less payload inspection depth |
| **Access** | RBAC, encryption, access logs | PCAP files remain sensitive data |
| **Retention** | Retention, deletion, backups | Local delete is incomplete if replicas/backups linger |
| **Sharing/export** | Evaluated redaction, anonymization | Hashing IPs never guarantees full anonymity |

### 8.1. Snaplen: Truncates Packets, Not Safe Payload Scrubbing

**Snaplen (snapshot length)** caps **maximum bytes saved per packet**. For instance, `-s 96` tries to keep headers, yet can still include **application payload bytes** depending on Ethernet/VLAN/IP options, header lengths, and encapsulation.

~~~text
Real packet on wire:           1514 bytes
Selected snaplen:                96 bytes
Captured length:          up to 96 bytes
Original packet length:      1514 bytes (metadata if capture format records it)

Truncated bytes are absent from that packet record.
Yet the first 96 bytes may already hold sensitive data.
~~~

**Never claim `-s 96` means "metadata only" or "cannot hold tokens."** Short headers leave payload bytes starting well before byte 96. Conversely, with VLAN/QinQ, IPv6 extension headers, GRE/VXLAN, or TLS parsing, a 96-byte snaplen may **cut off fields needed for analysis**.

### 8.2. Snaplen and TLS Analysis

Encrypted TLS still exposes metadata such as IPs, ports, packet sizes, and timing. Analyzing handshakes requires enough record bytes; an overly short snaplen drops handshake extensions. Capturing full TLS handshakes **does not enable decrypting application data**.

In TLS 1.3, do not expect readable application payloads from PCAP alone. Never collect or demand private keys/session secrets without explicit task authorization, and never paste them into tickets/chats/logs.

### 8.3. Storage Size and Packet Rate

Rough estimate:

\[
\text{Size} \approx \text{packets/second} \times \text{capture seconds}
\times \text{average saved bytes per packet}
\]

Add **per-record overhead, file headers, container formats, metadata, write amplification, and rotated files**. This is not an exact guarantee. Saved bytes can be smaller than wire traffic via snaplen, yet **the sensor and mirror path must still ingest wire traffic prior to filtering at the sensor**.

### 8.4. Do Not Confuse Packet Truncation with Packet Loss

- **Truncation:** packet was recorded, yet `captured length < original length` due to snaplen/backend.
- **Packet loss/drop:** needed packet **was never recorded** due to filters, blind sources, buffer overflows, or driver/mirror limits.
- **Filter exclusion:** packet was **intentionally discarded**; not a capture engine bug, yet narrows analytical coverage.

Truncated packets cannot reconstruct unsaved bytes. An empty 0-packet file cannot prove the system emitted zero traffic.

## 9. Capture Point, Direction, and Network Blind Spots

### 9.1. Client-Side, Server-Side, and Middlepoints

Suppose a client calls an API through NAT:

~~~mermaid
flowchart LR
    CLIENT["Client 192.0.2.10"] -->|"Pre-NAT: source A"| NAT["NAT / firewall"]
    NAT -->|"Post-NAT: alternate source"| SERVER["API server 198.51.100.20"]
    CP1["Capture point A"] -.-> CLIENT
    CP2["Capture point B"] -.-> NAT
    CP3["Capture point C"] -.-> SERVER
~~~

Capture location matters more than a tidy filter:

- Pre-NAT sees the **original client private/source address**.
- Post-SNAT sees only the **translated** address; filtering on original source misses it.
- With DNAT/load balancers, visible destination IP/port may be the **Service VIP**, backend IP, or Pod IP depending on vantage.
- Under asymmetric routing, one vantage may observe **only one direction**.
- Capturing on one Pod/node misses traffic hitting other replicas, interfaces, or namespaces.

Comparing two capture points requires recording **clocks and time drift**, location, link type, flow direction, NAT policies, and file integrity—never subtract timestamps assuming identical clocks.

### 9.2. VLAN and QinQ

On VLAN-tagged Ethernet, filters may require the `vlan` keyword depending on how frames are captured:

~~~text
# When packets retain visible 802.1Q VLAN tags.
vlan and ip and tcp port 443

# QinQ/double-tagged only when decoder and capture path support it.
vlan and vlan and ip and tcp port 443
~~~

**Warning:** the `vlan` keyword shifts **offsets used by the compiler for subsequent filter terms**; mixing `vlan` and `or` requires compiling/testing on the exact **DLT/link type**. NICs or vSwitches may **strip VLAN tags via hardware offload**, altering host captures relative to wire frames. Never assume every PCAP preserves VLAN IDs.

### 9.3. VXLAN, Geneve, GRE, IPsec, and Other Tunnels

~~~text
Outer packet:
  Outer IP + UDP (possibly VXLAN/Geneve)
    -> Tunnel header
      -> Inner Ethernet/IP/TCP/application
~~~

Filtering `tcp port 443` on a node's physical NIC can **miss inner TCP/443** if that point sees only outer UDP tunnels. Some backends offer specialized tunnel filters, yet support and offsets vary by product.

When investigating Kubernetes/cloud overlays:

1. Determine whether the capture point sits **before or after encapsulation**.
2. Identify outer endpoint IPs/ports and overlay IDs.
3. Prefer capturing **inside the network namespace or at the workload interface** when authorized and appropriate.
4. Never attempt to decrypt VPN/IPsec/TLS beyond approved scope.
5. Correlate CNI traces/counters, VPC flow logs, and service telemetry when raw payloads are unneeded.

### 9.4. Fragmentation: Ports May Not Sit in Every Fragment

IP fragmentation produces multiple fragments where **subsequent fragments lack full TCP/UDP headers**:

- A `tcp port 443` capture filter may match the **initial fragment** and drop trailing fragments lacking port fields.
- Analyzing without trailing fragments skews retransmission and payload views.
- IPv6 uses extension and fragment headers; BPF transport/port matching can be constrained by backend and header chaining.
- MTU/PMTUD faults involve **ICMP Fragmentation Needed** or **ICMPv6 Packet Too Big** from intermediate routers, which narrow `host client` filters can drop.

When investigating fragmentation, **widen protocol/address scope briefly within authorization** rather than assuming every packet exposes decodable ports.

### 9.5. Privacy Risks Persist with Encrypted Traffic

An undecrypted TLS/QUIC PCAP still reveals:

- Public or private IPs, hostnames (when exposed), MACs, VLAN IDs, network topology.
- DNS queries, timing patterns, traffic volumes, and endpoint activity.
- Observable TLS handshake metadata in certain versions/protocols.
- Customer info across unencrypted HTTP, SMTP/IMAP, or legacy protocols.
- Metadata correlatable with other logs to identify users or behaviors.

**Payload encryption does not turn a PCAP into public data.** Classify and protect PCAPs based on both direct contents and inferable information.

## 10. Offloads, Performance, and Packet Accuracy Limits

### 10.1. TSO/GSO/GRO/LRO/Checksum Offloads

NICs and kernels process packets via **offloading**:

| Mechanism | Observable Impact in Host Captures |
|---|---|
| TSO / GSO | Capture sees **large segments** before the NIC splits them onto the wire |
| GRO / LRO | Capture sees multiple incoming segments **coalesced** at or before capture |
| Checksum offload | Checksum appears "incorrect" at capture point despite valid wire packet |
| VLAN offload | Tags may be absent in host-side captures |
| Hardware filtering | NIC/driver drops traffic before the capture engine sees it |

Never alter production NICs or disable offloads just to make PCAPs look like textbook Wireshark traces; changing offloads impacts throughput and latency. For exact wire evidence, consider properly placed TAP/SPAN or approved external sensors without raising operational risk.

### 10.2. SPAN/TAP/Mirroring Can Drop Packets

SPAN/mirror ports face bandwidth and priority limits; aggregating multiple busy ports drops copies before reaching the sensor. Cloud mirroring also enforces service, instance-type, and path limits.

Therefore:

- A PCAP missing a packet **does not prove the packet was absent on the wire**.
- Collect interface/sensor drop counters, total throughput, queue/buffer pressure, and time sync data.
- Mirror packet ordering/timestamps may differ slightly from the original link.
- Filtering with BPF at the sensor **does not reduce bandwidth hitting the mirror port** if traffic is copied prior to filtering.

### 10.3. Capture Counters: Reading in Context

When `tcpdump` exits, it usually prints:

~~~text
<n> packets captured
<m> packets received by filter
<k> packets dropped by kernel
~~~

**Counter semantics vary by OS, driver, and libpcap implementation.** Never mechanically compute `received by filter − captured` as exact packet loss without checking your capture backend's documentation. "Dropped by kernel" can read 0 while packets were dropped at the switch/SPAN/driver or intentionally excluded by the capture filter.

**Required checks:**

1. Packet counts and duration vs. interface baseline traffic.
2. Drops at sensor, kernel buffers, NIC/vSwitch, and mirror infrastructure.
3. CPU, disk I/O, free space, PCAP write errors, and flow distribution.
4. Timestamp quality/clock offset when comparing sensors.
5. **Positive control**: a valid known flow the sensor is guaranteed to see.

## 11. Preparing an Authorized Capture Session

Before running any live capture command, confirm:

- **Owner and purpose:** ticket/incident, approver, what data needs observation.
- **Environment:** authorized lab or owned system only—never capture third-party networks.
- **Interface:** exact NIC/network namespace and traffic direction.
- **Filter:** reviewed expression, bidirectional where needed, accurate protocol/port/host.
- **Duration:** explicit deadline; never leave captures running indefinitely.
- **Bounds:** `snaplen`, packet count, file size/rotation, disk quota, and storage path.
- **Access:** authorized investigators only, restricted encrypted storage.
- **Privacy:** assess PII/payload risk; collect the least sensitive data that answers the question.
- **Evidence:** time source, tool version, exact command/filter, hash/file metadata, and chain of custody for IR.
- **Cleanup:** retention/deletion plan, controlling copies across tickets/chats/emails/backups.

### 11.1. Privileges That Should Not Be Widened for Capture

Packet capture often requires **elevated network privileges** in the OS/container/backend. Never:

- Grant broad `root`/`CAP_NET_RAW`/`CAP_NET_ADMIN` to production apps for debugging convenience.
- Mount host network namespaces, runtime sockets, or privileged containers for unapproved tests.
- Alter firewall/IDS rules, disable TLS, or enable production promiscuous mode without change approval.
- Copy PCAPs to personal laptops or paste payloads into unauthorized issue trackers.

Organizations can provide **capture services, approved diagnostic hosts, or flow telemetry** to minimize who holds live packet-capture privileges.

## 12. Practical `tcpdump` Examples: Syntax and Limits

**Important note:** all example addresses and hostnames are **lab/documentation fixtures**. These commands **were not executed while writing the lesson** and **do not generate traffic**; they yield useful results only when the lab has real matching traffic, valid interfaces, and operator permissions. Use `sudo` solely per system policy—never escalate privileges by altering permissions.

### 12.1. List Interfaces and Compile Filters Without Capturing

~~~bash
# Display interfaces visible to libpcap/tcpdump.
tcpdump -D

# Print compiled filter instructions to inspect the expression.
# Does not run live packet capture.
tcpdump -d 'host 192.0.2.10 and (tcp port 443 or udp port 53)'
~~~

`tcpdump -d` prints the human-readable filter program and exits; `-dd`/`-ddd` print alternate encodings. Compiler acceptance **does not prove** the filter matches live packets on a given interface; test on a lab PCAP with matching link type and packet layout.

### 12.2. Capture to File with Packet Count and Snaplen Bounds

~~~bash
# Run only in an authorized lab or endpoint.
# Interface lo and 127.0.0.1 are local loopback examples.
# Replace with approved interface/lab host when authorized.
sudo tcpdump \
  -i lo \
  -nn \
  -s 96 \
  -c 50 \
  -w ./lab-loopback-443.pcap \
  'host 127.0.0.1 and tcp port 443'
~~~

| Option | Meaning | Limitations |
|---|---|---|
| `-i lo` | Select Linux lab loopback interface | Blind to physical NIC/VM traffic |
| `-nn` | Skip hostname and port name resolution in display | Does not strip IPs/payloads written to PCAP |
| `-s 96` | Save at most 96 bytes per packet | **May still capture payload or cut headers** |
| `-c 50` | Stop after matching/captured count per tool semantics | Waits indefinitely if no packets match |
| `-w file.pcap` | Write packets to file | File holds sensitive bytes; restrict access and storage |
| `'host ... and tcp port ...'` | Capture filter | Limits by predicate; does not prove completeness |

**Crucial:** even with `-c 50`, the command **will not stop early** if zero matching traffic arrives. Always pair with a time limit via platform orchestration or Linux `timeout` when bounded duration is mandatory.

### 12.3. Stopping After a Fixed Duration

~~~bash
# GNU coreutils timeout on Linux; SIGINT lets tcpdump exit cleanly.
# Run only with authorization and approved output path.
sudo timeout --signal=INT 30s tcpdump \
  -i lo \
  -nn \
  -s 96 \
  -c 100 \
  -w ./lab-loopback-443-window.pcap \
  'host 127.0.0.1 and tcp port 443'
~~~

On some `timeout` builds, hitting the deadline returns a timeout **exit status** even though `tcpdump` terminated cleanly and wrote the PCAP. **Never assume file existence proves validity**; inspect file integrity afterward. Avoid harsh kills or shell redirection that corrupt flushing/closing when clean termination exists.

### 12.4. Bounding Size with File Rotation

~~~bash
# Example tcpdump size rotation in a Linux lab.
# -C 5: roughly 5 million bytes per file (per tcpdump).
# -W 3: caps file count alongside -C; may overwrite circularly.
sudo tcpdump \
  -i lo \
  -nn \
  -s 96 \
  -C 5 \
  -W 3 \
  -w ./lab-rotating.pcap \
  'host 127.0.0.1 and tcp port 443'
~~~

**Never use this command for forensic evidence needing preservation** without accounting for rotation/overwrites. With `-C` and `-W`, `tcpdump` performs **circular rotation**, overwriting older files. This command **has no built-in time cap**; use external duration/stop controls.

For security incidents, use **an appropriately sized evidence repository, controlled rotation, and runbook-aligned hashing/chain-of-custody** so jobs never overwrite unarchived evidence.

### 12.5. Reading Offline Files Without Printing Raw Payloads

~~~bash
# Read existing lab PCAP, printing bidirectional summary per filter.
tcpdump -nn -r ./lab-loopback-443.pcap 'tcp port 443'

# Inspect file metadata before moving.
ls -lh ./lab-loopback-443.pcap

# Generate SHA-256 digest to verify file integrity.
sha256sum ./lab-loopback-443.pcap
~~~

`tcpdump -r` **captures zero new packets**, yet summary lines still expose IPs/ports/timestamps. Avoid `-A` or `-X` (ASCII/hex payload dumps) unless authorized and genuinely required.

**Hashing does not encrypt or de-identify a file.** Hashing only verifies whether bytes changed across checkpoints; PCAP contents still require access controls and encryption.

## 13. TShark/Wireshark: Never Confuse `-f` and `-Y`

### 13.1. Bounded Capture with TShark

~~~bash
# Example on lab loopback lo (Linux).
# -f: libpcap capture filter.
# -a duration:30: auto-stop after duration.
# -c 100: additional packet count limit.
# -s 96: snaplen (does not guarantee scrubbing payloads).
tshark \
  -i lo \
  -f 'host 127.0.0.1 and tcp port 443' \
  -a duration:30 \
  -c 100 \
  -s 96 \
  -w ./lab-tshark.pcapng
~~~

With `-w`, output defaults to **PCAPNG** depending on TShark version. Filename extensions do not prove format; check with an appropriate reader.

### 13.2. Display Filters on Existing Files

~~~bash
# -Y applies a display filter to packets already in the file.
# Does not shrink the original file or modify captured bytes.
tshark \
  -r ./lab-tshark.pcapng \
  -Y 'tcp.port == 443' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e ip.dst \
  -e tcp.srcport \
  -e tcp.dstport
~~~

**Note:** for IPv6 traffic, IPv4 fields `ip.src`/`ip.dst` remain blank; add `ipv6.src`/`ipv6.dst` for dual-stack captures. Protect exported fields too, since they identify endpoints.

### 13.3. Syntax Differences

| Need | libpcap Capture Filter | Wireshark/TShark Display Filter |
|---|---|---|
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| IPv4 Host A | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| DNS port 53 | `udp port 53 or tcp port 53` | `dns` when dissector recognizes DNS |
| TCP SYN bit | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| IPv6 traffic | `ip6` | `ipv6` |

Display filter `dns` leverages **protocol dissectors**, whereas capture filters inspect only supported headers/bytes at capture time. Never swap keywords mechanically between the two.

## 14. Misconceptions About Application-Level Filtering

### 14.1. "Filtering TCP/443 Means Only App X's HTTPS"

False because:

- TCP/443 can carry many protocols or tunnels.
- Apps can serve HTTPS on non-standard ports.
- HTTP/3/QUIC typically runs on **UDP/443**, not TCP.
- Multiple websites or tenants share CDN IPs.
- NAT/proxies alter observed endpoints.

IP/port filtering is **network-level selection**—never verification of URLs, SNIs, domains, users, or tenants.

### 14.2. "Filtering `not port 22` Is Safe Because It Skips SSH"

A negative filter does not render remaining packets harmless. It can omit incident-relevant evidence while still retaining far more sensitive payloads. Apps also use non-standard ports, tunnels, or multiplexing.

**Prefer positive allow filters tied to the goal** over long `not` exclusion lists guessing what to skip. Any exclusions must be reviewed against your threat model and tested with sample traffic.

### 14.3. "Small Snaplen Captures No PII"

False. IPs/MACs, DNS names, TLS metadata, and partial payloads can still identify people or devices. `-s 96` is never de-identification.

### 14.4. "Transport-Encrypted PCAPs Are Safe to Share"

False. Metadata and unencrypted side protocols remain sensitive, and keying material or cleartext can appear in other flows. Classify PCAPs by **actual contents**, enforcing viewer controls and retention.

### 14.5. "0 Packets = Zero Communication"

Insufficient evidence. Causes include wrong interface, unmatched filter, IPv6/tunnel/hostNetwork paths, capture-path drops, or missing positive controls. Cross-check independent logs/counters and other authorized vantage points.

## 15. PCAP Data Governance: "Collecting Less" Is Not "Protecting Enough"

Raw packet captures can contain:

- IP/MAC addresses, DNS queries, hostnames, topology, device names, and activity timestamps.
- Plaintext HTTP headers/cookies/URLs or unencrypted service payloads.
- Application data, emails, file transfers, and credentials exposed by protocols or configs.
- mTLS/TLS handshakes, certificates, service names, and connection metadata.
- Unrelated multi-tenant/user data sharing the same interface.
- Behavioral patterns linkable to individuals despite encrypted payloads.

Therefore, **PCAPs remain sensitive data even after applying capture filters**. Handling must match organizational security classification and compliance rules.

### 15.1. Controlled Lifecycle

~~~mermaid
flowchart TD
    REQ["Ticket / purpose / scope / owner"] --> REVIEW["Approve privacy, filter, location, duration"]
    REVIEW --> CAP["Bounded capture with drop telemetry"]
    CAP --> VERIFY["Verify file, hash, format, time, completeness"]
    VERIFY --> SEC["Store in secured, permissioned, encrypted vault"]
    SEC --> ANA["Analyze minimal working copies"]
    ANA --> REP["Redacted reports / approved extracts"]
    REP --> RET["Retention / legal hold if applicable"]
    RET --> DEL["Compliant deletion and copy verification"]
~~~

**Chain of custody** matters when PCAPs serve as investigative evidence: record creator, time, host/capture point, filter, tool/version, hash, accesses, and copies/transfers. A matching file hash **does not prove the sensor saw every packet**; it proves byte consistency across hashing checkpoints.

### 15.2. Pick the Least Sensitive Data That Answers the Question

| Investigative Question | Preferred Data | When to Escalate |
|---|---|---|
| Was a TCP connection opened to DB? | Flow logs, SYN/SYN-ACK/RST, firewall counters | When measuring exact retransmissions/timings |
| Why did DNS fail to reply? | DNS resolver logs, query/response summaries | When needing DNS headers or packet timing |
| Was there a TLS handshake fault? | App/proxy TLS alerts, metadata, bounded capture | When authorized record-level proof is needed |
| Is a link dropping packets? | Interface/drop counters, telemetry, bounded header capture | When counters cannot explain the cause |
| Is sensitive data exfiltrating? | DLP, egress logs, proxy/app audits | Raw payload only by explicit approval, never default |
| Which Kubernetes Pods talked? | CNI flow verdicts, workload identities, service traces | Overlay/Pod PCAP if needed and authorized |

**Full-payload packet capture is not a mandatory first step** for every fault. In systems handling personal, customer, or secret data, application/service telemetry lowers risk while still answering the question.

### 15.3. Encryption, Access Controls, and Storage

- Write files to evidence directories with **restricted permissions**, never world-readable temp directories.
- Enforce **encryption at rest**, proper key management, and TLS for transfers.
- Never drop PCAPs into emails, chats, unpermissioned tickets, or public file shares.
- Never copy PCAPs to personal laptops or unapproved cloud drives.
- Share only **approved extracts** or summary statistics when raw bytes aren't needed.
- Audit reads/downloads and forbid shared service accounts viewing all PCAPs.
- Avoid printing secrets and raw payloads in debug outputs via `-A`, `-X`, or broad field exports.

When transferring evidence across teams, use repositories with **integrity verification and recipient authorization**. Compressed archives still hold raw data; compression never replaces encryption.

### 15.4. Anonymization, Pseudonymization, and Redaction

Masking IPs with synthetic identifiers helps, yet:

- Hashed IPs can be reversed across small address ranges, side channels, or unsalted hashes.
- DNS names, timestamps, packet sizes, and traffic patterns still link back to users.
- Payload redaction can break checksums, sequence numbers, offsets, or PCAP decoding.
- Keep **protected raw originals** when legitimately required, sharing reduced derived copies.
- Verify redaction tools do not miss fields inside tunnels, unrecognized protocols, or truncated packets.

**Never declare a file "anonymous" just by dropping the IP column from an exported table.** When identity protection is needed, conduct privacy reviews and verify unlinkability for the intended use.

### 15.5. Retention, Legal Holds, and Deletion

A capture plan must specify:

1. **Retention expiration** per purpose, classification, and policy.
2. Accountable owner deciding extensions or deletion.
3. All copy locations: sensors, analyst workstations, SIEMs, tickets, emails, backups, object storage.
4. **Legal hold** or security incident preservation rules.
5. **Deletion/access revocation** methods per storage tier plus completion verification.

Never delete evidence under active legal/incident preservation; equally, never keep PCAPs forever "just in case."

## 16. Validating BPF Filters Before Production Use

### 16.1. Multi-Step Filter Review

1. **State hypothesis:** e.g., "TLS connections fail between API A and DB B."
2. **Map data flow:** client/server IPs/ports, NAT/VIP, IPv4/IPv6, DNS, tunnels.
3. **Select capture point:** can it see both directions and the right protocol?
4. **Write parenthesized BPF:** prevent unintended `or` expansion.
5. **Compile/syntax check:** e.g., `tcpdump -d` in supported environments—never treat compile PASS as logic PASS.
6. **Test against authorized lab PCAP:** compare expected matches vs. non-matches.
7. **Estimate volume:** packet rate, average caplen, snaplen, time/count/file caps.
8. **Assess sensitivity:** what metadata/payloads might be captured and where files land.
9. **Run brief capture with positive control** and monitor drop counters.
10. **Review results:** if evidence is insufficient, widen scope with owner justification/approval.

### 16.2. Testing Expressions Against an Existing Lab PCAP

Assuming you **already have** `./approved-lab-traffic.pcap` from an authorized environment:

~~~bash
# Creates no new live capture and leaves original file untouched.
# Prints packet summaries matching conditions.
tcpdump -nn -r ./approved-lab-traffic.pcap \
  'host 192.0.2.10 and (tcp port 443 or udp port 53)'

# Test a stricter expression to compare result sets.
tcpdump -nn -r ./approved-lab-traffic.pcap \
  'src host 192.0.2.10 and dst host 198.51.100.20 and tcp dst port 443'
~~~

**Evaluation rule:** the lab file must include **positive packets** (right host/protocol/port), **negative packets** (other hosts, protocols, directions), **return packets**, and where relevant **fragments/IPv6/VLANs/tunnels**. Without those fixtures, tests cannot prove desired coverage.

Never use `tcpdump -r` on a file pre-filtered by an old capture filter as **ground truth** for packet types already excluded at capture time.

### 16.3. BPF Optimizers Cannot Fix Wrong Targets

An expression may compile cleanly, run fast, and drop zero packets, yet still **capture the wrong users** or **miss the fault** due to wrong IPs/ports. Evaluate correctness across:

\[
\text{Filter match correctness}
 + \text{capture-point coverage}
 + \text{capture health}
 + \text{data governance}
\]

This is a **conceptual review framework**, not a mathematical scoring formula. Failing any single pillar can invalidate the entire investigation.

## 17. Threat Modeling Matrix: Risks When Collecting Packets

| ID | Risk | What Happens? | Controls and Evidence |
|---|---|---|---|
| B01 | **Unscoped collection** | Full capture enabled "just in case" on shared network | Ticket, purpose, owner, scope approval |
| B02 | **Overbroad OR capture filter** | `udp port 53` matches out-of-scope hosts | Parentheses review, offline tests |
| B03 | **Wrong capture interface** | Real responses/traffic absent | Interface and vantage-point evidence |
| B04 | **One-way packets only** | Falsely conclude server never replied | Bidirectional test, reverse-route review |
| B05 | **NAT breaks IP filter** | Post-SNAT source IP differs from chosen host | Pre/post-NAT path documentation |
| B06 | **IPv6 omitted** | Misses Happy Eyeballs/AAAA flows | Dual-stack probes and filters |
| B07 | **VLAN tags stripped** | `vlan` filter matches nothing | DLT/offload review, tagged/untagged samples |
| B08 | **Overlay tunnels** | BPF checks outer UDP and skips inner TCP | Encapsulation vantage tests |
| B09 | **Fragmentation & ext headers** | Ports missing from trailing fragments | Controlled fragment/ICMP observations |
| B10 | **Missing PMTUD ICMP** | Loses MTU/packet-too-big clues | Additional bounded ICMP capture |
| B11 | **Snaplen too short** | Drops needed headers/handshake bytes | Captured/original lengths, sample review |
| B12 | **Snaplen treated as anonymization** | Payloads/tokens remain inside early bytes | Sensitive-data review, restricted access |
| B13 | **Mirror drops** | Packets missing despite wire presence | SPAN/TAP/driver drop counters |
| B14 | **NIC offloads** | False bad checksums or giant segments | Offload awareness, alternate vantage |
| B15 | **Clock drift** | Wrong packet order across two sensors | Clock sync/offset and timestamp review |
| B16 | **Rotation overwrites evidence** | Older files overwritten before archival | Rotation design, chain of custody |
| B17 | **PCAP leaks sensitive data** | Raw file hits wide tickets/emails/shares | Encryption, RBAC, approved repository |
| B18 | **Hash mistaken for confidentiality** | Unencrypted file despite SHA-256 | Encryption, classification, access limits |
| B19 | **Incomplete redaction** | Tunnels/DNS/metadata retain identifiers | Privacy verification, minimized exports |
| B20 | **Uncontrolled retention** | PCAP persists indefinitely across copies | Retention schedule, deletion verification |
| B21 | **Packet count too low** | `-c` expires before fault appears | Time-window design, triggers/context |
| B22 | **Capture too long** | Fills disk, impacts apps/sensors | Time/count/size caps, monitoring |
| B23 | **Confusing display vs. capture filter** | Raw file holds everything despite narrow view | Compare `-f` / `-Y` semantics |
| B24 | **TLS/QUIC visibility overclaim** | Guessing URLs/identities from port/metadata | Protocol-aware scope, app audit checks |
| B25 | **Missing positive control** | 0 packets interpreted as zero traffic | Known-good flow, path/health checks |
| B26 | **Excessive capture privileges** | Privileged containers/host root given loosely | Approved capture service, least privilege |

### 17.1. Assessing Blast Radius

A capture on a **multi-tenant aggregation mirror port** has a far wider data blast radius than a scoped capture on a single app host, even with identical `tcp port 443` syntax. A tiny PCAP holding plaintext credentials can be **more sensitive** than a large header-only PCAP.

Assess risk by **purpose, observation scope, contents, affected principals, retention duration, and leak detectability**, not just file megabytes.

## 18. Test Matrix for BPF and Capture Limits

Run solely on authorized lab/test traffic using dummy payloads, documentation addresses, and zero real sessions/tokens.

| ID | Test | Expectation | Evidence |
|---|---|---|---|
| P01 | IPv4 client A → server B TCP/443 | Matches dual-host/port filter | Known-good PCAP frames |
| P02 | Server B → client A TCP sport 443 | Matches with `host` and `tcp port` | SYN/ACK/response summary |
| N01 | Unrelated host C TCP/443 | Excluded by A↔B filter | Negative sample vs. filter |
| N02 | A → B TCP/8443 | Excluded by 443-only filter | Port comparison |
| P03 | A → resolver UDP/53 in scope | Matches approved DNS filter | DNS sample |
| P04 | A → resolver TCP/53 in scope | Matches filter covering TCP DNS | DNS TCP sample |
| N03 | Unrelated host C DNS | Excluded when A is properly parenthesized | Expression diff and counts |
| N04 | Unparenthesized `A and tcp443 or udp53` | Review/test flags overly broad DNS branch | Controlled negative sample |
| P05 | Bidirectional TCP SYN/SYN-ACK | Both directions appear at visible point | Packet flags/timestamps |
| N05 | `dst port 443`-only filter | Detects omitted reverse responses | Reverse packet control |
| N06 | IPv4-only filter on IPv6 flow | Detects missing IPv6 coverage | IPv6 sample / filter test |
| P06 | Decoder-supported VLAN-tagged packet | Filter matches link type properly | VLAN-tagged PCAP |
| N07 | VLAN offload strips visible tag | Avoids claiming VLAN is absent | NIC/driver metadata |
| N08 | VXLAN/Geneve outer/inner path | Avoids expecting `tcp443` to match inner packets | Overlay lab comparison |
| N09 | Non-initial IP fragment | Detects incomplete port-filter matching | Fragmented test PCAP |
| P07 | Lab ICMPv6 Packet Too Big | Observed under expanded scope | ICMPv6 and timing evidence |
| N10 | Router-sourced PMTUD ICMP | Not dropped by overly tight host filter | Controlled ICMP example |
| P08 | Capture with `-s 96` | Recorded caplen ≤ 96 | Packet metadata/length |
| N11 | Header exceeds snaplen | Analysis flags truncation | Original vs. captured length |
| N12 | Short packet with payload before byte 96 | Never claims data is anonymized | Sanitized training packet |
| P09 | Lab count/time bounds | Capture stops per conditions | Process exit, file and command logs |
| N13 | Zero matching packets | Time limit guarantees termination | Duration evidence |
| N14 | File rotation begins overwriting | Design flags evidence-loss risk | Rotation config, file inventory |
| P10 | Offline PCAP opens cleanly | Readback/format parse PASS | `tcpdump -r` / TShark parse |
| N15 | Mirror/kernel drops occur | Refuses to call capture "complete" | Drop counters, external control |
| N16 | Suspected offload checksum error | Cross-checks path before blaming network | Offload/alternate capture evidence |
| P11 | TShark `-f` during capture | File holds only in-scope packets | File inventory + sample test |
| N17 | TShark `-Y` on existing file | Original file keeps hidden packets intact | Original hash/size comparison |
| N18 | PCAP holds sensitive test data | Access controls/redaction policies enforce properly | Approved storage/access audit |
| P12 | Evidence file SHA-256 hashed | Digest matches preserved bytes | Hash record + transfer check |
| N19 | Out-of-scope copy sharing | Blocked by permissions/data policy | RBAC/access denial evidence |
| N20 | Retention expired, no legal hold | Purged/revoked per procedure | Deletion audit/scope |
| P13 | TCP summary analysis answers question | No extra raw payload requested | Root-cause analysis note |

### 18.1. Negative Tests Require a Control Point

For example, when SYN/ACK is absent from the file:

1. **Known-good control:** a similar flow on the same sensor still appears.
2. **BPF review:** does the filter keep source port 443 for return packets?
3. **Vantage point:** does the return path traverse this NIC/SPAN?
4. **Sensor health:** dropped packets, truncation, or disk/buffer pressure?
5. **Destination health:** is the server listening, firewall denying, or app silent?

Only after these checks can you reasonably infer the server failed to reply on the observed path. **Never draw conclusions from an unverified coverage gap.**

## 19. Troubleshooting: When Filters or PCAPs Fail to Answer the Question

| Symptom | Hypotheses to Separate | Non-Escalating Checks |
|---|---|---|
| Empty PCAP file | No traffic, wrong interface, wrong filter, lack of permission | Interface inventory, offline filter test, known-good control |
| Only SYN seen, no SYN/ACK | Server/network silent **or** filter drops reverse direction | Bidirectional `host`, reverse routes, firewall logs |
| Capturing TCP/443 while app uses HTTP/3 | Real traffic runs over UDP/443 | Service/proxy logs, authorized UDP capture |
| No DNS seen on port 53 | DoH/DoT, caching, or different resolver | Endpoint resolver settings, DNS/app telemetry |
| No ICMP "Packet Too Big" | Router outside host filter, sensor off path | Bounded ICMP/ICMPv6 scope and routing evidence |
| Host A missing behind NAT | Source rewritten; server sees SNAT IP | NAT/firewall translation table and vantage |
| VLAN filter matches nothing | NIC strips tags, different DLT, or wrong offset | Driver/capture metadata and tagged lab sample |
| Pod traffic misses TCP filter on node NIC | VXLAN/Geneve or inner interface path | CNI/overlay docs, controlled inner/outer captures |
| Wireshark flags malformed/truncated | Insufficient snaplen, genuinely malformed packet, or decoder mismatch | Caplen/original length, DLT, offline parser |
| TCP checksum flagged invalid | Offloading or genuine corruption | NIC offload status and alternate vantage |
| TCP segment counts differ from wire | TSO/GSO/GRO/LRO coalescing/splitting | Capture point/driver behavior |
| Packet loss despite narrow filter | Overloaded sensor/mirror, kernel drops, disk I/O | Counters across all layers and capacity |
| File grows rapidly despite narrow display filter | Used `-Y` instead of capture `-f`, or overly wide filter | Capture command and file sample |
| File overwritten during investigation | `-C` + `-W` circular rotation | File naming/rotation policy and evidence hashes |
| PCAP holds out-of-scope data | Broad filter or mixed traffic on host/port | Review approval, isolate/store, minimize sharing |
| Old tool fails to parse PCAPNG | Format/interface metadata incompatibility | Check magic/format, use compatible reader |
| Capture fills disk | Missing time/size caps or broken rotation | Stop conditions, quotas, disk monitoring |
| Two sensors show skewed timestamps | Clock skew or different timestamp sources | NTP/PTP monitoring and offset estimation |
| HTTPS hides URL or body | TLS encryption, not a BPF bug | Authorized application/proxy logs |
| App log shows request missing from PCAP | Wrong interface, offloads, datapath bypass, or BPF filter | Trace/network path/counters correlation |

### 19.1. Diagnostic Flow for an Empty Capture

~~~mermaid
flowchart TD
    A["PCAP has 0 packets"] --> B{"Right interface and vantage?"}
    B -->|"No"| FIX["Fix capture point per approval"]
    B -->|"Yes"| C{"Known-good traffic present at point?"}
    C -->|"Unclear"| FLOW["Check interface counters / app / flow logs"]
    C -->|"Yes"| D{"BPF syntax valid and matches test PCAP?"}
    D -->|"No"| FIL["Fix expression with review"]
    D -->|"Yes"| E{"Path has NAT / IPv6 / tunnel / VLAN?"}
    E -->|"Yes"| PATH["Check outer/inner and pre/post-NAT at vantage"]
    E -->|"No"| SENSOR["Check permissions, backend health, drops, clocks"]
    FIX --> RET["Run short bounded capture"]
    FLOW --> RET
    FIL --> RET
    PATH --> RET
    SENSOR --> RET
~~~

**Never "fix" an empty PCAP by removing all filters and running unbounded capture on a shared interface.** Widen scope per hypothesis, with strict bounds and documented rationale.

## 20. 10-Step Responsible Capture Workflow

### Step 1 — State the Exact Question

Example: "Between 14:00–14:05, on API host A, are there TCP retransmissions or resets when calling DB host B on 5432?" Avoid "capture everything to find any error" without a clear goal.

### Step 2 — Confirm Authorization and Privacy Review

Document ticket, owner, purpose, timeframe, system type, data scope, retention, and authorized viewers. In multi-tenant or customer-data environments, verify legal/internal boundaries before capturing.

### Step 3 — Choose Vantage, Interface, and Flow

Document NIC, network namespace, source/destination, IP version, protocol, port, NAT/VIP, tunnels, and potential asymmetric routing points.

### Step 4 — Pick the Least Sensitive Data Source

Check flow logs, application tracing, CNI verdicts, firewall counters, or metrics first. Use raw captures only when packet-level details are required and scope is approved.

### Step 5 — Write and Review the BPF Filter

Use parenthesized expressions matching direction, host, and port. Confirm responses, ICMP, or DNS are retained if needed; avoid unparenthesized `or` or broad negations.

### Step 6 — Set Bounds and Secure Storage

Configure **time window, packet count, snaplen, file size/rotation**, disk quotas, permissioned directory, and encryption. Never cite snaplen as "anonymized."

### Step 7 — Test in Lab with Positive/Negative Controls

Compile the filter, run against sample PCAPs, and verify matching vs. non-matching flows. Check NAT/IPv6/VLAN/tunnel nuances where applicable.

### Step 8 — Run Short Capture and Monitor Telemetry

While running, watch CPU, buffers, disk, packet/drop counters, and service SLOs. If impacting systems or pulling out-of-scope data, halt per runbook.

### Step 9 — Validate File and Analyze on Working Copies

Read back the PCAP/PCAPNG, record exact command/filter, capture source, SHA-256 hash, timestamps, and missing-packet caveats. Share only needed extracts/findings rather than raw payloads.

### Step 10 — Draw Confidence-Bounded Conclusions and Clean Up

Explicitly separate **what was seen**, **what remains unproven**, capture limitations, and needed follow-up data. Apply retention/legal holds and purge unneeded copies per procedure.

## 21. Case Exercise: DNS, HTTPS, and MTU on a Hybrid Network

**Hypothetical scenario:**

`orders-api` at site A intermittently fails to reach `payments-api` in the cloud. Traffic traverses a VPN and a NAT gateway. An operator captures on the Orders server NIC using:

~~~text
# Initial filter submitted for REVIEW; not yet executed.
src host 192.0.2.10 and tcp dst port 443
~~~

The resulting file shows many SYNs with zero SYN/ACKs. The team concludes "Payments API never replies." Later, networking notes the client can attempt HTTP/3 over UDP/443, the VPN gateway has an inconsistent MTU path, and source addresses are SNATed before reaching the cloud.

### 21.1. Points to Re-Evaluate

| Symptom | Right Question | Why Initial Conclusion Was Weak |
|---|---|---|
| Only outbound SYN seen | Did the filter retain inbound SYN/ACK/RST? | `src host A and tcp dst port 443` drops return direction |
| No UDP/443 seen | Do app/gateway use QUIC? | Filter selects TCP only |
| No ICMP seen | Is there PMTUD failure from a router IP? | Filter restricts to host A and TCP |
| Cloud server misses source A | Did NAT rewrite source IP? | Filtering pre-NAT IP in the cloud misses flow |
| Loss inside VPN | Captured pre-tunnel or post-encapsulation? | Inner TCP rides inside outer UDP/ESP |
| Small PCAP via snaplen | Were needed fields truncated? | Caplen does not guarantee full headers |
| File lacks user data | Checked sensitive payloads/metadata? | Snaplen does not anonymize |

### 21.2. Practice Questions

1. Write a **bidirectional** BPF filter for TCP/443 between client A and server B at a pre-NAT capture point.
2. Write a filter covering both **TCP/443 and UDP/443** for an authorized host.
3. Why is a **separate scoped ICMP/ICMPv6 session** needed when suspecting PMTUD?
4. If post-SNAT source IP changes, what extra evidence links the two capture points?
5. Why might capturing on a tunnel NIC **fail to match inner TCP port 443**?
6. Compare `-s 96` vs. `-s 0` regarding detail and data risk.
7. Design three negative tests proving the filter excludes out-of-scope hosts while preserving return traffic.
8. If `tcpdump` reports drops, can you conclude the server never sent packets?
9. Propose storage, permissions, hashing, retention, and sharing without exposing raw PCAPs.
10. List at least three things a client-side PCAP **cannot confirm** without server or gateway logs/captures.

### 21.3. Illustrative Solution Guide

~~~text
# Bidirectional TCP/443 between two hosts at a pre-NAT point.
host 192.0.2.10 and host 198.51.100.20 and tcp port 443

# Covers TCP/443 and UDP/443 involving client A.
host 192.0.2.10 and (tcp port 443 or udp port 443)
~~~

Explanations:

- `host A and host B` matches both directions if packets retain those addresses at the capture point without protocol/header complications.
- `src host A and tcp dst port 443` discards **responses** from B.
- ICMP errors originate from **intermediate routers**; scope by protocol, interface, and window rather than locking source to A.
- With VPNs, separate **outer ESP/UDP tunnels** from **inner TCP/UDP flows**, filtering at the appropriate point.
- Across NAT, link evidence using **flow translation logs, timestamps, 5-tuples**, and translated addresses.
- `-s 0` in most `tcpdump` versions captures maximum full packets, raising payload exposure risk; **skip full capture when headers suffice**. `-s 96` can miss needed fields yet still keep sensitive bytes.
- Negative tests need out-of-scope host C, reverse direction B→A, and other protocols/ports; deny tests require positive controls.
- Packet drops or one-way captures leave "server didn't respond" **unproven**.
- Never paste raw PCAPs into tickets when flow/timing records suffice. Store raw originals per policy, share redacted extracts, hash, and enforce retention.

## 22. BPF Filter and Data Minimization Checklist

- [ ] Defined technical question, owner, approval, application, and timeframe.
- [ ] Considered flow logs, app tracing, and firewall/CNI counters before raw packet capture.
- [ ] Identified exact interface, network namespace, sensor, and routing/NAT vantage.
- [ ] Distinguished **capture filters** from **display filters**; `tcpdump` syntax differs from Wireshark `tcp.port == 443`.
- [ ] Distinguished cBPF/libpcap capture filtering from eBPF/XDP security policy engines.
- [ ] Parenthesized `and`/`or`/`not` expressions and verified source/dest and OR branches.
- [ ] Scoped filters by host/net/protocol/port/port range to avoid out-of-scope capture.
- [ ] Preserved **bidirectional request/response** traffic when analyzing handshakes/retransmissions.
- [ ] Assessed DNS, ICMP/ICMPv6, UDP/443 QUIC, and alternate ports if relevant.
- [ ] Assessed IPv4/IPv6, dual-stack resolvers, and Happy Eyeballs where applicable.
- [ ] Checked NAT/SNAT/DNAT, proxies, Service VIPs, and asymmetric routing impacts.
- [ ] Checked VLAN/QinQ tags, NIC offloads, outer/inner tunnels, and link types.
- [ ] Accounted for fragmentation/IPv6 extension headers and port-matching limits.
- [ ] Avoided expecting classic BPF to provide stateful tracking, L7 identity, TLS decryption, or firewall blocking.
- [ ] Tested expressions with known-good traffic and negative samples before live capture.
- [ ] Checked syntax/compilation while recognizing compile PASS does not prove logical correctness.
- [ ] Enforced a **time cap** alongside packet counts so captures never hang indefinitely on zero matches.
- [ ] Selected task-appropriate `snaplen`, noting truncated packets can still hold payload/PII.
- [ ] Enforced file size/rotation/disk quotas, preventing rotation from overwriting preserved evidence.
- [ ] Used `-nn` to suppress DNS lookups in output without treating it as PCAP anonymization.
- [ ] Monitored packet/drop counters, NIC/mirror drops, CPU/disk load, and clock sync.
- [ ] Separated filter exclusion, packet truncation, offload artifacts, and real packet loss.
- [ ] Verified PCAP/PCAPNG readability with compatible tools and documented accompanying metadata.
- [ ] Recorded source, timestamps, exact filter/command, file metadata, hash, and custody as needed.
- [ ] Encrypted and restricted raw PCAPs by sensitivity; excluded from public chats/tickets.
- [ ] Shared only needed extracts/fields; avoided claiming anonymity from snaplen or IP hashing.
- [ ] Defined explicit retention, legal holds, copy tracking, and deletion plans.
- [ ] Scoped operator capture rights properly; avoided arbitrary privileged containers or host access.
- [ ] Included positive/negative tests and control points before claiming a packet never existed.
- [ ] Documented limits when evidence fell short and proposed **scoped** follow-up captures rather than unbounded full captures.

**Remember:** **BPF capture filters control which packets enter a capture dataset; they are not firewalls, stream reassemblers, TLS decryptors, or data-sanitization tools.** Reliable captures pair **the right vantage point, accurate filter logic, limits on duration/count/snaplen/size, monitoring of drops and offloads, and end-to-end PCAP protection from creation through deletion**. The goal is neither the biggest nor smallest file, but **verifiable evidence sufficient to answer the question without collecting out-of-scope data**.
