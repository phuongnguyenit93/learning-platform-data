# ECN, ECE, and CWR

When a network begins to congest, routers often drop packets once queues fill up. TCP detects the missing data and adjusts its sending rate, yet waiting for packet loss and retransmissions can increase latency. **Explicit Congestion Notification (ECN)** allows network devices to signal congestion by marking packets instead of necessarily dropping them.

At the IP layer, ECN uses two bits in the DS (Differentiated Services) field to indicate whether a packet supports ECN or has been marked for congestion. In TCP, the receiver echoes that signal back using the **ECE (ECN-Echo)** flag; the sender reduces its sending rate per congestion control and then sets the **CWR (Congestion Window Reduced)** flag to indicate it has reacted. Together, ECN, ECE, and CWR form a congestion signaling loop between routers and both endpoints.

## 1. What Problem Does ECN Solve?

As router queues grow, latency and the risk of packet loss rise accordingly. If routers only signal congestion by dropping packets, TCP senders typically infer loss from duplicate ACKs or retransmission timeouts. ECN provides an earlier signaling mechanism: a router can mark packets with **Congestion Experienced (CE)** so the receiver and sender know the path is experiencing congestion.

ECN does not eliminate the need for congestion control. Upon receiving a congestion notification, the TCP sender must still scale back its sending rate per its active algorithm. The benefit is that the network can signal congestion without dropping that packet, helping reduce retransmissions and loss-induced latency.

ECN works over both IPv4 and IPv6. The ECN bits reside in the DS field of the IPv4 header or the Traffic Class field of the IPv6 header. Those belong to the IP layer; ECE and CWR are flags inside the TCP header.

## 2. Four Codepoints of the ECN Field

The ECN field is two bits wide and has four possible values:

| Two bits | Name | Meaning |
| --- | --- | --- |
| `00` | Not-ECT | Packet does not support ECN; routers must not mark CE instead of dropping per ECN rules |
| `01` | ECT(1) | ECN-Capable Transport, codepoint 1 |
| `10` | ECT(0) | ECN-Capable Transport, codepoint 0 |
| `11` | CE | Congestion Experienced; packet was marked for congestion by the network |

Both ECT(0) and ECT(1) indicate that the packet is capable of receiving a CE mark. These two codepoints are not interchangeable for all purposes in newer ECN architectures; for example, certain L4S designs use ECT(1) with distinct signaling rules. In classic TCP ECN, ECT(0) is most common. Do not mistake ECT(1) for a form of CE: only `11` signifies that a packet has been marked Congestion Experienced.

For example, the sender creates an IP packet with ECN codepoint ECT(0) (`10`). If an ECN-capable router detects queue congestion and its AQM policy decides to mark, the router rewrites the two ECN bits to CE (`11`) and forwards the packet. The IP addresses and TCP payload continue onward; the packet now carries a congestion notification in its ECN field.

## 3. Roles of ECE and CWR in TCP

IP ECN bits and TCP flags have distinct responsibilities:

| Component | Where is it? | Set by whom? | Role |
| --- | --- | --- | --- |
| ECT(0)/ECT(1) | ECN field in IP header | Sending endpoint | Indicates the packet can receive a CE mark |
| CE | ECN field in IP header | ECN-capable router or network device | Signals the packet traversed a congested network point |
| ECE | TCP header | TCP receiver | Echoes the CE mark back to the sender to report congestion |
| CWR | TCP header | TCP sender | Signals the sender has reduced its congestion window in response to ECN |

You can remember the signaling loop as follows:

```text
TCP sender       Router/AQM        TCP receiver       TCP sender
    |                 |                  |                 |
    | IP: ECT(0)      |                  |                 |
    |---------------->|                  |                 |
    |                 | IP: CE           |                 |
    |                 |----------------->|                 |
    |                 |                  | TCP: ECE        |
    |<------------------------------------|                 |
    | Reduce congestion window                             |
    | TCP: CWR on next data segment ---------------------->|
```

Routers do not directly set ECE or CWR in an endpoint's TCP header. Routers set CE in the IP header. The receiver reads CE and responds with ECE; the sender reacts and sets CWR to acknowledge it reduced its congestion window.

## 4. ECN Negotiation in the TCP Three-Way Handshake

TCP must negotiate ECN capability when establishing a connection. In classic ECN defined in RFC 3168:

1. The active opener sends a SYN with both TCP flags `ECE=1` and `CWR=1` to request ECN usage.
2. If the peer supports and accepts ECN, it replies with SYN-ACK carrying `ECE=1`, `CWR=0`.
3. The final ACK of the handshake completes connection setup. Both sides record that ECN has been negotiated for this connection.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server
    C->>S: SYN (ECE=1, CWR=1)
    S->>C: SYN-ACK (ECE=1, CWR=0)
    C->>S: ACK
    Note over C,S: ECN negotiated
```

If the SYN-ACK does not echo ECN capability per handshake rules, the connection can proceed without ECN. ECN support must be consistent across endpoints, operating systems, and the network path. Some older middleboxes may alter or strip ECN bits/TCP flags, causing compatibility issues; operating systems may implement fallback logic if connection setup encounters trouble.

ECE/CWR flags in SYN segments carry negotiation meaning, distinct from how ECE/CWR are used for signaling during data transfer. When reading packet captures, check handshake state before interpreting ECE or CWR on later packets.

## 5. Signaling Loop When a Router Marks CE

Once ECN is negotiated, the sender can mark IP packets as ECN-capable. When a router detects congestion, it can change ECT to CE instead of dropping the packet. The receiver inspects the ECN field of incoming packets.

If the receiver sees CE, it sets the ECE flag in TCP ACKs sent back to the sender. ECE may remain set on subsequent ACKs until the receiver receives CWR from the sender. The sender receives ECE and executes a congestion control response, such as shrinking its congestion window per its active algorithm. After reacting, the sender sets CWR on the next new data segment sent to indicate the congestion window has been reduced.

```mermaid
sequenceDiagram
    participant S as TCP sender
    participant R as ECN/AQM router
    participant D as TCP receiver
    S->>R: IP packet ECT(0)
    R->>D: IP packet CE
    D->>S: TCP ACK, ECE=1
    Note over S: Congestion control response, reduce cwnd
    S->>D: TCP data, CWR=1
    Note over D: Receive CWR, stop echoing ECE for reported CE
```

ECE is the signal echoed by the receiver indicating receipt of a CE-marked packet. CWR is confirmation from the sender that it has reacted. CWR does not mean network congestion is over; it only indicates the sender performed the corresponding congestion window reduction. If the receiver later receives new CE-marked packets, it can set ECE again.

## 6. Example of Reading an ECN Flow

Suppose client and server successfully negotiate ECN. The client sends TCP data in IP packets marked ECT(0). An intermediate router begins building a queue and marks one packet CE.

| Step | Packet | IP ECN field | TCP flags | Interpretation |
| ---: | --- | --- | --- | --- |
| 1 | Client → Server, SYN | — | ECE=1, CWR=1 | Client requests ECN |
| 2 | Server → Client, SYN-ACK | — | ECE=1, CWR=0 | Server accepts ECN |
| 3 | Client → Server, data | ECT(0) | ACK | Packet is eligible for CE marking |
| 4 | Router forwards | CE | TCP flags unchanged | Router signals packet traversed congestion |
| 5 | Server → Client, ACK | — | ECE=1 | Receiver echoes CE mark |
| 6 | Client → Server, next data | ECT(0) | CWR=1, ACK | Sender reduced congestion window |

A CE-marked IP packet is not lost. The TCP receiver can still accept the payload normally and return an ACK with ECE. The sender reacts to ECE without waiting for a retransmission timeout on the marked packet.

## 7. How ECN Affects Congestion Control

ECN provides the congestion signal, while congestion control decides how the sender adjusts its sending rate. In classic TCP, when the sender receives ECE indicating a CE mark, it reduces its congestion window similarly to how it reacts to a congestion loss signal under that algorithm.

Key points:

- **ECN is not flow control.** Flow control uses the receive window to avoid overflowing the receiver's buffer; ECN reports network load conditions.
- **ECN does not eliminate congestion control.** The sender must still cut its sending rate upon receiving congestion signals.
- **ECN does not guarantee zero packet loss.** If queues continue filling or packets are Not-ECT, routers can still drop packets.
- **ECN can reduce congestion-driven retransmissions.** Marked packets still reach the receiver rather than being dropped, allowing the sender to back off before data is lost.
- **The cwnd cut depends on the algorithm.** CUBIC, Reno, and other algorithms have different reaction policies; ECE is a signal, not a universal reduction ratio across all TCP stacks.

## 8. ECN with UDP/QUIC

ECN resides at the IP layer, so TCP is not the only protocol that can leverage ECN marking. However, ECE and CWR are TCP flags used specifically to echo and confirm ECN responses within TCP.

Protocols running over UDP such as QUIC can use ECN at the IP layer and define their own ECN feedback mechanisms at the transport protocol layer. Do not look for TCP ECE/CWR flags inside a UDP stream; inspect the ECN signaling mechanism defined by the protocol layered on UDP.

## 9. Observing ECN, ECE, and CWR in Wireshark

When analyzing packet captures, inspect both the IP header and TCP header:

1. In IPv4, expand **Internet Protocol Version 4 → Differentiated Services Field** and inspect the ECN bits.
2. In IPv6, expand **Internet Protocol Version 6 → Traffic Class** and inspect the two ECN bits.
3. In the TCP header, inspect ECE and CWR flags during SYN/SYN-ACK to verify negotiation.
4. During data transfer, look for IP packets with CE, TCP ACKs with ECE, and subsequent data segments with CWR.
5. Correlate within the same TCP stream, both address directions, and timestamps; avoid concluding from a single isolated packet.

Useful Wireshark display filters:

```text
# TCP packets with ECE flag set
tcp.flags.ece == 1

