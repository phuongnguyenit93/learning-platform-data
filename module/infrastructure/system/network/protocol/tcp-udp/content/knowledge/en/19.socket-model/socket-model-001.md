# Socket API and the Boundary Between Application and Operating System

An application does not build TCP segments or UDP datagrams by controlling the network interface card directly. Instead, the application uses the **Socket API** to ask the operating system to create a network endpoint, bind that endpoint to an address and port, send data, receive data, and manage the communication lifecycle. The kernel maintains protocol state, buffers, packet queues, and interacts with network devices.

A socket is the boundary between application logic and the operating system's network stack. Applications work with bytes, datagrams, addresses, and I/O states through calls such as **socket()**, **bind()**, **connect()**, **listen()**, **accept()**, **send()**, **recv()**, and **close()**. The kernel handles details such as the TCP handshake, sequence numbers, ACKs, retransmissions, UDP headers, IP routing, and packet transmission over the interface.

In the NETWORK_PROTOCOL_TCP_UDP module, it is important to understand that a socket is not a TCP packet or a network connection in a physical sense. A socket is an object managed by the operating system and manipulated by the application via a descriptor/handle. The same API can create a TCP stream socket or a UDP datagram socket; how sending, receiving, error reporting, and closing behave depends on the socket type and protocol.

## 1. What Is a Socket?

A **socket** is a communication endpoint provided by the operating system to a process. For an Internet socket, an endpoint is typically associated with:

- An address family, such as IPv4 (AF_INET) or IPv6 (AF_INET6).
- A socket type, such as stream (SOCK_STREAM) or datagram (SOCK_DGRAM).
- A protocol, usually TCP or UDP.
- A local IP address and port; when a specific peer exists, also the IP address and port on the remote side.

On Unix-like operating systems, socket() returns a **file descriptor (FD)**, usually a non-negative integer. An FD is an entry in the process's descriptor table that references a socket object managed by the kernel. On Windows, Winsock uses a SOCKET handle and its own initialization/management functions; the concepts of endpoint and kernel boundary remain similar.

One FD is not synonymous with one TCP connection:

- A TCP listening socket represents an endpoint waiting for incoming connections.
- Each time accept() succeeds, the server receives a new socket representing a specific connection.
- A TCP client typically has one socket for the connection it actively initiates with connect().
- A UDP socket can send and receive multiple datagrams, potentially from multiple peers if no peer is attached via connect().

~~~text
Application (user space)
    |
    | socket(), bind(), connect(), send(), recv()
    v
================ Syscall boundary ================
    |
    v
Kernel / Socket layer
    |-- socket state and protocol state
    |-- send/receive buffers
    |-- TCP or UDP
    |-- IP routing, neighbor resolution
    |-- network interface queue
    v
Network interface / driver
    |
    v
Network
~~~

This diagram is a conceptual model. The actual path may traverse firewalls, namespaces, virtual interfaces, tunnels, proxies, or hardware offloads before a packet leaves the machine.

## 2. socket() Creates an Endpoint and Selects the Communication Type

Common POSIX call:

~~~c
int fd = socket(AF_INET, SOCK_STREAM, 0);
~~~

Three main parameters:

| Parameter | Examples | Meaning |
|---|---|---|
| domain | AF_INET, AF_INET6 | Address family used by the socket |
| type | SOCK_STREAM, SOCK_DGRAM | Data transfer semantics |
| protocol | 0, IPPROTO_TCP, IPPROTO_UDP | Specific protocol; 0 typically asks the OS to choose the default protocol matching domain/type |

Common combinations:

| Domain | Type | Protocol | Purpose |
|---|---|---|---|
| AF_INET | SOCK_STREAM | IPPROTO_TCP or 0 | TCP over IPv4 |
| AF_INET6 | SOCK_STREAM | IPPROTO_TCP or 0 | TCP over IPv6 |
| AF_INET | SOCK_DGRAM | IPPROTO_UDP or 0 | UDP over IPv4 |
| AF_INET6 | SOCK_DGRAM | IPPROTO_UDP or 0 | UDP over IPv6 |

