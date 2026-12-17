# Comparing Small-Packet Transmission with TCP_NODELAY Enabled and Disabled

A TCP application may call `send()` repeatedly to transmit very small chunks of data. However, each `send()` call does not correspond to a separate TCP segment on the network. TCP is a byte stream; the kernel may coalesce multiple writes into one segment, split data across multiple segments, or delay sending part of the data to reduce packet count.

**Nagle's algorithm** is a TCP mechanism that reduces the number of small segments by holding small writes while unacknowledged data is still outstanding, then sending when more data can be coalesced or when the outstanding data has been acknowledged. The `TCP_NODELAY` socket option disables Nagle's algorithm for that socket, making small writes eligible to be sent sooner. This can lower latency for interactive applications, though it can also increase segment count, packet rate, header overhead, and processing cost.

In this hands-on lab, you will run the same workload of many small records with `TCP_NODELAY` disabled and enabled, keeping record size, send count, write interval, and RTT constant. You will then measure completion time in the application, inspect packets with tcpdump/Wireshark, and explain why the results may differ. The goal is to understand real TCP stack behavior rather than assuming one `send()` always produces one packet.

## 1. Objectives and Expected Outcomes

After completing this lab, you can:

- Explain Nagle's algorithm and why TCP coalesces small writes.
- Enable and disable `TCP_NODELAY` on a TCP socket.
- Generate a repeatable workload with fixed-size small records.
- Measure total transfer completion time and compare multiple runs.
- Use packet captures to inspect segment counts, payload lengths, ACKs, and transmission timing.
- Recognize the effects of RTT, delayed ACK, packet offload, and application buffering.
- Choose `TCP_NODELAY` based on a workload's latency and packet rate requirements.

The outcome is not necessarily "enabled is always faster." When data is sent in one large batch or ACKs return very quickly, the difference may be minimal. When an application sends very small pieces while data is still outstanding and RTT is significant, disabling Nagle can allow those small pieces to be sent sooner.

## 2. Nagle's Algorithm and TCP_NODELAY

### Why Does Nagle Exist?

If an application sends one byte or a few bytes at a time, TCP could generate a large number of tiny segments. Each segment carries IP/TCP headers, consuming processing resources at the sender, receiver, and network devices. Nagle's algorithm mitigates excessive small segments by:

1. Allowing one small segment to be sent when no data is currently outstanding.
2. Holding subsequent small writes in the send buffer while unacknowledged data remains outstanding.
3. Sending the coalesced data when an ACK confirms the outstanding data or when enough data accumulates to form a larger segment.

This is a conceptual description; exact behavior also depends on socket state, MSS size, outstanding data, ACKs, kernel batching, and other options.

### What Does TCP_NODELAY Do?

`TCP_NODELAY` is a TCP-layer socket option:

- Value `0`: Nagle is permitted (common default behavior).
- Value `1`: disables Nagle for the socket; small data can be sent without waiting for Nagle coalescing conditions.

`TCP_NODELAY` does not:

- Turn TCP into a message-oriented protocol.
- Guarantee that each `send()` creates exactly one segment or one packet.
- Disable delayed ACK at the receiver.
- Disable congestion control, flow control, or retransmission.
- Bypass MSS, MTU, pacing, send buffers, or network stack limits.
- Guarantee a packet appears on the wire at the exact moment `send()` is called.

The kernel and NIC may still coalesce or segment data due to batching, TSO/GSO/GRO, the scheduler, and other mechanisms. `TCP_NODELAY` controls Nagle; it is not a "one write equals one packet" command.

## 3. How Are Nagle and Delayed ACK Related?

Delayed ACK is a receiver-side mechanism that allows delaying an ACK briefly so multiple segments can be acknowledged together or an ACK can be piggybacked onto return data. It differs from Nagle:

| Mechanism | Operating Side | Goal |
|---|---|---|
| Nagle | Sender | Reduce small segments while unacknowledged data is outstanding |
| Delayed ACK | Receiver | Reduce ACK count by delaying ACKs in certain situations |
| TCP_NODELAY | Sender socket configuration | Disable Nagle on the socket |

In some small request/response patterns, the two mechanisms can interact to cause noticeable delays: the sender holds small data waiting for an ACK due to Nagle, while the receiver delays sending the ACK due to delayed ACK. This is commonly called the Nagle/delayed-ACK interaction. Not every OS or traffic pattern exhibits this identically; ACK behavior depends on the TCP stack and data pattern.

