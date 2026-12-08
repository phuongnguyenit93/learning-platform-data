# Local Sockets and Interprocess Communication on the Same Machine

A single computer can run many processes that need to coordinate with one another. For example, a graphical interface sends requests to a background service, a web server communicates with a database process, or a command-line tool controls a daemon running in the background. These processes may reside on the same machine yet have separate address spaces, so they require an interprocess communication (*IPC*) mechanism.

A **local socket** is a communication endpoint that enables processes on the same machine to exchange data using the socket model. On Unix systems, a **Unix domain socket** typically uses the `AF_UNIX` address family (also known as `AF_LOCAL`). Another option is using IP sockets over the loopback interface, such as `127.0.0.1` or `::1`. Both enable communication on the same machine, but they differ in addressing, semantics, and access control mechanisms.

This lesson explains how local sockets work, the client–server lifecycle, socket types, message framing, access permissions, and when to choose Unix domain sockets versus loopback TCP.

## 1. What Is a Socket?

A **socket** is a communication endpoint provided by the operating system. Programs use sockets to send and receive data without manually managing all device-level or low-level protocol transport details.

A socket is typically created with three main choices:

- **Address family:** the type of address space, such as `AF_UNIX` for Unix domain sockets or `AF_INET`/`AF_INET6` for IPv4/IPv6.
- **Socket type:** how the data stream is organized, such as `SOCK_STREAM` or `SOCK_DGRAM`.
- **Protocol:** a specific protocol if needed; in many cases, the operating system selects an appropriate default based on the address family and socket type.

Sockets can be used to communicate between two processes on the same machine or between machines over a network. When exchanging data only within the same machine, Unix domain sockets and IP loopback are two common approaches.

### How Does Socket IPC Differ from Shared Memory?

Sockets exchange data through the kernel's send/receive interface. A process writes data into a socket; the kernel manages queues and delivers the data to the receiving socket. With shared memory, processes map a common memory region and read/write directly in it, thus requiring separate synchronization mechanisms.

| Criterion | Local Socket | Shared Memory |
|---|---|---|
| Exchange method | Send and receive data via the kernel | Read/write the same memory region |
| Process boundary | Each process uses its own socket | Jointly maps the shared memory region |
| Synchronization | Can rely on message ordering and protocol | Typically requires mutexes, semaphores, or synchronization primitives |
| Data organization | Suited for message protocols or byte streams | Suited for shared data structures and high-volume transfers |
| Scope | Same machine or across a network depending on address family | Typically used for processes on the same machine |

Sockets often help maintain a clear separation of responsibilities between client and server. Shared memory can reduce copying overhead in some scenarios, but synchronization and memory-region lifecycle management are more complex.

## 2. Unix Domain Sockets (AF_UNIX)

A **Unix domain socket** is a socket that uses addresses belonging to the operating system's local namespace rather than IP addresses and TCP/UDP ports. On Linux and common Unix systems, an application creates a socket with `AF_UNIX` and binds it to an address, typically a path in the filesystem.

Example address:

    /run/my-service/control.sock

The client knows the socket path and connects to it. The kernel locates the listening socket at that address and establishes a communication channel according to the selected socket type.

### Characteristics of Unix Domain Sockets

- No IP address, TCP port, or IP routing configuration is required.
- Both endpoints reside on the same operating system kernel.
- Filesystem permissions can be used to restrict who may connect to a pathname socket.
- Supports communication types such as stream, datagram, and on some platforms sequenced-packet.
- On supported systems, peer process credentials or open file descriptors can be passed over the socket.

Unix domain sockets are commonly suited for local services such as daemons, container managers, system services, databases, or helper processes. For example, an administration tool can connect to a daemon's socket to send commands and receive results.

### Pathname Sockets and the Abstract Namespace on Linux

There are two common address forms on Linux:

- **Pathname socket:** the address is a filesystem path, for example `/run/app.sock`. When binding, the system creates a socket entry in the corresponding directory. Directory permissions and socket entry permissions can be used to control access.
- **Abstract namespace:** the address begins with a `NUL` byte in the `sockaddr_un` structure. This address does not correspond to a regular filesystem entry and is managed by the kernel in an abstract namespace.

The abstract namespace is a Linux feature, not a portable convention across all Unix systems. When cross-platform portability is needed, pathname sockets are generally easier to understand and more compatible, though permissions and path cleanup must be managed properly.

A pathname socket entry is not an ordinary data file. Deleting that entry while the server is still running can prevent new clients from finding the address, even though the socket remains open in the server process. Therefore, only delete an old socket path after confirming that the previous server is no longer running.

## 3. IP Sockets on Loopback

Another way for two processes on the same machine to communicate is using TCP or UDP over the **loopback** interface. Loopback is a logical network interface allowing a machine to send traffic to itself.

Common loopback addresses:

- IPv4: `127.0.0.1`, commonly used with the hostname `localhost`.
- IPv6: `::1`.

For example, a server listens on TCP at `127.0.0.1:9000`, and a client connects to that same address and port. Traffic is handled inside the machine's network stack without passing through a physical network card.

### How Loopback Differs from Unix Domain Sockets

| Criterion | Unix Domain Socket | TCP on Loopback |
|---|---|---|
| Address | Socket path or local namespace | IP address and port |
| Address family | `AF_UNIX` | `AF_INET` or `AF_INET6` |
| Protocol | Local socket semantics | TCP with connections and byte streams |
| Scope | Same kernel/operating system | Can be restricted to the machine via loopback addresses |
| Access control | Can rely on pathname permissions and platform-specific peer credentials | Typically relies on application authentication, firewalls, and bind configuration |
| Portability to another machine | Requires changing mechanisms or using another protocol | Can move to another network address with configuration changes |

Unix domain sockets typically involve fewer protocol layers for local communication and can provide OS-level peer identification. Loopback TCP has the advantage of using the same protocol and tooling as real network communication, making it convenient when a service must support both local and remote access.

Do not assume that merely binding a server to `localhost` makes all access secure. Other processes on the same machine can still connect to that port unless additional authentication or access controls are enforced.

## 4. Socket Types: Stream, Datagram, and Sequenced-Packet

Address family and socket type are two distinct choices. `AF_UNIX` can be combined with several socket types; `AF_INET` can also use stream or datagram.

### SOCK_STREAM

`SOCK_STREAM` provides a connection-oriented byte stream. With Unix domain sockets, this type is commonly used for continuous client–server communication; with `AF_INET`, TCP is the familiar example.

Characteristics:

- Both endpoints typically establish a connection before exchanging data.
- Data is received in the order sent within the connection.
- One `send` does not necessarily correspond to one `recv`.
- The application must define message boundaries itself.
- Provides connection-close detection and communication error handling according to platform semantics.

For instance, a client sends two short messages back-to-back. The server may receive both in a single `recv` or receive each message across multiple `recv` calls. Therefore, a program must never assume each `recv` returns exactly one message.

### SOCK_DGRAM

`SOCK_DGRAM` provides discrete datagrams. Each send creates a message unit; the receiver retrieves data one datagram at a time rather than as a continuous byte stream.

Characteristics:

- Does not require connection setup in the same way as stream sockets, though a datagram socket can call `connect` to set a default peer.
- Datagram boundaries are preserved.
- Message size is bounded by the system.
- The application must handle potential loss, duplication, or reordering if the platform does not provide stronger guarantees.

Unix domain datagrams on the same machine may have different reliability characteristics than UDP over a network; one should not generalize all packet-loss characteristics of Internet UDP to every local datagram implementation. Even so, the application must still handle send/receive errors and size limits.

### SOCK_SEQPACKET

`SOCK_SEQPACKET` provides ordered connections that preserve individual message packet boundaries. This type is available for Unix domain sockets on many systems and on some other socket families. It combines traits of streams and datagrams: connection-oriented, ordered, and boundary-preserving.

