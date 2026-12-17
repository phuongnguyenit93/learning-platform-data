# Listening Sockets vs. Connected Sockets After accept

In a TCP server, the **listening socket** and the **connected socket** have different responsibilities. A listening socket represents an endpoint waiting for connections to an address/port; it receives new connection requests via the TCP stack's queue. When the application calls `accept()`, the operating system returns a new socket representing a specific TCP connection with one peer. The listening socket continues to exist to accept subsequent connections.

This is the core of the TCP server model: one listener can serve many clients concurrently, with each client handled via its own connected socket. `accept()` does not create a new TCP connection by sending a handshake itself; the TCP stack has already processed the handshake and placed the completed connection into a queue waiting for the application to retrieve it. `accept()` dequeues one connection and returns the corresponding socket to the program.

## 1. Two Socket Types with Distinct Roles

### Listening Socket

A listening socket is a TCP socket placed into connection-waiting mode by the application via `listen()`. It is bound to the local address and port the server intends to serve, such as `0.0.0.0:8080` or `127.0.0.1:8080`.

A listener:

- Has TCP state `LISTEN`.
- Receives connection requests arriving at the bound address/port.
- Does not represent a specific client.
- Is not used to exchange application payload with individual clients via `send()`/`recv()`.
- Continues existing after each `accept()` call to receive additional connections.

### Connected Socket After accept

A connected socket is a socket bound to a specific TCP connection. When `accept()` succeeds, the application receives a new socket along with the peer's address information. This socket has:

- The server's local IP address and port.
- The client's remote IP address and port.
- Its own connection state, typically `ESTABLISHED` immediately upon being returned from a successful `accept()`.
- Its own send/receive buffers, sequence numbers, ACK state, timers, and TCP state for that connection.

The connected socket is used to read and write the corresponding client's byte stream. When the connection closes, that socket is closed; the listener can continue receiving other clients.

| Characteristic | Listening socket | Connected socket |
|---|---|---|
| Purpose | Wait for new connections | Exchange data with one peer |
| Typical TCP state | `LISTEN` | `ESTABLISHED`, then can transition through closing states |
| Created by | `socket()` followed by `bind()` and `listen()` | TCP stack creates connection state; application gets handle via `accept()` |
| Addressing | Local IP/port; not yet attached to a specific peer | Local IP/port and remote IP/port |
| Payload read/write | Not used as a data socket for individual clients | Uses `recv()`/`send()` or equivalent APIs |
| Lifecycle | Exists for the duration the server accepts connections | Exists for the lifetime of a specific connection |

## 2. Lifecycle of a TCP Server

A typical TCP server performs the following steps:

1. Call `socket()` to create a TCP endpoint.
2. Call `bind()` to associate the socket with a local address and port.
3. Call `listen()` to transition the socket into connection-waiting state.
4. Call `accept()` to retrieve a connection that has completed the handshake.
5. Use the returned socket to read/write data with the client.
6. Close the connected socket when the session ends; return to `accept()` to receive the next client.

```mermaid
flowchart TD
    A[socket] --> B[bind local address and port]
    B --> C[listen: listener in LISTEN state]
    C --> D[accept waits for completed connection]
    D --> E[Return new connected socket]
    E --> F[Read/write data with client]
    F --> G[Close connected socket]
    G --> D
    C --> H[Close listening socket when server stops]
```

A listening socket does not turn into a connected socket when `accept()` runs. Instead, the kernel provides a separate connected socket and keeps the listener in the `LISTEN` state. This is why a server can accept multiple connections sequentially or concurrently.

## 3. The TCP Handshake Happens Before accept Returns

A client calls `connect()` to request establishing a TCP connection. The TCP stacks on both ends exchange SYN, SYN-ACK, and ACK. Once the handshake completes, the connection can be placed into the listener's completed-connection queue. The server application calls `accept()` to retrieve a waiting connection.

```mermaid
sequenceDiagram
    participant C as Client process
    participant K as TCP stack / Server kernel
    participant A as Server application
    C->>K: connect() and send SYN
    K-->>C: SYN-ACK
    C->>K: ACK completes handshake
    Note over K: Connection placed in accept queue
    A->>K: accept(listener)
    K-->>A: connected socket + peer address
    Note over A: Use new socket to read/write client
```

