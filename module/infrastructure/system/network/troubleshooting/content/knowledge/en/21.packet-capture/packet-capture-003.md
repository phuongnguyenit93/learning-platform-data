# Distinguishing Capture Filters from Display Filters

## 1. Opening Scenario: What Does "No Packets Seen" Mean?

An application on `192.0.2.10` connecting to `api.example.com` fails intermittently: TCP 443 sometimes succeeds while TLS stalls for a long time, and HTTP/3 does not work. An engineer opens Wireshark, sets a **capture filter** of `tcp port 443`, and captures for two minutes. Seeing no DNS, ICMP, or UDP packets, they conclude "there are no DNS errors, no ICMP MTU messages, and the client did not try QUIC."

This conclusion is **unsupported by the evidence**. The capture filter `tcp port 443` actively **discarded** DNS over UDP/TCP 53, ICMP, and QUIC over UDP 443 before any of those packets were kept in the capture. You cannot use a file containing only TCP 443 to prove other protocols never crossed the network. Had a **display filter** `tcp.port == 443` been applied after a broader capture, clearing the display filter would bring back the **already-captured** DNS/ICMP/UDP packets; the two operations have completely different consequences.

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to practice layered troubleshooting across DNS, IP, routing, TCP, TLS, HTTP/gRPC, and QUIC, using tools and logs to isolate root causes **without changing configurations by guesswork**. The focus is on **distinguishing capture filters from display filters**, knowing when to use each, writing valid syntax, and explaining evidentiary limits.

After studying this lesson, you will be able to:

1. Explain where and when a **capture filter** takes effect, and how it differs from a **display filter** in Wireshark/TShark.
2. Write capture expressions in **libpcap/pcap-filter syntax (typically compiled to BPF)** and display expressions in **Wireshark display-filter language**, without mixing grammars.
3. Translate common questions (host, subnet, source/dest direction, TCP/UDP port, SYN/RST, DNS, TLS, ICMP) into the proper filters.
4. Understand why **HTTP status codes, DNS query names, TCP analysis retransmissions, and TLS handshake types** normally require display filters after capturing enough packets.
5. Use `tcpdump`, Wireshark, and `tshark` with limits on time, packet count, snaplen, interface, and privacy.
6. Distinguish "packet not captured," "packet captured but hidden by display filter," "packet dropped by capture engine," and "packet never crossed observation point."
7. Design captures broad enough not to drop evidence **while avoiding out-of-scope data collection**, then deliver reproducible reports.

> **Core rule:** A packet missing from the **saved dataset** cannot be brought back by any display filter. Conversely, a saved packet merely hidden by a display filter remains visible once the filter is changed or cleared.

Addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation example ranges. The name `api.example.com` is illustrative. Capture traffic and access devices only when authorized; replace all pcap output paths below with locations approved by your organization.

## 2. Two Filter Types Operate at Two Different Stages

### 2.1. Capture Filter: Selecting Packets *Before Recording*

A **capture filter** is configured when starting packet collection. In the libpcap/Npcap ecosystem, it uses the **pcap-filter** language (commonly called a *BPF filter*). It selects which packets are **passed to the capture/recording process** from the packet stream at the observation point. Depending on the OS, interface, driver, and capture backend, filtering may run in the kernel/driver or a software layer; do not assume every device offloads or executes kernel filtering identically.

Example:

~~~text
host 192.0.2.10 and tcp port 443
~~~

On an appropriate Ethernet capture, this condition selects TCP traffic on port 443 where **either IP endpoint** is `192.0.2.10`. DNS, ICMP, UDP/QUIC, and TCP to/from other hosts **are not kept** under this filter even if they cross the interface.

Pros: reduces data to process/store, lowers over-collection risk, and can reduce resource overhead. Cons: if the condition is wrong or overly tight, **evidence is irrecoverably lost** from that capture file; you must capture again during a reproducible window.

### 2.2. Display Filter: Selecting Packets *After Data Exists*

A Wireshark/TShark **display filter** evaluates packets that have already been retained and **decoded/dissected** by recognized protocols. It selects which frames/packets **are displayed or passed to post-filter analysis** without altering packets stored in the underlying file.

Example:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

When inspecting the same pcap/pcapng file, you can switch the display filter to `dns`, `icmp`, `tcp.analysis.retransmission`, or clear it altogether to inspect the full retained dataset **provided those packets were captured initially**.

Pros: rich multi-layer expressions, filtering decoded header fields and supported application metadata, infinitely repeatable changes. Cons: cannot recover packets discarded by a capture filter, cannot decrypt encrypted payloads without valid secrets, and cannot overcome capture-source limits or packet drops.

### 2.3. Pipeline Diagram

~~~text
Traffic crossing capture point (NIC, veth, VPN, SPAN, loopback...)
                         |
                         v
             Capture backend / tap
                         |
                         v
          CAPTURE FILTER (pcap/BPF syntax)
          - non-matching packets dropped from capture set
          - matching packets proceed to capture app
                         |
                         v
      Snaplen, buffer, pcap/pcapng file or live packets
                         |
                  Dissector/protocol analysis
                         |
                         v
          DISPLAY FILTER (Wireshark syntax)
          - non-matching packets hidden from view
          - changeable/clearable to revisit saved packets
                         |
                         v
               Packet list, stream, statistics
~~~

This diagram is intentionally simplified: exact ordering of copying, snaplen truncation, kernel/driver BPF execution, and UI rendering varies across environments. **The diagnostic invariant:** capture filters restrict **what enters the capture**, whereas display filters restrict **what is shown from the capture**.

### 2.4. Quick Comparison

| Criterion | Capture Filter | Display Filter |
| --- | --- | --- |
| Timing | During packet capture, before saving to capture set | When viewing/analyzing captured packets, including live view |
| Typical syntax | libpcap/pcap-filter, BPF | Wireshark display-filter language |
| IP example | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| TCP port example | `tcp port 443` | `tcp.port == 443` |
| Effect on non-matching packet | Not saved under that filter | Retained if captured; merely hidden from view |
| Post-capture modification | Cannot recover discarded packets | Easily edited/cleared on existing file |
| Filtering HTTP status, DNS name | Not directly via Wireshark-decoded fields | Supports `http.response.code`, `dns.qry.name` when decoded |
| Filtering inferred TCP retransmissions | Lacks Wireshark expert-analysis semantics | Supports heuristic `tcp.analysis.retransmission` |
| Sensitive data exposure | Reduces collection scope when chosen properly | **Does not remove data already in the original file** |
| Performance | Can reduce packet load sent to capture app | Can consume CPU decoding/filtering large files |
| Classic pitfall | Filtering too narrowly and losing critical packets | Mistaking "not displayed" for "not in pcap" |

## 3. Capture Filter Syntax: Reading Packet Conditions Left-to-Right

The pcap-filter language uses qualifiers such as **type, direction, and protocol**:

~~~text
host 192.0.2.10
src host 192.0.2.10
dst host 198.51.100.20
net 192.0.2.0/24
tcp port 443
udp dst port 53
src port 53124
not arp
tcp and (port 443 or port 8443)
(host 192.0.2.10) and (tcp or udp)
~~~

These expressions apply when the capture backend supports pcap-filter for the corresponding link-layer type.

### 3.1. Host, Source, Destination, Subnet