Disabling Nagle can eliminate the Nagle-induced wait at the sender, but it does not disable delayed ACK at the receiver. If an application is delayed by slow server processing, scheduling, queues, or extra round trips, `TCP_NODELAY` alone will not fix it.

## 4. Setting Up the Lab Environment

You need:

- Two endpoints capable of TCP communication; these can be two Linux hosts, VMs, or two network namespaces in a lab.
- Python 3 on both sides.
- Permission to capture packets using tcpdump or Wireshark.
- A test TCP port, such as `9000`.
- To observe a clear difference, a sufficiently large and stable RTT, such as 20–50 ms.

Avoid running client and server solely on loopback and drawing conclusions about high-RTT networks. Loopback has very low latency, so ACKs may return before subsequent writes happen, yielding nearly identical results.

### Recording the Baseline

Before testing, record:

| Parameter | Value to Record |
|---|---|
| Client/server IP | Actual addresses of both endpoints |
| Baseline RTT | RTT without workload running |
| MTU/MSS | Interface MTU and observed TCP MSS |
| Record count | e.g., 200 records |
| Record size | e.g., 16 bytes |
| Send interval | e.g., 1 ms |
| OS/Python versions | To reproduce results |
| Capture point | Interface and capture location |

Keep these parameters identical between both modes. Only change `TCP_NODELAY`.

## 5. Creating a TCP Server to Receive Small Records

TCP does not preserve boundaries between `send()` calls. The server must determine record boundaries itself. In this lab, each record has a fixed size of 16 bytes: the first 4 bytes contain a sequence number, and the remaining 12 bytes are padding.

Save the following as `server.py` on the receiving host:

~~~python
import socket
import struct

HOST = "0.0.0.0"
PORT = 9000
FRAME_SIZE = 16


def recv_exact(conn, size):
    data = bytearray()
    while len(data) < size:
        part = conn.recv(size - len(data))
        if not part:
            if not data:
                return None
            raise RuntimeError("Connection closed in the middle of a record")
        data.extend(part)
    return bytes(data)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen()
    print(f"Listening on {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        with conn:
            count = 0
            while True:
                frame = recv_exact(conn, FRAME_SIZE)
                if frame is None:
                    break
                sequence = struct.unpack("!I", frame[:4])[0]
                if sequence != count:
                    raise RuntimeError(
                        f"Expected sequence {count}, received {sequence}"
                    )
                count += 1

            conn.sendall(struct.pack("!I", count))
            print(f"{peer}: received {count} records")
~~~

The server reads 16 exact bytes for each record, regardless of whether TCP delivers the data in one or many `recv()` calls. When the client closes its send direction, the server returns the number of received records. The server continues waiting for new connections so multiple test runs can be executed.

Start the server:

~~~bash
python3 server.py
~~~

Ensure the lab firewall permits TCP port `9000`. If the server runs inside a container or VM, verify port mapping and the address the client can actually reach.

## 6. Creating a Client That Can Toggle TCP_NODELAY

The client sends a series of 16-byte records. The `--nodelay off` argument sets `TCP_NODELAY=0`; `--nodelay on` sets `TCP_NODELAY=1`.

Save as `client.py` on the sending host:

~~~python
import argparse
import socket
import struct
import time

FRAME_SIZE = 16


def recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise RuntimeError("Server closed connection before returning result")
        data.extend(part)
    return bytes(data)


parser = argparse.ArgumentParser()
parser.add_argument("--host", required=True)
parser.add_argument("--port", type=int, default=9000)
parser.add_argument("--nodelay", choices=("on", "off"), default="off")
parser.add_argument("--count", type=int, default=200)
parser.add_argument("--interval-ms", type=float, default=1.0)
args = parser.parse_args()

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    enabled = 1 if args.nodelay == "on" else 0
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, enabled)
    sock.connect((args.host, args.port))

    start = time.perf_counter()
    for sequence in range(args.count):
        frame = struct.pack("!I", sequence) + (b"x" * 12)
        sock.sendall(frame)
        if args.interval_ms > 0:
            time.sleep(args.interval_ms / 1000.0)

    sock.shutdown(socket.SHUT_WR)
    reply = recv_exact(sock, 4)
    elapsed = time.perf_counter() - start

received = struct.unpack("!I", reply)[0]
if received != args.count:
    raise RuntimeError(
        f"Expected {args.count} records, server received {received}"
    )