In the normal flow, `accept()` is not a fourth step of the handshake. The TCP handshake is an exchange between the two TCP stacks; `accept()` is the API call for the application to retrieve a connection the kernel has already prepared. Therefore, a client can finish `connect()` before the server process calls `accept()`, provided the kernel still has room in the connection queue.

If the application does not call `accept()` fast enough, completed connections can wait in the queue. When the queue is full, new connections may be delayed, rejected, or affected in a manner depending on the operating system and TCP configuration.

## 4. One Local Port, Many Connected Sockets

One listener can receive multiple connections on the same local IP/port. TCP connections are distinguished by the 4-tuple:

`(local IP, local port, remote IP, remote port)`

Example:

| Socket | Local endpoint | Remote endpoint | Role |
|---|---|---|---|
| Listener | `192.0.2.10:8080` | No specific peer yet | Waiting for clients |
| Connection A | `192.0.2.10:8080` | `198.51.100.20:51001` | Communicating with client A |
| Connection B | `192.0.2.10:8080` | `198.51.100.21:51002` | Communicating with client B |
| Connection C | `192.0.2.10:8080` | `198.51.100.20:51003` | Another connection from the same client A host |

Connected sockets share the listener's local port while having distinct remote endpoints. Thus, the kernel can dispatch packets to the right connection based on the TCP tuple. Two connections from the same client IP can still differ via their remote port or another local/remote address.

A listener typically binds to a specific address or a wildcard address. `0.0.0.0` on IPv4 means listening on suitable local IPv4 addresses; `127.0.0.1` accepts only loopback connections. With IPv6, `::` is the IPv6 wildcard; whether it also accepts IPv4-mapped connections depends on socket and OS configuration.

## 5. POSIX C TCP Server Example

The following example illustrates the difference between `listen_fd` and `client_fd`. The code focuses on socket lifecycle; real applications need shutdown signal handling, timeouts, resource limits, framing protocols, and more thorough error handling.

```c
#include <arpa/inet.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(void) {
    int listen_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (listen_fd < 0) {
        perror("socket");
        return 1;
    }

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(8080);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);

    if (bind(listen_fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
        perror("bind");
        close(listen_fd);
        return 1;
    }

    if (listen(listen_fd, 128) < 0) {
        perror("listen");
        close(listen_fd);
        return 1;
    }

    for (;;) {
        struct sockaddr_in peer = {0};
        socklen_t peer_len = sizeof(peer);
        int client_fd = accept(
            listen_fd, (struct sockaddr *)&peer, &peer_len
        );

        if (client_fd < 0) {
            if (errno == EINTR) {
                continue;
            }
            perror("accept");
            break;
        }

        char ip[INET_ADDRSTRLEN];
        inet_ntop(AF_INET, &peer.sin_addr, ip, sizeof(ip));
        printf("Accepted client %s:%u\n", ip, ntohs(peer.sin_port));

        char buffer[1024];
        ssize_t n = recv(client_fd, buffer, sizeof(buffer), 0);
        if (n > 0) {
            ssize_t sent = send(client_fd, buffer, (size_t)n, 0);
            if (sent < 0) {
                perror("send");
            }
        } else if (n == 0) {
            printf("Client closed its sending side\n");
        } else {
            perror("recv");
        }

        close(client_fd);
        /* listen_fd remains open to accept the next client. */
    }

    close(listen_fd);
    return 0;
}
```

In this example:

- `listen_fd` is created, bound, and placed in `LISTEN` state.
- `accept(listen_fd, ...)` returns a new `client_fd` for one peer.
- `recv()` and `send()` use `client_fd`, not `listen_fd`.
- `close(client_fd)` ends the current client's socket.
- `listen_fd` remains open so the loop can accept subsequent connections.

This example performs only a single `recv()`, so it is not a complete echo server for arbitrary-length messages. TCP is a byte stream; a single `recv()` may return fewer bytes than the application expects. Production applications need read/write loops and framing.

## 6. Python Example

Python clearly shows the two socket objects:

```python
import socket

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("0.0.0.0", 8080))
listener.listen(128)

while True:
    client, peer = listener.accept()
    print("accepted:", peer)
    try:
        data = client.recv(4096)
        if data:
            client.sendall(data)
    finally:
        client.close()
```

`listener` keeps listening after `client.close()` runs. On each successful `accept()`, `client` references a separate connected socket and `peer` holds the client address. `SO_REUSEADDR` is used in the server example to assist rebinding in certain restart scenarios; exact semantics depend on the OS and do not replace managing active sockets.

## 7. Accept Queue and Backlog

