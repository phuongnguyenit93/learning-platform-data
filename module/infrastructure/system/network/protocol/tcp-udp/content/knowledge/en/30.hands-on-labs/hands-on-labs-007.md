# Building a Real-Time UDP Stream with a Simple Jitter Buffer

UDP delivers each datagram independently and does not guarantee complete, ordered, or timely arrival. For real-time applications such as voice, gaming, or telemetry, waiting for retransmissions can cause data to arrive too late to be useful. Applications often need a **jitter buffer**: a buffer that holds early or out-of-order datagrams briefly and plays data out on a steady schedule.

In this lab, we build a simple UDP stream in Python. The sender transmits frames periodically; each datagram carries a sequence number and media timestamp. The receiver orders datagrams in a bounded buffer, waits for a fixed playout delay, and plays each frame at its deadline. We also simulate packet loss and send-time variation to observe late packets, out-of-order packets, and missing slots.

This hands-on exercise clarifies that UDP does not automatically recover from packet loss or reorder data. Those behaviors must be designed by the application according to its latency requirements.

## 1. What Is Jitter and Why Is a Jitter Buffer Needed?

**Jitter** is variation in packet arrival times. If a sender transmits evenly every 50 ms, an ideal receiver would also receive packets 50 ms apart. However, queueing, scheduling, Wi-Fi, network paths, and operating systems can alter arrival spacing.

For example, the sender transmits frames on schedule:

~~~text
Send time:  0 ms   50 ms  100 ms  150 ms  200 ms
Sequence:     0      1      2       3       4
~~~

The receiver might observe:

~~~text
Arrival time:  12 ms   90 ms  105 ms  151 ms  260 ms
Sequence:        0       2      1       3       4
~~~

Packet 2 arrives before packet 1; packet 4 arrives significantly late. If the application plays immediately upon receipt, playback timing becomes erratic and packet 2 might play before packet 1. A jitter buffer holds early packets until their playout deadline, then plays them in sequence/timestamp order. Packets arriving past their deadline are considered too late and are usually dropped because playing them would add latency or disrupt cadence.

## 2. Playout Model

The jitter buffer in this lab uses a fixed playout schedule:

- The sender generates one frame every `interval_ms` milliseconds.
- Each datagram carries a sequence number and a timestamp on the media timeline.
- The receiver starts the playout schedule `target_delay_ms` after the first valid packet arrives, aligned to that packet's timestamp.
- Each playout slot has a deadline spaced `interval_ms` after the previous slot.
- If the packet is in the buffer at the deadline, the receiver plays it.
- If not, the receiver marks the slot as missing and moves on; it does not wait indefinitely.
- Packets arriving past their deadline, with duplicate sequences, or too far outside the buffer window are dropped.

A fixed jitter buffer trades off latency against tolerance for timing variation. Increasing target delay provides more time for late packets to arrive, at the cost of higher end-to-end latency.

~~~mermaid
flowchart TD
    A[UDP datagram arrives] --> B{Valid header?}
    B -- No --> X[Drop malformed packet]
    B -- Yes --> C{Sequence within window?}
    C -- Duplicate / already played --> Y[Drop duplicate or late]
    C -- Too far ahead --> Z[Drop outside window]
    C -- Valid --> D[Store in jitter buffer]
    D --> E{Playout deadline reached?}
    E -- Not yet --> D
    E -- Yes --> F{Packet present for target sequence?}
    F -- Yes --> G[Play frame]
    F -- No --> H[Mark missing slot]
    G --> I[Increment sequence, set next deadline]
    H --> I
    I --> E
~~~

## 3. Lab Datagram Format

The header is 8 bytes:

| Offset | Size | Field | Meaning |
| ---: | ---: | --- | --- |
| 0 | 4 bytes | Sequence number | Frame sequence number, unsigned 32-bit, big-endian |
| 4 | 4 bytes | Media timestamp | Frame time on sender timeline, milliseconds, unsigned 32-bit, big-endian |
| 8 | Remainder | Payload | UTF-8 frame content in this lab |

Python format `!II` represents two unsigned 32-bit integers in network byte order. The sender calculates the timestamp as `sequence * interval_ms`. The timestamp is relative time on the media timeline, not wall-clock system time.

The receiver measures arrival time using `time.monotonic()`. To estimate jitter, it compares **differences in arrival intervals** against **differences in media timestamps**. Delta-based calculation requires no absolute clock synchronization between sender and receiver.

This is an illustrative protocol, not RTP. RTP defines headers, timestamp clock rates, payload types, SSRC, and related mechanisms; for real media products, consider RTP/RTCP or standardized media protocols.

