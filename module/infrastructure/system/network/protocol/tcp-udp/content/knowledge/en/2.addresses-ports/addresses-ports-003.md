# Well-Known Ports, Registered Ports, and Ephemeral Ports

In the `NETWORK_PROTOCOL_TCP_UDP` module, we study how TCP transfers a connection-oriented byte stream and how UDP sends independent datagrams. The two protocols have different trade-offs in ordering, reliability, and latency: TCP establishes a connection, uses ACKs and retransmits data when needed, and includes flow control and congestion control mechanisms; UDP keeps transport lightweight and lets the application decide whether to add those mechanisms itself. Regardless of the protocol used, the operating system still needs a way to determine which process or service incoming data belongs to. **Ports** handle part of that job.

This lesson explains well-known, registered, and ephemeral port ranges; how to read an IP address–port pair; and how to inspect ports when diagnosing TCP/UDP connectivity.

## 1. What Is a Port and What Is It Used For?

An IP address locates a network interface on a server or device. A port helps the transport layer deliver data to the right application socket on that device. In TCP and UDP, a port number is 16 bits long, giving values from `0` to `65535`.

A TCP or UDP packet has a source port and a destination port:

- **Source port:** usually identifies the sending socket. For client-initiated connections, the operating system typically selects an ephemeral port automatically.
- **Destination port:** usually identifies the service or socket the receiving side wants to reach. For example, a web server typically accepts HTTPS on TCP port `443`.

For example, when a browser opens an HTTPS connection to server `203.0.113.20`, a connection might use the following information:

```text
Client:   192.0.2.10:53124
Server:   203.0.113.20:443
Protocol: TCP

Outbound: 192.0.2.10:53124  -> 203.0.113.20:443
Inbound:  203.0.113.20:443 -> 192.0.2.10:53124
```

`53124` is an example of a client's ephemeral source port; `443` is the destination port commonly used by HTTPS. Combining IP address and port distinguishes communicating endpoints.

### TCP Ports and UDP Ports Are Two Separate Spaces

Both TCP and UDP have 16-bit port fields, but a port number is evaluated together with the transport protocol. Therefore, TCP `443` and UDP `443` are two different endpoints. One machine can simultaneously provide HTTPS over TCP `443` and HTTP/3 via QUIC over UDP `443`, provided the corresponding applications and socket configurations allow it.

When troubleshooting, do not simply write "port 443 is open." Specify **TCP or UDP**, which destination address, and from which network you are testing. A firewall might allow TCP `443` while blocking UDP `443`.

## 2. Three Port Ranges Under IANA Conventions

IANA divides the TCP/UDP port number space into three main ranges. This is an allocation and registration convention; it helps developers, administrators, and network tools use port numbers consistently.

| Port Range | Common Name | Purpose |
|---|---|---|
| `0–1023` | System Ports, commonly called well-known ports | Common services and protocols with widely known port numbers. |
| `1024–49151` | User Ports, commonly called registered ports | Applications or services registered with IANA to avoid port-name conflicts in the ecosystem. |
| `49152–65535` | Dynamic/Private Ports, often called ephemeral ports in many documents | Range reserved for dynamic allocation or private use; commonly used as client-side ephemeral ports. |

### 2.1. System Ports (0–1023)

This group contains many familiar ports such as HTTP `80`, HTTPS `443`, DNS `53`, and SSH `22`. Seeing a service listening on one of these ports lets us form an initial hypothesis about what kind of service is running.

Number `0` has a special position and is reserved; normal applications do not configure a network service to listen as a regular service port on port `0`. In many socket APIs, requesting to bind to port `0` asks the operating system to choose an available port automatically.

### 2.2. Registered Ports (1024–49151)

Vendors can register a port in this range for their application or protocol. Common examples are MySQL TCP `3306` and PostgreSQL TCP `5432`. Registration helps reduce the risk of multiple independent applications choosing the same port number for different purposes.

