# tcpdump: Capturing by Host, Port, TCP, and UDP

When diagnosing network issues, you need to know which packets actually traverse the machine, which interface sees them, what the source/destination addresses are, and which protocol they belong to. tcpdump is a widely used command-line tool for capturing and inspecting packets using filters. It narrows traffic by host, port, TCP, UDP, subnet, or direction, and saves data to a pcap file for further analysis in Wireshark.

A good packet capture command answers three questions: **where to capture**, **what traffic to capture**, and **how to save the results**. Capturing too broadly can generate huge files and make reading difficult; filtering too narrowly can drop critical packets such as DNS, ICMP, or handshakes. Therefore, define a hypothesis first, choose the right interface, capture for a bounded period, and record the test conditions.

Within the NETWORK_PROTOCOL_TCP_UDP module, this lesson focuses on using tcpdump to observe TCP and UDP. After this lesson, you will be able to list interfaces, select traffic by host/port/protocol, combine Berkeley Packet Filter (BPF) expressions, save and read pcap files, recognize host-capture limitations, and build an evidence-collection workflow when connections are slow, dropping packets, or unresponsive.

## 1. Where Does tcpdump Operate in the Network Stack?

tcpdump uses a packet capture library (typically libpcap on Unix-like systems) to receive copies of packets from an interface or capture hook provided by the operating system. It can display headers and partial payloads, or write packets to a file for later analysis.

~~~text
Application
   |
   v
Socket / TCP / UDP
   |
   v
OS IP stack
   |
   v
Network interface / capture hook
   |
   +------> tcpdump + BPF filter ------> terminal
   |                         |
   |                         +--------> .pcap file
   |
   v
Physical or virtual network
~~~

The capture point determines what tcpdump can see. Capturing on a physical interface typically shows traffic sent/received by the host over that interface. Capturing on a VPN interface can show inner tunnel packets before or after decapsulation. Capturing on loopback shows only local loopback traffic.

tcpdump does not automatically decode every application protocol. It reveals headers, direction, timing, sizes, and readable data if unencrypted. With TLS or VPNs, payloads may be unreadable; however, addresses, ports, sizes, TCP flags, timestamps, and certain metadata remain valuable.

## 2. Selecting the Interface to Capture

Before filtering by host or port, identify which interface the packets traverse. If you choose the wrong interface, the command may run normally while collecting none of the traffic under investigation.

On Linux:

~~~bash
# List interfaces libpcap can capture on
sudo tcpdump -D

# Inspect interfaces, addresses, and state
ip address show

# Check the route to the destination to see the selected interface
ip route get 203.0.113.20
~~~

On macOS, `tcpdump -D` and `ifconfig` can be used to inspect interfaces. On Windows, tcpdump is usually not built in; Wireshark/dumpcap with Npcap or pktmon can be used to capture packets. Syntax and interface names depend on the platform.

Common interfaces on Linux:

| Interface | Common meaning |
|---|---|
| eth0, ens5, enp… | Ethernet or physical network interface |
| wlan0, wlp… | Wi-Fi |
| lo | Loopback, host-local traffic |
| wg0 | WireGuard tunnel interface if named this way |
| tun0, tap0 | Various VPNs or tunnels |
| docker0, br-… | Container network bridge |
| any | Pseudo-interface capturing across multiple Linux interfaces |

Examples:

~~~bash
# Capture on a specific Ethernet interface
sudo tcpdump -i eth0

# Capture on loopback
sudo tcpdump -i lo

# Capture across interfaces aggregated by Linux any
sudo tcpdump -i any
~~~

The `any` option is handy when the interface is unclear, though it can produce duplicate records or display link-layer headers differently compared to capturing on a specific interface. When you need accurate ingress/egress direction or VLAN/Ethernet headers, prefer a specific interface.

## 3. Basic Command Structure

A tcpdump command typically takes the form:

~~~bash
sudo tcpdump [options] [filter expression]
~~~