print(
    f"TCP_NODELAY={args.nodelay}, records={received}, "
    f"elapsed={elapsed * 1000:.2f} ms"
)
~~~

Test with Nagle allowed:

~~~bash
python3 client.py --host 192.0.2.20 --nodelay off --count 200 --interval-ms 1
~~~

Then run again with Nagle disabled:

~~~bash
python3 client.py --host 192.0.2.20 --nodelay on --count 200 --interval-ms 1
~~~

Replace `192.0.2.20` with the server address in your lab. Both commands must use the same server, record count, record size, and send interval.

## 7. Creating Stable RTT in the Lab

If two hosts on the same LAN have very low RTT, the difference between the two modes may be hard to notice. You can use a lab path with known latency, or Linux `tc netem` to add egress delay on both endpoints.

Example on both ends of a veth pair in network namespaces:

~~~bash
# Run in the client namespace, on interface veth-client
sudo ip netns exec ns-client tc qdisc replace dev veth-client root netem delay 10ms

# Run in the server namespace, on interface veth-server
sudo ip netns exec ns-server tc qdisc replace dev veth-server root netem delay 10ms
~~~

Each direction adds about 10 ms, increasing RTT by approximately 20 ms. Namespace and interface names are examples only; use your actual lab topology. If delay is added in only one direction, RTT increases only by approximately that delay.

Remove the configuration after testing:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-client root
sudo ip netns exec ns-server tc qdisc del dev veth-server root
~~~

Only apply `tc` in a lab or on authorized interfaces. `replace ... root` replaces the current root qdisc on the interface and can overwrite existing queueing/shaping rules.

## 8. Capturing Packets to Observe Both Modes

On the interface facing the server, capture TCP port `9000`:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-test.pcap 'tcp port 9000'
~~~

Run one pass with `TCP_NODELAY=off`, stop the capture or save to a separate file; then capture another file for the `TCP_NODELAY=on` pass. For example:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-off.pcap 'tcp port 9000'
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-on.pcap 'tcp port 9000'
~~~

The two commands above illustrate two separate captures; do not run them simultaneously if you want separated results. You can capture on the client or server, but you must use the same capture point when comparing. Capturing at the receiver typically shows packets that actually arrived; capturing on the sending host can be affected by TSO/GSO.

Quick read with tcpdump:

~~~bash
tcpdump -nn -tttt -r nodelay-off.pcap 'tcp port 9000'
tcpdump -nn -tttt -r nodelay-on.pcap 'tcp port 9000'
~~~

To inspect sequence numbers, ACKs, and TCP details:

~~~bash
tcpdump -nn -S -vv -r nodelay-off.pcap 'tcp port 9000'
~~~

In Wireshark, useful display filters:

~~~text
tcp.port == 9000
tcp.len > 0
tcp.analysis.ack_rtt
tcp.analysis.retransmission
tcp.flags.ack == 1
~~~

`tcp.len > 0` filters segments with a TCP payload. Pure ACK segments typically have a TCP payload length of 0. Check timestamps, TCP payload length, sequence/ACK numbers, and segment counts; do not just count total packets because handshake, pure ACKs, and FIN/RST also appear in the capture.

## 9. What to Observe

For each mode, record:

| Metric | How to Observe | Meaning |
|---|---|---|
| Total client duration | Client output | Time to send batch and receive completion acknowledgment |
| Records received by server | Server output | Confirms complete application data |
| TCP segments with payload | `tcp.len > 0` in Wireshark | Degree of data coalescing or splitting |
| Payload size per segment | TCP payload length | How many data bytes are in each segment |
| Inter-segment time gap | Packet timestamps | Whether data is sent in bursts or spaced evenly |
| ACK and RTT | TCP analysis/sequence graph | Data acknowledgment feedback |
| Retransmissions | `tcp.analysis.retransmission` | Packets that had to be retransmitted |

Common expectations when RTT is sufficiently high and the application sends small chunks at short intervals:

- With `TCP_NODELAY=off`, several small writes may be held and coalesced before sending.
- With `TCP_NODELAY=on`, small writes may be sent sooner, producing more segments with smaller payloads.
- Completion time for interactive workloads may decrease when `TCP_NODELAY` is enabled.
- Segment or packet count may increase when `TCP_NODELAY` is enabled.

These are observable tendencies, not guaranteed results. If ACKs return quickly, the kernel coalesces data differently, or the workload already sends in large batches, the two captures may look nearly identical.

