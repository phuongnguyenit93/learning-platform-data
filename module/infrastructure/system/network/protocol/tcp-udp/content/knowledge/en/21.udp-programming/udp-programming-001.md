# Designing a Minimal UDP Sender and Receiver

UDP allows an application to send independent **datagrams** without establishing a connection beforehand. A sender creates a socket and sends data to a destination IP address and port using `sendto()`. A receiver creates a socket, binds to a local address/port, and receives datagrams using `recvfrom()`. Each receive operation returns one datagram along with the sender's source address.

UDP preserves datagram boundaries, but it does not guarantee that a datagram arrives, arrives in order, or arrives only once. A successful `sendto()` only indicates that the local operating system accepted the data for transmission; it does not confirm that the receiver received or processed it. The application must decide whether it needs ACKs, retries, sequence numbers, timeouts, or data validation.

After this lesson, you will be able to:

- Describe the minimal UDP socket lifecycle on both the sender and the receiver.
- Write Python programs using `socket()`, `bind()`, `sendto()`, and `recvfrom()`.
- Distinguish UDP `connect()` from TCP `connect()`.
- Handle timeouts, socket errors, empty datagrams, and invalid payloads.
- Explain datagram boundaries, receive buffer limits, and IP fragmentation risks.
- Design a small application header containing version, message type, sequence number, and request ID.
- Decide when ACKs/retries are needed and why retries must be bounded.
- Add rate control, congestion awareness, and security measures for a UDP application.
- Test the sender/receiver using loopback, Wireshark, and OS tools.

## 1. UDP Sockets Operate on Datagrams

UDP is a connectionless transport protocol. It has no handshake like TCP and does not maintain a byte stream. When the application sends one datagram, the receiver receives one separate datagram, provided the packet reaches the socket and is delivered to the application by the OS.

Key characteristics to remember:

- Each `sendto()` call creates an independent UDP datagram.
- Each `recvfrom()` call retrieves at most one datagram; it does not concatenate bytes from multiple datagrams into a single stream.
- Datagrams can be lost, delayed, reordered, or duplicated.
- UDP does not automatically retransmit, has no UDP-layer ACK, and has no built-in flow or congestion control like TCP.
- An empty datagram with length 0 is valid; do not confuse it with TCP EOF.
- The minimal UDP header is 8 bytes long; the checksum protects the pseudo-header, UDP header, and payload according to IPv4/IPv6 rules.

```text
Sender                                      Receiver
  |                                            |
  | socket(AF_INET, SOCK_DGRAM)                |
  |                                            | socket(AF_INET, SOCK_DGRAM)
  |                                            | bind(0.0.0.0:50000)
  |                                            |
  | sendto("hello", 192.0.2.20:50000)          |
  |------------------------------------------->|
  |                                            | recvfrom(...)
  |                                            | data = "hello"
  |                                            | peer = sender IP:port
  |                                            |
  |         No automatic UDP ACK               |
  |                                            |
```

The address `192.0.2.20` in the diagram is only a documentation example. When testing, use the receiver's address or `127.0.0.1` if both programs run on the same machine.

## 2. UDP Sender and Receiver Lifecycle

### Receiver

A receiver typically performs these steps:

1. Create a UDP socket with `socket(AF_INET, SOCK_DGRAM)` for IPv4 or `socket(AF_INET6, SOCK_DGRAM)` for IPv6.
2. Call `bind()` to associate the socket with a local address and port.
3. Call `recvfrom()` to receive a datagram and learn the source address.
4. Validate the length, format, version, and sender as required by the application.
5. Process the datagram and continue receiving the next datagram.
6. Close the socket when stopping the program.

### Sender

A minimal sender performs these steps:

1. Create a UDP socket.
2. Prepare the payload according to the application format.
3. Call `sendto(payload, (destination_ip, destination_port))`.
4. If a reply is needed, wait on `recvfrom()` or use a `connect()`ed socket with a timeout.
5. Close the socket when finished.

The sender typically does not need to call `bind()` because the OS automatically chooses a source address and ephemeral port when sending the first datagram. You can bind explicitly if you need a specific interface or source port.

```text
Receiver: socket -> bind -> recvfrom -> validate -> process -> loop

Sender:   socket -> build payload -> sendto -> (optional receive reply)
```

