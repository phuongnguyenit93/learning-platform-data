# SYN and FIN Occupy Sequence Space

TCP numbers data by **bytes in the stream**, not by individual packets. In addition to data bytes, the two control flags `SYN` and `FIN` also each occupy one position in the *sequence space*. This rule enables TCP to acknowledge connection setup and termination for each direction using the same sequence number and acknowledgment number mechanism.

The key takeaway is that `SYN` uses one sequence number to mark the start of the stream; the first data byte after SYN takes the next sequence number. `FIN` marks the end position after the last data byte and also occupies one sequence number. Therefore, an ACK acknowledging SYN or FIN typically increments by one, even when the segment carries no application data.

## 1. Sequence Numbers Count Bytes, Not Segments

Each direction of a TCP connection has its own sequence space. The sequence number in a segment indicates the position of the first byte in the data portion; if the segment carries SYN, that number is the Initial Sequence Number (ISN). TCP uses sequence numbers to reassemble data in order, detect duplicate data, and determine which parts have been acknowledged.

For example, if a segment has:

```text
Sequence Number = 1000
TCP payload length = 500 bytes
```

then the segment carries bytes numbered from 1000 to 1499. The next byte the receiver expects is 1500, so the cumulative ACK can be `1500`.

```text
Sequence space in one direction

1000                       1499 1500
  |--------------------------|   |
        500 bytes of data        Next expected
                                 byte
```

TCP does not require each application `send()` call to create exactly one segment. One send may be split into multiple segments, and multiple sends may be coalesced into one segment. Sequence numbers still count bytes contiguously in the stream, so API call boundaries do not dictate numbering.

## 2. SYN Occupies One Position in the Sequence Space

When an endpoint sends SYN to open a connection, the Sequence Number field carries that endpoint's ISN. SYN consumes one position in the sequence space even though it contains no application data bytes. Consequently, the first byte sent after SYN starts at `ISN + 1`.

Suppose the client chooses `ISN = 1000`:

```text
Client -> Server
  SYN: Seq = 1000

Server -> Client
  SYN-ACK: Ack = 1001

Client -> Server
  ACK: Seq = 1001
```

The SYN-ACK acknowledges the client's SYN with `Ack = 1001`, meaning the server has received the SYN position 1000 and is waiting for the next byte or position 1001. If the client sends data immediately after the handshake, its first data starts at sequence number 1001.

### Three-Way Handshake with Two ISNs

The client and server choose their ISNs independently. Suppose the client chooses `x = 1000` and the server chooses `y = 7000`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = 1000
    S-->>C: SYN-ACK, Seq = 7000, Ack = 1001
    C->>S: ACK, Seq = 1001, Ack = 7001
    Note over C,S: Both data directions start after their respective ISNs
```

The two sequence number and acknowledgment number fields belong to two different directions:

- `Seq = 1000` in the client's SYN belongs to the client-to-server sequence space.
- `Ack = 1001` in the SYN-ACK acknowledges the client-to-server sequence space.
- `Seq = 7000` in the SYN-ACK belongs to the server-to-client sequence space.
- `Ack = 7001` in the final ACK acknowledges the server's SYN.

Do not add sequence numbers from the two directions together. Each endpoint tracks its own sending sequence numbers and uses ACK to acknowledge data from the other endpoint.

## 3. Data Sent After SYN Starts at ISN Plus One

After SYN has occupied one position, the first payload starts at the next sequence number. If the client has `ISN = 1000` and sends 300 bytes of data after the handshake, that byte range is 1001–1300. The next byte that can be sent will be 1301.

| Event in client-to-server direction | Sequence number | Positions consumed |
|---|---:|---:|
| SYN | 1000 | 1 |
| 300 bytes of data | 1001–1300 | 300 |
| Next byte | 1301 | Not yet sent |

In some mechanisms such as TCP Fast Open, a SYN segment can carry application data. In that case, SYN still occupies one position; the data accompanying SYN starts at `ISN + 1`. If SYN carries 20 bytes of data with ISN 1000, the data bytes are numbered 1001–1020 and the next position after the data is 1021.

This shows you should not assume a segment with the SYN flag always has a payload of 0. You need to read the flags, sequence number, and payload length in the capture.

## 4. FIN Occupies One Position After the Last Data Byte

When an endpoint has no more data to send in one direction, TCP sends FIN. FIN is placed after the last data byte in the sequence space and consumes one position. If there is no new data, the FIN's sequence number is the next sequence number the sender is at.

For example, the client sent 300 bytes starting at 1001, meaning the last byte is 1300. If the client closes its sending direction immediately afterward, FIN has `Sequence Number = 1301`:

```text
Client -> Server
  SYN:  Seq = 1000
  Data: Seq = 1001, Length = 300  (bytes 1001 to 1300)
  FIN:  Seq = 1301