| Question | Capture Filter | Note |
| --- | --- | --- |
| Packets involving one IP (bidirectional)? | `host 192.0.2.10` | Matches source **or** destination IP |
| Only packets sent by client? | `src host 192.0.2.10` | Excludes replies from server |
| Only packets going to client? | `dst host 192.0.2.10` | Excludes client-sent requests |
| Packets from a source subnet? | `src net 192.0.2.0/24` | Does not match post-NAT translated sources |
| Packets to a specific server IP? | `dst host 198.51.100.20` | Behind LB/DNAT, backend IP may differ |
| IPv6 for a specific address? | `ip6 and host 2001:db8::20` | Does not match IPv4 |
| IPv4 only? | `ip` | Excludes ARP, IPv6, and other protocols |
| IPv6 only? | `ip6` | ICMPv6 travels inside IPv6 |
| Ethernet MAC only? | `ether host 02:00:00:00:00:10` | Valid only on link types providing Ethernet addresses |

**Major trap:** `src host 192.0.2.10` captures **one direction only**; when investigating TCP timeouts or return paths, capture both server-to-client and client-to-server packets or run symmetric captures at two points. `host 192.0.2.10` is safer when you do not yet know which direction is failing.

### 3.2. Protocol, Port, and Logic

| Intent | Capture Filter | What Must Not Be Inferred |
| --- | --- | --- |
| Bidirectional TCP port 443 | `tcp port 443` | Misses QUIC UDP 443 |
| Bidirectional UDP port 443 | `udp port 443` | Misses TCP/TLS 443 |
| TCP or UDP port 443 | `(tcp or udp) and port 443` | Misses ICMP Packet Too Big |
| Traditional DNS port | `udp port 53 or tcp port 53` | Does not prove DoH/DoT absent |
| Client to HTTPS TCP server | `src host 192.0.2.10 and dst host 198.51.100.20 and tcp dst port 443` | Drops server→client return traffic |
| Both TCP 443 and ICMP | `tcp port 443 or icmp or icmp6` | ICMP scope can be large; manage capture volume |
| Exclude ARP | `not arp` | Can lose ARP evidence on L2 failures |
| TCP packets with SYN bit set | `tcp[tcpflags] & tcp-syn != 0` | Includes SYN-ACK; not just initial SYN |

Always use **parentheses** when mixing `and`/`or`/`not` so logic is unambiguous. For example:

~~~text
host 192.0.2.10 and (tcp port 443 or udp port 443 or icmp or icmp6)
~~~

still **does not guarantee** capturing all relevant ICMP errors: the source/dest IPs of the ICMP packet itself may be an **intermediate router** and a VPN gateway rather than the inner service host. When investigating PMTUD, inspect the quoted flow inside ICMP and where notifications are delivered.

### 3.3. Never Paste Wireshark Syntax into a Capture Filter Box

These two expressions **are not in the same language**:

~~~text
CAPTURE FILTER:
    host 192.0.2.10 and tcp port 443

DISPLAY FILTER:
    ip.addr == 192.0.2.10 && tcp.port == 443
~~~

`ip.addr == ...` is Wireshark field-comparison syntax, **not** valid pcap-filter. Conversely, `host 192.0.2.10` is pcap syntax, not a Wireshark display-filter expression. The two engines use distinct grammars; never copy-paste verbatim between them.

### 3.4. BPF Here Does Not Mean Any eBPF Program

In capture filtering, **BPF** refers to libpcap expressions compiled into filter bytecode supported by the capture backend. Linux also provides **eBPF** for XDP, tc, tracing, security, and dataplanes. Do not assume a pcap-filter expression like `tcp port 443` works verbatim as an XDP/eBPF program; those are different contexts and APIs.

## 4. Display Filter Syntax: Filtering on Decoded Protocol Fields

Wireshark/TShark display filters use field names and operators:

~~~text
ip.addr == 192.0.2.10
ip.src == 192.0.2.10
ip.dst == 198.51.100.20
ipv6.addr == 2001:db8::20
tcp.port == 443
tcp.srcport == 443
tcp.dstport == 443
udp.port == 443
dns
tls
icmp
icmpv6
~~~

Common operators include `==`, `!=`, `>`, `<`, `>=`, `<=`, `&&`, `||`, and `!`. Group explicitly with parentheses:

~~~text
(ip.addr == 192.0.2.10) && (tcp.port == 443)
(tcp.port == 443) || (udp.port == 443)
(ip.src == 192.0.2.10) && (ip.dst == 198.51.100.20)
!(arp) && (ip || ipv6)
~~~

### 4.1. Application-Aware Display Filters

| Question | Example Display Filter | Conditions / Limitations |
| --- | --- | --- |
| DNS packets recognized by Wireshark | `dns` | DNS over TLS/HTTPS/QUIC contents may be unreadable |
| Specific query name | `dns.qry.name == "api.example.com"` | DNS must be decoded; names/strings may be normalized |
| DNS returning NXDOMAIN | `dns.flags.rcode == 3` | Also inspect query ID/server and response flag |
| Initial TCP SYN without ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Only in decoded TCP |
| TCP RST | `tcp.flags.reset == 1` | RST alone does not identify who caused the fault |
| Suspected TCP retransmission | `tcp.analysis.retransmission` | Heuristic depends on complete capture and observed order |
| HTTP 5xx response | `http.response.code >= 500` | Only for decoded HTTP; encrypted HTTPS hides status codes |
| TLS ClientHello | `tls.handshake.type == 1` | Depends on version, dissector, and sufficient captured bytes |
| ICMPv4 Fragmentation Needed | `icmp.type == 3 && icmp.code == 4` | IPv4 ICMP only; verify PTB reaches right endpoint |
| ICMPv6 Packet Too Big | `icmpv6.type == 2` | ICMPv6 only |
| One TCP conversation | `tcp.stream == 4` | File-local index assigned by Wireshark; not a wire protocol ID |
| One UDP conversation | `udp.stream == 2` | Only when field/Wireshark version supports it |
| Packet recorded with long frame | `frame.len > 1500` | Offload/encapsulation/capture point can mislead "on-wire" view |

Field availability and exact names can vary across Wireshark versions and protocol dissectors. Use your installed version's field autocomplete and inspect **Packet Details** to verify which fields exist. A syntactically valid filter matching zero packets **does not prove** a protocol is absent: encryption, wrong dissector, missing packets, or an earlier capture filter could explain it.

### 4.2. Display Filters Do Not Decrypt Encrypted Traffic

Suppose you capture plenty of TCP 443 to `api.example.com`:

- `tcp.port == 443` matches many packets.
- `tls.handshake.type == 1` locates ClientHello when dissected and bytes suffice.
- `http.response.code >= 500` typically **matches nothing on encrypted HTTPS**, unless an authorized decryption mechanism is configured or plaintext HTTP exists in the file.

Seeing no `http.response.code` in an HTTPS capture **does not** prove the server failed to return an HTTP response. In TLS 1.3, many handshake messages after ServerHello are encrypted as well; a packet capture without session secrets has inherent visibility limits.

Never collect private keys, secrets, TLS key logs, or out-of-scope user data just to "make display filters show HTTP." For HTTPS, rely on access logs at TLS termination, request IDs, response statuses, and authorized tracing.

### 4.3. Multi-Packet Analytical Display Filters

`tcp.analysis.retransmission`, `tcp.analysis.duplicate_ack`, and Expert Information flags are **Wireshark inferences**, not a retransmission bit inside a TCP header. They depend on capture direction, capture drops, sequence/timestamps, and decode order. If a capture filter drops half the conversation, snaplen is too short, or a capture sees only one direction, analysis flags can misfire.

Thus a packet matching `tcp.analysis.retransmission` **suggests** TCP retransmission but does not by itself prove network path loss; verify TCP sequence/ACK numbers, packet timing, counters, and client/server captures.