"Registered" does not mean every machine must run that service on that port, nor does it mean the port is always open. Administrators can configure an application to use another port; a machine without the corresponding application installed will have no listening process.

### 2.3. Ephemeral Ports (Dynamic/Ephemeral)

When a client actively connects to a server, it usually needs a source port to distinguish the communication session. The operating system can automatically assign a free port within the configured ephemeral port range.

For example, a browser can open multiple simultaneous connections to the same HTTPS server. Those connections may share the destination IP address and port `443`, while using different source ports:

```text
192.0.2.10:53124 -> 203.0.113.20:443  TCP
192.0.2.10:53125 -> 203.0.113.20:443  TCP
192.0.2.10:53126 -> 203.0.113.20:443  TCP
```

Thanks to this, the operating system can match returning data to the right socket and initiated connection. The actual ephemeral port range is determined by the operating system and configuration; not every OS always uses `49152–65535`. Therefore, the IANA range is a reference convention, whereas when analyzing a real machine you should check its active configuration.

## 3. Common Ports to Recognize

The following table lists ports frequently encountered when learning and operating networks. These are default or common values; applications can be configured to use different ports. The protocol column is especially important because the same port number can behave differently between TCP and UDP.

| Port | Transport Protocol | Common Service / Purpose |
|---:|---|---|
| `20`, `21` | TCP | FTP: data and control ports in traditional implementations. |
| `22` | TCP | SSH: remote command-line access and secure file transfer over SSH. |
| `23` | TCP | Telnet: remote command-line access; unencrypted, so unsuitable for administration over untrusted networks. |
| `25` | TCP | SMTP: mail transfer between mail servers. |
| `53` | UDP and TCP | DNS: domain name resolution; DNS commonly uses UDP for standard queries and also needs TCP support for cases such as truncated responses or zone transfers. |
| `67`, `68` | UDP | DHCP: exchanges between DHCP server and client to assign network configuration. |
| `69` | UDP | TFTP: simple file transfer, commonly seen in some boot environments or network devices. |
| `80` | TCP | HTTP: unencrypted web traffic in traditional deployments. |
| `110` | TCP | POP3: email retrieval. |
| `123` | UDP | NTP: time synchronization. |
| `143` | TCP | IMAP: accessing and managing email on a server. |
| `161`, `162` | UDP | SNMP: querying/managing devices and receiving notifications (trap/inform). |
| `389` | TCP (common) | LDAP: querying and managing directories. |
| `443` | TCP and UDP | TCP is commonly used for HTTPS; UDP is commonly used for QUIC, the foundation of HTTP/3. |
| `445` | TCP | SMB: file and printer sharing in many Windows networks. |
| `465` | TCP | SMTP submission with implicit TLS in common configurations. |
| `587` | TCP | SMTP message submission, typically starting as a plain connection and upgrading to TLS via STARTTLS. |
| `993`, `995` | TCP | IMAP over TLS and POP3 over TLS. |
| `3306` | TCP | MySQL. |
| `3389` | TCP and UDP | Remote Desktop Protocol (RDP), depending on features and configuration. |
| `5432` | TCP | PostgreSQL. |

Some easy-to-confuse points:

- DNS does not use only UDP. Allowing only UDP `53` while blocking TCP `53` can still cause some DNS operations to fail.
- HTTPS is commonly associated with TCP `443`, while HTTP/3 runs via QUIC over UDP `443`. Testing one protocol does not prove the other works.
- Ports `25`, `465`, and `587` all relate to SMTP but serve different types of mail exchange. Do not treat them as completely interchangeable ports.
- Default ports are only clues. To know exactly which service is running, inspect the process, configuration, or traffic contents.

## 4. Sockets, Listening Ports, and a Connection

A socket is the communication endpoint an application uses to send or receive data over a network. When a server starts a service, the application usually creates a socket and binds it to an IP address and port, then puts a TCP socket into a listening state or prepares to receive UDP datagrams.