Server -> Client
  ACK:  Ack = 1302
```

The ACK `1302` acknowledges both the data up through byte 1300 and the FIN at position 1301. If FIN arrives in order, the receiver has received the entire contiguous sequence space through FIN and is waiting for the next position, 1302.

FIN is not an application data byte. It is a control position in the sequence space, so it does not increase the number of TCP payload bytes read by the application.

## 5. A Segment Can Carry Data and FIN Simultaneously

FIN can be sent in the same segment as the last data bytes. In that case, the segment's Sequence Number indicates the position of the first data byte; FIN occupies the position immediately after the entire payload.

Suppose a segment has:

```text
Sequence Number = 2000
TCP payload length = 100 bytes
Flags = FIN, ACK
```

The payload carries bytes 2000–2099. FIN occupies position 2100. If the entire segment is received contiguously, the next ACK is `2101`.

\[
\text{Next ACK} = \text{Seq} + \text{Payload Length} + 1_{FIN}
\]

Where `1_FIN` is 1 if the FIN flag is set, and 0 otherwise. If a segment also has SYN, SYN is counted at the start of the sequence space according to its own rule; a normal segment does not simultaneously use SYN and FIN for an established connection stream.

For a data-only segment without SYN or FIN, the next sequence number is:

\[
\text{Next Seq} = \text{Seq} + \text{Payload Length}
\]

These two formulas help you quickly read sequence numbers and ACKs in captures without confusing payload length with consumed positions.

## 6. ACK Acknowledges Both Data Bytes and SYN/FIN Positions

A *cumulative acknowledgment* typically indicates the next byte or sequence space position the receiver expects. When the ACK advances, it acknowledges all contiguous data prior to that position, including SYN or FIN if those flags lie within the received sequence space.

Example in the client-to-server direction:

| Contiguously received | Next ACK |
|---|---:|
| SYN at 1000 | 1001 |
| SYN 1000 and data 1001–1300 | 1301 |
| SYN, data through 1300, and FIN at 1301 | 1302 |

The ACK in a segment is acknowledgment information for the opposite direction. For instance, ACK `1302` sent by the server acknowledges the data and FIN sent by the client; it says nothing about the data bytes the server is sending toward the client. To read the server-to-client direction, you must track the server's own sequence numbers.

If a data chunk is lost or arrives out of order, the cumulative ACK typically does not advance past the gap. For example, if the receiver has bytes 1001–1100 but is missing 1101–1200, the ACK continues indicating byte 1101 as the expected position, even if subsequent bytes have arrived. Only when the gap is filled can the ACK advance.

## 7. Retransmission Does Not Assign a New Sequence Number

If SYN, data, or FIN is lost, TCP can retransmit the unacknowledged portion of sequence space. The retransmission represents the same position in the stream and typically keeps the same sequence number rather than creating a new number range.

For example, the client sends FIN with `Seq = 1301`, but the ACK for FIN is lost. The client can retransmit FIN at the same position `1301`. Upon receiving the duplicate FIN, the server can resend ACK `1302`.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>S: FIN, Seq = 1301
    S-->>N: ACK, Ack = 1302
    Note over N: ACK is lost
    C->>S: Retransmitted FIN, Seq = 1301
    S-->>C: Retransmitted ACK, Ack = 1302
```

Repeating the same sequence number allows TCP to recognize duplicate data or control flags. The receiver does not re-deliver already-received bytes to the application as new data; it processes the segment according to state and sequence space position and sends the appropriate ACK.

## 8. Sequence Space Wraps Around Modulo 2³²

Sequence Number and Acknowledgment Number are 32-bit fields. After the maximum value `2^32 - 1`, sequence numbers wrap around back to 0. Sequence number addition must be understood modulo `2^32`:

\[
\text{Next Seq} = (\text{Seq} + \text{Length} + \text{Control}) \bmod 2^{32}
\]

