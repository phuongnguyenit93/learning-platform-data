# Simulating Orderly Close, Reset, and Silent Network Loss

When a TCP application stops exchanging data, simply seeing a client timeout is not enough to know how the connection ended. The peer might have closed gracefully with FIN, reset the connection with RST, or packets might have been silently dropped so neither side received a close signal. These three scenarios produce different behaviors in packet captures, socket APIs, and application state.

A TCP FIN indicates one side has finished sending bytes in its direction. A TCP RST abruptly tears down connection state. Silent network loss sends neither FIN nor RST; the sender typically retransmits data or SYN packets and only reports an error after TCP's timeout/retries expire. At the application layer, a `recv()` call can time out before the kernel actually terminates the TCP connection.

After this lesson, you will be able to:

- Simulate an orderly TCP close and recognize EOF/half-close.
- Trigger a controlled TCP reset in the lab and recognize `ConnectionResetError`.
- Simulate silent packet loss inside an isolated network namespace.
- Distinguish FIN, RST, retransmissions, and application timeouts on a packet timeline.
- Explain why TCP `recv()` returning `b""` differs from a timeout or reset.
- Recognize that UDP has no FIN/RST and does not automatically retransmit.
- Use Wireshark, tcpdump, ss, and tc netem to observe outcomes.
- Clean up the lab environment and avoid impacting real network interfaces.

## 1. Three Outcomes to Distinguish

| Scenario | Typical TCP Packets Seen | Socket/API Outcome | Meaning |
|---|---|---|---|
| Orderly close | FIN, ACK, and reverse FIN when complete | `recv()` returns `b""` after buffered data is read | Peer ended its sending direction |
| Reset | RST | Usually raises `ConnectionResetError`/`ECONNRESET` on I/O | Connection was aborted abruptly |
| Silent network loss | No FIN/RST; retransmissions and stalled ACKs may appear | Call may block, hit application timeout, or eventually fail after TCP retries | No explicit close signal from peer |

Never conclude "the peer closed" merely because a single `recv()` call returns no data immediately. Distinguish among:

- `recv()` returning `b""`: TCP signaled EOF for the receive direction.
- `socket.timeout`: the blocking call's wait budget expired; the socket may still be open.
- `ConnectionResetError`: the TCP stack reported that the connection was reset.
- Other `OSError`: OS/socket error; inspect errno and socket state.

## 2. Orderly TCP Close with FIN

TCP is full-duplex: the two data directions are managed independently. When one side calls `shutdown(SHUT_WR)`, it tells the stack the application will send no more bytes in the outbound direction. TCP transmits a FIN after queued data; the peer receives the FIN after reading all preceding bytes, and `recv()` returns `b""`.

The side receiving FIN can still send data in the reverse direction. This is **half-close**. The connection ends completely only when both directions are closed and TCP teardown completes.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Data
    C->>S: FIN
    S-->>C: ACK
    Note over S: recv() returns EOF after reading all data
    S-->>C: Response (if needed)
    S-->>C: FIN
    C->>S: ACK
~~~

FIN does not mean all business processing is done. It only signals the end of the byte stream in one direction. If the application needs confirmation that data was saved or a request was processed, an application-layer response is required before or during protocol teardown.

## 3. Python Example: Client Half-Close and Server Receiving EOF

Create `server_fin.py`:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9100

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(1)
    print("listening", (HOST, PORT))

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        received = bytearray()
        while True:
            chunk = conn.recv(4096)
            if chunk == b"":
                print("orderly EOF from client")
                break
            received.extend(chunk)
            print("received", len(chunk), "bytes")

        conn.sendall(b"server received " + str(len(received)).encode() + b" bytes\n")
        # close() after sendall() will close the sending direction in an orderly way
~~~

Create `client_fin.py`:

~~~python
import socket

with socket.create_connection(("127.0.0.1", 9100), timeout=3) as sock:
    sock.sendall(b"hello before FIN\n")
    sock.shutdown(socket.SHUT_WR)
    print("client sent FIN for its sending direction")

    response = bytearray()
    while True:
        chunk = sock.recv(4096)
        if chunk == b"":
            print("server closed its sending direction")
            break
        response.extend(chunk)

    print(response.decode("utf-8", errors="replace"), end="")
