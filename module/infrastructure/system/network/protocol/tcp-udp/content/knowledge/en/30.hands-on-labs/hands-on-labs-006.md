# Building a UDP Echo Tool with Sequence Numbers and Packet Loss Statistics

UDP sends independent datagrams and does not automatically confirm that the receiver received or processed the data. A successful `sendto()` call only indicates that the operating system accepted the datagram for transmission; the application does not receive a transport-layer ACK as in TCP. If an application needs to know which datagrams returned, it must include identifying information in the payload and define its own timeouts and statistics.

In this hands-on lab, you will build a Python UDP echo server and client. The client embeds a sequence number and timestamp in each datagram, sends a burst of packets, and waits for echoes. The server can intentionally skip every Nth datagram to simulate packet loss. The client uses the sequence numbers to calculate unique echoes received, missing echoes, duplicate datagrams, out-of-order datagrams, and RTT.

The "missing echoes" figure is a round-trip measurement for this lab. If an echo is not received, the cause may be a request lost on the way to the server, an intentional server drop, an overloaded server, or a response lost on the return path. Client-side observation alone cannot determine which direction lost the packet; we will correlate server logs and packet captures.

## Objectives

After completing this lab, you can:

- Build a UDP echo server that receives and returns payloads verbatim.
- Create an application header containing a sequence number and timestamp.
- Send multiple datagrams without waiting for each echo one by one.
- Count unique echoes, missing echoes, duplicates, and out-of-order arrivals.
- Compute missing echo percentage and minimum, average, and maximum RTT.
- Simulate controlled datagram loss on the server.
- Capture and filter UDP traffic with `tcpdump` and Wireshark.
- Explain the limitations of application-layer packet loss statistics.
- Compare UDP echo against TCP's built-in reliability and retransmission.

## 1. Designing the Echo Protocol

A UDP datagram in this lab has a payload consisting of two fields:

| Field | Size | Meaning |
|---|---:|---|
| Sequence number | 4 bytes | Datagram sequence number, starting at 0 |
| Timestamp | 8 bytes | Client send timestamp, measured via monotonic clock |
| Total header | 12 bytes | Used to match an echo to the original datagram |

Use Python's **`!IQ`** struct format:

- **!** selects network byte order (big-endian).
- **I** is an unsigned 32-bit integer for the sequence number.
- **Q** is an unsigned 64-bit integer for the nanosecond timestamp.

The server does not need to understand the timestamp to echo it; it simply returns the exact payload. The client compares the sequence and timestamp in the echo against what it sent. The timestamp is recorded using `time.monotonic_ns()` on the client, and the server reflects that exact value back. Because the same client monotonic clock is used for both measurements, the client can compute RTT even if the server runs on a different machine; the server does not need clock synchronization with the client.

~~~text
Client                                      UDP echo server
  |                                                |
  | seq=0, timestamp=T0 -------------------------->|
  |<-------------------------- echo(seq=0, T0)     |
  |                                                |
  | seq=1, timestamp=T1 -------------------------->|
  |<-------------------------- echo(seq=1, T1)     |
  |                                                |
  | seq=2, timestamp=T2 -------------------------->|
  |<-------------------------- echo(seq=2, T2)     |
  |                                                |
  |      Client aggregates received sequences      |
~~~

UDP does not guarantee datagram delivery, ordering, or deduplication at the application layer. Therefore, the client does not assume echoes arrive in send order. It tracks a set of received sequences to detect duplicates and compares each incoming sequence against the highest sequence seen so far to count out-of-order arrivals.

## 2. Environment Setup

You need:

- Python 3.
- Two terminals.
- Wireshark or `tcpdump` to observe UDP.
- Permission to capture on loopback if the operating system requires it.

By default, the lab runs on `127.0.0.1`, UDP port `50007`. Traffic does not leave the machine. If the port is already in use, change it to the same value in the server, client, and capture filter.

Create a dedicated directory for the lab, then save the two programs below as `udp_echo_server.py` and `udp_echo_client.py`.

