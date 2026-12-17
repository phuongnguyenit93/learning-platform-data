# Active Open, Passive Open, and the Roles of Both Connection Endpoints

A TCP connection always has two endpoints, but the two endpoints do not necessarily start communication in the same way. Typically, one side performs an **active open** by sending a SYN to request a connection; the other side performs a **passive open** by listening and waiting for an incoming SYN. This is the foundational mechanism behind the familiar client/server model.

Understanding both open modes helps distinguish application roles from TCP states, understand why a server calls `listen()` and `accept()` while a client calls `connect()`, and interpret `LISTEN`, `SYN-SENT`, `SYN-RECEIVED`, or `ESTABLISHED` states during network diagnostics.

## 1. Two Endpoints and Two Ways to Initiate a Connection

TCP provides a reliable byte stream between two endpoints. A TCP connection is identified by the TCP protocol and a four-tuple:

- Source IP address.
- Source TCP port.
- Destination IP address.
- Destination TCP port.

For example, a client might connect from `192.0.2.15:53000` to a server at `198.51.100.20:443`. Port `53000` is typically an ephemeral port chosen by the client's operating system; port `443` is the traditional HTTPS service port.

The two endpoints have different roles during connection establishment:

| Open Mode | Performing Side | TCP Action | Typical Initial State |
| --- | --- | --- | --- |
| Active open | Endpoint that wants to initiate a connection | Sends SYN to the remote endpoint | `SYN-SENT` |
| Passive open | Endpoint ready to accept connections | Waits for incoming SYN on a listening socket | `LISTEN` |

In the common scenario, the client application performs an active open and the server application performs a passive open. However, **client/server is an application-layer role**, whereas active/passive open describes how TCP initiates a connection. The two pairs of concepts often go together, but they are not identical.

For example, a service may actively connect to a management system to send data; in that case, a process acting as a server in business logic can still be the active opener of a specific TCP connection. In peer-to-peer applications, each peer can also actively connect to another peer.

## 2. Active Open: The Side That Sends SYN First

When an application wants to connect to a remote TCP endpoint, it asks the operating system to perform an active open. In the standard socket API, the `connect()` call initiates this process.

General sequence:

1. The application creates a TCP socket.
2. The application may bind to a specific source address/port; otherwise, the operating system typically selects an appropriate source address and an ephemeral port automatically.
3. The application calls `connect()` with the destination IP address and port.
4. TCP sends a SYN segment and transitions the endpoint to the `SYN-SENT` state.
5. Upon receiving a valid SYN-ACK, TCP sends an acknowledging ACK and transitions to `ESTABLISHED`.
6. The application can exchange data over the socket once the connection is established.

```mermaid
sequenceDiagram
    participant App as Client application
    participant C as Client-side TCP
    participant S as Server-side TCP
    App->>C: connect(server_ip, server_port)
    C->>S: SYN, Seq=x
    Note over C: SYN-SENT
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: ESTABLISHED on both sides
    C->>S: Application data
```

`connect()` typically returns success only after the handshake completes. With a non-blocking socket, the call may return immediately with an in-progress status; the application needs to wait for the socket event and check the connection result according to the operating system's API.

Active open does not mean the caller will always send more data. It only indicates that the endpoint initiated the handshake. Once the connection succeeds, both sides can send and receive data under TCP's full-duplex mechanism.

## 3. Passive Open: The Side Waiting for Incoming Connections

An application that wants to provide a TCP service typically creates a socket, binds it to a local address/port, and places the socket into a listening state. In the socket API, the commonly seen calls are `socket()`, `bind()`, and `listen()`.

A socket in the `LISTEN` state does not yet represent an established TCP connection with a specific client. It is an acceptance point for incoming connection requests to the service port. When an incoming SYN matches the listening socket, the server-side TCP responds with a SYN-ACK and proceeds with the handshake.

General sequence:

1. The server creates a TCP socket.
2. The server binds the socket to the IP address and port to be served.
3. The server calls `listen()`; the socket transitions to the `LISTEN` state.
4. When a SYN arrives, TCP sends a SYN-ACK and tracks the handshaking request, typically in the `SYN-RECEIVED` state.
5. When the final ACK of the handshake arrives validly, the connection is established.
6. The application calls `accept()` to retrieve the socket representing the completed connection and exchange data with the client.

