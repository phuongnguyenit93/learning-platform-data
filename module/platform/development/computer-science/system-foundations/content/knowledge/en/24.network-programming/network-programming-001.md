# Socket Lifecycle: Create, Bind, Listen, Accept, Connect, and Close

## What Is a Socket and Why Does It Need a Lifecycle?

In network programming, a program needs an interface to send and receive data through the operating system. A **socket** is a communication endpoint provided by the operating system to a program. The program creates a socket, configures its address and communication type, and then uses read/write operations to exchange data with another endpoint.

A socket is typically identified by a set of information consisting of an address family, socket type, protocol, and endpoint address. With TCP/IP, an endpoint address usually consists of an IP address and a *port*. For example, **192.0.2.10:443** represents a service at IP **192.0.2.10**, port **443**. The IP address locates the network interface; the port helps the operating system deliver data to the right socket or service on that machine.

A socket does not define the meaning of application data on its own. TCP provides a reliable, ordered byte stream; UDP provides independent datagrams. HTTP, DNS, game protocols, or custom application protocols are built at higher layers. Therefore, creating a socket only establishes the transport channel; programs still need to agree on message formats and how data is processed.

A common TCP lifecycle has two roles:

- **Server:** creates a socket, binds the socket to a local address with **bind**, transitions the socket to a connection-waiting state with **listen**, accepts each connection with **accept**, exchanges data, and then closes the connected socket.
- **Client:** creates a socket, actively connects to the server address with **connect**, exchanges data, and then closes the socket.

These calls are typically expressed via the Berkeley sockets API on Unix-like systems and are supported with certain differences on Windows Winsock. In Python, the **socket** module provides a higher-level interface for the same concepts.

## Two Roles and Two Types of Sockets in a TCP Server

A TCP server typically has at least two types of sockets with different responsibilities:

1. **Listening socket:** created, bound to an address, and placed into the listening state. It receives incoming connection requests.
2. **Connected socket:** returned by **accept** when a connection is accepted. It represents a specific communication session with a single client.

This distinction is very important. **accept** does not turn the listening socket into a socket dedicated to one client. The listening socket continues to exist to receive subsequent connections; the new socket returned by **accept** is used to send and receive data with the newly connected client.

~~~mermaid
flowchart TD
    S["Server listening socket"] --> A["accept()"]
    A --> C1["Connected socket with client A"]
    A --> C2["Connected socket with client B"]
    A --> C3["Connected socket with client C"]
    C1 --> X1["Exchange data then close"]
    C2 --> X2["Exchange data then close"]
    C3 --> X3["Exchange data then close"]
    S --> A
~~~

A server can handle connected sockets sequentially, spawn a thread or process per connection, or use an asynchronous/event-driven model. Regardless of the model chosen, the listening socket remains responsible for accepting new connections, while each connected socket manages data for one specific session.

## Server-Side Lifecycle: socket → bind → listen → accept

### 1. socket() — Create a Socket

A program calls **socket()** to ask the operating system to create a socket and return an identifier for use in subsequent calls. On POSIX, the identifier is usually an integer called a *file descriptor*. On Windows, Winsock uses the **SOCKET** type.

The call has three conceptual parameters:

- **Address family:** specifies the address type, such as **AF_INET** for IPv4, **AF_INET6** for IPv6, or **AF_UNIX** for local communication on supported systems.
- **Socket type:** **SOCK_STREAM** is typically used with TCP; **SOCK_DGRAM** is typically used with UDP.
- **Protocol:** specifies a particular protocol; a value of **0** usually asks the operating system to choose the default protocol matching the address family and socket type.

Example in Python:

~~~python
import socket

server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
~~~

The command above creates a TCP socket using IPv4. At this point, the program has not yet asked the socket to listen on a specific port and has no connection to any client.

Socket creation can fail due to exhausted system resources, invalid parameters, or an unsupported protocol. A program should check for errors immediately after creating a socket and release created resources if subsequent steps fail.

### 2. bind() — Bind the Socket to a Local Address

**bind()** associates a socket with a local address, usually consisting of a network interface's IP address and a port number. A server typically needs **bind** to advertise the address to which clients can connect.

