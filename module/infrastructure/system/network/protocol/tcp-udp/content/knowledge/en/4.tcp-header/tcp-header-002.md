# Source Port and Destination Port in the TCP Header

When a client opens a connection to a web server, TCP needs to know which endpoint the data came from and which service at the other end it should be delivered to. The **Source Port** and **Destination Port** fields in the TCP header carry that information. Each field is 16 bits long, allowing port numbers from 0 to 65535.

The two port fields are always interpreted according to the direction of each individual TCP segment. A segment traveling from client to server typically has the client's ephemeral source port and the server's service destination port. A response segment traveling in the reverse direction swaps the address and port roles. The operating system combines IP addresses, ports, and connection state to deliver segments to the correct socket.

## 1. Position of the Two Port Fields in the TCP Header

The TCP header has a minimum length of 20 bytes and can be longer when it contains TCP options. The two port fields occupy the first four bytes:

```text
  0               15 16              31
 +------------------+------------------+
 | Source Port (16) | Destination Port (16) |
 +------------------+------------------+
 |       Sequence Number (32 bits)     |
 +-------------------------------------+
 |    Acknowledgment Number (32 bits)  |
 +-------------------------------------+
 | Control fields, Window,             |
 | Checksum, Urgent Pointer, Options...|
 +-------------------------------------+
```

Each port field is an unsigned 16-bit integer. Bytes in the header are transmitted in **network byte order** (big-endian), meaning the most significant byte appears first. When reading a packet capture, analysis tools usually have already converted the two bytes into a readable decimal number.

These two fields do not contain application names, IP addresses, or authentication details. They only provide transport-layer port numbers. The IP header carries the source and destination IP addresses; the TCP header carries the source and destination ports. Combining both layers describes the two communication endpoints.

## 2. What Do Source Port and Destination Port Mean?

**Source Port** indicates the port on the side sending the segment. **Destination Port** indicates the port on the side receiving the segment. "Source" and "destination" are determined by the direction of the segment being inspected, not a fixed role of a host across the entire session.

For example, client `192.0.2.10` opens an HTTPS connection to server `198.51.100.20`. The client's operating system selects an ephemeral source port `51514`, while the HTTPS service on the server accepts connections on TCP/443:

```text
Client                                          Server
192.0.2.10:51514  -------------------------->  198.51.100.20:443
Source Port: 51514                              Destination Port: 443
Destination Port: 443                           Source Port: 51514 (when replying)
```

When the client sends `SYN`, the segment has:

| Field | Value |
|---|---|
| Source IP | `192.0.2.10` |
| TCP Source Port | `51514` |
| Destination IP | `198.51.100.20` |
| TCP Destination Port | `443` |
| TCP Flags | `SYN` |

When the server sends `SYN-ACK`, the communication direction reverses:

| Field | Value |
|---|---|
| Source IP | `198.51.100.20` |
| TCP Source Port | `443` |
| Destination IP | `192.0.2.10` |
| TCP Destination Port | `51514` |
| TCP Flags | `SYN`, `ACK` |

Therefore, you should not assume that the source port is always the client port or that the destination port is always the server port. That is only the common case when observing the connection-opening segment from client to server. In response segments, the roles of the two fields swap.

## 3. Service Ports and Ephemeral Ports

A server typically binds a socket to a well-known port so clients can locate the service. Some familiar examples:

| Service | Common TCP port | Notes |
|---|---:|---|
| SSH | 22 | Remote shell access |
| HTTP | 80 | Unencrypted web at the HTTP layer |
| HTTPS | 443 | HTTPS is common over TCP; HTTP/3 uses QUIC over UDP/443 |
| DNS | 53 | DNS can use both UDP and TCP |
| SMTP submission | 587 | Sending mail from an application or client to a mail server |

These numbers are common conventions, not proof that a service is active. Administrators can configure an application to use a different port; a port may also have no process listening on it.

A client usually does not need a fixed port to initiate a connection. The operating system allocates an available **ephemeral port** from the dynamic port range configured on the host. The example `51514` in the previous section is purely illustrative. Ephemeral port ranges differ across operating systems and can be changed by administrators.

Port ranges are classified by IANA as follows:

| Range | Name | General purpose |
|---|---|---|
| 0–1023 | System / Well-Known Ports | System services and common services |
| 1024–49151 | User / Registered Ports | Ports registered for applications and services |
| 49152–65535 | Dynamic / Private Ports | Commonly used for dynamic allocation or private purposes |

Port 0 is reserved; in socket APIs, binding to port 0 typically asks the operating system to choose an available port. Actual ephemeral ranges do not necessarily match IANA's Dynamic/Private range exactly. Therefore, you should not infer that a port is definitely an ephemeral port solely from its number.

## 4. How the Operating System Uses Ports to Demultiplex Connections

On a server, a program typically creates a TCP socket, binds it to an IP address and service port, and calls `listen` to wait for connections. When an incoming connection arrives, `accept` returns an established socket for that client. The listening socket continues accepting new connection requests.

A server can serve multiple clients on the same TCP/443 port because each connection is distinguished by both endpoints' details. For example:

| Connection | Client endpoint | Server endpoint |
|---|---|---|
| A | `192.0.2.10:51514` | `198.51.100.20:443` |
| B | `192.0.2.11:51514` | `198.51.100.20:443` |
| C | `192.0.2.10:51515` | `198.51.100.20:443` |

All three connections can share destination port 443 yet remain distinct because either the source address or the source port differs. The kernel uses the addresses and ports at both ends together with the TCP protocol to identify the socket of an established connection. When the server sends data back to a client, it uses the client endpoint's address and port as the destination.

A complete way to describe a TCP flow is the **5-tuple**:

1. Source IP address.
2. Source port.
3. Destination IP address.
4. Destination port.
5. Transport protocol (`TCP` in this case).

Within TCP, the four address/port values at both ends are commonly called the connection's 4-tuple; adding the protocol makes it a 5-tuple to distinguish it from UDP or other transport protocols. The destination port number alone is not enough to uniquely identify a connection.

## 5. NAT Can Change Source Port or Destination Port

In networks with NAT/PAT, an intermediate device may translate IP addresses and sometimes port numbers so multiple internal hosts can share one public IP address. For example:

```text
Before NAT:
192.168.1.25:51514  ->  198.51.100.20:443

After NAT:
203.0.113.8:62001  ->  198.51.100.20:443
```

The server sees the connection arriving from `203.0.113.8:62001`. The NAT device maintains a mapping table to translate response segments back to the internal host `192.168.1.25:51514`. The source port may be preserved if there is no conflict, or changed to another value as in the example.

When NAT modifies an IP address or port field, it must also update the TCP checksum accordingly because the TCP checksum covers the entire TCP segment (header and data) along with a pseudo-header containing the source and destination IP addresses. As a result, a packet capture on the internal host and a packet capture outside the NAT may show different source ports while still belonging to the same connection.

NAT does not alter the fundamental meaning of the two fields: Source Port is still the source port in the segment at the observation point, and Destination Port is still the destination port at the observation point. When correlating logs and packet captures, always record whether the capture point is before or after NAT.

## 6. Reading Ports in Wireshark and tcpdump

When investigating a connection, record both the IP addresses and ports at both ends. In Wireshark, the following display filters are commonly useful:

| Filter | Meaning |
|---|---|
| `tcp.srcport == 51514` | Segments with TCP source port 51514 |
| `tcp.dstport == 443` | Segments with TCP destination port 443 |
| `tcp.port == 443` | Segments with either TCP source port or destination port equal to 443 |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Connection-opening SYN segments, excluding SYN-ACK |
| `ip.addr == 198.51.100.20 && tcp.port == 443` | TCP segments where one side is the example server and one side uses port 443 |

To view an entire specific exchange, select a packet belonging to the connection and use Follow TCP Stream. Wireshark groups segments by TCP stream, allowing you to observe both directions even though Source Port and Destination Port swap in response segments.

On Linux, `tcpdump` can filter by host and port:

```bash
sudo tcpdump -nn -i any 'tcp and host 198.51.100.20 and port 443'
```

The `-nn` option keeps addresses and ports in numeric form to avoid service-name resolution. The expression `port 443` matches when either the source port or destination port is 443; if you only want one direction, use `src port 51514` or `dst port 443` combined with the appropriate address.