Support and implementation details depend on the operating system. If an application must be portable, verify whether the target platforms support this socket type.

## 5. Client–Server Lifecycle with a Unix Domain Stream Socket

A local service typically has a server process that creates a socket, binds an address, and waits for clients to connect. The client creates its own socket and calls `connect` to the server's address.

Server-side steps:

1. Create a socket with `AF_UNIX` and `SOCK_STREAM`.
2. Attach the socket to an address using `bind`.
3. Call `listen` to put the socket into the listening state.
4. Call `accept` to accept a client connection.
5. Use `send`/`recv` or equivalent APIs to exchange data.
6. Close the connected socket when finished; the listening socket can continue accepting other clients.

Client-side steps:

1. Create a socket with a compatible address family and type.
2. Call `connect` to the server's address.
3. Send requests according to the application protocol.
4. Read responses and process results.
5. Close the socket when the connection is no longer needed.

    Client                         Kernel                         Server
      |                              |                               |
      |                              |<--------- socket/bind --------|
      |                              |<--------- listen -------------|
      |---------- socket ----------->|                               |
      |---------- connect ---------->|----- notify connection ------>|
      |                              |<----------- accept -----------|
      |----------- send ------------>|----------- data ------------->|
      |<---------- recv -------------|<--------- response -----------|
      |----------- close ----------->|---------- close -------------|

The server can handle clients sequentially or spawn a separate thread/process per connection, use a thread pool, or use an asynchronous I/O model. How concurrency is organized is an application decision; sockets do not mandate one thread per connection.

## 6. Python Example: Server and Client over a Unix Domain Socket

Python provides the `socket` module. On platforms supporting Unix domain sockets, the constants `AF_UNIX` and `SOCK_STREAM` allow creating a local server.

### Server

    import os
    import socket

    SOCKET_PATH = "/tmp/demo-service.sock"

    # If the path already exists, confirm no active server is using
    # it before deleting the old socket entry.
    try:
        os.unlink(SOCKET_PATH)
    except FileNotFoundError:
        pass

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(SOCKET_PATH)
        os.chmod(SOCKET_PATH, 0o660)
        server.listen()
        print("Listening on", SOCKET_PATH)

        while True:
            connection, _ = server.accept()
            with connection:
                data = bytearray()
                while not data.endswith(b"\n"):
                    chunk = connection.recv(1024)
                    if not chunk:
                        break
                    data.extend(chunk)

                if data:
                    connection.sendall(b"received: " + bytes(data))

The server removes the old socket entry before calling `bind`. This is only appropriate for a standalone example when the operator is certain no running server is using that path. In a real service, PID management, directory permissions, and socket lifecycles must be managed to avoid accidentally removing the address of a running server.

### Client

    import socket

    SOCKET_PATH = "/tmp/demo-service.sock"

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.connect(SOCKET_PATH)
        client.sendall(b"hello from client\n")

        response = bytearray()
        while not response.endswith(b"\n"):
            chunk = client.recv(1024)
            if not chunk:
                break
            response.extend(chunk)

        print(response.decode("utf-8"))

In this example, a newline character is used as the message terminator. Both server and client read until encountering the terminator, so they do not rely on a single `recv` returning the whole message. This is a very simple line-based protocol; real applications must specify how to handle oversized messages, malformed data, and mid-stream client disconnections.

When shutting down the server, close the socket and remove the pathname socket entry if the application owns it. `try/finally` or signal handlers can be used to perform controlled cleanup.

## 7. Message Framing

With `SOCK_STREAM`, a socket provides only a byte stream. If the client calls `send` twice, the server will not necessarily observe two corresponding `recv` calls. Data can be coalesced or split depending on buffering and scheduling timing.

Therefore, the application protocol must define message boundaries. Several common approaches:

### Delimiters

Each message ends with a delimiter, such as a newline character:

    HELLO\n
    STATUS\n
    QUIT\n