SOCK_STREAM represents a connection-oriented, ordered byte stream with reliable delivery mechanisms when using TCP. SOCK_DGRAM represents exchanging discrete datagrams; with UDP, each send creates a data unit with its own boundary, but delivery and ordering are not guaranteed by UDP.

socket() usually only creates a local object in the kernel. It does not necessarily send any packets onto the network yet. With TCP, the handshake only begins when the application calls connect() or when the server receives an incoming connection. With UDP, creating a socket does not perform a handshake either.

## 3. Socket Addresses: IP, Port, and the sockaddr Structure

The Socket API uses address structures to represent endpoints. Functions like bind() and connect() take a pointer of type struct sockaddr *, although applications typically build a specific structure such as sockaddr_in or sockaddr_in6.

IPv4:

~~~c
struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(8080);
inet_pton(AF_INET, "192.0.2.10", &addr.sin_addr);
~~~

IPv6:

~~~c
struct sockaddr_in6 addr6 = {0};
addr6.sin6_family = AF_INET6;
addr6.sin6_port = htons(8080);
inet_pton(AF_INET6, "2001:db8::10", &addr6.sin6_addr);
~~~

Ports in socket structures are represented in **network byte order**. htons() converts a 16-bit integer from host byte order to network byte order; ntohs() converts back. For 32-bit values, there are htonl() and ntohl().

inet_pton() converts a text-format IP address into binary form. When handling addresses where IPv4 vs. IPv6 is not known in advance, applications typically use getaddrinfo() to obtain a list of suitable addresses rather than manually parsing IP strings.

When a storage area capable of holding either IPv4 or IPv6 is needed, use struct sockaddr_storage. This structure is large enough and properly aligned for common socket address types.

### Wildcard and Loopback Addresses

- 0.0.0.0 in an IPv4 bind() typically means listening on all suitable local IPv4 addresses.
- 127.0.0.1 is IPv4 loopback, used only for on-host communication.
- :: is the IPv6 wildcard address.
- ::1 is IPv6 loopback.

Binding to a wildcard address does not mean the socket automatically receives packets sent to every interface regardless of firewall or routing. It only asks the kernel to associate the socket with suitable local addresses; network policies still determine whether packets reach the socket.

## 4. bind() Associates a Socket with a Local Address

bind() asks the kernel to associate a socket with an IP address and port on the local host:

~~~c
if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
    perror("bind");
    close(fd);
}
~~~

Servers usually bind to a well-known port so clients can connect to them. UDP servers also typically bind to a fixed port to receive datagrams sent to that port.

A TCP or UDP client does not necessarily have to call bind() before sending. If unbound, the kernel can automatically select an appropriate source address based on the route and assign an ephemeral port. getsockname() can be used to inspect the assigned local address/port.

Common bind() errors:

- EADDRINUSE: the address/port is already in use under current binding rules.
- EACCES: permission denied for binding in certain cases, such as privileged ports on Unix systems.
- EADDRNOTAVAIL: the requested IP address does not exist or is not available on the host.

SO_REUSEADDR and SO_REUSEPORT can change binding rules or connection/datagram distribution on some operating systems. Semantics vary across platforms; do not enable them out of habit without understanding the deployment requirements.

## 5. TCP Server: listen() and accept()

A TCP server typically creates a listening socket in the following sequence:

1. socket() creates a TCP socket.
2. setsockopt() may set required options.
3. bind() attaches the socket to a local address and port.
4. listen() transitions the socket into a connection-listening state.
5. accept() retrieves a connection that has completed the handshake from the queue and returns a new socket.
6. The server uses the new socket to recv()/send() data with the client.
7. The server calls close() on the connected socket when finished; the listening socket can continue accepting other clients.

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_STREAM)"] --> B["setsockopt (if needed)"]
    B --> C["bind(local IP, port)"]
    C --> D["listen(backlog)"]
    D --> E["accept()"]
    E --> F["New socket for one client"]
    F --> G["recv() / send()"]
    G --> H["close() client socket"]
    H --> E