Example:

~~~python
server_socket.bind(("127.0.0.1", 5000))
~~~

The address **127.0.0.1** is IPv4 loopback, used only for communication within the same machine. Other machines on the network cannot connect to this loopback address. For a service to accept connections across the machine's IPv4 interfaces, the server can bind to **0.0.0.0**; to accept only on a specific interface, bind to that interface's IP address.

Several concepts to distinguish:

- **Specific address:** restricts the socket to one local interface/IP.
- **Wildcard address:** **0.0.0.0** in IPv4 denotes all local IPv4 interfaces; **::** is the IPv6 wildcard address. Whether an IPv6 socket also accepts IPv4 depends on operating system configuration.
- **Fixed port:** typically used for server services so clients know where to connect.
- **Ephemeral port:** the operating system can automatically choose a suitable port when a program binds port **0**, or when a client socket connects without binding a local address beforehand.

**bind()** can fail if the port is already in use by another process according to operating system rules, if the address does not belong to the local machine, if the program lacks permission to use that port, or if the address configuration is invalid. The **EADDRINUSE** error typically indicates that the address/port is already in use.

Some servers set socket options before binding, for example:

~~~python
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
~~~

**SO_REUSEADDR** can assist with restarting a service in certain situations related to address reuse. Exact rules differ across operating systems; this option does not mean arbitrary multiple processes can bind the same IP/port pair simultaneously. **SO_REUSEPORT** is a different option, with its own platform-specific behavior and support level.

### 3. listen() — Transition a TCP Socket to the Connection-Waiting State

After binding, the server calls **listen()** to mark the TCP socket as a passive socket, ready to accept incoming connection requests.

~~~python
server_socket.listen(5)
~~~

The backlog parameter is a hint/limit related to the queue of connections waiting for the application to accept. How the operating system interprets it, its maximum limit, and how incomplete or completed connection queues are managed depend on the platform. Backlog is not the maximum number of clients an application can serve over its entire runtime.

After **listen**, the socket is in a waiting state. It does not yet represent a data session with a specific client. The server can proceed to call **accept()** to retrieve pending connections.

**listen()** applies to connection-oriented sockets such as TCP. UDP does not have a **listen** and **accept** flow in this model because UDP does not establish a transport connection like TCP.

### 4. accept() — Accept an Incoming Connection

**accept()** retrieves a pending connection request on the listening socket. With a socket in default blocking mode, the call typically waits until a connection arrives or an error occurs.

~~~python
client_socket, client_address = server_socket.accept()
~~~

The result consists of:

- **client_socket:** a new socket used to exchange data with the newly accepted client.
- **client_address:** the remote client's address, usually consisting of its source IP and port.

The listening socket remains open after **accept** returns. The server uses the new socket to communicate with the client and continues calling **accept** on the listening socket to receive other sessions.

A basic server loop:

~~~python
while True:
    client_socket, client_address = server_socket.accept()
    print("Ket noi tu:", client_address)

    # Xu ly du lieu tren client_socket.
    client_socket.close()
~~~

This is a sequential pattern: the server only handles the next connection after finishing the current one. In a real application, if handling a connection takes a long time, the server can spawn threads/processes or register the socket with an event dispatcher to serve multiple clients concurrently.

**accept()** can be interrupted by a signal or return an error if the socket is closed, the queue is no longer valid, or system resources are exhausted. With a non-blocking socket, if no connection is ready yet, the call can return an error equivalent to **EAGAIN** or **EWOULDBLOCK** instead of waiting.

## Client-Side Lifecycle: socket → connect

### 5. connect() — Actively Connect to the Server

The client creates a socket with an address family and communication type compatible with the target service, then calls **connect()** with the server's address.

~~~python
client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client_socket.connect(("127.0.0.1", 5000))
~~~

With blocking TCP, **connect()** usually returns successfully only after the TCP connection establishment process completes. If the server is not listening, the client may receive a connection refused error (**ECONNREFUSED**). If the server or network path does not respond within the time limit, the connection may time out (**ETIMEDOUT**). Specific errors also depend on the operating system and network state.

