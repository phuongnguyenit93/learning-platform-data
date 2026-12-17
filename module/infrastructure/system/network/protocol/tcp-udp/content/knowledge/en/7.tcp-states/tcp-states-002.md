# CLOSED and LISTEN

TCP uses a state machine to manage the lifecycle of a connection. Two states, **CLOSED** and **LISTEN**, sit at the beginning of that lifecycle: CLOSED indicates there is no active TCP connection in the TCP control block; LISTEN indicates a server socket is waiting for incoming connection requests. Understanding these two states properly helps distinguish a port with no listening service from a service that is ready to accept connections.

In a TCP application, protocol states relate to socket calls such as `socket()`, `bind()`, `listen()`, and `accept()`, but they should not be treated as the exact same concept. A process may have created a socket descriptor without calling bind or listen yet; in that case, there is no socket in the LISTEN state. Conversely, a socket in LISTEN can continue waiting for connections while separate sockets are created to serve connected clients.

After this lesson, you will be able to:

- Explain the meaning of CLOSED and LISTEN in the TCP state machine.
- Distinguish a socket descriptor, a bound socket, and a TCP endpoint in LISTEN.
- Describe passive open and the roles of `bind()`, `listen()`, and `accept()`.
- Explain how a server handles an incoming SYN and transitions to SYN-RECEIVED.
- Distinguish a listening socket from an accepted connection socket.
- Inspect the LISTEN state and narrow down "connection refused" or timeout errors.

## 1. The TCP State Machine from the Perspective of CLOSED and LISTEN

### 1.1. CLOSED Is the State with No TCP Connection

**CLOSED** is the state where there is no TCP connection control block (TCB) managing a connection. It is both the initial state and the endpoint of the connection lifecycle in the TCP model. In this state, TCP does not maintain sequence numbers, windows, retransmission state, or peer information for a specific connection.

CLOSED does not mean the computer's network is turned off or that the server process does not exist. The host may have active network interfaces and the application may be running. It only means no corresponding TCP connection is established or maintained in that state.

Examples:

- A host has no application bound to TCP port 8080 and listening on it.
- A client has not yet called `connect()` to the server.
- A TCP connection has completely terminated and its TCB has been freed.

These situations can all correspond to CLOSED for a specific endpoint/connection. A server can simultaneously have hundreds of ESTABLISHED connections and another socket in LISTEN; there is no single state representing the entire host.

### 1.2. LISTEN Is the State Waiting for Incoming Connections

**LISTEN** is the TCP state of an endpoint waiting for a connection request from a peer. This is the typical state of a server socket after the application performs a passive open.

In LISTEN, the server has specified the local address/port it intends to serve. The address can be a specific IP or a wildcard, such as `0.0.0.0` for IPv4 or `::` for IPv6 depending on configuration. The listening socket is not tied to a specific client; it can accept requests from many different source addresses if routing and firewall policies permit.

When TCP receives a SYN segment matching a listener, it creates state for the new connection and transitions that connection to **SYN-RECEIVED** during the handshake. The listening socket normally remains in LISTEN to accept subsequent connections.

### 1.3. CLOSED and LISTEN in an Overview Diagram

```text
                         Server application
                         socket()
                            |
                            v
                         CLOSED
                            |
                    bind() + listen()
                            |
                            v
                         LISTEN
                            |
                      receive matching SYN
                            |
                            v
                       SYN-RECEIVED
                            |
                       receive final ACK
                            |
                            v
                        ESTABLISHED
```

The diagram illustrates the basic path of a passively opened connection. In practice, `socket()` only creates an endpoint in the OS API; `bind()` attaches the local address; `listen()` asks the OS to put the TCP socket into connection-waiting mode. Each incoming SYN creates a separate connection state progression, while the listener continues waiting.

A client actively opens a connection along a different path: from CLOSED, it calls `connect()`, TCP sends a SYN, and it enters **SYN-SENT**. Therefore, CLOSED is not only for servers, and LISTEN is not a state that a client needs to pass through when connecting to a server.

## 2. From Socket API to the LISTEN State

### 2.1. Creating a Socket with `socket()`

An application usually starts by asking the operating system to create a TCP socket:

```c
int fd = socket(AF_INET, SOCK_STREAM, 0);
```

In this example:

- `AF_INET` selects the IPv4 address family.
- `SOCK_STREAM` requests a stream socket type, typically used with TCP.
- The value `0` asks the OS to choose the default protocol appropriate for the address family and socket type.

This call creates a descriptor for the application to manipulate the socket. It does not automatically make any port able to accept connections from the network. The socket does not necessarily have a specific local address/port yet, and it is not in the LISTEN state.

### 2.2. Attaching an Address with `bind()`

