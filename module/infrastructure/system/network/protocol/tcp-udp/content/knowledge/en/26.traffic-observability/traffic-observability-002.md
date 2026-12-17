# Capture Filters and Display Filters

When analyzing TCP/UDP traffic, the packet volume can be huge. Filters help focus on the exact traffic under investigation, such as a single IP address, a service port, a TCP connection, DNS queries, or ICMP messages. However, there are two types of filters serving two different stages:

- **Capture filter:** decides which packets are collected during capture. This filter usually uses BPF/libpcap syntax.
- **Display filter:** decides which packets are shown in the analysis tool after data has been captured. Wireshark has its own display filter language based on decoded fields.

The two filter types do not share syntax and do not have the same effect. A capture filter excludes packets from the collected data; packets not written to the capture file cannot be recovered with a display filter. A display filter only hides packets from the current view while keeping them in the capture file so they can be shown again when the filter changes.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, chapter **Traffic Observability**. It teaches how to choose the right filter type, write expressions for TCP/UDP, and apply filters in a network troubleshooting workflow.

## Objectives

After this lesson, you will be able to:

- Distinguish BPF/libpcap capture filters from Wireshark display filters.
- Choose when to apply filters to reduce capture load or narrow analysis results.
- Write filter expressions by host, subnet, port, protocol, direction, and TCP flags.
- Combine conditions using AND, OR, NOT, and parentheses.
- Filter common scenarios such as TCP handshake, retransmission, DNS, ICMP, and UDP.
- Use tcpdump and tshark with the proper capture/display filter options.
- Recognize why filters miss packets.
- Retain capture evidence broad enough for further investigation without collecting unnecessary sensitive data.

## 1. Two Different Filtering Stages

An analysis session typically has two stages:

~~~text
Network / Interface
      |
      v
Capture filter (BPF/libpcap)
      |
      v
Collected packets
      |
      v
Capture file (.pcap / .pcapng)
      |
      v
Display filter (Wireshark)
      |
      v
Matching packets displayed
      |
      v
Flow, stream, and error analysis
~~~

### Capture Filter

A capture filter is applied before or as packets enter the capture. The tool uses an expression to decide which packets to keep.

For example, if you capture only UDP port 53, packets not matching the expression will not be saved in the capture file. This reduces disk space, data volume to process, and sometimes load on the capture system.

On the flip side, if you later need to analyze TCP port 443 and TCP was excluded during capture, you cannot use a display filter to recover those packets.

### Display Filter

A display filter is applied after packets have been captured and decoded. Wireshark can display packets selectively by protocol field, TCP flag, stream index, retransmission analysis, or payload values.

For example, after capturing a file containing both TCP and UDP, you can sequentially inspect:

- DNS: only packets Wireshark recognizes as DNS.
- TCP handshake: SYN and SYN/ACK.
- Retransmission: packets the analyzer identifies as TCP retransmissions.
- A specific TCP stream: packets belonging to a chosen stream index.

Display filters are convenient for testing multiple hypotheses on the same capture file without recapturing.

### Quick Comparison

| Property | Capture filter | Display filter |
|---|---|---|
| When applied | During capture | After capture |
| Common syntax | BPF/libpcap | Wireshark display filter |
| Goal | Select packets to collect | Select packets to display |
| Impact on file | Non-matching packets are normally not saved | Packets remain in the file |
| Can change after capture? | Excluded packets cannot be recovered | Can be changed at any time |
| Example | `udp port 53` | `dns` |
| Common tools | tcpdump, Wireshark capture options, tshark `-f` | Wireshark, tshark `-Y` |

An overly narrow capture filter can discard needed evidence. When the root cause is not yet known, capture a reasonably broad scope for a short duration, then use display filters to narrow down the analysis.

## 2. Capture Filters and BPF/libpcap Syntax

Capture filters generally use Berkeley Packet Filter (BPF) syntax implemented via libpcap or a compatible mechanism. The expression compiles into packet-filtering conditions in the capture path.

Basic syntax includes protocol, host, network, port, and qualifiers indicating direction or address type.

### Common Primitives