If the program has not called **bind()** on the client side, the operating system usually chooses a suitable local address and source port automatically. This source address/port pair together with the destination address/port helps distinguish the TCP connection. A TCP connection is typically identified by the four-tuple of source address, source port, destination address, and destination port, along with the transport protocol.

### How Does TCP Establish a Connection?

TCP typically uses a *three-way handshake* to synchronize connection state:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP connection established
~~~

1. The client sends **SYN** to request opening a connection and announce its initial sequence number.
2. The server responds with **SYN + ACK**, acknowledging the request and announcing the server's sequence number.
3. The client sends **ACK** to acknowledge the response. Both sides can begin exchanging data.

**connect()** is an API call on the program side; the TCP handshake is a network protocol operation executed by the TCP/IP stack in the operating system. A program does not need to manually craft individual SYN/ACK packets when using ordinary TCP sockets.

With a non-blocking socket, **connect()** may return immediately while the connection process is still in progress, typically with status **EINPROGRESS** on POSIX. The program must wait for the socket to become ready via **select**, **poll**, **epoll**, **kqueue**, or an equivalent API, and then check the connection outcome using the **SO_ERROR** option. In this case, the socket reporting writable readiness does not by itself guarantee that the connection succeeded.

## Exchanging Data After Connecting

After **accept()** or **connect()** succeeds, both ends use the connected socket to send and receive data. With low-level APIs, the common operations are **send()** and **recv()**; in Python, there are **send()**, **sendall()**, and **recv()**.

~~~python
client_socket.sendall(b"Xin chao")
data = client_socket.recv(1024)
~~~

There is an important characteristic: **TCP is a byte stream, not a protocol that preserves individual message boundaries**. A single **send()** call on the sending side does not necessarily correspond to a single **recv()** on the receiving side. Data may be split across multiple segments, or multiple sends may be received together in one read. **recv(1024)** means reading up to 1024 currently available bytes according to socket conditions, not waiting until 1024 bytes arrive.

The application must define its own *message framing*, for example:

- terminating messages with a newline character;
- using a fixed-size length field at the start of the message;
- using fixed record sizes;
- using a delimiter with an appropriate escape mechanism.

**send()** may only transmit part of the requested data, so low-level programs must loop until everything is sent or an error occurs. Python's **sendall()** helps send the entire buffer or raises an exception. On the receiving side, the program also needs to loop to collect a complete message according to the chosen convention.

With TCP, when **recv()** returns **b""** in Python (or returns **0** in the POSIX API), it indicates that the peer has closed its sending direction in an orderly manner and no more data is waiting to be read. This is an end-of-stream signal, not an empty message sent by the application.

## close() and Connection Termination

### 6. close() — Release the Socket

When a socket is no longer needed, the program closes it to release the descriptor and associated resources.

~~~python
client_socket.close()
~~~

For a server, there are typically two separate close operations:

- closing the connected socket after finishing with a client;
- closing the listening socket when the service stops and no longer needs to accept new connections.

In Python examples using **with**, the socket is closed upon exiting the **with** block, even if an exception is propagated out. This resource management pattern reduces the risk of forgetting to close sockets.

Closing a TCP socket usually initiates TCP's orderly connection teardown procedure. TCP can transmit any remaining buffered bytes before sending a FIN to indicate no more data in that direction. The receiving side reads all remaining data and then sees EOF. TCP teardown may continue through protocol states after the program has called **close**; thus, closing the descriptor in the program and terminating all TCP state in the network are related but not identical concepts.

### How Does shutdown() Differ from close()?

**shutdown()** allows disabling one or both communication directions of a connected socket:

- **SHUT_RD:** stops receiving data;
- **SHUT_WR:** stops sending data; with TCP, the peer is notified of the end of the sending direction once queued data has been processed;
- **SHUT_RDWR:** stops both directions.

**shutdown()** does not replace **close()** for releasing the socket. A program can use **shutdown(SHUT_WR)** when it has finished sending a request while still wanting to read the response, and then call **close()** when done.

One side closing its sending direction does not necessarily discard data in the reverse direction immediately. TCP supports *half-close*, allowing the two sides to end sending independently. The application must clearly specify which side sends the end marker and when the session ends.