The `backlog` parameter of `listen()` specifies the queueing capacity for connections waiting for the application to call `accept()`. It is not the maximum number of clients a server can serve over its entire lifetime.

On Linux, distinguish between:

- **SYN queue:** tracks connections in an incomplete handshake state.
- **Accept queue:** holds connections that have completed the handshake but have not yet been retrieved by the application via `accept()`.

The `backlog` value affects the completed-connection queue; the kernel may cap the value based on settings such as `somaxconn`. The SYN queue has its own limits and mechanisms. Details vary across Linux, BSD, Windows, and other operating systems; a single backlog number should not be treated as a universal connection limit across platforms.

If a server fails to call `accept()` quickly enough, the accept queue can fill up. Causes may include:

- The thread handling connections blocks on long-running work.
- The application handles one client sequentially and does not return to `accept()`.
- The server lacks CPU, memory, or file descriptors.
- A sudden spike in incoming connection traffic.
- Incoming connections being held long before the application retrieves them.

Increasing backlog can absorb short bursts, but it does not solve an application that processes connections too slowly. Measure accept rate, processing time, concurrent connections, and system resources.

## 8. Serving Multiple Concurrent Clients

A server typically keeps one listening socket and creates a connected socket for each client. Connected sockets can be handled in different ways:

### One Thread per Connection

After `accept()`, the server spawns a thread to handle `client_fd`. This approach is easy to understand and suits moderate connection counts, but creating many threads consumes stack, memory, and scheduling overhead.

### Process or Worker Pool

The server can pass connected sockets to another process/worker. A bounded pool helps control concurrency and avoids spawning unbounded processes under load.

### I/O Multiplexing

The server can use `select()`, `poll()`, `epoll` on Linux, or `kqueue` on BSD/macOS to monitor multiple connected sockets in one or a few threads. The listener can also be registered in the monitor; when the listener becomes readable, a connection is waiting to be `accept()`ed.

### Non-Blocking Accept

A non-blocking listener allows `accept()` to return immediately if no connection is waiting, typically with `EAGAIN` or `EWOULDBLOCK` on POSIX. The event loop calls `accept()` only when the listener reports readable and usually loops accept until the queue is drained. On Windows, error names and APIs differ.

Regardless of concurrency model, a connected socket still represents a single separate TCP connection. A single connected socket cannot be shared as a replacement for independent client connections.

## 9. Socket Lifecycle and Closing

The listener and connected sockets have separate lifecycles:

- Closing a connected socket ends or initiates closing for that connection; other connected sockets and the listener are not automatically closed with it.
- Closing the listener stops accepting new connections. Connected sockets already returned by `accept()` continue existing while the application holds their handles.
- When shutting down a server completely, applications usually close active connected sockets and then close the listener.

TCP closes directions independently. `shutdown(fd, SHUT_WR)` indicates the application will send no more data on the sending side while continuing to read the reverse side. `close()` releases the descriptor; full TCP teardown behavior still depends on state, pending data, linger configuration, and OS APIs.

Closing the listener is not synonymous with sending FIN to all accepted clients. For an orderly server shutdown, the application should stop accepting new connections, notify or finish active connections per policy, then close each connected socket, and finally close the listener.

## 10. Common Errors When Using accept

| Symptom | Possible cause | How to check |
|---|---|---|
| `bind()` reports address in use | Port is used by another socket, or prior socket state affects bind | Inspect listeners/connections on the port and reuse policy |
| `listen()` fails | Socket not properly bound, unsupported socket type, or resource error | Check API call order, socket type, and system error |
| `accept()` blocks indefinitely | No completed connection waiting | Check client SYN, firewall, server SYN-ACK, and event loop |
| `accept()` returns `EAGAIN` | Non-blocking listener with empty queue | Wait for readiness event and retry |
| `accept()` fails with `EMFILE` | Process out of file descriptors | Check descriptor limits and close leaked handles |
| Client connect timeout/refused | Missing listener, firewall drop/reject, queue, or server error | Correlate socket state and packet captures on both ends |
| Server sees SYN but app sees no client | Handshake incomplete, accept queue full, or app not calling accept | Check SYN/SYN-ACK/ACK, backlog, and accept rate |

Do not assume every `connect()` failure is caused by `accept()`. The handshake can fail before entering the accept queue; conversely, `connect()` can succeed even if the server application has not called `accept()` yet at that moment.

