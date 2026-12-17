# UDP Send Succeeds but Receiver Sees No Data

An application calls `send()` or `sendto()` on a UDP socket and gets back the number of bytes sent, yet the destination application sees no datagram. This situation is not contradictory: a successful send call usually indicates only that the local operating system accepted the datagram for processing or handoff to the outbound path. UDP has no transport ACK, no retransmissions, and no guarantee that datagrams arrive, arrive in order, or are read by the application.

Finding the root cause requires tracing hop by hop: sending application, sender socket and routing, NIC and intermediate network, firewalls/NAT, receiver NIC and UDP stack, receive queue, and finally the `recvfrom()`/`recvmsg()` call and application parser. Captures at both sender and receiver isolate which hop dropped the packet; socket counters and application logs separate packets that reached the host from packets actually processed.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, chapter **Troubleshooting**. It focuses on the diagnostic workflow when UDP send succeeds yet the receiver sees no data—from checking addresses/ports and routes to MTU, firewalls, socket buffers, and application logic.

## Objectives

After this lesson, you will be able to:

- Explain accurately what a successful `send()`/`sendto()` confirms and does not confirm.
- Distinguish a datagram leaving the application, appearing on an interface, arriving at the receiving host, and being processed by the application.
- Verify destination IP, port, address family, bind address, and routing.
- Recognize common causes in firewalls, NAT, security groups, and network namespaces.
- Investigate large packets, PMTU, fragmentation, and ICMP Packet Too Big.
- Inspect UDP socket receive queues, buffer drops, and application bugs.
- Use `tcpdump`, Wireshark, `ss`, `netstat`, `iproute2`, and Windows tools to collect evidence.
- Design sender/receiver tests with request IDs and application-level acknowledgments when delivery confirmation is needed.

## 1. Send Success Does Not Mean the Destination Application Received It

UDP is a connectionless datagram protocol. A `sendto()` call typically hands one datagram and destination address to the local kernel. If the call returns success, it does not prove the datagram reached the destination machine.

Depending on timing and platform, a successful call may indicate:

- The socket is valid and parameters were accepted.
- The datagram does not exceed limits the API/kernel can process.
- The local kernel accepted the data into the send path.
- No immediate local error such as an invalid address or oversized message was detected at that moment.

It does not prove:

- The NIC transmitted the frame onto the wire.
- Routers or firewalls forwarded the packet.
- NAT had a valid mapping.
- The receiving host's NIC received the frame.
- The receiving UDP stack delivered the datagram to the intended socket.
- The receiving application called `recvfrom()`/`recvmsg()` and read the data.
- The parser or business logic accepted the payload.

UDP has no transport-layer ACK. If the application needs to know data arrived or was processed, it must define an application-layer reply with a request ID, timeout, retry, and duplicate-handling mechanism.

### Distinguishing Four Observation Milestones

| Milestone | Appropriate evidence | Valid conclusion |
|---|---|---|
| Sender API returns success | Return value of `send()`/`sendto()` | The local API accepted the reported byte count |
| Packet appears in sender capture | `tcpdump`/Wireshark on sender | The packet was present at that capture point |
| Packet appears in receiver capture | Capture on receiving host interface | The packet reached the receiving host's capture point |
| Receiver application logs request ID | Log/metric after recv and parse | The application received and processed up to the logged point |

Host captures may sit before or after certain offload steps and do not always match wire frames identically. For rigorous conclusions, record capture locations and corroborate across multiple sources of evidence.

## 2. Tracing the Path of a UDP Datagram

A UDP datagram traverses many components. A failure at any hop can prevent the receiver from seeing data.

~~~text
Sender application
      |
      v
sendto(payload, destination)
      |
      v
Local UDP/IP stack
      |
      +---- route, source address, policy routing
      |
      v
qdisc / driver / NIC
      |
      v
LAN, router, Internet, tunnel
      |
      +---- ACL / firewall / NAT / security group
      |
      v
Receiver NIC
      |
      v
Receiver IP/UDP stack
      |
      +---- checksum, reassembly, socket lookup
      |
      v
UDP receive queue
      |
      v
recvfrom() / recvmsg()
      |
      v
Application parser and business logic
~~~

A sound workflow does not assume the network dropped packets merely because the application sees nothing. First verify whether packets arrive at the receiving host's interface. If they do, examine sockets and the application.