UDP has no `listen()` or `accept()`. A bound UDP socket can receive datagrams from many different peers; `recvfrom()` returns the source address of each datagram.

## 3. Preparing the Test Environment

The examples in this lesson use Python 3 and IPv4 loopback so they can run on a single machine without opening external network connections.

- Open two terminals in the same Python environment.
- Run the receiver first so the socket binds to port `50000`.
- Run the sender next to send a datagram to `127.0.0.1:50000`.
- If the port is already used by another program, choose a different port and update both files consistently.
- If testing across two machines, replace `127.0.0.1` with the IP address of the receiver machine reachable from the sender.

Loopback only tests socket logic on the same machine. It does not test firewalls between two hosts, routers, NAT, Wi-Fi, path MTU, or real network packet loss.

## 4. Minimal Receiver in Python

Create a file named `udp_receiver.py`:

```python
import socket

HOST = "0.0.0.0"  # Listen on matching IPv4 interfaces
PORT = 50000
MAX_DATAGRAM = 2048


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP receiver listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            print(f"received {len(data)} bytes from {peer}: {data!r}")


if __name__ == "__main__":
    main()
```

Explanation:

- `AF_INET` selects IPv4.
- `SOCK_DGRAM` selects a datagram socket, typically UDP when used with `AF_INET`.
- `bind()` reserves port `50000` for the receiver on matching IPv4 interfaces.
- `recvfrom(MAX_DATAGRAM)` waits for a datagram and returns the `(data, peer)` pair.
- `peer` is typically a tuple containing the source IP address and source port.
- `with` ensures the socket is closed when exiting the block, even if an exception occurs.

Binding to `0.0.0.0` means receiving on matching IPv4 interfaces; this is not the destination address for the sender to send to. The sender must use the receiver machine's actual address or the loopback address in a lab.

## 5. Minimal Sender in Python

Create a file named `udp_sender.py`:

```python
import socket

DESTINATION = ("127.0.0.1", 50000)
MESSAGE = b"hello over UDP"


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sent = sock.sendto(MESSAGE, DESTINATION)
        print(f"submitted {sent} bytes to {DESTINATION}")


if __name__ == "__main__":
    main()
```

`sendto()` returns the number of payload bytes accepted by the OS for sending. For a normal UDP datagram, the operation typically sends the entire datagram or raises an error; it is not handled as a partial-write loop like a TCP stream. The return value is not an ACK and does not prove that the peer received it.

If the receiver is not running, the sender may still succeed on many systems. UDP does not require the receiver to respond in order for `sendto()` to complete.

### Running the Test

Terminal 1:

```bash
python udp_receiver.py
```

Terminal 2:

```bash
python udp_sender.py
```

The receiver is expected to print one line containing the payload and source address. The sender's source port is usually an ephemeral port chosen automatically by the OS.

## 6. UDP Echo: Sender Receives a Reply from the Receiver

To observe traffic in the reverse direction, you can build an echo server. The server receives a datagram and sends the exact payload back to the source address it just received.

### Echo Server

```python
import socket

HOST = "0.0.0.0"
PORT = 50000
MAX_DATAGRAM = 2048


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP echo server listening on {HOST}:{PORT}")

        while True:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
            print(f"request from {peer}: {data!r}")
            sock.sendto(data, peer)


if __name__ == "__main__":
    main()
```

### Echo Client with Timeout

```python
import socket

SERVER = ("127.0.0.1", 50000)
MESSAGE = b"ping"
TIMEOUT_SECONDS = 2.0


def main() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(TIMEOUT_SECONDS)
        sock.sendto(MESSAGE, SERVER)

        try:
            reply, peer = sock.recvfrom(2048)
        except TimeoutError:
            print("no UDP reply before timeout")
            return

        if peer[0] != SERVER[0] or peer[1] != SERVER[1]:
            print(f"reply from unexpected peer: {peer}")
            return

        if reply != MESSAGE:
            print(f"unexpected reply payload: {reply!r}")
            return

        print(f"echo reply from {peer}: {reply!r}")


if __name__ == "__main__":
    main()
```