When closing a connection, some TCP states such as **TIME_WAIT** may persist in the network stack for a period of time to handle late-arriving packets and ensure the old connection terminates safely. This is a TCP state, not a new application socket that the program must call **accept()** to receive.

## Complete Example: Python TCP Echo Server and Client

The example below uses a simple line-based protocol: the client sends a line ending with **\n**; the server returns a response line. **makefile()** creates a line-oriented read/write interface over the socket, helping the example clearly illustrate application-layer message boundaries.

Run the server first:

~~~python
# server.py
import socket

HOST = "127.0.0.1"
PORT = 5000

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print(f"Server dang lang nghe tai {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        print("Chap nhan ket noi tu", peer)

        with conn:
            with conn.makefile("rwb") as stream:
                line = stream.readline()
                if line:
                    stream.write(b"Server da nhan: " + line)
                    stream.flush()
~~~

Then run the client in another terminal:

~~~python
# client.py
import socket

HOST = "127.0.0.1"
PORT = 5000

with socket.create_connection((HOST, PORT), timeout=5) as sock:
    with sock.makefile("rwb") as stream:
        stream.write("Xin chao server\n".encode("utf-8"))
        stream.flush()

        response = stream.readline()
        print(response.decode("utf-8").rstrip())
~~~

Client-side output:

~~~text
Server da nhan: Xin chao server
~~~

Corresponding execution flow:

1. The server calls **socket()** to create a TCP socket.
2. The server sets the address-reuse option, calls **bind()** with **127.0.0.1:5000**, and then **listen()**.
3. The client creates a socket and calls **connect()** to the same address. The operating system performs the TCP handshake.
4. **accept()** on the server side returns the **conn** socket and client address.
5. The client sends a line; the server reads the line, constructs a response, and sends it back.
6. Upon exiting the **with** blocks, the client socket and the server's connected socket are closed. The listening socket remains open to accept the next client.

This example serves one client at a time and reads only one line per connection. A production server needs timeouts, data validation, handling multiple messages, concurrency management, resource limits, and a defined shutdown procedure. **127.0.0.1** only allows testing on the same machine; for other machines to access it, the server must bind to an appropriate interface address and have network/firewall rules configured to allow traffic.

## TCP and UDP Have Different Lifecycles

You should not blindly apply the **listen()** → **accept()** → **connect()** sequence to every socket. Operations depend on the socket type and protocol.

| Characteristic | TCP (SOCK_STREAM) | UDP (SOCK_DGRAM) |
|---|---|---|
| Communication model | Connection-oriented byte stream | Datagram, no transport connection establishment |
| listen() / accept() | Used on the server side | Not used |
| connect() | Establishes a TCP connection to the server | Can set a default destination and filter peer; no TCP handshake |
| Sending data | send() / sendall() | sendto() or send() after connect |
| Receiving data | recv() reads from byte stream | recvfrom() receives datagram and source address |
| Message boundaries | Application-defined | Each datagram preserves packet boundaries |
| Reliability and ordering | TCP handles reliable, ordered delivery | UDP does not guarantee delivery, ordering, or deduplication |

With UDP, a server typically creates a datagram socket, calls **bind()** on a port, and uses **recvfrom()** to receive individual datagrams and **sendto()** to send replies back to the source address. A client can send via **sendto()** without calling **connect()**. If **connect()** is called on a UDP socket, the operating system records a default peer for send/receive operations; this does not perform a handshake and does not turn UDP into TCP.

A minimal UDP example:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("127.0.0.1", 5001))
    data, peer = server.recvfrom(2048)
    server.sendto(b"Da nhan: " + data, peer)
~~~

This snippet illustrates the API differences: there is no **listen()** or **accept()**, and each **recvfrom()** receives one datagram. Datagram size is bounded by the protocol and network environment; an overly large datagram may be fragmented or fail to traverse the network depending on the path.

## Common Errors and How to Handle Them

