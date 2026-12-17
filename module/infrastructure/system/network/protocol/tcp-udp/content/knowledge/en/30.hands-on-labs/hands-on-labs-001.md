# Tracing the TCP Lifecycle from Handshake to Connection Close

A TCP connection transitions through states from the moment the client sends a SYN until both endpoints exchange FIN/ACK and release resources. This hands-on lab observes the handshake, ESTABLISHED, byte exchange, half-close, TIME_WAIT, and RST using socket states, packet capture, and a small TCP client/server.

## 1. TCP Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: Server bind() / listen()
    CLOSED --> SYN_SENT: Client connect() / SYN
    LISTEN --> SYN_RECEIVED: Receive SYN
    SYN_SENT --> ESTABLISHED: Receive SYN-ACK, send ACK
    SYN_RECEIVED --> ESTABLISHED: Receive final ACK
    ESTABLISHED --> FIN_WAIT_1: Active close
    ESTABLISHED --> CLOSE_WAIT: Receive FIN
    FIN_WAIT_1 --> FIN_WAIT_2: FIN acknowledged
    FIN_WAIT_1 --> CLOSING: Simultaneous FIN
    CLOSING --> TIME_WAIT: ACK FIN
    FIN_WAIT_2 --> TIME_WAIT: Receive FIN, send ACK
    CLOSE_WAIT --> LAST_ACK: Application closes socket
    LAST_ACK --> CLOSED: Receive final ACK
    TIME_WAIT --> CLOSED: Wait period expires
~~~

Not every connection passes through every state. The path depends on which side initiates active close, the order of FIN/ACK, and whether the connection is reset.

## 2. Preparation and Observing LISTEN

This lab uses loopback `127.0.0.1` and TCP port `9090`, so traffic stays on the local machine. You need Python 3, two terminals, and Wireshark or tcpdump.

The server creates a `SOCK_STREAM` socket, binds to an address/port, and calls listen. This socket enters the LISTEN state and waits for connections. When accept succeeds, the server receives a separate connected socket to exchange data with the client.

Linux:

~~~bash
ss -ltnp 'sport = :9090'
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9090
~~~

LISTEN does not mean a client is already connected. If no listener is visible, check the server process, bind address, port conflicts, and startup errors.

## 3. Three-Way Handshake

The client calls connect. TCP performs three steps:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = x
    S-->>C: SYN + ACK, Seq = y, Ack = x + 1
    C->>S: ACK, Ack = y + 1
    Note over C,S: ESTABLISHED
~~~

- SYN carries the sender's Initial Sequence Number.
- SYN-ACK acknowledges the client's SYN and sends the server's sequence number.
- The final ACK acknowledges the server's SYN; both endpoints can exchange application data.

SYN consumes one position in the sequence space, so ACK increments by one. The two ISNs are independent; do not compare them as a single shared counter. During SYN/SYN-ACK, both sides can negotiate MSS, Window Scale, SACK Permitted, and Timestamp.

Wireshark filter:

~~~text
tcp.port == 9090
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

If you only see repeated SYNs, the handshake has not completed. If you receive an RST, the endpoint or an intermediate device rejected the connection. If the SYN gets no response, check the listener, firewall, route, and return path.

## 4. ESTABLISHED and Data

After the handshake, both endpoints are in ESTABLISHED. TCP provides an ordered byte stream without preserving the boundaries of individual send/recv calls. A single send may be split across multiple segments; multiple sends may be coalesced before the application reads them.

In Wireshark, observe:

- Sequence Number: the position of the first byte in the payload.
- Acknowledgment Number: the next byte the receiver expects.
- TCP Len: the number of payload bytes.
- Window: the advertised receive window.
- Flags: ACK, PSH, and other flags.

ACK acknowledges bytes at the TCP layer; it does not prove that the application has processed the request or committed the transaction.

## 5. TCP Server for the Lab

Save as `tcp_lifecycle_server.py`:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9090