## 3. Creating the UDP Echo Server

The server receives datagrams, validates the 12-byte header, optionally drops by sequence number or delays the response, and echoes the exact payload back to the source address.

~~~python
import argparse
import socket
import struct
import time

HEADER = struct.Struct("!IQ")
MAX_DATAGRAM = 2048

def main():
    parser = argparse.ArgumentParser(description="UDP echo server for packet-loss lab")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=50007)
    parser.add_argument(
        "--drop-every",
        type=int,
        default=0,
        help="Drop each Nth sequence number; 0 disables intentional drops",
    )
    parser.add_argument(
        "--delay-ms",
        type=float,
        default=0.0,
        help="Pause before echoing each received datagram",
    )
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if args.drop_every < 0 or args.delay_ms < 0:
        parser.error("drop-every and delay-ms cannot be negative")

    received = 0
    echoed = 0
    intentionally_dropped = 0
    malformed = 0

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((args.host, args.port))
        print(f"UDP echo server listening on {args.host}:{args.port}")
        print(
            f"drop_every={args.drop_every}, "
            f"delay_ms={args.delay_ms}"
        )

        try:
            while True:
                data, address = sock.recvfrom(MAX_DATAGRAM)
                received += 1

                if len(data) != HEADER.size:
                    malformed += 1
                    print(f"Ignore malformed datagram from {address}: {len(data)} bytes")
                    continue

                sequence, sent_ns = HEADER.unpack(data)

                # Sequences start at 0; drop-every 10 skips seq 9, 19, 29...
                if args.drop_every and (sequence + 1) % args.drop_every == 0:
                    intentionally_dropped += 1
                    print(f"Intentionally dropped seq={sequence} from {address}")
                    continue

                if args.delay_ms:
                    time.sleep(args.delay_ms / 1000.0)

                try:
                    sock.sendto(data, address)
                    echoed += 1
                except OSError as error:
                    print(f"Echo failed for seq={sequence}: {error}")

                if received % 100 == 0:
                    print(
                        f"received={received}, echoed={echoed}, "
                        f"intentional_drops={intentionally_dropped}, "
                        f"malformed={malformed}"
                    )

        except KeyboardInterrupt:
            print("\nStopping server...")

    print(
        f"Summary: received={received}, echoed={echoed}, "
        f"intentional_drops={intentionally_dropped}, malformed={malformed}"
    )

if __name__ == "__main__":
    main()
~~~

Arguments:

- **--host:** bind address; defaults to listening only on localhost.
- **--port:** UDP port; defaults to `50007`.
- **--drop-every N:** skips every Nth, 2Nth, 3Nth... sequence on a 1-based count. Setting 0 disables intentional drops.
- **--delay-ms:** sleeps before echoing each datagram. This simulates slow server processing; if sends arrive too fast, the kernel receive queue may fill and cause unintended drops.

The server sends no error notification for dropped datagrams. This is intentional: the client must detect missing echoes via timeout, just as any UDP application must detect unanswered messages itself.

## 4. Creating the UDP Echo Client

The client sends a burst of datagrams, records each sequence's timestamp, and then collects echoes until the timeout expires. It does not wait for one echo before sending the next datagram, allowing out-of-order or duplicate responses to be observed if the path or implementation produces them.

~~~python
import argparse
import socket
import struct
import time

HEADER = struct.Struct("!IQ")
MAX_DATAGRAM = 2048