## 5. Goal-Based BPF ↔ Wireshark Conversion Table

**Convert only conditions describing basic packet headers.** Many display expressions have no direct capture-filter equivalent because pcap-filter does not perform Wireshark-style dissection or stream reassembly.

| Purpose | Capture Filter (pcap) | Display Filter (Wireshark) |
| --- | --- | --- |
| IPv4 IP involving client | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| IPv4 source client | `src host 192.0.2.10` | `ip.src == 192.0.2.10` |
| IPv4 destination server | `dst host 198.51.100.20` | `ip.dst == 198.51.100.20` |
| Bidirectional TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| TCP destination 443 only | `tcp dst port 443` | `tcp.dstport == 443` |
| UDP destination 53 only | `udp dst port 53` | `udp.dstport == 53` |
| TCP or UDP 443 | `(tcp or udp) and port 443` | `tcp.port == 443 || udp.port == 443` |
| Both IPv4/IPv6 packets | `ip or ip6` | `ip || ipv6` |
| ARP | `arp` | `arp` |
| ICMPv4 or ICMPv6 | `icmp or icmp6` | `icmp || icmpv6` |
| TCP SYN bit set | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| TCP RST bit set | `tcp[tcpflags] & tcp-rst != 0` | `tcp.flags.reset == 1` |
| Specific DNS name | No simple/reliable pcap equivalent | `dns.qry.name == "api.example.com"` |
| HTTP 5xx | No simple pcap equivalent | `http.response.code >= 500` (when decoded) |
| Inferred TCP retransmission | No BPF equivalent with same semantics | `tcp.analysis.retransmission` |
| Decoded TLS ClientHello | No simple/reliable pcap equivalent | `tls.handshake.type == 1` |

**Subtle difference:** `host 192.0.2.10` in pcap-filter accepts address families depending on representation, though this example is IPv4. In Wireshark, `ip.addr` is **IPv4-only**; IPv6 requires `ipv6.addr`. For dual-stack coverage, write explicit combined expressions rather than assuming one filter covers both families.

### 5.1. Common Syntax Errors

~~~text
WRONG in Capture Filter:
    ip.src == 192.0.2.10 && tcp.port == 443

RIGHT in Capture Filter:
    src host 192.0.2.10 and tcp port 443

WRONG in Display Filter:
    src host 192.0.2.10 and tcp port 443

RIGHT in Display Filter:
    ip.src == 192.0.2.10 && tcp.port == 443
~~~

Even when both expressions are syntactically valid, **ensure logical equivalence**. If the capture uses `src host` while the display uses `ip.addr`, one covers only outbound while the other expects replies too.

## 6. Do Not Start with an Overly Narrow Filter

Troubleshooting a network fault usually requires **context immediately before and after the failure**. Keeping only the application port can discard the true cause:

| Symptom | Overly Narrow Capture | Evidence Potentially Lost |
| --- | --- | --- |
| Cannot connect HTTPS by name | `tcp port 443` | DNS query/response, ICMP unreachable, ARP/Neighbor Discovery |
| TLS handshake hangs on large response | `tcp port 443` | ICMP Fragmentation Needed / ICMPv6 Packet Too Big |
| HTTP/3 does not work | `tcp port 443` | QUIC UDP 443 and UDP path |
| SYN sent, no SYN-ACK seen | `src host CLIENT` | SYN-ACK has source SERVER, destination CLIENT |
| VPN fails on large packets | `host INNER_SERVER` on underlay | Outer UDP peer IP/port differs from inner IP |
| NAT or LB misroutes | `dst host BACKEND` on client NIC | Client connects to VIP; backend IP differs |
| DNS over HTTPS (DoH) | `udp or tcp port 53` | DNS travels inside TLS/HTTPS on another port |
| Packet retransmissions occurring | Capture only SYN/RST | Data/ACK/sequence numbers needed to infer loss |
| Single HTTP 502 | Capture at backend | Proxy may emit 502 before request reaches backend |

### 6.1. Scope by Question, Not by Habit

Suppose you are investigating an **HTTPS failure possibly caused by DNS, TCP, TLS, or ICMP PMTU** on a client:

~~~text
Goal: determine if client packets reach the endpoint,
      whether related DNS/ICMP/PTB occurs, and whether TCP/TLS fails.

Initial exploratory capture filter could be:
    host 192.0.2.10 or icmp or icmp6

Then display filter:
    dns || tcp || tls || icmp || icmpv6

Or run a controlled, slightly broader short-window capture,
then display-filter by flow/stream once real endpoint IPs are known.
~~~

The capture filter above still **does not guarantee capturing every relevant event** if DNS uses a local resolver on another host, outer VPN uses a different address, NAT translates the source, or ICMP targets the tunnel gateway. Always verify **capture point and visible addresses**.

### 6.2. When Is a Narrow Capture Filter Right?

Once you **already know** the endpoint, protocol, IP/port, and capture point, and need to restrict volume due to high traffic or privacy, a narrow capture filter is appropriate. For example, in a targeted window checking SYN/SYN-ACK to a backend:

~~~text
host 192.0.2.10 and host 198.51.100.20 and tcp port 443
~~~

This keeps **both directions** of the TCP flow between those two IPs when they genuinely appear on that interface. Still, if you suspect NAT, asymmetric return paths, middlebox TCP resets, or ICMP errors, plan **complementary captures** at the right points; never use a narrow file to rule out hypotheses it could not observe.

### 6.3. Two-Phase Rule

1. **Orientation phase:** capture just broad enough, short duration, data-protected; verify interface, real IP/port, DNS/proxy/NAT, and protocol.
2. **Verification phase:** once tuple/path are known, use tighter capture filters and deeper display filters for the specific stream/fields; document clearly what phase two **no longer captures**.

This workflow balances **cost, privacy, and evidence loss**. It never justifies indiscriminate user-data collection or bypassing approvals just because "troubleshooting is hard."

## 7. Practicing with `tcpdump`: CLI Filters Are Capture/BPF Filters

### 7.1. Live Observation Without Saving to File

~~~bash
# Example on an authorized Linux host; replace eth0 with real interface.
# -nn: skip IP/port name resolution to avoid extra DNS noise during analysis.
# -s 160: snaplen limit per packet saved/displayed.
# -c 200: stop after capturing 200 packets per tool behavior.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 200 \
  'host 192.0.2.10 and (tcp port 443 or udp port 443)'
~~~

Key distinctions:

- `-i eth0`: **observation point**, not just a display option. If traffic crosses `wg0`, `tun0`, veth, loopback, or an overlay, `eth0` may show only **outer traffic**.
- The quoted expression is a **capture filter**. Non-matching packets never reach this run's output.
- `-nn` prevents resolving addresses and port numbers to names; DNS lookups during live debugging add confusing noise.
- `-tttt` improves timestamp readability, though you must record timezone/clock sync when comparing multiple machines.
- `-s 160` may **truncate TLS ClientHello/DNS payloads** and limit subsequent Wireshark dissection; pick snaplen per diagnostic question and data-protection rules.
- `-c 200` caps processed packet count per tool behavior; it does not replace drop-rate or duration monitoring in all scenarios.

### 7.2. Writing a PCAP for Wireshark Analysis

~~~bash
# Example in an approved environment.
# Use controlled storage, not shared /tmp.
sudo tcpdump -i eth0 -nn -s 256 -c 300 \
  -w /secure/approved/capture.pcap \
  'host 192.0.2.10 and (tcp port 443 or udp port 443 or icmp or icmp6)'
~~~

