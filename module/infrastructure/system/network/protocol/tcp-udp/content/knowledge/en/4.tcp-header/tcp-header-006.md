# The PSH, URG, ECE, and CWR Flags

TCP uses flag bits in its header to indicate connection state and how certain types of data should be handled. The four flags PSH, URG, ECE, and CWR serve distinct roles: PSH relates to pushing data up to the receiving application, URG marks information about urgent data, and ECE and CWR participate in Explicit Congestion Notification (ECN). Understanding their exact meaning helps you read TCP headers accurately and avoid misinterpreting a single packet.

This lesson is part of module **NETWORK_PROTOCOL_TCP_UDP**. The module helps you understand how TCP delivers a connection-oriented byte stream and how UDP transfers lightweight datagrams, along with the trade-offs in ordering, reliability, and latency. Within this lesson, we focus on these four TCP header flags and how to identify them in packet captures.

## Objectives

After this lesson, you will be able to:

- Identify the position and meaning of PSH, URG, ECE, and CWR in the TCP header.
- Explain why PSH does not create message boundaries and does not guarantee immediate delivery to the application.
- Describe URG and the urgent pointer, and recognize the limitations of the urgent data mechanism in modern APIs.
- Explain ECE and CWR in ECN negotiation, signaling, and response.
- Read these flags in Wireshark or tcpdump and distinguish protocol signals from conclusions about application behavior or network health.

## 1. Position of Flags in the TCP Header

The TCP header contains a control field holding the flag bits. The basic TCP header has a minimum length of 20 bytes; if TCP options are present, the header is longer. In modern representation, the control field includes bits such as NS, CWR, ECE, URG, ACK, PSH, RST, SYN, and FIN. Some tools display these control flags using compact symbols such as [P.], [U], [E], or [W].

This lesson focuses on four flags:

| Flag | Full name | Primary role |
|---|---|---|
| PSH | Push | Signals that data should be passed up to the receiving application according to TCP push semantics |
| URG | Urgent | Indicates that the Urgent Pointer field is meaningful and marks an urgent data boundary |
| ECE | ECN-Echo | Signals ECN information; in an ECN connection, an ACK with ECE can reflect that an IP packet was marked for congestion |
| CWR | Congestion Window Reduced | Indicates that the sender has responded to a congestion signal by reducing its congestion window |

Flags are not independent application messages. They are TCP control signals and must be interpreted within the context of the connection, transmission direction, sequence numbers, ACKs, IP header, and adjacent packets.

## 2. PSH — Push

PSH stands for *Push*. This flag relates to delivering received data to the application process. When the sender sets PSH, it tells the receiving TCP stack that the data should be pushed to the application without waiting to buffer additional data in the usual manner.

This is useful for interactive applications, where delaying data in buffers can increase perceived latency. However, PSH is not a command forcing the operating system to immediately schedule the receiving process, nor does it create a message boundary.

### PSH Does Not Replace Framing

TCP provides a continuous, ordered byte stream. The receiving application may still read data in chunks that differ from how the sending application wrote it. For example, the sender performs two writes:

~~~text
send("HELLO")
send("WORLD")
~~~

The receiver may read HELLOWORLD in a single recv, or read HEL then LOWORLD, or receive it in other chunks. Setting PSH on a segment does not turn each send call into an independent message on the receiving side.

Therefore, application protocols still need framing mechanisms such as length prefixes, delimiters with escaping rules, or fixed-size messages. PSH cannot replace these mechanisms.

### PSH and Observation

In packet captures, Wireshark can display the PSH flag in the Info column or the TCP Flags section. A segment with PSH is typically shown as PSH, ACK when ACK is also set. This only indicates that the PSH bit appears in that segment; it does not prove the receiving application read the data at the moment the packet arrived.

You should not assume that all interactive data must have PSH or that every segment with PSH indicates optimal performance. How operating systems and TCP stacks generate, transmit, and process segments depends on the implementation.

## 3. URG — Urgent

URG stands for *Urgent*. When the URG bit is set, the **Urgent Pointer** field in the TCP header is meaningful. This field specifies a boundary position related to urgent data in the TCP sequence number space.

