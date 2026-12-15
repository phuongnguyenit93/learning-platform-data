# Ports and Sockets in TCP/IP

When a packet arrives at a server, the IP address helps the network deliver the packet to the right device or network interface. Yet that same device may simultaneously run a web server, SSH, a database, and many other services. A **port** enables the transport layer to deliver data to the right communication endpoint; a **socket** is the mechanism the operating system and applications use to send and receive data through that endpoint.

In network security, understanding ports and sockets explains why a running service can still be unreachable, why a program hits an "Address already in use" error, how firewalls apply policies, and what causes a service to become unintentionally exposed to the Internet.

After this lesson, learners will be able to:

- Distinguish an IP address, port number, listening socket, and connected socket for a specific connection.
- Explain how TCP and UDP use ports to deliver data to applications.
- Analyze `bind`, `listen`, `accept`, `connect`, and ephemeral port allocation.
- Read socket addresses and states and inspect ports with OS utilities.
- Identify risks from binding the wrong address, opening unnecessary ports, or confusing "listening" with "remotely reachable."

## 1. Where Do Ports Fit in the TCP/IP Model?

In the TCP/IP model, IP handles routing packets between network nodes; TCP and UDP belong to the **transport layer**. TCP/UDP headers contain **source port** and **destination port** fields, each 16 bits long. Thus, port numbers span **0–65535**.

For example, a browser accesses a website over HTTPS/TCP:

```text
Client                                 Server
192.0.2.10:53000   ── TCP ────────>  198.51.100.20:443
   Source IP: 192.0.2.10                Dest IP: 198.51.100.20
   Source Port: 53000                   Dest Port: 443
```

`192.0.2.10` and `198.51.100.20` are documentation IPv4 addresses. The client OS typically selects an ephemeral source port `53000`; the server has configured a service listening on destination port `443`. Return packets reverse the source and destination addresses and ports.

Key principles to remember:

- **IP identifies the network address; port identifies the transport-layer endpoint.** Two different hosts can both open port `443`.
- **TCP port 53 and UDP port 53 belong to separate communication spaces.** Seeing the number `53` alone does not identify the protocol.
- **A port does not identify an application or prove safety.** Any arbitrary service can run on `443`, and HTTPS can be configured on another port.
- **Ports do not appear in the IP header.** When a router or firewall must filter by port, it must inspect TCP/UDP fields if present and permitted by policy.

### 1.1. Port Ranges

IANA divides port numbers to manage service registration:

| Range | Common Name | Meaning |
|---|---|---|
| `0–1023` | System/Well-Known Ports | Common services typically use assigned ports, such as SSH `22` or HTTPS `443`. |
| `1024–49151` | User/Registered Ports | Can be registered for applications, services, or products. |
| `49152–65535` | Dynamic/Private Ports | Dynamic/private range per IANA classification, often associated with client connections. |

**IANA classification does not equal the actual ephemeral port range of every OS.** Linux, Windows, and individual configs can use different dynamic allocation ranges. Port `0` is not a normal service port; when an app calls `bind` with port `0`, the OS typically picks an available port automatically.

On many Unix/Linux systems, binding ports below `1024` is restricted by privilege or capability controls; exact behavior depends on the OS and configuration.

### 1.2. Common Ports

| Service or Protocol | Default/Common Port | Transport | Security Notes |
|---|---|---|---|
| SSH | `22` | TCP | Used for administration; restrict source access and protect login credentials. |
| Traditional DNS | `53` | UDP and TCP | UDP is common for queries; TCP is also needed for large responses or zone transfers. |
| HTTP | `80` | TCP | Standard application data is not encrypted by HTTP itself. |
| HTTPS (HTTP/1.1, HTTP/2) | `443` | TCP | Protected by TLS when properly deployed and validated. |
| HTTP/3 (QUIC) | `443` | UDP | QUIC uses UDP and integrates security based on TLS 1.3. |
| NTP | `123` | UDP | Do not expose time service access more broadly than needed. |
| MySQL | `3306` | TCP | Normally should only be reachable from authorized applications or admin networks. |
| PostgreSQL | `5432` | TCP | Must control listener, authentication, and network access rules. |

These values are **deployment conventions**, not guarantees of which program is running on a port. When assessing a host, inspect the actual process, protocol, bind address, and network policies.

## 2. What Is a Socket?