```mermaid
sequenceDiagram
    participant App as Server application
    participant S as Server-side TCP
    participant C as Client-side TCP
    App->>S: socket(), bind(), listen()
    Note over S: LISTEN
    C->>S: SYN, Seq=x
    Note over S: SYN-RECEIVED
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over S,C: Connection established
    App->>S: accept()
    S-->>App: New connected socket + peer address
```

In common implementations, the operating system handles the handshake within the TCP stack. `accept()` typically dequeues a completed connection from the connection queue and returns a new socket; it is not the call that directly sends the SYN-ACK. Queue details and the exact moment a connection is placed into the queue depend on the operating system, but applications should understand `listen()` as opening the endpoint for receiving connections and `accept()` as obtaining a connected socket to serve the peer.

The listening socket continues to exist after `accept()` returns. The server can call `accept()` multiple times to accept multiple connections. Each accepted connection has its own socket, while the listening socket continues waiting for new clients.

## 4. Distinguishing Listening Sockets from Connected Sockets

This is a common source of confusion when reading server code. A listening socket and the socket returned by `accept()` serve different purposes:

| Attribute | Listening socket | Connected socket |
| --- | --- | --- |
| Purpose | Accept new connection requests | Exchange data with a specific peer |
| Typical state | `LISTEN` | `ESTABLISHED` after handshake |
| Remote endpoint | Not bound to a specific client | Has a specific peer IP and port |
| Common calls | `bind()`, `listen()`, `accept()` | `send()`, `recv()`, `shutdown()`, `close()` |
| Lifecycle | Persists to accept multiple connections | Typically tied to one TCP connection |

For example, a server bound to `0.0.0.0:8080` can accept connections from multiple clients. The connected sockets might look like:

```text
Listening socket: 0.0.0.0:8080

Connected socket A:
  Local  = 192.0.2.20:8080
  Remote = 192.0.2.15:53000

Connected socket B:
  Local  = 192.0.2.20:8080
  Remote = 192.0.2.30:54122
```

The two connected sockets share the same local port `8080` but have different remote endpoints, so they are two distinct TCP connections. The listening socket does not turn into socket A or B; it continues accepting new requests.

## 5. Roles of Both Sides After the Connection Is Established

Once the handshake completes, both endpoints are in the `ESTABLISHED` state. TCP provides a full-duplex service:

- Each side can send data independently of the other.
- Each side has its own sequence number space for the data direction it sends.
- One side's ACK acknowledges the bytes it has received from the peer's sending direction.
- The receive window is advertised to control the amount of data the peer can send without acknowledgment yet.
- Both sides participate in retransmission, flow control, and congestion control according to their sender/receiver roles at any given time.

Therefore, after a connection is established, one should not assume the client only sends requests and the server only sends responses at the TCP level. That is a convention of many application protocols such as HTTP, not a limitation of TCP. An application protocol may allow both sides to send messages at any time.

The active opener and passive opener roles remain useful for describing how a connection starts, but they do not dictate control over the connection or data transmission rights after the handshake.

## 6. TCP States During Connection Establishment

Several key states in the TCP state machine:

| State | Meaning | Where typically seen during open |
| --- | --- | --- |
| `CLOSED` | No active TCP connection | Before opening or after closing |
| `LISTEN` | Waiting for incoming connection requests | Passive open on the server side |
| `SYN-SENT` | Sent SYN and waiting for a response | Active open on the initiating side |
| `SYN-RECEIVED` | Received SYN and sent SYN-ACK, waiting for final ACK | Normal passive open |
| `ESTABLISHED` | Connection established, ready to transfer data | Both sides after handshake |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: passive OPEN / listen
    CLOSED --> SYN_SENT: active OPEN / send SYN
    LISTEN --> SYN_RECEIVED: receive SYN / send SYN-ACK
    SYN_SENT --> ESTABLISHED: receive SYN-ACK / send ACK
    SYN_RECEIVED --> ESTABLISHED: receive final ACK
    ESTABLISHED --> [*]: connection ends
```

The diagram focuses only on the normal connection-opening path. The full TCP state machine also includes states and transitions related to closing connections, retransmission, simultaneous open, and abnormal cases.

If `SYN-SENT` persists, the active-opening endpoint may be waiting for a SYN-ACK without receiving a response. Causes may include misrouting, a firewall filtering SYN/SYN-ACK, an inactive destination host, or an unresponsive service. If the server side frequently has lingering `SYN-RECEIVED` entries, check whether the final ACK is returning, the return path, system load, and SYN flood protection mechanisms.

## 7. TCP Socket Example on Server and Client

The following Python snippet illustrates a passive open on the server. The server binds port `9000`, listens, and accepts each connection. Each socket returned by `accept()` is used to exchange data with one client.

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 9000))
    listener.listen(10)
    print("Listening on port 9000")

    connection, peer = listener.accept()
    with connection:
        print("Accepted connection from", peer)
        data = connection.recv(1024)
        connection.sendall(b"Received: " + data)
```