## 11. Observing Listeners and Connected Sockets in the OS

### Linux

`ss` helps distinguish listening sockets from established connections:

```bash
ss -ltnp
ss -tnp
```

- `ss -ltnp` displays TCP listeners, local address/port, and processes if permissions allow.
- `ss -tnp` displays non-listening TCP sockets, including established connections and closing states.

You can filter by port:

```bash
ss -ltnp 'sport = :8080'
ss -tnp 'sport = :8080'
```

### Windows

On Windows, you can use:

```powershell
Get-NetTCPConnection -State Listen
Get-NetTCPConnection -State Established
netstat -ano -p tcp
```

`Get-NetTCPConnection` shows local/remote endpoints and state; `netstat -ano` adds PID to correlate sockets with processes. Administrative privileges may be required to view full process details.

### Wireshark

Packet captures help inspect the handshake and data of each connection:

| Display filter | Purpose |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Initial SYN from client |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | SYN-ACK from server |
| `tcp.flags.ack == 1 && tcp.len > 0` | Segment containing ACK and TCP payload |
| `tcp.port == 8080` | Traffic with one endpoint using TCP port 8080 |
| `tcp.stream eq 0` | Limit to a single TCP stream |

Wireshark cannot directly display a listening socket from a packet capture alone. A listener is local kernel state; a capture only shows packets traversing the observation point. Combine `ss`/`netstat` with packet captures to determine whether a listener exists and whether the handshake completed.

## 12. Example Investigation: Server Not Receiving Clients

Suppose a client calls `connect()` to `192.0.2.10:8080`, yet the server application logs no incoming client.

1. On the server, run `ss -ltnp` to confirm the listener is bound to the right address and port.
2. On the client or a network hop near the client, check whether SYN is sent.
3. On the server, check whether SYN arrives at the interface.
4. If SYN arrives without SYN-ACK, check firewall, listener bind address, backlog/SYN handling, and kernel resources.
5. If SYN-ACK is sent without the final ACK, check the return path, NAT, firewall, or client.
6. If the handshake completes, inspect the accept queue and verify the process is calling `accept()`.
7. If `accept()` returns a connected socket but the application reads no data, check workers, event loop, buffers, and `recv()` errors.

Different root causes can produce identical symptoms. For example, a listener bound only to `127.0.0.1` will not accept connections from other hosts over the network; a listener bound to `0.0.0.0` can accept across multiple IPv4 interfaces. Therefore, verify the actual bind address rather than just checking that the port appears in configuration.

## 13. Misconceptions to Avoid

**"`accept()` turns the listening socket into a connected socket."** False. `accept()` returns a new socket for the specific connection; the listener remains in listening state.

**"A server can only accept one client on a port."** False. One listener can have many connected sockets sharing the same local port, distinguished by local/remote tuples.

**"The handshake only completes when the application calls `accept()`."** False. The TCP stack handles the handshake; `accept()` retrieves a completed connection from the queue for the application to use.

**"Closing the listener closes all accepted clients."** False. Connected sockets have their own lifecycles; the application must manage and close each one.

**"Backlog is the limit on total concurrent clients."** False. Backlog relates to the queue of connections awaiting accept; active served connections depend on resources and application design.

**"One connected socket can be used for all clients."** False. Each TCP connection has its own state and tuple; the server must retain a separate handle for each connection.

## 14. Design and Verification Workflow

When building or troubleshooting a TCP server:

1. Choose the bind address explicitly: loopback, a specific interface, or wildcard.
2. Create the listening socket, bind, and listen in the correct order.
3. Choose an appropriate backlog for connection bursts and accept rate; check kernel limits.
4. Call accept in a loop or event loop, handling errors and non-blocking behavior properly.
5. Manage each connected socket as an independent connection; do not confuse it with the listener.
6. Use a worker pool or I/O multiplexing to handle an appropriate number of clients.
7. Define framing, timeouts, buffer limits, and connection-closing policies.
8. When errors occur, combine socket state, application logs, and packet captures to isolate whether the fault lies in the handshake, accept queue, or data processing.

The listening socket is the reception point for new connections; the connected socket is the dedicated TCP channel for exchanging bytes with one peer. `bind()` and `listen()` prepare the listener, the TCP handshake creates the connection in the kernel, and `accept()` hands that connection's handle to the application. Keeping this separation clear enables a server to handle multiple clients on the same port, manage socket lifecycles accurately, and pinpoint failures at the exact stage.