A **socket** is a communication endpoint provided to a process by the operating system. Applications interact with sockets via APIs to open, bind addresses, connect, listen, read, write, and close connections. In programming, "socket" can refer to the API object/handle; in network analysis, it commonly refers to an endpoint characterized by attributes like protocol, address, and port.

Three easily confused concepts:

| Concept | Question It Answers | Example |
|---|---|---|
| **Port** | What is the transport-layer port number? | TCP `443` |
| **Listening socket** | Which process is awaiting incoming connections on which address/port? | TCP listener on `127.0.0.1:18080` |
| **Connected socket** | Which remote endpoint is this endpoint communicating with? | TCP `192.0.2.10:53000` ↔ `198.51.100.20:443` |

Operating systems commonly identify a TCP flow by its **5-tuple**:

```text
(transport protocol, source IP, source port, destination IP, destination port)

(TCP, 192.0.2.10, 53000, 198.51.100.20, 443)
```

From the server's perspective, multiple connections can share local address/port `198.51.100.20:443` while differing in client address/port. Thus, **one listening server socket can accept many TCP connections**, each with its own independent socket and state. Listeners are managed by OS bind/listen mechanics; do not treat a listener as a full 5-tuple connection.

Typical path when a server receives data:

```text
IP packet arrives at network interface
          |
          v
IP identifies transport protocol (TCP or UDP)
          |
          v
TCP/UDP reads ports and session/peer info
          |
          v
OS dispatches to matching socket
          |
          v
Application reads data from socket
```

This dispatch is commonly called **demultiplexing**. If no matching destination socket exists, the reaction depends on transport, OS, and firewall: TCP may return `RST`, UDP may trigger an ICMP port-unreachable message, or packets may be silently dropped.

### 2.1. Address Families and Socket Types

Sockets are not limited to the Internet:

- `AF_INET`: IPv4 addresses, e.g., `127.0.0.1:8080`.
- `AF_INET6`: IPv6 addresses, e.g., `[::1]:8080` (brackets separate IPv6 `:` from the port).
- `AF_UNIX`/Unix domain sockets: local same-host communication via path-based or OS-supported addresses; **do not use TCP/UDP ports**.

For Internet sockets, `SOCK_STREAM` is typically used for TCP (byte stream), while `SOCK_DGRAM` is typically used for UDP (datagrams). Never equate **socket** with **WebSocket**: WebSocket is an application-layer protocol typically running over TCP or HTTP infrastructure, whereas a socket is an OS-level communication interface.

## 3. TCP Lifecycle: From Listener to Connection

A TCP server typically goes through these steps:

1. `socket`: create a socket matching the address family and transport.
2. `bind`: attach the socket to a local IP/port, e.g., restricting to the local machine via `127.0.0.1:18080`.
3. `listen`: put the socket into listening state, letting the OS queue connection requests per backlog rules.
4. `accept`: dequeue an established connection to handle; returns a **new socket** for that connection while the listener socket keeps listening.
5. `read`/`write`: exchange a byte stream. The app must define message boundaries itself, e.g., via length prefixes or newlines.
6. `close`: close the socket when done; TCP handles teardown and may enter states such as `TIME_WAIT`.

The client typically calls `connect` to the destination address. If the client did not pick a source address/port, the OS assigns a suitable source address and an **ephemeral port**. TCP establishes the connection via the three-way handshake:

```mermaid
sequenceDiagram
    participant C as Client 192.0.2.10:53000
    participant S as Server 198.51.100.20:443
    Note over S: bind → listen → accept
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    C->>S: Application data
    S-->>C: Response
```

Note that `accept` is an application call to retrieve a ready connection, not a separate packet on the wire. Nor is backlog an absolute cap on how many clients a server can serve; it relates to OS connection queues and active configuration.

### 3.1. Why Can Many Clients Connect to Port `443` Simultaneously?

Suppose server `198.51.100.20` listens on TCP `443` and receives two connections:

| Connection | Client | Server |
|---|---|---|
| A | `192.0.2.10:53000` | `198.51.100.20:443` |
| B | `192.0.2.11:53000` | `198.51.100.20:443` |

Even if both clients happen to use source port `53000`, their 5-tuples differ because their source IPs differ. The server distinguishes and replies properly to each connection. If the same client opens an additional concurrent connection to the same server/port/protocol, it needs a different source address/port combination so the 5-tuples do not collide.

### 3.2. `TIME_WAIT` and Occupied Ports