The client performs an active open with `connect()`:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("127.0.0.1", 9000))
    client.sendall(b"hello")
    response = client.recv(1024)
    print(response.decode())
```

Run the server first, then run the client on the same machine. The client connects to loopback `127.0.0.1`, so traffic does not need to traverse a physical network. If running the client on another machine, replace loopback with a reachable server address and ensure the firewall permits connections to port `9000`.

In the server example, `listen(10)` sets a backlog hint for connection requests not yet accepted by the application. The exact semantics and effective limits of backlog depend on the operating system. Backlog is not the maximum number of clients the server can serve over its lifetime; concurrent serving capacity also depends on how the application handles accepted sockets.

## 8. Simultaneous Open: Both Sides Initiate Actively

The common pattern is one side performing an active open and the other performing a passive open. TCP also supports **simultaneous open**, when both endpoints perform an active open at roughly the same time and each sends a SYN before receiving the peer's SYN.

When an endpoint in `SYN-SENT` receives a SYN from the peer, rather than treating it solely as an unrelated new connection, TCP can respond with a SYN-ACK and transition to `SYN-RECEIVED`. Both sides then acknowledge each other's SYN and reach `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: SYN, Seq=x
    B->>A: SYN, Seq=y
    Note over A,B: Both received SYN while in SYN-SENT
    A->>B: SYN-ACK, Ack=y+1
    B->>A: SYN-ACK, Ack=x+1
    A->>B: ACK
    B->>A: ACK
    Note over A,B: ESTABLISHED
```

Simultaneous open is rare in ordinary client/server applications, but it can be useful in certain peer-to-peer systems. It demonstrates that active/passive open describes initiation behavior, not a fixed label for a type of machine.

## 9. Common Errors During Connection Establishment

| Observation | Possible Interpretation | What to Check |
| --- | --- | --- |
| Client in `SYN-SENT`, no response seen | SYN or SYN-ACK lost/filtered, destination host unresponsive | Routes, bidirectional firewall, destination address and port, packet capture at both ends |
| Server has no `LISTEN` socket on the target port | Application did not bind/listen or bound to the wrong address | Process state, bind configuration, port, and address family |
| SYN reaches server and receives RST | No matching listener or intermediary device rejected it | Listening socket, firewall, NAT, or network policy |
| Server has many `SYN-RECEIVED` entries | Final ACK may not be arriving or server is under heavy new-connection load | Return path, bidirectional capture, backlog, load, and signs of SYN flood |
| Handshake succeeds but application receives no data | TCP connection is open; issue may be in the accepted socket or application layer | `accept()` lifecycle, socket reads, framing, and application logs |

On Linux, the following commands can inspect listening sockets and TCP states:

```bash
# View listening TCP sockets
ss -lnt

# View TCP connections with owning process if permitted
ss -ntp

# Capture SYN, SYN-ACK, and ACK to/from port 9000
sudo tcpdump -nn -i any 'tcp port 9000'
```

On Windows, `netstat -ano` displays endpoints, states, and PIDs. Wireshark with the filter `tcp.port == 9000` can be used to trace the handshake. Identify the initial SYN, the responding SYN-ACK, and the final ACK; then correlate them with socket states on the client and server machines.

## 10. Key Takeaways

- Active open is the act of proactively initiating a TCP connection with a SYN; the socket API typically starts this via `connect()`.
- Passive open is the act of waiting for incoming connections; a server typically uses `bind()` and `listen()`, then `accept()` to obtain a connected socket.
- `LISTEN`, `SYN-SENT`, and `SYN-RECEIVED` describe different stages before a connection reaches `ESTABLISHED`.
- A listening socket continues accepting new connections; a socket returned by `accept()` represents a specific connection.
- Client/server are application-layer roles; active/passive open describes how TCP initiates a connection. After the handshake, both ends can send and receive data.
- TCP also supports simultaneous open when both endpoints proactively send SYN at roughly the same time.
- During diagnostics, combine socket states, SYN/SYN-ACK/ACK in packet captures, routes, firewalls, and application logs.
