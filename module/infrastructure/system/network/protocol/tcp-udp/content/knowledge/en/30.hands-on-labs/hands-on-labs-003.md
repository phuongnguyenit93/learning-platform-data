# Simulating a Slow Receiver to Observe Backpressure

A TCP application can send data faster than the receiving application can process it. When the receiver reads from the socket slowly, data accumulates in the kernel's receive buffer. TCP advertises remaining receive capacity using the receive window (rwnd). As the buffer fills, the window shrinks; when no space remains, the receiver can advertise a zero window. The sender must limit in-flight data according to this window. If the sender continues writing, its local send buffer eventually fills as well, and `send` or `sendall` calls slow down.

This phenomenon is a form of **backpressure**: slow consumption at the receiving end propagates signals back to the sending side to throttle its rate. In this hands-on lab, you will run a TCP receiver that intentionally sleeps after each read, a sender that transmits several megabytes while timing `sendall`, and capture packets on loopback to observe the receive window, zero-window notifications, and window updates.

This lab uses localhost so no external server is needed. Exact timings and whether zero window appears depend on the operating system, buffer sizes, and TCP stack; what matters is knowing how to read the signals and explain them.

## Objectives

After completing this lab, you can:

- Create a TCP receiver that intentionally reads data slowly.
- Create a TCP sender that measures individual `sendall` durations and total send time.
- Explain the causal chain from a slow-reading application to a shrinking receive window.
- Identify zero window, zero-window probe, and window update in Wireshark.
- Distinguish receiver flow control from network congestion control.
- Understand why `sendall` completion does not prove the remote application processed the data.
- Compare TCP backpressure with UDP behavior when a receiver is overloaded.
- Adjust buffers, read rates, and data sizes to observe different scenarios.

## 1. The Model to Observe

TCP has two main limits on data in flight over the path:

- **Receive window (rwnd):** the amount of data the receiver can still accept and buffer. The receiver advertises this value in the TCP header.
- **Congestion window (cwnd):** a limit maintained by the sender to control the amount of data in flight in the network, based on congestion control algorithms.

Under normal conditions, the amount of outstanding data a sender can keep in flight is bounded by the smaller of rwnd and cwnd. rwnd reflects the peer's receive capacity; cwnd reflects the sender's estimate of network path capacity.

Backpressure flow in this lab:

~~~text
Receiving application reads slowly
          |
          v
Kernel receive buffer gradually fills up
          |
          v
TCP advertised receive window shrinks
          |
          v
Sender is limited on outstanding bytes
          |
          v
Sender's send buffer accumulates data
          |
          v
send()/sendall() must wait for buffer space to be freed
~~~

If the receiver temporarily has no space left, it may advertise a receive window of 0. The sender stops transmitting new data beyond that window until the receiver reads more data and advertises a larger window. TCP may use zero-window probes to check when the receiver reopens the window.

This is flow control, preventing a sender from overflowing the peer's receive buffer. Congestion control solves a different problem: avoiding overloading the network. A connection can be limited by rwnd even when the network is idle, or by cwnd even when the receiver has plenty of buffer space.

## 2. Environment Setup

You need:

- Python 3.
- Two terminals to run the receiver and sender.
- Wireshark or tcpdump to observe packets.
- Permission to capture on loopback if the operating system requires administrative privileges.

This lab uses address `127.0.0.1` and TCP port `50007`. Traffic does not leave the machine. If this port is in use by another application, change it to the same port value in both programs and the capture filter.

On Linux, the loopback interface is usually named `lo`. On macOS, it is usually `lo0`. On Windows, select Npcap Loopback Adapter in Wireshark. Do not capture on a physical Ethernet interface if the target is localhost traffic.

## 3. Creating the Slow Receiver

Create `slow_receiver.py` with the following content:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 50007
READ_SIZE = 4096
RECEIVE_BUFFER = 16 * 1024
DELAY_SECONDS = 0.02