def recv_line(conn):
    data = bytearray()
    while b"\n" not in data:
        chunk = conn.recv(1024)
        if not chunk:
            if data:
                raise ConnectionError("incomplete line")
            return None
        data.extend(chunk)
        if len(data) > 4096:
            raise ValueError("line too long")
    line, _, _rest = data.partition(b"\n")
    return bytes(line)


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(5)
        print("Listening on", HOST, PORT)

        conn, peer = listener.accept()
        with conn:
            conn.settimeout(30)
            print("Accepted", peer)
            request = recv_line(conn)
            if request is None:
                return

            print("Request:", request.decode("utf-8", errors="replace"))
            conn.sendall(b"ACK: request received\n")

            print("Waiting for client FIN")
            while conn.recv(1024):
                pass

            print("recv() returned EOF after peer FIN")
            conn.sendall(b"Server observed your FIN\n")
            print("Closing server socket")


if __name__ == "__main__":
    main()
~~~

The server handles a single client so the packet capture stays easy to read. Newline is the message delimiter in this example; `recv_line` still reads in a loop because `recv` does not guarantee returning a complete line in a single call.

## 6. TCP Client for the Lab

Save as `tcp_lifecycle_client.py`:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9090


def read_until_eof(sock):
    chunks = []
    while True:
        chunk = sock.recv(1024)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def read_line(sock):
    data = bytearray()
    while b"\n" not in data:
        chunk = sock.recv(1024)
        if not chunk:
            raise ConnectionError("server closed before completing its line")
        data.extend(chunk)
    line, _, _rest = data.partition(b"\n")
    return bytes(line)