`TIME_WAIT` is a **TCP connection** state after closing, commonly appearing on the side that actively closed the connection. It prevents confusion with stale delayed segments and completes TCP close semantics. Therefore:

- Seeing many `TIME_WAIT` entries does not automatically mean a server is still `LISTEN`.
- On application restart, bind errors depend on address, port, active sockets, and OS options; do not guess solely from `TIME_WAIT` entries.
- Mechanisms like `SO_REUSEADDR` or `SO_REUSEPORT` differ in behavior and limits across operating systems. Use them only when their implications are understood, avoiding accidentally letting multiple listeners share a port.

## 4. UDP Uses Ports Without Establishing a TCP Connection

UDP also carries source and destination ports, yet transmits **datagrams** rather than a connection-oriented byte stream. A UDP app can `bind` to an IP/port and use `sendto` and `recvfrom` to exchange individual datagrams with multiple peers.

Key differences:

| Criterion | TCP | UDP |
|---|---|---|
| Exchange model | Connection-oriented byte stream | Individual datagrams |
| Transport session setup | TCP handshake | No UDP handshake |
| Default guarantees | Retransmission, byte ordering, flow/congestion control | No guarantee of delivery, ordering, or single delivery |
| Message boundaries | App frames messages itself | API preserves per-datagram boundaries |
| Common APIs | `listen`/`accept`, `connect`, `read`/`write` | `sendto`/`recvfrom`, optional UDP `connect` |

A UDP socket can still call `connect`: this typically sets a **default peer** and filters incoming datagrams from other peers while changing API error reporting. **It performs no TCP handshake and does not turn UDP into a reliable transport.** Protocols built on UDP, such as QUIC, add their own reliability, congestion control, and encryption.

At the security layer, because UDP lacks a transport handshake, observing "no reply" from a UDP port is hard to interpret: there may be no service, a firewall may have dropped packets, or the app may only answer validly formatted packets.

## 5. Choosing the `bind` Address Determines Initial Reachability

The same port with **different bind addresses** can yield completely different security outcomes. When a service runs, inspect both `Local Address` and `Local Port`:

| Bind Address | Typical Meaning | Consequence |
|---|---|---|
| `127.0.0.1:18080` | IPv4 loopback only within the process's network environment | Other hosts cannot connect directly via the server's external network IP. |
| `[::1]:18080` | IPv6 loopback only | Only clients reaching the corresponding IPv6 loopback. |
| `192.0.2.20:18080` | A specific local IPv4 address | Accepts only on the bound address; reachability still depends on routes and firewalls. |
| `0.0.0.0:18080` | Wildcard across local IPv4 addresses | Can accept connections across multiple IPv4 interfaces; actual access scope must be controlled. |
| `[::]:18080` | Wildcard across local IPv6 addresses | Can accept IPv6; whether dual-stack IPv4 is accepted depends on OS/socket settings. |

`0.0.0.0` in `LISTEN` output denotes **wildcard binding**, not an address clients should connect to. Nor does it **prove the service is open to the Internet**: host firewalls, network ACLs, routing, NAT, security groups, and ingress policies may still block access. Conversely, an internal-only app binding `0.0.0.0` where network rules allow reachability can be unintentionally exposed.

Loopback inside a container or network namespace belongs to that environment's private network scope. For instance, `127.0.0.1` **inside a container** is not automatically the host's `127.0.0.1` or another container's.

### 5.1. Port Forwarding and NAT

In networks with NAT, an edge device may forward `203.0.113.5:8443` to `10.0.0.10:443`. Clients see the public endpoint, while the internal host sees the endpoint after the NAT device rewrites addresses and possibly ports. Hence, the 5-tuple observed **before and after NAT can differ**.

Port forwarding opens a path to the service if other policies also permit it; it does not replace authentication, TLS, or firewall rules. When an internal database is exposed via port forwarding, changing `5432` to another port does not eliminate unauthorized access risk.

## 6. Practice: TCP Sockets in Java

The following example runs a simple TCP service strictly on loopback `127.0.0.1:18080`. The server reads **one UTF-8 line**, returns one reply line, and closes the connection. This example demonstrates ports/sockets—**without TLS or authentication**—so run it only in a local practice environment.

