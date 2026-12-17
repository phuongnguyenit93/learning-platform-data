# Forward Error Correction and Capacity Trade-offs

UDP sends independent datagrams and does not automatically retransmit lost packets. For some real-time applications, waiting for the sender to time out and retransmit makes data arrive too late to be useful. **Forward Error Correction (FEC)** partially solves this by sending redundant data that lets the receiver recover original data when some packets are lost or corrupted.

FEC trades extra bandwidth and processing capacity for recovery capability without requiring a round trip to request resends. Greater redundancy generally improves recovery capability, but transmission costs also rise. Therefore, choose FEC based on packet loss rate, deadlines, message size, and tolerable latency.

## 1. What is FEC?

FEC is a technique that encodes original data together with redundant data (redundancy) so the receiver can recover some missing data without immediately asking the sender to retransmit. The sender generates data packets plus one or more error-correction/parity packets computed over that data group.

As a simple example, suppose the sender has three data blocks `A`, `B`, `C`. It sends an additional parity block:

```text
Data packets:   A       B       C
Parity packet:  P = A XOR B XOR C
```

If the receiver gets `A`, `B`, and `P` while losing `C`, it can recover:

```text
C = P XOR A XOR B
```

This illustrates simple XOR parity over equal-length blocks. Practical FEC typically uses block codes or more advanced erasure codes capable of recovering multiple lost packets depending on parity count and code structure.

## 2. How does FEC differ from retransmission?

Retransmission relies on feedback: the receiver or protocol detects missing data, sends ACK/NACK, or the sender times out and resends the packet. FEC sends redundant data proactively from the start so the receiver can recover on its own.

| Criterion | Retransmission (ARQ) | Forward Error Correction (FEC) |
| --- | --- | --- |
| Recovery method | Resends missing/corrupt packets after detection | Sends redundant data so receiver reconstructs lost data |
| Requires feedback? | Usually needs ACK/NACK or sender timeout | No feedback needed for basic FEC recovery |
| Latency | Must wait at least one feedback round trip plus resend | Can recover once enough redundant data arrives, though may wait for a group |
| Bandwidth | Extra cost only on retransmission | Steady overhead for parity/FEC packets |
| Best suited for | Data still valuable after waiting and retryable | Strict deadlines or paths with frequent packet loss |
| Limitation | Retries may fail or arrive too late | Can only recover within code limits and lost packet count |

The two approaches can be combined. A system can use FEC to recover common losses quickly, then fall back to bounded retransmission for remaining gaps if the data is still within its deadline.

## 3. Packet-group FEC

A common organization groups `k` data packets and generates `r` error-correction packets. In total, the sender transmits `k+r` packets. If the code can recover any `r` lost packets within the group, the receiver reconstructs the original data as long as losses stay within that bound.

```text
One FEC group:

  D0   D1   D2   D3   D4       <- 5 data packets (k=5)
   \    |    |    |   /
    \   |    |    |  /
     +--+----+----+-+----> Encoder
                         |
                         +--> P0
                         +--> P1       <- 2 parity packets (r=2)

Total sent: 7 packets; parity overhead = 2 packets.
```

With a `k=5, r=2` code capable of recovering up to two lost packets per group, the receiver recovers if one or two data/parity packets are lost according to the code's properties. If more than the limit are lost, recovery may fail.

Not all FEC codes can recover every arbitrary combination of `r` lost packets. Exact recovery power depends on the code type, parity construction, symbol size, and loss pattern. When using a specific library or protocol, verify the exact guarantees of the code rather than inferring them solely from `k` and `r`.

## 4. Calculating overhead and capacity cost

FEC increases transmitted bytes. Given `k` data packets and `r` parity packets of equal size, total packets equal `k+r`.

Parity overhead relative to original data:

\[
\text{Overhead} = \frac{r}{k} \times 100\%
\]

Ratio of total transmitted capacity to original data:

\[
\text{Expansion ratio} = \frac{k+r}{k}
\]

Example with `k=8`, `r=2`:

- Original data: 8 packets.
- Parity: 2 packets.
- Total transmitted: 10 packets.
- Parity overhead: `2/8 = 25%`.
- Expansion ratio: `10/8 = 1.25`, meaning transmitted volume is 125% of original data.

If each data packet carries a 1,000-byte payload, the sender transmits 8,000 bytes of original data and 2,000 bytes of parity, excluding UDP/IP headers, application framing, and other overhead. Over bandwidth-constrained links, FEC must be counted inside the overall sending rate budget.