## 4. Writing the UDP Sender

The sender emits datagrams on a media interval. The `--jitter-ms` option adds random delay to the send schedule to simulate transmit timing variation; when variation exceeds the interval, send order can invert. The `--drop-every` option intentionally skips certain sequences to simulate frame loss.

Create `sender.py`:

~~~python
import argparse
import random
import socket
import struct
import time

HEADER = struct.Struct("!II")
MAX_DATAGRAM_SIZE = 1200


def build_datagram(sequence, interval_ms):
    timestamp_ms = sequence * interval_ms
    payload = f"frame-{sequence:04d}".encode("utf-8")
    datagram = HEADER.pack(sequence, timestamp_ms) + payload

    if len(datagram) > MAX_DATAGRAM_SIZE:
        raise ValueError("datagram exceeds lab size limit")

    return datagram


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--interval-ms", type=int, default=50)
    parser.add_argument("--jitter-ms", type=int, default=0)
    parser.add_argument("--drop-every", type=int, default=0)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    if args.count <= 0 or args.interval_ms <= 0:
        parser.error("count and interval-ms must be positive")
    if args.jitter_ms < 0 or args.drop_every < 0:
        parser.error("jitter-ms and drop-every cannot be negative")
    if args.count * args.interval_ms >= 2**32:
        parser.error("media timestamp exceeds the lab's 32-bit range")

    random.seed(args.seed)
    schedule = []

    for sequence in range(args.count):
        if args.drop_every and (sequence + 1) % args.drop_every == 0:
            print(f"SIMULATED_DROP seq={sequence}")
            continue

        extra_delay = random.uniform(0, args.jitter_ms) / 1000.0
        send_offset = sequence * args.interval_ms / 1000.0 + extra_delay
        schedule.append((send_offset, sequence))

    # Sort by simulated send time; sequence order may be inverted.
    schedule.sort()

    destination = (args.host, args.port)
    start = time.monotonic()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for send_offset, sequence in schedule:
            deadline = start + send_offset
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)

            datagram = build_datagram(sequence, args.interval_ms)
            sock.sendto(datagram, destination)
            print(f"SEND seq={sequence} bytes={len(datagram)}")

    print(f"Sent {len(schedule)} datagrams to {destination}")


if __name__ == "__main__":
    main()
~~~

The sender builds the schedule upfront and sorts by planned send time. Consequently, if simulated jitter is large enough, sequence 1 may be sent before sequence 0. `--drop-every 10` skips sequences 9, 19, 29, and 39 in a 40-frame stream.

The 1,200-byte limit is a conservative datagram budget for the lab to avoid generating large packets prone to fragmentation on many paths. It is not a guarantee for every path's MTU; real applications must size payloads based on Path MTU and IP/UDP/tunnel overhead.

## 5. Writing the UDP Receiver with a Jitter Buffer

The receiver uses a dictionary as its buffer, keyed by sequence number. It enforces these limits:

- `window-size`: accepts only sequences within a bounded window ahead of the next sequence to play.
- Duplicate packets do not overwrite already buffered packets.
- Packets with a sequence lower than the next sequence to play are treated as late.
- Packets with invalid headers/timestamps or excessive size are dropped.
- Each deadline waits only until its scheduled playout time; if missing, it skips the slot and continues.

Create `receiver.py`:

~~~python
import argparse
import select
import socket
import struct
import time