On a Linux host, you can inspect active TCP sockets with:

```bash
ss -tnp
ss -ltnp 'sport = :443'
```

The first command shows TCP connections with addresses and ports at both ends; the second filters for TCP sockets listening on local port 443. On Windows PowerShell:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetTCPConnection -State Listen -LocalPort 443
```

In the Windows output, `LocalPort` is the port on the machine running the command; `RemotePort` is the port on the remote side. On a client, LocalPort is usually ephemeral and RemotePort is usually the service port. On a server, an established connection has LocalPort as the service port and RemotePort as the client port.

## 7. Diagnostic Workflow When a TCP Connection Fails to Reach the Right Service

When a client cannot connect, check in order to determine whether the issue lies in the address, port, or service:

1. **Identify the expected endpoint:** note the server IP address and TCP service port. Confirm the application is using TCP; the same port number on UDP does not prove a TCP service exists.
2. **Check whether the server is bound/listening properly:** use `ss -ltnp` on Linux or `Get-NetTCPConnection -State Listen` on Windows. Check whether the bind address is `0.0.0.0`, `::`, or a specific IP; a service bound only to loopback will not accept connections from other hosts.
3. **Test connectivity from the client:** use `Test-NetConnection <host> -Port 443` on Windows or `nc -vz <host> 443` on systems with netcat. This is a TCP test, not an HTTPS content check.
4. **Capture packets at both ends:** see whether SYN reaches the server, whether SYN-ACK is sent back, and whether the response segment returns to the client. Check both source and destination ports in each direction.
5. **Review NAT and firewalls:** verify rules allow the right TCP protocol, addresses, and ports. Check NAT tables to see whether ports are being translated.
6. **Inspect the application layer after TCP connects:** if the TCP handshake succeeds but the application still fails, inspect TLS, HTTP, authentication, proxies, and service logs.

Some common symptoms:

- **SYN sent to the right IP but wrong Destination Port:** the client may be using the wrong port or an incorrect URL/endpoint configuration.
- **SYN reaches the server but no socket is listening:** the server may send RST or refuse the connection depending on system state and policy.
- **SYN does not appear on the server:** inspect routing paths, firewalls, NAT, and capture points to find where the packet is dropped.
- **SYN-ACK leaves the server but does not reach the client:** check the return path, NAT state, and reverse-direction filtering policies.
- **Ports in logs differ from ports in packet captures:** determine where logging/capturing occurs relative to NAT, proxies, or load balancers; these devices may terminate or originate new TCP connections.

## 8. Misconceptions to Avoid

**"The source port is always a random client port."** Not necessarily. Clients are usually assigned an ephemeral port by the OS, but an application can bind a specific source port. A segment from the server responding also uses the service port as its Source Port.

**"The destination port is the unique identifier of a connection."** Incorrect. Multiple clients can connect to the same service port on a server. You need the IP addresses and ports of both ends, along with the protocol, to distinguish connections.

**"Port 443 definitely means HTTPS."** Incorrect. Ports are conventions. To confirm the application protocol, you must inspect the exchanged content, service configuration, or the TLS/HTTP process. TCP/443 and UDP/443 are also two distinct transport endpoints.

**"Source port and destination port stay the same throughout the session."** Incorrect when segment direction reverses. Response segments swap source and destination IP addresses and ports. NAT or proxies can also alter the observed endpoints.

**"Seeing a port in LISTEN means other hosts can definitely reach it."** Incorrect. A socket may be bound only to loopback or a specific interface; firewalls, routing, NAT, and network policies can still block access.

## 9. Endpoint Recording Conventions

When writing logs, configuring firewalls, or reporting incidents, record the full protocol, IP addresses, and ports at both ends. For example:

```text
TCP 192.0.2.10:51514 -> 198.51.100.20:443
```

This notation reflects the direction of the observed segment. When reading a response segment, write it in the reverse direction. If NAT or a proxy is involved, also note the observation point so others can correlate the same session across different network segments.

The Source Port and Destination Port fields form the very first part of the TCP header, but they only make sense in the context of IP addresses and transmission direction. Understanding how source ports, destination ports, listening sockets, and the 4-tuple work together helps you read packet captures accurately and isolate connectivity issues faster.