With TCP, a connection is distinguished by the combination of protocol and four values:

```text
source IP address, source port,
destination IP address, destination port
```

For example:

```text
TCP 192.0.2.10:53124 -> 203.0.113.20:443
TCP 192.0.2.11:53124 -> 203.0.113.20:443
TCP 192.0.2.10:53125 -> 203.0.113.20:443
```

The three connections above are distinct even though all go to server `203.0.113.20` and port `443`. Thus, one server can serve many clients concurrently on the same listening port. The listening socket receives new connection requests; the operating system creates or manages a corresponding connected socket for each session.

UDP does not establish a connection via a TCP handshake. Applications send and receive individual datagrams through a UDP socket. One UDP socket can receive datagrams from many different sender addresses, depending on how it is bound and configured. Although UDP has no connection state like TCP, the destination port still helps the OS deliver datagrams to the appropriate socket.

### Distinguishing a Listening Port from an Ephemeral Port

Suppose a computer opens a browser to visit a website:

1. The browser asks the OS to create a TCP socket and connect to the server's address at port `443`.
2. The OS picks an ephemeral source port, for example `53124`.
3. The server receives the request on its listening socket on TCP `443`.
4. When the reply returns to `192.0.2.10:53124`, the OS delivers the data to the browser's socket.

In this situation, `443` is the server-side service port; `53124` is the client-side source port. Their roles are determined by each direction of communication, not because a port number inherently carries a "server" or "client" property.

## 5. Ports, NAT, and Firewalls

NAT (Network Address Translation) can change IP addresses and sometimes port numbers as traffic passes through a router. For example, multiple devices on a private network access the Internet simultaneously; the router uses address/port mappings to distinguish flows and return reply packets to the right device. Consequently, the source port seen on the Internet may differ from the source port on the client.

Port forwarding is a configuration on a router or firewall that forwards traffic arriving at an external port to an internal IP address and port. For example, TCP traffic arriving at public port `443` can be forwarded to internal web server `10.0.0.20:8443`.

Firewalls typically inspect the protocol, source/destination IP addresses, and source/destination ports to decide whether to allow or block traffic. A rule permitting TCP `443` does not automatically permit UDP `443`. When troubleshooting, identify the connection direction and the rules applicable to each protocol.

A port number is not an authentication or encryption mechanism. A service running on a less common port can still be discovered; changing default ports may reduce some simple automated scanning traffic, but it does not replace security updates, strong authentication, encryption, and access restrictions.

## 6. Hands-On Port Checking

When an application fails to connect, check in order: whether the service is running, whether it is listening on the right address/port, whether the client can reach the port over the network, and whether the traffic uses the right protocol.

### 6.1. Viewing Listening Ports on Linux

```bash
# List listening TCP/UDP sockets and processes (may require sudo)
sudo ss -lntup

# Filter TCP sockets listening on port 443
sudo ss -lntp 'sport = :443'

# View listening UDP sockets
sudo ss -lnup
```

Common `ss` options:

- `-l`: display only listening sockets.
- `-n`: display port numbers and addresses numerically without service-name lookups.
- `-t`: filter TCP.
- `-u`: filter UDP.
- `-p`: show the process owning the socket if privileges permit.

On systems with `lsof`, you can check which process holds TCP port `443`:

```bash
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

### 6.2. Checking from a Windows Machine

```powershell
# List TCP endpoints in Listen state
Get-NetTCPConnection -State Listen

# List UDP endpoints
Get-NetUDPEndpoint

