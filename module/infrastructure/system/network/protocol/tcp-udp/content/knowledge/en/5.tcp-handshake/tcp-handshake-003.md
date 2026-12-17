# Initial Sequence Number and Sequence Number Synchronization

TCP provides applications with a reliable, ordered byte stream. So that both ends know which bytes have been sent, which bytes have been received, and which bytes need retransmission, every TCP segment carries a **Sequence Number**; when acknowledging data, a segment can also carry an **Acknowledgment Number**. These two numbers are the foundation of byte-stream synchronization.

When opening a TCP connection, each side independently chooses an **Initial Sequence Number (ISN)** for the data direction it sends. The three-way handshake—SYN, SYN-ACK, and ACK—exchanges those initial numbers so both ends synchronize state. An ISN is not a global sequence number for the computer; it is the starting point of the sequence number space for one transmission direction in one connection.

After this lesson, you will be able to:

- Explain what an ISN is and why each connection endpoint chooses its own ISN.
- Read Sequence Number and Acknowledgment Number in the TCP header.
- Interpret how SYN, ACK, and data advance sequence numbers.
- Calculate the next sequence number and next ACK, including 32-bit wrap-around.
- Explain how the handshake synchronizes both data directions and the role of sequence numbers in retransmission.
- Observe ISN, sequence, and ACK in Wireshark, while recognizing how relative numbering is displayed.

## 1. Sequence Number Counts Bytes in the TCP Stream

TCP is a connection-oriented, byte-stream-oriented protocol. The application writes bytes to a socket; TCP divides that stream into segments for transmission. The Sequence Number in each segment identifies the segment's position in the sequence space of that sending direction. For a segment with a payload, this is the sequence number of the first data byte; if SYN or FIN is present, those control flags also consume a position in the sequence space.

Sequence Number is a 32-bit field, so values range from 0 to `2^32 - 1`. It counts bytes, not segments, `send()` calls, or application messages.

For example, if a segment carries 100 bytes starting at Sequence Number 1001, the data bytes have sequence numbers from 1001 to 1100. The next byte in the stream will carry sequence number 1101. If TCP splits the same stream into two segments, sequence numbers remain contiguous by byte:

```text
Application byte stream:
... 1000 | 1001 1002 1003 ... 1100 | 1101 1102 ...
          <------ 100 bytes ------>

TCP segment A: SEQ=1001, payload=100 bytes
TCP segment B: SEQ=1101, payload=...
```

The payload length of the segment determines how much the sequence number advances. If a segment carries 500 bytes of data, the next byte after the segment has a sequence number increased by 500.

### Sequence Number in Segments Without Data

For an ordinary segment without SYN or FIN and with no payload, it consumes no additional sequence numbers. For example, a pure ACK may carry a Sequence Number equal to the next sequence number the sender intends to use, but the ACK itself does not advance the sequence number.

SYN and FIN are important exceptions: each of these flags consumes one position in the sequence number space even if the segment carries no payload. This rule allows stream opening and closing to be acknowledged just like other data positions.

## 2. Initial Sequence Number (ISN)

When starting a connection, each TCP endpoint selects a 32-bit number as the **Initial Sequence Number** for the data that endpoint itself will send. Both ends choose independently:

- The client chooses the ISN for the client → server direction.
- The server chooses the ISN for the server → client direction.

Consequently, a TCP connection has two sequence number spaces, each with its own starting point. There is no requirement for the two ISNs to be equal or arithmetically related.

Suppose the client chooses ISN `x = 1000`, and the server chooses ISN `y = 5000`. During the handshake, the two ends exchange `x` and `y`, enabling each side to know the starting sequence number of the stream received from the peer.

The ISN is chosen according to the TCP stack's algorithm. ISN generation must account for unpredictability to limit off-path attackers from spoofing segments by guessing valid sequence numbers. Modern implementations typically combine an internal secret with connection information and a time-varying factor to generate numbers that are hard to predict. The ISN is not an encryption or application authentication mechanism; it is simply part of TCP sequence-number management.