A server usually calls `bind()` to associate the socket with a local IP address and port:

```c
struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(8080);
addr.sin_addr.s_addr = htonl(INADDR_ANY);

if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
    /* error handling */
}
```

`INADDR_ANY` corresponds to the IPv4 wildcard address `0.0.0.0`. It requests the socket to accept connections via matching local IPv4 addresses, depending on OS configuration. If bound to a specific address, such as `192.168.10.20`, the socket is attached to that address.

`bind()` can fail if the port is already occupied by another socket under OS conflict rules, if the IP address is not assigned to the host, or if the process lacks required privileges. A successful bind still does not mean the socket has started waiting for connections.

### 2.3. Starting to Wait with `listen()`

After binding, the server calls:

```c
if (listen(fd, 128) < 0) {
    /* error handling */
}
```

Calling `listen()` transitions a suitable stream socket into passive mode so TCP can accept incoming connection requests. When the operation succeeds, the socket appears in the LISTEN state in OS inspection tools.

The parameter `128` is the backlog requested by the application. It is a hint regarding how many connections are waiting for the application to accept, though the actual limit and how queues are managed depend on the platform. Backlog is not the maximum number of connections a server can serve over its entire lifetime.

### 2.4. `accept()` Creates a Socket to Serve the Client

When a connection completes the handshake and is ready to be retrieved by the application, the server calls:

```c
struct sockaddr_in peer;
socklen_t peer_len = sizeof(peer);
int client_fd = accept(fd, (struct sockaddr *)&peer, &peer_len);
```

`accept()` returns a new socket descriptor representing the connection with a specific client. The listener descriptor `fd` still exists and remains in the LISTEN state; `client_fd` is used to send/receive data with the accepted peer.

This is a key point: the server does not convert the listener into an ESTABLISHED connection and lose the ability to keep listening. The listener and the connection socket are two distinct objects in use.

## 3. Listener and Accepted Connections

### 3.1. Two Sockets with Different Roles

Suppose a server binds `0.0.0.0:8080` and listens. Client A connects from `192.168.10.50:53001`, and client B connects from `192.168.10.60:53002`.

| Object | Local Endpoint | Remote Endpoint | State / Role |
|---|---|---|---|
| Listener | `0.0.0.0:8080` or bind address shown by OS | Not bound to a specific peer | LISTEN; accepts new connections. |
| Connection A | `192.168.10.20:8080` | `192.168.10.50:53001` | ESTABLISHED after handshake; serves client A. |
| Connection B | `192.168.10.20:8080` | `192.168.10.60:53002` | ESTABLISHED after handshake; serves client B. |

One listener can produce many concurrent connections. Connections are distinguished by the 4-tuple of source and destination addresses/ports together with the transport protocol. A listener may be represented by a wildcard address in tools, whereas accepted connections typically show the specific local IP address used for each session.

### 3.2. Python Server Example

The following example creates a TCP listener on loopback, accepts one client, and replies:

```python
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print("Listening on", (HOST, PORT))

    conn, peer = listener.accept()
    with conn:
        print("Accepted", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"Received: " + data)
```

In this example:

1. `socket()` creates the listener socket, not yet listening.
2. `bind()` attaches the listener to `127.0.0.1:8080`.
3. `listen()` puts the listener into the connection-waiting state.
4. `accept()` waits for a connection and returns `conn` along with the peer address.
5. `conn` is used to exchange data with the client; the listener can continue accepting other connections after finishing.

Because it binds to `127.0.0.1`, only programs on the same host can connect via that loopback address. To accept connections from a LAN, the server must bind to a specific LAN address or an appropriate wildcard and configure the firewall to allow traffic.

## 4. How the Server Handles SYN When in LISTEN

### 4.1. Passive Open and SYN-RECEIVED

When a SYN arrives at an address/port with a listener, TCP processes the connection-open request through the handshake procedure:

```text
Client                                           Server
  |                                                 |
  |---------------- SYN --------------------------->| LISTEN
  |                                                 | create session state
  |<--------------- SYN + ACK ---------------------| SYN-RECEIVED
  |                                                 |
  |---------------- ACK --------------------------->| ESTABLISHED
  |                                                 |
  |<============= bidirectional data ==============>|
```

The server does not transition its single listener from LISTEN to SYN-RECEIVED. It creates state for the handshaking session; the listener remains in LISTEN to receive other SYNs. When the final ACK arrives and the handshake completes, the new connection is in ESTABLISHED and can be placed in the queue waiting for `accept()`.

### 4.2. SYN Does Not Reach a Listener

If no TCP socket is listening on the destination address/port and the OS receives a SYN, the OS usually responds with an RST to refuse the connection. The client application typically sees an error like "connection refused" or "actively refused".