| Primitive | Meaning | Example |
|---|---|---|
| `host` | IPv4 or IPv6 address as source or destination | `host 192.0.2.10` |
| `src host` | Source host | `src host 192.0.2.10` |
| `dst host` | Destination host | `dst host 192.0.2.20` |
| `net` | Subnet as source or destination | `net 192.0.2.0/24` |
| `src net` | Source subnet | `src net 192.0.2.0/24` |
| `dst net` | Destination subnet | `dst net 198.51.100.0/24` |
| `port` | TCP or UDP source/destination port | `port 443` |
| `src port` | Source port | `src port 53000` |
| `dst port` | Destination port | `dst port 443` |
| `portrange` | Range of TCP/UDP ports | `portrange 10000-20000` |
| `tcp` | TCP packets | `tcp` |
| `udp` | UDP packets | `udp` |
| `icmp` | ICMP over IPv4 | `icmp` |
| `icmp6` | ICMPv6 | `icmp6` |
| `ip` | IPv4 packets | `ip` |
| `ip6` | IPv6 packets | `ip6` |
| `vlan` | Packets carrying a VLAN tag | `vlan` |

Not every primitive is meaningful for every link-layer type or libpcap version. When using complex filters, verify that they compile on the actual capture host.

### Examples by Host and Port

Capture only traffic to or from one host:

~~~bash
tcpdump -ni eth0 'host 192.0.2.10'
~~~

Capture only TCP to or through port 443:

~~~bash
tcpdump -ni eth0 'tcp port 443'
~~~

Capture only UDP port 53:

~~~bash
tcpdump -ni eth0 'udp port 53'
~~~

Capture only packets destined for a server:

~~~bash
tcpdump -ni eth0 'dst host 192.0.2.20'
~~~

In these examples, the addresses belong to documentation ranges; substitute addresses from the environment under investigation. Interface names should also match the actual interface.

### Filtering by Subnet

Capture traffic between the host and a subnet:

~~~bash
tcpdump -ni eth0 'net 192.0.2.0/24'
~~~

Capture only traffic destined for that subnet:

~~~bash
tcpdump -ni eth0 'dst net 192.0.2.0/24'
~~~

Subnet filters are useful when investigating traffic to a VLAN or service address range. Verify the prefix length; an incorrect subnet can miss traffic or capture too many packets.

## 3. Combining Conditions in Capture Filters

BPF uses logical keywords:

- `and` or `&&`: both conditions must be true.
- `or` or `||`: at least one condition must be true.
- `not` or `!`: negates a condition.
- Parentheses: group conditions to control evaluation order.

Example capturing only TCP port 443 from a subnet:

~~~bash
tcpdump -ni eth0 'tcp and port 443 and src net 192.0.2.0/24'
~~~

Capture DNS over UDP or TCP:

~~~bash
tcpdump -ni eth0 'port 53 and (udp or tcp)'
~~~

Exclude SSH to focus on other traffic:

~~~bash
tcpdump -ni eth0 'not port 22'
~~~

Capture traffic from a host to a server over TCP or UDP port 9000:

~~~bash
tcpdump -ni eth0 'host 192.0.2.10 and port 9000 and (tcp or udp)'
~~~

Use parentheses when combining AND and OR. Do not rely on memorizing operator precedence for long expressions; explicit grouping helps reviewers and prevents filtering mistakes.

### Direction

The `src` and `dst` qualifiers specify the direction of the field being checked:

- `src host` checks the source address.
- `dst host` checks the destination address.
- `src port` checks the source port.
- `dst port` checks the destination port.

If you want both requests and responses between two endpoints, usually use `host A and host B` or `host A and port P` depending on the goal. Only use `src` or `dst` when you truly want one direction.

## 4. Filtering TCP Flags with Capture Filters

The TCP header includes flags such as SYN, ACK, FIN, RST, PSH, and URG. Capture filters can test bits in the TCP flags field.

Capture only TCP SYN:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & tcp-syn != 0'
~~~

Capture only SYN without ACK, commonly used to inspect connection-opening SYNs:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

Capture only TCP RST:

~~~bash
tcpdump -ni eth0 'tcp[tcpflags] & tcp-rst != 0'
~~~

