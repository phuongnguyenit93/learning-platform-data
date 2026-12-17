# Where MSS Is Advertised and Why It Is Not MTU

In the `NETWORK_PROTOCOL_TCP_UDP` module, we learn that TCP transmits a connection-oriented byte stream, whereas UDP sends independent datagrams. TCP uses handshakes, ACKs, and retransmissions to support reliable data transfer; at the same time, it uses flow control and congestion control to adapt to the capabilities of both endpoints and the network. When transmitting data, TCP must also choose the size of each segment to match the peer's receive capability and the path's limits. Two concepts frequently confused here are **MSS (Maximum Segment Size)** and **MTU (Maximum Transmission Unit)**.

MSS is advertised by a TCP endpoint in the option of a SYN packet to tell the other end the maximum amount of TCP data it is willing to receive in a single segment. MTU is the packet size limit at the IP layer on a link. MSS and MTU are related, but they measure two different parts of a packet.

## 1. What is MSS?

MSS is the maximum number of TCP data bytes carried in a single TCP segment. The MSS value **does not include** the TCP header or the IP header. It counts only the application data payload carried by TCP.

For example, if a TCP endpoint advertises an MSS of `1460`, it means the peer should limit the TCP data sent to it to at most 1460 bytes per segment. This is not a guarantee that every segment will contain exactly 1460 bytes of data. Actual segments may be smaller because the application writes less data, or due to the receive window, congestion window, remaining data, or path MTU limits.

MSS has a 16-bit value field and is encoded in a TCP option:

| Property | Value |
|---|---|
| Option name | Maximum Segment Size (MSS) |
| TCP option kind | `2` |
| Option length | `4` bytes |
| Content | Kind (1 byte), Length (1 byte), MSS (2 bytes) |
| When sent | In segments with the SYN flag set |

MSS is a limit for TCP data in a single segment in the direction toward the endpoint that advertised that value. It is neither the size of the entire IP packet nor the size of a single `send()` or `write()` call from the application.

## 2. Where is MSS advertised in the TCP handshake?

MSS resides in the **TCP Options of the TCP header**, typically appearing in the SYN and SYN-ACK packets when two endpoints establish a connection. The MSS option is sent only in segments with the SYN flag set. Each endpoint advertises its own MSS; the two values can differ.

Suppose client A connects to server B:

```text
Client A                                          Server B
    |                                                |
    | SYN, MSS = 1460 ------------------------------>|
    |                                                |
    |<------------------------------ SYN-ACK, MSS = 1200
    |                                                |
    | ACK ------------------------------------------>|
    |                                                |
```

Reading the two values by data direction:

- In the SYN, A advertises `MSS = 1460`. A is telling B that A can receive at most 1460 bytes of TCP data per segment. Therefore, when B sends data to A, B must respect the MSS of 1460 that A advertised.
- In the SYN-ACK, B advertises `MSS = 1200`. B is telling A that B can receive at most 1200 bytes of TCP data per segment. Therefore, when A sends data to B, A must respect the MSS of 1200 that B advertised.

Thus, in this example, the advertised MSS limit for the A → B direction is 1200 bytes of TCP data per segment; the limit for the B → A direction is 1460 bytes. **The sender uses the MSS advertised by the receiver**, rather than using the MSS value it sent itself to limit outgoing data.

MSS is evaluated independently for each direction. A TCP connection can have different maximum data sizes in the upstream and downstream directions. When an endpoint does not send the MSS option, TCP applies the standard default value; in practice, modern TCP stacks usually advertise MSS explicitly in SYN.

### Distinguishing MSS from other TCP options

TCP can carry multiple options in a SYN, such as:

| Option | Purpose |
|---|---|
| MSS | Limits the maximum amount of TCP data the option sender is willing to receive in a segment. |
| Window Scale | Allows representing a receive window larger than the basic Window field limit. |
| SACK Permitted | Signals the capability to use Selective Acknowledgment. |
| Timestamps | Carries timestamps, supporting RTT measurement and certain TCP protection mechanisms. |