def main():
    total_received = 0
    last_reported = 0
    started = time.perf_counter()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(1)
        print(f"Listening on {HOST}:{PORT}")

        conn, address = listener.accept()
        with conn:
            conn.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_RCVBUF,
                RECEIVE_BUFFER
            )
            actual_buffer = conn.getsockopt(
                socket.SOL_SOCKET,
                socket.SO_RCVBUF
            )
            print(f"Accepted {address}; SO_RCVBUF={actual_buffer}")

            while True:
                data = conn.recv(READ_SIZE)
                if not data:
                    break

                total_received += len(data)

                if total_received - last_reported >= 256 * 1024:
                    elapsed = time.perf_counter() - started
                    print(
                        f"received={total_received / 1024:.0f} KiB "
                        f"elapsed={elapsed:.2f}s"
                    )
                    last_reported = total_received

                # Simulate slow application processing after each read.
                time.sleep(DELAY_SECONDS)

    elapsed = time.perf_counter() - started
    print(
        f"Finished: {total_received} bytes in {elapsed:.2f}s "
        f"({total_received / max(elapsed, 0.001) / 1024:.1f} KiB/s)"
    )

if __name__ == "__main__":
    main()
~~~

The receiver performs these steps:

1. Binds a socket to localhost port 50007 and listens.
2. Accepts one TCP connection.
3. Sets `SO_RCVBUF` to request a smaller receive buffer for testing.
4. Reads up to 4 KiB per call.
5. Sleeps 20 ms after each read to intentionally reduce consumption rate.
6. Continues reading until the sender closes its send direction and `recv` returns empty data.

`SO_RCVBUF` is the socket buffer size requested from the operating system. The value returned by `getsockopt` may differ from the requested value; Linux often reports a larger value due to kernel overhead accounting and buffer management. TCP window scaling, autotuning, and OS limits also affect the observed receive window. Record the actual value rather than assuming every OS applies exactly 16 KiB.

## 4. Creating the Sender That Times Writes

Create `slow_sender.py`:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 50007
SEND_BUFFER = 16 * 1024
TOTAL_BYTES = 2 * 1024 * 1024
CHUNK_SIZE = 16 * 1024

def main():
    payload = b"x" * CHUNK_SIZE
    sent_total = 0
    slow_calls = 0
    max_call_seconds = 0.0
    started = time.perf_counter()

    with socket.create_connection((HOST, PORT), timeout=10.0) as sock:
        sock.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_SNDBUF,
            SEND_BUFFER
        )
        actual_buffer = sock.getsockopt(
            socket.SOL_SOCKET,
            socket.SO_SNDBUF
        )
        print(f"Connected; SO_SNDBUF={actual_buffer}")

        chunk_count = (TOTAL_BYTES + CHUNK_SIZE - 1) // CHUNK_SIZE

        for index in range(chunk_count):
            remaining = TOTAL_BYTES - sent_total
            block = payload[:min(CHUNK_SIZE, remaining)]

            call_started = time.perf_counter()
            sock.sendall(block)
            call_seconds = time.perf_counter() - call_started

            sent_total += len(block)
            max_call_seconds = max(max_call_seconds, call_seconds)

            if call_seconds >= 0.02:
                slow_calls += 1

            if (index + 1) % 8 == 0 or sent_total == TOTAL_BYTES:
                elapsed = time.perf_counter() - started
                print(
                    f"sent={sent_total / 1024:.0f} KiB "
                    f"elapsed={elapsed:.2f}s "
                    f"last_sendall={call_seconds * 1000:.1f}ms "
                    f"max_sendall={max_call_seconds * 1000:.1f}ms"
                )

        # Signal that the sender has no more bytes to send.
        sock.shutdown(socket.SHUT_WR)

    elapsed = time.perf_counter() - started
    print(
        f"Finished: {sent_total} bytes in {elapsed:.2f}s; "
        f"slow_sendall_calls={slow_calls}; "
        f"max_sendall={max_call_seconds * 1000:.1f}ms"
    )

if __name__ == "__main__":
    main()
~~~

The sender transmits 2 MiB in 16 KiB chunks. Each `sendall` call is timed using `time.perf_counter`. While local buffers still have space, `sendall` can finish quickly. When the receiver reads slowly and the associated windows/buffers fill up, some `sendall` calls take noticeably longer because they must wait for TCP to allow sending more data.

Note: `sendall` completing means all bytes have been handed off to the local socket layer per the API. It does not prove that the receiving application has read, parsed, or processed those bytes. The sender only knows the peer received them at the TCP layer via ACKs; business processing requires a separate application-layer acknowledgment.

## 5. Initial Test Run

Open two terminals.