`-w` writes captured packet bytes to a pcap file. Open it in Wireshark and explore using **display filters**. Any packet that failed the capture expression **is absent from the file**, even if you clear all display filters.

Never default to `-s 0` full-payload capture in production without business need and approval; pcaps can contain plaintext HTTP, DNS queries, URLs, tokens, cookies, app payloads, and internal topology. When explaining a snaplen-truncated packet, note that **captured length** is smaller than **original frame length**.

### 7.3. Reading Back a File with `tcpdump` Is a Special Case

~~~bash
# Query an existing pcap; does not re-capture live traffic
tcpdump -nn -r /secure/approved/capture.pcap \
  'tcp port 443'
~~~

Here `tcpdump -r` applies a **pcap-filter expression to filter records already stored in the file** while reading. It is **not Wireshark display-filter language** and cannot recover packets dropped during recording. Thus avoid over-simplifying "every `tcpdump` filter runs only before capture": **when reading offline, it filters the recorded packet set**, still using pcap-filter/BPF grammar.

### 7.4. Validate Expressions Before Long Runs

~~~bash
# Some tcpdump builds support -d/-dd/-ddd to dump
# compiled filter instructions instead of capturing.
# Check tcpdump --help/man for your installed build.
tcpdump -d 'tcp port 443'
~~~

Successful compilation confirms only that the **syntax/filter compiles in the test context**, not that it matches your target traffic on the real interface. Link-layer type and backend support still matter; on specialized interfaces, verify with a very short capture.

## 8. Practicing with Wireshark: Two Separate Input Boxes

### 8.1. Capture Filter in Wireshark

1. Identify the **interface** actually carrying target traffic: Ethernet/Wi-Fi, loopback, VPN tunnel, VM vNIC, SPAN/TAP, or container namespace.
2. Open **Capture Options** and locate the **Capture Filter** box for the configured interface/session.
3. Enter a pcap expression such as `host 192.0.2.10 and tcp port 443`.
4. Confirm the tool accepts the expression; verify interface/link type and authorized scope.
5. Capture for a short window, reproduce one operation, stop, and save pcap/pcapng in controlled storage.

Setting a filter in Capture Options **before capturing** differs completely from typing into the Display Filter bar above the packet list **after data exists**. Do not assume button placement or colors match across all Wireshark versions; rely on the labels **Capture Filter** and **Display Filter**, not bar color alone.

### 8.2. Display Filter in Wireshark

On an open capture file:

~~~text
tcp.port == 443
dns
icmp || icmpv6
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tls.handshake.type == 1
~~~

Enter an expression in the **Display Filter bar**, apply it, then **clear the filter** to return to the full saved dataset. Check **Displayed** vs. **Captured** counts in the status bar (exact wording varies by version). If Captured is 10,000 and Displayed is 50, the other 9,950 packets remain in the file—they are merely hidden from the list.

### 8.3. Clicking "Apply as Filter" Does Not Alter Original Capture Data

Wireshark can generate display expressions from fields in Packet Details, e.g., **Apply as Filter → Selected**, which avoids field-name typos. However, **exporting** only displayed packets creates a new file **containing only a subset**. If using a subset file in a report, state explicitly that it is **not the full capture**; changing display filters on the original file never deletes packets.

### 8.4. Follow TCP/UDP Stream Is an Analysis Operation

When Wireshark recognizes a stream, `Follow → TCP Stream` pairs both directions of the same TCP connection, typically applying an expression like:

~~~text
tcp.stream == 4
~~~

`4` is a **file/tool-assigned sequence index** that changes if packet order changes, files are merged, or the start is missing. It is **not** a TCP header field transmitted on the wire. You cannot use `tcp.stream == 4` as a pre-capture filter. For encrypted TLS, Follow TCP Stream cannot reveal plaintext HTTP URLs or bodies without authorized decryption.

## 9. TShark: One Tool Supporting Both `-f` and `-Y`

TShark is the command-line counterpart of Wireshark, illustrating both filters in a single command:

~~~bash
# Live capture limited to 15 seconds.
# -f: capture filter in pcap/BPF syntax
# -Y: display filter in Wireshark syntax
tshark -i eth0 \
  -f 'host 192.0.2.10 and (tcp port 443 or udp port 443)' \
  -Y 'tcp.flags.syn == 1 || udp.port == 443' \
  -a duration:15
~~~

Explanation:

1. `-f` controls which packets are captured from the interface.
2. Dissectors decode packets reaching TShark.
3. `-Y` selects which packets appear in the output per display semantics.
4. If a UDP packet fails `-f`, `-Y 'udp'` can never make it appear.

### 9.1. Offline Filtering with `-Y`

~~~bash
# Read-only on an authorized saved file; leaves original pcap untouched.
tshark -r /secure/approved/capture.pcap \
  -Y 'tcp.analysis.retransmission' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.seq
~~~

With `-r` opening a file, `-Y` filters **already-recorded packets**; `-f` is an option for **live capture**, not an equivalent replacement for Wireshark field analysis on files. If you want offline filtering via pcap-filter, `tcpdump -r file 'tcp port 443'` fits; for HTTP/DNS/TCP expert fields, use TShark `-Y`.

### 9.2. Caution When Combining `-w` with Display Filters

TShark supports writing `-w`, reading `-r`, pipeline controls, and version-dependent filter interactions. To avoid confusion over whether **the written file holds the whole capture or a filtered subset**, separate workflows into **two explicit phases** in practice:

~~~bash
# Phase A: Capture with a capture filter into an authorized file
tshark -i eth0 \
  -f 'host 192.0.2.10 and (tcp or udp or icmp or icmp6)' \
  -a duration:10 \
  -w /secure/approved/sample.pcapng

# Phase B: Read file, apply display filters per question
tshark -r /secure/approved/sample.pcapng \
  -Y 'tcp.port == 443'
~~~

In the field, check `tshark -h` for your installed version to understand exact `-Y` + file-writing behavior during live capture. Never assume a live display filter has uniform saving semantics across all TShark usages, and always verify actual packet counts in the output file.

## 10. DNS Case: Why Capturing Only TCP 443 Loses Evidence

### 10.1. Initial Measurement Design

Suppose client `192.0.2.10` uses traditional DNS followed by HTTPS TCP 443:

~~~text
T0 client queries DNS
T1 DNS server returns A/AAAA
T2 client opens TCP to chosen IP
T3 TLS ClientHello/ServerHello
T4 HTTP request/response
~~~

An opening capture filter might be:

~~~text
host 192.0.2.10 and (udp port 53 or tcp port 53 or tcp port 443)
~~~

After capturing, try these display filters:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.port == 443
tls.handshake.type == 1
~~~

However, verify whether the client resolves via **OS resolver, local stub `127.0.0.53`, container resolver, VPN DNS, DoH/DoT, or proxy**. `udp port 53 or tcp port 53` misses DoH over HTTPS and DoT on TCP 853; a host filter may also miss the real resolver IP if DNS happens on loopback or another namespace.

### 10.2. What Is Proved vs. Unproved

| Observation | Can Be Concluded | Cannot Be Concluded |
| --- | --- | --- |
| DNS response with `rcode 3` | Observed resolver returned NXDOMAIN for that query | That every resolver/client cache gives the same result |
| Only TCP SYN to target IP seen | Client attempted connection from capture point | That server received SYN without a server capture |
| No DNS packets in TCP-443-filtered pcap | That capture did not record DNS | That the client performed no name resolution |
| TLS ClientHello seen in file | ClientHello crossed the capture point | That TLS handshake succeeded or HTTP returned 200 |
| No TLS fields seen while TCP 443 exists | No decoded TLS evidence yet | That TLS is definitely absent (could be custom port/snaplen/decoder) |