These options reside in the TCP header. They are not IP header fields and do not change the meaning of MSS.

## 3. How does MSS differ from MTU?

MTU is the maximum size of a link-layer frame's payload or an IP packet permitted to traverse an interface/link as configured. MSS is the maximum number of TCP data bytes in a segment. MTU counts the entire IP packet; MSS counts only the TCP data.

| Criterion | MTU | MSS |
|---|---|---|
| Scope | Network link/interface at the IP layer or lower | TCP at the transport layer |
| Measurement | Maximum IP packet size that can be transmitted on the link | Maximum TCP data bytes in a single segment |
| Includes IP header? | Yes, because MTU applies to the entire IP packet | No |
| Includes TCP header? | Yes, because the TCP header is inside the IP packet | No |
| Example | Ethernet typically has an IP MTU of 1500 bytes | IPv4/TCP typically has an MSS of 1460 bytes with a 1500 MTU and basic headers |

For IPv4 with no IP options and no TCP options, the commonly used formula is:

```text
MSS = MTU - IPv4 header - TCP header
    = 1500 - 20 - 20
    = 1460 bytes
```

For basic IPv6, the IP header is 40 bytes long:

```text
MSS = 1500 - 40 - 20
    = 1440 bytes
```

This is an illustrative calculation for a 1500-byte MTU and basic headers. IP extension headers, TCP options, and other configuration limits can reduce the actual amount of data sent in a packet. TCP must account for the additional header overhead when creating a segment so that the IP packet does not exceed the applicable size limit.

A helpful mnemonic:

```text
+------------------------ One IP Packet -----------------------+
| IP header | TCP header |            TCP data                 |
+--------------------------------------------------------------+
|<---------------------------- MTU --------------------------->|
                         |<-------------- MSS ---------------->|
```

MSS covers only the `TCP data` region; MTU covers the entire IP packet. Therefore, saying "MSS is MTU" or "an MSS of 1460 means the packet is 1460 bytes long" is inaccurate.

## 4. Why doesn't the advertised MSS always equal the actual data size?

MSS in the SYN indicates the peer's receive limit. When sending data, TCP must also obey other limits. Broadly speaking, the TCP data size in a segment does not exceed the smallest relevant limit:

- The MSS advertised by the receiving endpoint.
- The remaining payload size after subtracting the IP and TCP headers from the Path MTU.
- Local send limits and TCP operating conditions.

**Path MTU (PMTU)** is the smallest MTU along the entire path from source to destination. For example, two hosts might connect over Ethernet with an MTU of 1500, while a VPN tunnel along the route supports only 1400-byte IP packets. With IPv4 and basic headers, the payload limit for a PMTU of 1400 is:

```text
1400 - 20-byte IPv4 header - 20-byte TCP header = 1360 bytes
```

Even if the peer advertises an MSS of 1460, the sender still needs to reduce the data per segment to fit the PMTU. If TCP options are present in data segments, the header grows larger and the payload may need to be even smaller.

Conversely, if the peer advertises an MSS of 1200 while the PMTU allows larger packets, the sender must still respect the MSS of 1200. The path could carry larger packets, but the receiver has announced the limit on TCP data it accepts per segment.

In addition, TCP does not necessarily fill the MSS in every segment. The application might write a small amount of data; TCP might delay or coalesce data; and the receive window and congestion window can also restrict the amount of data in flight. MSS is a per-segment ceiling, not a fixed size.

## 5. MTU, Path MTU Discovery, and MSS clamping

MTU can vary across links. When an IP packet traverses multiple routers or tunnels, the smallest limit along the path determines the PMTU. TCP needs to adjust segment sizes to avoid generating packets that exceed that limit.

**Path MTU Discovery (PMTUD)** helps a device discover the packet size limit along a path. For IPv4, the traditional mechanism relies on setting Don't Fragment (DF) and receiving an ICMP "Fragmentation Needed" message when a router cannot forward an oversized packet. For IPv6, a router does not fragment packets on behalf of the source; it sends an ICMPv6 Packet Too Big message so the source reduces its packet size.