### Choosing Capture Points to Isolate

- Sender capture: confirms whether packets appear at the outbound capture point.
- Receiver capture: confirms whether packets arrive at the inbound capture point.
- Firewall/router/TAP/SPAN capture: helps verify whether packets cross intermediate devices and where they drop.
- Receiver logs: confirm whether the application reads and processes datagrams.

If the sender capture sees packets yet the receiver capture does not, focus on routing, VLANs, ACLs, firewalls, NAT, tunnels, MTU, and transit links. If the receiver capture sees packets yet the application does not, focus on socket bind, namespaces, receive queues, buffers, and parsers.

## 3. Verifying Destination Address and Port on the Sender

A simple configuration mistake can send datagrams to a different endpoint than the one operators are watching.

Check these fields:

- Is the destination IP the right receiving host?
- Is the destination port the exact port the receiver bound?
- Is the application using IPv4 or IPv6?
- Does DNS resolve differently due to split-horizon, caching, or multiple records?
- Was an address confused among loopback, LAN, public, or container addresses?
- Was the port converted to network byte order properly in C code?
- For IPv6 link-local, is the scope ID/interface index right?

### IPv4 and IPv6

A server may bind only IPv4 while the sender transmits to IPv6, or vice versa. A dual-stack socket may accept IPv4-mapped traffic depending on settings and OS; do not assume every IPv6 socket accepts IPv4.

In sender logs, record:

- Address family.
- Resolved IP address.
- Destination port.
- Interface or source address if explicitly specified.
- Byte count and request ID.

Do not log only the raw hostname, since DNS can return multiple addresses and the selected address may vary.

### Checking the Destination in Code

Python example:

~~~python
import socket

host = "192.0.2.20"
port = 9000
payload = b"probe-001"

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sent = sock.sendto(payload, (host, port))
print("sent_bytes=", sent, "destination=", (host, port))
sock.close()
~~~

`192.0.2.20` belongs to a documentation range. Substitute an authorized test-environment endpoint.

If `sent_bytes` equals the payload length, Python reports the local kernel accepted the entire datagram. It does not confirm the receiver got it.

## 4. Checking Socket Bind on the Receiver

A UDP server must bind the right address and port. If bound to loopback, it only receives local traffic; packets sent from another machine to the LAN address will not be delivered to that socket.

Example:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    data, peer = sock.recvfrom(65535)
    print("received", len(data), "bytes from", peer, data[:80])
~~~

Common bind forms:

| Bind address | Typical scope |
|---|---|
| 127.0.0.1 | IPv4 loopback, local host only |
| 0.0.0.0 | IPv4 wildcard, matching local IPv4 addresses |
| Specific LAN address | Only that interface/address |
| ::1 | IPv6 loopback |
| :: | IPv6 wildcard; dual-stack depends on configuration |

### Checking Ports and Processes

On Linux:

~~~bash
sudo ss -lunp
sudo ss -lunp 'sport = :9000'
~~~

The first command lists UDP sockets; the second filters by local source port using `ss` syntax. Exact filter syntax can vary slightly across iproute2 versions.

Use `lsof` to map a port to a process:

~~~bash
sudo lsof -nP -iUDP:9000
~~~

On Windows:

~~~powershell
Get-NetUDPEndpoint -LocalPort 9000 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Then look up the PID:

~~~powershell
Get-Process -Id 1234
~~~

Replace the example port and PID with live values. Verify the exact process, address family, and bind address before concluding the receiver is ready.

## 5. Checking Route and Source Address on the Sender

The kernel selects the route and source address for datagrams. A machine with multiple NICs, VPNs, VLANs, or policy routing may emit packets through an unexpected interface.

On Linux, view the route selected toward the destination:

~~~bash
ip route get 198.51.100.20
~~~

Output typically shows the chosen route, interface, gateway, and source address. If the application binds a specific source address or sets an interface socket option, behavior may differ from the default route lookup.

Inspect routing tables:

~~~bash
ip route
ip -6 route
~~~

Inspect neighbor/ARP or IPv6 Neighbor Discovery:

~~~bash
ip neigh show
ip -6 neigh show
~~~