~~~

Lifecycle example:

~~~c
int listen_fd = socket(AF_INET, SOCK_STREAM, 0);
if (listen_fd == -1) {
    perror("socket");
    exit(EXIT_FAILURE);
}

if (bind(listen_fd, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
    perror("bind");
    close(listen_fd);
    exit(EXIT_FAILURE);
}

if (listen(listen_fd, 128) == -1) {
    perror("listen");
    close(listen_fd);
    exit(EXIT_FAILURE);
}

for (;;) {
    struct sockaddr_storage peer;
    socklen_t peer_len = sizeof(peer);
    int client_fd = accept(listen_fd,
                           (struct sockaddr *)&peer,
                           &peer_len);
    if (client_fd == -1) {
        if (errno == EINTR)
            continue;
        perror("accept");
        break;
    }

    /* Handle client_fd in a thread, process, or event loop. */
}

close(listen_fd);
~~~

This illustrative snippet omits thread/process management details and application-specific error-handling policies. In a real server, do not handle every client sequentially in the loop if one client can block accepting other clients.

listen_fd and client_fd have different roles. The listening socket continues waiting for new connections. The socket returned from accept() represents a specific TCP session with its own peer IP/port and TCP state.

backlog is a hint for the number of connections waiting to be accepted. How the kernel manages the SYN queue and completed accept queue varies by operating system and configuration; backlog should not be understood as a limit on the total number of clients the server can serve over its lifetime.

## 6. TCP Client: connect() Requests Connection Establishment

A TCP client creates a socket and calls connect() with the server address:

~~~c
int fd = socket(AF_INET, SOCK_STREAM, 0);
if (fd == -1) {
    perror("socket");
    exit(EXIT_FAILURE);
}

if (connect(fd, (struct sockaddr *)&server, sizeof(server)) == -1) {
    perror("connect");
    close(fd);
    exit(EXIT_FAILURE);
}

/* TCP connection established per connect() result. */
~~~

With a blocking socket, connect() typically waits until the handshake completes or an error is determined. The kernel sends SYN, processes SYN-ACK, sends ACK, and updates TCP state. The application does not need to craft the three handshake packets manually.

When connect() succeeds, it indicates that the TCP connection has been established at the transport layer at the moment of return. It does not prove that the server application is ready to process a specific business request.

If the socket is non-blocking, connect() may return -1 with errno == EINPROGRESS. The application waits for the socket to become writable via poll()/epoll() and then reads SO_ERROR to determine whether the connection actually succeeded or failed. Writable only indicates that the connection operation has a result ready; SO_ERROR must be checked.

## 7. UDP Sockets: No listen() or accept()

UDP does not establish connections in the TCP style. A UDP server typically:

1. Calls socket(AF_INET, SOCK_DGRAM, 0).
2. Calls bind() on the port to receive on.
3. Calls recvfrom() or recvmsg() to receive a datagram and its source address.
4. Calls sendto() to reply with a datagram to the destination address.

~~~mermaid
flowchart TD
    A["socket(AF_INET, SOCK_DGRAM)"] --> B["bind(local IP, port)"]
    B --> C["recvfrom() / recvmsg()"]
    C --> D["Process one datagram"]
    D --> E["sendto() if response is needed"]
    E --> C
~~~

UDP has no listen() or accept() because there is no handshake and no separate socket created per peer as in the TCP server model. A single UDP socket can receive datagrams from multiple sources; the application reads the source address accompanying each datagram.

Example of receiving a datagram:

~~~c
char buffer[2048];
struct sockaddr_storage peer;
socklen_t peer_len = sizeof(peer);

ssize_t n = recvfrom(fd, buffer, sizeof(buffer), 0,
                    (struct sockaddr *)&peer, &peer_len);
if (n == -1) {
    perror("recvfrom");
} else {
    /* n is the number of bytes in the received datagram. */
}
~~~

A single recvfrom() receives at most one datagram. If the buffer is smaller than the datagram, the excess portion may be truncated; how truncation is detected depends on the API/flags and operating system. With recvmsg(), the application can check MSG_TRUNC and use appropriate flags to know if a datagram was truncated.

A UDP datagram with a 0-byte payload is valid. Therefore, recvfrom() returning 0 on UDP can be an empty datagram and does not mean the peer has closed the socket. This differs from TCP, where recv() returns 0 when the peer has performed an orderly close of its sending side and remaining data has been read.

## 8. connect() on UDP Does Not Create a Handshake

A UDP socket can also call connect():

~~~c
connect(udp_fd, (struct sockaddr *)&peer, sizeof(peer));
~~~

For UDP, connect() only attaches a default peer to the local socket. The kernel typically uses this information to:

- Allow the application to use send() instead of sendto() without specifying the destination every time.
- Filter incoming datagrams by the attached peer, depending on the platform.
- Select an appropriate route and source address.
- Associate certain asynchronous errors, such as ICMP errors, more specifically with the socket.

There is no SYN, SYN-ACK, or ACK handshake. UDP connect() typically sends no packets over the network and does not prove the peer exists. Errors may appear only after the application sends a datagram and the kernel receives an ICMP error or detects a local failure.

## 9. The Boundary Between Byte Stream and Datagram

This is the most important API difference between TCP and UDP.

### TCP: Byte Stream Without Preserved Message Boundaries

TCP provides a continuous byte stream. One send() call at the sender does not necessarily correspond to one recv() call at the receiver.

For example, the sender executes:

~~~c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
~~~

The receiver might read:

- One receive of 10 bytes: HELLOWORLD.
- Two receives of 5 bytes each.
- One receive of 3 bytes followed by 7 bytes.
- Multiple receives of other sizes, depending on buffers and transmission timing.

The application must define its own **framing** to know where a message ends. Common approaches include:

- Length prefix: a header indicating the number of payload bytes.
- Delimiter: a separator character, with escaping rules if the delimiter appears inside data.
- Fixed size: every message has the same known length.
- Application-layer framing such as HTTP/2 frames or a custom binary protocol.

### UDP: Preserves Datagram Boundaries

With UDP, each send of a datagram corresponds to one receive unit at the other side if the datagram arrives and the buffer is large enough. Two separate sends are not automatically coalesced into one larger datagram.

~~~c
sendto(fd, message_a, len_a, 0, ...);
sendto(fd, message_b, len_b, 0, ...);
~~~

A receiver calling recvfrom() twice will receive each datagram separately if both arrive and are processed. Datagrams may be lost, duplicated, reordered, or truncated if the receive buffer is insufficient.

| Behavior | TCP SOCK_STREAM | UDP SOCK_DGRAM |
|---|---|---|
| API unit | Byte stream | Datagram |
| Send call boundaries | Not preserved | Preserved for each fully received datagram |
| Ordering | TCP orders bytes by sequence space | Ordering not guaranteed |
| Delivery | ACK/retransmission in TCP | No built-in delivery guarantee |
| Short reads | recv() can return fewer bytes than requested | One receive handles one datagram; a small buffer can truncate data |
| 0-byte data | recv() == 0 signals orderly EOF | Empty datagram is valid |

## 10. send() Does Not Mean Data Has Reached the Destination Application

When an application calls send() on TCP, the kernel usually copies or references the data into the send buffer, after which TCP schedules transmission. If send() returns a positive byte count, that generally only confirms that the local kernel has accepted that many bytes.

The following steps must still happen:

1. TCP segments the byte stream appropriately.
2. IP encapsulates the segment and selects a route.
3. The driver/NIC transmits the packet.
4. The peer receives the packet, validates it, and places data into the receive buffer.
5. TCP on the peer sends an ACK.
6. The peer application calls recv() and processes the bytes.

A TCP ACK confirms that the bytes were accepted by the receiving TCP stack according to TCP rules; it does not prove that the peer application has read or committed the data. If business-level confirmation is required, the application protocol must provide its own response or acknowledgment.

With UDP, a successful sendto() likewise does not prove that the datagram reached the destination host, was received by the destination socket, or was processed by the application. UDP has no transport-layer ACK.

## 11. Partial Send and Partial Receive on TCP

Applications should not assume a single send() call will send the entire buffer. send() can return fewer bytes than requested, especially with non-blocking sockets or when space in the send buffer is limited.

Blocking socket handling pattern:

~~~c
size_t sent = 0;
while (sent < length) {
    ssize_t n = send(fd, data + sent, length - sent, 0);
    if (n > 0) {
        sent += (size_t)n;
        continue;
    }
    if (n == -1 && errno == EINTR)
        continue;
    /* Handle EAGAIN, other errors, or closed connection per policy. */
    break;
}
~~~

Similarly, recv() can return fewer bytes than requested. It returns currently available data rather than waiting until the application buffer is full. To read a complete header or frame, the application must maintain parser state across multiple receive calls.

With non-blocking sockets, EAGAIN or EWOULDBLOCK typically means the operation cannot proceed right now without waiting. EINTR means the syscall was interrupted by a signal and can be retried if the operation remains valid.

Do not use a busy-wait loop when encountering EAGAIN; wait for readiness using poll()/epoll() or an appropriate event mechanism.

## 12. Send and Receive Buffers Live in the Kernel

Each socket typically has kernel-managed send and receive buffers:

- **Send buffer:** holds data the application has sent that has not yet been fully processed by the stack/device; for TCP, this also relates to data kept for retransmission until ACKed.
- **Receive buffer:** holds data that has arrived and been accepted by the protocol stack, waiting for the application to read.

When the receive buffer is full:

- TCP can advertise a small receive window or zero window to throttle the sender.
- UDP may drop new incoming datagrams if the socket receive queue has no room, depending on the kernel and conditions.

Applications can inspect or adjust certain buffer sizes via SO_SNDBUF and SO_RCVBUF. The operating system may enforce limits, perform auto-tuning, or account for overhead; the configured value does not necessarily equal the actual payload capacity that can be held.

~~~c
int buffer_size = 256 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &buffer_size, sizeof(buffer_size));
setsockopt(fd, SOL_SOCKET, SO_SNDBUF,
           &buffer_size, sizeof(buffer_size));
