# One Listening Port Serving Multiple TCP Connections

A web server can listen on TCP port `8080` and simultaneously serve hundreds or thousands of clients. This does not mean all clients share a single TCP connection. The server keeps one socket in a listening state to accept connection requests, and the operating system creates a separate connected socket for each accepted client.

The key point is that TCP distinguishes each connection by the IP addresses and ports at both ends. Therefore, multiple connections can share the same server-side address and port, as long as the endpoint combination for each connection is different.

After this lesson, you will be able to:

- Distinguish a listening socket from an accepted connected socket.
- Explain why a single TCP port on a server can serve multiple clients simultaneously.
- Read the four-tuple of IP addresses/ports to identify a TCP connection.
- Describe the role of client-side ephemeral source ports and server-side bind addresses.
- Use `ss`, `netstat`, or PowerShell to inspect listening ports and active connections.

## 1. A Listening Port Is Not a Single Connection

When a server process provides a TCP service, it typically creates a socket, attaches it to an IP address and port with `bind`, and calls `listen`. This socket is called a **listening socket**. It waits for incoming connection requests.

When a client initiates a TCP connection and the handshake succeeds, the server calls `accept` to retrieve the pending connection. The `accept` call returns a new **connected socket** along with the client's address information. The listening socket continues to exist to accept other clients.

```mermaid
flowchart TD
    A[Server socket] --> B[bind IP address and port]
    B --> C[listen: socket in LISTEN state]
    C --> D[accept pending connection]
    D --> E[Connected socket for Client A]
    D --> F[Connected socket for Client B]
    D --> G[Connected socket for Client C]
    C -. continues accepting new requests .-> D
```

For example, a server listens at `192.0.2.10:8080`. After three clients connect, the operating system can show one `LISTEN` socket and three `ESTABLISHED` sockets sharing local port `8080`. Each `ESTABLISHED` socket represents a separate connection.

| Socket | Local Address and Port | Remote Peer | State |
|---|---|---|---|
| Listening socket | `192.0.2.10:8080` | No specific peer yet | `LISTEN` |
| Connection A | `192.0.2.10:8080` | `198.51.100.21:53001` | `ESTABLISHED` |
| Connection B | `192.0.2.10:8080` | `198.51.100.22:53001` | `ESTABLISHED` |
| Connection C | `192.0.2.10:8080` | `198.51.100.21:53002` | `ESTABLISHED` |

The addresses in the example belong to ranges reserved for documentation. The table shows that the same server-side address and port can appear in many active connections.

## 2. TCP Identifies Each Connection by a Four-Tuple

A TCP connection is identified by four components:

1. Source IP address.
2. Source port.
3. Destination IP address.
4. Destination port.

On the server, this can equivalently be expressed as the local IP/port combined with the remote peer's IP/port. This set of four values is commonly called a *four-tuple*.

For example, the two connections below both go to server `192.0.2.10:8080` yet remain two distinct connections:

```text
Connection A: 198.51.100.21:53001  ->  192.0.2.10:8080
Connection B: 198.51.100.22:53001  ->  192.0.2.10:8080
```

The source IP addresses differ, so the four-tuples differ. Even when the same client opens multiple connections to the same server, the client operating system usually assigns different ephemeral source ports:

```text
Connection A: 198.51.100.21:53001  ->  192.0.2.10:8080
Connection C: 198.51.100.21:53002  ->  192.0.2.10:8080
```

The destination address and port remain the same, while the source ports differ, allowing the operating system to distinguish the two connections. Ephemeral source ports are commonly called *ephemeral ports*. The specific port range is configured and managed by the operating system.

A four-tuple combination currently in use cannot simultaneously represent two different TCP connections on the same network stack. When any component of the four-tuple changes, it is a different connection. In networks with NAT, the NAT device can translate addresses or ports; hence, the four-tuple observed inside and outside NAT can differ.

## 3. Socket Lifecycle on the Server

Common socket calls in a TCP server each have a distinct role:

| Call | Role |
|---|---|
| `socket` | Creates a TCP socket (`SOCK_STREAM`) |
| `bind` | Attaches the socket to the local IP address and port to serve |
| `listen` | Marks the socket ready to accept connection requests |
| `accept` | Takes a handshake-completed connection from the queue and returns a new socket |
| `recv` / `send` | Receives and sends data on the connected socket |
| `close` | Closes the connected socket or listening socket when no longer used |