def main():
    parser = argparse.ArgumentParser(description="UDP echo client with loss statistics")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=50007)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--interval-ms", type=float, default=2.0)
    parser.add_argument("--timeout-ms", type=float, default=3000.0)
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 1 <= args.count <= 0xFFFFFFFF:
        parser.error("count must be between 1 and 2^32-1")
    if args.interval_ms < 0 or args.timeout_ms <= 0:
        parser.error("interval-ms must be >= 0 and timeout-ms must be > 0")

    sent_at = {}
    seen = set()
    rtts_ms = []
    duplicates = 0
    out_of_order = 0
    malformed = 0
    unexpected = 0
    highest_sequence = None

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        # UDP connect() only sets the default peer and filters incoming sources;
        # it does not perform a TCP-style handshake.
        sock.connect((args.host, args.port))

        print(f"Sending {args.count} UDP datagrams to {args.host}:{args.port}")

        for sequence in range(args.count):
            sent_ns = time.monotonic_ns()
            packet = HEADER.pack(sequence, sent_ns)

            sock.send(packet)
            sent_at[sequence] = sent_ns

            if args.interval_ms and sequence + 1 < args.count:
                time.sleep(args.interval_ms / 1000.0)

        print("All datagrams submitted; collecting echoes...")

        deadline = time.monotonic() + args.timeout_ms / 1000.0

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            sock.settimeout(min(0.1, remaining))

            try:
                data = sock.recv(MAX_DATAGRAM)
            except socket.timeout:
                continue
            except OSError as error:
                print(f"Receive error: {error}")
                break

            if len(data) != HEADER.size:
                malformed += 1
                continue

            sequence, echoed_sent_ns = HEADER.unpack(data)

            if sequence not in sent_at:
                unexpected += 1
                continue

            if echoed_sent_ns != sent_at[sequence]:
                unexpected += 1
                continue

            if sequence in seen:
                duplicates += 1
                continue

            if highest_sequence is not None and sequence < highest_sequence:
                out_of_order += 1

            highest_sequence = (
                sequence if highest_sequence is None
                else max(highest_sequence, sequence)
            )
            seen.add(sequence)

            rtt_ms = (time.monotonic_ns() - echoed_sent_ns) / 1_000_000
            rtts_ms.append(rtt_ms)

    missing = sorted(set(sent_at) - seen)
    sent_count = len(sent_at)
    unique_echoes = len(seen)
    loss_percent = (len(missing) / sent_count * 100.0) if sent_count else 0.0

    print("\n--- UDP echo statistics ---")
    print(f"Datagrams sent:       {sent_count}")
    print(f"Unique echoes:        {unique_echoes}")
    print(f"Missing echoes:       {len(missing)} ({loss_percent:.1f}%)")
    print(f"Duplicate echoes:     {duplicates}")
    print(f"Out-of-order echoes:  {out_of_order}")
    print(f"Malformed echoes:     {malformed}")
    print(f"Unexpected echoes:    {unexpected}")

    if rtts_ms:
        average = sum(rtts_ms) / len(rtts_ms)
        print(f"RTT min/avg/max:      {min(rtts_ms):.2f} / {average:.2f} / {max(rtts_ms):.2f} ms")
    else:
        print("RTT min/avg/max:      no echoes received")

    if missing:
        preview = missing[:20]
        suffix = " ..." if len(missing) > len(preview) else ""
        print(f"Missing sequence IDs: {preview}{suffix}")

if __name__ == "__main__":
    main()
~~~

The client uses a connected UDP socket (`connect()`) to set the default peer and only receive datagrams from that peer according to OS behavior. This is not a TCP handshake; there is no SYN/SYN-ACK and no guarantee that the peer is ready.

The client records timestamps by sequence number. When an echo returns, it verifies that the sequence and timestamp match the sent datagram. If a previously seen sequence arrives again, it increments `duplicates`. If a new sequence is lower than the highest sequence received so far, it increments `out_of_order`.

Missing echoes are computed after the timeout expires: the count of sent sequences that did not receive a unique echo. The program does not automatically retransmit datagrams; the goal is to measure and observe basic UDP behavior.

## 5. Test Run Without Intentional Drops

Open two terminals in the directory containing both files.

**Terminal 1 — start server:**

~~~bash
python udp_echo_server.py
~~~

The server binds to `127.0.0.1:50007` and waits for datagrams.

**Terminal 2 — run client:**

~~~bash
python udp_echo_client.py --count 100 --interval-ms 2 --timeout-ms 3000
~~~

If there are no errors or drops, the output is typically close to:

~~~text
Datagrams sent:       100
Unique echoes:        100
Missing echoes:       0 (0.0%)
Duplicate echoes:     0
Out-of-order echoes:  0
Malformed echoes:     0
Unexpected echoes:    0
RTT min/avg/max:      ...
~~~

RTT values depend on the machine, system load, and OS. Do not use localhost measurements as representative of real-network RTT.

UDP does not guarantee that every run receives all 100 echoes. Even on localhost, socket buffers, scheduler-delayed processes, or system overload can affect results.

## 6. Simulating Controlled Datagram Loss

Stop the server with Ctrl+C, then restart with `--drop-every 10`:

~~~bash
python udp_echo_server.py --drop-every 10
~~~

Run the client:

~~~bash
python udp_echo_client.py --count 100 --interval-ms 2 --timeout-ms 3000
~~~

The server intentionally skips sequences 9, 19, 29... 99 before echoing. Assuming no additional packet loss and a sufficiently long timeout, the client is expected to receive 90 unique echoes and report 10 missing echoes, or 10%.

Example statistics:

~~~text
Datagrams sent:       100
Unique echoes:        90
Missing echoes:       10 (10.0%)
Duplicate echoes:     0
Out-of-order echoes:  0
Malformed echoes:     0
Unexpected echoes:    0
Missing sequence IDs: [9, 19, 29, 39, 49, 59, 69, 79, 89, 99]
~~~

This is the expected result of the simulated intentional drop, not guaranteed numbers on every run. The server prints the skipped sequences; correlate the server logs with the client's missing list to confirm the missing echoes came from the configured drop behavior.

## 7. Simulating a Slow-Processing Receiver

Stop the server and start it with a delay:

~~~bash
python udp_echo_server.py --delay-ms 20
~~~

Send a larger burst:

~~~bash
python udp_echo_client.py --count 500 --interval-ms 0 --timeout-ms 5000
~~~

The server sleeps 20 ms before each echo, so it can only process a limited number of datagrams within a given window. The client sends faster than the server processes. If datagrams accumulate in the kernel's receive queue, the queue can fill and the kernel may drop incoming datagrams.

Try varying one parameter at a time:

- Decrease `--interval-ms` to increase send rate.
- Increase `--count` to create a longer burst.
- Increase `--delay-ms` to make server responses slower.
- Increase `--timeout-ms` to give the server more time to process and echo.

Do not change all parameters simultaneously. Record configurations and metrics to identify which variable increases missing echoes.

Unlike TCP, UDP has no receive window advertised back to the sender. If the receiver cannot keep up, the sender can keep sending datagrams; applications must build their own rate control, credits, ACKs, or drop/retry policies to control load.

## 8. Capturing Packets with tcpdump

On Linux, capture localhost UDP port `50007`:

~~~bash
sudo tcpdump -i lo -nn -s 0 -w udp-echo.pcap 'udp port 50007'
~~~

On macOS, the loopback interface is typically `lo0`:

~~~bash
sudo tcpdump -i lo0 -nn -s 0 -w udp-echo.pcap 'udp port 50007'
~~~

On Windows, select Npcap Loopback Adapter in Wireshark and use the capture filter:

~~~text
udp port 50007
~~~

Start capturing before running the client. Once the client prints statistics and the server has finished processing any remaining datagrams, stop the capture.

You can quickly inspect packets in the terminal without saving a file:

~~~bash
sudo tcpdump -i lo -nn -vv 'udp port 50007'
~~~

Fields to observe:

- Source IP/port and destination IP/port.
- UDP length.
- Payload length and sequence header contents.
- Request datagram count vs. echo datagram count.
- Send and response timestamps.
- Whether any sequence appears in the request direction without a matching echo.

## 9. Analyzing in Wireshark

Open `udp-echo.pcap` and apply display filters:

| Filter | Purpose |
|---|---|
| udp.port == 50007 | Display both requests and echoes |
| ip.src == 127.0.0.1 && udp.port == 50007 | Filter packets with IPv4 localhost source |
| udp.length > 20 | Find datagrams larger than the UDP header plus 12-byte payload header |
| udp.payload | Display payload field if decoded by Wireshark |