Example capturing TCP and UDP on interface eth0:

~~~bash
sudo tcpdump -i eth0 'tcp or udp'
~~~

The filter expression is a BPF expression used to select packets. It is usually wrapped in single quotes so the shell does not interpret filter characters or keywords.

If no filter is specified, tcpdump may capture every packet the interface delivers. That is useful briefly during initial exploration, but you should avoid unbounded captures on high-traffic machines.

## 4. Filtering by Host

The `host` keyword filters packets whose source or destination address matches the specified host:

~~~bash
# Packets to or from a host
sudo tcpdump -i eth0 'host 203.0.113.20'

# Only packets with this host as source
sudo tcpdump -i eth0 'src host 203.0.113.20'

# Only packets with this host as destination
sudo tcpdump -i eth0 'dst host 203.0.113.20'
~~~

You can filter by IPv4 or IPv6 addresses:

~~~bash
sudo tcpdump -i eth0 'host 2001:db8::20'
~~~

When investigating a connection between two hosts, use the `and` operator:

~~~bash
sudo tcpdump -i eth0 'host 192.0.2.10 and host 192.0.2.20'
~~~

The expression above keeps only packets whose source and destination are those two hosts. To see traffic involving either host, use `or`:

~~~bash
sudo tcpdump -i eth0 'host 192.0.2.10 or host 192.0.2.20'
~~~

## 5. Filtering by Port and Port Range

The `port` keyword applies to transport-layer ports readable by BPF:

~~~bash
# TCP or UDP with source/destination port 443
sudo tcpdump -i eth0 'port 443'

# Only TCP port 443
sudo tcpdump -i eth0 'tcp port 443'

# Only UDP port 53 (standard DNS)
sudo tcpdump -i eth0 'udp port 53'

# Source port 53000
sudo tcpdump -i eth0 'src port 53000'

# Destination port 53
sudo tcpdump -i eth0 'dst port 53'
~~~

To filter a port range:

~~~bash
sudo tcpdump -i eth0 'tcp portrange 8000-8100'
~~~

Note: ports are meaningful only when a packet contains the corresponding transport header. For IP fragments that lack a transport header, port-based filters may miss trailing fragments after the first fragment. When investigating fragmentation, capture more broadly by host/protocol or filter IP fragments.

## 6. Filtering by TCP and UDP

The `tcp` and `udp` keywords select packets by transport protocol:

~~~bash
# TCP only
sudo tcpdump -i eth0 'tcp'

# UDP only
sudo tcpdump -i eth0 'udp'

# Both TCP and UDP
sudo tcpdump -i eth0 'tcp or udp'

# TCP excluding port 22
sudo tcpdump -i eth0 'tcp and not port 22'
~~~

You can combine protocol, host, and port:

~~~bash
# TCP to/from a web server
sudo tcpdump -i eth0 'tcp and host 203.0.113.20 and port 443'

# UDP DNS to or from a resolver
sudo tcpdump -i eth0 'udp and host 192.0.2.53 and port 53'

# TCP between two machines, any port
sudo tcpdump -i eth0 'tcp and host 192.0.2.10 and host 192.0.2.20'
~~~

When you also need ICMP to inspect PMTU or unreachable errors, do not filter solely for TCP/UDP:

~~~bash
sudo tcpdump -i eth0 '(tcp or udp or icmp or icmp6)'
~~~

## 7. BPF Syntax and Combining Conditions

tcpdump uses BPF (Berkeley Packet Filter) expressions. Common keywords:

| Keyword | Role |
|---|---|
| host, src host, dst host | Filter IP addresses |
| net, src net, dst net | Filter subnets |
| port, src port, dst port | Filter ports |
| portrange | Filter port ranges |
| tcp, udp, icmp, icmp6 | Filter protocols |
| and, or, not | Combine or negate conditions |
| greater, less | Filter by packet length |
| vlan | Filter VLAN packets and adjust subsequent offset interpretation |