HEADER = struct.Struct("!II")
MAX_DATAGRAM_SIZE = 1200


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--interval-ms", type=int, default=50)
    parser.add_argument("--target-delay-ms", type=int, default=150)
    parser.add_argument("--window-size", type=int, default=64)
    parser.add_argument("--startup-timeout", type=float, default=10.0)
    args = parser.parse_args()

    if args.count <= 0 or args.interval_ms <= 0:
        parser.error("count and interval-ms must be positive")
    if args.target_delay_ms < 0 or args.window_size <= 0:
        parser.error("target delay cannot be negative and window must be positive")
    if args.startup_timeout <= 0:
        parser.error("startup-timeout must be positive")
    if args.count * args.interval_ms >= 2**32:
        parser.error("media timestamp exceeds the lab's 32-bit range")

    interval_s = args.interval_ms / 1000.0
    target_delay_s = args.target_delay_ms / 1000.0

    buffer = {}
    expected_sequence = 0
    playout_origin = None
    wait_started = time.monotonic()

    previous_arrival = None
    previous_timestamp = None
    jitter_s = 0.0
    last_arrival_sequence = None

    stats = {
        "valid_received": 0,
        "played": 0,
        "missing_slots": 0,
        "late": 0,
        "duplicates": 0,
        "outside_window": 0,
        "malformed": 0,
        "out_of_order": 0,
        "buffer_peak": 0,
    }

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.bind, args.port))
    sock.setblocking(False)

    print(
        f"Listening on {args.bind}:{args.port}; "
        f"count={args.count}, interval={args.interval_ms} ms, "
        f"target_delay={args.target_delay_ms} ms"
    )

    try:
        while expected_sequence < args.count:
            now = time.monotonic()

            if playout_origin is None:
                if now - wait_started >= args.startup_timeout:
                    print("No valid datagram received before startup timeout")
                    break
                timeout = min(0.25, args.startup_timeout - (now - wait_started))
            else:
                next_deadline = playout_origin + expected_sequence * interval_s
                timeout = max(0.0, min(0.05, next_deadline - now))

            readable, _, _ = select.select([sock], [], [], timeout)

            if readable:
                raw, peer = sock.recvfrom(MAX_DATAGRAM_SIZE + 1)
                arrival = time.monotonic()

                if len(raw) > MAX_DATAGRAM_SIZE or len(raw) <= HEADER.size:
                    stats["malformed"] += 1
                    print(f"DROP malformed datagram from {peer}")
                    continue

                sequence, timestamp_ms = HEADER.unpack_from(raw)
                payload = raw[HEADER.size:]

                if sequence >= args.count or timestamp_ms != sequence * args.interval_ms:
                    stats["malformed"] += 1
                    print(f"DROP invalid header seq={sequence}")
                    continue

                try:
                    text = payload.decode("utf-8", errors="strict")
                except UnicodeDecodeError:
                    stats["malformed"] += 1
                    print(f"DROP invalid UTF-8 seq={sequence}")
                    continue

                # RFC 3550-style smoothed interarrival jitter estimate.
                # Delta timestamps are used, so clocks need not be synchronized.
                if previous_arrival is not None:
                    arrival_delta = arrival - previous_arrival
                    media_delta = (timestamp_ms - previous_timestamp) / 1000.0
                    variation = abs(arrival_delta - media_delta)
                    jitter_s += (variation - jitter_s) / 16.0

                previous_arrival = arrival
                previous_timestamp = timestamp_ms

                if last_arrival_sequence is not None and sequence < last_arrival_sequence:
                    stats["out_of_order"] += 1
                last_arrival_sequence = sequence

                if playout_origin is None:
                    # Align this packet's media timestamp to arrival + target delay.
                    playout_origin = arrival + target_delay_s - timestamp_ms / 1000.0

                packet_deadline = playout_origin + sequence * interval_s

                if sequence < expected_sequence or arrival > packet_deadline:
                    stats["late"] += 1
                    print(f"DROP late seq={sequence}")
                    continue

                if sequence >= expected_sequence + args.window_size:
                    stats["outside_window"] += 1
                    print(f"DROP outside-window seq={sequence}")
                    continue

                if sequence in buffer:
                    stats["duplicates"] += 1
                    print(f"DROP duplicate seq={sequence}")
                    continue

                buffer[sequence] = (text, arrival, peer)
                stats["valid_received"] += 1
                stats["buffer_peak"] = max(stats["buffer_peak"], len(buffer))
                print(f"BUFFER seq={sequence} from={peer}")

            if playout_origin is None:
                continue

            # Play every slot whose deadline has arrived; do not wait indefinitely for late packets.
            now = time.monotonic()
            while expected_sequence < args.count:
                deadline = playout_origin + expected_sequence * interval_s
                if now < deadline:
                    break

                item = buffer.pop(expected_sequence, None)
                if item is None:
                    stats["missing_slots"] += 1
                    print(f"PLAYOUT_MISS seq={expected_sequence}")
                else:
                    text, arrival, peer = item
                    stats["played"] += 1
                    print(f"PLAY seq={expected_sequence} payload={text!r}")

                expected_sequence += 1
                now = time.monotonic()

    finally:
        sock.close()

    print("\n--- Receiver statistics ---")
    for name, value in stats.items():
        print(f"{name}: {value}")
    print(f"estimated_interarrival_jitter_ms: {jitter_s * 1000:.2f}")
    print(f"unplayed_buffer_entries: {len(buffer)}")


if __name__ == "__main__":
    main()
~~~

The receiver expects sequences starting at 0 and knows the slot count in advance via `--count`. The first received packet anchors the media timeline to the local monotonic clock; if sequence 3 arrives first, slots 0–2 are still counted as missing. A real receiver joining mid-stream needs a separate sync/join mechanism to determine the valid starting sequence.