~~~

Run the server first, then run the client:

~~~bash
python3 server_fin.py
python3 client_fin.py
~~~

The server reads until EOF, then still sends a response back to the client. The client shut down its sending direction yet still receives the response. This clearly shows that FIN closes one direction, not necessarily both directions immediately.

In real programs, decide whether the protocol permits half-close. If the server waits for a complete request before replying, EOF may mark the end of the request; if the protocol uses a length prefix, EOF mid-frame is a framing error rather than a valid request.

## 4. Observing FIN in a Packet Capture

Wireshark display filter:

~~~text
tcp.flags.fin == 1
~~~

To view FIN together with ACK:

~~~text
tcp.flags.fin == 1 && tcp.flags.ack == 1
~~~

In tcpdump:

~~~bash
sudo tcpdump -nn -tttt -i lo 'tcp port 9100'
~~~

On the timeline, look for FIN from the client, ACK from the server, and FIN in the reverse direction. FIN consumes one sequence number; the ACK for a FIN typically acknowledges that sequence number plus one. A FIN packet can also carry payload if the application still had final bytes queued to send.

If the client sends FIN but the server does not send ACK, check whether the packet reached the server interface, whether the capture had drops, and whether the server responded. If FIN/ACK completes yet the application still reports an error, check protocol framing, EOF handling, and application logic.

## 5. Resetting TCP with RST

RST tears down TCP state abruptly instead of closing the stream gracefully. When a socket is reset, the application typically receives an error such as `ConnectionResetError` on read or write. Unread data may be discarded; do not treat RST as a fast FIN.

RST can occur in several cases:

- Connecting to a port with no listener.
- An application performing an abortive close on a socket.
- A packet invalid for the current TCP state.
- A firewall or middlebox actively sending TCP resets per policy.
- One endpoint losing state and no longer recognizing the connection.

RST packets can originate from an endpoint or an intermediate device. Inspect source/destination fields and capture on both sides if you need to identify the originator.

## 6. Linux Python Example: Abortive Close Using SO_LINGER

On Linux, you can simulate an abortive close by setting `SO_LINGER` with linger enabled and timeout set to 0, then closing the socket. The kernel typically emits an RST instead of performing an orderly close for that connection.

Server `server_reset.py`:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 9101))
    listener.listen(1)
    print("listening on 9101")

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        try:
            while True:
                data = conn.recv(4096)
                if data == b"":
                    print("orderly EOF")
                    break
                print("received", repr(data))
        except ConnectionResetError as exc:
            print("connection reset by peer:", exc)
~~~

Client `client_reset.py`:

~~~python
import socket
import struct

sock = socket.create_connection(("127.0.0.1", 9101), timeout=3)
sock.sendall(b"data before abortive close\n")

# Linux-specific layout for struct linger: two native integers.
sock.setsockopt(
    socket.SOL_SOCKET,
    socket.SO_LINGER,
    struct.pack("ii", 1, 0),
)
sock.close()
print("client performed abortive close")
~~~

Run the server first, then run the client:

~~~bash
python3 server_reset.py
python3 client_reset.py
~~~

This example is intended for Linux and lab environments. `struct linger` layout and detailed behavior vary by OS and runtime. On other platforms, check the platform's socket API documentation. Whether the server reads the payload before receiving RST or gets reset immediately depends on packet arrival timing and scheduling; what you want to verify is RST appearing in the capture and the server's ability to report a reset.

Do not use abortive close for business data that must be guaranteed processed by the peer. Use an application-layer protocol response/acknowledgment when confirmation is needed.

## 7. Identifying RST with Wireshark and tcpdump

Wireshark:

~~~text
tcp.flags.reset == 1
~~~

tcpdump:

~~~bash
sudo tcpdump -nn -tttt -i lo 'tcp port 9101 and (tcp[tcpflags] & tcp-rst != 0)'
~~~