Subnet filter example:

~~~bash
sudo tcpdump -i eth0 'net 192.0.2.0/24 and tcp'
~~~

Example capturing only packets larger than 1200 bytes:

~~~bash
sudo tcpdump -i eth0 'greater 1200'
~~~

Precedence and grouping can make filters easy to misread. Use parentheses to make intent explicit:

~~~bash
# Host A or host B, but only TCP port 443
sudo tcpdump -i eth0 'tcp and port 443 and (host 192.0.2.10 or host 192.0.2.20)'
~~~

The shell also has its own rules for parentheses and keywords. Wrapping the entire filter in single quotes passes the expression intact to tcpdump.

## 8. Filtering Common TCP Flags

The TCP header includes flags such as SYN, ACK, FIN, RST, PSH, and URG. BPF expressions can inspect the flags field to narrow down packets:

~~~bash
# TCP SYN (including SYN-ACK)
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-syn != 0'

# SYN without ACK: typically initial connection-opening SYN
sudo tcpdump -i eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'

# TCP RST
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-rst != 0'

# TCP FIN
sudo tcpdump -i eth0 'tcp[tcpflags] & tcp-fin != 0'
~~~

These offset-based TCP filters work for standard TCP headers that BPF can parse. IPv4 options, IPv6 extension headers, fragmentation, or special encapsulations can affect reading fields at expected offsets. If a flag filter captures no packets, capture more broadly by host and TCP and re-examine.

Common scenarios:

- Only outgoing SYN visible, no SYN-ACK returning: check routing, firewall, server listener, and the return path.
- SYN followed by RST: the destination or a middlebox actively refused/reset the connection.
- Handshake completes followed by retransmissions: investigate loss, congestion, MTU, or the endpoints.
- FIN observed: one side is performing an orderly close.

Do not infer root cause from a single flag alone. Follow both directions along with sequence and acknowledgment numbers in the same flow.

## 9. Useful Display Options

| Option | Meaning |
|---|---|
| -i interface | Select interface |
| -D | List capture interfaces |
| -n | Do not resolve IP addresses to hostnames |
| -nn | Do not resolve either hostnames or port/service names |
| -v, -vv, -vvv | Increase verbosity |
| -c N | Stop after N packets |
| -s N | Set snapshot length, maximum bytes kept per packet |
| -s 0 | Request keeping the full packet as supported by the version |
| -w file.pcap | Write packets to a file |
| -r file.pcap | Read packets from a saved file |
| -t | Omit timestamps in output |
| -tttt | Display human-readable timestamps with date and time |
| -q | Shorter output |

Example of a bounded capture:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -vv -c 200 'host 203.0.113.20 and (tcp or udp)'
~~~

The `-nn` option is particularly helpful during diagnostics because it avoids DNS/service lookups that slow output or generate additional name-resolution traffic. Ports appear numerically, preventing service-name confusion.

## 10. Saving and Reading pcap Files

Live terminal analysis is not always ideal. When you need to review later, share with colleagues, or open in Wireshark, write a pcap file:

~~~bash
# Capture TCP/UDP between two hosts, saving full packets
sudo tcpdump -i eth0 -nn -s 0 -w network-test.pcap 'host 192.0.2.10 and host 192.0.2.20 and (tcp or udp)'

# Read a saved file without live capturing
tcpdump -nn -tttt -r network-test.pcap

# Read and display only DNS over UDP
tcpdump -nn -r network-test.pcap 'udp port 53'
~~~

Pcap files can contain sensitive payloads, tokens, cookies, internal addresses, or personal data. Capture only the necessary scope, store in a location with appropriate access controls, and share according to organizational policy. Do not distribute broad capture files outside authorized personnel.

### Snapshot Length

If the snapshot length is too short, tcpdump saves only the beginning of each packet. This reduces file size, but can truncate payloads needed for analysis. With `-s 0`, tcpdump requests capturing full packets; files can become larger and contain more sensitive data.