A timeout only limits how long the client waits for a reply. It does not cause UDP to automatically retransmit the request. If retries are needed, the application must decide when to resend, how many times at most, and how the server avoids processing a duplicated request multiple times.

In Python, `TimeoutError` is a subtype of `OSError`; depending on the version and context, you can catch `socket.timeout` to make the intent explicit. When handling general socket errors, catch `OSError` at an appropriate layer and log the error code for diagnostics.

## 7. `bind()` and Socket Addresses

`bind()` associates a socket with a local address/port. A receiver usually binds a well-known port so senders know where to send.

Common IPv4 bind addresses:

| Bind address | Meaning |
|---|---|
| `127.0.0.1` | Receives only datagrams sent via loopback on the same machine |
| `0.0.0.0` | Receives on matching IPv4 interfaces |
| `192.0.2.20` | Binds only to a specific address if that address is configured on the machine |

If the receiver binds `127.0.0.1`, another machine on the LAN cannot send datagrams to that socket. If the receiver binds `0.0.0.0`, firewalls and routing must still allow packets to reach the host/port.

A sender can bind a source address/port if needed:

```python
sock.bind(("192.0.2.10", 40000))
sock.sendto(b"hello", ("192.0.2.20", 50000))
```

The addresses above are illustrative only. The source address must actually be configured on the sender machine; the source port must not conflict with another socket unless an appropriate sharing mechanism is used.

## 8. UDP `connect()` Is Not a TCP Handshake

A UDP socket can call `connect()` to set a default peer. This call does not send a SYN, does not perform a three-way handshake, and does not create a reliable connection state like TCP.

After a UDP socket is connected:

- You can use `send()` and `recv()` instead of `sendto()`/`recvfrom()`.
- The OS associates the socket with the default peer; datagrams received from other peers are usually not delivered to that socket.
- The OS may automatically select a local address/port based on the route when connecting.
- Certain ICMP errors related to the peer may be reported to the application on subsequent socket operations.
- There are still no UDP ACKs, retransmissions, or automatic delivery guarantees.

Example:

```python
import socket

SERVER = ("127.0.0.1", 50000)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(2.0)
    sock.connect(SERVER)  # No TCP three-way handshake
    sock.send(b"hello")
    reply = sock.recv(2048)
    print(reply)
```

UDP `connect()` is useful when an application communicates repeatedly with a single peer. If you need to communicate with multiple peers on the same socket, using `sendto()` and `recvfrom()` is usually more suitable.

## 9. Datagram Boundaries and Receive Buffer Size

Unlike TCP, UDP preserves datagram boundaries. If the sender sends three separate datagrams, the receiver calls `recvfrom()` three times to retrieve each datagram, assuming all arrive and are not dropped before the application reads them.

```text
Sender:
  sendto("ONE")
  sendto("TWO")
  sendto("THREE")

Receiver:
  recvfrom() -> "ONE"
  recvfrom() -> "TWO"
  recvfrom() -> "THREE"
```

The order in the example above is only an illustration when packets arrive in order. UDP does not guarantee that the receiver always receives all three or receives them in the order `ONE`, `TWO`, `THREE`.

### A Too-Small Buffer Can Lose the Tail of a Datagram

`recvfrom(n)` provides a buffer of at most `n` bytes for one datagram. If the datagram is larger than the buffer, the excess bytes may be truncated or the OS/API may report an error depending on the platform. The truncated portion is not returned on the next `recvfrom()` call like TCP stream data.

Therefore:

- Choose a receive buffer large enough for the maximum datagram size permitted by the application protocol.
- Enforce payload size limits on both the sender and receiver.
- If you need explicit truncation detection, use an API that supports truncation flags such as `recvmsg()` on supported platforms.
- Do not assume a large datagram will automatically split across multiple `recvfrom()` calls.

An empty datagram is valid. With UDP, `recvfrom()` returning `data == b""` means a 0-byte datagram arrived, not that the peer closed the connection. UDP has no EOF with TCP stream semantics.

## 10. Datagram Size, MTU, and Fragmentation

A large UDP datagram may require IP fragmentation if it exceeds the path MTU. With IPv4, fragments must be reassembled before UDP can receive the complete datagram. If a single fragment is lost, the entire datagram usually cannot be reassembled and is discarded.