If the required ICMP messages are blocked, the source may keep sending oversized packets without receiving the signal to reduce their size. This phenomenon is commonly called a **PMTU black hole**. A typical symptom is that the TCP handshake succeeds and small data exchanges work, but large data transfers stall or repeatedly retransmit.

**MSS clamping** is a technique on a router or firewall that modifies the MSS value inside TCP SYN/SYN-ACK packets passing through the device. The device can lower the MSS to fit the MTU of a tunnel or network path. For example, a VPN router can reduce the advertised MSS so that TCP segments avoid producing IP packets that exceed the tunnel limit.

MSS clamping affects the MSS value in the TCP option; it does not change the physical MTU of a link and is not a general mechanism for all traffic types. It is typically a compatibility measure when PMTUD has issues or when a device needs to enforce an explicit limit on TCP connections. You should still configure MTUs properly and allow the necessary ICMP messages so PMTUD works correctly.

## 6. Observing MSS with packet analysis tools

To see the actual MSS advertised by both endpoints, capture packets while establishing a new TCP connection. The SYN and SYN-ACK packets are where you need to look; subsequent data packets do not carry the MSS option.

### 6.1. Wireshark

In Wireshark, use the display filter:

```text
tcp.options.mss_val
```

Or filter specifically for TCP handshake packets:

```text
tcp.flags.syn == 1
```

Select a SYN or SYN-ACK packet, expand **Transmission Control Protocol**, and then expand **Options** to find **Maximum segment size**. Record the source/destination addresses, source/destination ports, SYN/ACK flags, and MSS value. Compare the value in SYN with SYN-ACK to determine the limit each side advertised for its receive direction.

### 6.2. tcpdump on Linux

You can capture SYN packets with verbose output:

```bash
sudo tcpdump -ni eth0 -vv 'tcp[tcpflags] & tcp-syn != 0'
```

Replace `eth0` with the actual network interface name. Depending on the `tcpdump` version and decoding behavior, verbose output can show TCP options such as MSS, window scale, SACK permitted, and timestamps.

To save a capture for analysis in Wireshark:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-handshake.pcap 'tcp[tcpflags] & tcp-syn != 0'
```

### 6.3. tshark

If you already have a capture file, you can extract the MSS value along with both communicating endpoints:

```bash
tshark -r tcp-handshake.pcap -Y 'tcp.options.mss_val' \
  -T fields \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.options.mss_val
```

The command above uses IPv4 address fields; if the capture contains IPv6, add the `ipv6.src` and `ipv6.dst` fields to display the corresponding addresses.

## 7. Checking MTU and PMTU when packet sizes cause issues

Observing MSS in the handshake tells you what both endpoints advertised. To find the path limit, you need to check interface MTUs and PMTU.

On Linux:

```bash
# View interface MTU and state
ip link show dev eth0

# View the selected route to the destination address
ip route get 203.0.113.20