To inspect headers and the start of payloads, a modest snapshot length may suffice. For application analysis or stream reassembly, full packet capture is usually needed, keeping in mind that the capture point may still not see exact wire contents due to offloads or filters.

## 11. Limiting Size and Rotating Files

On high-traffic machines, captures can grow very quickly. Use a ring buffer to limit storage usage and retain the most recent files:

~~~bash
# Each file up to ~100 MB, retain up to 5 files
sudo tcpdump -i eth0 -nn -s 0 -C 100 -W 5 -w /var/tmp/net-%02d.pcap 'tcp or udp'
~~~

Meaning:

- `-C 100` switches to a new file when the current file reaches roughly 100 MB.
- `-W 5` limits the number of files in the rotation; older files can be overwritten once the ring is full.
- `-w` specifies the base filename for the capture.

Some versions support time-based rotation with `-G`. Check the man page of your tcpdump version before combining rotation flags, as naming rules and interactions among `-C`, `-G`, and `-W` can vary.

If you need a short capture, `-c` can stop automatically after a set packet count. When stopping a capture manually, Ctrl+C usually makes tcpdump print counts of packets captured, received by filter, and dropped by kernel when provided by the platform.

## 12. Capturing by Direction (in/out)

On some platforms/libpcap versions, the `-Q` option can filter packet direction:

~~~bash
# Only packets entering the interface
sudo tcpdump -i eth0 -Q in 'tcp port 443'

# Only packets leaving the interface
sudo tcpdump -i eth0 -Q out 'tcp port 443'
~~~

Support for `-Q` and `in`/`out`/`inout` depends on the OS, driver, and libpcap. If unsupported, capture both directions and classify using source/destination fields.

Distinguish packet direction from source/destination port. A packet with source port 443 may be a server response; a packet with destination port 443 is typically a request to the server. However, port 443 alone does not prove the traffic is HTTPS, as applications can use arbitrary ports.

## 13. Practical Example: Inspecting a TCP Handshake

Suppose client 192.0.2.10 connects to server 192.0.2.20 on port 443:

~~~bash
sudo tcpdump -i eth0 -nn -tttt 'host 192.0.2.10 and host 192.0.2.20 and tcp port 443'
~~~

A successful handshake typically looks like:

~~~text
Client                         Server
  |                               |
  |----------- SYN -------------->|
  |<-------- SYN, ACK -------------|
  |----------- ACK -------------->|
  |                               |
  |       TCP established         |
~~~

Reading the output:

- SYN: client initiates connection setup.
- SYN, ACK: server receives SYN and responds.
- ACK: client acknowledges SYN-ACK; handshake completes.
- RST: connection was reset or refused.
- SYN retransmission: client retries because an expected response was not received.

If you see only outgoing SYNs without a SYN-ACK, a client capture alone is not enough to conclude the server never received the SYN. Packets may have been lost in transit, dropped by a firewall, misrouted, or answered via a different path. Capturing at the server or firewall narrows down where the loss occurs.

## 14. Practical Example: Checking UDP DNS

To inspect UDP DNS queries to a resolver:

~~~bash
sudo tcpdump -i eth0 -nn -vv 'udp port 53'
~~~

You can narrow to a specific resolver:

~~~bash
sudo tcpdump -i eth0 -nn 'dst host 192.0.2.53 and udp dst port 53'
~~~

A typical UDP DNS query has a request from client to port 53 and a response from the resolver back to the client's ephemeral port. If you see requests without responses:

- Verify packets leave the right interface.
- Check routing and firewalls.
- Capture at the resolver to see whether requests arrive.
- Check whether the resolver responds over TCP, a different IP, or another interface.
- Check for truncated responses or large DNS responses triggering TCP fallback.

DNS can also use TCP port 53, so filtering only `udp port 53` misses part of DNS traffic. To capture both:

~~~bash
sudo tcpdump -i eth0 -nn 'port 53'
~~~

## 15. Practical Example: Capturing a Single UDP Service

Suppose a telemetry application uses UDP port 9000 between client 192.0.2.10 and server 192.0.2.20:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 'udp and host 192.0.2.10 and host 192.0.2.20 and port 9000'
~~~

To record a test session:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 500 -w telemetry.pcap 'udp and host 192.0.2.10 and host 192.0.2.20 and port 9000'
~~~

During analysis, compare the number of datagrams sent and received at both ends, UDP Length sizes, timestamps, and inter-packet spacing. UDP has no default ACK, so the absence of responses does not prove packet loss; the application may be designed not to reply.

## 16. Combining Captures with Wireshark

tcpdump is suited for quick captures on servers, Linux routers, or container hosts. Wireshark is convenient for viewing flows, decoding protocols, following TCP streams, and filtering interactively.

Common workflow:

1. Capture on the right interface and host/port with tcpdump.
2. Write a pcap file with an adequate snapshot length.
3. Open the file in Wireshark.
4. Use display filters to analyze handshakes, retransmissions, DNS, or UDP flows.
5. Compare captures at both ends if you need to locate packet loss.

BPF capture filters and Wireshark display filters are two different languages. Examples:

| Purpose | tcpdump capture filter | Wireshark display filter |
|---|---|---|
| TCP port 443 | tcp port 443 | tcp.port == 443 |
| UDP port 53 | udp port 53 | udp.port == 53 |
| Specific host | host 192.0.2.10 | ip.addr == 192.0.2.10 |
| TCP retransmission | No general BPF equivalent for this analysis | tcp.analysis.retransmission |

Capture filters decide which packets are saved. Display filters only show/hide packets in the analysis UI; they do not alter the captured pcap file.

## 17. Capturing in NAT, Container, and VPN Environments

A single host can have multiple observation points:

- Physical interface before packets leave the machine.
- Container bridge or veth interface.
- Tunnel interface before encapsulation.
- Physical interface carrying outer packets after encapsulation.
- Interface behind NAT or a firewall.

A packet can have different addresses or ports before and after NAT. Capturing on the inside of NAT shows private source addresses; capturing on the outside may show translated public addresses and ports. Always document the capture point when comparing two files.

With Docker/Kubernetes, capturing on the host bridge shows container traffic crossing the bridge, whereas capturing inside a network namespace shows only that namespace's view. Select the right namespace and interface before concluding a packet does not exist.

With VPNs, capture on the tunnel interface to view inner traffic and on the physical interface to view outer encrypted traffic. Encrypted payloads cannot be read as inner packets, though you can compare sizes, timing, and tunnel peer addresses.

## 18. Capture Drops and Capture Limitations

tcpdump can report packets dropped by kernel when the packet rate exceeds capture or buffer capacity. A capture file missing packets does not necessarily mean the network lost them; packets may have been dropped right at the collection point.

When capture drops occur:

- Narrow the filter by host/port/protocol.
- Shorten the capture duration and avoid capturing full payloads unless needed.
- Use a larger capture buffer if supported by the platform.
- Write directly to a file instead of printing many packets to the terminal.
- Capture on a specific interface rather than `any` if appropriate.
- Check CPU, disk I/O, and packet rate.
- Use a capture point closer to the source or dedicated hardware when high accuracy is required.

Additionally, NIC offloads can make host captures look different from packets on the wire:

- TSO/GSO can cause host captures to see a large TCP buffer before the NIC splits it into segments.
- GRO/LRO can coalesce multiple received segments into one large buffer.
- Checksum offload can cause tcpdump to report incomplete checksums on outbound packets because the NIC computes them afterward.

When seeing packets larger than MTU or bad checksums in a host capture, do not immediately assume the network transmitted invalid packets. Check offloads and, if needed, compare against a switch mirror port or receiver-side capture.