For split-DNS or container resolver analysis, compare **capture source, resolver IP, and network namespace**. A host `eth0` capture may miss Pod loopback DNS; do not call that a DNS failure.

## 11. TCP/TLS Case: Finding SYN, RST, and Retransmissions Properly

### 11.1. Capturing Enough for TCP Handshake

~~~text
host 192.0.2.10 and tcp port 443
~~~

This is a reasonable capture filter **if** the client IP is pre-NAT on that interface and the target is TCP flow analysis. Once open in Wireshark:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.port == 443
~~~

**Never use `tcp.flags.syn == 1` to claim "new SYNs only"**, because SYN-ACK also has SYN=1. When inspecting retransmissions, verify sequence numbers, ACKs, windows, timing, and **capture drop counters**—not just Expert Info highlight colors.

### 11.2. When Do You Need to Add ICMP?

If handshakes or large data transfers stall, a TCP-only capture **lacks ICMPv4 Fragmentation Needed / ICMPv6 Packet Too Big**, which are essential for PMTUD. A capture filter to consider:

~~~text
(host 192.0.2.10 and tcp port 443) or icmp or icmp6
~~~

On busy networks, capturing all interface ICMP can be too broad. Prefer short durations, targeted capture points, or a separate capture at the tunnel gateway/expected ICMP receiver. If ICMP errors go to the VPN gateway IP rather than the inner client IP, a single `host 192.0.2.10` condition will miss them.

### 11.3. TLS Fields to Inspect

~~~text
tls.handshake.type == 1
tls.handshake.type == 2
tls.alert_message
~~~

Field availability and dissection depend on Wireshark version, TLS version, record fragmentation, and whether enough handshake bytes were captured. TLS 1.3 encrypts most handshake messages after ServerHello; filters cannot "see through" encryption. Use client/server TLS logs for certificate validation, signature choices, handshake state, and HTTP responses.

### 11.4. Missing Heuristic Flags Do Not Mean Zero Loss

If `tcp.analysis.retransmission` matches nothing, you still cannot guarantee zero TCP loss: relevant packets might be missing from the capture, sequences may reflect offload, or failures may manifest as timeouts or different ACK patterns. Conversely, a retransmission in a capture does not prove a firewall drop: it could be path loss, reordering, spurious retransmission, or a capture artifact.

## 12. HTTP/gRPC Case: Display Filters Go Deeper, Not Around Encryption

For plaintext HTTP on internal ports, useful display filters include:

~~~text
http.request
http.request.method == "GET"
http.request.uri contains "/health"
http.response.code >= 500
http.response.code == 302
~~~

There is no general BPF capture-filter equivalent to `http.response.code >= 500`: status codes live at the application layer, can span segmented TCP packets, and HTTPS is encrypted. To inspect HTTP responses on a plaintext test network, capture both directions on the right IP/port with adequate snaplen, then display-filter.

### 12.1. HTTP/2 and gRPC

HTTP/2 multiplexes multiple streams over one TCP connection, so:

- `tcp.stream == N` selects the **TCP connection**, not individual HTTP/2 streams.
- `http2.streamid == N` (when dissected) selects an HTTP/2 stream ID inside the relevant connection; stream IDs repeat across TCP connections, so always scope to the right conversation.
- gRPC typically uses HTTP/2 and metadata/trailers such as `grpc-status`; over encrypted TLS, these fields do not appear in raw pcaps.
- Use **access logs, request IDs, and gRPC telemetry** at proxy/backend when packet payloads are not lawfully decrypted.

A gRPC call failing with `UNAVAILABLE` while TCP/TLS remain healthy may stem from upstream proxy resets, HTTP/2 `GOAWAY`, or app logic; do not blame "missing packets" just because display filter `http` matches nothing.

### 12.2. Redirects and Proxies

When HTTP 301/302/307/308 failures occur only behind a reverse proxy, inspect `Location`/`Host`/`X-Forwarded-*` in **logs at TLS termination**, not solely an encrypted client-to-proxy pcap. A capture filter matching the frontend IP will not automatically catch the backend IP when the proxy terminates and opens a new connection. To verify both legs, place **two capture points** or inspect proxy logs, noting different NAT/SNI/ports on each leg.

## 13. UDP/QUIC Case: Different Protocol on the Same Port

HTTP/3 runs on QUIC/UDP, whereas HTTPS HTTP/1.1 or HTTP/2 typically runs on TCP/TLS. The same port **443** does not mean the same transport flow:

~~~text
TCP 443: client ── TCP SYN ──► server
                TLS handshake over TCP
                HTTP/1.1 or HTTP/2

UDP 443: client ── QUIC datagram ──► server
                TLS 1.3 handshake inside QUIC
                HTTP/3
~~~

To capture **both transports** at the observation point:

~~~text
host 192.0.2.10 and (tcp port 443 or udp port 443)
~~~

To distinguish them in Wireshark:

~~~text
tcp.port == 443
udp.port == 443
quic
~~~

`quic` matches only when Wireshark identifies QUIC; `udp.port == 443` is more reliable to confirm whether datagrams were captured even if the QUIC dissector fails. Note that a UDP packet on port 443 **does not by itself prove** QUIC; another application protocol could use UDP 443.

When a QUIC handshake stalls, a TCP-443-only capture filter cannot prove the client sent no UDP. If captures show UDP datagrams leaving the client without reaching the server, check firewall/LB UDP rules, NAT, tunnel MTU, and capture point. QUIC packetization and encryption hide many fields in pcaps; use qlog/endpoint telemetry when authorized.

### 13.1. QUIC/UDP and ICMP Packet Too Big

Investigating MTU for QUIC requires inspecting outer UDP datagram sizes and ICMPv4/ICMPv6 PTB; capture filter `udp port 443` **drops ICMP**. If a VPN wraps QUIC, underlay packets become UDP to the **VPN peer port**, not port 443 outside the tunnel. Never use an inner app-port filter to search for encrypted outer packets on a physical NIC.

## 14. NAT, Load Balancers, Containers, and Tunnels: Filter Correctly at Each Point

### 14.1. A Flow Changes Tuples After NAT

~~~text
Client C 192.0.2.10:53124
    |
    | pre-NAT:
    | src 192.0.2.10:53124 → dst 198.51.100.20:443
    v
Load balancer / NAT
    |
    | post-DNAT/SNAT, illustrative:
    | src 198.51.100.50:40001 → dst 203.0.113.20:8443
    v
Backend B
~~~

A client capture selects `host 192.0.2.10 and tcp port 443`. A backend capture may need `host 203.0.113.20 and tcp port 8443` or a filter on the proxy source IP. Reusing the leg-A filter at leg B easily returns 0 packets because the **tuple changed**, not because traffic vanished.

**Do not treat `X-Forwarded-For` as the IP packet's source IP.** It is an HTTP header added by proxies; a post-SNAT BPF capture inspects the actual **IP-layer source IP**, not `X-Forwarded-For`.

### 14.2. Network Namespaces and Interfaces

On Linux containers/Kubernetes:

- A pod/container's `eth0` may be a **veth** inside an isolated namespace.
- Node `eth0` may see only **outer VXLAN, Geneve, IPsec, or WireGuard IP/UDP**.
- Pod `lo` carries pod loopback traffic; host `lo` does not represent it.
- Kubernetes Service/Ingress can translate IPs/ports before reaching the backend.
- CNI/eBPF, service mesh sidecars, and overlays can encapsulate or redirect flows.

