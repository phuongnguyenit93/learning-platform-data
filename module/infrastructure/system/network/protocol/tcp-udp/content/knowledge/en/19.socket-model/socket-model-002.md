# socket, bind, listen, accept, connect, and close

In the `NETWORK_PROTOCOL_TCP_UDP` module, we distinguish TCP, which transmits a connection-oriented byte stream, from UDP, which transfers independent datagrams. Applications use both protocols through a **socket**: a communication endpoint provided by the operating system. The calls `socket()`, `bind()`, `listen()`, `accept()`, `connect()`, and `close()` form the common socket lifecycle, especially when building servers and clients.

Each of these calls has a distinct role. `socket()` creates a socket; `bind()` attaches the socket to a local IP address and port; `listen()` places a TCP socket into a state waiting for connections; `accept()` retrieves an incoming TCP connection and returns a separate socket for exchanging data; `connect()` initiates a TCP connection or sets a default peer for UDP; `close()` releases a reference to the socket and starts protocol-appropriate teardown. Understanding the exact sequence helps avoid port errors, binding to the wrong address, confusing listening sockets with data sockets, and improper connection shutdown.

## 1. What Is a Socket?

A socket is a programming interface for applications to exchange data over a network or between processes on the same machine. For Internet sockets, applications typically choose:

- **Address family:** the address family, such as `AF_INET` for IPv4 and `AF_INET6` for IPv6.
- **Socket type:** the communication type, usually `SOCK_STREAM` for TCP or `SOCK_DGRAM` for UDP.
- **Protocol:** the specific transport protocol, usually left as `0` so the operating system picks the default protocol matching the family/type.

Python example:

```python
import socket

# TCP/IPv4
tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# UDP/IPv4
udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

tcp_sock.close()
udp_sock.close()
```

A network socket is typically identified during communication by its protocol and associated addresses/ports. With TCP, a connection is distinguished by the 4-tuple of source IP address, source port, destination IP address, and destination port, along with the TCP protocol. With UDP, a socket is bound to a local address and can receive datagrams from multiple peers if the application does not restrict the peer.

A socket is an OS API-layer object. It is not synonymous with a network port: a port is a number in the TCP/UDP header; a socket also has its own state, communication type, associated addresses, and data queues.

## 2. TCP Server and Client Lifecycle

A TCP server typically creates a socket, binds to an address/port, calls listen to wait for connections, and then calls accept to receive each incoming connection. A client typically creates a socket and calls connect to the server's address/port.

```text
TCP SERVER                                  TCP CLIENT
    |                                           |
 socket()                                    socket()
    |                                           |
 bind(IP, port)                                 |
    |                                      connect(IP, port)
 listen()                                      |
    |<----------- TCP handshake -------------->|
 accept()                                      |
    |                                           |
 recv()/send() <-----------------------> send()/recv()
    |                                           |
 close(connected socket)                   close(client socket)
    |                                           |
 close(listening socket)                        |
```

The TCP handshake typically consists of SYN, SYN-ACK, and ACK. `connect()` on the client usually returns success only after the connection is established per API semantics; `accept()` on the server returns a new socket representing that connection.

Key point: the listening socket and the connected socket are two separate objects. The server keeps the listening socket to continue accepting new connections; each time `accept()` succeeds, the operating system returns a separate connected socket for the application to exchange data with one client.

## 3. `socket()` — Creating a Socket

`socket()` asks the operating system to create a socket with a specified address family, type, and protocol. If successful, the API returns a socket handle or file descriptor that the application uses in subsequent calls.

Example:

```python
import socket

tcp_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
udp_server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
```

Common options:

| Parameter | Example | Meaning |
|---|---|---|
| Address family | `AF_INET` | Use IPv4 addresses. |
| Address family | `AF_INET6` | Use IPv6 addresses. |
| Socket type | `SOCK_STREAM` | Stream-oriented socket; for Internet sockets, usually TCP. |
| Socket type | `SOCK_DGRAM` | Datagram socket; for Internet sockets, usually UDP. |
| Protocol | `0` | Select default protocol based on family and type. |

Creating a socket does not mean a port is bound, listening has started, or a connection exists. Those steps are performed by separate calls. If `bind()` is not called and no local address is specified otherwise, the operating system typically selects a local source address and port automatically when the socket begins communicating.

## 4. `bind()` — Associating a Socket with a Local Address