**Terminal 1 — run receiver:**

~~~bash
python slow_receiver.py
~~~

Wait for the `Listening` message.

**Terminal 2 — run sender:**

~~~bash
python slow_sender.py
~~~

Observe:

- The receiver prints increasing byte counts over time.
- The sender may send quickly at first because the kernel still has buffer space.
- Once buffers/windows fill up, some `sendall` calls take noticeably longer.
- Total send time reflects the consumption rate of the entire processing path, not just the Python loop speed.

If the sender finishes immediately on your operating system, that does not prove backpressure failed. The kernel may use large receive buffers, autotuning, or different loopback behavior. Follow the tuning steps in Section 10 and inspect the packet capture.

## 6. Capturing Packets on Loopback

Start capturing before running the sender. On Linux:

~~~bash
sudo tcpdump -i lo -nn -s 0 -w slow-receiver.pcap \
  'tcp port 50007'
~~~

On macOS, change the interface to `lo0`:

~~~bash
sudo tcpdump -i lo0 -nn -s 0 -w slow-receiver.pcap \
  'tcp port 50007'
~~~

On Windows, select Npcap Loopback Adapter in Wireshark and use the capture filter:

~~~text
tcp port 50007
~~~

Once the capture starts, run the receiver and then the sender. When the sender finishes and the receiver has read all data, stop the capture.

In Wireshark, apply display filters:

| Filter | What to Observe |
|---|---|
| tcp.port == 50007 | All packets of the test connection |
| tcp.analysis.zero_window | Receiver advertises a receive window of 0 |
| tcp.analysis.window_update | Receiver advertises a larger window after reading more data |
| tcp.analysis.zero_window_probe | Sender probes while peer advertises zero window |
| tcp.analysis.retransmission | Segments flagged by Wireshark as retransmissions |

Filter names may vary slightly across Wireshark versions; use autocomplete to confirm supported fields.

## 7. Reading Receive Window Progression

Select a packet sent from the receiver to the sender and expand the TCP section in Packet Details. Inspect:

- Window size value: the window value advertised in the TCP header.
- Window scale factor: the scaling factor negotiated in SYN/SYN-ACK, if present.
- Calculated window size: the receive window after applying window scaling.
- Source/destination ports to identify packet direction.

You may observe the general progression:

~~~text
Receiver reads fast initially
    |
    v
Advertised window remains large
    |
    v
Sender continues transferring data
    |
    v
Receiver reads slower than incoming data rate
    |
    v
Receive buffer fills up; advertised window shrinks
    |
    v
ZeroWindow may appear
    |
    v
Receiver reads more and sends Window Update
    |
    v
Sender resumes transmitting data
~~~

If the receive window drops to 0, the receiver is indicating it currently has no space to accept additional data within the TCP window. The sender must stop sending new data beyond this limit. To prevent both sides from never noticing when the window reopens, TCP uses a persist mechanism; the sender may send zero-window probes on a timer.

When the receiver reads more data, buffer space is freed and the receiver may send a window update with a non-zero value. The sender then resumes transmitting. A window update is not a business ACK; it only signals receive capacity at the TCP layer.

## 8. Why Can sendall Be Slow?

`sendall` tries to send the entire buffer passed to it. It may need multiple internal writes and wait when the socket cannot accept more data. Blocking or waiting can occur when:

- The peer's receive window is small or 0.
- The sender's congestion window restricts in-flight data.
- The local socket send buffer is full.
- The receiver or network processes data slowly.
- The operating system schedules processes unevenly.

In this lab, the receiver sleeps after each `recv`, keeping application consumption rate low. The kernel receive buffer accumulates data; when space runs out, TCP reduces the advertised window. When the sender can no longer push bytes into its send buffer, `sendall` begins waiting.

Not every slow `sendall` is caused by a zero window. Congestion control, CPU scheduling, small buffers, or host load can also contribute. Correlate `sendall` timings with window advertisements, RTT, retransmissions, and socket statistics.

## 9. Distinguishing Flow Control from Congestion Control

| Mechanism | What Does It Protect? | Primary Signal | In This Lab |
|---|---|---|---|
| Flow control | Receiver's receive buffer | Advertised receive window (rwnd) | Slow-reading receiver causes window to shrink |
| Congestion control | Network path capacity | Congestion window (cwnd), ACKs, loss/ECN, and RTT | Loopback typically shows little network congestion |
| Application backpressure | Application queues and resources | Queue depth, permits, pause/resume, or app feedback | Receiver intentionally reduces read rate |