~~~

Increasing buffers can absorb bursts, but it also consumes memory and can increase latency if data queues for long periods. Measure throughput, RTT, drops, and concurrent socket counts before tuning.

## 13. Blocking and Non-Blocking Sockets

Sockets are typically blocking by default. A call such as accept(), connect(), recv(), or send() may wait when conditions are not yet ready, depending on state and operation type.

A **non-blocking socket** allows syscalls to return early instead of waiting. On POSIX, O_NONBLOCK can be enabled with fcntl():

~~~c
int flags = fcntl(fd, F_GETFL, 0);
if (flags != -1)
    fcntl(fd, F_SETFL, flags | O_NONBLOCK);
~~~

Common outcomes:

| Operation | Blocking | Non-blocking |
|---|---|---|
| accept() with no client | Waits for incoming connection | Returns EAGAIN/EWOULDBLOCK |
| recv() with no data yet | Waits for data, EOF, or error | Returns EAGAIN/EWOULDBLOCK |
| send() when buffer is full | May wait for buffer space | May send partially or return EAGAIN |
| TCP connect() | Waits for handshake or error | Typically returns EINPROGRESS while connecting |

Non-blocking does not automatically make a program faster. It shifts the responsibility of managing wait states onto the application. An event loop must track readiness, handle partial I/O, and resume when the socket becomes ready.