Urgent Pointer is not a memory pointer, nor is it an arbitrary byte count from the beginning of the entire connection. It is interpreted relative to the segment's sequence number according to TCP rules. In modern TCP specifications, it indicates the sequence number of the octet immediately following the urgent data region. Therefore, you must examine the sequence number, payload length, and urgent pointer together when analyzing.

### Is Urgent Data a Separate Channel?

No. Urgent data remains part of the TCP byte stream. URG provides a way to mark a boundary so the receiver can recognize a portion of data requiring special handling. It does not create an independent transmission stream, does not bypass TCP's reliability/ordering mechanisms, and does not allow urgent data to overtake bytes preceding it.

In BSD-style socket APIs, applications can use the *out-of-band* (OOB) mechanism, such as the MSG_OOB flag when sending or receiving. However, how TCP urgent data maps to the OOB API varies across operating systems and libraries. Some traditional implementations only treat a single byte as separately accessible OOB data, even though the protocol's urgent pointer concept marks a boundary in the stream. Thus, you should not assume all platforms handle the entire urgent region identically.

### When Should You Pay Attention to URG?

URG is rare in many modern Internet applications. Some legacy protocols or applications used this mechanism to send urgent control signals. When analyzing production systems, if you see URG:

1. Identify which connection and direction the segment belongs to.
2. Read the sequence number, payload length, and Urgent Pointer.
3. Check whether the application uses the OOB API.
4. Compare receiving behavior on both endpoints and consult OS/library documentation.

Merely seeing URG is not sufficient to conclude that the data was processed urgently, prioritized on the network, or delivered to the application immediately.

## 4. ECE and CWR — ECN Signaling

ECE and CWR are typically encountered together with **Explicit Congestion Notification (ECN)**. ECN allows the network to signal congestion by marking IP packets rather than necessarily dropping them. TCP can use this information to adjust its transmission rate.

ECN does not eliminate congestion control. It provides an earlier or alternative way to signal congestion compared to inferring packet loss. The sender still needs to reduce the amount of in-flight data when it receives the appropriate signal.

### ECN Operates Across Multiple Layers

To understand ECE and CWR, distinguish the layers:

- **IP layer:** the ECN field in the IP header indicates whether a packet is ECN-capable or has been marked for congestion.
- **ECN-capable router or network node:** when experiencing congestion and the packet is eligible, the node can mark the packet with the Congestion Experienced (CE) codepoint instead of dropping it.
- **TCP receiver:** receives the IP packet marked CE and echoes that information back to the sender using the ECE flag in TCP ACKs.
- **TCP sender:** receives ECE, reduces its congestion window according to the congestion control algorithm, and signals back that it has responded using the CWR flag.

Thus, ECE and CWR are flags in the TCP header, whereas the CE marking resides in the ECN field of the IP header. Do not confuse them as the same bit or the same layer.

### ECN Negotiation During the TCP Handshake

Both endpoints must negotiate ECN capability during connection setup. According to the standardized ECN mechanism for TCP:

1. The initiator sends SYN with both ECE and CWR set to advertise ECN support.
2. If the peer supports and accepts ECN, it replies with SYN-ACK with ECE set and CWR cleared.
3. After successful negotiation, both sides can use ECN for the connection's data.

This is how the flags are interpreted in SYN/SYN-ACK packets. Do not apply this rule to ECE/CWR segments during the data transfer phase, because their semantics once the connection is established differ from the negotiation phase.

### ECE During Data Transfer

After ECN is negotiated, the sender can mark IP packets carrying TCP data as ECN-capable. If a network node detects congestion, it can change the IP packet's ECN field to CE.

When the receiving TCP stack receives a packet marked CE, it sends ACKs with the ECE flag set to notify the sender of congestion. ECE may continue appearing in subsequent ACKs per ECN rules until the sender signals that it has responded.

ECE is therefore a congestion feedback signal. It does not mean the TCP payload has an error, data was corrupted, or packets were lost. It indicates that the network signaled congestion via ECN.

### CWR After the Sender Reduces Congestion Window