Create `TcpSocketServer.java`:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TcpSocketServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket()) {
            server.bind(new InetSocketAddress(
                    InetAddress.getByName("127.0.0.1"), 18080));
            System.out.println("Listening on " + server.getLocalSocketAddress());

            // Single connection for easy observation; real servers must handle multiple clients.
            try (Socket peer = server.accept();
                 BufferedReader input = new BufferedReader(
                         new InputStreamReader(peer.getInputStream(), StandardCharsets.UTF_8));
                 BufferedWriter output = new BufferedWriter(
                         new OutputStreamWriter(peer.getOutputStream(), StandardCharsets.UTF_8))) {
                System.out.println("Connected peer: " + peer.getRemoteSocketAddress());
                String line = input.readLine();
                if (line != null) {
                    output.write("ACK: " + line);
                    output.newLine();
                    output.flush();
                }
            }
        }
    }
}
```

Create `TcpSocketClient.java`:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class TcpSocketClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 18080), 3000);
            socket.setSoTimeout(3000);

            System.out.println("Local endpoint: " + socket.getLocalSocketAddress());
            System.out.println("Remote endpoint: " + socket.getRemoteSocketAddress());

            try (BufferedWriter output = new BufferedWriter(
                         new OutputStreamWriter(socket.getOutputStream(), StandardCharsets.UTF_8));
                 BufferedReader input = new BufferedReader(
                         new InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8))) {
                output.write("hello socket");
                output.newLine();
                output.flush();
                System.out.println("Received: " + input.readLine());
            }
        }
    }
}
```

Compile both files in the practice directory with the JDK and run in two terminals:

```bash
javac TcpSocketServer.java TcpSocketClient.java

# Terminal 1: run first
java TcpSocketServer

# Terminal 2: run second
java TcpSocketClient
```

Illustrative client output:

```text
Local endpoint: /127.0.0.1:53142
Remote endpoint: /127.0.0.1:18080
Received: ACK: hello socket
```

Source port `53142` is only an **example** and can differ on each run. Destination port remains `18080`. On the server, `ServerSocket` represents the listener, while socket `peer` is the newly accepted connection. After one exchange, both programs exit; the example does not implement loops, multithreading, or a complete application protocol.

Three extra points from this example:

1. `Socket` for TCP provides a **byte stream**. `readLine()` works because both sides agreed to use a newline as message delimiter; TCP itself does not know what constitutes a message.
2. `connect` has a `3000` ms timeout, while `setSoTimeout(3000)` applies to blocking read operations. Connect timeout and read timeout are distinct conditions.
3. Streams and sockets using `try-with-resources` close when leaving scope. Production apps must handle exceptions, graceful shutdown, message size limits, and TLS/authentication over untrusted networks.

## 7. Observing Ports and Sockets on the OS

Listener and connection states can be inspected directly. The following commands are for **hosts or environments you have admin/inspection permission on**.

### Linux

```bash
# Listening TCP sockets; -p shows processes with sufficient privileges
ss -lntp

# Bound UDP sockets
ss -lunp

# TCP connections involving port 18080
ss -tn '( sport = :18080 or dport = :18080 )'
```

### Windows PowerShell

```powershell
# List TCP listeners
Get-NetTCPConnection -State Listen |
    Sort-Object LocalPort |
    Select-Object LocalAddress, LocalPort, OwningProcess

# List UDP endpoints
Get-NetUDPEndpoint |
    Select-Object LocalAddress, LocalPort, OwningProcess

# Inspect a specific port and its owning process
Get-NetTCPConnection -LocalPort 18080 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Test TCP connectivity from the current host
Test-NetConnection -ComputerName 127.0.0.1 -Port 18080
```

In the Java example, run the server before checking `LISTEN`. To observe `ESTABLISHED`, inspect **while the connection is still open**; the sample exchanges one line and exits, so that state may be too brief to catch manually.

When reading output, note:

- `LISTEN`: TCP socket awaiting connections; does not mean all external network clients can reach it.
- `ESTABLISHED`: TCP connection established, with local and remote endpoints.
- `TIME_WAIT`: post-close state; not a new listening port.
- `OwningProcess`/PID: helps trace the process, yet does not replace checking process config and permissions.
- UDP endpoint: may appear as a bound socket without a TCP-style `LISTEN` state.

## 8. Protecting Ports and Sockets Across Multiple Layers

A port may be closed at the application yet open on the network, or vice versa: a process listens while a firewall blocks all incoming connections. Distinguish **service exposure** (where the service is bound), **reachability** (whether the network path delivers packets), and **authorization** (who is allowed to use the service).