`bind()` associates a socket with a local address, usually an IP address and port pair. Servers typically bind to a well-known service port so clients can reach them. For example, an application server might bind to TCP `8080` or UDP `9000`.

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(("0.0.0.0", 8080))
```

In this example:

- `0.0.0.0` is the IPv4 wildcard address, meaning bind across suitable local IPv4 interfaces.
- `8080` is the local port the socket requests to use.
- This command does not yet put the TCP socket into a listening state; `listen()` must be called afterward.

### Which Address to Bind To?

| Bind address | Common meaning |
|---|---|
| `127.0.0.1` | Accepts only IPv4 loopback connections from the same machine. Other machines on the network cannot connect directly to this address. |
| `0.0.0.0` | Accepts on suitable local IPv4 interfaces, depending on OS configuration and firewall rules. |
| A specific IPv4 address | Binds only to that interface/address; useful when the host has multiple networks. |
| `::1` | IPv6 loopback address. |
| `::` | IPv6 wildcard address; whether it also accepts IPv4-mapped connections depends on OS/socket dual-stack configuration. |

Do not use wildcard addresses mechanically. If a service should only be accessed locally, binding to loopback or a private interface reduces exposure. If it needs to accept traffic from a LAN, bind to an appropriate address and check firewall rules.

### Common Bind Errors

- **Address already in use:** the port is already used by another socket, or an older socket remains in a state causing bind rejection under OS rules. Check which process holds the port and use appropriate socket options such as `SO_REUSEADDR` when needed.
- **Permission denied:** some operating systems restrict binding to privileged or system ports if the process lacks the required permissions.
- **Cannot assign requested address:** the requested IP address is not configured on the host or does not belong to a bindable interface.

`SO_REUSEADDR` and `SO_REUSEPORT` have different rules across operating systems. Do not enable them indiscriminately to mask port conflicts; understand the goal, such as fast server restarts, load distribution across sockets, or multicast binding.

## 5. `listen()` — Putting a TCP Socket into Connection-Waiting State

`listen()` applies only to stream-type sockets that support listening mode, typically TCP. After binding, the server calls `listen()` to inform the operating system that the socket will accept incoming TCP connections.

```python
server.listen(128)
```

The backlog parameter hints at the queue size for connections waiting to be accepted by the application. Exact meaning and limits depend on the operating system; the OS may cap or adjust the value. Backlog is not the maximum number of clients a server can serve over its entire lifetime, nor is it the number of active connected sockets.

After `listen()`, the socket becomes a **listening socket**. It is not used as a regular data socket for individual clients. The application calls `accept()` to retrieve connections.

UDP does not call `listen()`: UDP has no TCP handshake and no stream-style listening state. A UDP server typically creates a socket, binds to a port, and then calls `recvfrom()` or `recv()` to receive datagrams.

## 6. `accept()` — Accepting a TCP Connection and Creating a Separate Socket

`accept()` takes a pending TCP connection from the listening socket's queue. On success, the API returns a new socket along with the peer address. The new socket is used to exchange data with that specific client.

```python
conn, client_address = server.accept()
print("Client connected:", client_address)

data = conn.recv(4096)
conn.sendall(b"Received: " + data)

conn.close()
```

`server` remains the listening socket. Closing `conn` finishes using that connected socket, but does not automatically close `server`. The server can keep calling `accept()` to receive other clients.

A simple server may process each client sequentially. Real servers typically use threads, processes, event loops, or asynchronous mechanisms to serve many concurrent connections. Regardless of the model, each TCP connection still has its own state and connected socket.

### Minimal Complete TCP Server Example

```python
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(16)
    print(f"Listening on {HOST}:{PORT}")

    conn, peer = listener.accept()
    with conn:
        print("Accepted:", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"OK: " + data)
```

This example demonstrates one client and a single read. In real applications, TCP is a byte stream, so `recv(1024)` may return fewer bytes than the application sent; framing and read/write loops matching the application protocol are required.

## 7. `connect()` — Initiating a Connection or Selecting a UDP Peer

### With TCP

A TCP client typically calls `connect()` to request establishing a connection to the server's IP address and port:

```python
client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(("192.0.2.20", 8080))
client.sendall(b"Hello server")
reply = client.recv(1024)
client.close()
```

`connect()` typically causes the operating system to perform the TCP handshake. If the server is not listening, the network path is blocked, or a timeout expires, the call fails with a corresponding error. With non-blocking sockets, the initial result may indicate the operation is in progress; the application must check completion status per OS API rules.

Once connected, the operating system has determined both the local address/port and the peer address/port. If the application did not bind locally beforehand, the OS typically chooses a source address and an ephemeral port automatically.

### With UDP

UDP has no transport-layer handshake. Even so, many APIs still allow calling `connect()` on a UDP socket. In this case, `connect()` typically sets a default peer for the socket, allowing the application to use `send()`/`recv()` instead of always specifying an address via `sendto()`/`recvfrom()`.

```python
import socket