For each datagram, expand User Datagram Protocol and Data in Packet Details. The payload begins with:

- First 4 bytes: unsigned 32-bit big-endian sequence number.
- Next 8 bytes: unsigned 64-bit big-endian nanosecond timestamp.

If Wireshark displays payload in hex, you can read the first four bytes to identify the sequence number. For example, sequence 9 has hex value `00 00 00 09`.

To distinguish requests from echoes, inspect source/destination ports. Requests go from the client's ephemeral port to server port `50007`; echoes go from server port `50007` back to the client's ephemeral port.

When the server intentionally drops sequence 9, you will still see the request for seq 9 arrive at the server, with no echo for seq 9 returning. If the request was lost before reaching the server, the server does not log that sequence and a server-side capture will not show the request. If the response was lost on the return path, the server log still records echoing it while the client never receives it.

## 10. Reading Statistics and Understanding Measurement Limits

The client metrics have the following meanings:

| Metric | Calculation | Meaning |
|---|---|---|
| Datagrams sent | Number of successful sends via socket API | Datagrams accepted by the OS for transmission |
| Unique echoes | Count of valid, previously unseen sequences | Unique echoes received |
| Missing echoes | Sent sequences minus sequences with unique echoes | No echo received within the timeout window |
| Loss percentage | Missing echoes / sent × 100 | Missing echo rate per round-trip measurement |
| Duplicate echoes | Count of echoes whose sequence was already seen | Duplicate echoes observed |
| Out-of-order echoes | Count of new echoes with sequence lower than highest seen | Sign of responses arriving out of order |
| RTT | Echo arrival time minus client send timestamp | Round-trip time of an echoed datagram |

A single missing echo does not tell you whether the request or the response was lost. To distinguish them, you need server logs and captures at both ends. In this simulation, `--drop-every` lets you confirm which requests the server intentionally skipped.

An echo received after the client's timeout expires will not appear in the final statistics for that run. If the server processes slowly, the client may mark sequences missing even while echoes are still in transit. Increase the timeout or lower the send rate to test this hypothesis.

Duplicate echoes can occur if an upper-layer application retries requests and the server echoes multiple times, or if the network/devices duplicate packets. The current program does not retry, yet counts duplicates so the client can be reused when extending the lab.

Out-of-order arrivals may not appear on loopback because the path is very short and stable. To observe natural reordering, run the two programs across two machines over a multi-hop or multi-path network. Do not assume loopback will produce reordering simply because the client is capable of measuring it.

## 11. Why Does UDP Need Application-Layer Sequence Numbers?

The UDP header has no sequence number. It contains source port, destination port, length, and checksum, but no datagram ordering field. Therefore, if an application needs to know which messages are missing or arrived out of order, it must include a sequence number in the payload.

Sequence numbers enable:

- Detecting missing ID gaps after a burst.
- Detecting duplicate datagrams.
- Detecting out-of-order responses.
- Correlating echoes with original requests.
- Measuring RTT when the payload carries a timestamp.

Sequence numbers do not automatically make UDP reliable. They only help the application detect events. To recover, the application must design ACKs, retransmissions, retry limits, timeouts, duplicate suppression, and ordering rules. Retransmitting every datagram can increase load or cause stale data to arrive too late; policies must match the data type.

## 12. Comparison with TCP

| Characteristic | UDP Echo in This Lab | TCP |
|---|---|---|
| Data unit | Datagram | Byte stream |
| Sequence number | Added by application | TCP manages byte-level sequence numbers |
| ACK | Echo is an application response, not a UDP ACK | TCP ACKs are managed by transport |
| Packet loss | Application observes missing echoes | TCP automatically retransmits unacknowledged bytes |
| Ordering | May arrive out of order | TCP delivers bytes in order |
| Duplicates | Application must detect if protocol retries | TCP removes duplicate segments/bytes before delivering stream |
| Flow control | No built-in receive window | Advertised receive window |
| Congestion control | UDP application/protocol must manage or use appropriate mechanism | TCP has congestion control |
| Message boundaries | Each datagram preserves boundaries | Application must frame the byte stream |

