# Distinguishing Error Control, Flow Control, and Congestion Control

When transmitting data over a network, a sender can encounter three distinct problems: data is lost or corrupted in transit, the receiver lacks capacity to process incoming data, or the intermediate network is carrying too much traffic. **Error control**, **flow control**, and **congestion control** address these three problems respectively.

These three mechanisms often operate together in TCP, yet they have different goals and signals. Distinguishing them properly helps interpret TCP ACKs and windows, understand why transfer speeds fluctuate, and make appropriate design choices when using UDP.

## Three Questions to Distinguish

| Mechanism | Question to Answer | Who Is Protected |
|---|---|---|
| Error control | Was data lost, corrupted, duplicated, or reordered? | Integrity and reliability of transmitted data |
| Flow control | Does the receiver have sufficient buffer space and capacity to accept data? | The receiver |
| Congestion control | Does the network along the path have remaining capacity to carry more data? | The network and traffic flows sharing the network |

A concise way to remember: error control cares about **the data**, flow control cares about **receiver capacity**, and congestion control cares about **network capacity**.

## 1. Error Control: Detecting and Recovering Lost or Corrupted Data

During transmission, a segment may be dropped, data bits may be corrupted, or segments may arrive late and out of order. Error control consists of two parts: detecting problems and taking recovery actions when supported by the protocol.

TCP coordinates several fields and mechanisms to deliver a reliable byte stream:

- **Checksum** helps the receiver detect corrupted segments. Segments with invalid checksums are discarded; checksums cannot repair flipped bits.
- **Sequence number** identifies the byte position within the TCP stream. TCP numbers bytes, not just individual packets.
- **Acknowledgment (ACK)** tells the sender how far data has been received. Standard cumulative ACKs indicate the next byte the receiver is expecting.
- **Retransmission** resends data when the sender determines data has not been acknowledged. Retransmission can be triggered by a retransmission timeout (RTO) timer, or by signals such as duplicate ACKs in fast retransmit. SACK, when supported and negotiated by both sides, can describe blocks of data received beyond the contiguous portion.

For example, the sender transmits bytes 0–999, 1000–1999, and 2000–2999. If the receiver lacks the second segment, cumulative ACKs may keep indicating byte 1000 as the next needed byte. The sender relies on duplicate ACKs or timeout expiration to detect the gap and retransmit the missing portion. Once contiguous data arrives, the receiver can advance its ACK to byte 3000.

This does not mean TCP guarantees every application always receives data in all circumstances. TCP strives to deliver a reliable byte stream while the connection stays active; if the connection fails or closes, the application still has to handle errors. A TCP ACK also confirms the data was received by the peer's TCP stack, not that the peer application has read, persisted, or processed that data.

UDP includes a checksum to help detect corrupted data, but UDP itself does not acknowledge, automatically retransmit lost datagrams, or reorder out-of-order datagrams. If a UDP application requires these capabilities, the application or a protocol running above UDP must provide them.

## 2. Flow Control: Protecting the Receiver's Capacity

Even when the network delivers data smoothly, the receiver can still become overloaded. For instance, the sender might produce data faster than the receiving application reads data from its buffer. If sending continues unchecked, the receive buffer can fill up and leave no space for incoming data.

TCP solves this using the **receive window** (`rwnd`). The receiver advertises how much data it can still accept in the TCP Window field. The sender tracks that value and limits unacknowledged bytes in flight so they do not exceed the advertised receive window.

As the receiving application reads data, space frees up in the buffer. The receiver can advertise a larger window in subsequent ACKs. If the buffer temporarily fills up, the receiver can advertise a zero window; the sender must pause sending new data until the window reopens and may use window probing to detect updates.

Flow control answers **whether the receiver can keep up**. It reveals nothing about how much capacity remains in routers, links, or the Internet. A receiver may have plenty of buffer space while the path is congested; conversely, the network may have spare capacity while the receiving application reads too slowly.

## 3. Congestion Control: Limiting Load Injected into the Network

Networks are typically shared by many connections. If total traffic exceeds the forwarding capacity of links or intermediate devices, queues can grow long, latency increases, and packets can be dropped. This is network congestion.

TCP uses a **congestion window** (`cwnd`) on the sender side to limit the amount of data in flight on the network. Unlike `rwnd`, `cwnd` is not advertised by the receiver. The sender adjusts it based on signals of network conditions, such as packet loss or Explicit Congestion Notification (ECN) messages when supported by the path and devices.

Common TCP algorithms typically combine these behaviors, though exact details and thresholds vary by algorithm:

- **Slow start** grows the window rapidly at startup or after certain recovery events to probe available capacity.
- **Congestion avoidance** grows more cautiously once the flow enters a steady operating region.
- When congestion signals are detected, TCP reduces its sending rate by adjusting `cwnd`; depending on the algorithm and signal, recovery may use fast recovery or a corresponding mechanism.

The goal is to avoid pushing too much data into the network, reduce the risk of persistent queue buildup, and help flows share resources more fairly. Packet loss is one signal that can be used to infer congestion, though not all packet loss is caused by congestion: wireless interference or link faults can also drop data. Some mechanisms can receive ECN signals to react to congestion without waiting for packets to be dropped.

UDP has no `cwnd` or built-in congestion control algorithm in the protocol itself. Therefore, applications sending large volumes of datagrams over UDP must design suitable rate-adjustment mechanisms to avoid overloading the network. UDP should not be interpreted as permission to send without limit or as always faster than TCP. For example, QUIC runs over UDP yet implements loss detection and congestion control at its own protocol layer.