RST often appears alongside the ACK flag or another flag combination depending on state. Do not rely on a single fixed flag pattern; inspect the RST flag, 4-tuple, sequence/acknowledgment numbers, and timing.

If RST appears immediately after SYN, the port may be refusing connections or a middlebox may be actively resetting it. If RST appears after payload transfer, check for abortive application close, protocol errors, timeouts, or intermediate devices. Two-sided captures help determine which host emitted the RST.

## 8. How Silent Network Loss Differs from FIN and RST

When packets are silently dropped, network devices send no TCP close notification. The sender does not immediately know for certain that a packet was lost. TCP normally retransmits the same sequence range if data remains unacknowledged; if SYN is dropped, the client retransmits SYN. If ACKs are dropped, the sender may retransmit data the receiver already received.

Common signs:

- No FIN or RST at the time of the failure.
- The same sequence range appears multiple times.
- The ACK number stops advancing or never returns to the sender.
- RTT/RTO and wait times increase.
- Application deadlines expire before the TCP stack declares the connection failed.
- Eventually the socket may report a timeout or connection error depending on state and OS.

Silent network loss does not necessarily mean the entire connection path vanished. Only one direction might be dropping packets, a route might be blackholed, a firewall might be using DROP, an interface might have lost link, or packets might be lost in a queue.

## 9. Distinguishing Application Timeouts from TCP Timeouts

An application can configure a timeout much shorter than TCP's retransmission timeout:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.settimeout(2.0)
try:
    data = sock.recv(4096)
except socket.timeout:
    print("application read deadline elapsed")
~~~

If `recv()` times out after 2 seconds, that only means the blocking call waited for the specified duration without receiving data. The socket may still be in the ESTABLISHED state; the kernel TCP stack may continue retransmitting data and waiting for ACKs after the function raises timeout.

Distinguish among:

- **Application deadline:** the time budget set by the program for a request or operation.
- **Socket operation timeout:** the blocking limit of a single socket call in APIs that support it.
- **TCP RTO:** timer computed by the TCP stack to retransmit unacknowledged segments.
- **Connection failure detection:** determination by the TCP stack or application that the connection is no longer usable.

Do not automatically close a socket after a single `socket.timeout` unless the protocol and application policy require it. If a request expired, the application may cancel the request, mark the connection unusable, or keep using the socket depending on design.

## 10. Simulating Packet Loss in a Linux Network Namespace

To test silent drops without disrupting the host's real network, create two Linux network namespaces linked by a virtual Ethernet pair. `tc netem` applies packet loss on the virtual interface inside the namespace. Never apply 100% netem loss to a physical interface or the host's `lo` interface in use.

### 10.1. Creating Two Namespaces and a veth Pair

~~~bash
sudo ip netns add ns-client
sudo ip netns add ns-server

sudo ip link add veth-c type veth peer name veth-s
sudo ip link set veth-c netns ns-client
sudo ip link set veth-s netns ns-server

sudo ip -n ns-client addr add 10.203.0.1/24 dev veth-c
sudo ip -n ns-server addr add 10.203.0.2/24 dev veth-s

sudo ip -n ns-client link set lo up
sudo ip -n ns-server link set lo up
sudo ip -n ns-client link set veth-c up
sudo ip -n ns-server link set veth-s up
~~~

The two namespaces have isolated networks directly connected via veth. Addresses 10.203.0.1 and 10.203.0.2 are for lab use only.

### 10.2. Verifying the Path Before Inducing Loss

~~~bash
sudo ip netns exec ns-client ping -c 2 10.203.0.2
sudo ip netns exec ns-client ip addr show
sudo ip netns exec ns-server ip addr show
~~~

A successful ping confirms basic ICMP connectivity in the lab. If ping is blocked, TCP can still be tested with a listener; never confuse ICMP policy with TCP service state.

### 10.3. Running a TCP Connection That Stays Open

To enable packet loss after the handshake, use a server/client that keeps the connection open rather than the client FIN from earlier. Create `server_hold.py`:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("10.203.0.2", 9100))
    listener.listen(1)
    print("listening on 10.203.0.2:9100")

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        while True:
            data = conn.recv(4096)
            if data == b"":
                print("peer closed orderly")
                break
            print("received", repr(data))
            conn.sendall(b"echo:" + data)
