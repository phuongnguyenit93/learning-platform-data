# Sequence Number Wrap-Around and Comparison in Circular Space

TCP uses 32-bit Sequence Number and Acknowledgment Number fields to number bytes in each direction of the data stream. Because the fields are only 32 bits wide, the maximum value is `2^32 - 1`; afterward, the sequence number wraps back to 0. This is an intentional **wrap-around**, not a connection error.

The tricky part is that TCP sequence numbers lie on a circle, not on an endlessly increasing integer line. When comparing two numbers near the wrap-around point, ordinary integer comparison can yield the opposite result. TCP uses modulo `2^32` circular arithmetic and active window size limits to determine which bytes are older, newer, or within the valid receive range.

After this lesson, you will be able to:

- Explain why Sequence Numbers and ACKs wrap around modulo `2^32`.
- Calculate the next sequence number when a segment crosses the `0xFFFFFFFF` boundary.
- Compare two sequence numbers near the wrap-around point without using ordinary integer comparison.
- Explain the `2^31` half-space rule and the case where two numbers are exactly half a circle apart.
- Check whether a sequence number falls inside the receive window when the window crosses the wrap-around point.
- Analyze cumulative ACKs, retransmissions, and out-of-order data across wrap-around.
- Observe relative sequence numbers and raw sequence numbers in Wireshark.

## 1. The 32-Bit Sequence Number Space

Sequence Number and Acknowledgment Number in the TCP header are 32-bit unsigned integers. They have `2^32` distinct values, from 0 to `4,294,967,295` (equivalent to `0x00000000` through `0xFFFFFFFF`).

When a sequence number needs to advance, TCP calculates modulo `2^32`:

\[
\text{next} = (\text{current} + \text{amount}) \bmod 2^{32}
\]

For example, if the current sequence number is `2^32 - 2` and needs to advance by 4 positions, the result is 2. The values stepped through in order are:

```text
... 4294967293
    4294967294
    4294967295
    0
    1
    2
    3 ...
```

There is no data gap when the sequence number wraps back to 0. The byte immediately following `0xFFFFFFFF` is the byte with sequence number `0x00000000`.

### Sequence Numbers Count Bytes, Not Packets

If a TCP segment carries 1,000 bytes of payload, the sequence space advances by 1,000 positions. If the segment carries SYN or FIN, each of these flags consumes one additional position; pure ACK does not consume sequence space.

The next sequence number after a segment can be calculated by:

\[
\text{Next SEQ} = (\text{SEQ} + \text{Payload Length} + \text{SYN} + \text{FIN}) \bmod 2^{32}
\]

Where SYN and FIN take the value 1 if the respective flag is set, and 0 otherwise. This formula helps verify both data and control segments.

Example: a segment has `SEQ=0xFFFFFFFC`, an 8-byte payload, and no SYN/FIN. The bytes carry sequence numbers `0xFFFFFFFC`, `0xFFFFFFFD`, `0xFFFFFFFE`, `0xFFFFFFFF`, `0`, `1`, `2`, `3`; the next sequence number is `4`.

## 2. Why Does Ordinary Comparison Fail?

On an integer number line, we normally say a larger number is newer. This no longer holds true when sequence numbers wrap around. Suppose:

- An old byte has sequence number `0xFFFFFFFE`.
- The subsequent new byte after wrap-around has sequence number `0x00000002`.

As unsigned integers, `0x00000002` is smaller than `0xFFFFFFFE`. Yet on the TCP stream, `0x00000002` is only 4 positions ahead of `0xFFFFFFFE`. If you used ordinary integer comparison, you would conclude the reverse order.

Imagine sequence numbers lying on a circle:

```text
                 0x00000000
                       |
          0xFFFFFFFF   |   0x00000001
                 \     |     /
                  \    |    /
                   \   |   /
                   (circle)
                   /       \
                  /         \
       0xFFFFFFFE             0x00000002
```

Relative position on the circle is what determines order. To compare properly, you must know which active region the two values being compared belong to and whether the distance between them is less than half the circle.

## 3. The Half-Space Rule: `2^31`

For a 32-bit number space, half of the circle has length:

\[
2^{31} = 2,147,483,648
\]

If two sequence numbers differ by less than half the circle, you can determine which number precedes the other along the forward direction of the sequence space. If the distance is exactly `2^31`, the two numbers sit directly opposite each other on the circle; from those two values alone, you cannot determine which direction is older. This case is called the **ambiguous half-range**.

Given two numbers `a` and `b`, compute the circular difference:

\[
d = (a - b) \bmod 2^{32}
\]

Interpretation under the condition that the actual distance is less than half the space:

| Value of `d` | Interpretation |
|---|---|
| `0` | `a` and `b` are equal |
| `1` to `2^31 - 1` | `a` comes after `b` in the sequence space |
| `2^31` | Order cannot be determined from these two numbers alone |
| `2^31 + 1` to `2^32 - 1` | `a` comes before `b` in the sequence space |

This is the circular sequence number comparison rule. It is meaningful only when the values being examined belong to the same TCP stream and the distance being compared lies within protocol-bounded limits. Never use it to compare sequence numbers of two different connections.

### Example Comparing Across the Wrap-Around Point

Consider `a = 0xFFFFFFFE` and `b = 0x00000002`:

\[
(a-b) \bmod 2^{32} = 2^{32} - 4
\]

The difference lies in the upper half of the circle, so `a` comes before `b`. Conversely:

\[
(b-a) \bmod 2^{32} = 4
\]

A difference of 4 shows that `b` is only four positions after `a`.

If two values are separated by exactly `0x80000000`, neither direction can be chosen as before/after from those two values alone. An implementation or comparison algorithm must ensure this case does not arise within the active sequence space range.

## 4. TCP Keeps Active Windows Smaller Than Half the Space

TCP does not need to distinguish ordering across all `2^32` values simultaneously. It only needs to manage a region of bytes currently being sent or received. The **receive window** defines the sequence number region the receiver is willing to accept; the **send window** limits data already sent but not yet acknowledged. These windows are smaller than half the sequence number space, ensuring circular comparison rules remain unambiguous.

In TCP, state variables are commonly described as follows:

| Variable | Meaning |
|---|---|
| `SND.UNA` | First unacknowledged sequence number on the sending side |
| `SND.NXT` | Next sequence number the sending side intends to use |
| `RCV.NXT` | Next sequence number the receiving side expects |
| `RCV.WND` | Advertised receive window size |
| `SEG.SEQ` | Sequence Number of the segment under consideration |
| `SEG.ACK` | Acknowledgment Number of the segment, if the ACK flag is valid |
| `SEG.LEN` | Length of sequence space occupied by the segment, including payload and SYN/FIN positions if present |

One way to visualize the receive window is as a half-open interval:

\[
[\text{RCV.NXT},\; \text{RCV.NXT} + \text{RCV.WND})
\]

The endpoint is computed modulo `2^32`. If the window crosses `0xFFFFFFFF`, it continues at the start of the circle at 0. A sequence number lies within the window if the circular distance from `RCV.NXT` to it is less than `RCV.WND`, provided the window length is smaller than half the space.

For example, suppose:

- `RCV.NXT = 0xFFFFFFFC`.
- `RCV.WND = 8` bytes.

The receive window consists of these positions:

```text
0xFFFFFFFC
0xFFFFFFFD
0xFFFFFFFE
0xFFFFFFFF
0x00000000
0x00000001
0x00000002
0x00000003
```

Sequence number `0x00000001` is inside the window because it is five positions ahead of `RCV.NXT` along the forward direction of the circle. `0x00000004` is just outside the window because the distance is 8, while the window interval is half-open and excludes the endpoint.

### Why Must a Window Not Be Equal to or Larger Than Half the Circle?

If a window had a length equal to or greater than `2^31`, a value could simultaneously be interpreted as lying before or after the reference point in the two directions around the circle. This creates ambiguity in distinguishing new data, old data, and delayed segments.

TCP Window Scale expands the receive window size beyond 65,535 bytes, but caps the maximum shift count at 14. With a 16-bit Window field, the largest advertised value after scaling is `65,535 × 2^14`, which is still smaller than `2^31`. This keeps the window within the safe range for sequence number comparison.

## 5. Cumulative ACK When a Stream Crosses Wrap-Around

TCP ACKs typically acknowledge cumulatively: the Acknowledgment Number indicates the next byte the receiver is expecting. This rule does not change when sequence numbers wrap around.

Suppose the receiver is waiting for `RCV.NXT = 0xFFFFFFFC`. The sender transmits 8 bytes, from `0xFFFFFFFC` through `0x00000003`. If received contiguously intact, the receiver sends:

```text
ACK = 0x00000004
```

An ACK of 4 is not going backward to the start of the stream. It acknowledges the eight positions just received across the wrap-around point and indicates the next needed byte is 4.

If data is missing in the middle, the cumulative ACK continues indicating the first missing position. For example, the receiver has bytes `0xFFFFFFFC`, `0xFFFFFFFD`, `0x00000000`, and `0x00000001`, but does not yet have `0xFFFFFFFE` and `0xFFFFFFFF`. The ACK can remain `0xFFFFFFFE`. Bytes after the gap may be temporarily held in the buffer; if SACK is negotiated, the receiver can report the data blocks received outside the contiguous region.