However, if a firewall or middlebox silently drops the SYN or RST, the client may only see a timeout. Therefore:

- **Connection refused** usually suggests the destination host or a middlebox actively rejected the connection.
- **Connection timed out** may suggest packets were filtered, lost in transit, the server did not respond, or there is a routing issue.

These are diagnostic indicators, not absolute proof. You must check the listener, firewall, destination address, and packet captures.

### 4.3. Special Cases in LISTEN

At a high level, a listener waits for SYN to start a connection. Segments inappropriate for the LISTEN state are not processed as data of an ESTABLISHED connection. For example, an ACK without SYN sent to a port in LISTEN is not a valid handshake step; TCP may respond with RST according to state machine rules. An RST segment does not turn a listener into a new connection.

A server may receive repeated SYNs if the SYN-ACK was lost or the client retransmitted SYN. The TCP stack handles this as part of the handshake and retransmission, without necessarily creating multiple independent application connections.

## 5. Backlog and Connection Queues

### 5.1. Backlog Is Not the Maximum Number of Sessions

The backlog parameter of `listen()` indicates the connection queue capacity that the application asks the OS to maintain. The OS may cap or interpret this value according to its own policy. How many ESTABLISHED connections a server can handle also depends on resources, file descriptor limits, worker architecture, kernel configuration, and application load.

In common TCP implementations, two waiting state groups should be distinguished:

- **SYN queue / incomplete connection queue:** sessions that have received SYN and are in the handshake phase, typically corresponding to SYN-RECEIVED.
- **Accept queue / completed connection queue:** sessions that have completed the handshake but have not yet been dequeued by the application via `accept()`.

Implementation details and how backlog applies to each queue differ across operating systems. On modern Linux, the `listen()` backlog primarily limits the completed connection queue; the SYN queue limit is controlled separately via kernel parameters. Linux-specific rules should not be assumed for every OS.

### 5.2. What Happens When a Queue Is Full?

If a server receives connections faster than the application calls `accept()` or processes them, queues can fill up. Exact behavior depends on the OS and configuration: SYNs may be dropped, delayed, handled with SYN cookies under certain conditions, or cause the client to retransmit.

Symptoms on the client can include slow connections, timeouts, or intermittent connection errors. On the server, inspect listen overflow metrics, SYN cookies, backlog, accept rate, and application processing time.

Increasing the backlog can help absorb short traffic bursts, but it will not fix an application that accepts too slowly or lacks sustained processing capacity. You need to measure load and adjust workers, event loops, or resource limits accordingly.

## 6. Checking CLOSED and LISTEN on the OS

### 6.1. Linux: `ss`

To list TCP sockets in LISTEN:

```bash
ss -lnt
```

To also display the process owning the socket (usually requires appropriate privileges):

```bash
sudo ss -lntp
```

Abbreviated example output:

```text
State   Recv-Q Send-Q Local Address:Port  Peer Address:Port
LISTEN  0      128    0.0.0.0:8080         0.0.0.0:*
LISTEN  0      128    127.0.0.1:5432       0.0.0.0:*
```

Interpretation:

- `0.0.0.0:8080` indicates an IPv4 wildcard listener on port 8080.
- `127.0.0.1:5432` indicates a listener bound only to IPv4 loopback on port 5432.
- `Recv-Q` and `Send-Q` on a LISTEN line reflect listener queue semantics in `ss` output; `Send-Q` typically indicates the configured maximum backlog and `Recv-Q` shows the number of connections currently waiting to be accepted on Linux. Cross-check with your kernel/iproute2 version and platform documentation.

To view TCP sockets in general, including active connections:

```bash
ss -tan
```

Not seeing a LISTEN line for a port may mean there is no listener in the network namespace being observed. If the application runs in a container or a separate namespace, run the command inside the appropriate namespace or inspect using corresponding container tools.

### 6.2. Windows: `Get-NetTCPConnection` and `netstat`

PowerShell can list connections in the Listen state:

```powershell
Get-NetTCPConnection -State Listen
```

To also see the owning process:

```powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Or use:

```powershell
netstat -ano -p tcp
```

In `netstat`, the `State` column displays `LISTENING` for a TCP listener; the PID in the last column helps identify the owning process. You can look up the PID using:

```powershell
Get-Process -Id 1234
```

Replace `1234` with the actual PID.

### 6.3. CLOSED Usually Does Not Appear as a Listener

CLOSED is the state with no connection TCB, so listener-listing tools will not display a CLOSED row for every unused port. If you need to know whether a port is open to accept connections, the practical question is whether a matching LISTEN socket exists.

A socket that has been created but has not called `listen()` is not a listener. A client that has not called `connect()` also has no ESTABLISHED connection. Do not infer "CLOSED" solely from not seeing a port in `ss -lnt`; that command only lists listeners, not the entire socket lifecycle.

## 7. Diagnosing When Clients Cannot Connect

### 7.1. Checking the Right Address and Port

First verify that the client is connecting to the right IP, hostname, and port. A server might listen on `127.0.0.1:8080` while the client connects via the LAN address `192.168.10.20:8080`. Those two addresses are not equivalent in bind scope.

Check the listener on the server:

```bash
ss -lntp '( sport = :8080 )'
```

If there is no output, check whether the application called `listen()` successfully, whether it bound to the wrong port or address family, and whether the process has stopped.

### 7.2. Distinguishing Bind, Listen, and Firewall

| Observation | Direction to Check |
|---|---|
| No listener on port | Application is not running, bind/listen failed, wrong port configured, or process exited. |
| Listener only on `127.0.0.1` | Clients from other hosts cannot reach it via LAN IP; review bind address. |
| Listener on wildcard or LAN IP, but client is refused | Check local firewall, network firewall, security group, and active rejection policies. |
| Client times out, server sees no SYN | Check DNS, routing, VLAN, NAT, firewall, or destination address. |
| Server sees SYN, but no SYN-ACK | Check backlog/SYN queue, firewall, TCP stack, and host resources. |
| Server sees handshake complete, but application does not process | Check accept queue, `accept()` loop, workers, and application logic. |

### 7.3. Using Packet Capture

You can capture packets on the server with:

```bash
sudo tcpdump -ni eth0 'tcp port 8080'
```

Observations:

- No SYN seen: the request has not reached the captured interface, or the filter/address is incorrect.
- SYN seen and then server sends RST: typically no matching listener exists, or the OS actively refused it.
- SYN seen with no response: check firewall, backlog, resources, or return path.
- SYN, SYN-ACK, ACK seen: the TCP handshake completed; if the application still fails, continue checking `accept()` and the application-layer protocol.

Capturing at a single point does not always show the entire path. When needed, capture on both client and server to pinpoint where packets are dropped or altered.

## 8. Common Misconceptions

| Misconception | Explanation |
|---|---|
| Successful `socket()` means the port is already in LISTEN | `socket()` only creates a socket descriptor. The server still needs to bind and listen. |
| CLOSED means the server is shut down | CLOSED only describes the state with no TCB for a connection; the host can still operate normally. |
| LISTEN is the state of the entire server | LISTEN belongs to a specific socket/endpoint; the same host can have many listeners and many connections in other states. |
| `accept()` makes the listener disappear | `accept()` returns a new socket for one client; the listener keeps waiting for other connections. |
| Backlog limits total number of clients | Backlog relates to the queue of pending connections; concurrent clients also depend on architecture and resources. |
| Not seeing LISTEN in one namespace means there is no listener on the machine | The listener may reside in another network namespace/container or bind to a different address family. |
| Client timeout always means the server is not running | Firewalls, routing, packet loss, or return-path issues can also cause timeouts. |

## 9. Self-Check

**Scenario 1:** An application calls `socket()` successfully, but clients from another host cannot connect. Why can we not conclude the server has opened the port?

**Hint:** `socket()` only creates a descriptor. You must check whether the application bound to the right address/port and called `listen()` successfully.

**Scenario 2:** A server is in LISTEN on `127.0.0.1:8080`. A client on another machine connects to the server's LAN IP and receives a connection refused error. What needs to change?

**Hint:** The listener only accepts on loopback. To serve the LAN, bind to a specific LAN IP or an appropriate wildcard, then check the firewall.

**Scenario 3:** The server accepted a client and the connection socket transitioned to ESTABLISHED. Is the listener still in LISTEN?

**Hint:** Yes. `accept()` creates a separate socket for the client; the listener keeps accepting new connections.

**Scenario 4:** A client times out when connecting to port 8080. On the server, `ss -lntp` shows no listener on that port. What should you check?

**Hint:** Verify the process, port configuration, bind/listen results, and network namespace. Then check the firewall and packet captures to see whether SYN even reaches the server.

## Conclusion

CLOSED indicates there is no TCP connection control block for the session under consideration; LISTEN indicates a passive endpoint waiting for incoming connections. In a server application, `socket()` creates a descriptor, `bind()` attaches an address/port, `listen()` puts the socket into waiting mode, and `accept()` returns a separate socket for each client. When SYN arrives, TCP creates handshake state for the new session while the listener remains in LISTEN. Distinguishing the listener from accepted connections, along with checking bind addresses, backlog, firewalls, and packet captures, helps accurately pinpoint why a service is not receiving connections.