## 14. select(), poll(), and epoll() Monitor Readiness

A server application can serve many sockets by waiting for I/O events instead of dedicating a blocking thread to each socket.

- select() monitors sets of descriptors for readability, writability, or exceptions; it has FD limits and requires rebuilding the sets after each call.
- poll() uses an array of pollfd structures, avoiding the fixed bitmap limit of traditional select() usage, though it still scans the supplied descriptors on every call.
- epoll on Linux manages an interest set of FDs and delivers ready events; it suits large numbers of connections.

Readiness is not synonymous with a complete message:

- A readable socket might have only a few bytes, not enough for an application frame.
- A writable socket only means at least some data can be written without blocking; it does not guarantee send() will accept the entire buffer.
- A socket may report readable because the peer closed its sending side; recv() returns 0 on TCP.
- A socket may report an error; the application needs to read SO_ERROR or handle the I/O error.

With edge-triggered epoll, the application typically must read/write until EAGAIN is returned; otherwise, it may miss the opportunity to continue processing until a new event edge occurs. With level-triggered, events continue to be reported as long as the readiness condition remains true.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["epoll_wait()"]
    B --> C{"Socket event"}
    C -->|Readable| D["recv() until EAGAIN"]
    C -->|Writable| E["send() remaining pending data"]
    C -->|Error / HUP| F["Read SO_ERROR, handle close/error"]
    D --> A
    E --> A
    F --> A