Filtering an inner pod IP/port on a node underlay interface can miss traffic because outer packets carry **node IPs and tunnel ports**; capture at the pod interface or account for encapsulation. Similarly, VPN `wg0` shows inner IPs while `eth0` shows encrypted outer UDP.

### 14.3. Wi-Fi, VLAN, Loopback, and Link-Layer Type

Capture-filter syntax and offset behavior also depend on the **link-layer header** exposed by the capture backend:

| Capture Point | What to Verify |
| --- | --- |
| Untagged Ethernet | IP/TCP/UDP offsets follow standard Ethernet DLT |
| 802.1Q VLAN | `vlan` in pcap-filter shifts offsets; tag structure and offload affect visibility |
| Wi-Fi monitor mode | 802.11/radiotap headers, encryption, and driver support differ from Ethernet |
| Linux cooked capture (`any` or SLL/SLL2) | Lacks raw NIC Ethernet header; MAC and VLAN fields differ |
| Loopback | Distinct DLT/headers; do not assume Ethernet |
| Tunnel interface | Sees inner traffic or tunnel headers depending on interface |
| SPAN/TAP | Sees mirrored traffic; SPAN can drop packets under overload |

For instance, low-level byte-offset BPF expressions like `tcp[13]` can behave unexpectedly on fragmented packets, VLAN tags, or non-Ethernet link types. When unsure, prefer higher-level terms like `tcp port 443` or `host ...` and **verify short output**; never assume all adapters decode or compute offsets identically.

### 14.4. Fragmentation Causes Port-Based Capture Filters to Drop Fragments

With IPv4 fragmentation, **non-initial fragments** lack the original TCP/UDP header. A BPF filter relying on `tcp port 443` or `udp port 53` fails to match trailing fragments because no port exists where the filter expects it. When investigating fragmentation/MTU issues, filter by IP host/protocol or capture more broadly and rely on Wireshark reassembly/analysis rather than assuming every fragment carries a port field.

This is crucial for VPN, GRE/IPsec, or large UDP datagrams: an L4-port capture filter can drop trailing fragments, causing reassembly to fail **inside the capture** even when the network delivered every fragment.

## 15. Snaplen, Capture Drops, Offload, and Evidentiary Limits

### 15.1. Snaplen Is Not a Filter

`snaplen` limits **how many bytes of each packet are retained**. It is distinct from a capture filter selecting which packets to keep:

~~~text
Actual packet: 1514 bytes on frame
Capture filter match: YES
Snaplen: 160

File keeps: roughly first 160 bytes of packet,
            plus original-length metadata per format/backend.
Remaining payload bytes are omitted.
~~~

If you only need IP/TCP tuples, a bounded snaplen works well and reduces sensitive data exposure. However, to dissect long DNS query names, TCP options, TLS ClientHello, plaintext HTTP, or deeply nested tunnel inner headers, short snaplen truncates required fields. Display filters cannot bring back **bytes never saved**.

**Never treat `-s 0` as a safe default.** It normally requests full packet bytes and can retain private data, credentials, or payloads. Balance technical need against authorization; store files with proper access controls and retention.

### 15.2. Capture Drops Are Not Firewall Drops

Capture tools may report:

- Packets received/captured by the capture engine per backend rules.
- Packets dropped by kernel/capture buffer when the collector falls behind.
- Packets dropped by interface/driver if reported.

These numbers **do not mean** packets were dropped by a firewall, router, application, or remote NIC. If a pcap lacks SYN-ACK, inspect **capture loss**, capture point, filters, routing direction, and logs; never declare SYN-ACK absent from a dataset with high capture drops.

A pcap showing zero reported drop counters also **does not guarantee** completeness. With SPAN mirroring, packets can drop inside the switch before reaching the collector, completely invisible to the collector's counters.

### 15.3. Offload Makes Packet Size and Checksums Hard to Interpret

NICs/kernels may enable `TSO`, `GSO`, `GRO`, `LRO`, or checksum offload. Host captures can show buffers larger than MTU or "bad" checksums before the NIC computes final wire checksums. That **is not** proof of oversized wire frames or corrupted wire checksums.

```bash
# Read-only inspection of offload features if ethtool is available
ethtool -k eth0

# Read interface counters
ip -s -s link show dev eth0
```

Do not disable offload in production just to debug. To verify on-wire behavior, compare captures from another vantage point, NIC counters, and offload state; document all measurement points.

### 15.4. Timing and Clock Synchronization

When correlating client pcaps, firewall logs, and backend pcaps, timestamps require **timezone, clock source, and estimated offset**. Packets appearing to "arrive at server before client sent them" often reflect clock drift. Never match two independent files solely by frame number or `tcp.stream`; rely on 5-tuples, TCP sequence/timing, NAT mappings, and authorized request IDs.

## 16. Layered Filters: From DNS to HTTP/QUIC

This table helps match **investigation layer** without mixing syntax:

| Layer / Question | Exploratory Capture Filter | Post-Capture Display Filter | What Remains Unobserved |
| --- | --- | --- | --- |
| Does L2 ARP resolve right MAC? | `arp` | `arp` | Excludes IPv6 Neighbor Discovery |
| IPv6 Neighbor Discovery | `icmp6` | `icmpv6` | Must check neighbor/type fields per dissector |
| Traditional DNS | `udp port 53 or tcp port 53` | `dns`, `dns.qry.name == "api.example.com"` | Excludes DoH/DoT/private DNS |
| TCP to API | `host 192.0.2.10 and tcp port 443` | `tcp.flags.syn == 1`, `tcp.flags.reset == 1` | Excludes ICMP PTB |
| ICMP PMTU | `icmp or icmp6` | `icmp.type == 3 && icmp.code == 4`, `icmpv6.type == 2` | PTB source IP differs from flow |
| TLS handshake | `tcp port 443` (scoped by flow) | `tls.handshake.type == 1` | Dissector limits and encrypted flights |
| HTTP status | `tcp port 80` (if plaintext on standard port) | `http.response.code >= 500` | Encrypted HTTPS, custom ports, h2/h3 |
| HTTP/2 or gRPC | Actual transport IP/port | `http2`, gRPC fields if decoded | TLS, stream-level metadata/trailers |
| QUIC/HTTP3 | `udp port 443` | `quic` or `udp.port == 443` | QUIC encryption, path/connection ID |
| WireGuard VPN outer | `udp port 51820` if actual port matches | `udp.port == 51820` | Inner traffic encrypted; port may vary |
| VXLAN overlay | Actual outer VTEP IP/UDP port | `vxlan` dissector when available | Inner MAC/IP post-decapsulation/fragments |

**There is no universal "one-size-fits-all" capture filter.** The right process defines the *question*, *capture point*, *tuples visible at that point*, *minimal capture conditions preserving evidence*, and *analytical display filters*.

## 17. Seven Diagnostic Scenarios with Solutions

### Scenario A — "No DNS" Because Only TCP 443 Was Captured

**Context:** Users report failures reaching `api.example.com`. Engineer runs `tcpdump 'tcp port 443'` and sees no DNS.

**Evidence:** The file contains only TCP 443; earlier the client used UDP 53 DNS on a different interface. Display filter `dns` on the TCP 443 file matches zero packets.

**Assessment:** Cannot conclude DNS did not happen. The capture filter discarded DNS on input. Pick the right interface, capture relevant DNS plus the TLS flow, and verify real/cached resolver lookups. If using DoH or a local stub, inspect the real DNS path—not just UDP 53.