~~~

Create `client_hold.py`:

~~~python
import socket

sock = socket.create_connection(("10.203.0.2", 9100), timeout=5)
sock.settimeout(5)

try:
    sock.sendall(b"baseline\n")
    print("baseline response:", sock.recv(4096))

    input("Apply tc netem in another terminal, then press Enter: ")
    sock.sendall(b"after-loss\n")
    try:
        print("response during loss:", sock.recv(4096))
    except socket.timeout:
        print("application read timed out; TCP socket may still be established")

    input("Remove tc netem in another terminal, then press Enter: ")
    sock.settimeout(15)
    try:
        print("response after recovery:", sock.recv(4096))
    except socket.timeout:
        print("no response after recovery; inspect TCP state and packet capture")
finally:
    sock.close()
~~~

Run both programs in their respective namespaces:

~~~bash
sudo ip netns exec ns-server python3 server_hold.py
sudo ip netns exec ns-client python3 client_hold.py
~~~

The client receives the baseline response first, then pauses at the prompt so you can enable the qdisc. Once packet loss is active, the client sends new data and may time out on `recv` while keeping the socket open. After removing the qdisc, TCP may retransmit the unacknowledged data and the client may receive a delayed response. Recovery timing depends on RTO, retry state, and the OS; do not treat 15 seconds as a guaranteed recovery bound.

### 10.4. Applying Packet Loss After the Connection Is Established

First establish an open TCP connection and confirm data flows both ways. Then, in another terminal, drop egress packets on the client interface:

~~~bash
sudo ip netns exec ns-client tc qdisc add dev veth-c root netem loss 100%
~~~

To simulate loss in both directions:

~~~bash
sudo ip netns exec ns-server tc qdisc add dev veth-s root netem loss 100%
~~~

While `client_hold.py` is paused at the prompt, apply the qdisc on the client interface and continue. The client sends the new payload; the server will not receive dropped packets, the client receives no ACK/response, and TCP may retransmit. Because the qdisc is applied after connection establishment, we observe an active connection hitting a blackhole rather than just testing the initial SYN.

Inspect the qdiscs:

~~~bash
sudo ip netns exec ns-client tc -s qdisc show dev veth-c
sudo ip netns exec ns-server tc -s qdisc show dev veth-s
~~~

Drop counters confirm that the qdisc discarded packets. This is a lab loss simulation, not evidence of a bug on a production network.

### 10.5. Removing Packet Loss and Cleaning Up Namespaces

Remove the qdiscs after testing:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-c root
sudo ip netns exec ns-server tc qdisc del dev veth-s root
~~~

After stopping processes inside the namespaces, delete the namespaces:

~~~bash
sudo ip netns del ns-client
sudo ip netns del ns-server
~~~

When a namespace is deleted, veth interfaces belonging to it are also released. If `tc qdisc del` reports no qdisc exists, check `tc -s qdisc show`; it may have already been removed.

## 11. Capturing Packets in the Namespace Lab

You can run tcpdump inside each namespace:

~~~bash
# Client-side capture
sudo ip netns exec ns-client tcpdump -nn -i veth-c 'tcp port 9100'

# Server-side capture
sudo ip netns exec ns-server tcpdump -nn -i veth-s 'tcp port 9100'
~~~

If you need to save PCAP files:

~~~bash
sudo ip netns exec ns-client tcpdump -nn -i veth-c 'tcp port 9100' -s 0 -w client-side.pcap
sudo ip netns exec ns-server tcpdump -nn -i veth-s 'tcp port 9100' -s 0 -w server-side.pcap
~~~

Compare the two captures:

- Client shows retransmissions while server does not see the corresponding packets: packets may be dropped on the client-to-server path.
- Server sees payload while client does not see ACK/response: inspect the server-to-client path.
- Both sides see FIN/ACK: orderly close traversed the capture points.
- One side emits RST: identify which host/interface sent the reset and when.
- No new packets in either capture: check whether the application actually called send, check filters, and check process state.

