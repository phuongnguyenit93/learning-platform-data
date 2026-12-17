# Source Port, Destination Port, and Demultiplexing to a Process

An IP address helps a packet find the right network interface, but one host can simultaneously run a web server, a DNS service, SSH, and many other applications. The operating system needs additional information to deliver data to the right application socket. That information resides in the **transport layer protocol** (TCP or UDP) and the **port**.

In the `NETWORK_PROTOCOL_TCP_UDP` module, this is the foundation for understanding how TCP delivers a connection-oriented byte stream and how UDP sends independent datagrams. Both use ports to demultiplex data, but the way they manage connections and sockets differs.

After this lesson, you will be able to read endpoint addresses in a packet, identify the roles of source and destination ports, explain how the operating system delivers data to a process, and use system or packet-capture tools to diagnose port-related issues.

## 1. IP Addresses Identify the Host/Interface; Ports Identify the Application's Receiving Endpoint

Imagine a server with one IP address and multiple services running concurrently:

- A web server accepts HTTPS connections on TCP port `443`.
- An SSH server accepts connections on TCP port `22`.
- A DNS service typically receives queries on UDP port `53`, while also supporting TCP port `53` when needed.

The IP address brings traffic to the right network interface. The port helps the operating system's TCP/IP stack select the right socket waiting for data. Therefore, a network endpoint is usually described by an **IP address and port pair**, along with the transport protocol.

For example:

```text
192.0.2.10:53124  ->  203.0.113.20:443  TCP
      source              destination
```

The packet above has:

- Source IP `192.0.2.10` and source port `53124`: the sending endpoint.
- Destination IP `203.0.113.20` and destination port `443`: the receiving endpoint.
- Protocol TCP: indicates that the transport layer payload is a TCP segment.

The labels **source** and **destination** are determined by the direction of each packet. When the server replies, the direction usually reverses: the server uses port `443` as the source port and the client's `53124` as the destination port.

A host can have multiple IP addresses, such as one for an internal network, one for an external network, and a loopback address. Therefore, do not think of an IP as a single permanent identifier attached to the entire computer; IP addresses are assigned to network interfaces and can change with configuration.

## 2. What Is a Port and What Are the Port Ranges?

TCP and UDP use a **16-bit** port field, so port values range from `0` to `65535`. A port is a logical identifier in the context of a transport protocol and a network address. It is not a process ID, nor does it represent a physical jack on the computer.

IANA divides the port space into three commonly referenced ranges:

| Port Range | Common Name | Meaning |
|---|---|---|
| `0–1023` | Well-known / system ports | Common services registered for standard protocols. |
| `1024–49151` | Registered ports | Applications or services that can register them for use. |
| `49152–65535` | Dynamic / private ports | Range commonly used for ephemeral ports or private purposes. |

These ranges describe port registration conventions. Operating systems can configure different ephemeral port ranges, so do not assume every host chooses client ports from the exact same interval. Port `0` is reserved; in socket APIs, applications often bind to port `0` to ask the operating system to choose an available port automatically.

Some common service ports:

| Service | Common Protocol and Port | Notes |
|---|---|---|
| HTTP | TCP `80` | Unencrypted web traffic by default. |
| HTTPS | TCP `443` | Web typically using TLS over TCP; HTTP/3 uses QUIC over UDP `443`. |
| SSH | TCP `22` | Remote shell access. |
| DNS | UDP `53`, TCP `53` | UDP is common for standard queries; TCP is also used, e.g., for large responses or zone transfers. |
| DHCP server/client | UDP `67` / `68` | Used during IPv4 network configuration assignment. |

A port number is only a convention helping both sides agree on where to find a service. An application can run on another port if both server and client are configured accordingly. Seeing port `443` is also not enough to conclude the traffic is definitely HTTPS or encrypted; you must inspect the actual protocol.

In a URL, the port can be specified explicitly, such as `https://example.com:8443/`. If omitted, applications usually use the default port for the scheme, such as `80` for HTTP and `443` for HTTPS.