If the next hop sits on an Ethernet segment yet fails MAC resolution, packets may not be sent as expected. Watch for neighbor states like `INCOMPLETE` or `FAILED` and check ARP/ICMPv6 Neighbor Solicitation.

### Multiple Interfaces and VPNs

Common causes:

- Default route points through a VPN.
- Route to the receiver subnet goes via a different gateway.
- Source IP is not in the subnet the receiver expects.
- Policy routing picks another table by source or mark.
- Containers have their own routes.
- Traffic exits via Wi-Fi instead of Ethernet.

Capturing across all candidate interfaces helps trace the actual egress path. On Linux, `tcpdump` supports the `any` interface on many systems:

~~~bash
sudo tcpdump -ni any 'udp and host 198.51.100.20 and port 9000'
~~~

Link-layer metadata differs when capturing on `any`. If you need exact Ethernet headers, capture on the specific physical interface.

## 6. Firewalls, ACLs, Security Groups, and NAT

UDP packets can be dropped without the sender receiving an immediate error. Many firewalls apply a silent drop policy to disallowed traffic.

Check layer by layer:

- Does the sender's host firewall block egress UDP?
- Does the receiver's firewall permit inbound UDP on the exact port?
- Do network ACLs or security groups allow UDP protocol and destination port?
- Do routers have ACLs, policy routes, or anti-spoofing rules?
- Does NAT have an accurate mapping for UDP traffic?
- Did the container runtime publish the UDP port, or only the TCP port?
- Does a VPN or tunnel have a separate policy for UDP?

### NAT and Port Mapping

UDP does not create transport connections like TCP, yet NAT still builds address/port mappings with timeouts. Mappings can expire without matching traffic. For inbound traffic from the Internet, configure port forwarding or appropriate mappings if required by the design.

A container may listen on UDP port 9000 inside without the host publishing that UDP port. Publishing TCP 9000 does not automatically publish UDP 9000; the protocol must be specified explicitly.

### Checking Firewall Counters

With administrative access, inspect firewall/host rules and counters. Avoid adding an allow-any rule as a first test. Create a narrowly scoped rule by source, destination, protocol, and port, test it, and document the final policy.

If packets appear on the receiver interface yet the socket receives nothing, the host firewall or UDP socket lookup can still be responsible. An interface capture does not prove packets cleared every firewall hook inside the kernel.

## 7. MTU, PMTU, and Fragmentation

Small datagrams may pass normally while large datagrams vanish. This signals a need to check MTU and Path MTU Discovery (PMTUD).

UDP does not segment messages into small chunks like a TCP stream. IP can fragment datagrams according to IP version rules, though fragmentation increases the risk of losing the entire datagram if a single fragment drops.

### IPv4