The window only retains packets in the range `expected_sequence` to `expected_sequence + window_size - 1`. This prevents a far-ahead sequence packet from growing the buffer unboundedly. The lab uses simple 32-bit sequences without handling wraparound; long-running protocols need session/stream IDs, epochs, and serial-number arithmetic to distinguish new sequences from old ones upon wraparound.

## 6. Running the Lab on Loopback

Place `sender.py` and `receiver.py` in the same directory.

First terminal — start the receiver first:

~~~bash
python receiver.py --bind 127.0.0.1 --port 9100 --count 40 --interval-ms 50 --target-delay-ms 150
~~~

Second terminal — send the stream without added jitter:

~~~bash
python sender.py --host 127.0.0.1 --port 9100 --count 40 --interval-ms 50
~~~

The receiver buffers datagrams and plays them in slots spaced 50 ms apart. Because the target delay is 150 ms, the first frame plays after that buffering delay; subsequent frames follow on schedule.

## 7. Simulating Jitter, Reordering, and Packet Loss

Run the receiver as before, then run the sender with jitter and packet drops:

~~~bash
python sender.py --host 127.0.0.1 --port 9100 --count 40 --interval-ms 50 --jitter-ms 80 --drop-every 10 --seed 7
~~~

`--jitter-ms 80` varies each sequence's send time within 0–80 ms. Since this spread exceeds the 50 ms interval, a later sequence can be sent before an earlier one. `--drop-every 10` intentionally omits sequences 9, 19, 29, and 39.

Observe the receiver logs:

- `BUFFER`: valid datagram stored in the jitter buffer.
- `PLAY`: frame present at its deadline and played.
- `PLAYOUT_MISS`: deadline reached without the corresponding frame.
- `DROP late`: packet arrived past its deadline or its sequence was already played.
- `DROP duplicate`: same sequence already present in the buffer.
- `DROP outside-window`: sequence exceeded the buffer window.
- `out_of_order`: arriving packet has a smaller sequence than the immediately preceding valid packet.

Note: `PLAYOUT_MISS` means a slot had no data to play at its deadline. Causes can include intentional sender drops, network packet loss, late arrivals, or dropped invalid packets. Do not treat this count as pure network packet loss without separating those causes.

## 8. How Does Target Delay Affect Playout?

Target delay is how long the receiver waits for packets to arrive before playing. It creates a time cushion to absorb jitter:

| Target Delay | Effect |
| --- | --- |
| Too small | Low latency, but reordered or delayed packets are easily dropped |
| Well-sized | Absorbs most normal variation while keeping latency acceptable |
| Too large | Fewer late packets, but high latency degrades interactive voice/gaming quality |

Try values of `0`, `50`, `150`, and `300` ms with the same seed. Compare `played`, `missing_slots`, `late`, and the final playout time. Exact results depend on the simulated schedule and machine speed.

A fixed jitter buffer is easy to understand but suboptimal for all networks. Real systems often use an adaptive jitter buffer: estimating jitter over time and adjusting target delay within bounds to balance latency against late-loss rate. Adjustments must avoid changing too rapidly and causing playout oscillation.

## 9. Jitter Estimate and Timestamps

The receiver updates a smoothed estimate of arrival interval variation:

~~~text
arrival_delta = arrival_now - arrival_previous
media_delta   = timestamp_now - timestamp_previous
D             = abs(arrival_delta - media_delta)
J             = J + (D - J) / 16
~~~

This follows the spirit of RFC 3550 interarrival jitter estimation. It uses timestamp deltas between packets, avoiding the need for absolute clock synchronization between sender and receiver. In this lab, timestamps increment by the media interval; in real media systems, timestamps typically use the codec/stream clock rate.

When packets arrive out of order, the media timestamp may decrease relative to the preceding packet. The absolute value in the formula still yields a variation indicator, though jitter estimates can spike during reordering. Always read the jitter estimate alongside reorder and late counters rather than relying on a single number for quality conclusions.

## 10. Why Not Retransmit Every Lost Packet?

For file transfers, lost data usually must be recovered completely; TCP is appropriate because it provides ACKs, retransmission, and ordered byte streams. For live voice, an old frame arriving past its deadline may have less value than a fresh frame. Retransmission can cause data to arrive after playout time, adding latency and degrading the experience.

Real-time applications choose policies based on data type:

- **Audio:** can use packet-loss concealment (PLC), interpolation, or filling gaps with recent audio.
- **Video:** can drop dependent frames or request a keyframe per codec/transport rules; not every frame can be decoded independently.
- **Game state:** usually prefers the latest state, discarding stale updates once newer state arrives.
- **Telemetry:** may drop late samples if current state is the goal; audit data needing full retention goes through a separate channel.