## 19. Network Troubleshooting Workflow with tcpdump

A practical workflow can follow this sequence:

1. **Define the hypothesis:** is the issue with the TCP handshake, TCP data, UDP request/response, or large packets?
2. **Choose capture points:** physical interface, loopback, tunnel, bridge, or both ends of the connection.
3. **List interfaces and routes:** use `tcpdump -D`, `ip address`, and `ip route get` on Linux.
4. **Filter narrowly by host/port:** add TCP/UDP and direction if supported.
5. **Bound the capture:** use `-c`, an appropriate `-s`, or a ring buffer.
6. **Save pcap:** use `-w` so it can be reviewed and shared securely.
7. **Read both directions:** compare requests/responses, SYN/SYN-ACK, sequences, ACKs, retransmissions, and timing.
8. **Capture at the other end:** determine whether packets left the source and arrived at the destination.
9. **Inspect middleboxes:** compare addresses/ports before and after NAT, tunnels, or firewalls.
10. **Conclude from evidence:** distinguish packets never sent, lost in transit, dropped at the capture point, or received without being processed by the application.

### Pre-Exit Capture Checklist

- Recorded the interface and filter used.
- Recorded start/end times and reproduction steps.
- Saved the pcap file and confirmed it is non-empty.
- Checked packet-drop statistics.
- Documented addresses, ports, protocols, and capture points.
- Noted whether offloads could affect display output.
- Secured the capture file because payloads may contain sensitive data.

## 20. Common Misconceptions

- **tcpdump does not automatically capture all traffic across all interfaces.** You must pick the right interface or use `any` when appropriate.
- **`host` filters both source and destination.** Use `src host` or `dst host` when you need a single address direction.
- **Port 443 does not prove traffic is HTTPS.** It is merely a port number in the transport header.
- **`udp port 53` does not capture all DNS.** DNS can also use TCP.
- **Capture filters differ from display filters.** BPF decides which packets are collected; Wireshark filters decide which packets are displayed.
- **Not seeing a packet in a capture does not prove it never reached the host.** The capture may be on the wrong interface or have dropped packets.
- **tcpdump on a host may see packets before/after offload.** Sizes and checksums can differ from packets on the wire.
- **A capture at one end is not enough to pinpoint all packet loss.** Compare both ends or multiple points along the path.
- **UDP has no default ACK.** Seeing no response only means no response was observed within the capture scope.
- **Pcap files can contain sensitive data.** Restrict scope, access permissions, and retention duration.

## Self-Check

1. Write an appropriate tcpdump filter to capture TCP port 443 between two specific hosts.
2. What is the difference between `host`, `src host`, and `dst host`?
3. Why might `udp port 53` miss part of DNS traffic?
4. How does the `-nn` option help during diagnostics?
5. What is the difference between a BPF capture filter and a Wireshark display filter?
6. If tcpdump reports packets dropped by kernel, does that prove the network lost packets?
7. Why might a host packet capture display TCP packets larger than MTU or invalid outbound checksums?
8. When diagnosing a VPN, why should you capture on both the tunnel interface and the physical interface?

**Suggested answers:** (1) Example: `tcpdump -i eth0 -nn 'tcp and port 443 and host 192.0.2.10 and host 192.0.2.20'`. (2) `host` matches source or destination; `src host` matches only source address; `dst host` matches only destination address. (3) DNS can fall back to TCP port 53, for example on large responses or truncation fallback. (4) It skips hostname and service-name resolution, keeping output fast and ports numeric. (5) BPF filters packets during capture; display filters only filter how existing packets are shown. (6) No; packets may be dropped in the kernel capture buffer independently of network packet loss. (7) TSO/GSO/GRO/LRO and checksum offload can cause host captures to see buffers before/after NIC processing. (8) The tunnel interface shows inner packets; the physical interface shows outer packets after encapsulation, helping correlate overhead, fragmentation, and ICMP PMTU.