## 10. Experimental Results Table

Run at least 5 trials for each mode. Alternate execution order between runs so background load or network state does not consistently favor one mode.

| Run | TCP_NODELAY | Baseline RTT | Completion Time | Segments with Payload | Retransmissions |
|---:|---|---:|---:|---:|---:|
| 1 | Off | 20 ms | … | … | … |
| 2 | On | 20 ms | … | … | … |
| 3 | On | 20 ms | … | … | … |
| 4 | Off | 20 ms | … | … | … |
| 5 | Off | 20 ms | … | … | … |
| 6 | On | 20 ms | … | … | … |

Compute the median for completion time and segment count. If you want to report p95, you need enough runs for the percentile to be meaningful; 5 runs are only suitable for illustration, not production performance conclusions.

Do not treat placeholder numbers in this guide as actual results. Record the interface, RTT, record count, send interval, and capture location so others can reproduce your findings.

## 11. Varying RTT and Write Intervals

`TCP_NODELAY` usually has a more visible impact when:

- RTT is large enough that prior data is still unacknowledged when the next write occurs.
- The application issues many small writes.
- Writes occur close together, before the ACK returns.

Keep the record count constant and vary one factor at a time:

| Test | RTT | Write Interval | What to Observe |
|---|---:|---:|---|
| A | Very low | 1 ms | ACKs may return quickly; difference may be small |
| B | 20 ms | 1 ms | Nagle may coalesce writes while data is outstanding |
| C | 20 ms | 20 ms | ACKs may return before the next write; difference may shrink |
| D | 50 ms | 1 ms | Data stays outstanding longer; observe coalescing and latency |

These are hypotheses to test. ACK policy, pacing, scheduler, congestion window, delayed ACK, and packet offload can make results vary across systems.

## 12. Why Does Server recv() Not Reveal send() Boundaries?

TCP provides an ordered byte stream. If the client calls:

~~~python
sock.sendall(b"A")
sock.sendall(b"B")
sock.sendall(b"C")
~~~

The server may receive `b"ABC"` in a single `recv(3)`, or receive `b"A"` then `b"BC"`, or receive one byte at a time. TCP does not store the boundaries of the three send calls.

Therefore, this lab uses `recv_exact()` to reconstruct 16-byte records from the stream. Record boundaries are defined by the application protocol using fixed length, length prefix, or delimiters; TCP does not preserve them automatically.

A packet capture may show TCP segments containing 16, 32, or more bytes, while the application reads differently. Do not infer the number of `send()` calls from the number of `recv()` calls, or vice versa.

## 13. When Should TCP_NODELAY Be Enabled?

`TCP_NODELAY` may be appropriate for:

- Small, latency-sensitive request/response protocols.
- Games or interactive applications sending frequent small updates.
- Remote terminals or device control, where small writes need to be sent promptly.
- Applications sending many small frames where waiting to coalesce causes measurable latency.

Nagle may still be beneficial for:

- Applications sending many consecutive small pieces that do not need each piece to arrive immediately.
- Bulk transfer workloads that can already coalesce data into large buffers.
- Applications needing to reduce packet rate, header overhead, and interrupt/processing costs.

Do not enable `TCP_NODELAY` globally on every socket just because a small benchmark shows lower latency. Configure it per socket and workload, measure both latency and packet rate, and test the impact under many concurrent connections.

## 14. Alternatives: Batching, Write Buffering, and TCP_CORK

Applications can proactively batch data before calling send:

- Build a single buffer containing multiple small fields and send it once.
- Use `writev()`/`sendmsg()` to send multiple memory regions in a single system call (the kernel still decides packetization).
- Use application-layer buffering to avoid excessive syscalls.
- On Linux, `TCP_CORK` can hold data to coalesce into larger segments in certain cases; you must uncork properly and understand its interaction with `TCP_NODELAY`.

These techniques serve different goals. `TCP_NODELAY` reduces Nagle-induced waiting; batching reduces write calls and can increase segment size. For protocols with headers and payloads, combining header and payload into a single buffer is usually more predictable than sending separate small pieces.

## 15. Factors That Can Skew Results