Capturing on a veth interface may observe packets at a different hook relative to the qdisc drop depending on kernel behavior; verify with qdisc counters to confirm packets were discarded.

## 12. Firewall DROP vs. REJECT

Firewalls handle blocked packets in two ways that are easy to confuse:

- **DROP:** silently discards packets without sending any transport notification back to the sender. TCP typically retransmits and waits for timeout.
- **REJECT:** actively refuses and may return an ICMP error or a TCP RST depending on protocol/rule. The sender usually detects failure much faster.

For TCP, a firewall REJECT sending a TCP reset can produce an RST indistinguishable at first glance from an endpoint refusing the connection. Captures at multiple points help determine whether the reset came from the real server or a middlebox.

In the lab, if using nftables/iptables, only add rules inside test namespaces or isolated environments. Do not alter firewall rules on a remotely accessed host without console access and rollback, as a DROP rule can sever your management session.

## 13. UDP Under Silent Network Loss

UDP has no FIN, RST, sequence-based ACK, or transport-level retransmission. If a datagram is dropped:

- The sender may receive no error, and `sendto()` still returns the byte count accepted by the OS.
- The receiver never sees the datagram.
- If the application awaits a response, it may hit its own deadline timeout.
- If the protocol has sequence numbers, the receiver can detect a gap when a later datagram arrives.
- If the protocol lacks sequences/responses, the application may never know the datagram was lost.

Python example:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)

try:
    sock.sendto(b"probe", ("127.0.0.1", 9200))
    print("datagram accepted by local socket API")
    data, peer = sock.recvfrom(2048)
    print("response from", peer, ":", data)
except socket.timeout:
    print("no UDP response before application deadline")
finally:
    sock.close()
~~~

The message "accepted by local socket API" only states that the send call reported no local error. It does not confirm the receiver got the datagram. The timeout in the example is an application-configured wait for a response.

## 14. Comparing Signs of FIN, RST, and Silent Drop

| Sign | Orderly FIN | RST | Silent Drop |
|---|---|---|---|
| Closing packet | FIN and ACK | RST | No FIN/RST due to loss |
| TCP `recv()` | Eventually returns `b""` after reading all bytes | Typically raises a reset error | May continue blocking or hit timeout |
| TCP retransmission | FIN can be retransmitted if ACK is lost | Stream typically does not continue after reset | Data/SYN/ACK may be retransmitted |
| Socket state | Teardown follows state machine | Reset/closed rapidly | May remain ESTABLISHED for some time |
| Application | Can treat EOF as end of request | Handles connection error | Needs deadlines and retry/reconnect logic |
| Packet capture | FIN visible | RST visible | Retransmissions or quiet gaps visible; packet may not appear past drop point |

A FIN packet itself can also be lost on the wire and retransmitted; therefore, "retransmission observed" does not exclusively mean silent data drop. Always examine packet flags and the sequence of events.

## 15. Inspecting Socket States with ss

On Linux, view TCP sockets:

~~~bash
ss -tin
ss -tan state established
ss -tan state time-wait
ss -tan state close-wait
~~~

Inside network namespaces:

~~~bash
sudo ip netns exec ns-client ss -tin
sudo ip netns exec ns-server ss -tin
~~~

Useful states:

- **ESTAB:** connection is established according to the TCP stack.
- **FIN-WAIT-1 / FIN-WAIT-2:** local side sent FIN and is waiting for the rest of the close sequence.
- **CLOSE-WAIT:** local side received FIN and is waiting for the application to close the socket.
- **TIME-WAIT:** held after active close to handle stray old segments and final ACK retransmissions.
- **CLOSED:** no active connection state remains.

If the application's `recv()` times out while `ss` still shows ESTAB, that aligns with an application timeout on a socket not yet terminated by TCP. If `CLOSE-WAIT` persists for a long time, check whether the application received EOF but forgot to close the socket.

## 16. Handling Timeouts, Retries, and Reconnects

When an application encounters a timeout:

1. Determine whether the timeout belongs to a single `recv()`, one request, or the entire session.
2. Check whether the socket is still usable or has received a reset/EOF.
3. If retrying a request, use a request ID or idempotency key to prevent executing side effects twice.
4. Use backoff and jitter to avoid many clients reconnecting simultaneously.
5. Set retry caps and an overall deadline.
6. When reconnecting, create fresh connection state; do not reuse old framing/buffers if the prior stream was reset.
7. Log observed causes (FIN, RST, timeout, errno) separately from network root-cause hypotheses.

Do not blindly retry every operation. A request may already have been processed by the server while the response was lost; non-idempotent retries can produce duplicate side effects.

## 17. Diagnosing with Wireshark

Display filters:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
~~~

When analyzing:

- Filter by the exact `tcp.stream` to avoid mixing multiple connections.
- Inspect the tuple and direction.
- Compare sequence ranges of retransmissions.
- Identify which side emitted FIN/RST.
- Check whether ACKs advance after payload.
- Compare timestamps between packets and application logs.
- Check capture drops and offloading before concluding a packet never appeared.

If a capture exists on only one side, a missing packet might result from capture placement or capture loss. Whenever possible, capture simultaneously at client and server with sufficiently synchronized clocks or use relative timestamps within each capture.

## 18. Common Interpretation Mistakes

- **"A `recv()` timeout means the peer closed."** Timeout only ends the wait; EOF is `recv()` returning `b""`.
- **"FIN closes both directions immediately."** FIN closes the sender's transmit direction; the peer can still send responses.
- **"RST and FIN are equivalent."** FIN is an orderly close; RST aborts connection state.
- **"Silent drop returns an error immediately."** DROP sends no notice; TCP must retransmit and wait for timeout.
- **"A successful `sendall()` means the peer processed it."** It only reports that data was accepted by the local socket API/kernel.
- **"`SO_LINGER` set to 0 is portable."** Representation and abortive close behavior depend on the platform; the Python example above targets Linux.
- **"A single socket timeout closes the TCP connection."** The socket can remain established while the kernel TCP stack keeps retrying.
- **"UDP has FIN/RST."** The UDP header has no such flags; the application must define session/liveness itself if needed.
- **"Not seeing a packet in a capture proves it never left the sender."** The capture may have had drops or been placed where the packet is not visible.
- **"Retransmissions definitely mean packet loss."** Reordering, ACK loss, and capture artifacts can produce similar signs.

## 19. Lab Practice Checklist

1. Create a TCP server/client on loopback or in an isolated network namespace.
2. Run the `shutdown(SHUT_WR)` scenario and verify the server reads EOF.
3. Capture FIN/ACK in both directions and match them with server/client logs.
4. Run the Linux abortive close scenario using `SO_LINGER` zero timeout.
5. Verify RST in the capture and the reset error on the peer.
6. Create two network namespaces with a veth pair.
7. Establish a TCP connection before enabling packet loss.
8. Apply `tc netem loss 100%` on veth inside the lab namespace.
9. Observe retransmissions, stalled ACKs, and application timeouts.
10. Remove the qdisc, stop processes, and delete the namespaces.
11. Repeat with UDP to observe that `sendto()` has no transport ACK and the receiver may receive nothing.
12. Document clearly the distinction between packet evidence, socket outcomes, and application outcomes.

## 20. Key Takeaways

FIN is an orderly close signal for one TCP direction; after reading all bytes prior to FIN, `recv()` returns `b""`. RST aborts the connection abruptly and typically causes I/O operations to raise a reset error. Silent drop sends neither FIN nor RST; TCP can retransmit and keep the socket established until application deadlines or TCP retries expire. An application timeout does not by itself prove a TCP connection is dead.

Use loopback for FIN examples, a dedicated Linux/network namespace lab for packet loss, and `SO_LINGER` zero timeout on Linux to observe RST. Combine two-sided packet captures, ss, socket APIs, and application logs to separate transport teardown from request timeouts. UDP lacks transport FIN/RST/retransmission; to detect lost datagrams or peer liveness, an application needs its own sequence numbers, responses, deadlines, and retry policy.