IPv6 routers do not fragment packets on behalf of the sender; the source must handle Path MTU and may use a fragmentation extension header if appropriate. In practice, applications should usually avoid large datagrams to reduce the risk of losing the entire payload when a single fragment is lost.

Example on an Ethernet path with MTU 1500, without IP options or extension headers:

| IP version | Basic IP header | UDP header | Maximum payload in a 1500-byte packet, excluding encapsulation |
|---|---:|---:|---:|
| IPv4 | 20 bytes | 8 bytes | 1472 bytes |
| IPv6 | 40 bytes | 8 bytes | 1452 bytes |

This is only an example for MTU 1500. VPNs, tunnels, PPPoE, overlays, extension headers, and real-world paths can lower the Path MTU. Do not hard-code a single payload size for every network without considering the path.

If the application needs to transfer large data:

- Split the data into smaller datagrams carrying a message ID, fragment index, and total fragment count.
- Bound the number of fragments and message size to avoid excessive memory consumption.
- Use timeouts to clean up incomplete messages.
- Consider TCP or QUIC streams if you need large, complete, and reliable transfers.
- Use Path MTU Discovery or Packetization Layer PMTU Discovery appropriate for the system.

Application-layer fragmentation alone does not create reliability; if a fragment is lost, the application must decide whether to drop the entire message, retransmit the fragment, or use FEC.

## 11. Application Payload Format

UDP provides datagram boundaries, but it does not define payload semantics itself. Both endpoints must agree on encoding, version, message type, and field sizes.

A simple application header might include:

| Field | Example size | Purpose |
|---|---:|---|
| Version | 1 byte | Indicates the application protocol version |
| Message type | 1 byte | Distinguishes request, response, event, or heartbeat |
| Sequence number | 4 bytes | Detects ordering, packet loss, and duplicates |
| Request ID | 4 bytes | Correlates a response with a request and supports deduplication |
| Payload length | 2 bytes | Validates content length if required by the protocol |
| Payload | Variable | Application data |

Example byte layout:

```text
+---------+-------------+----------------+---------------+
| Version | MessageType | SequenceNumber | RequestID     |
| 1 byte  | 1 byte      | 4 bytes        | 4 bytes       |
+---------+-------------+----------------+---------------+
| PayloadLength 2 bytes | Payload ...                 |
+----------------------+------------------------------+
```

Multi-byte numeric fields should have a well-defined byte order, typically network byte order (big-endian). The receiver must check that the datagram is at least header-sized before decoding and verify that the payload length does not exceed the remaining bytes.

### Python Encode/Decode Example

```python
import struct

HEADER = struct.Struct("!BBIIH")
VERSION = 1
MAX_PAYLOAD = 1200


def encode_message(message_type: int, sequence: int,
                   request_id: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too large")

    header = HEADER.pack(
        VERSION, message_type, sequence, request_id, len(payload)
    )
    return header + payload


def decode_message(datagram: bytes):
    if len(datagram) < HEADER.size:
        raise ValueError("datagram shorter than application header")

    version, message_type, sequence, request_id, payload_length = (
        HEADER.unpack_from(datagram)
    )

    if version != VERSION:
        raise ValueError("unsupported protocol version")

    if payload_length > MAX_PAYLOAD:
        raise ValueError("payload length exceeds limit")

    if len(datagram) != HEADER.size + payload_length:
        raise ValueError("payload length does not match datagram size")

    payload = datagram[HEADER.size:]
    return message_type, sequence, request_id, payload
```

`!` specifies network byte order and standard layout, independent of CPU padding. The example uses strictly one datagram per message. If a datagram has an invalid length or unsupported version, the receiver rejects it before passing the payload into business logic.

## 12. Packet Loss, Ordering, and Duplicates

UDP can exhibit three behaviors that applications must anticipate:

- **Loss:** the sender sends a datagram, but the receiver never receives it.
- **Reordering:** a datagram sent earlier may arrive after a datagram sent later.
- **Duplication:** the receiver may receive multiple copies of the same message due to the network or application retry logic.

Sequence numbers help detect gaps and stale packets, but they do not automatically recover lost packets. Timestamps help estimate data age; they do not automatically synchronize clocks between two machines.