### Scenario B — "No SYN-ACK" Because Only One Direction Was Captured

**Context:** Client `192.0.2.10` calls server `198.51.100.20:443`. Capture filter `src host 192.0.2.10 and tcp port 443` shows only SYN.

**Evidence:** The filter allows only packets sourced from the client IP; server SYN-ACKs have source=server and dest=client, so they **do not match**.

**Assessment:** Concluding "the server didn't reply" is a filter-logic error. To verify a handshake on an interface seeing both directions, use `host 192.0.2.10 and tcp port 443`, then display-filter SYN/SYN-ACK/ACK. If the return path uses a different interface, capture on that interface/host as well.

### Scenario C — TCP 443 Capture Drops ICMP Fragmentation Needed

**Context:** Small HTTPS requests work, while large responses stall over VPN; TCP 443 pcap shows retransmissions and no ICMP.

**Evidence:** Initial filter was `tcp port 443`. At the VPN gateway, ICMPv4 Type 3 Code 4 was sent to the outer peer, omitted from the client's TCP-only file.

**Assessment:** Missing ICMP reflects **filter scope and capture point**, not proof no ICMP was generated. Add a controlled capture at the gateway/underlay including ICMP, then inspect PMTU and TCP MSS/sequences. Never change system-wide MTU just because one pcap lacks notifications.

### Scenario D — TCP 443 Works, QUIC UDP 443 Missing from File

**Context:** Browser falls back from HTTP/3 to HTTP/2. Capture filter `tcp port 443` shows plenty of TLS packets.

**Evidence:** The file lacks UDP because of the capture filter; a separate authorized `udp port 443` capture reveals QUIC Initial datagrams dropped by an intermediate device.

**Assessment:** Lack of QUIC in the first file **does not prove the client skipped HTTP/3**. Separate TCP 443 from UDP 443, read browser/QUIC telemetry, and capture UDP at both ends. Do not apply TCP SYN logic to QUIC UDP.

### Scenario E — NAT Breaks Backend IP/Port Filter

**Context:** Client connects to VIP `198.51.100.20:443`; load balancer forwards to backend `203.0.113.20:8443` with SNAT. On the backend node, the engineer still uses capture filter `dst host 198.51.100.20 and tcp dst port 443`.

**Evidence:** At the backend, real packets target `203.0.113.20:8443`; the old filter matches nothing, yet backend access logs show requests and responses.

**Assessment:** The backend did not miss packets: **the capture point sees post-NAT tuples**. Record the LB mapping, filter on actual backend IP/port, and correlate request IDs/timestamps. Never report "no traffic" from a filter mismatched to the vantage point.

### Scenario F — Offload Makes Wireshark Show Frames Larger Than MTU

**Context:** Linux host capture shows `frame.len > 9000` on an MTU 1500 interface; network team suspects tunnel jumbo frames.

**Evidence:** Host has TSO/GSO enabled; capture grabbed buffers before NIC segmentation. Wire-side captures or counters record no Ethernet frames exceeding limits.

**Assessment:** This may be an **offload/capture artifact**, not proof of MTU mismatch. Check `ethtool -k`, packet length/segment metadata, and another vantage point; do not disable offload or change MTU in production.

### Scenario G — "No HTTP 503" Because Traffic Is Encrypted

**Context:** Client receives HTTP 503 from an HTTPS gateway. Wireshark captures all TCP 443, yet display filter `http.response.code == 503` matches nothing.

**Evidence:** TLS completed; HTTP responses are encrypted inside TLS records and the pcap lacks authorized decryption. Proxy access logs record `status=503` with matching request ID.

**Assessment:** Display filter misses HTTP fields because the **application layer is unreadable in the capture**, not because HTTP 503 never happened. Use logs at TLS termination or valid telemetry; do not harvest private keys/session secrets just to "expose" payloads.

### Scenario H — Spurious TCP Retransmissions Caused by Capture Packet Loss

**Context:** Wireshark highlights extensive `tcp.analysis.retransmission`; ops plans to tune server retransmission timeouts.

**Evidence:** Capture drop counters on the SPAN collector are very high; direct server and client captures show normal ACK/data progression; SPAN packet order is incomplete.

**Assessment:** Separate **capture pipeline packet loss** from path packet loss. TCP expert fields are inferences from captured data and misfire when packets are missing. Fix observation point, window, filter, snaplen, or collector before blaming the TCP stack.

## 18. A Repeatable Diagnostic Workflow

~~~text
User reports connection error/slowness needing packet capture
                         |
                         v
         Define layered question and capture point
         (client / proxy / gateway / backend / pod)
                         |
                         v
         Which IP/port does that point actually see?
         (pre/post NAT, inner/outer, IPv4/IPv6)
                         |
                         v
         Design CAPTURE FILTER broad enough
         not to discard needed evidence
                         |
                         v
         Capture with bounded time/packet count,
         appropriate snaplen, and authorized access
                         |
                         v
         Check captured count, drops, truncation
                         |
                         v
         Use DISPLAY FILTER to inspect DNS/TCP/TLS/
         HTTP/ICMP/QUIC, changing freely as needed
                         |
                         v
         Packets not showing?
            |-- Hidden by display filter → clear/change
            |-- Missing from file → check capture filter,
            |   snaplen, capture loss, interface, NAT
            |-- Encrypted/undecoded → endpoint logs
            |   or proper dissector
                         |
                         v
         Correlate two-point evidence + app/proxy logs
         → conclusion and hypothesis-falsifying test
~~~

### Nine Operational Steps

1. **Lock down symptom and scope:** URL/hostname, client source, IP/proxy/VPN, protocol (TCP/UDP/QUIC), timestamp, verbatim error, and safe reproduction steps.
2. **Choose capture location:** which client interface, resolver, VPN `wg0` vs. physical `eth0`, proxy upstream vs. backend, pod namespace vs. node underlay. Confirm **inner vs. outer traffic**.
3. **Construct the real 5-tuple:** source/destination IP:port, protocol, direction, pre/post NAT; confirm A/AAAA DNS results and whether a proxy changes the peer.
4. **Pick capture filter by question:** keep enough for request/reply and critical control protocols (DNS, ICMP, ARP/NDP if needed), while bounding host/port and authorized duration.
5. **Capture and store securely:** tool/version, interface/link type, timezone, window, snaplen, file hash/retention per policy; avoid sweeping personal payloads.
6. **Verify capture quality:** captured/displayed counts, capture drops, truncated bytes, offload, and clock drift; note explicitly if one direction is missing.
7. **Analyze via display filters:** TCP SYN/RST/retransmission, DNS query/response, ICMP PTB, TLS handshake, plaintext/authorized-decrypted HTTP fields, QUIC UDP, flow/stream IDs.
8. **Cross-check at least one independent source:** server/ingress logs, firewall counters, `TCP_INFO`, app telemetry, or a second capture point. Never assign blame solely from "missing packets" under a narrow filter.
9. **Hand off findings:** state observed/missing evidence, capture/filter limits, and remaining hypotheses; choose a **single-variable** test to falsify hypotheses before altering firewalls/routing/timeouts.

## 19. Capture Filter vs. Display Filter Report Template