## 5. Choosing FEC ratios based on packet loss

No single FEC ratio fits every network. When loss is low and burst losses are rare, minimal parity may suffice. When loss is high or occurs in bursts, stronger codes or interleaving are needed to spread errors.

| Network/application condition | Consideration |
| --- | --- |
| Low, stable packet loss | Minimal overhead; evaluate whether FEC justifies the cost |
| Moderate random packet loss | Small-group FEC or code matched to measured loss rate |
| Burst loss (consecutive packets dropped) | Interleaving or burst-tolerant codes; tiny groups may not suffice |
| Ample bandwidth, strict deadlines | Higher redundancy to reduce reliance on retransmission |
| Constrained bandwidth | Lower parity, adapt bitrate, or protect only high-priority messages |
| Time-varying loss | Estimate loss over sliding windows and adapt FEC within bounds |

Observed loss rate at sender/receiver is only part of the picture. Distinguish random loss from burst loss, measure per flow and over time, and monitor RTT, jitter, throughput, and deadline misses.

## 6. Burst loss and interleaving

An FEC code may recover isolated losses well yet perform poorly when many consecutive packets are lost. **Interleaving** changes the transmission order of symbols or packets across multiple groups so a burst loss turns into scattered losses across individual code groups.

For example, instead of transmitting each group's packets contiguously, the sender interleaves across groups:

```text
Without interleaving:
  A0 A1 A2 A3 | B0 B1 B2 B3 | C0 C1 C2 C3
  A burst loss can wipe out multiple packets in the same group.

With interleaving:
  A0 B0 C0 | A1 B1 C1 | A2 B2 C2 | A3 B3 C3
  A burst loss is spread across multiple groups.
```

Interleaving improves burst-loss resilience but generally requires more buffering and longer wait times to reorder data. That is a direct latency trade-off. For real-time applications, interleave depth must stay within the playout or delivery deadline.

## 7. Group size and recovery latency

Group-based FEC usually needs enough data to encode and enough received packets to decode. Larger groups can improve overhead efficiency or error correction power, but the receiver may have to wait longer to collect enough packets.

Factors affecting latency:

- **Group size (`k`):** larger groups can take longer to gather packets.
- **Parity count (`r`):** more parity increases capacity usage yet may allow earlier decoding depending on the code.
- **Packet pacing:** sending cadence affects how long a group takes to complete.
- **Interleaving depth:** deeper interleaving typically requires longer buffering.
- **Decoder cost:** more complex codes consume more CPU and processing time.
- **Playout deadline:** data must be ready before the application needs it.

A real-time receiver can enforce a per-group deadline. If too many symbols are still missing at the deadline, it should drop the group or apply concealment rather than waiting indefinitely.

## 8. Simple XOR parity example

The Python snippet below illustrates a single XOR parity block across three equal-sized byte blocks. It can recover at most one lost block out of the three data blocks when parity and the other two blocks are available.

```python
def xor_bytes(*blocks):
    if not blocks:
        return b""
    size = len(blocks[0])
    if any(len(block) != size for block in blocks):
        raise ValueError("All blocks must have the same length")

    result = bytearray(size)
    for block in blocks:
        for index, value in enumerate(block):
            result[index] ^= value
    return bytes(result)

data_a = b"ABCD"
data_b = b"EFGH"
data_c = b"IJKL"

parity = xor_bytes(data_a, data_b, data_c)

# Suppose data_c is lost; receiver has A, B, and parity.
recovered_c = xor_bytes(parity, data_a, data_b)
assert recovered_c == data_c
```

In this example, each parity byte is the XOR of the corresponding bytes in the three blocks. Because `X XOR X = 0` and `X XOR 0 = X`, the receiver recovers the missing block. If two data blocks are lost, a single XOR parity block lacks enough information to recover both.

This example omits packet headers, sequence/group IDs, checksums, authentication, and UDP parity transport. A real protocol must attach a group ID and symbol index to each datagram so the receiver knows which group each block belongs to.

## 9. Combining FEC and retransmission (Hybrid ARQ)

FEC and retransmission are not mutually exclusive. A system can transmit initial parity to repair common losses; if the receiver still cannot decode, it can send a NACK or request retransmission for remaining missing symbols before the deadline.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Data symbols D0..D7
    S->>R: Parity P0, P1
    Note over R: One symbol lost; FEC recovers successfully
    R-->>S: ACK group decoded
    Note over S,R: If losses exceed FEC capability:
    R-->>S: NACK missing symbols
    S->>R: Retransmit missing symbols (if deadline remains)