For real-time state data, an application may discard stale packets and use the latest packet. For important requests, an application may send ACKs and bounded retries. The policy must be based on data semantics rather than applying one rule to every message type.

## 13. Application-Layer ACKs and Retries

If the sender needs to know that the receiver processed a request, the application can define its own ACK. A basic design includes:

1. The sender generates a unique request ID and sends the datagram.
2. The receiver checks the request ID, validates the message, and processes the request.
3. The receiver returns an ACK/response with the same request ID.
4. The sender waits for a timeout interval.
5. On timeout, the sender retries according to a bounded policy.
6. The receiver retains processed request IDs long enough to filter duplicates and avoid executing the action twice.

Do not retry indefinitely. Many clients retrying simultaneously while a server is overloaded can cause a retry storm and worsen the situation. Use exponential backoff, random jitter, retry budgets, and an overall deadline.

### Idempotency

An **idempotent** operation can be executed multiple times without changing the final outcome after the first execution. For non-idempotent operations such as debiting funds or creating an order, the receiver must use transaction IDs/deduplication so it does not repeat execution when the sender retries due to a lost ACK.

Application-layer UDP ACKs do not turn UDP into TCP. They only provide the semantics the application designed; the application still has to handle ordering, duplicates, timeouts, congestion, and server failures.

## 14. Timeouts and Error Handling

A UDP socket can encounter several types of errors:

| Situation | Possible symptom | How to handle |
|---|---|---|
| Receiver does not reply | `recvfrom()` waits for a long time | Set a timeout; decide whether to retry or report an error |
| Destination address is unreachable | `sendto()` may fail immediately with `OSError` or report later depending on the OS | Check routes, interfaces, and addresses |
| Destination UDP port has no listener | ICMP Port Unreachable may be returned; a connected socket may receive an error on a subsequent operation | Verify the receiver is bound to the right port; do not assume every network returns ICMP |
| Datagram too large | May raise `EMSGSIZE` or equivalent error | Reduce payload and check MTU/PMTU |
| Receive buffer insufficient | Datagram is truncated or API reports an error depending on platform | Increase buffer appropriately and cap protocol payload |
| Firewall drops packets | Usually seen only as timeouts/lost datagrams | Check host/network firewalls and capture at multiple points |
| Socket closed or resources exhausted | `OSError` or OS error | Log error code, close resources, and handle per policy |

Do not assume every packet loss produces an exception. UDP usually remains silent when a datagram is dropped in transit; an application-layer timeout is how you detect that no reply arrived within the wait window.

## 15. Rate Control and Congestion Awareness

UDP has no built-in congestion control. A sender can transmit faster than the receiver or the network path can handle, causing queues to grow, packets to drop, and other applications to suffer.

A UDP application running on a shared network should:

- Limit packet rate and bitrate at the sender.
- Monitor loss, RTT, jitter, and ECN if available.
- Reduce sending rate when congestion is observed.
- Avoid aggressive retries or oversized bursts.
- Use a congestion control algorithm suited to the application type; for real-time media, this may rely on transport/media feedback.
- Never run high-bitrate UDP tests on a production network without authorized scope and limits.

Flow control and congestion control are two separate problems. UDP has no TCP-style receive window; if the receiver processes slowly, the application may need backpressure, bounded queues, or dropping stale data. Congestion control protects the network path and competing flows, not just the receiver's buffer.

## 16. Security for UDP Services

UDP does not authenticate peers. The source IP address and port in `recvfrom()` do not prove who the sender is; source addresses can be spoofed in certain networks. A public UDP service must be careful about small requests that can trigger large responses.

Basic measures:

- Authenticate messages using appropriate cryptographic mechanisms if data or actions are sensitive.
- Use DTLS or a proven secure protocol when datagram protection is required.
- Validate version, message type, payload length, and field values before processing.
- Limit datagram size and memory allocated for pending messages.
- Rate-limit per source and globally; avoid sending large responses to unauthenticated requests.
- Never place secrets or long-lived tokens in unencrypted payloads.
- Add request IDs, nonces, or replay protection if the protocol performs sensitive operations.
- Bind to public interfaces only when the service genuinely requires it; use firewalls to restrict allowed sources/ports.