## 3. Source Port and Destination Port in a Session

In a typical client-to-server connection, the server provides a well-known service port, while the client operating system usually assigns an ephemeral port to the client-side socket.

```text
Client                                          Server
10.1.1.20:53000  ---- TCP ---->  203.0.113.10:443
     source port                   destination port

10.1.1.20:53000  <--- TCP -----  203.0.113.10:443
   destination port                  source port
```

On the outbound path, `53000` is the source port and `443` is the destination port. On the reply path, the server sends from `443` to `53000`. The source port does not always have to be an ephemeral port: a server can initiate outbound connections, and an application can bind to a specific port as needed. Read the source/destination columns of each packet rather than guessing roles solely from the numbers.

Two clients can connect to TCP port `443` on the same server simultaneously:

```text
10.1.1.20:53000  ->  203.0.113.10:443  TCP
10.1.1.21:53001  ->  203.0.113.10:443  TCP
```

The server still distinguishes the two connections because the client-side address and port differ. With TCP, an active connection is typically identified by a four-value tuple: source IP, source port, destination IP, and destination port; the TCP protocol defines the corresponding connection space. The **5-tuple** adds the protocol to this four-tuple and is commonly used in firewalls, NAT, or network flow analysis.

## 4. How Do Demultiplexing and Multiplexing Work?

**Multiplexing** is the process on the sending side that allows multiple applications to share the network stack. Each application sends data through its own socket; the transport layer adds TCP/UDP and port information to the segment or datagram so the data can be distinguished when it arrives.

**Demultiplexing** is the process on the receiving side that uses information in the packet to deliver data to the appropriate socket. You can picture the simplified flow as follows:

```text
Sending application
    |
    v
Application's socket
    |
    v
TCP or UDP adds header (source port, destination port)
    |
    v
IP delivers packet to destination interface
    |
    v
OS identifies TCP/UDP and matching socket
    |
    v
Application receives data via socket
```

The operating system evaluates the transport protocol, IP addresses, ports, and socket state. With TCP, a listening socket accepts connection requests; after a successful handshake, the OS creates a connected socket for that specific session. With UDP, an application usually binds a socket to a local address/port and receives datagrams sent there. UDP does not need to establish a connection before sending each datagram.

An important point: **TCP port `53` and UDP port `53` are two different receiving endpoints**. TCP and UDP have separate per-protocol port spaces, so a machine can simultaneously run TCP and UDP services on the same port number if the applications and OS permit.

## 5. Sockets: The Interface Between Application and Network

A socket is the object/interface that an application uses to send and receive data over a network. A socket is associated with an address family (such as IPv4 or IPv6), a transport type (stream or datagram), a protocol, and related address/port information. A socket is a concept at the OS API layer; do not equate it with a physical network port.

### TCP Sockets

A TCP server typically performs these steps:

1. `socket()`: creates a stream socket using TCP.
2. `bind()`: binds the socket to a local IP address and port to serve.
3. `listen()`: turns the socket into a socket waiting for incoming connections.
4. `accept()`: accepts an incoming connection and obtains a connected socket for exchanging data.

The listening socket continues waiting for new connections. Each time `accept()` succeeds, the server gets a separate connected socket carrying that client's endpoint information. That is why many clients can access a single TCP service port on the server simultaneously.

A client usually creates a socket and calls `connect()` to the server's IP and port. TCP performs a handshake to establish the connection before the applications exchange a byte stream. Ports help identify the target service; handshake, ACK, and retransmission are the TCP mechanisms that manage data transmission over the connection.

### UDP Sockets

A UDP application usually creates a datagram socket and may `bind()` to a local port to receive datagrams. The application sends data to a destination address/port with `sendto()` and receives data along with sender information using `recvfrom()`.

UDP has no `listen()`/`accept()` steps like TCP and performs no TCP handshake. A bound UDP socket can receive datagrams from multiple senders. The API also allows calling `connect()` on a UDP socket to set a default peer address; this operation only configures sending/receiving behavior on the application and OS side, and does not create a handshake or reliability guarantees like a TCP connection.