TCP offset checks like these work for standard TCP packets. With IP fragmentation, IPv6 extension headers, or special header encapsulations, simple offset expressions may not match as expected. When you need exact flag inspection after Wireshark decodes packets, display filters are usually easier to read.

## 5. Display Filters in Wireshark

Display filters use field names provided by Wireshark dissectors. The syntax differs from BPF and typically uses `==`, `!=`, `>`, `&&`, `||`, and `!`.

### Common Fields

| Field | Meaning | Example |
|---|---|---|
| `ip.addr` | Source or destination IPv4 | `ip.addr == 192.0.2.10` |
| `ip.src` | Source IPv4 | `ip.src == 192.0.2.10` |
| `ip.dst` | Destination IPv4 | `ip.dst == 192.0.2.20` |
| `ipv6.addr` | Source or destination IPv6 | `ipv6.addr == 2001:db8::10` |
| `tcp.port` | TCP source or destination port | `tcp.port == 443` |
| `tcp.srcport` | TCP source port | `tcp.srcport == 53000` |
| `tcp.dstport` | TCP destination port | `tcp.dstport == 443` |
| `udp.port` | UDP source or destination port | `udp.port == 53` |
| `udp.dstport` | UDP destination port | `udp.dstport == 53` |
| `dns` | Packet decoded as DNS | `dns` |
| `icmp` | ICMPv4 | `icmp` |
| `icmpv6` | ICMPv6 | `icmpv6` |
| `tcp.flags.syn` | TCP SYN flag | `tcp.flags.syn == 1` |
| `tcp.flags.ack` | TCP ACK flag | `tcp.flags.ack == 1` |
| `tcp.len` | TCP payload length | `tcp.len > 0` |
| `udp.length` | UDP length field | `udp.length > 1200` |
| `tcp.stream` | TCP stream index | `tcp.stream == 0` |
| `tcp.analysis.retransmission` | Packet identified by the analyzer as a retransmission | `tcp.analysis.retransmission` |

Fields can vary across Wireshark versions and dissectors. You can type part of a field name in the filter bar or use Auto-completion to view available fields.

### Filtering a Host or Service

Display packets whose source or destination IPv4 is a given host:

~~~text
ip.addr == 192.0.2.10
~~~

Only packets from the client:

~~~text
ip.src == 192.0.2.10
~~~

Only TCP or UDP port 443 packets:

~~~text
tcp.port == 443 || udp.port == 443
~~~

DNS only:

~~~text
dns
~~~

Note: filtering port 53 does not guarantee every DNS packet appears. DNS can use TCP/UDP port 53, DoT commonly uses TCP port 853, and DoH travels over HTTPS and cannot be identified solely by port 53.

### Filtering the TCP Handshake

SYN without ACK:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

SYN/ACK:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 1
~~~

RST:

~~~text
tcp.flags.reset == 1
~~~

FIN:

~~~text
tcp.flags.fin == 1
~~~

These filters help observe connection setup and teardown. To understand a specific connection, combine them with address/port filters or use the stream index.

### Filtering Retransmissions and Data-Carrying Packets

Packets identified by Wireshark as TCP retransmissions:

~~~text
tcp.analysis.retransmission
~~~

TCP segments with payload:

~~~text
tcp.len > 0
~~~

A specific TCP stream:

~~~text
tcp.stream == 0
~~~

Stream index 0 is an example. Select a packet in the list and use Follow TCP Stream to view the reassembled data of the connection. The stream index is assigned per current capture file, not as a permanent network identifier.

### Combining Conditions

A host exchanging TCP port 443 or UDP port 443:

~~~text
ip.addr == 192.0.2.10 && (tcp.port == 443 || udp.port == 443)
~~~

DNS queries/responses from a host:

~~~text
ip.addr == 192.0.2.10 && dns
~~~

TCP retransmissions to a server:

~~~text
ip.dst == 192.0.2.20 && tcp.analysis.retransmission
~~~

UDP datagrams larger than a threshold:

~~~text
udp.length > 1200
~~~

ICMP or ICMPv6:

~~~text
icmp || icmpv6
~~~