# TCP packets with CWR flag set
tcp.flags.cwr == 1

# IPv4 packets with CE ECN codepoint
ip.dsfield.ecn == 3

# IPv6 packets with CE ECN codepoint
ipv6.tclass.ecn == 3

# A specific TCP stream
tcp.stream eq 0
```

Field names may vary across Wireshark versions. If a filter fails to match, select a packet and inspect IP DS Field/Traffic Class and TCP Flags directly in Packet Details.

## 10. Using tcpdump to Capture ECN Traffic

On Linux, `tcpdump` can save captures for inspecting ECN fields and TCP flags in Wireshark:

```bash
# Capture TCP traffic on port 443
sudo tcpdump -nn -i any 'tcp port 443' -w ecn-tcp.pcap

# Quickly view TCP flags in the terminal
sudo tcpdump -nn -i any 'tcp port 443'
```

When you need to identify which router marked CE, a single endpoint capture only shows the packet arrived with CE. Capturing at multiple points along the path pinpoints where the ECN field changed. Also account for NIC offloads and capture tap placement, since local captures may not reflect every on-wire frame detail accurately.

## 11. Common Issues and Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| SYN has ECE/CWR but SYN-ACK does not reply with ECN | Peer does not support/accept ECN or a middlebox altered flags | Compare dual-sided captures, OS config, and intermediate devices |
| IP packet carries CE yet no TCP ECE appears | Receiver did not receive the packet, ECN was not negotiated, capture missed ACKs, or device filtered | Inspect same stream at receiver, handshake, and ACK return path |
| TCP ECE appears yet no CWR follows | Sender has not sent a new data segment after reacting, or capture missed outbound direction | Check subsequent packets from sender and send state |
| CWR appears yet ECE persists | Receiver may not have received CWR yet, packet was lost, or a new CE mark arrived | Check packet ordering, retransmissions, and dual-sided captures |
| Connection still sees retransmissions despite ECN enabled | Packets can still be dropped; ECN does not prevent all packet loss | Inspect CE, loss, duplicate ACKs, RTO, and AQM along the path |
| Connection is slow despite ECE | Sender is reacting to congestion or congestion persists | Track cwnd if exposed by OS, RTT, CE marking, and queue load |

Isolation workflow:

1. Verify whether ECN was negotiated in SYN/SYN-ACK.
2. Check whether initial IP packets carry ECT(0)/ECT(1) or Not-ECT.
3. Find where packets are marked CE; capture at multiple network points if needed.
4. Check whether the receiver echoes via ECE in ACKs.
5. Check whether the sender sends CWR after reducing its congestion window.
6. Correlate with retransmissions, RTT, and application state to evaluate whether ECN is avoiding drops or the network is still losing packets.

## 12. Key Points to Remember

- ECN signals congestion by marking IP packets instead of necessarily dropping them.
- The ECN field has four codepoints: Not-ECT, ECT(1), ECT(0), and CE.
- An ECN-capable router can change ECT to CE upon detecting congestion.
- In TCP, the receiver echoes CE via the ECE flag; the sender reduces its congestion window and confirms via the CWR flag.
- ECN must be negotiated in the TCP handshake; SYN typically sets ECE+CWR, while an ECN-accepting SYN-ACK sets ECE without CWR.
- ECE and CWR are TCP flags; CE and ECT are values in the IP header.
- ECN does not replace congestion control, is not flow control, and does not guarantee packets will never be lost.
- When troubleshooting, inspect the handshake, IP ECN bits, TCP ECE/CWR, retransmissions, and captures at multiple points along the path.