```

This pattern is often referred to as hybrid FEC/ARQ or hybrid ARQ in applicable systems. Over UDP, the application or upper protocol must define ACK/NACKs, group IDs, retry budgets, and duplicate suppression. Retransmission only helps when the data retains value after the round-trip time.

## 10. FEC does not replace congestion control

Parity is extra traffic. If a sender increases FEC without adjusting total sending rate, it can worsen network congestion, trigger additional packet loss, and create a feedback loop of rising redundancy and rising loss.

UDP applications transmitting over the Internet must count both original data and parity inside their sending rate. Make sure to:

- Bound total rate (`data + parity + retry`).
- Use pacing to avoid bursts.
- Lower bitrate or sending rate when congestion signals appear.
- Adjust redundancy within the allocated bandwidth budget.
- Never crank up FEC unboundedly to compensate for an overloaded link.

FEC handles packet-loss recovery; congestion control manages network load. The two complement each other but do not substitute for one another.

## 11. Choosing FEC vs. retransmission by workload

| Application | FEC considerations | Retransmission considerations |
| --- | --- | --- |
| Real-time voice/video | Recovers lost packets without waiting for RTT; size redundancy to playout deadline | Retry only if deadline permits and protocol supports it |
| Real-time games | Can protect critical data; stale state is usually superseded | Usually drop stale updates; retry critical commands by ID/deadline |
| Telemetry | Useful when batching data and gaps must be minimized | Can resend missing batches while data remains useful |
| File transfer | Can reduce round trips on high-loss links | Selective retry of missing blocks is usually efficient when latency is less strict |
| Control commands | FEC does not replace result ACKs and deduplication | Bounded ACK/retry with idempotency is usually more important |

If data must arrive completely and in order, use a reliable protocol suited to the job. Do not merely bolt FEC onto UDP and assume you have TCP-equivalent semantics.

## 12. Observing FEC and packet loss in practice

Packet captures reveal which data/parity datagrams crossed the capture point, but cannot show whether the receiver decoded them successfully. Application protocols should emit telemetry for:

- Group ID, data symbol count, and parity symbol count.
- Received symbols, lost symbols, and recovered symbols.
- Group decode success/failure rate.
- Time from first symbol arrival to decode completion.
- NACK/retransmission counts and retries arriving past deadline.
- Total bitrate across data, parity, and retransmissions.

Wireshark can filter UDP traffic on a port:

```text
udp.port == 9001
```

On Linux, capture traffic for analysis:

```bash
sudo tcpdump -nn -i any 'udp port 9001' -w fec-traffic.pcap
```

If payloads contain an application-defined FEC header, decode it or use a suitable Wireshark dissector to inspect group ID, symbol index, and packet type. If payloads are encrypted, rely on application logs/telemetry to evaluate decode outcomes.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Picking parity ratio without measuring loss | Wastes bandwidth or fails to recover | Measure random loss and burst loss over time |
| Using single XOR parity expecting multi-packet recovery | Insufficient information to reconstruct | Choose a code able to repair the expected lost symbol count |
| Overly large groups for real-time apps | Waiting for full group inflates latency | Shrink group size or tune deadlines/buffers |
| Missing group ID/symbol index | Receiver cannot tell which data parity protects | Define application headers and validate sequences |
| Increasing FEC traffic when network is congested | Increases loss and congestion | Cap total bitrate, pace sends, and respond to congestion |
| Waiting for retransmission past deadline | Data arrives too late to be used | Drop expired packets or use FEC/concealment |
| Skipping authentication on parity packets | Spoofed packets can corrupt decoding | Authenticate source and integrity of data groups |

## 14. Key takeaways

- FEC adds redundant data so receivers can recover some lost packets without waiting for retransmission.
- Overhead grows with parity packets; with `k` data and `r` parity, parity overhead relative to data is `r/k`.
- Recovery capacity depends on code type and lost symbol count; simple XOR parity only illustrates repairing one missing block.
- Burst loss may require interleaving or burst-capable codes, though interleaving increases buffering and latency.
- Large FEC groups can improve coding efficiency but force receivers to wait longer.
- FEC can combine with ACK/NACK and retransmission when data still has remaining deadline.
- FEC does not replace congestion control; parity must be included in the sending rate.
- Tune FEC based on loss pattern, deadlines, bandwidth, CPU, and the cost of message loss.
- In production, track decode success, recovered symbols, latency, retries, and total bitrate rather than counting packet loss alone.