When data is retransmitted, it reuses its original sequence number range. The fact that sequence numbers have wrapped around does not change this principle: retransmissions must match the unacknowledged byte range in the current sequence space.

## 6. Wrap-Around Can Happen in a Normal Connection

The 32-bit space contains over 4 billion byte positions. At low speeds, wrap-around may take a long time; at high speeds, wrap-around occurs much more frequently.

If one direction continuously transfers data at roughly 1 gigabit/second, the theoretical rate is about 125 million bytes/second. One cycle of `2^32` bytes takes approximately:

\[
\frac{2^{32}}{125,000,000} \approx 34.4\text{ seconds}
\]

At 10 gigabits/second, the theoretical time drops to about 3.4 seconds. This is an illustrative calculation based on continuous payload throughput; actual speed depends on overhead, congestion control, windows, RTT, and the application.

Therefore, a long-lived TCP connection transferring large amounts of data can certainly cross the wrap-around point, even multiple times. TCP is designed to handle this normally. Seeing a small sequence number after a very large sequence number does not by itself indicate a reset connection or a faulty capture.

## 7. Simulating Circular Comparison in Python

The following code demonstrates comparing two 32-bit numbers using the half-space rule. The function assumes both values belong to the same sequence space and the actual distance between them is less than `2^31`. The exact half-circle case is flagged as ambiguous.

```python
MASK = 0xFFFFFFFF
HALF = 0x80000000


def seq_before(a: int, b: int) -> bool:
    """Return True when a is before b in 32-bit serial space."""
    distance = (a - b) & MASK

    if distance == HALF:
        raise ValueError("Two sequence numbers are exactly half a circle apart")

    return distance > HALF


def seq_in_window(seq: int, start: int, length: int) -> bool:
    """Check membership in [start, start + length) modulo 2^32."""
    if not 0 <= length < HALF:
        raise ValueError("Window length must be less than 2^31")

    distance = (seq - start) & MASK
    return distance < length


print(seq_before(0xFFFFFFFE, 0x00000002))  # True
print(seq_before(0x00000002, 0xFFFFFFFE))  # False

window_start = 0xFFFFFFFC
window_length = 8
print(seq_in_window(0x00000001, window_start, window_length))  # True
print(seq_in_window(0x00000004, window_start, window_length))  # False
```

The function `seq_before(a, b)` calculates the difference `a - b` modulo `2^32`. If the difference lies in the upper half of the circle, `a` is considered to precede `b`. If the difference equals exactly `2^31`, the comparison direction is undefined so the code raises an error.

The function `seq_in_window()` calculates the distance from the start of the window to the sequence number being checked. Because the window is a half-open interval, the distance must be strictly less than the window length. The function rejects windows with a length equal to or greater than half the space.

This is code demonstrating serial number arithmetic, not a complete TCP stack. A TCP implementation must fully handle connection state, SYN/FIN, valid ACKs, segment length, send/receive windows, and segment acceptance rules per the TCP specification.

## 8. Observing Wrap-Around in Wireshark

Wireshark typically displays **Relative Sequence Numbers** so readers can track streams easily. In this mode, sequence numbers may start from 0 or 1 according to the tool's relative conversion, rather than the raw 32-bit values on the wire. Consequently, you might not see values near `0xFFFFFFFF` even if the connection actually wrapped around.