The sequence diagram below shows the listening socket being kept while each connection has its own lifecycle:

```mermaid
sequenceDiagram
    participant A as Server application
    participant K as TCP in OS
    participant C1 as Client A
    participant C2 as Client B
    A->>K: socket, bind, listen (port 8080)
    C1->>K: TCP handshake
    K-->>A: accept() returns socket A
    C2->>K: TCP handshake
    K-->>A: accept() returns socket B
    Note over A,K: LISTEN socket keeps waiting for next client
    A->>K: recv/send on socket A and socket B
    A->>K: close socket A
    A->>K: close socket B
```

A condensed Python example illustrates keeping the listening socket and spawning a separate handler thread for each connection:

```python
import socket
import threading


def handle_client(conn, address):
    try:
        with conn:
            print("Connected:", address)
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(data)  # Echo received data
    except OSError as error:
        print("Connection error:", address, error)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 8080))
    listener.listen()

    while True:
        conn, address = listener.accept()
        worker = threading.Thread(
            target=handle_client,
            args=(conn, address),
            daemon=True,
        )
        worker.start()
```

In this example, `listener` is the listening socket. Each time `accept()` returns, `conn` is a dedicated socket for the newly connected client. The loop continues calling `accept()` on `listener`, while worker threads read and write data on separate `conn` sockets. This is an illustrative example; a production server needs to limit thread/connection counts, set proper timeouts, and thoroughly handle errors, authentication, and resource cleanup.

## 4. Which Address Does the Server Bind To?

The `bind` call determines which local network address receives connections:

- Binding to a specific address, such as `192.0.2.10:8080`, typically accepts only connections arriving at that address.
- Binding to `0.0.0.0:8080` on IPv4 means listening on all matching local IPv4 addresses.
- With IPv6, the unspecified address `::` is typically used to listen on local IPv6 addresses. Whether that IPv6 socket also accepts IPv4 depends on the OS dual-stack configuration.

Binding to an address that does not exist on the machine usually causes `bind` to fail. Binding to loopback such as `127.0.0.1` serves only connections from the same machine via the loopback address; clients on other machines cannot reach it using this address.

A server can have multiple network interfaces and multiple IP addresses. If a service only binds to one specific address, connections to another address on the same machine may not reach the listening socket. When diagnosing, compare the address the client is calling with the address the server actually bound.

## 5. Connection Queue and Concurrent Serving Capacity

`listen` typically accepts a `backlog` parameter, used to configure the queue of connections waiting to be accepted by the application. This queue relates to connections transitioning into the application; it is not the limit on the total number of active TCP connections the server can handle. Exact OS implementation and limits vary.

If the application calls `accept` too slowly, the queue can fill up. New connections may then be delayed, rejected, or exhibit behavior depending on the OS and network configuration. Increasing `backlog` can help absorb short connection bursts, but it will not solve prolonged slow application processing.

After `accept`, the server needs a model to handle multiple connected sockets. Common models include:

- **Sequential:** finish handling one client before handling the next. Simple to write, but one slow client can block others.
- **One thread or process per connection:** connections are handled independently, but consumes significant resources as the count grows large.
- **Event loop / asynchronous I/O:** one or a small pool of threads monitors many sockets, processing each when it becomes ready for reading or writing. This model suits high concurrency but requires careful state and control-flow management.

Actual connection capacity is also constrained by system and application resources: file descriptors/socket handles, buffer memory, CPU, process limits, kernel configuration, bandwidth, and request processing throughput. Thus, one port can serve many connections, but the number of connections is not infinite.

## 6. TCP Ports and UDP Ports Are Two Separate Spaces

Port numbers are always tied to a transport protocol. TCP port `8080` and UDP port `8080` are two distinct endpoints. One process can open a TCP socket and a UDP socket both using port number `8080` on the same IP address, because the operating system distinguishes them by protocol.

This also explains why knowing only "port 53 is open" is insufficient. You must specify whether it is TCP or UDP port 53. DNS typically uses UDP for standard queries and can use TCP when needed. Testing tools must specify the protocol to observe.

## 7. Observing Listening Sockets and Active Connections

### 7.1. On Linux with `ss`

List listening TCP sockets:

```bash
sudo ss -ltnp
```

Where:

- `-l`: display only listening sockets.
- `-t`: select TCP.
- `-n`: display addresses and ports numerically without name resolution.
- `-p`: display the process owning the socket if privileges permit.

List established TCP connections:

```bash
sudo ss -tnp state established
```

To quickly find lines related to port `8080`, filter output by port or inspect the local and peer address columns. In `ss` output, a listening socket usually has an unspecified peer; `ESTAB` lines indicate individual connections with specific peer addresses and ports.

### 7.2. On Windows with `netstat` and PowerShell

```powershell
# List listening TCP sockets and PIDs
netstat -ano -p tcp

# Find lines containing port 8080
netstat -ano -p tcp | findstr :8080

# View connections associated with local port 8080
Get-NetTCPConnection -LocalPort 8080 |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Abbreviated example output might look like:

```text
Proto  Local Address       Foreign Address       State         PID
TCP    0.0.0.0:8080        0.0.0.0:0              LISTENING     4240
TCP    192.0.2.10:8080     198.51.100.21:53001    ESTABLISHED   4240
TCP    192.0.2.10:8080     198.51.100.22:53001    ESTABLISHED   4240
```

One `LISTENING` line alongside many `ESTABLISHED` lines sharing local port `8080` is normal state for a TCP server with multiple clients. The PID helps identify the process owning the sockets; on Windows, look up the PID via Task Manager or `Get-Process -Id 4240`.

## 8. Narrowing Down When Clients Cannot Connect

When a service is not receiving connections as expected, check in sequence:

1. **Confirm the exact destination:** what IP address the hostname resolves to, whether the client uses TCP or UDP, and whether the destination port is right.
2. **Check the listening socket:** use `ss -ltnp` or `netstat -ano -p tcp` to verify a process is in `LISTEN` on the required address/port.
3. **Check the bind address:** is the server bound to `127.0.0.1` while clients are on other machines? Is the service bound only to a different IP address than the one clients are calling?
4. **Check accepted connections:** inspect `ESTABLISHED` sockets, application logs, and `accept` loop activity.
5. **Check resources:** check whether the application is hitting file descriptor limits, thread counts, memory, backlog, or connection limits.
6. **Check firewall and network path:** if the server is listening but clients cannot complete the handshake, capture packets on both ends to determine where `SYN` or `SYN-ACK` is dropped.

Some common scenarios:

| Observation | What to Check |
|---|---|
| No `LISTEN` line on the expected port | Service is not running, bind failed, or it is listening on another port |
| Only `127.0.0.1:8080` appears | Service accepts only loopback connections; check bind address |
| `LISTEN` exists but clients fail to complete handshake | Check firewalls, routing, NAT, and destination address |
| Many `ESTABLISHED` connections while application responds slowly | Check CPU load, memory, concurrency model, work queues, and logs |
| New connections fail under high load | Check backlog, `accept` rate, socket/handle limits, and system resources |

Do not conclude a port is "occupied" simply because you see many `ESTABLISHED` connections using the server port. That is normal operation: the listening port is the intake point, while each connection is distinguished by its TCP four-tuple.

## 9. Common Misconceptions

- **"One port allows only one client."** One listening socket can accept many connections; each connection has its own accepted socket.
- **"`accept` creates a new server port."** `accept` returns a new socket for the connection, typically still using the service's same local address and port.
- **"Client source ports must be the same."** Clients typically use different ephemeral source ports for concurrent connections to the same server.
- **"`listen(backlog)` is the maximum number of clients."** Backlog relates to the queue of connections waiting to be accepted by the application; total connections depend on many other limits.
- **"Seeing `LISTEN` means the application will definitely process requests."** It only indicates the socket is waiting for connections. The application may still fail to call `accept` fast enough or encounter errors when handling requests.
- **"TCP port 8080 and UDP port 8080 are the same socket."** The two protocols have separate port spaces and are distinguished by the operating system.

## 10. Key Takeaways

A TCP server maintains one `LISTEN` socket at the service address and port. Each time a client connects, `accept` returns a dedicated socket to communicate with that client; the listening socket continues accepting new connections. The operating system distinguishes connections by the four-tuple consisting of source IP, source port, destination IP, and destination port, allowing many connections to share one server-side port.

When operating a service, inspect the bind address, `LISTEN` state, `ESTABLISHED` sockets, connection acceptance rate, and processing resources together. This information separates port configuration errors from queue, firewall, or application concurrency issues.