When the sender receives ECE, it must respond according to its congestion control algorithm, typically including reducing the congestion window. After reducing the window, the sender sets the CWR flag in a new data segment to inform the receiver that it has reacted to the ECN signal.

CWR stands for *Congestion Window Reduced*. It does not mean a router reduced a window, nor is it a request for the receiver to reduce its receive window (rwnd). It is a notification from the TCP sender that the sender's congestion window has been adjusted.

### ECN Signal Exchange Diagram

~~~text
TCP sender             Network/router             TCP receiver
    |                         |                         |
    |-- IP packet ECT ------->|                         |
    |                         |-- sees congestion       |
    |                         |-- marks IP as CE ------>|
    |                         |                         |
    |<---------------- TCP ACK with ECE ----------------|
    |                                                   |
    | reduces congestion window                         |
    |                                                   |
    |-- TCP segment with CWR -------------------------->|
    |                                                   |
~~~

This diagram is simplified to illustrate signal direction. In reality, there can be multiple segments, ACKs, CE markings, and lost or retransmitted packets. ECE/CWR must be read together with the ECN field in the IP header and the packet sequence of the connection.

## 5. Distinguishing the Four Flags

| Flag | Layer/meaning | Who typically sets it? | What to observe alongside it |
|---|---|---|---|
| PSH | TCP: push data to receiving application | TCP sender | Payload, sequence number, ACK, and application behavior |
| URG | TCP: Urgent Pointer is meaningful | TCP sender | Urgent Pointer, sequence number, payload length, OOB API |
| ECE | TCP: ECN-Echo or ECN negotiation on SYN/SYN-ACK | Receiver during ECN feedback; endpoints during handshake per negotiation rules | IP ECN field, ACK, SYN/SYN-ACK, direction |
| CWR | TCP: sender reduced congestion window after ECN signal | TCP sender | Preceding ECE, IP ECN field, congestion window, and segment sequence |

Flags can appear simultaneously with ACK or other flags. For example, a data segment can carry PSH, ACK; an ECN feedback ACK can carry ECE; a data segment after window reduction can carry CWR, ACK. Flag combinations must be explained based on TCP state and connection phase.

## 6. Reading the Flags in Wireshark and tcpdump

### Wireshark

Open a capture, select a TCP segment, and expand the **Transmission Control Protocol** section. Under the Flags field, Wireshark displays the state of each bit, including Push, Urgent, ECN-Echo, and Congestion Window Reduced. Field names or presentation may vary slightly depending on the Wireshark version.

Some useful display filters:

- `tcp.flags.push == 1` — segments with PSH.
- `tcp.flags.urg == 1` — segments with URG.
- `tcp.flags.ece == 1` — segments with ECE.
- `tcp.flags.cwr == 1` — segments with CWR.
- `tcp.flags.syn == 1` — segments with SYN, useful for finding the handshake phase.
- `ip.dsfield.ecn` — inspect the ECN value in the IPv4 DS field.
- `ipv6.tclass.ecn` — inspect the ECN value in IPv6 Traffic Class.

Filter field names may vary by version; you can use the Display Filter autocomplete bar or select a field directly from packet details to build the right filter.

### tcpdump

You can filter TCP and inspect flags using tcpdump:

~~~bash
tcpdump -nn -vv 'tcp'
~~~

Depending on the version, tcpdump displays flag symbols in the summary line. Common symbols include P for PSH, U for URG, E for ECE, and W for CWR; check the legend for the version you are using. To save a capture for detailed analysis:

~~~bash
tcpdump -ni eth0 -s 0 -w tcp-flags.pcap 'tcp'
~~~

Then open tcp-flags.pcap with Wireshark. When investigating ECN, enable detailed IP header display to read the IP ECN field alongside the TCP ECE/CWR flags.

### Workflow for Analyzing an Indicator

When a capture reveals an uncommon flag, proceed in order:

1. Identify the exact TCP flow using source/destination addresses, ports, and direction.
2. Determine whether the segment belongs to SYN/SYN-ACK, ACK, or data transfer.
3. Read sequence number, acknowledgment number, payload length, and relevant TCP options.
4. For ECE/CWR, inspect the IP header's ECN field and preceding/following segments to trace the signaling sequence.
5. Correlate with application logs or behavior before concluding about latency or errors.