`Control` is the number of positions consumed by SYN and/or FIN. For a normal TCP segment, each SYN or FIN flag contributes one position if set.

For example, if a segment has sequence number `2^32 - 2` and carries 4 bytes of data, the sequence space crosses the wrap-around point. The resulting sequence number after addition no longer increases like an unbounded integer. TCP uses modular sequence number comparison and window limits to distinguish new data from old data.

When viewing Wireshark, sequence numbers are usually displayed in relative form for easier tracking, starting at 0 or a convenient stream baseline. You can enable absolute sequence number display in TCP preferences if you need to cross-check raw values. Do not compare relative sequence numbers of two different streams as if they share a common origin.

## 9. How to Read Sequence Numbers and ACKs in Wireshark

When selecting a TCP packet in Wireshark, expand the **Transmission Control Protocol** section and observe:

- `Sequence Number`: the starting position of the segment in the sending sequence space.
- `Acknowledgment Number`: the next position the ACK sender expects in the reverse direction, when the ACK flag is set.
- `TCP Segment Len` or `tcp.len`: the number of TCP payload bytes in the segment.
- `Flags`: check SYN and FIN to see whether the segment consumes an extra control position.
- `Next Sequence Number`: if decoded by Wireshark, this is the next position after payload and sequence-consuming flags.

Some useful display filters:

```text
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
```

For example, if a segment has `Seq = 1001`, `tcp.len = 300`, and no SYN or FIN, the next position is 1301. If the next segment has FIN at `Seq = 1301`, the ACK after contiguously receiving FIN will be 1302.

Wireshark may display relative sequence numbers per stream. When comparing two captures or comparing against OS logs, check whether the tool is using relative sequence numbers or raw sequence numbers.

## 10. Inspecting with tcpdump

On Linux, you can capture packets of a connection and view sequence numbers and TCP flags:

```bash
# Capture TCP packets on port 443
sudo tcpdump -ni eth0 -s 0 -w sequence-check.pcap 'tcp port 443'

# Read the file and request absolute sequence numbers
tcpdump -nn -S -vv -r sequence-check.pcap
```

The `-S` option instructs tcpdump to display absolute sequence numbers instead of relative ones. Replace `eth0` with the actual interface. If you need exact analysis of ACKs and SYN/FIN flags, you can open the pcap file in Wireshark to view each decoded field.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Sequence numbers count packets | TCP numbers data bytes in the stream; SYN and FIN also each occupy one position. |
| SYN has no payload so it does not affect ACK | SYN consumes one position, so the ACK acknowledging SYN is ISN plus one. |
| FIN carries no data so it has no sequence number of its own | FIN sits at the position immediately after the last data and consumes one position. |
| ACK acknowledges the number of packets received | Cumulative ACK acknowledges contiguous sequence space up to the next expected position. |
| Retransmitted segments are assigned new sequence numbers | Retransmissions reuse the sequence space position of the data or flag needing acknowledgment. |
| Sequence numbers in both directions share one sequence | Each TCP direction has an independent ISN and sequence space. |
| FIN is always a separate segment with no payload | FIN can accompany the final data; FIN's position sits after the payload. |

## 12. Self-Check

1. **The client sends SYN with `Seq = 5000`.** The server acknowledges with `Ack = 5001` because SYN consumes one position.
2. **After SYN, the client sends 200 bytes starting at `Seq = 5001`.** The last byte is 5200 and the next position is 5201.
3. **The client sends FIN after that data.** FIN has `Seq = 5201`; the ACK acknowledging FIN in order is 5202.
4. **A segment has `Seq = 900`, 50 bytes of payload, and the FIN flag.** The payload occupies 900–949, FIN occupies 950, so the next ACK is 951 if received contiguously.
5. **The ACK for FIN is lost and FIN is retransmitted.** The retransmitted FIN still uses the old sequence number; the receiver can resend the same ACK.
6. **The two TCP directions have different ISNs.** Sequence numbers and ACKs must be analyzed per their respective send direction, without mixing the two sequences.
7. **A segment has a sequence number near `2^32 - 1`.** Addition must wrap around modulo `2^32`, not treat sequence numbers as unbounded integers.

When calculating the next ACK, start from the segment's sequence number, add the payload byte count, and then add one for each SYN or FIN flag that consumes sequence space. Track each direction separately and remember the 32-bit wrap-around. This rule explains why a SYN or FIN carrying no application bytes still advances the ACK number.