| Situation | Possible Cause | What to Check |
|---|---|---|
| socket() fails | Out of resources, unsupported address family or socket type | Check arguments, system limits, and error details |
| bind() reports EADDRINUSE | Address/port already in use or cannot yet be reused per OS policy | Check listening processes, bind address, and socket options |
| bind() reports address error | IP address does not belong to machine or wrong address family | Check interface config, IPv4/IPv6, and address structure |
| accept() waits forever | No client has connected yet; socket is blocking | Check client, IP/port, firewall, and timeouts |
| connect() reports ECONNREFUSED | No service listening at destination port or connection rejected | Check that server called listen(), address, and port |
| connect() times out | Server/network unresponsive or packets filtered | Check routing, firewall, service status, and timeout |
| recv() returns incomplete data | TCP returned currently available bytes, less than one full message | Loop reading according to application framing rules |
| recv() returns 0 | Peer closed its sending direction in an orderly way | Finish processing received data and close session properly |
| Sending data fails partway | Peer closed connection, network error, or socket no longer valid | Catch errors, determine session state, and do not assume retrying is always safe |

On POSIX, errors are usually reported via return values and **errno**; in Python, many socket errors are represented by exceptions such as **OSError**, **socket.timeout**, or subclasses. On Windows Winsock, error codes and some API details differ from POSIX. Programs should log the failed operation, target address, and error code for diagnostics, and release sockets when they can no longer be used.

Some principles for safe and resilient implementation:

- Always check the result of each create, bind, listen, accept, and connect call.
- Set appropriate timeouts for operations that may block indefinitely; on servers, consider read/write timeouts and connection lifetimes.
- Close sockets on every execution path, including when exceptions occur.
- Never assume a single recv() receives a full message or a single send() transmits all data.
- Validate and bound received data sizes before allocating memory or processing.
- Do not treat IP addresses and ports as a user authentication mechanism. Services require authentication, authorization, and encryption when security is needed.
- With non-blocking TCP, explicitly design connection states and handle readiness events; do not treat every transient error as a permanent connection failure.

## From Sockets to Network Services

A socket is the junction between an application program and the operating system's protocol stack. When a client calls **connect()**, the operating system handles TCP/IP details such as handshaking, retransmission, flow control, and congestion control. When a program calls **send()** or **recv()**, data is exchanged through socket buffers and the network stack; the application does not directly manipulate individual Ethernet frames or IP packets.

A service typically stacks multiple layers:

~~~mermaid
flowchart TD
    APP["Application protocol<br/>HTTP · custom protocol"]
    TLS["TLS (if security is needed)"]
    TRANS["TCP or UDP"]
    NET["IP"]
    LINK["Data link<br/>Ethernet · Wi-Fi"]
    PHY["Transmission medium"]
    APP --> TLS
    TLS --> TRANS
    TRANS --> NET
    NET --> LINK
    LINK --> PHY
~~~

TLS is usually built over a TCP stream to encrypt and authenticate the communication channel; some other security protocols can operate over UDP. HTTP/1.1 and HTTP/2 typically run over TCP (often via TLS); HTTP/3 uses QUIC over UDP. Consequently, choosing between TCP and UDP depends on application requirements for ordering, reliability, latency, and packet loss handling.

The socket lifecycle connects programming concepts with system mechanisms: the operating system allocates and manages sockets, IP addresses/ports identify endpoints, TCP or UDP transports data, and the program defines messages and error handling. Understanding the exact role of each call enables learners to read network code, diagnose connection failures, and build services with clear resource management.

## Key Takeaways

For a TCP server, the basic sequence of operations is **socket()** → **bind()** → **listen()** → **accept()** → data exchange → **close()**. **accept()** returns a dedicated connected socket for each client; the listening socket continues accepting new connections. For a TCP client, the typical sequence is **socket()** → **connect()** → data exchange → **close()**.

**bind()** assigns a local address, **listen()** prepares a passive TCP socket, **accept()** retrieves an incoming connection, **connect()** initiates a connection to a server, and **close()** releases the socket. Once established, TCP provides a byte stream; applications must implement message framing and handle partial reads and writes. UDP uses a datagram model with **sendto()**/**recvfrom()** and does not use **listen()**/**accept()** like TCP. Grasping these differences is foundational for building, operating, and debugging network programs.