### Bind Address and Listening Scope

The address a server binds to affects which interfaces can receive connections:

- `127.0.0.1`: receives only via IPv4 loopback on that same machine.
- `::1`: IPv6 loopback.
- `0.0.0.0`: IPv4 wildcard bind, typically meaning listen on all local IPv4 interfaces.
- `::`: IPv6 wildcard address. Whether this socket also accepts IPv4-mapped traffic depends on OS configuration and socket options.
- A specific IP address: binds only to that address, provided the address is assigned to the machine.

If a service only binds to `127.0.0.1:8080`, users from other hosts cannot access the service via the server's LAN address, even though the process reports it is listening on port `8080`. When troubleshooting, check both the **bind address** and the **port**, not just the port number.

## 6. NAT and Firewalls Can Change How Ports Are Seen

In networks with NAT, a router can change IP addresses and sometimes source or destination ports when forwarding packets. For example, a public router `198.51.100.8:8443` can forward traffic to `10.0.0.5:443` on the internal network. External clients see port `8443`, while the internal server receives connections on port `443`.

Therefore, when analyzing packets, note whether the capture point is in front of or behind NAT. The same flow can appear with different IP/port pairs on either side of an address-translating device.

Firewalls can allow or block traffic based on protocol, source/destination addresses, and ports. For a service to be reachable from another host, all of the following are usually needed simultaneously:

- The process is running and bound to the right address/port.
- Routing to the destination host works.
- Host and network firewalls permit the required flow.
- NAT or port forwarding is configured properly if used.

A port being allowed through a firewall does not by itself make a service appear. Conversely, a listening process does not guarantee packets from outside can reach it.

## 7. Checking Ports with System Tools

When a service is unreachable, check from the server side first, then check the path from the client.

### Linux and macOS

List listening TCP sockets and UDP sockets:

```bash
# Listening TCP sockets
ss -lnt

# Bound UDP sockets
ss -lun

# Also show processes if you have sufficient privileges
sudo ss -lntup

# Find the process using TCP port 443 (macOS/Linux with lsof)
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

`ss` is built into Linux; `-l` filters listening sockets, `-n` keeps addresses/ports numeric, `-t` selects TCP, `-u` selects UDP, and `-p` displays the process when privileges allow. A UDP socket does not have a `LISTEN` state in the TCP sense; use `ss -lun` to view bound UDP sockets. macOS usually does not include `ss`; use the `lsof` command above to find the owning process, or `netstat -anv -p tcp` to view TCP states.

### Windows PowerShell

```powershell
# Listening TCP
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Local UDP endpoints
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Find process name from PID, replace 1234 with OwningProcess
Get-Process -Id 1234

# Test opening a TCP connection to a server from a client
Test-NetConnection example.com -Port 443
```

On Windows, you can use `netstat -ano` to view addresses/ports and PIDs; then look up the PID with `Get-Process`. Appropriate privileges are needed to see full process details.

### Testing from the Client

```bash
# Attempt to establish a TCP connection to port 443
nc -vz example.com 443

# Observe the HTTP/TLS connection process at the application level
curl -v https://example.com/
```

`nc -vz` checks TCP; it does not confirm a UDP service is working. For DNS, you can test a specific query using `dig`, such as `dig @1.1.1.1 example.com A`. UDP tools are often harder to interpret solely from the absence of a reply, because UDP has no handshake and an application may stay silent when dropping packets or receiving invalid queries.

## 8. Reading Packets to Identify the Exact Ports

When you need to know whether packets are reaching the server, capture packets on the appropriate interface and filter by protocol/port.

```bash
# Linux: capture on all interfaces, filter TCP port 443
sudo tcpdump -ni any 'tcp port 443'

# Linux: filter UDP port 53
sudo tcpdump -ni any 'udp port 53'