# Probe PMTU using tracepath if available
tracepath -n 203.0.113.20
```

For IPv4 on Linux, you can test an ICMP packet with fragmentation disabled:

```bash
ping -M do -s 1472 203.0.113.20
```

In this example, 1472 bytes are ICMP data; adding the 8-byte ICMP header and 20-byte IPv4 header yields a 1500-byte IP packet. If the path does not support that size, the result may report that fragmentation is needed or receive no reply. Try reducing the size incrementally to probe the limit; note that firewalls may block ICMP, so ping results do not always accurately reflect PMTU.

On Windows, you can inspect interface MTUs:

```powershell
Get-NetIPInterface | Select-Object InterfaceAlias, AddressFamily, NlMtu
```

For an IPv4 destination, you can test packet sizes using the Don't Fragment flag:

```powershell
ping -f -l 1472 203.0.113.20
```

Here `-l 1472` specifies the number of ICMP data bytes; `-f` sets the Don't Fragment flag in the IPv4 packet. As in the Linux example, the total IP size is 1500 bytes with basic headers. Adjust the value according to the MTU you need to test and network policy.

## 8. Diagnostic example: connection succeeds but large file transfer stalls

A client can complete the TCP handshake to a server. The application exchanges the first few bytes successfully, but when downloading a large file, throughput stalls and TCP retransmits multiple times. You can investigate in sequence:

1. **Verify the handshake:** capture SYN and SYN-ACK; read the MSS advertised by both sides. Check whether a router or firewall altered the MSS value.
2. **Check interfaces:** inspect the MTU on the client, the server, and any tunnel/VPN interfaces along the path.
3. **Estimate PMTU:** use `tracepath` or an appropriate ICMP probe to see whether the path has a smaller limit than the interface MTU.
4. **Inspect data packets:** in the capture, compare IP packet sizes against the expected PMTU; look for retransmissions, ICMP Fragmentation Needed, or ICMPv6 Packet Too Big.
5. **Check tunnels and firewalls:** confirm whether a tunnel adds overhead that lowers MTU, and whether required ICMP messages are forwarded. If a device uses MSS clamping, inspect the value after SYN passes through that device.

For example, an Ethernet interface has an MTU of 1500, but a tunnel supports only a PMTU of 1400. One endpoint advertises an MSS of 1460. That value does not guarantee 1460 bytes of TCP data can traverse the tunnel in a single IP packet. With IPv4 and basic headers, the payload that fits a PMTU of 1400 is 1360 bytes. If PMTUD is not working, an intermediate device may need to clamp MSS to avoid oversized segments; afterward, you should still resolve the root cause of the PMTUD failure.

## 9. Does MSS apply to UDP?

No. MSS is a TCP concept because TCP divides a byte stream into segments and advertises its receive data limit during the handshake. UDP sends independent datagrams and has no TCP handshake to exchange MSS.

UDP is still subject to MTU and PMTU limits at the IP layer. If a UDP datagram is too large for the path, the IP packet may require fragmentation in IPv4 or be dropped with Packet Too Big reported in IPv6. Applications using UDP must choose a datagram size appropriate for the path or implement their own mechanisms to handle sizing and packet loss. MSS cannot be used to describe UDP payload size.

## 10. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| MSS is in the IP header. | MSS is a TCP option in the TCP header. |
| MSS is sent in every TCP segment. | MSS is advertised in segments with SYN set, typically SYN and SYN-ACK of the handshake. |
| An endpoint uses the MSS it sent itself to limit outgoing data. | The sender uses the MSS advertised by the receiver. |
| MSS 1460 means the entire IP packet is 1460 bytes long. | MSS 1460 means 1460 bytes of TCP data; IP and TCP headers are outside this value. |
| MSS always equals MTU minus 40 bytes. | That is only the basic calculation for IPv4 with 20-byte headers per layer; IPv6, options, tunnels, and other configurations change the result. |
| The advertised MSS is the size of every actual segment. | Segments can be smaller due to PMTU, windows, application writes, and other limits. |
| UDP has an MSS. | UDP has no MSS; UDP datagrams must still fit within MTU/PMTU. |

## 11. Key takeaways

- MSS is the maximum amount of TCP data in a single segment, excluding the IP header and TCP header.
- MSS is advertised using TCP option kind `2`, length 4 bytes, in segments with the SYN flag set.
- Each endpoint advertises its own receive limit; the sender uses the value sent by the receiver.
- MTU limits the size of the entire IP packet on a link; MSS limits only the TCP data portion.
- PMTU is the smallest limit along the path and can force TCP to send payloads smaller than the advertised MSS.
- MSS clamping adjusts MSS in SYN packets to adapt to a link or tunnel; it does not change MTU.
- Wireshark, `tcpdump`, and `tshark` help observe MSS in the handshake; MTU/PMTU checking tools help find path limits.
- UDP has no MSS but must still handle datagram size limits according to MTU/PMTU.

When reading a TCP capture, look for MSS in the SYN and SYN-ACK, identify which direction each value applies to, and compare them with MTU and PMTU. This reading approach distinguishes limits advertised by the receiver from limits imposed by the path.