Do not conclude congestion from a single packet with ECE without checking ECN negotiation and flow context. Similarly, do not infer that the application read the data simply because a segment carries PSH.

## 7. Scenario Examples

### Scenario A: Segment with PSH, ACK

A capture shows a segment from client to server with PSH, ACK flags and a payload.

You can conclude that the segment carries TCP data and has the PSH bit set. You cannot conclude that the payload corresponds to one complete application message, that the server processed it immediately, or that every client write corresponds to one segment.

The next step is to use Follow TCP Stream, check the application protocol's framing, and correlate with timestamps of when the application read the data.

### Scenario B: Segment with URG

A capture shows URG with a non-zero Urgent Pointer value.

This indicates that the urgent pointer is meaningful in the segment. Compute the boundary position using sequence number rules, check payload length, and verify whether the application uses the OOB API. Do not assume the data received network prioritization or was separated into an independent connection.

### Scenario C: ACK with ECE, Followed by CWR

In an ECN-negotiated connection, the receiver gets an IP packet with ECN set to CE and replies with an ACK carrying ECE. The sender receives the ACK, reduces its congestion window, and sends a segment with CWR.

This sequence matches the ECN congestion signaling mechanism. To confirm, check SYN/SYN-ACK for ECN negotiation, IP packets for ECT/CE, and the sequence of ACKs/segments. A single isolated ECE or CWR packet alone does not provide enough data to reconstruct the entire congestion control response.

## 8. Common Misconceptions

- **"PSH marks the end of a message."** False. PSH does not create message boundaries; applications still need framing.
- **"PSH forces the receiving application to read data immediately."** False. It is a TCP signal related to push semantics; it does not control process scheduling.
- **"URG creates a separate data channel."** False. Data stays in the TCP byte stream; how the OOB API exposes data depends on the platform.
- **"Urgent Pointer is a byte offset in memory."** False. It is a TCP header field interpreted relative to the sequence number.
- **"ECE is in the IP header."** False. ECE is a TCP flag; the CE marking and ECN-capable state reside in the IP header's ECN field.
- **"ECE means a packet was lost."** False. ECE reflects an ECN signal; the packet may have been marked rather than dropped.
- **"CWR means the receiver reduced its receive window."** False. CWR signals that the sender reduced its sender-side congestion window in response to ECN.
- **"Seeing CWR means congestion across the entire network is gone."** False. CWR only reports the sender's reaction; network conditions must be evaluated using multiple packets and metrics.

## 9. Self-Check

**Question 1:** A segment has PSH set. Can PSH be used to split the payload into one application message?

**Answer:** No. PSH does not define framing and does not guarantee one segment corresponds to one message. The application must define message boundaries itself.

**Question 2:** When URG is set, which field in the TCP header becomes meaningful?

**Answer:** Urgent Pointer. This field specifies a boundary related to urgent data relative to the sequence number; applications and operating systems may provide different OOB access mechanisms.

**Question 3:** A router marks an IP packet as CE. How does the TCP receiver normally signal this back to the sender?

**Answer:** In an ECN-negotiated connection, the receiver sends an ACK with the ECE flag set to reflect the congestion indication.

**Question 4:** Why does the sender set CWR after receiving ECE?

**Answer:** The sender reduces its congestion window per congestion control rules and then sets CWR to signal that it has responded to the ECN notification.

**Question 5:** Wireshark displays ECE, but you have not checked SYN/SYN-ACK yet. Can you conclude the connection successfully used ECN?

**Answer:** Not yet. You must verify ECN negotiation during the handshake and inspect the IP header's ECN field along with subsequent packet sequences.

## Key Takeaways

PSH relates to pushing data up to the receiving application but does not create message boundaries. URG makes Urgent Pointer meaningful and marks an urgent data boundary within the TCP stream; how applications access OOB data depends on the platform. ECE reflects an ECN signal back to the sender, while CWR signals that the sender reduced its congestion window in response. When analyzing, read flags in the context of the full connection, sequence/ACK numbers, and the IP ECN field rather than interpreting a single bit in isolation.