The echo server is an application protocol. If the client receives an echo, it proves a request datagram reached the server, the server processed it enough to send a reply, and the echo returned to the client. It is not a TCP-style acknowledgment for all UDP datagrams on the network.

## 13. Extension: Adding Bounded Retries

After completing basic measurements, you can extend the client to retry sequences that have not received echoes. A safe design requires:

1. Retrying only sequences without an echo.
2. Limiting the maximum number of retries.
3. Using timeouts with backoff.
4. Keeping the same sequence number and request ID across retries.
5. Having the server detect duplicate requests so business side effects are not repeated.
6. Having the client ignore duplicate echoes and count only one success per sequence.

For pure echo, retries merely generate extra replies. For operations that create data or mutate state, the server needs an idempotency key or deduplication table so retries do not apply the side effect twice.

Do not add retries during the baseline run because the initial goal is to measure raw UDP loss. Save baseline results before extending for comparison.

## 14. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client reports 100% missing | Server not running, wrong IP/port, or firewall blocking | Check server logs, bind address, and capture |
| Server receives requests but client sees no echoes | Intentional server drops, lost responses, or timeout too short | Correlate server logs and bidirectional capture |
| Missing increases when `delay-ms` is high | Server processes slowly or receive queue overflows | Reduce send rate, increase timeout, check socket queue |
| Duplicate echoes > 0 | Retries active or echo datagrams duplicated | Check sequences and server logs |
| Out-of-order > 0 | Responses arrived out of order | Correlate timestamps and packet capture |
| Client reports malformed | Payload does not match 12-byte header | Check client/server versions and port |
| No packets seen in tcpdump | Capturing wrong interface or wrong port | Capture loopback and check capture filter |
| Sudden RTT spike | Server delay, scheduler, queue, or slow network | Compare RTT against `delay-ms` and capture timestamps |

Large UDP datagrams can suffer IP fragmentation or be dropped if they exceed path limits. This lab uses a tiny payload to focus on sequences and loss. Avoid arbitrarily large datagrams; consider Path MTU and application message limits.

## 15. Cleanup

- Stop the client and server after completing runs.
- Stop tcpdump/Wireshark captures.
- Retain pcap files only if needed for further analysis and in accordance with retention policies.
- Delete capture files containing unnecessary data.
- Do not leave test UDP servers open on public interfaces.

The server defaults to binding `127.0.0.1`, suitable for local practice. If changed to `0.0.0.0` to test between two machines, run only on a controlled network, restrict firewall rules by source IP, and stop the server after testing.

## Self-Check

1. Why does a UDP echo client need a sequence number in the payload?
2. Does a successful `send()` prove the server received the datagram?
3. Do missing echoes measure one-way or round-trip loss?
4. If server logs show seq 9 was echoed but the client did not receive it, what should you check?
5. Why can a client-side timestamp still compute RTT when the server runs on another machine?
6. Which sequences does `--drop-every 10` skip in this program?
7. Why must the client send a burst before collecting echoes to observe out-of-order arrivals?
8. Does UDP automatically retransmit lost datagrams?
9. If the server processes slowly, what can a full receive queue cause?
10. When adding retries, why does the server need deduplication or idempotency?

**Answer hints:** (1) UDP has no transport-layer sequence number; the application identifies messages itself. (2) No; it only indicates the OS accepted the datagram for sending. (3) Round-trip because the client only observes echoes. (4) Return-path capture, timeout, and return route. (5) The client records the timestamp using its own clock and the server echoes the exact value back; the client subtracts using the same clock. (6) Seq 9, 19, 29... on a 0-based count. (7) So multiple datagrams are in flight simultaneously, giving responses an opportunity to arrive out of order. (8) No; the application must design retries if needed. (9) The kernel may drop new datagrams when the queue is full. (10) So a retried request does not trigger duplicate business side effects.