rwnd appears in the TCP header as the advertised window, potentially scaled by window scaling. cwnd is internal sender state and is not directly advertised in the TCP header. Outstanding data is generally bounded by both.

Application-layer backpressure can start before TCP. For example, a server has a bounded work queue. When the queue is full, the server pauses reading from the socket; this causes the kernel receive buffer to fill, the advertised window to shrink, and pressure to propagate back to the sender. This is how TCP flow control supports an application backpressure design.

## 10. Experimenting with Rates and Buffers

Make one change at a time to understand cause-and-effect relationships.

### Experiment A — Fast-Reading Receiver

In `slow_receiver.py`, set:

~~~python
DELAY_SECONDS = 0.0
~~~

Re-run the receiver and sender. Compare total send time and per-`sendall` durations. Typically the receiver consumes data faster, so the sender waits less and the receive window may never drop to 0.

### Experiment B — Slower Receiver

Change to:

~~~python
DELAY_SECONDS = 0.05
~~~

The receiver processes one 4 KiB block every 50 ms, corresponding to an application consumption rate of roughly 80 KiB/s before overhead. The sender may wait noticeably longer. Avoid letting the program run too long; you can lower `TOTAL_BYTES` to shorten the test.

### Experiment C — Reducing Receive Buffer

Change:

~~~python
RECEIVE_BUFFER = 8 * 1024
~~~

Observe the actual `SO_RCVBUF` value reported by the OS and inspect how the receive window changes. Some operating systems enforce minimum limits or adjust buffers; you cannot assume the on-the-wire window equals the exact byte count passed to `setsockopt`.

### Experiment D — Increasing Data Volume

Change in the sender:

~~~python
TOTAL_BYTES = 8 * 1024 * 1024
~~~

Increasing data volume makes buffer accumulation easier to observe, though runtime increases. Only increase it if the 2 MiB test did not produce clear window changes.

Record results:

| Run | Receiver Delay | Actual SO_RCVBUF | Total Bytes | Total Sender Time | Zero Window? |
|---|---:|---:|---:|---:|---|
| A | 0 ms | Record actual value | 2 MiB | Record result | Yes/No |
| B | 20 ms | Record actual value | 2 MiB | Record result | Yes/No |
| C | 50 ms | Record actual value | 2 MiB | Record result | Yes/No |
| D | 50 ms | Record actual value | 8 MiB | Record result | Yes/No |

Do not compare numbers across machines as an absolute benchmark. Compare runs on the same machine, same OS version, and same capture configuration.

## 11. Inspecting Socket States on Linux

While the sender and receiver are running, open a third terminal:

~~~bash
ss -tinm
~~~

Find the connection on port `50007`. Depending on kernel and iproute2 versions, the output may include RTT, retransmissions, congestion window, send/receive queue info, and socket memory.

Useful fields may include:

- Send-Q: data queued to be sent or processed according to socket display conventions.
- Recv-Q: data received by the socket that the application has not read yet.
- rtt/rto: round-trip time estimate and retransmission timeout.
- cwnd: sender-side congestion window.
- retrans: retransmission details if provided by the kernel.

The exact meaning of Send-Q/Recv-Q depends on socket type and observed state. Do not treat a single metric as complete proof; cross-check with packet captures and application logs.

## 12. What Happens If the Same Test Uses UDP?

UDP has no end-to-end receive window and no built-in flow control equivalent to TCP. If a receiver reads datagrams slowly, the UDP socket's receive queue can fill up. When that happens, the kernel may drop incoming datagrams; the sender typically does not slow down automatically just because the receiver cannot keep up.

~~~text
TCP:
Receiver reads slowly
      |
      v
rwnd shrinks / zero window
      |
      v
Sender is throttled
      |
      v
sendall may have to wait

UDP:
Receiver reads slowly
      |
      v
UDP receive queue fills up
      |
      v
New datagrams may be dropped
      |
      v
Sender can keep sending
~~~

If a UDP application needs backpressure, it must be built at the application layer. For example:

- The receiver sends credit/ACK messages so the sender only transmits within allowed limits.
- The sender uses a rate limiter or pacing.
- The receiver advertises capacity or queue depth.
- The sender reduces rate upon receiving an overload notification.
- The application uses sequence numbers to detect lost datagrams and an appropriate retry policy.

Not every datagram should be retransmitted. For real-time media, dropping an outdated frame may be better than resending it past its deadline. For telemetry or control commands, design reliability and deadlines according to business requirements.

## 13. Troubleshooting When Backpressure Is Not Observed

If the sender finishes too quickly or Wireshark does not show zero window, check:

1. Is the receiver actually running and using the right port?
2. Is the sender transmitting significantly more data than total socket buffers?
3. What is the actual `SO_RCVBUF` applied by the operating system?
4. Is the receiver sleeping after every read?
5. Is the capture on the correct loopback interface and port?
6. Is Wireshark decoding the right TCP stream and both directions?
7. Are capture drops or packet offloads altering what is displayed?
8. Does the OS use autotuning or buffer minimums that override the requested setting?

Try increasing `TOTAL_BYTES`, lowering `RECEIVE_BUFFER`, or increasing `DELAY_SECONDS` one step at a time. Avoid changing everything at once because it makes it hard to identify which factor caused the difference.

Zero window does not have to appear in every run. If the sender is slower than the receiver, buffers will not fill. If kernel buffers are large, 2 MiB of data may not be enough to drive the window to 0. If the capture misses the receiver-to-sender direction, you may miss advertised window updates even when they occurred.

## 14. Post-Test Cleanup

- Stop the tcpdump or Wireshark capture.
- Wait for the sender and receiver to exit normally.
- Close remaining terminals or processes.
- Delete pcap files if no longer needed and follow retention policies.
- Do not leave a test receiver listening on the test port after finishing.

If a program is interrupted mid-run, terminate both receiver and sender processes and verify the port has been released before running again.

## 15. Common Misconceptions

- **If the receiver reads slowly, the sender blocks immediately.** False; data can accumulate in the send buffer, network, and receive buffer before backpressure reaches the sending application.
- **Zero window is a sign of Internet congestion.** False; zero window reports that the receiver has no remaining receive capacity, not network congestion.
- **Congestion window and receive window are the same.** False; cwnd is managed by the sender to control network load, while rwnd is advertised by the receiver to protect its buffer.
- **`sendall` returning means the receiver processed the data.** False; it only reports that all bytes were handed to the local socket layer per the API.
- **Every slow `sendall` is caused by zero window.** False; congestion control, scheduling, CPU, buffers, and RTT also contribute.
- **TCP zero window immediately drops data.** False; the sender stops sending new data beyond the window and uses persist probes to check when the window reopens.
- **UDP automatically slows down when a receiver cannot keep up.** False; UDP has no built-in flow control; datagrams may be dropped when the receive queue fills.
- **`SO_RCVBUF` equals the exact advertised window.** False; kernel accounting, window scaling, autotuning, and platform limits affect the actual value.
- **Not seeing zero window means there is no backpressure.** False; a sender can still be throttled by a small window, buffers, or congestion control without hitting zero window.

## Self-Check

1. Why does a slow-reading receiver cause the kernel receive buffer to fill?
2. How does rwnd differ from cwnd in purpose and where it is managed?
3. What does zero window tell the sender?
4. When the receiver reads more data, what does a window update mean?
5. Why can the sender transmit fast initially before `sendall` starts slowing down?
6. Does `sendall` completing prove that the server application processed the data?
7. Why can a slow UDP receiver drop datagrams without automatically slowing down the sender?
8. If zero window is not visible in a capture, what factors should be checked?

**Answer hints:** (1) The application drains data from the socket slower than it arrives, causing the receive queue to accumulate. (2) rwnd protects the peer's receive buffer and is advertised in the TCP header; cwnd is managed by the sender to avoid overloading the network. (3) The receiver currently has no receive capacity to accept more bytes within the window. (4) The receiver freed buffer space and advertised greater receive capacity. (5) The kernel initially has free buffer space; once buffers and windows fill, the sender must wait. (6) No; it only confirms data was handed to the local socket layer per the API. (7) UDP has no built-in flow control; a full receive queue can drop datagrams. (8) Check the interface/direction, data volume, actual `SO_RCVBUF`, receiver delay, capture drops, and autotuning.