# Test establishing a TCP connection to a specific host and port
Test-NetConnection example.com -Port 443
```

`Test-NetConnection -Port` checks TCP connectivity. A successful result does not prove HTTP/HTTPS works properly at the application layer, and this command does not test UDP send/receive capability.

### 6.3. Testing Services and Observing Packets

For DNS, you can send a query with `dig`:

```bash
dig @1.1.1.1 example.com A
```

The command above usually sends a DNS query over UDP. To instruct `dig` to use TCP:

```bash
dig +tcp @1.1.1.1 example.com A
```

To test opening a TCP connection to an HTTPS port:

```bash
nc -vz example.com 443
```

`nc -vz` checks establishing a TCP connection to the destination port; it does not verify TLS certificates, HTTP content, or UDP functionality.

You can use `tcpdump` to observe traffic arriving at or passing through port `443`:

```bash
sudo tcpdump -ni any 'tcp port 443 or udp port 443'
```

In Wireshark, you can filter:

```text
tcp.port == 443
udp.port == 443
dns
```

When analyzing packets, read the IP addresses, source port, destination port, and protocol together. For example, seeing many packets from high client source ports to TCP `443` likely indicates HTTPS connections. Seeing UDP `443` could indicate QUIC/HTTP/3; inspect further packet details to confirm.

## 7. Workflow for Diagnosing an Unreachable Port

Suppose a client cannot open a web application on `app.example.com:443`:

1. **Confirm the exact destination:** check which IP address the domain resolves to; ensure you are testing the right server and environment.
2. **Identify the protocol:** is the application using TCP `443`, UDP `443`, or both? Do not infer UDP works solely from a TCP test result.
3. **Check the server:** confirm the process is running and has a listening socket on the expected address/port. A service bound only to `127.0.0.1` is reachable from the server itself but will not accept connections from other hosts.
4. **Check the network path:** check host firewall rules, network firewalls, NAT, and port forwarding. Verify both outbound and return paths.
5. **Observe packets:** use Wireshark or `tcpdump` to determine whether `SYN` reaches the server, whether the server returns `SYN-ACK`, or whether UDP datagrams get responses.
6. **Check the application layer:** if TCP connects, proceed to check TLS, certificates, hostnames, HTTP, and application logs. A successful TCP connection only confirms part of the path.

Some common symptoms:

| Observation | Possibilities to Check |
|---|---|
| No process listening on the destination port | Service is not running, configured with the wrong port, or bound only to loopback. |
| `SYN` leaves the client but does not appear at the server | Routing, ACLs, or a firewall in between may be blocking it. |
| Server receives `SYN` but does not reply | Host firewall, filtering policy, or a network stack issue. |
| Server returns `RST` | No matching TCP socket is listening, or an intermediate device actively rejected it. |
| TCP handshake succeeds but browser reports a TLS/HTTP error | Check TLS, certificates, web server configuration, and the application. |
| DNS fails only on large responses or certain queries | Check both UDP `53` and TCP `53`, response sizes, and the DNS path. |

With TCP, the three-way handshake (`SYN`, `SYN-ACK`, `ACK`) indicates both sides have established connection state. Afterward, ACKs, retransmissions, flow control, and congestion control support reliable byte-stream delivery. With UDP, there is no TCP handshake; seeing no response may mean the application did not reply, the port is unhandled, or packets were filtered. A single TCP test cannot determine UDP status.

## 8. Key Takeaways

- A port is a 16-bit number in TCP or UDP that helps the operating system deliver data to the appropriate socket.
- The three IANA ranges are `0–1023` (System), `1024–49151` (User/Registered), and `49152–65535` (Dynamic/Private).
- Servers typically listen on a service port; clients typically use an ephemeral source port assigned by the operating system.
- TCP and UDP have separate port spaces. Always specify the protocol when describing or testing a port.
- Common ports are useful conventions for identifying services, not definitive proof of which application is running.
- Sockets, NAT, firewalls, and packet analysis tools help trace the path from source port to destination port.
- When troubleshooting, check the address, protocol, listening port, filtering policies, and application-layer responses.

Understanding ports and sockets enables you to read a TCP/UDP session from source address to destination address, recognize common services, and narrow down causes when network connections fail.