The advantage is readability and ease of implementation. The limitation is that data must not contain the delimiter in an ambiguous way; if it can, escaping or encoding is required.

### Length Prefixes

Each message starts with a fixed-length size field, followed by that exact number of payload bytes:

    [4-byte length][payload of corresponding length]

For example, the first four bytes can represent the payload length in network byte order. The receiver reads the full length field, validates bounds, and then reads the declared number of bytes. This approach suits binary payloads and allows the content to contain arbitrary bytes.

### Fixed Size

Every message has the exact same byte length. This is simple when data has a fixed structure, but can waste bandwidth and lacks flexibility when data sizes vary.

With `SOCK_DGRAM` or `SOCK_SEQPACKET`, message boundaries are preserved per datagram or packet. Nevertheless, the application still needs to specify the payload format, validate sizes, and handle cases where a message exceeds the receive buffer.

## 8. Access Control and Peer Identification

Local sockets are often used for communication between processes at different trust levels. Consequently, determining who is allowed to connect is an important part of the design.

### Pathname Socket Permissions

With a pathname Unix domain socket, the socket entry lives in the filesystem. Permissions on the containing directory and on the socket entry itself can restrict which users or groups may access it. For example, a server can place its socket in `/run/my-service` and allow only the `service-client` group to connect.

Directory permissions matter too: to access a path, a process generally needs search/traverse permission on parent directories. Setting the socket's mode while ignoring directory permissions may not produce the intended result.

Permission checks and mode semantics can differ across operating systems. Pathname permissions should not be treated as sufficient authentication for every scenario; sensitive services may need to verify peer identity and business permissions at the application layer.

### Peer Credentials

Some systems allow a server to retrieve identity information about the connecting process:

- On Linux, `SO_PEERCRED` can provide the peer's PID, UID, and GID on a Unix domain socket.
- Some BSD/macOS systems provide APIs such as `getpeereid` to obtain the peer's UID/GID.
- These mechanisms are not identical across all platforms; portable applications must check platform support.

Peer credentials help the server decide whether to accept requests from that user or process. Even so, UID/GID is only one part of the security model; the server must still authorize each operation.

### Passing File Descriptors

On Unix domain sockets, some systems support passing file descriptors via ancillary control messages, such as `SCM_RIGHTS` on Linux/Unix. This allows process A to open a file or socket and transfer an open reference to process B without sending a pathname for B to open itself.

This technique is useful for broker designs, privileged processes, and least-privilege workers. For example, a manager process can open a file after checking permissions, then pass the open descriptor to a worker. The worker operates on the descriptor without needing to resolve the path or hold permissions on the entire directory.

A passed file descriptor is a reference to an open kernel object; it is not a copy of the file's contents. The recipient must still apply appropriate usage policies and close the descriptor when finished.

## 9. Socket Lifecycle, Errors, and Cleanup

A local socket has a lifecycle tied to processes and kernel resources, yet a pathname socket can remain on the filesystem after an abnormal server termination. It is therefore necessary to distinguish:

- **Open socket:** the socket object held by a process via a file descriptor.
- **Pathname address:** the filesystem entry that clients use to locate the server.
- **Established connection:** the two socket endpoints holding separate communication state.

Common errors:

| Error | Possible Cause | How to Check |
|---|---|---|
| Address already in use | Another server is bound or a stale socket entry remains | Identify the process owning the socket; clean up stale entry only when certain it is safe |
| No such file or directory | Server has not created the socket, wrong path, or parent directory does not exist | Check startup ordering and paths |
| Permission denied | User lacks permission on the directory or socket | Check owner, group, and mode |
| Connection refused | No server is listening at the address or the server has stopped | Check process and socket status |
| Broken pipe / reset | Peer closed the connection or connection failed during send/receive | Handle errors and connection lifecycle |
| Message truncated | Receive buffer is smaller than the datagram or packet | Design size limits and truncation detection |