| Risk | Mechanism | Appropriate Countermeasures |
|---|---|---|
| Exposed admin, debug, or DB interfaces | Service binds wildcard or overly broad port forwarding/ingress | Bind only needed addresses, place behind admin networks, restrict firewall/security groups by source. |
| Port scanning for service discovery | External actors probe responsive TCP/UDP endpoints | Minimize service surface, patch, log; never treat changing port numbers as primary security. |
| Unauthorized access on an "open" port | Firewall permits connection yet app lacks authentication or authorization | Enforce authentication, authorization, TLS/mTLS per need, and secret protection. |
| Connection resource exhaustion | Excessive connections, lingering sessions, or abnormal SYN volume | Apply resource limits, timeouts, connection throttling, monitoring, and platform SYN flood protection. |
| Ephemeral port or NAT table exhaustion | Too many concurrent outbound connections, poor connection pooling | Reuse connections appropriately, close resources properly, monitor port/range and device capacity. |
| Data read or altered in transit | App sends plaintext over TCP or UDP | Use TLS or authenticated encryption with proper certificate validation. |

Practical principles:

1. **Open only needed listeners.** Disable unused services, drop unnecessary process privileges, and control all bind addresses.
2. **Segment networks by function.** A web server may need public `443`, while a database normally only needs access from app servers or approved admin groups.
3. **Filter inbound and outbound per need.** Firewalls use IP, protocol, port, and connection state; larger systems also require ACLs, security groups, Kubernetes policies, or equivalents.
4. **Protect at the application layer.** An established TCP connection does not prove identity, access rights, or data integrity. Use authentication, encryption, and input validation.
5. **Monitor actual state.** Compare approved port inventories against bound sockets, process changes, and anomalous traffic. Only scan or test systems you are authorized to test.

**An "open" port does not equal a vulnerability**, and a "closed" port measured externally does not prove a system is secure: results depend on vantage point, firewalls, protocol, and timing.

## 9. Diagnosing Common Failures

| Symptom | Priority Hypothesis | How to Verify |
|---|---|---|
| Java throws `BindException: Address already in use` | Address/port already used by another socket or conflict per OS bind rules | Check listeners and PID, bind config, IPv4/IPv6, and socket states. |
| TCP connect reports `Connection refused` | Target has no matching listener or an on-path device actively rejected | Check exact IP/port/protocol, listener on target, and firewall REJECT rules. |
| `connect` times out | Path missing, silent firewall drop, packet loss, or unresponsive target | Check routing, firewall, NAT, destination IP, and test from authorized points. |
| Same-host client connects, remote fails | Service binds loopback or ingress/network rules allow local access only | Check `LocalAddress`, host firewall, security group, and port forwarding. |
| TCP connects yet app hangs reading | Peers disagree on message framing, haven't sent enough data, or haven't flushed | Check protocol framing, timeouts, logs, and bytes sent/received. |
| UDP shows no reply | Packet blocked, app ignores datagram format, or no service | Observe send/receive at authorized points, verify expected payload and UDP rules. |

Recommended near-to-far inspection order:

```text
Is the application actually running?
      ↓
Is the socket bound to the right IP + protocol + port?
      ↓
Is the process erroring or rejecting locally at the destination?
      ↓
Do firewall/ACL/security group/NAT permit the path?
      ↓
Are TCP/UDP exchanging valid application-layer data?
      ↓
Are authentication, TLS, timeouts, and app policies correct?
```

This order prevents changing firewalls when the real cause is an app bound only to `127.0.0.1`, or concluding "the port is closed" when the server is actually waiting for an incomplete application message.

## 10. Summary of Key Distinctions

- **IP + port** is only part of the context; identifying a TCP flow requires the transport protocol and both endpoints.
- **Listening sockets differ from connected sockets.** One listener can serve many connections with distinct endpoint pairs.
- **TCP differs from UDP.** Both use ports, yet only TCP provides a reliable byte stream and transport-layer handshake.
- **Bind differs from reachability.** Binding `0.0.0.0` does not automatically expose to the Internet; binding loopback restricts direct entry from outside that network environment.
- **Port differs from access permission.** Allowing TCP `443` or `5432` does not mean clients are authenticated, authorized, or encrypted.

In secure network architecture, ports and sockets are anchor points for segmentation, firewalls, traffic monitoring, and service control. Proper implementation combines **intentional bind addresses, managed connections, least-privilege network policies, and application-layer defenses**.