udp_client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_client.connect(("192.0.2.20", 9000))
udp_client.send(b"status?")
reply = udp_client.recv(2048)
udp_client.close()
```

For UDP, `connect()` does not establish a reliable connection, does not send SYN, does not negotiate sequence numbers, and does not generate ACKs. It merely configures a default peer at the socket layer; on many operating systems, datagrams received from other peers will not be delivered through a connected UDP socket in the usual way. Certain ICMP errors like Port Unreachable may also be reported to the socket, but that does not turn UDP into a connection-oriented protocol.

A UDP server typically does not call `accept()`. It binds to a port and uses `recvfrom()` to receive datagrams along with the sender's address; it can then reply using `sendto()` to that address.

## 8. `close()` — Releasing a Socket and Ending Communication

`close()` closes the socket's handle or file descriptor in the process and releases the reference held by that process. For TCP, when the socket is closed normally and no related references remain, the operating system performs the appropriate TCP teardown, usually including sending a FIN once pending data has been handled according to stack policy.

Closing a socket does not mean the peer has received or processed all application data. If you need assurance that the destination application has processed a request, there must be an application-layer response. TCP ACKs confirm bytes at the transport layer, not business completion.

### Orderly TCP Teardown

TCP is full-duplex: each direction of transmission can be closed independently. When one side finishes sending, it can send a FIN to close its sending direction; the other side acknowledges it and can still send data in the remaining direction before closing.

```text
Client                                      Server
  |                                            |
  |---------------- FIN ---------------------->|
  |<--------------- ACK -----------------------|
  |                                            |
  |<--------------- FIN -----------------------|
  |---------------- ACK ---------------------->|
  |                                            |
```

This is a high-level diagram of normal connection closing. Packet ordering may combine ACK with FIN, and resets or network errors can produce different teardown flows.

### How Does `shutdown()` Differ from `close()`?

On common socket APIs, `shutdown()` allows stopping sending, receiving, or both directions on a socket without necessarily releasing the handle immediately. With TCP, `shutdown(SHUT_WR)` typically indicates the application will send no more data and allows TCP to send FIN after queued data. The application can still continue reading data in the reverse direction.

`close()` releases the process's handle. Depending on the OS and whether handles/descriptors have been duplicated, socket state may remain in the kernel to finish TCP teardown. Do not use `close()` as proof that the peer received the final data; if an explicit termination protocol is needed, exchange completion and acknowledgment messages at the application layer before closing.

### TIME_WAIT

In certain TCP closes, the endpoint actively sending the final FIN or acknowledging the final FIN enters the `TIME_WAIT` state per TCP rules. This state helps handle old segments still lingering on the network and allows retransmitting the final ACK if needed. `TIME_WAIT` is a normal TCP state, not necessarily a socket leak. When diagnosing port rebind errors, check address, port, protocol, socket options, and connection states rather than concluding purely from seeing TIME_WAIT.

## 9. UDP Sockets: bind, sendto, recvfrom, and close

The UDP lifecycle is simpler because there is no `listen()` or `accept()`:

```text
UDP SERVER                                  UDP CLIENT
    |                                           |
 socket()                                    socket()
    |                                           |
 bind(IP, port)                                 |
    |                              sendto(data, server_address)
 recvfrom() <-----------------------------------|
    |                                           |
 sendto(reply, client_address) ----------------> recvfrom()
    |                                           |
 close()                                     close()
```

UDP server example:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("127.0.0.1", 9000))
    print("UDP server ready")

    data, peer = server.recvfrom(2048)
    print("Received from", peer, data)
    server.sendto(b"ACK", peer)
```

A bound UDP socket can receive datagrams from multiple peers. Each datagram retains its own boundary; one `recvfrom()` receives one datagram, though if the buffer is too small, remaining data may be truncated depending on the API. Do not assume UDP will merge consecutive datagrams into a stream like TCP.

A UDP client can skip `bind()` and let the OS automatically choose a source port on the first send. If a fixed source port is required or datagrams must be received at a known port, the application can bind explicitly.

## 10. Summary Table of Socket Calls

| Call | TCP server | TCP client | UDP server/client |
|---|---|---|---|
| `socket()` | Creates listening socket | Creates socket to connect | Creates datagram socket |
| `bind()` | Usually binds service port | Optional; OS can auto-select source port | Server usually binds; client as needed |
| `listen()` | Yes, after bind | No | No |
| `accept()` | Yes, creates separate connected socket | No | No |
| `connect()` | Not needed for listening socket; can be used for peer-oriented TCP socket | Yes, initiates TCP connection | Optional, sets default peer; no UDP handshake |
| `send()` / `recv()` | Used on accepted socket | Used after connect | Used when UDP socket is connected |
| `sendto()` / `recvfrom()` | Not normal communication flow | Not normal communication flow | Commonly used to send/receive datagrams and peer address |
| `shutdown()` | Can close one or both directions | Can close one or both directions | No UDP FIN semantics; support varies by API and OS |
| `close()` | Closes connected sockets and eventually listening socket | Closes client socket | Closes datagram socket |