~~~

## 15. Closing Sockets: shutdown() and close()

close(fd) releases a process's descriptor. For TCP, when the last reference to the socket is closed, the kernel generally performs the TCP closing procedure according to state and pending data. If there is unacknowledged sent data, exact behavior also depends on linger options and the operating system.

shutdown() allows closing one or both directions of communication while keeping the descriptor:

- shutdown(fd, SHUT_RD): stop receiving further data from the socket.
- shutdown(fd, SHUT_WR): close the sending direction; with TCP, the kernel sends FIN after queued data according to protocol rules.
- shutdown(fd, SHUT_RDWR): disable both sending and receiving directions.

Half-close is useful when a client finishes sending a request and wants to signal EOF to the server while still waiting for a response. The server can read up to EOF, process it, and return the result on the reverse direction.

With UDP, shutdown() and close() do not perform a TCP-like FIN handshake. Closing a UDP socket releases local socket resources; there is no transport-layer UDP connection teardown procedure.

On Unix, dup(), fork(), or passing FDs between processes can create multiple references to the same socket object. Closing one FD does not necessarily close the socket immediately if other descriptors still reference it. This can cause connection leaks if the application does not manage descriptor lifecycles explicitly.

## 16. TCP and UDP Sockets Report Errors Differently

Socket errors can occur synchronously during a syscall or asynchronously after a network event:

- ECONNREFUSED: commonly seen when TCP connect targets a port with no listener; on UDP, this may be an ICMP Port Unreachable mapped onto the socket.
- ETIMEDOUT: a connection or data transfer operation timed out according to OS rules.
- ECONNRESET: the peer or an intermediate device reset the TCP connection.
- EPIPE: the application wrote to a stream whose reading side was closed; on some systems this may raise SIGPIPE.
- EAGAIN/EWOULDBLOCK: a non-blocking socket cannot currently perform I/O.
- EINTR: a syscall was interrupted by a signal.
- EMSGSIZE: a datagram or message exceeded the allowed limit in certain cases.

For TCP, RST, FIN, and timeout have distinct meanings. FIN indicates an orderly one-way close; RST aborts the connection; timeout indicates a required response did not arrive within the limit. For UDP, ICMP errors can arrive late and not every ICMP message is delivered up to the application.

The application must check errno immediately after a failed syscall because its value may be overwritten by subsequent calls. When a socket reports error readiness, getsockopt(SO_ERROR) can provide the pending error; on some platforms, reading SO_ERROR also clears that error state.

## 17. getaddrinfo() Helps Applications Avoid Depending on IPv4

Applications should not assume every server has only IPv4. getaddrinfo() resolves hostnames and returns a list of addresses matching hints for address family, socket type, and protocol.

~~~c
struct addrinfo hints = {0};
struct addrinfo *results = NULL;

hints.ai_family = AF_UNSPEC;       /* IPv4 or IPv6 */
hints.ai_socktype = SOCK_STREAM;   /* TCP */
hints.ai_protocol = IPPROTO_TCP;