~~~text
Incident / impacted service: ...
Date/time/timezone, reproduction window: ...
Client/runtime, DNS/URL/proxy/VPN, real source/dest: ...
Observed leg (client→proxy or proxy→backend): ...
Host/interface, network namespace, link-layer type: ...
Inner or outer tunnel? Pre/post NAT tuple?: ...
Check objective / initial hypothesis: ...
Verbatim CAPTURE FILTER: ...
Filter rationale, protocols/traffic potentially excluded: ...
Tool/version/backend (tcpdump/Wireshark/TShark, libpcap/Npcap): ...
Snaplen, packet/time limits, file format, secure storage path: ...
Captured count, drop counts, truncated packets, offload: ...
Verbatim DISPLAY FILTER per analysis pass: ...
Displayed count vs. captured count: ...
5-tuple, TCP flags/sequence, DNS/ICMP/TLS/HTTP findings: ...
Source/dest of missing packets and alternate capture points: ...
Correlated logs/counters/request IDs: ...
Positive evidence observed: ...
What cannot be inferred due to capture/filter/crypto limits: ...
Competing hypotheses and next test: ...
Owner, minimal approved change, and rollback: ...
~~~

**Data protection:** Pcaps can expose URL queries, DNS names, internal IPs, tokens, cookies, plaintext bodies, certificates, and identifying metadata. Display filters **do not strip data from the original file**. Capture filters reduce risk upfront yet do not automatically anonymize a pcap. Enforce least privilege, explicit purpose, tight snaplen, short retention, file protection, and approved sharing channels. Never enable promiscuous/monitor mode or capture others' traffic outside authorized scope.

## 20. Self-Check Questions

**Q1.** What is the single most important consequence separating a capture filter from a display filter?

**A:** Capture filters decide which packets are saved during capture; display filters hide/show already-saved packets after decoding. Packets dropped during capture cannot be recovered from that file.

**Q2.** Is `ip.addr == 192.0.2.10 && tcp.port == 443` valid inside Wireshark's Capture Filter field?

**A:** No. That is Wireshark display-filter syntax. The matching capture filter is typically `host 192.0.2.10 and tcp port 443`.

**Q3.** Does `src host 192.0.2.10` guarantee seeing the server's SYN-ACK back to the client?

**A:** No. SYN-ACK has source=server and destination=client; use a bidirectional filter like `host 192.0.2.10` if the interface sees both directions.

**Q4.** After capturing with `tcp port 443`, can switching the display filter to `dns` reveal UDP 53 DNS packets?

**A:** Not if DNS was excluded by the capture filter and never saved. You must re-capture with a condition including DNS at the right observation point.

**Q5.** In TShark, how do `-f` and `-Y` differ?

**A:** `-f` takes a pcap/BPF capture filter; `-Y` takes a Wireshark display filter. They run at different pipeline stages and use different grammars.

**Q6.** Why does `tcp.analysis.retransmission` lack a simple pcap/BPF capture-filter equivalent?

**A:** It relies on stateful TCP sequence/timing analysis across multiple packets, not a single header bit. Basic BPF capture filters do not track stream state or dissect with those semantics.

**Q7.** Which packet types match `tcp.flags.syn == 1`?

**A:** Both initial SYN and SYN-ACK (since both set SYN=1). To match SYN without ACK, combine with `tcp.flags.ack == 0`.

**Q8.** `http.response.code >= 500` matches nothing in an HTTPS capture containing TCP/TLS. Can we say the server never returned HTTP 500?

**A:** No. HTTP responses are likely encrypted inside TLS, preventing Wireshark from decoding status codes. Check TLS-termination logs or valid telemetry.

**Q9.** TCP 443 appears, while QUIC UDP 443 is absent from a `tcp port 443` file. Can we rule out HTTP/3?

**A:** No. The capture filter discarded UDP. Check the UDP path and QUIC telemetry with an appropriate capture/point.

**Q10.** A pcap shows only client-outbound packets with no reply. How many branches must be checked before concluding the server is silent?

**A:** At minimum: one-way capture filter (`src host`), capture point missing return path, asymmetric NAT/routing, capture packet loss, or the server genuinely not replying. Check each branch.

**Q11.** Why can port-based capture filters miss non-initial IPv4 fragments?

**A:** Trailing fragments often lack the TCP/UDP header/ports expected by BPF. When investigating fragmentation, filter by IP/host appropriately and reassemble on a complete capture.

**Q12.** Does snaplen 128 mean a capture filter keeping only 128 packets?

**A:** No. Snaplen limits **bytes saved per packet**, whereas `-c` (in `tcpdump`) limits packet count. They are unrelated concepts.

**Q13.** Wireshark shows `frame.len > 1500` on an MTU 1500 host. Are jumbo frames definitely on the wire?

**A:** No. TSO/GSO/GRO, tunnels/encapsulation, and capture point can make observed lengths differ from wire frames; verify offload and another capture point.

**Q14.** `tcpdump` reports packets dropped by kernel. Does that mean the firewall dropped that exact number of packets?

**A:** No. That means capture buffers/kernel collector could not keep up. Firewall drops and capture loss are different metrics.

**Q15.** In Kubernetes, capturing on node `eth0` shows no pod IP even though pod↔pod works. Why?

**A:** Outer VXLAN/Geneve/IPsec carries node/VTEP IPs instead of inner pod IPs; namespaces/veth, Service NAT, or eBPF datapaths also apply. Pick the right inner/outer point.

**Q16.** Can `tcp.stream == 4` be used as a live capture filter?

**A:** No. It is a Wireshark display filter referencing a file-assigned stream index, not a TCP header field available to pcap filters.

**Q17.** Is `udp port 53` enough to prove all application DNS behavior?

**A:** No. DNS can use TCP 53, DoH/DoT, proxies, or cached resolvers; determine the app's true DNS path.

**Q18.** What display filters identify IPv4 PTB and IPv6 PTB in an adequately captured file?

**A:** `icmp.type == 3 && icmp.code == 4` for IPv4 Fragmentation Needed and `icmpv6.type == 2` for IPv6 Packet Too Big; the capture filter must also retain ICMP at the right vantage point.

**Q19.** What are the pros and risks of narrow capture filters?

**A:** Pros: lower disk/CPU usage and less out-of-scope data; risk: discarding critical diagnostic packets that cannot be recovered from the saved file.

**Q20.** Are a full capture file and an "export displayed packets" file equivalent?

**A:** Not necessarily. Exporting a subset saves only displayed packets, omitting the rest of the original capture. Reports must distinguish full captures from subsets.

## 21. Capstone Exercise: Large HTTPS Packet Failure Over VPN

In an **authorized lab**, set up or use sanitized traces containing a client, DNS resolver, VPN tunnel, and HTTPS server. Simulate two requests: small requests succeed, large responses hang. Design:

1. **Capture A at client inner interface** covering DNS (if used), TCP 443, and relevant ICMP. Write the exact capture filter and explain why it preserves SYN-ACK.
2. **Capture B at outer VPN interface** using the real peer IP, UDP tunnel port, and ICMP; explain why filtering by inner server IP may fail on encrypted outer packets.
3. **Display passes:** DNS query/response, SYN/SYN-ACK, TLS ClientHello, TCP retransmissions/ACKs, ICMPv4 fragmentation-needed or ICMPv6 PTB (if present).
4. **Quality comparison:** captured vs. displayed counts, capture drops, truncated bytes, offload, and timestamp synchronization.
5. **Two competing hypotheses:** e.g., PMTU black hole vs. proxy/backend response timeout. Select one gateway/endpoint measurement or log to falsify each.

Passing criteria: submit a table listing **capture filter**, **display filter**, **capture point**, **packets guaranteed retained**, **packets possibly excluded**, and **observed evidence with its limitations**. Your conclusion must distinguish "**absent from file**," "**hidden by display filter**," "**protocol undecoded**," and "**potential capture packet loss**" before recommending network or application configuration changes.