IPv4 can fragment packets if DF (Don't Fragment) is unset and the path requires fragmentation. If DF is set, a router may send ICMP Fragmentation Needed when a packet exceeds MTU. If ICMP is blocked, PMTUD can hit a black hole: the sender keeps emitting oversized packets without learning to shrink them.

### IPv6

IPv6 routers do not fragment packets in transit. If a packet exceeds the next hop's MTU, the router sends ICMPv6 Packet Too Big. The source can shrink the size or perform fragmentation per IPv6 rules if appropriate.

### Signs Pointing to MTU/Fragmentation

- Small datagrams arrive, large datagrams disappear.
- Packet captures show IPv4 fragments or IPv6 Fragment headers.
- ICMP Fragmentation Needed or ICMPv6 Packet Too Big appears.
- Only paths traversing a VPN/tunnel fail because encapsulation lowers effective MTU.
- The application sends large responses while small requests work.

### Reducing Risk

- Prefer datagrams smaller than PMTU.
- Do not assume a 1500-byte Ethernet MTU is the end-to-end PMTU.
- Permit essential ICMP so PMTUD works.
- Use PLPMTUD or transport/application MTU probing when supported by the protocol.
- Split large payloads at the application layer into chunks with sequence/message IDs if large data is mandatory.
- If fragmenting at the application layer, cap fragment counts, reassembly timeouts, and total memory; validate messages before large allocations.

Do not hardcode a single payload threshold for every network. VPNs, overlays, PPPoE, cellular networks, and tunnels can all reduce MTU.

## 8. Checksums and Receive-Path Errors

UDP checksums detect certain data corruption errors. They do not authenticate the sender. With IPv4, a UDP checksum of 0 can indicate the sender omitted the checksum; with IPv6, UDP checksums are normally mandatory aside from narrow standardized exceptions.

If a checksum is invalid, the UDP stack may discard the datagram. The application usually receives no direct per-packet error notification.

Items to verify:

- Was the capture truncated?
- Was the capture taken before TX checksum offload completed?
- Does the receiver report checksum errors or packet drops?
- Does a NAT/ALG or tunnel modify headers/payload?
- Do driver/NIC counters report errors?

Bad-checksum warnings on an outbound capture at the sender can be an artifact of TX checksum offload. To confirm packets are actually corrupted on the wire, compare with a capture at the receiver or TAP/SPAN.

## 9. Full Receive Queue or Application Reading Too Slowly

Packets can reach the host yet get dropped before the application reads them. UDP has no transport-layer flow control to ask the sender to slow down based on the application's receive queue.

Causes:

- Application does not call `recvfrom()` fast enough.
- Receive buffer is too small for bursts.
- Workers process payloads slowly.
- CPU is saturated.
- Socket receive queue fills up.
- Kernel drops datagrams before delivering to user space.
- Multiple sockets/processes contend for CPU or queues.

### Checking Sockets and Memory

On Linux:

~~~bash
sudo ss -u -a -n -m
~~~

Depending on the `ss` version, memory details can display receive queue depth and buffer limits. Locate the socket matching the local address/port and watch queues while traffic runs.

View UDP statistics:

~~~bash
netstat -su
~~~

Or:

~~~bash
nstat -az
~~~

Look for UDP counters such as `InDatagrams`, `NoPorts`, `InErrors`, and `RcvbufErrors`. Counter names may vary by kernel. Rising `RcvbufErrors` strongly suggests the receive buffer/queue cannot keep up with traffic; rising `NoPorts` indicates datagrams reached the host with no matching socket.

Inspect NIC counters:

~~~bash
sudo ethtool -S eth0
~~~

Counter names depend on the driver. Inspect interface drops, RX missed/errors, and queue counters if provided.

### Enlarging Buffers Does Not Always Fix the Root Cause

You can raise `SO_RCVBUF` or system receive buffer limits, though larger buffers only absorb bursts longer. If the application continually processes slower than the arrival rate, queues will fill again and latency will rise.

Sustainable measures:

- Read the socket faster or optimize parsing.
- Use a bounded worker pool and bounded internal queues.
- Reduce message frequency or size at the sender.
- Batch processing where appropriate.
- Add intentional load shedding.
- Use sequence numbers to measure loss.
- Apply congestion control or feedback at the application layer if sending over wide networks.

## 10. Socket Bound Correctly Yet Application Still Sees No Data

If the receiver capture sees UDP packets, check socket lookup and the application next.

### Bind Address Mismatch

The socket may be bound to a specific address different from the destination address of incoming packets. For instance, the service bound `127.0.0.1` while packets arrive on the LAN address. Check local addresses in `ss`/`lsof` and bind configuration.

### Wrong Port or Address Family

The application might listen on port 9001 instead of 9000, or listen on IPv6 while the sender transmits IPv4. Verify using socket tables and startup bind logs.

### Network Namespace / Container

A socket inside a container lives in its own network namespace. A host interface capture sees the packets, yet packets are not routed into the namespace or the port is not published properly. Verify host/container mappings and explicitly check UDP protocol.

### Multiple Sockets Binding the Same Port

`SO_REUSEADDR` and `SO_REUSEPORT` have OS-dependent semantics. Multiple processes may bind the same port under certain conditions; datagrams may be distributed per kernel rules rather than broadcast to every process. If the receiver runs multiple instances, check socket options and distribution behavior.

### Receive Buffer Too Small

With UDP, each datagram is one message. If the buffer passed to `recvfrom()` is smaller than the datagram, excess bytes may be truncated and discarded; specific APIs may indicate truncation via `recvmsg()`/`MSG_TRUNC`. Do not treat a truncated payload as a complete valid message.

### Parser or Validation Rejects the Payload

The application may read the datagram without logging or processing it because:

- Unsupported version.
- Invalid length field.
- Duplicate or expired message ID.
- Failed MAC/AEAD authentication.
- Invalid schema or encoding.
- Request targeted the wrong tenant/session.
- Rate limit or authorization rejected it.
- Payload was received, yet the handler threw an exception.

Add per-stage metrics: `datagrams_received`, `bytes_received`, `parse_errors`, `auth_failures`, `duplicates`, `rate_limited`, and `messages_processed`. Avoid logging sensitive payloads for diagnostics.

## 11. Capturing with tcpdump and Wireshark

Capturing at both sender and receiver directly reveals whether packets vanish before or after the receiving interface.

### Capture on the Sender

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -vv -w sender-udp.pcap 'udp and host 198.51.100.20 and port 9000'
~~~

### Capture on the Receiver

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -vv -w receiver-udp.pcap 'udp and host 192.0.2.10 and port 9000'
~~~

Substitute your actual addresses, port, and interface. If you do not yet know which interface packets use, start with `any` on Linux:

~~~bash
sudo tcpdump -ni any -s 0 'udp and port 9000'
~~~

### Quick Live Inspection Without Writing a File

~~~bash
sudo tcpdump -ni eth0 -nn -vv 'udp and port 9000'
~~~

Fields to compare:

- Timestamp.
- Source/destination IP.
- Source/destination port.
- UDP length.
- IP total length.
- Fragment flags/offset.
- Checksum status when verifiable by the analyzer.
- Packet count and cadence.
- Matching ICMP errors.

### Wireshark Display Filters

All UDP:

~~~text
udp
~~~

UDP port 9000:

~~~text
udp.port == 9000
~~~

Packets to a specific address:

~~~text
ip.dst == 198.51.100.20 && udp.dstport == 9000
~~~

IPv6 UDP port 9000:

~~~text
ipv6 && udp.port == 9000
~~~

Path-related ICMP/ICMPv6:

~~~text
icmp || icmpv6
~~~

Fragments:

~~~text
ip.flags.mf == 1 || ip.frag_offset > 0 || ipv6.fraghdr
~~~

Exact field names vary by Wireshark version and dissector. Use filter-bar autocomplete to confirm field names in your running version.

### What Do Two-Ended Captures Tell Us?

| Sender capture | Receiver capture | Initial interpretation |
|---|---|---|
| No packet seen | No packet seen | Check application, socket, filter/interface, or whether sender called the right API |
| Packet seen | No packet seen | Investigate route, NIC, firewall, NAT, VLAN, tunnel, MTU, and transit path |
| Packet seen | Packet seen | Check socket bind, firewall hooks, queues, buffers, and application |
| Packet seen with unexpected IP/port | Seen or not seen | Check DNS, address family, NAT, port mapping, and sender configuration |

Sender captures may happen before TX offload; receiver captures may be affected by RX offload or capture hooks. For decisive evidence, add TAP/SPAN or network-device counters.

## 12. Minimal Reproducer Test with Python

A minimal test removes complex parsers and business logic. Run the receiver first, then the sender on the same host over loopback; once working, repeat with LAN addresses and across each network hop.

### Receiver

~~~python
import socket

HOST = "0.0.0.0"
PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
print(f"listening on {HOST}:{PORT}")

while True:
    data, peer = sock.recvfrom(65535)
    print(f"received {len(data)} bytes from {peer}: {data!r}")
~~~

### Sender

~~~python
import socket
import time
import uuid

HOST = "192.0.2.20"
PORT = 9000

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
for sequence in range(5):
    request_id = uuid.uuid4().hex[:12]
    payload = f"probe={request_id};seq={sequence}".encode()
    sent = sock.sendto(payload, (HOST, PORT))
    print(f"accepted locally: {sent} bytes, id={request_id}")
    time.sleep(1)

sock.close()
~~~

`192.0.2.20` is only a documentation example. When testing from another machine, the receiver must bind an appropriate address and firewalls must allow UDP port 9000.

### Interpreting Results

- If loopback fails, check code, socket bind, port, and parser first.
- If loopback works yet LAN fails, check bind address, host firewall, and routes.
- If the sender capture has packets yet the receiver capture does not, check the network path and intermediate devices.
- If the receiver capture has packets yet the script prints nothing, check socket ownership, namespaces, queues, buffers, and which process is actually running.
- If the script prints datagrams yet the main application ignores them, focus on parsing, authentication, schema, and business logic.

Do not run this test against systems you do not control. Use short payloads, low rates, and authorized test ports.

## 13. Application-Level Acknowledgment and Retry

If the sender must know the receiver got or processed a message, define an ACK at the application layer. UDP itself provides no ACK.

A simple request/ack protocol might include:

- Unique Message ID.
- Sequence number or nonce.
- Timestamp/expiry.
- Payload or payload reference.
- Authentication tag if protection against spoofing/tampering is needed.
- ACK containing Message ID and a defined processing status.

~~~text
Sender                         Receiver
  |                                |
  |---- DATA id=abc123 ----------->|
  |                                |
  |                 validate, parse, process
  |                                |
  |<--- ACK id=abc123 -------------|
  |                                |
  | mark request acknowledged      |
~~~

Distinguish ACKs for "received into socket," "parsed validly," "persisted durably," or "business processing complete." An ambiguous ACK definition causes the sender to misjudge the guarantee level.

### Controlled Retries

- Set timeouts based on latency and service requirements.
- Use exponential backoff and jitter.
- Cap retry attempts and total deadline.
- Use Message ID/idempotency keys so the receiver detects duplicates.
- Persist outcome state if operations have side effects.
- Cap the number of in-flight requests awaiting ACK.
- Do not retry expired data or stale data superseded by newer updates.

If the receiver processed a message yet the ACK was lost, the sender may resend. The receiver must handle duplicates by design; otherwise an operation could run multiple times.

### Congestion Control

UDP applications sending unicast over wide networks must adapt rate to network conditions. Rate limits only cap work per policy; congestion control reacts to loss, RTT, or feedback to avoid causing congestion. Do not blast continuously at a fixed high rate merely because `sendto()` still returns success.

## 14. Windows: Checking Sockets and Capturing

On Windows, inspect UDP endpoints:

~~~powershell
Get-NetUDPEndpoint -LocalPort 9000 |
  Format-Table LocalAddress, LocalPort, OwningProcess
~~~

Look up the process:

~~~powershell
Get-Process -Id 1234
~~~

Check routes:

~~~powershell
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Check neighbors:

~~~powershell
Get-NetNeighbor
~~~

View adapter statistics:

~~~powershell
Get-NetAdapterStatistics
~~~

Wireshark/Npcap can capture on the right interface. Windows Packet Monitor (`pktmon`) and `netsh trace` also support packet/trace collection; syntax and export capabilities vary by Windows version. Check built-in help before running, and capture briefly with narrow port/protocol filters.

Inspect Windows Defender Firewall inbound/outbound rules, network profiles, and rules matching the specific UDP port. Do not disable the entire firewall as a default diagnostic step; test narrow rules in authorized environments and restore configurations afterward.

## 15. Diagnostic Decision Tree

~~~text
sendto() returns success
          |
          v
Does sender capture see the UDP packet?
       /              \
     No                Yes
      |                 |
Check app, socket,   Does receiver capture see it?
API, local route           /          \
                         No           Yes
                           |             |
                Check route, NIC,    Is receiver socket
                firewall, NAT, MTU,  bound properly?
                VLAN, tunnel                 /     \
                                            No     Yes
                                              |     |
                                      Fix bind/    Do queue & app
                                      namespace    receive it?
                                                     /       \
                                                   No        Yes
                                                     |         |
                                           Check drops,    Parser,
                                           buffers, FW,    auth, schema,
                                           socket lookup   business logic
~~~

This decision tree is an isolation order, not a substitute for evidence. Packets can drop at multiple layers; preserve timestamps and request IDs to align logs with captures.

## 16. Symptom and Inspection Table

| Symptom | Possible cause | Evidence to look for |
|---|---|---|
| No packet in sender capture | App did not call right API, wrong interface/filter, local error | App logs, syscall return, route |
| Sender sees it, receiver does not | Firewall, route, NAT, VLAN, MTU, tunnel | Two-ended captures, ACL counters, ICMP |
| Only large packets lost | PMTU black hole, fragmentation, receive truncation | UDP length, fragments, ICMP Packet Too Big |
| Receiver capture sees it, socket does not | Wrong bind, namespace, firewall hook, no-port | `ss`/`lsof`, `NoPorts`, firewall counters |
| UDP receive errors climb | Buffer/queue full or IP/UDP errors | `RcvbufErrors`, `InErrors`, NIC counters |
| Socket receives it, app ignores | Parser, auth, version, rate limit | Application metrics and structured logs |
| Fails only after idle period | NAT mapping timeout, firewall idle policy | Timeout configs, packet timeline |
| Fails only over VPN/container | MTU, route, namespace, published port | Route, interface captures, mappings |
| Sender reports full bytes sent, no ACK | UDP has no transport ACK; app ACK lost/unsupported | Receiver capture and app ACK logs |

## 17. Common Misconceptions

- **"`sendto()` returning bytes means the receiver received it."** False. It only confirms the local API accepted the datagram.
- **"UDP has automatic ACKs and retransmissions."** False. If confirmation or retries are required, the application must implement them.
- **"No error on the sender means no firewall is blocking."** False. Firewalls commonly drop silently without giving the sender an immediate error.
- **"Receiver capture seeing the packet means the application read it."** False. Packets can drop after the capture hook, miss socket lookup, overflow queues, or be rejected by the parser.
- **"A UDP socket must be in LISTEN state."** False. UDP sockets bind a port and have no TCP LISTEN state.
- **"Binding 127.0.0.1 accepts packets from other machines."** False. Loopback is strictly for the local host.
- **"MTU 1500 means every 1472-byte UDP payload gets through."** False. Tunnels and overhead shrink PMTU; IPv6 and extension headers also alter limits.
- **"A valid UDP checksum proves the sender is trustworthy."** False. Checksums are not authentication.
- **"Increasing `SO_RCVBUF` solves all packet loss."** False. Larger buffers only absorb bursts; a slow application can still fill the queue.
- **"UDP `connect()` performs a handshake."** False. `connect()` on UDP sets a default peer and creates no transport handshake.
- **"Only a sender capture is needed."** False. Knowing whether packets reach the destination host requires a receiver capture or intermediate capture.
- **"Retry immediately whenever no ACK arrives."** False. Tight synchronous retries can create bursts and duplicates; use backoff, jitter, deadlines, and idempotency.

## 18. Self-Check

**Question 1:** What does a successful `sendto()` return value confirm?

**Answer:** That the local socket API accepted the reported byte count for outbound processing. It does not confirm the packet reached the NIC, target host, receiving socket, or application.

**Question 2:** Sender capture has packets, yet receiver capture does not. Which layers should be investigated?

**Answer:** Routes, source/interface selection, NIC, VLAN, routers, firewalls/ACLs, NAT, tunnels, MTU, and the network path between both points.

**Question 3:** Receiver capture sees packets, yet the application fails to read them. What causes must be checked?

**Answer:** Bind address/port/family, network namespace, host firewall, socket lookup, receive queue/buffers, datagram truncation, and application parser/authentication.

**Question 4:** Why can large datagrams disappear while small datagrams arrive?

**Answer:** Low PMTU, fragmentation, blocked ICMP, tunnel overhead, or small receive buffers can cause large datagrams to drop or truncate.

**Question 5:** How does the sender know the receiver processed a message?

**Answer:** Define an application-level ACK with a clear Message ID and status. The ACK must be sent after the processing milestone committed by the protocol, not inferred from `sendto()`.

**Question 6:** Why do UDP retries require idempotency?

**Answer:** An ACK can be lost even though the receiver already processed the message. Sender retries can create duplicates; Message IDs/idempotency prevent executing side effects multiple times.

## Key Takeaways

A successful UDP send only indicates the local API accepted the datagram; UDP does not guarantee delivery and lacks transport-layer ACKs/retransmissions. Capture at both sender and receiver to determine whether packets disappear before or after the destination interface. If the receiver does not see packets, check address/port, routing, NIC, firewalls, NAT, VLANs, tunnels, PMTU, and fragmentation. If the receiver capture sees packets, check bind address/family, network namespaces, socket queues, buffers, truncation, and parsers. Use `ss`/`lsof`, UDP counters, `tcpdump`/Wireshark, and logs with request IDs to assemble evidence. When confirmation of delivery or processing is needed, define application-level ACKs, retries with backoff/jitter, and idempotency; never infer delivery from `sendto()` return values.