int rc = getaddrinfo("example.com", "443", &hints, &results);
if (rc != 0) {
    fprintf(stderr, "getaddrinfo: %s\n", gai_strerror(rc));
} else {
    for (struct addrinfo *it = results; it != NULL; it = it->ai_next) {
        int fd = socket(it->ai_family, it->ai_socktype, it->ai_protocol);
        if (fd == -1)
            continue;
        if (connect(fd, it->ai_addr, it->ai_addrlen) == 0) {
            /* Connected; keep fd and exit loop. */
            break;
        }
        close(fd);
    }
    freeaddrinfo(results);
}
~~~

This is an abbreviated example; production code must manage the successful descriptor, timeouts, trying remaining addresses, signal handling, and ensure freeaddrinfo() is called on all appropriate branches. For systems needing fast fallback between IPv4/IPv6, a Happy Eyeballs strategy can be applied at the connection layer.

## 18. How Does a Data Stream Flow Through a Socket?

When an application sends TCP data:

1. The application calls send() with bytes in user space.
2. The kernel validates the socket and send permissions, then accepts the data into the send buffer if space is available.
3. TCP applies flow control, congestion control, sequence numbers, and retransmission state.
4. IP builds the packet and selects the route/next hop.
5. The packet passes through the network stack, qdisc, driver, and NIC.
6. The peer receives the packet; the NIC/driver passes the data up to the kernel.
7. IP and TCP validate the packet, handle ordering, ACK, and place valid bytes into the receive buffer.
8. The peer application is woken up or observes the socket as readable, then calls recv().

UDP traverses a similar path at the IP and device layers, but without TCP connection state, cumulative ACKs, or retransmissions at the UDP layer. The kernel adds a UDP header to each datagram and preserves datagram boundaries in the receive queue.

~~~mermaid
flowchart TD
    A["Application calls send/sendto"] --> B["Socket API / kernel"]
    B --> C{"Socket type"}
    C -->|TCP stream| D["Send buffer + TCP state<br/>sequence, ACK, congestion control"]
    C -->|UDP datagram| E["Create UDP datagram<br/>no built-in ACK/retransmission"]
    D --> F["IP routing and packet output"]
    E --> F
    F --> G["Driver / NIC / network"]
    G --> H["Kernel on receiving host"]
    H --> I{"TCP or UDP"}
    I -->|TCP| J["Order bytes, validate, and receive buffer"]
    I -->|UDP| K["Validate datagram and receive queue"]
    J --> L["Application recv()"]
    K --> M["Application recvfrom()/recvmsg()"]
~~~

This path is a logical model; the kernel may use zero-copy, segmentation offload, receive coalescing, DMA, and other optimizations. These optimizations change how data moves inside the machine but do not change the API contract seen by the application.

## 19. TCP Framing: Applications Must Define Message Boundaries Themselves

A common mistake is assuming each send() corresponds to one recv(). TCP does not guarantee this because it transmits a byte stream. If an application protocol sends variable-length messages, the receiver needs a parser.

A simple length-prefixed format:

~~~text
+----------------------+----------------------+
| Length (4 bytes)     | Payload (Length bytes)|
+----------------------+----------------------+
~~~

The receiver performs:

1. Read all 4 header bytes, possibly across multiple recv() calls.
2. Convert length from network byte order.
3. Verify length does not exceed the allowed limit.
4. Read the full payload byte count, continuing across multiple recv() calls if needed.
5. Pass the complete frame to application logic.

When writing, the sender also needs to send the entire header and payload using a partial-send loop or a non-blocking output queue. The parser must handle multiple frames arriving in a single recv() as well as one frame split across multiple recv() calls.

## 20. Data Size and UDP Limits

A UDP datagram has its own boundary, but that does not mean an application should send arbitrarily large payloads. Datagram size is constrained by IP length limits, UDP length limits, and path MTU. IP fragmentation can make a datagram depend on multiple fragments; losing a single fragment makes the entire datagram impossible to reassemble.