The lab marks missing slots and continues. It does not generate real audio/video or perform PLC; those can be added once framing and playout are understood.

## 11. Limits and Safety When Using UDP

UDP provides no end-to-end flow control or congestion control. A real sender must pace its rate and react to network conditions; never transmit unboundedly just because UDP `sendto()` does not return an error.

Essential safeguards include:

- Limit datagram size to avoid fragmentation.
- Bound buffers by packet count and total bytes.
- Validate headers, stream/session IDs, sequences, and timestamps.
- Drop duplicates, stale packets, and out-of-window packets.
- Set startup timeouts and playout deadlines.
- Rate-limit senders and bound active stream counts.
- Use appropriate authentication/integrity if datagrams cross untrusted networks; source IP/port is not an authenticated identity.
- Do not bind to public interfaces without authentication, access policies, and load limits.

In this lab, both programs use loopback so no traffic hits external networks. When switching the receiver to a LAN address, restrict clients and keep rates/datagram sizes appropriate. If reliability, anti-spoofing, or congestion control is needed, use a protocol that provides them or design them intentionally at the application layer.

## 12. Observing UDP with tcpdump and Wireshark

On Linux, capture lab traffic:

~~~bash
sudo tcpdump -nn -i lo 'udp port 9100' -w udp-jitter-lab.pcap
~~~

Wireshark display filter:

~~~text
udp.port == 9100
~~~

Fields to observe:

- Source/destination ports of each datagram.
- UDP length and payload length.
- Sequence number in the first 4 bytes of the UDP payload.
- Media timestamp in the next 4 bytes.
- Inter-arrival times between datagrams.
- Sequence order compared to packet capture order.

Wireshark will not automatically decode this custom header as RTP. Use Follow UDP Stream if appropriate for your version/config, or view the UDP payload in hex/ASCII. You can export packet bytes to inspect headers; do not confuse capture display order with application playout order if multiple capture points exist.

## 13. Extension Exercises

1. Test intervals of `20 ms`, `50 ms`, and `100 ms`; compare playout smoothness against latency.
2. Test target delays smaller than, equal to, and larger than the simulated jitter level.
3. Increase `jitter-ms` to observe reordering and late drops.
4. Replace `drop-every` with a non-uniform packet drop pattern.
5. Generate duplicate sequences at the sender and confirm the receiver buffers only one copy.
6. Reduce `window-size` to observe out-of-window packets being dropped.
7. Add a stream ID so the receiver does not mix datagrams from two sender sessions.
8. Add a sequence wraparound test and serial-number arithmetic.
9. Replace text payloads with small binary frame bytes while staying within datagram limits.
10. Design a concealment policy for missing slots instead of only printing `PLAYOUT_MISS`.
11. Add an adaptive jitter buffer with min/max target delays and a bounded rate of change.
12. Add receiver feedback so the sender slows down when loss or jitter increases.

## 14. Lab Completion Criteria

- The sender transmits UDP datagrams containing a sequence number and media timestamp.
- The receiver parses headers and rejects malformed datagrams.
- The receiver buffers packets by sequence within defined bounds.
- Playout runs on a steady deadline schedule driven by a monotonic clock.
- Out-of-order packets are reordered if they arrive before their deadline.
- Late, duplicate, and out-of-window packets are dropped and counted.
- Missing slots at deadline time are marked missing without hanging indefinitely.
- The learner can explain why higher target delay reduces late loss at the cost of higher latency.
- The learner distinguishes jitter, reordering, late arrival, and packet loss.
- The learner observes sequences and timestamps using `tcpdump` or Wireshark.

## 15. Key Takeaways

- UDP transfers independent datagrams; applications decide ordering, deadlines, and recovery.
- Jitter is arrival-time variation; a jitter buffer holds early packets to play on schedule.
- Sequence numbers detect ordering, duplicates, and missing slots.
- Media timestamps describe the playout timeline; use timestamp deltas to estimate jitter without absolute clock sync.
- Larger target delays absorb more jitter but increase latency.
- Packets arriving past their playout deadline should usually be dropped rather than played late.
- Buffers must be bounded in packet/byte count and sequence window.
- Missing slots alone do not prove network packet loss; causes include sender drops, late arrival, or validation drops.
- TCP retransmission suits complete data delivery; real-time apps may prefer newer frames over stale data.
- UDP lacks end-to-end congestion control; applications must pace traffic and respond to congestion.
- This lab uses an illustrative protocol; real media systems should consider RTP/RTCP or standardized solutions.