ISN selection also helps distinguish data from different connection instances. However, the ISN alone does not solve every delayed-old-segment issue. TCP also relies on the connection tuple, receive window, and state rules such as TIME_WAIT to handle leftover segments from an earlier connection.

## 3. Three-Way Handshake Synchronizes Both ISNs

In the standard TCP connection-opening procedure, both ends exchange their initial sequence numbers through the three-way handshake.

```text
Client                                          Server
   |                                              |
   |  1. SYN, SEQ = x                             |
   |--------------------------------------------->|
   |                                              |
   |  2. SYN + ACK, SEQ = y, ACK = x + 1          |
   |<---------------------------------------------|
   |                                              |
   |  3. ACK, SEQ = x + 1, ACK = y + 1            |
   |--------------------------------------------->|
   |                                              |
   |          TCP connection established          |
```

Step-by-step interpretation:

1. **SYN from client:** the client sends a segment with the SYN flag and Sequence Number equal to ISN `x`. SYN announces the intent to open a connection and the starting point of the client's sending stream.
2. **SYN-ACK from server:** the server chooses its own ISN `y`, sends SYN with Sequence Number `y`, and sets ACK to `x + 1`. This ACK confirms the client's SYN.
3. **ACK from client:** the client sends ACK with Sequence Number `x + 1` and Acknowledgment Number `y + 1`, confirming the server's SYN.

After this step, both ends know the peer's ISN and can exchange data in both directions. Confirming SYN advances the next sequence number by one because SYN occupies one position in the sequence space.

### Example with Concrete Values

Suppose:

- Client ISN `x = 1000`.
- Server ISN `y = 5000`.

| Step | Direction | Flags | Sequence Number | Acknowledgment Number |
|---|---|---|---:|---:|
| 1 | Client → Server | SYN | 1000 | No acknowledgment meaning in the opening step |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 |
| 3 | Client → Server | ACK | 1001 | 5001 |

An ACK of 1001 means the server received the SYN with sequence number 1000 and is waiting for the next position from the client. Similarly, an ACK of 5001 in the final step confirms the server's SYN with sequence number 5000.

## 4. Why Do SYN and FIN Consume Sequence Numbers?

TCP manages data, SYN, and FIN within the same sequence number space. This rule allows acknowledgment and retransmission to use a unified ACK mechanism.

| Segment Component | Sequence Space Positions Consumed |
|---|---:|
| Each payload byte | 1 |
| SYN flag set | 1 |
| FIN flag set | 1 |
| Pure ACK flag | 0 |
| Other control flags, without data/SYN/FIN | 0 |

A general way to calculate the next sequence number after a segment is:

\[
\text{Next SEQ} = \text{SEQ} + \text{Payload Length} + \text{SYN} + \text{FIN}
\]

In this formula, SYN and FIN have value 1 if the corresponding flag is set, and 0 otherwise. The result is computed modulo `2^32`.

For example, a segment with `SEQ=1001`, carrying 200 payload bytes and no SYN/FIN, advances the next sequence number to 1201. If a segment has `SEQ=1201`, carries 50 payload bytes, and has the FIN flag set, the next position is 1252: 50 data bytes plus one position for FIN.

SYN does not normally accompany FIN in a regular segment. If SYN carries data in a mechanism such as TCP Fast Open, the first position of data follows the SYN position; the data portion continues consuming sequence numbers according to the actual byte count.

## 5. Acknowledgment Number Confirms the Next Expected Byte

When the ACK flag is set, the Acknowledgment Number field indicates **the next sequence number the ACK sender is expecting from the peer**. Thus, standard ACKs are cumulative: an ACK equal to `n` confirms that bytes with sequence numbers prior to `n` in the contiguous region have been received, and the receiver is waiting for byte `n`.