For IPv4, the maximum UDP length according to the Length field is 65,535 bytes including the UDP header, though IP packet limits and practical MTUs are usually lower. For IPv6, UDP Length and jumbogram limits follow separate rules; general applications should avoid relying on extremely large datagrams.

If a datagram is too large for socket or path limits, the application may encounter EMSGSIZE or ICMP Packet Too Big/Fragmentation Needed depending on platform and configuration. Design payloads to fit PMTU, consider splitting messages at the application layer, and add sequence numbers/reassembly if reassembly is truly required.

## 21. API Lifecycle Summary

| Role | TCP server | TCP client | UDP endpoint |
|---|---|---|---|
| Create | socket(SOCK_STREAM) | socket(SOCK_STREAM) | socket(SOCK_DGRAM) |
| Bind local address | bind() | Optional; kernel may auto-select | Usually bind() if receiving on a fixed port |
| Start communication | listen() then accept() | connect() | No listen/accept; sendto() or UDP connect() |
| Send | send()/write() | send()/write() | sendto()/send() |
| Receive | recv()/read() | recv()/read() | recvfrom()/recvmsg() |
| Close | shutdown()/close() | shutdown()/close() | close(); no FIN handshake |

## 22. Common Misconceptions

- **A socket is a TCP connection:** false. Listening sockets, accepted sockets, and UDP sockets have distinct roles.
- **socket() already sent a SYN:** false. The TCP handshake typically begins when calling connect() or when the server receives an incoming SYN.
- **connect() on UDP performs a handshake:** false. It only attaches a default peer in the local API.
- **One send() always corresponds to one recv():** false for TCP because TCP is a byte stream.
- **TCP recv() waits until the buffer is full:** false. It can return fewer available bytes than requested.
- **recvfrom() returning 0 means the UDP peer closed:** false. Empty UDP datagrams are valid; only TCP recv() returning 0 indicates orderly EOF.
- **accept() returns the listening socket:** false. It returns a new socket for one connection; the listening socket continues waiting for other clients.
- **A successful send() means the destination application processed it:** false. It usually only means the local kernel accepted the data.
- **A readable socket means a complete message is present:** false. There might be only part of a header or payload.
- **Increasing socket buffers always makes the network faster:** false. Large buffers consume memory and can increase queueing delay.
- **Closing one FD always closes the socket immediately:** not necessarily if other descriptors still reference the same socket object.

## 23. Key Takeaways

- A socket is an endpoint managed by the kernel; applications interact with it via FDs/handles and the Socket API.
- socket() selects domain, type, and protocol; it usually does not establish a network connection yet.
- bind() attaches a local address; TCP servers use listen()/accept(), while TCP clients use connect().
- accept() returns a new socket for each TCP connection; the listening socket continues accepting connections.
- UDP has no listen()/accept(); applications receive datagrams with recvfrom()/recvmsg() and send with sendto().
- UDP connect() only attaches a default peer and sends no handshake.
- TCP is a byte stream, so applications must implement framing and handle partial sends/receives.
- UDP preserves datagram boundaries; empty datagrams are valid and an undersized receive buffer can lose remaining data.
- Send buffers, receive buffers, and protocol state reside in the kernel; a successful send() does not confirm processing by the peer application.
- Blocking/non-blocking modes and select()/poll()/epoll() govern how applications wait for I/O; readiness is not synonymous with a complete message.
- shutdown() can half-close TCP; close() releases the descriptor and does not trigger a FIN handshake for UDP.
- When troubleshooting, combine syscall results, errno, SO_ERROR, socket state, packet captures, and application logs to distinguish API, kernel, network, and protocol issues.

When choosing or troubleshooting the Socket API, start from the socket type and data contract the application requires: TCP provides an ordered byte stream so the application must define framing; UDP preserves individual datagrams so the application must handle loss, duplication, reordering, and deadlines itself. Understanding the boundary between user space and kernel helps pinpoint where data resides, which syscalls may block, and what a successful return value actually confirms.