To observe raw numbers, open TCP preferences and disable the Relative Sequence Numbers option (the label may vary slightly by version). Then select a TCP stream and inspect the Sequence Number and Acknowledgment Number fields in packet details.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp` | Display TCP packets |
| `tcp.stream == 0` | Limit to a specific stream; replace `0` with the stream number to inspect |
| `tcp.seq` | Find packets with a decoded sequence number field |
| `tcp.ack` | Find packets with a decoded acknowledgment number field |
| `tcp.len > 0` | Find segments with payload |
| `tcp.analysis.retransmission` | Find retransmissions detected by Wireshark |
| `tcp.analysis.out_of_order` | Find segments Wireshark detects as out of order |

Observation workflow:

1. Select a TCP stream with high data volume or use a lab capture created to cross wrap-around.
2. Identify the transmission direction and record the raw sequence numbers of consecutive segments.
3. Locate the section where values transition from near `0xFFFFFFFF` to small values.
4. Calculate the circular distance between two segments to confirm they are byte-contiguous.
5. Check ACKs across the wrap-around boundary and compare against the next expected byte.
6. Look for retransmissions or out-of-order segments, determining byte ranges with modular arithmetic instead of ordinary integer comparison.

Numeric field filters may not fully capture every wrap-around case using just a greater-than/less-than condition. It is usually easier to understand by filtering by stream, displaying raw values, and inspecting the sequence of consecutive packets.

## 9. Common Misconceptions

- **"Sequence Number dropping to 0 means the connection restarted."** Incorrect. Wrapping back to 0 is normal 32-bit wrap-around.
- **"A larger integer is always newer."** Incorrect near the wrap-around point. Comparison must use modular arithmetic and the half-space rule.
- **"Two numbers separated by exactly `2^31` still have a determined order."** Incorrect. They lie directly opposite each other on the circle and are ambiguous from those two values alone.
- **"TCP must hold all `2^32` bytes in buffer before wrapping."** Incorrect. Sequence number is a modular counter; wrap-around can occur when data has long since been acknowledged and buffers freed.
- **"The receive window can occupy the entire number space."** Incorrect. The window must be smaller than half the space so circular comparison is unambiguous.
- **"An ACK smaller than the previous SEQ is an error."** Not necessarily. ACKs can cross wrap-around just like sequence numbers.
- **"SACK replaces sequence number rules."** No. SACK additionally describes received blocks; blocks are still identified using circular sequence numbers.
- **"Relative Sequence Numbers in Wireshark are the raw values on the wire."** Incorrect. Relative is a converted display; you must disable this mode to inspect raw numbers.
- **"A retransmission after wrap-around must use a larger number."** Incorrect. It reuses the exact unacknowledged byte range, even when that range sits near the wrap-around boundary.

## 10. Practice Exercises

1. **Calculate wrap-around:** starting from `0xFFFFFFFC`, add 1, 2, 4, and 8 respectively. Record the results modulo `2^32`.
2. **Compare two sequence numbers:** use `0xFFFFFFFE` and `0x00000002`. Compute the differences in both directions and explain why the smaller integer is newer in sequence space.
3. **Check half-circle:** pick two values separated by `0x80000000`. Explain why before/after order cannot be concluded from those two values alone.
4. **Check window across wrap-around:** use `RCV.NXT=0xFFFFFFFC`, `RCV.WND=8`. List the sequence numbers in the window and test the `seq_in_window()` code with the start point, end point, and values on both sides of the boundary.
5. **ACK across wrap-around:** suppose the receiver is waiting for `0xFFFFFFFC` and receives 8 contiguous bytes intact. Compute the next ACK and explain the meaning of ACK equal to 4.
6. **Inspect a capture:** open a high-volume capture or generate a suitable lab trace. Disable Relative Sequence Numbers, trace raw SEQ/ACK across the wrap-around point, and look for retransmissions if any.

Only generate test traffic in environments you control. When recording results, state clearly whether sequence numbers are raw or relative, the transmission direction, payload length, and the modular calculation used.

## 11. Mastery Check

Before moving on to the next sequencing/ACK topic, answer for yourself:

- [ ] Why is the Sequence Number field only 32 bits wide and why does it wrap around modulo `2^32`?
- [ ] If `SEQ=0xFFFFFFFC` and payload length is 8 bytes, what is the next sequence number?
- [ ] Why can unsigned integer comparison produce the wrong result across wrap-around?
- [ ] What is the length of a 32-bit half-space?
- [ ] Why do two numbers separated by exactly `2^31` have no determined order?
- [ ] How do you determine whether a sequence number lies inside the receive window across wrap-around?
- [ ] Why does TCP restrict windows to less than half the sequence space?
- [ ] How does cumulative ACK work when the ACK value wraps back to 0?
- [ ] Why must a retransmission reuse the original byte range?
- [ ] How do you distinguish raw and relative sequence numbers in Wireshark?

You have mastered this topic when you can compute sequence numbers across the wrap-around point, compare two values using the half-space, verify the receive window, and explain ACKs/retransmissions without mistaking wrap-around for a connection error.

## Key Terms

| Term | Meaning |
|---|---|
| Wrap-around | Phenomenon where a 32-bit sequence number wraps from `0xFFFFFFFF` back to 0 |
| Modulo arithmetic | Arithmetic in which results take the remainder with respect to a modulus, here `2^32` |
| Sequence space | Circle of `2^32` sequence number positions for one TCP direction |
| Half-space | Half of the sequence number space, having length `2^31` |
| Ambiguous half-range | Case where two numbers are exactly half a circle apart so order cannot be determined from those two values alone |
| Receive window | Sequence number range the receiver is willing to accept |
| `RCV.NXT` | Next byte the receiving TCP expects |
| `RCV.WND` | Advertised receive window size |
| Cumulative ACK | ACK acknowledging a contiguous byte range and indicating the next expected byte |
| Relative Sequence Number | Sequence/ACK value converted by a tool to make reading a stream easier |