## 4. How Do the Three Mechanisms Work Together in TCP?

When sending data, TCP must consider both the receiver's capacity and network conditions. A close approximation is that the amount of data in flight (*bytes in flight* or *FlightSize*) must stay within the smaller of `rwnd` and `cwnd`:

\[
\text{FlightSize} \leq \min(\text{rwnd},\text{cwnd})
\]

`rwnd` limits based on the receiver's buffer; `cwnd` limits based on the sender's estimate of network conditions. The two windows can change independently.

Hypothetical example: the receiver advertises an `rwnd` of 64 KB, while the sender currently has a `cwnd` of 20 KB. The sender is constrained to roughly 20 KB of data in flight. If the network signals congestion and `cwnd` drops to 8 KB, the effective limit drops accordingly even though the receiver still has 64 KB of buffer space. Conversely, if the receiving application reads slowly and `rwnd` drops to 4 KB, the sender can keep only about 4 KB of data in flight even if `cwnd` is larger.

Error control operates in parallel with those two limits. If a segment is lost, TCP detects the gap via ACKs or timers and retransmits. That packet loss event may also cause the congestion control algorithm to reduce `cwnd`. Thus, a single packet loss can both trigger retransmission work and alter the sending rate; those two reactions serve different purposes.

```mermaid
sequenceDiagram
    participant App as Sending Application
    participant S as Sender TCP
    participant N as Network
    participant R as Receiver TCP
    participant AppR as Receiving Application
    App->>S: Provide data bytes
    Note over S: Limit in-flight data by rwnd and cwnd
    S->>N: Send segment with sequence number and checksum
    N->>R: Deliver segment
    R->>R: Verify checksum and byte position
    R-->>S: ACK and receive window info
    R->>AppR: Deliver ordered bytes to application
    Note over S,N: If packet loss is detected, TCP can retransmit;
    Note over S,N: congestion algorithm may simultaneously adjust cwnd
```

The diagram illustrates that an ACK carries multiple practical meanings: confirming data reception progress and advertising the receive window. However, an ACK is not `cwnd` itself; `cwnd` is control state maintained by the sender.

## 5. Comparing TCP and UDP Across Each Mechanism

| Aspect | TCP | UDP |
|---|---|---|
| Error control | Checksum, sequence number, ACK, and retransmission to provide a reliable byte stream | Checksum to detect errors; no built-in ACK or retransmission |
| Flow control | Yes; receiver advertises `rwnd` | Not in UDP; application can add its own |
| Congestion control | Yes; sender adjusts `cwnd` per TCP algorithm | Not in UDP; application or upper protocol must handle when needed |
| Data seen by application | Continuous byte stream, does not preserve per-send boundaries | Distinct datagrams, preserves message boundaries |

TCP fits when an application needs a reliable, ordered byte stream, such as file transfers or data exchange over a connection. UDP fits when an application needs lightweight datagrams and wants to decide how to handle packet loss, ordering, or data expiration itself, such as certain voice, real-time video, or online game applications. Protocol choice also depends on application requirements and upper-layer protocols; one cannot conclude UDP always has lower latency under all conditions.

## 6. Identifying Which Mechanism Is Limiting a Connection

When diagnosing a TCP connection, examine symptoms according to the specific question each mechanism addresses:

| Observed Symptom | Related Mechanism | Interpretation |
|---|---|---|
| Retransmissions, duplicate ACKs, sequence number gaps | Error control; potentially related to congestion control | Unacknowledged or lost data at the observation point. Further investigation is needed to identify the cause of loss. |
| Small advertised window or zero window | Flow control | The receiver has little buffer space left or temporarily cannot accept more data. |
| Reduced `cwnd`, ECN markings, or packet loss accompanied by sending rate changes | Congestion control | The sender is reacting to signals indicating the network may be overloaded. |

Wireshark helps inspect sequence numbers, ACKs, Window, SACK, and events such as retransmissions, duplicate ACKs, or zero windows. On Linux, `ss -ti` can display internal TCP info for connections, depending on version and permissions. `tcpdump` is useful for capturing packets for analysis; `iperf3` can measure throughput in a controlled test.

One should not conclude the network is congested from a single retransmission line in Wireshark. Packets can be lost due to link errors, the capture point may miss segments, and mechanisms like delayed ACK or NIC offloading can affect how packets appear in captures. Correlate the receive window, congestion signals, RTT, capture location, and actual load.

## 7. Self-Check on Distinguishing Mechanisms

1. **The receiver reads data slowly, and the advertised window shrinks.** This is flow control because the limit stems from the receiver's capacity to accept data.
2. **Queues grow on the path and TCP reduces `cwnd`.** This is congestion control because the sender is throttling load injected into the network.
3. **A segment fails checksum verification and is rejected.** This is error detection. With TCP, the data can be retransmitted once the sender detects the missing bytes.
4. **A UDP application attaches sequence numbers and resends messages upon timeout.** This is a mechanism built by the application on top of UDP; UDP does not perform this itself.

When encountering a network phenomenon, first ask whether data is being lost or corrupted, whether the receiver has enough room to accept it, and whether the network is carrying too much load. These three questions identify the right mechanism to inspect and prevent confusing ACKs, the receive window `rwnd`, and the congestion window `cwnd`.