Not every API requires calling functions in the exact same form. This table describes the common Internet socket model; details may vary between POSIX, Winsock, Python, and other runtimes.

## 11. Complete Example: TCP Client/Server

To observe the lifecycle, run the server first in one terminal:

```python
# server.py
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print("Waiting for a client...")

    conn, peer = listener.accept()
    with conn:
        print("Connected:", peer)
        data = conn.recv(1024)
        print("Data:", data)
        conn.sendall(b"Hello from server")
```

Then run the client in another terminal:

```python
# client.py
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("127.0.0.1", 8080))
    client.sendall(b"Hello from client")
    response = client.recv(1024)
    print("Response:", response)
```

Observe the sequence: the server creates a socket, binds, listens, and calls accept; the client creates a socket and calls connect; both sides exchange bytes; afterward, the sockets are closed. This example uses a single small read purely to illustrate the API. Real protocols need framing, loops to read complete data, and handling for multiple clients.

## 12. Diagnosing Sockets and Ports on a Real Machine

When an application fails to connect, check what state the sockets are in and which process holds the port.

On Linux:

```bash
# Listening TCP sockets, with process info if permitted
sudo ss -lntp

# Bound UDP endpoints
sudo ss -lnup

# All TCP connections with states
sudo ss -tanp

# Details for port 8080
sudo ss -lntp 'sport = :8080'
```

On Windows PowerShell:

```powershell
# Listening TCP sockets
Get-NetTCPConnection -State Listen

# UDP endpoints
Get-NetUDPEndpoint

# Test TCP connectivity to server
Test-NetConnection 127.0.0.1 -Port 8080
```

`Test-NetConnection -Port` checks TCP connectivity. It does not confirm the application handles the application-layer protocol properly and does not test UDP.

Common symptoms:

| Symptom | What to check |
|---|---|
| `Connection refused` | Destination host is reachable, but no matching TCP socket is listening, or a device actively rejected it. |
| Timeout during connect | Firewall, routing, NAT, unresponsive server, or packets dropped in transit. |
| `Address already in use` on bind | Another socket is using the port, or bind state/options are incompatible. |
| Client connects locally on server but not from another host | Server may only be bound to loopback; check bind address and firewall. |
| UDP send succeeds without error but receives no reply | `sendto()` does not confirm delivery; check receiving socket, port, firewall, and reply logic on both ends. |
| Server accepts connection but does not read complete message | TCP is a byte stream; check framing and `recv()` loop. |

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `socket()` already opens a port for other machines to access. | `socket()` only creates the socket; the server needs `bind()` and, for TCP, `listen()`. |
| `bind()` starts the TCP handshake. | `bind()` attaches a local address; a TCP client typically initiates the handshake with `connect()`. |
| `listen()` is used for both TCP and UDP. | `listen()` belongs to connection-oriented socket models like TCP; a UDP server binds and receives datagrams. |
| `accept()` returns the listening socket itself. | `accept()` returns a new connected socket; the listening socket keeps waiting for other clients. |
| UDP `connect()` creates a reliable connection. | It selects a default peer at the socket layer; UDP still has no handshake, ACK, or built-in retransmission. |
| `close()` proves the peer processed the data. | `close()` releases the handle and starts/continues socket teardown; business confirmation requires an application protocol. |
| TCP `recv()` always returns all data from one `send()`. | TCP is a byte stream; applications must implement framing and read completely per protocol rules. |
| TIME_WAIT is always a bug or leak. | It is a normal TCP state for handling old segments and final ACKs. |

## 14. Key Takeaways

- A socket is a communication endpoint provided by the operating system; it is not synonymous with a port number.
- `socket()` creates a socket; `bind()` attaches a local address/port.
- A TCP server calls `listen()` then `accept()`; each successful `accept()` returns a separate connected socket.
- A TCP client calls `connect()` to initiate the handshake and establish a connection.
- UDP does not use `listen()` or `accept()`; servers usually bind and use `recvfrom()`/`sendto()`.
- UDP `connect()` only sets a default peer at the socket layer and does not add reliability or a TCP handshake.
- `close()` releases the handle; TCP may perform FIN teardown and enter TIME_WAIT. `shutdown()` can close one direction before releasing the handle.
- When troubleshooting, check bind address, port, socket state, firewall, and exact TCP/UDP protocol behavior.

Understanding the socket lifecycle helps identify whether an application is creating an endpoint, waiting for connections, accepting clients, sending/receiving data, or closing communication. Combining this knowledge with TCP handshakes, UDP datagrams, and tools like `ss`, `Get-NetTCPConnection`, or Wireshark enables isolating network issues from the socket up through the network path and application.