Display filters can reference deeper decoded fields than capture filters. However, if a packet was excluded by a capture filter, a display filter cannot show it.

## 6. Same Goal, Two Syntaxes

One of the most common mistakes is entering a display filter into the capture filter box or vice versa.

| Goal | Capture filter (BPF) | Display filter (Wireshark) |
|---|---|---|
| UDP DNS | `udp port 53` | `udp.port == 53` or `dns` |
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| IPv4 host | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| Source host | `src host 192.0.2.10` | `ip.src == 192.0.2.10` |
| Destination host | `dst host 192.0.2.20` | `ip.dst == 192.0.2.20` |
| TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| ICMPv4 | `icmp` | `icmp` |
| TCP or UDP port 9000 | `port 9000 and (tcp or udp)` | `tcp.port == 9000 || udp.port == 9000` |

Do not mechanically convert filters by swapping `and` for `&&`. The two languages have different field systems, primitives, and filtering capabilities.

## 7. Using Filters with tcpdump

tcpdump takes the capture filter at the end of the command. Examples:

Capture UDP DNS on interface eth0:

~~~bash
sudo tcpdump -ni eth0 -nn 'udp port 53'
~~~

Capture TCP SYN to port 443:

~~~bash
sudo tcpdump -ni eth0 -nn 'tcp dst port 443 and tcp[tcpflags] & tcp-syn != 0'
~~~

Capture a single host and save to a file:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w host-traffic.pcap 'host 192.0.2.10'
~~~

Read a capture file:

~~~bash
tcpdump -nn -r host-traffic.pcap
~~~

Common options:

- `-i eth0`: select the interface.
- `-n` or `-nn`: do not resolve hostnames/service names, keeping output consistent and avoiding extra lookup traffic.
- `-s 0`: capture the full packet up to the tool/driver limit instead of a small default snaplen.
- `-w file.pcap`: write packets to a file.
- `-r file.pcap`: read from a captured file.
- `-c 1000`: stop after the specified number of packets.

Interface names and permissions depend on the operating system. On some systems, administrative privileges or appropriate capabilities are needed to capture.

### Checking Whether a Filter Is Valid

If an expression has invalid syntax or is unsupported, tcpdump usually reports an error while compiling the filter. Test a small expression first, then add conditions incrementally. For long filters, use parentheses and quote the entire expression so the shell does not interpret logical characters.

## 8. Using Filters with tshark

tshark is Wireshark's command-line tool. Two key options:

- `-f`: capture filter, using BPF/libpcap syntax.
- `-Y`: display filter, using Wireshark syntax.

Capture DNS using a capture filter:

~~~bash
tshark -i eth0 -f "udp port 53"
~~~

Read a capture file and display only DNS:

~~~bash
tshark -r traffic.pcapng -Y "dns"
~~~

Capture more broadly while displaying only TCP retransmissions:

~~~bash
tshark -i eth0 -f "tcp" -Y "tcp.analysis.retransmission"
~~~

Capture TCP/UDP on port 443 and display only packets for one host:

~~~bash
tshark -i eth0 -f "tcp port 443 or udp port 443" -Y "ip.addr == 192.0.2.10"
~~~

In the last example, `-f` narrows the packets collected, while `-Y` filters only the display. If the goal is to keep all TCP/UDP 443 traffic in a file for later inspection, omit `-Y`.

## 9. Filter Selection Workflow During Investigation

### Step 1: Define the Question

Write down a concrete question before crafting a filter:

- Can a client establish a connection to the server?
- Is the server receiving UDP requests?
- Are there TCP retransmissions in a flow?
- Do DNS queries receive responses?
- Are there ICMP error messages or Packet Too Big messages?
- Is traffic traversing the expected interface and direction?

The clearer the question, the easier it is to validate the filter.

### Step 2: Choose the Interface and Capture Point

Capture on the interface that actually carries the traffic. A host can have Ethernet, Wi-Fi, VPN, loopback, bridge, and virtual NICs. Capturing on the wrong interface can give the false impression that packets do not exist.

If traffic passes through NAT, a load balancer, or a tunnel, observed addresses/ports on either side may differ. Document the capture location to interpret header fields accurately.