- **RTT too low:** ACKs return before the next write, giving Nagle little opportunity to coalesce.
- **Delayed ACK:** ACK policies vary across operating systems and can interact with Nagle.
- **TCP offload:** TSO/GSO on the sender or GRO/LRO on the receiver makes host packet captures look like larger segments than actually traverse the wire.
- **Capture point:** capturing on the sending host, receiving host, or a switch mirror port can show different packetization.
- **Application buffering:** libraries, runtimes, or TLS may buffer writes before calling the socket.
- **Scheduler and CPU:** a 1 ms sleep does not guarantee the thread wakes up after exactly 1 ms.
- **Packet loss/retransmission:** alters completion time and the amount of outstanding data.
- **Congestion control/pacing:** can limit when packets are transmitted even with Nagle disabled.
- **Interference from other workloads:** backups, updates, or other users can alter RTT and queues.
- **Inconsistent conditions:** changing record count, payload size, or RTT between runs invalidates the comparison.

If you need to confirm the exact packets on the wire, capture at an appropriate network device or at the receiver, and account for offload. Do not disable offload in production just to get a "clean" capture without understanding the impact and having a rollback plan.

## 16. Process for Drawing Conclusions from Data

When tests finish, answer in order:

1. Did both modes have the same record count and application byte count?
2. Were baseline RTT and background load comparable?
3. How much did median completion time change?
4. How did the count and payload size of segments with payload distribute?
5. Were there any retransmissions or packet losses?
6. Was the observed change repeatable across multiple runs?
7. Can the difference be explained by Nagle, ACK timing, or another factor?
8. Does the real application prioritize latency or packet efficiency?

A sound conclusion might read: "In a 20 ms RTT lab with a 200-record × 16-byte workload spaced 1 ms apart, enabling `TCP_NODELAY` reduced median completion time while increasing the number of small segments. When send spacing approached RTT, the difference shrank. Because the real workload is latency-sensitive, the option is enabled for this socket while continuing to monitor packet rate."

This is only an example phrasing; replace it with actual figures from your environment. If the two modes do not differ significantly, that is also a valid result: the current workload or stack is not noticeably constrained by Nagle.

## 17. Common Misconceptions

- **One `send()` equals one TCP segment.** TCP is a byte stream and the kernel may coalesce or split writes.
- **`TCP_NODELAY` creates message boundaries.** Applications still need framing.
- **`TCP_NODELAY` disables delayed ACK.** The two mechanisms operate on opposite ends.
- **`TCP_NODELAY` guarantees packets hit the wire immediately.** Pacing, congestion control, scheduling, and offload still apply.
- **Enabling `TCP_NODELAY` can increase packet rate.** Lower latency can come with more small segments and higher overhead.
- **Nagle always slows applications down.** When ACKs return quickly or the application batches writes, the difference can be negligible.
- **Seeing no difference proves the option does not work.** The workload may simply not trigger Nagle delays.
- **Host packet captures can be affected by offload.** Check the capture location and capture at the receiver when needed.
- **UDP does not use `TCP_NODELAY`.** This is a TCP-specific socket option.
- **Do not optimize based on a single benchmark.** Repeat trials and test a workload close to the real application.

## Self-Check

1. Which type of packet does Nagle's algorithm try to reduce, and based on what state?
2. When `TCP_NODELAY=1` is set, what changes and what remains controlled by the TCP stack?
3. Why does one `send()` not correspond to one `recv()` at the peer?
4. How does delayed ACK differ from Nagle?
5. Why should controlled RTT be added when trying to observe the difference between both modes?
6. If enabling `TCP_NODELAY` increases segment count while reducing completion time, what is the trade-off?
7. Why is it important to capture at the same point and check TSO/GSO/GRO?
8. When should batching be preferred over enabling `TCP_NODELAY`?

**Answer hints:** (1) Nagle reduces small TCP segments when unacknowledged data is still outstanding by holding small writes to coalesce more data. (2) Nagle is disabled on the socket so small writes are eligible to be sent earlier; TCP still controls flow, congestion, retransmission, pacing, and packetization. (3) TCP is a byte stream and does not preserve write boundaries; a receiver can receive part of a write or multiple writes in one `recv`. (4) Nagle runs on the sender to limit small segments; delayed ACK runs on the receiver to delay ACKs in certain scenarios. (5) A larger RTT keeps prior data outstanding when the next write occurs, creating conditions to observe Nagle. (6) Trading lower latency for higher packet rate/header overhead and processing cost. (7) Capture location and offload can make displayed packets differ from actual packets on the wire. (8) When the application can coalesce data without exceeding latency requirements and wants to reduce syscalls and small segments.