def main():
    with socket.create_connection((HOST, PORT), timeout=5) as sock:
        sock.settimeout(30)
        print("Connected:", sock.getsockname(), "->", sock.getpeername())
        sock.sendall(b"hello from client\n")
        print("Server:", read_line(sock).decode("utf-8", errors="replace"))

        input("Press Enter to half-close the client write side...")
        sock.shutdown(socket.SHUT_WR)
        print("Client sent FIN; still waiting for server data")

        final_data = read_until_eof(sock)
        print("Final data:", final_data.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()
~~~

The client uses `shutdown(socket.SHUT_WR)` to close its send direction while continuing to receive. This is a half-close.

## 7. Running and Observing ESTABLISHED

Terminal 1:

~~~bash
python tcp_lifecycle_server.py
~~~

Terminal 2:

~~~bash
python tcp_lifecycle_client.py
~~~

When the client pauses at the Enter prompt, inspect the socket state.

Linux:

~~~bash
ss -tanp '( sport = :9090 or dport = :9090 )'
ss -tan state established
~~~

Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 9090 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

In Wireshark, apply `tcp.port == 9090` and select Follow → TCP Stream to inspect the bidirectional byte stream.

## 8. Half-Close and FIN

After pressing Enter, the client calls shutdown write and sends a FIN. FIN only closes the client's send direction; the server → client direction can still transmit data.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN, ACK
    S-->>C: ACK
    Note over S: recv() returns EOF
    S-->>C: Final payload
    S-->>C: FIN, ACK
    C->>S: ACK
    Note over C: TIME_WAIT
~~~

Common state transitions:

- Client active close: ESTABLISHED → FIN_WAIT_1.
- Client's FIN is ACKed: FIN_WAIT_1 → FIN_WAIT_2.
- Server receives FIN: ESTABLISHED → CLOSE_WAIT.
- Server closes socket and sends FIN: CLOSE_WAIT → LAST_ACK.
- Server receives final ACK: LAST_ACK → CLOSED.
- Client receives server's FIN and sends ACK: FIN_WAIT_2 → TIME_WAIT.
- TIME_WAIT wait period expires: CLOSED.

The server can still send data after receiving FIN because FIN terminates one direction of the byte stream and does not immediately close the opposite direction.

## 9. TIME_WAIT

The side performing active close typically enters TIME_WAIT after sending the final ACK. This state serves two main purposes:

1. Being able to resend the final ACK if the peer's FIN is retransmitted.
2. Preventing delayed segments from a previous connection from being confused with a new connection reusing the same address/port pair for a period of time.

Linux:

~~~bash
ss -tan state time-wait
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State TimeWait
~~~

TIME_WAIT is a normal state and is not automatically a socket leak. If the count is high, examine the connection creation/close rate, which side performs active close, and connection reuse options. The exact duration depends on TCP rules and the operating system.

## 10. RST and Abnormal Close

FIN is an orderly one-way close. RST resets or refuses a connection. RST can appear when connecting to a port with no listener, when an application aborts a socket, or when an intermediate device actively resets the connection according to policy.

Wireshark filter:

~~~text
tcp.port == 9090 && tcp.flags.reset == 1
~~~

When you see an RST, identify which endpoint sent the packet, at what timestamp, and correlate preceding packets with application logs. An RST does not explain the specific business reason. Unread data may be lost from the application's perspective when a connection is reset.

## 11. TCP States to Recognize

| State | Meaning | Typically Seen On |
|---|---|---|
| CLOSED | No active connection | Initial/final |
| LISTEN | Waiting for SYN | Server |
| SYN_SENT | SYN sent, waiting for response | Client |
| SYN_RECEIVED | SYN received, SYN-ACK sent | Server |
| ESTABLISHED | Ready to exchange bytes | Both endpoints |
| FIN_WAIT_1 | FIN sent, waiting for ACK/FIN | Active closer |
| FIN_WAIT_2 | FIN ACKed, waiting for peer FIN | Active closer |
| CLOSE_WAIT | FIN received, application has not closed socket yet | Passive closer |
| CLOSING | Nearly simultaneous bidirectional FINs | Both endpoints |
| LAST_ACK | FIN sent, waiting for final ACK | Passive closer |
| TIME_WAIT | Waiting for protection timer to expire | Usually active closer |

Long-lived CLOSE_WAIT usually indicates the application received EOF but has not closed the local socket or is stuck during cleanup. Many TIME_WAIT sockets usually relate to connection creation/close rates; these two states have different meanings.

## 12. Wireshark Filters and Packet Checklist

~~~text
# All lab packets
tcp.port == 9090

# SYN opening the connection
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 1

# FIN
tcp.port == 9090 && tcp.flags.fin == 1

# RST
tcp.port == 9090 && tcp.flags.reset == 1

# Segments with payload
tcp.port == 9090 && tcp.len > 0

# Retransmission
tcp.port == 9090 && tcp.analysis.retransmission
~~~

Reading the packet sequence:

| Phase | Direction | Flags | Confirmation |
|---|---|---|---|
| Handshake 1 | Client → Server | SYN | Client opens connection |
| Handshake 2 | Server → Client | SYN, ACK | Server acknowledges SYN |
| Handshake 3 | Client → Server | ACK | Connection established |
| Request/response | Bidirectional | ACK, possibly PSH | Payload transferred |
| Client half-close | Client → Server | FIN, ACK | Client sends no more data |
| ACK FIN | Server → Client | ACK | FIN acknowledged |
| Server close | Server → Client | FIN, ACK | Server closes its send direction |
| Final ACK | Client → Server | ACK | Client acknowledges FIN |

PSH is not a message-end marker. A TCP stream still requires application-layer framing.

## 13. tcpdump and Socket States

Linux loopback capture:

~~~bash
# Live view
sudo tcpdump -ni lo -nn -tttt -vv 'tcp port 9090'

# Save pcap
sudo tcpdump -ni lo -s 0 -w tcp-lifecycle.pcap 'tcp port 9090'
~~~

If running on another interface, replace `lo` with the corresponding interface. On Windows, select Npcap Loopback Adapter in Wireshark.

Linux commands:

~~~bash
ss -ltnp 'sport = :9090'
ss -tanp '( sport = :9090 or dport = :9090 )'
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -tin
~~~

Windows commands:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9090
Get-NetTCPConnection -LocalPort 9090 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-NetTCPConnection -State TimeWait
~~~

Socket states change quickly. To observe ESTABLISHED, pause the client at the Enter prompt. To observe TIME_WAIT, check immediately after both endpoints close; the state may expire before the command runs.

## 14. Connection Close Variations

- **Server active close:** if the server sends FIN first, the server may enter FIN_WAIT and TIME_WAIT; the client receives FIN and transitions through CLOSE_WAIT/LAST_ACK.
- **Simultaneous close:** both endpoints send FIN nearly simultaneously; CLOSING may appear.
- **Reset:** RST terminates the connection abnormally instead of FIN/ACK.
- **Half-close:** one direction has sent FIN, while the remaining direction can still send data.
- **Application does not drain all data:** closing a socket while unread data remains can result in a reset depending on conditions and the operating system.

Applications should handle EOF, read/write according to the protocol, and close sockets in the specified order.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| SYN-ACK means the application processed the request | SYN-ACK only responds to the TCP handshake |
| TCP ACK means the request is committed | ACK acknowledges bytes at the TCP layer, not business processing |
| One send corresponds to one segment | TCP is a byte stream; the stack may split or coalesce |
| FIN immediately closes both directions | FIN closes the sender's send direction |
| Long-lived CLOSE_WAIT is TIME_WAIT | CLOSE_WAIT means the application has not closed after peer FIN; TIME_WAIT is the post-close protection state |
| TIME_WAIT is always a leak | TIME_WAIT is a normal TCP state |
| RST is equivalent to FIN | RST aborts the connection; FIN is an orderly close |
| PSH marks the end of a message | PSH does not replace framing |
| Not seeing TIME_WAIT in capture means it did not happen | TIME_WAIT is a socket state, not a separate packet |

## 16. Hands-on Checklist

- [ ] Start packet capture before the client connects.
- [ ] Server appears in LISTEN on port 9090.
- [ ] Observe SYN, SYN-ACK, and ACK.
- [ ] Confirm ESTABLISHED on both endpoints.
- [ ] Observe request and response payloads.
- [ ] Client calls shutdown write and sends FIN.
- [ ] Server recv receives EOF.
- [ ] Server sends final data after the client's FIN.
- [ ] Observe the server's FIN and final ACK.
- [ ] Verify the active-closing client enters TIME_WAIT.
- [ ] Distinguish FIN/ACK from RST.
- [ ] Correlate packet capture, socket states, and application logs.

## 17. Self-Check

1. **Server is in LISTEN with no client yet:** there is no ESTABLISHED connection yet.
2. **Client receives SYN-ACK:** the server responded; the client needs to send the final ACK.
3. **ACK increments by one after SYN:** SYN consumes one position in the sequence space.
4. **Two sendall calls are read by one recv:** valid because TCP does not preserve send boundaries.
5. **Client calls shutdown(SHUT_WR):** the client sends FIN but can still receive data.
6. **Server recv returns b"":** the peer closed its send direction; the server can still send in the opposite direction.
7. **CLOSE_WAIT persists for a long time:** check whether the application closes the socket after EOF.
8. **Active closer is in TIME_WAIT:** normal behavior to protect against old connection segments and retransmit the final ACK.
9. **Capture shows RST:** investigate the reset/abort and preceding packets.
10. **TIME_WAIT is not visible in pcap:** check the socket table; TIME_WAIT is not a separate packet.

After this lab, you should be able to trace the sequence LISTEN → SYN/SYN-ACK/ACK → ESTABLISHED → data → FIN/ACK → TIME_WAIT. Packet capture shows what TCP exchanged; the socket table shows which states the kernel holds; application logs show how far the program has processed the data.