The UDP checksum detects some accidental bit errors, but it is not a signature, MAC, or authentication mechanism. Do not use the checksum as a substitute for security.

## 17. IPv4 and IPv6 in Code

Earlier examples used `AF_INET` and the IPv4 address tuple `(host, port)`. For IPv6, use `AF_INET6`; socket addresses typically take the form `(host, port, flowinfo, scope_id)`.

Minimal IPv6 receiver:

```python
import socket

HOST = "::"  # IPv6 wildcard; dual-stack behavior depends on the OS
PORT = 50000

with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
    sock.bind((HOST, PORT))
    while True:
        data, peer = sock.recvfrom(2048)
        print(f"{peer}: {data!r}")
```

`::` is the IPv6 wildcard. Whether an IPv6 socket also receives IPv4-mapped traffic depends on `IPV6_V6ONLY` and OS defaults. If you want consistent behavior across platforms, create separate IPv4 and IPv6 sockets or set the option explicitly as needed.

IPv6 sender:

```python
import socket

DESTINATION = ("::1", 50000)
with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
    sock.sendto(b"hello over IPv6 UDP", DESTINATION)
```

`::1` is IPv6 loopback. To send over the network, use a routable IPv6 address and include a scope ID if a link-local address requires interface selection.

## 18. Diagnostics with Wireshark and OS Tools

When the sender transmits but the receiver does not see the datagram, determine where the packet disappears.

### Wireshark

Useful display filters:

| Filter | Purpose |
|---|---|
| `udp` | Display UDP datagrams |
| `udp.port == 50000` | Find packets with source or destination port 50000 |
| `udp.srcport == 50000` | Find only source port 50000 |
| `udp.dstport == 50000` | Find only destination port 50000 |
| `ip.addr == 127.0.0.1` | Filter IPv4 packets with loopback as source or destination |
| `ipv6.addr == ::1` | Filter IPv6 packets with loopback as source or destination |
| `udp.length < 8` | Find UDP Length values smaller than the minimum header if the packet is decoded |

Workflow:

1. Capture on the sender interface and confirm the datagram leaves the host.
2. Capture on the receiver interface and check whether the datagram arrives at the host.
3. Compare source/destination IP and port with the application configuration.
4. Inspect UDP Length, checksum, and payload.
5. If packets reach the host but the application does not receive them, check local firewall rules, bind address, port conflicts, and socket buffers.
6. If packets do not reach the receiver, check routes, VLANs, NAT, network firewalls, and intermediate devices.

### Linux

```bash
ss -uanp
ip -s link
sudo tcpdump -ni any udp port 50000
```

`ss -uanp` shows bound UDP sockets and owning processes when permitted. `ip -s link` shows interface counters. `tcpdump` confirms which interface sees the packet; exact syntax and capture privileges depend on the system.

### Windows

```powershell
Get-NetUDPEndpoint
Get-NetAdapterStatistics
netstat -ano -p udp
```

`Get-NetUDPEndpoint` shows open local UDP addresses/ports. `Get-NetAdapterStatistics` provides interface counters. Wireshark or `pktmon` can assist with captures when determining whether packets reach the host.

## 19. Common Misconceptions

- **“`sendto()` succeeding means the receiver got the packet.”** No. It only indicates that the local socket accepted the data for transmission.
- **“UDP needs `listen()` and `accept()`.”** No. UDP uses `bind()`, `sendto()`, and `recvfrom()`; there is no TCP-style accept queue.
- **“UDP `connect()` performs a handshake.”** No. It sets a default peer in the API/kernel; it does not send a TCP SYN or create reliability.
- **“One `recvfrom()` can read half a datagram and the next call reads the rest.”** No. A datagram larger than the buffer may be truncated or raise an error; the remainder does not become the next datagram.
- **“`recvfrom()` returning empty data means the peer closed.”** No. A 0-byte UDP datagram is valid.
- **“UDP always preserves send order.”** No. Datagrams can arrive out of order, be lost, or be duplicated.
- **“UDP doesn't need timeouts.”** No. If the application waits for a response, it needs a timeout and a handling policy.
- **“Adding ACKs is enough to make UDP reliable.”** No. You also need sequence/request IDs, bounded retries, deduplication, deadlines, and appropriate congestion control.
- **“Larger datagrams are always more efficient.”** No. Large datagrams can be fragmented; losing one fragment can cause the entire datagram to be lost.
- **“UDP doesn't need congestion control.”** No. UDP applications must control sending rates to avoid overloading the network.
- **“The UDP checksum authenticates the sender.”** No. The checksum detects random errors and provides no cryptographic authentication.
- **“Binding `0.0.0.0` means the sender sends to `0.0.0.0`.”** No. It is a local wildcard address for the receiver, not a destination address for sending.