### Step 3: Decide Whether to Use a Capture Filter

Use a capture filter when:

- Traffic volume is high and file size must be bounded.
- The question is clear and the host/port/protocol to capture is known.
- You need to reduce the number of packets entering the capture pipeline.
- Policy requires limiting the scope of collected data.

Keep the capture broader when:

- The cause is not yet known.
- You may need to see related ICMP, DNS, TCP, and UDP traffic.
- Investigating timeouts where it is unclear where packets are lost.
- Correlating multiple flows or detecting unexpected traffic.

### Step 4: Capture with Appropriate Duration and Snaplen

Example capturing one host briefly while saving full packets:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 -w incident.pcap 'host 192.0.2.10'
~~~

If you do not know which host is involved, capture more broadly for a short interval and use a ring buffer or size limits per operational policy.

### Step 5: Use Display Filters for Analysis

Open the file in Wireshark. Progress from broad to narrow filters:

1. `ip.addr == 192.0.2.10`
2. `tcp || udp`
3. `tcp.flags.syn == 1`
4. `tcp.analysis.retransmission`
5. `tcp.stream == 3`

These expressions are examples; replace addresses and stream index with real data. Changing display filters never modifies the original file.

### Step 6: Correlate with Logs and Metrics

A packet capture shows packets at the capture point. It does not always prove the application received, parsed, or processed the data. Correlate timestamps with:

- Application logs and request IDs.
- TCP socket state.
- UDP sequence/loss metrics if the application tracks them.
- Firewall/load balancer logs.
- Interface drops and NIC counters.
- RTT, retransmissions, timeouts, and queue depth.

### Step 7: Record Filters Along with Context

Document:

- The capture filter used.
- Display filters used at each step.
- The interface and capture point.
- Start/end times and timezone.
- Snaplen and promiscuous mode state, if applicable.
- Tool versions when reproducibility is needed.
- Which traffic was excluded by the capture filter.

This helps others understand the scope of the evidence and the limits of your conclusions.

## 10. Common Mistakes That Cause Filters to Miss Packets

### Capturing on the Wrong Interface

Traffic may traverse a VPN, bridge, or virtual NIC instead of the physical interface you are watching. List interfaces and confirm packets appear on the expected one.

### Filtering the Wrong Direction

`src host` captures only packets with that host as the source. If you need both requests and responses, use `host` or an appropriate bidirectional OR expression.

### Forgetting IPv6

A filter using only `ip` or `ip.*` fields will exclude IPv6. If the service supports IPv6, add `ip6` in capture filters and `ipv6.*` in display filters, or use a filter covering both stacks.

### Forgetting TCP When Filtering Only UDP

DNS does not only use UDP; TCP is also used for large responses, truncation fallback, or zone transfers. If the question involves DNS overall, do not capture only UDP port 53.

### Port Filters Missing Encrypted Protocols

DoT commonly uses TCP port 853 by default, while DoH typically runs over HTTPS. Filtering only port 53 will not cover all DNS traffic.

### VLANs and Tunnels

VLAN tags, QinQ, GRE, VXLAN, IPsec, or encapsulation layers can affect how filters see headers. A simple filter may need adjustment for the link-layer type and packet layer being captured.

### Snaplen Too Small

Capturing only part of each packet can omit payloads or trailing fields from the file. The analyzer cannot decode or inspect data that was not saved. Use a snaplen suited to your goal; `-s 0` is often helpful when full packets must be preserved.

### Overly Narrow Capture Filter

If you capture only `tcp port 443`, you will miss path-error ICMP messages, DNS lookups, UDP/QUIC, or related traffic on other ports. When the cause is unclear, prefer a sufficiently broad short capture and narrow down with display filters.

## 11. Promiscuous Mode Is Not a Capture Filter

Promiscuous mode allows a NIC to pass frames it sees on the segment up to the host even when the destination MAC is not that NIC's address. It does not mean the host can see all traffic across a switched network.

On modern switches, a host normally sees only traffic destined for it plus relevant broadcast/multicast traffic. To observe traffic from other ports, you need a SPAN/mirror port, a network TAP, or an authorized capture point along the path.