For example, if the receiver has contiguously received bytes 1001 through 1200, it can send an ACK equal to 1201. This ACK does not mean byte 1201 has been received; it is the next expected byte.

```text
Sender:     SEQ=1001, payload 200 bytes
            byte 1001 .............. byte 1200

Receiver:   ACK=1201
            "I have contiguously received up to 1200; the next byte I need is 1201"
```

If segments arrive out of order, the cumulative ACK typically continues pointing to the first missing position. For example, the receiver has bytes 1001–1100 and 1201–1300, but has not received 1101–1200. The regular ACK may still be 1101. When SACK is used, the receiver can additionally report data blocks received beyond that contiguous region.

ACK does not confirm that the application has read, processed, or saved the data to disk. It confirms data reception state at the TCP layer. If the application needs to know a business operation has completed, the application must provide an application-protocol response.

## 6. Sequence Number Wrap-Around Modulo 2³²

Sequence Number and Acknowledgment Number are 32-bit fields. When addition exceeds `2^32 - 1`, the value wraps back to 0. TCP processes sequence numbers modulo `2^32`, not treating 0 as an error or a new connection.

For example, if the next byte has sequence number `2^32 - 2` and the sender transmits 4 bytes, the bytes have sequence numbers respectively:

```text
4294967294
4294967295
0
1
```

After those 4 bytes, the next sequence number is 2. This is normal wrap-around behavior of a 32-bit field.

To compare sequence numbers correctly under wrap-around, TCP uses modular comparisons and relies on receive window limits. One cannot always use ordinary integer comparisons like “larger value means newer” across the entire 32-bit domain. Window rules ensure the active sequence space region remains small enough to distinguish ordering within the required range.

## 7. ISN, Retransmission, and Stale Segments

If the first SYN is lost, the client can retransmit the SYN after a timeout. The retransmission belongs to the same connection-opening attempt, so it reuses the ISN chosen for that SYN. If SYN-ACK is lost, the server can retransmit the corresponding SYN-ACK. Timeout and retransmission mechanisms allow the handshake to proceed when some segments are lost.

During data transfer, the Sequence Number enables the receiver to determine which bytes have arrived, which are missing, and which data is duplicate. If a segment is lost, the sender can retransmit the unacknowledged byte range. The receiver can discard or handle duplicate data based on the connection's sequence space state.

ISNs also help reduce the risk of mistaking an old segment from a previous connection for data in a new connection using the same address/port pair. However, TCP must combine multiple mechanisms:

- **Connection tuple:** source/destination IP addresses, source/destination ports, and protocol identify the TCP flow.
- **Sequence space and receive window:** help determine whether a segment falls within the valid sequence number range the receiver is expecting.
- **TIME_WAIT:** retains state after closing a connection for a duration defined by TCP rules, helping handle delayed segments and ensuring the final ACK can be resent if needed.

The ISN is not a permanent unique ID and does not replace the state rules mentioned above.

## 8. Security and Unpredictability of the ISN

If an ISN is predictable, an off-path attacker could attempt to spoof segments with a forged source address and a guessed sequence number. If the spoofed segment matches the connection state and receive window, it can affect the connection under certain conditions.

Therefore, modern TCP stacks need to generate unpredictable ISNs and avoid unsafe reuse. Algorithms typically use an internal secret combined with connection information and a time-varying component. The goal is to prevent outsiders from deducing a connection's ISN merely by observing other connections.

Several limitations to understand clearly:

- Unpredictable ISNs help mitigate one form of off-path TCP spoofing; they do not encrypt data.
- ISNs do not authenticate user or server identity like TLS or application authentication mechanisms.
- The TCP handshake does not by itself prevent all denial-of-service attacks. For example, a SYN flood exploits the server having to hold resources for incomplete connection-opening requests; that is a separate resource-management and attack-mitigation problem.
- Firewalls, TCP stacks, cookie mechanisms, or proxies can assist in mitigating risk, but they do not alter the fundamental meaning of Sequence Number and ACK.