## 20. Hands-On Exercises

1. **Run basic sender/receiver:** run the receiver on port `50000`, send a payload from the loopback sender, and verify the peer address and received data.
2. **Test multiple datagrams:** send three distinct messages. Verify the receiver gets each datagram separately when they arrive; do not assume ordering outside loopback.
3. **Test empty datagram:** send `b""` and observe the receiver getting a 0-length payload. Explain why this is not EOF.
4. **Test timeout:** stop the echo server, run the client with a timeout, and observe how the program handles no response.
5. **Test UDP connect:** run the echo server and a client using `connect()`/`send()`/`recv()`. Explain why `connect` involves no TCP handshake.
6. **Test receive buffer:** send a payload larger than the receiver's buffer. Observe the behavior on your OS; do not assume the remainder is read on the next call.
7. **Test application header:** encode/decode version, message type, sequence, and request ID. Send a datagram missing the header or with a mismatched payload length and confirm the receiver rejects it.
8. **Test bounded retries:** intentionally omit the ACK for a request. Test timeout and exponential backoff with a small retry budget; ensure the receiver deduplicates request IDs.
9. **Inspect packets:** filter `udp.port == 50000` in Wireshark and compare the payload, UDP Length, and source/destination addresses.
10. **Compare two machines:** run the sender/receiver on two hosts in a lab and check firewalls, routes, and interfaces with captures at both ends.

Run tests only on machines and networks you control. Use small payloads and low bitrates; do not transmit high-rate datagrams on shared networks.

## 21. Mastery Check

Before moving on to the next UDP programming lesson, answer these questions for yourself:

- [ ] Which socket calls do a UDP sender and receiver require?
- [ ] Why does a receiver need `bind()` on a well-known port?
- [ ] What does `sendto()` return, and what does it not prove?
- [ ] How does `recvfrom()` return data and peer information?
- [ ] How does UDP preserving datagram boundaries differ from a TCP byte stream?
- [ ] What does an empty UDP datagram mean?
- [ ] What consequences can an undersized receive buffer cause?
- [ ] How does UDP `connect()` differ from TCP `connect()`?
- [ ] Why does a timeout not automatically trigger retransmission?
- [ ] When does an application need sequence numbers, ACKs, retries, and deduplication?
- [ ] Why should datagrams be bounded according to MTU/PMTU?
- [ ] How do you verify whether a packet left the sender, arrived at the receiver, and was delivered to the socket?

You have mastered this topic when you can write a working UDP sender and receiver, accurately explain the semantics of each socket call, handle timeouts and invalid data, and diagnose the difference between a packet not reaching the host and a packet reaching the host without being received by the application.

## Key Terminology

| Term | Meaning |
|---|---|
| Datagram | Independent UDP data unit whose boundaries are preserved on send/receive |
| `SOCK_DGRAM` | Datagram socket type typically used with UDP |
| `bind()` | Associates a socket with a local address/port |
| `sendto()` | Sends a datagram to a specific destination address/port |
| `recvfrom()` | Receives a datagram and returns the source address |
| UDP `connect()` | Sets a default peer for a UDP socket; no TCP handshake |
| Ephemeral port | Temporary source port usually chosen automatically by the OS for a sender |
| Timeout | Time limit an application waits for an operation or reply |
| Sequence number | Application field helping detect ordering, lost, or duplicate datagrams |
| Request ID | Request identifier used to match responses and deduplicate retries |
| Idempotency | Property of an operation where repeating it does not change the result after the first execution |
| PMTU | Path Maximum Transmission Unit; the maximum packet size suitable along a path |
| Fragmentation | Splitting an IP packet into fragments; losing one fragment can lose the whole datagram |
| Congestion control | Adjusting sending rate to avoid overloading the network |