A capture filter decides which packets are kept after the capture mechanism receives them. Promiscuous mode decides whether the NIC accepts additional frame types at the link layer. The two concepts solve different problems.

For Wi-Fi, monitor mode is an 802.11-layer capture mode distinct from Ethernet promiscuous mode. Visibility depends on the adapter, driver, channel, and network encryption.

## 12. Protecting Data During Capture

Packet captures can contain:

- IP and MAC addresses.
- DNS queries and domain names.
- Cookies, tokens, or authentication credentials if protocols are unencrypted.
- Application contents.
- Metadata about timing and user behavior.

Capture only necessary traffic, with proper authorization, and for the required duration. Protect pcap files like sensitive data: restrict read permissions, store in controlled locations, encrypt when needed, and delete according to retention policies.

Capture filters can reduce collected sensitive data, though overly narrow filters can also discard critical evidence. Balance diagnostic needs against the authorized scope of data collection.

## 13. TCP and UDP Diagnostic Examples

### Scenario A: Client Cannot Establish a TCP Connection

Goal: see whether SYN reaches the server and whether the server replies with SYN/ACK.

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'host 192.0.2.10 and tcp port 443'
~~~

Display filter:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Then inspect SYN, SYN/ACK, ACK, retransmissions, and RST. If the sender capture sees SYN but the server capture does not, check the path and firewalls. If the server sees SYN but does not reply, check the listener, backlog, and host policies.

### Scenario B: UDP Request Gets No Response

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'host 192.0.2.10 and udp port 9000'
~~~

Display filter:

~~~text
ip.addr == 192.0.2.10 && udp.port == 9000
~~~

Correlate requests and responses by endpoint, timestamp, and payload request ID if present. UDP has no transport ACK; application logs or sequence/request IDs are needed to know whether the server processed the request. Capturing on both sides determines whether packets left the sender and reached the receiver.

### Scenario C: DNS Query Timeout

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'port 53'
~~~

Display filter:

~~~text
dns
~~~

Check whether the query was sent, whether a response returned, what the response code was, and whether TCP fallback occurred. If the application uses DoT/DoH, capture the corresponding encrypted flow; the `dns` display filter may not decode its contents.

### Scenario D: Suspected TCP Retransmissions

The initial capture filter can keep all TCP for the host:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w tcp-host.pcap 'host 192.0.2.10 and tcp'
~~~

Then use the display filter:

~~~text
tcp.analysis.retransmission
~~~

Select packets and inspect the TCP stream, sequence numbers, ACKs, RTT, and timing. Wireshark classifies retransmissions heuristically; correlate sequence numbers, ACKs, and capture completeness before concluding network packet loss.

### Scenario E: Checking ICMP PMTU or Unreachable Messages

Capture filter:

~~~bash
tcpdump -ni eth0 -nn 'icmp or icmp6'
~~~

Display filter:

~~~text
icmp || icmpv6
~~~

Inspect Destination Unreachable, Fragmentation Needed, or Packet Too Big messages and correlate with related TCP/UDP flows. If the initial capture filter kept only the service TCP port, ICMP errors may have been excluded.

## 14. Practice: From Goal to Filter

Suppose you need to investigate an application with client 192.0.2.10 and server 192.0.2.20, using TCP port 8443 and UDP port 9000.

### Capture Filter

Collect both transports between the two hosts:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w app-flow.pcap 'host 192.0.2.10 and host 192.0.2.20 and (tcp port 8443 or udp port 9000)'
~~~

### Display Filter for TCP

~~~text
ip.addr == 192.0.2.10 && ip.addr == 192.0.2.20 && tcp.port == 8443
~~~

### Display Filter for UDP

~~~text
ip.addr == 192.0.2.10 && ip.addr == 192.0.2.20 && udp.port == 9000
~~~

### Display Filter for Analyzer-Flagged TCP Issues

~~~text
tcp.analysis.flags && tcp.port == 8443
~~~

### Display Filter for ICMP

~~~text
icmp || icmpv6
~~~

The capture filter above excludes ICMP. If you need to diagnose network errors or PMTU, include ICMP/ICMPv6 right at capture time:

~~~bash
tcpdump -ni eth0 -nn -s 0 -w app-flow-with-errors.pcap '((host 192.0.2.10 and host 192.0.2.20) and (tcp port 8443 or udp port 9000)) or icmp or icmp6'
~~~

This exercise shows how a capture filter must reflect the question and dependent traffic, while display filters can be changed to inspect each layer of the problem.

## 15. Pre-Conclusion Checklist

- [ ] Selected the right interface and capture point.
- [ ] Determined whether a capture filter or display filter is needed.
- [ ] Used valid BPF or Wireshark syntax.
- [ ] Inspected both request and response directions when needed.
- [ ] Considered both IPv4 and IPv6.
- [ ] Considered ICMP/ICMPv6, DNS, and auxiliary traffic.
- [ ] Checked VLANs, tunnels, and encapsulation.
- [ ] Used a snaplen large enough to preserve needed data.
- [ ] Did not confuse promiscuous mode with capture filters.
- [ ] Documented filters and capture points for reproducibility.
- [ ] Protected capture files and sensitive data.
- [ ] Correlated findings with application logs and metrics.

## 16. Common Misconceptions

- **“Capture filters and display filters share the same syntax.”** False. Capture filters typically use BPF/libpcap; display filters use Wireshark field syntax.
- **“Display filters delete non-matching packets from the file.”** False. They only hide packets from view.
- **“Display filters can recover packets excluded by a capture filter.”** False. Those packets are not in the capture file.
- **“Filtering port 53 shows all DNS traffic.”** False. DNS can use TCP/UDP 53, DoT, or DoH on other flows.
- **“`src host` shows both requests and responses.”** False. It only matches packets with that host as the source.
- **“Capturing on one interface sees the entire network.”** False. Switches, VLANs, routing, and capture placement limit visible traffic.
- **“Promiscuous mode lets you see every packet on a switch.”** False. You need mirrored traffic or a capture point along the path.
- **“Filtering the service TCP port is enough to find every timeout cause.”** False. ICMP, DNS, UDP/QUIC, and auxiliary traffic can be critical.
- **“Wireshark display filter `tcp.analysis.retransmission` proves packet loss.”** Insufficient. It is a heuristic based on the packet capture; check sequence/ACK numbers and capture completeness.
- **“The narrower the capture, the better.”** False. Overly narrow filters can discard evidence needed for new hypotheses.

## 17. Self-Check

**Question 1:** What is the most important difference between a capture filter and a display filter?

**Answer:** A capture filter selects which packets are collected before/during capture; a display filter selects which packets are shown after capture. A capture filter can prevent packets from being saved, whereas a display filter only hides packets from view.

**Question 2:** What syntax filters UDP port 53 in tcpdump?

**Answer:** `udp port 53`. This is a capture filter using BPF/libpcap syntax.

**Question 3:** What Wireshark syntax displays UDP port 53?

**Answer:** `udp.port == 53`. To see decoded DNS packets, you can use `dns`.

**Question 4:** Why should ICMP/ICMPv6 be included when investigating timeouts or PMTU?

**Answer:** ICMP can carry Destination Unreachable, Fragmentation Needed, or Packet Too Big messages. If the capture filter excludes ICMP, evidence of path errors may be lost.

**Question 5:** Which filter displays TCP SYN without ACK in Wireshark?

**Answer:** `tcp.flags.syn == 1 && tcp.flags.ack == 0`.

**Question 6:** Why can an overly narrow capture filter hinder an investigation?

**Answer:** Non-matching packets are excluded from the captured data. When hypotheses change, display filters cannot recover packets that were never saved.

## Key Takeaways

BPF/libpcap capture filters decide which packets are collected; Wireshark display filters decide which packets are shown from existing data. Capture filters are useful when traffic volume and disk space must be limited upfront, but overly narrow filters permanently exclude evidence from the capture file. Display filters are well suited for testing multiple hypotheses and filtering by decoded fields, TCP flags, streams, and retransmissions. Choose the right interface, preserve both directions when needed, account for IPv4/IPv6 along with ICMP, VLANs, and tunnels, and correlate packets with logs and metrics. Document your filters, capture points, and data limitations before drawing conclusions.