# macOS: replace en0 with the actual network interface name
sudo tcpdump -ni en0 'tcp port 443 or udp port 53'
```

In Wireshark, useful display filters include:

```text
tcp.port == 443
udp.port == 53
ip.addr == 203.0.113.10 && tcp.port == 443
tcp.flags.syn == 1
```

Read the protocol, source IP, source port, destination IP, and destination port in order. Common signs include:

- Client sends TCP `SYN` with no reply: the packet may be blocked, lost on the path, or the reply cannot return. Compare captures on the client and server to narrow down the location.
- Client receives TCP `RST`: usually means the remote side rejected it or no matching TCP socket is listening on that address/port; also consider whether an intermediate device actively sent `RST`.
- TCP handshake completes but the application still fails: the TCP path is established, so continue checking TLS, the application protocol, authentication, or request payload.
- UDP receives no response: you cannot yet conclude the port is closed. The receiving host may lack a matching application, a firewall may drop packets, or the application may not send a response for that datagram.

Remote TCP test results only indicate the ability to establish a connection to the endpoint at the time of testing. They do not prove full application functionality works properly.

## 9. Quick Troubleshooting Workflow

Suppose users cannot reach `https://service.example:8443/`. You can check in sequence:

1. **Verify destination:** what IP does the domain resolve to? Is the client using IPv4 or IPv6? Does the URL specify port `8443`?
2. **Check the server listener:** is there a TCP socket bound to `8443`? Is it bound to `0.0.0.0`, a specific network IP, or only `127.0.0.1`?
3. **Verify the process:** which PID owns the socket? Is it the expected service?
4. **Test from the client:** use `Test-NetConnection` or `nc -vz` to check TCP. Record the actual destination IP and result.
5. **Check firewall/NAT:** do rules permit TCP `8443`? Does port forwarding send traffic to the right host and internal port?
6. **Capture on both sides if needed:** if `SYN` reaches the server without a `SYN-ACK`, check the listener and filtering policies; if the server sends `SYN-ACK` but the client does not see it, check the return path or NAT.
7. **Check the application layer:** if TCP connects, inspect service logs and use `curl -v` to find TLS or HTTP errors.

This sequence helps distinguish name resolution errors, bind/socket errors, routing errors, packet filtering errors, and application errors. Do not change firewall configurations or open additional ports before identifying the exact flow that needs to be allowed.

## 10. Common Misconceptions

- **A port is not a PID.** A port is endpoint information; the operating system associates a socket with the process that owns it.
- **Source and destination ports swap according to packet direction.** The same session has reversed source/destination roles in reply packets.
- **TCP and UDP have separate port spaces.** TCP `53` and UDP `53` are not the same socket.
- **Having a listener does not mean it is reachable from the Internet.** Bind address, routes, firewalls, and NAT can all affect reachability.
- **No UDP response does not prove a port is closed.** UDP has no handshake or connection-error mechanism equivalent to TCP.
- **A port number does not prove the application protocol.** A service can run on a custom port; you must observe the payload or handshake to identify the protocol.

## Self-Check

1. Client `192.0.2.15:54001` sends TCP to `203.0.113.8:443`. Which is the source port and which is the destination port? When the server replies, in what order do the two ports usually appear?
2. A server has a TCP listener on `0.0.0.0:8080`, but no UDP listener on port `8080`. Will UDP packets sent by a client to that port be delivered to the TCP socket? Why?
3. A service is bound to `127.0.0.1:3000`. Why can't another machine on the LAN access it using the server's LAN IP?
4. A UDP test receives no response. What else must you check before concluding the port is closed?

**Answer Hints:** (1) `54001` is the source, `443` is the destination; reply packets usually have source `443` and destination `54001`. (2) No; the operating system distinguishes transport protocols, so UDP is handled in the UDP socket space. (3) `127.0.0.1` is only the server's own loopback. (4) Check whether the application is bound to the right UDP IP/port, whether datagrams reach the server, packet filtering rules, and the conditions under which the application sends a response.