## 9. Observing ISN and ACK with Wireshark

To see the ISN clearly, start capturing before opening a new TCP connection. In Wireshark, filter the initial SYNs with:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

This is typically the initiating SYN segment from one side. Next, filter SYN-ACKs:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 1
```

Open each packet and record the fields:

| Field | What to Observe |
|---|---|
| Source / Destination | Identifies the transmission direction of the segment |
| Sequence Number | ISN in the first SYN; sequence number of the next byte in data segments |
| Acknowledgment Number | Next byte the ACK sender is expecting from the peer |
| Flags | Distinguishes SYN, SYN-ACK, ACK, FIN, and RST |
| TCP Segment Len | Number of TCP payload bytes Wireshark determines for the segment |

### Relative Sequence Numbers in Wireshark

Wireshark typically enables **Relative Sequence Numbers** mode to make displayed numbers easier to read. Instead of showing the 32-bit ISN value, the tool may display relative numbers starting near 0 for each direction. Thus, you may see SYN with `Seq=0`, SYN-ACK with `Seq=0`, and ACK confirming `Ack=1`, even though the raw values on the wire differ.

This is a display convenience, not the actual value sent in the TCP header. When needing to cross-reference raw bytes, check the Relative Sequence Numbers option under TCP preferences or view the raw sequence number field provided by your Wireshark version.

An observation procedure:

1. Start capturing before creating a new connection.
2. Open a TCP connection to a test service.
3. Locate the first SYN and record the initiator's ISN.
4. Locate the SYN-ACK in the same stream, verify the other side's ISN, and check that ACK equals the initiator's ISN plus one.
5. Locate the third ACK, verify ACK equals the server's ISN plus one.
6. Observe the next data segment to confirm the sequence number starts after SYN.

If the capture begins after the handshake has completed, you cannot reliably recover both initial ISNs solely from the existing data segments, unless the capture or tool preserved sufficient prior context.

## 10. Example Analysis of a TCP Stream

Suppose Wireshark displays relative numbers and a connection has the following segments:

| Packet | Direction | Flags | Relative Seq | Relative Ack | Payload |
|---|---|---|---:|---:|---:|
| 1 | Client → Server | SYN | 0 | — | 0 bytes |
| 2 | Server → Client | SYN, ACK | 0 | 1 | 0 bytes |
| 3 | Client → Server | ACK | 1 | 1 | 0 bytes |
| 4 | Client → Server | ACK, PSH | 1 | 1 | 300 bytes |
| 5 | Server → Client | ACK | 1 | 301 | 0 bytes |

Explanation:

- Packet 1 uses relative sequence number 0 for the client's SYN. SYN occupies one position.
- Packet 2 uses relative sequence number 0 for the server's SYN and ACK 1 to acknowledge the client's SYN.
- Packet 3 acknowledges the server's SYN with ACK 1; the client's sequence number has advanced to 1.
- Packet 4 sends 300 bytes starting at sequence 1. The last byte is 300, so the next expected byte is 301.
- Packet 5 has ACK 301, meaning the server has contiguously received up to byte 300 and is waiting for byte 301 from the client.

The example shows that SYN consumes one sequence number before the first data byte is sent. ACK confirms the next byte needed, not the last byte received.

## 11. Common Misconceptions

- **“Sequence Number counts the number of segments.”** Incorrect. TCP numbers bytes in the stream; a single segment can carry many bytes and advance the sequence number by the payload length.
- **“Both TCP ends use the same ISN.”** Incorrect. Each end selects its own ISN for the data direction it sends.
- **“ACK=1001 means byte 1001 was received.”** ACK=1001 typically means byte 1001 is the next expected byte; preceding bytes in the contiguous range have been acknowledged.
- **“SYN carries no payload so it does not affect Sequence Number.”** Incorrect. SYN consumes one sequence space position even without a payload.
- **“A pure ACK increments the sequence number.”** No. A pure ACK consumes no sequence space; payload, SYN, and FIN advance the sequence number.
- **“ISN is a permanent connection identifier.”** No. ISN is the starting point of the sequence space for one direction in one connection; the connection is also identified by its tuple and TCP state.
- **“Sequence Number cannot wrap back to 0.”** It can. The 32-bit field wraps modulo `2^32`.
- **“Wireshark showing Seq=0 means 0 was sent on the wire.”** Not necessarily. The tool often displays relative numbers; inspect the raw value if you need the on-the-wire number.
- **“ACK proves the application has processed the data.”** No. ACK confirms TCP received the data according to sequence space; the application may not have read or processed it yet.

## 12. Hands-On Exercises

1. **Calculate handshake ACK:** pick any SYN with an ISN in a capture. Calculate the expected ACK value of the SYN-ACK and compare with the actual packet.
2. **Calculate sequence number after payload:** pick a segment with a payload of length `N` bytes. Compute the next sequence number using `SEQ + N`, also accounting for SYN/FIN if flags are set.
3. **Observe two independent directions:** identify the client and server ISNs. Explain why they do not need to match and why each direction has its own sequence space.
4. **Compare relative and raw:** toggle Relative Sequence Numbers in Wireshark preferences and compare the display of the same stream.
5. **Observe retransmission:** in a controlled lab, induce segment loss or use an existing capture showing retransmission. Check which sequence number range the retransmitted segment uses and how ACK changes.
6. **Calculate wrap-around:** take a sequence number near `2^32 - 1`, add a payload byte count, and determine the value after wrap-around.

Only capture packets and test on devices or networks you are authorized to observe. When recording results, clearly state whether numbers shown are relative or raw, the transmission direction, and the payload length.

## 13. Mastery Check

Before moving on to in-depth ACK and retransmission mechanisms, answer for yourself:

- [ ] What is an ISN, and for which direction does each TCP endpoint select an ISN?
- [ ] Why does Sequence Number count bytes instead of segments?
- [ ] How do the three steps SYN, SYN-ACK, and ACK exchange the two ISNs?
- [ ] Why does ACK in SYN-ACK equal the client's ISN plus one?
- [ ] Which byte does Acknowledgment Number represent as expected?
- [ ] How much does a 200-byte payload advance the sequence space?
- [ ] How many sequence space positions do SYN and FIN consume?
- [ ] Why must 32-bit sequence numbers be computed modulo `2^32`?
- [ ] Which risk does an unpredictable ISN reduce, and what guarantees does it not provide?
- [ ] How do you distinguish relative sequence numbers from raw sequence numbers in Wireshark?

You have mastered this topic when you can read a handshake, identify the independent ISNs of both ends, correctly compute the next ACK, and explain how sequence space tracks data bytes throughout a connection's lifecycle.

## Terms to Remember

| Term | Meaning |
|---|---|
| Sequence Number | Sequence number of the first byte in the segment's TCP payload; SYN/FIN also consume a position in the sequence space |
| Initial Sequence Number (ISN) | Initial sequence number chosen by a TCP endpoint for the data direction it sends |
| Acknowledgment Number | The next sequence number the ACK sender expects from the peer |
| Sequence space | The 32-bit number space used to number bytes, computed modulo `2^32` |
| SYN | Flag to open a connection and synchronize initial sequence numbers; consumes one position |
| FIN | Flag to end the sending direction; consumes one position |
| Cumulative ACK | ACK confirming a contiguous range of received bytes and indicating the next byte awaited |
| Retransmission | Resending unacknowledged data or lost control segments |
| Relative Sequence Number | Tool display mode showing relative sequence numbers to make reading a stream easier |
| TIME_WAIT | TCP state after closing a connection that helps handle delayed segments and the final ACK |