Socket paths should reside in a service-dedicated directory with appropriate permissions and be created after that directory exists. Avoid placing sensitive sockets in shared world-writable directories, where other users might replace or tamper with the path entry.

Servers must handle client disconnections, invalid data, timeouts, and connection limits. If a server processes clients sequentially, one slow client can stall all others. For multiple clients, a thread pool, worker processes, or asynchronous I/O can be used, while bounding resources and protecting shared data.

## 10. Choosing Unix Domain Sockets vs. Loopback TCP

Use the following criteria:

| Requirement | Usually Suitable Choice |
|---|---|
| Communicating only between processes on the same machine on a Unix-like OS | Unix domain socket |
| Using pathname addresses and filesystem permissions to restrict connections | Pathname Unix domain socket |
| Passing file descriptors or reading OS-level peer credentials | Unix domain socket on supported platforms |
| Using the same TCP protocol for local and remote access | TCP on loopback, then configuring network addresses when needed |
| Compatibility with existing network tools and libraries | Loopback TCP is often convenient |
| Running on a platform without required Unix domain socket support | Loopback TCP or native IPC such as named pipes |

Unix domain sockets are usually the natural choice for local daemons on Linux and Unix. Loopback TCP is useful when a service needs the same protocol for local and remote clients or relies on familiar network tooling.

On Windows, besides loopback sockets, **Named Pipes** are a common local IPC mechanism. Modern Windows also supports Unix domain sockets in some environments, though capabilities and configuration details depend on the version. When developing cross-platform software, choose library abstractions or provide OS-specific IPC backends.

## 11. Loopback TCP Example for Comparison

With loopback TCP, the server binds to a loopback address and a port:

    import socket

    HOST = "127.0.0.1"
    PORT = 9000

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen()
        connection, address = server.accept()
        with connection:
            data = connection.recv(1024)
            connection.sendall(b"received: " + data)

The client connects to the same address:

    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.connect(("127.0.0.1", 9000))
        client.sendall(b"hello")
        print(client.recv(1024))

This example is intentionally brief to highlight the difference in address creation: `AF_INET` and an address/port pair instead of `AF_UNIX` and a pathname. It is not a complete production protocol; a real application still needs framing, data validation, timeouts, and handling the fact that `recv` can return fewer bytes than expected.

## 12. Common Misconceptions

- **A Unix domain socket is not TCP over localhost.** Both use the socket API, but they have different address families, naming schemes, and capabilities.
- **One `send` does not equal one `recv` with `SOCK_STREAM`.** The application must define framing.
- **A pathname socket is not a regular data file.** It is a socket identifier entry in the filesystem.
- **Deleting a pathname does not necessarily close the server socket.** The process may still hold the open descriptor, though new clients cannot locate the address via the deleted path.
- **Loopback does not mean only one process can access it.** Other processes on the machine can connect to the listening port.
- **A heartbeat or successful connection does not replace business authentication.** The server still must verify identity and authorization for each operation.
- **Local sockets do not automatically encrypt data.** If the threat model requires content confidentiality, appropriate application-layer or OS-layer mechanisms are needed.

## 13. Self-Check

1. How does a socket provide a communication endpoint for a process?
2. How does a Unix domain socket differ from loopback TCP in address family and naming?
3. Why does `SOCK_STREAM` require a message framing mechanism?
4. How do `SOCK_DGRAM` and `SOCK_SEQPACKET` preserve message boundaries differently from `SOCK_STREAM`?
5. In the server lifecycle, what are the roles of `bind`, `listen`, and `accept`?
6. How do directory permissions and pathname socket permissions affect connection capability?
7. How can `SO_PEERCRED` or `getpeereid` help a server enforce access control?
8. Why can accidentally deleting a pathname socket while the server is running cause errors?
9. When should you choose a Unix domain socket, loopback TCP, or a named pipe?

By answering these questions, learners can explain how processes on the same machine exchange data via sockets, select the right address family and socket type, design framing for byte streams, enforce access control, and manage connection lifecycles safely.
