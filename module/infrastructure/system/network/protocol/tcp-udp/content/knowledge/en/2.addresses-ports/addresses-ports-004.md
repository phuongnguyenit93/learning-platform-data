# TCP and UDP Port Spaces Are Independent of Each Other

Some network services use the same port number for both TCP and UDP. For instance, DNS commonly receives queries on port 53 over UDP and also supports TCP on port 53; HTTP/3 uses QUIC over UDP port 443, whereas HTTP/1.1 and HTTP/2 typically use TCP port 443 when running HTTPS. This works because **the TCP port space and the UDP port space are separated by transport protocol**.

Therefore, saying a service runs on "port 443" does not provide enough information to identify a network endpoint. You need the transport protocol, IP address, and port. `TCP/443` and `UDP/443` are two distinct endpoints and can be handled by two different sockets—and even two different processes—on the same machine.

## 1. Ports Identify Applications at the Transport Layer

IP routes packets to a host. Once a packet arrives, the operating system still needs to determine which application or socket the data belongs to. TCP and UDP provide source and destination port numbers in their headers to carry out this delivery.

Each port field is 16 bits long, so it can represent values from 0 to 65535. A port number has no standalone global meaning. It is interpreted in the context of the transport protocol and IP address at one end of the communication. The IP header also indicates whether the packet carries TCP or UDP: IPv4 uses the Protocol field, while IPv6 uses the Next Header field.

A transport-layer endpoint is commonly described by the triple:

```text
transport protocol + IP address + port number
```

For example, `TCP + 192.0.2.10 + 443` describes the TCP port 443 endpoint on a machine with address `192.0.2.10`. The endpoint `UDP + 192.0.2.10 + 443` is a different endpoint even though the IP and port number are identical.

To describe a communication flow between two hosts, a five-value tuple (5-tuple) is commonly used:

1. Source IP address.
2. Source port.
3. Destination IP address.
4. Destination port.
5. Transport protocol, such as TCP or UDP.

The protocol is a necessary component of this identifier. If the protocol is omitted from the description, `192.0.2.10:443` still does not tell whether the packet belongs to TCP or UDP.

## 2. Why Can TCP/443 and UDP/443 Coexist?

The operating system manages sockets by socket type and protocol. TCP sockets and UDP sockets use different transport mechanisms, so a socket occupying TCP port 443 does not automatically occupy UDP port 443.

On the same host and same IP address, an application can bind a TCP socket to port 9000 while simultaneously binding another UDP socket to the very same port 9000. The operating system distinguishes the two sockets by protocol. Port-conflict rules normally apply between sockets of the same protocol and overlapping address scope; options like `SO_REUSEADDR` or `SO_REUSEPORT` can change how ports are shared in specific cases.

The following example illustrates creating two separate sockets on the same port number in Python:

```python
import socket

port = 9000

tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
tcp_socket.bind(("0.0.0.0", port))
tcp_socket.listen()

udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_socket.bind(("0.0.0.0", port))
```

Here `SOCK_STREAM` creates a TCP socket; `SOCK_DGRAM` creates a UDP socket. Both sockets share the wildcard bind address `0.0.0.0` and the same port number, yet they receive two different kinds of traffic. The example only illustrates the bind operation; a real server must also process incoming data on each socket.

This also means that a process calling `listen` on `TCP/9000` will not automatically receive datagrams sent to `UDP/9000`. To serve both protocols, a program must create and handle a socket for each protocol.

## 3. The Same Port Number Does Not Mean the Same Service

Port numbers are commonly used by convention so clients know where to send requests. However, a port is only part of a service's address; it does not confirm which actual application is running or which application protocol is supported.

| Endpoint | Usage Example | Meaning |
|---|---|---|
| UDP/53 | Standard DNS queries | Sends queries and receives DNS responses via UDP datagrams |
| TCP/53 | DNS requiring TCP connection exchange | Used for DNS zone transfers or cases where DNS requires TCP |
| TCP/443 | Common HTTPS with HTTP/1.1 or HTTP/2 | TLS typically runs over a TCP connection |
| UDP/443 | HTTP/3 over QUIC | QUIC runs over UDP and provides the necessary transport mechanisms itself |

For example, having `TCP/443` active on a server does not prove the server has enabled HTTP/3 on `UDP/443`. Similarly, opening `UDP/443` in a firewall does not by itself make an application support QUIC. The service must bind the appropriate socket, configure the application protocol, and handle that traffic.

DNS is a clear example of an application service using both TCP and UDP on the same port number. Standard DNS queries usually use UDP to avoid connection-setup overhead. TCP remains necessary for situations such as zone transfers and cases where the protocol requires or falls back to TCP. Therefore, permitting only `UDP/53` can prevent certain DNS operations from working.

## 4. Port Numbers Are Registered per Protocol

Both TCP and UDP port spaces have values `0–65535`, but service registration is tied to the transport protocol. IANA maintains the Service Name and Transport Protocol Port Number Registry, in which an entry is evaluated alongside its corresponding protocol. A service name or port number registered for TCP does not automatically have the same meaning or registration for UDP.

Port groups are commonly described as follows:

| Range | Common Name | Purpose |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Common services with widespread conventions |
| 1024–49151 | User / Registered Ports | Services registered for use by applications |
| 49152–65535 | Dynamic / Private Ports | Typically reserved for dynamic or private use |

Port 0 is reserved and not used as a regular service port. In socket APIs, an application can bind to port 0 to ask the OS to select an available ephemeral source port automatically. The actual ephemeral port range is configured by the operating system and may differ from the Dynamic/Private range in IANA's classification.

Clients typically use an ephemeral source port when opening a connection, whereas servers typically receive requests on a well-known service port. Source port selection is also evaluated per protocol; TCP and UDP can use the same source port number without making them the same flow.

## 5. Firewalls, NAT, and Network Rules Must Account for Protocol

Because TCP and UDP have independent port spaces, network rules must also specify the protocol. A rule allowing destination TCP port 443 does not mean destination UDP port 443 is allowed.

This applies to host firewalls, network firewalls, routers, NAT, and cloud security groups. When creating rules, check at minimum:

- Protocol: TCP or UDP.
- Source and destination IP addresses, if the rule restricts addresses.
- Source or destination port being applied.
- Traffic direction and connection state tracked by the firewall device.

NAT also maintains mappings per protocol. A mapping for `TCP/5000` does not automatically create a mapping for `UDP/5000`. When an application uses both TCP and UDP, NAT and firewall configurations must accommodate both types of traffic. If only one protocol is opened, the symptom may be that part of the functionality works while the rest fails.

## 6. Checking Each Port Space Separately

When checking a service, always state the protocol. Asking "is port 53 open?" lacks information; ask "does `TCP/53` accept connections?" or "does `UDP/53` receive and reply to datagrams?"

### On Linux

The following command lists listening or bound sockets along with protocol and process when privileges permit:

```bash
sudo ss -lntup
```

Key options include `-l` (listening or bound sockets), `-n` (numeric display), `-t` (TCP), `-u` (UDP), and `-p` (process). To focus on port 443, you can use:

```bash
sudo ss -lntp 'sport = :443'
sudo ss -lnup 'sport = :443'
```

The two commands separate TCP and UDP for easy comparison. With UDP, socket state is not like TCP's `LISTEN` state; a UDP socket is typically bound to a port to receive datagrams.

### On Windows

PowerShell has separate commands for TCP and UDP:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object LocalPort -eq 443

Get-NetUDPEndpoint -LocalPort 443
```

`Get-NetTCPConnection` displays TCP connections and their states. `Get-NetUDPEndpoint` lists bound UDP endpoints. You can use `netstat -ano -p tcp` and `netstat -ano -p udp` to inspect each protocol separately; the PID column helps associate a socket with a process.

### When Testing from Another Machine

For TCP, a connection test can observe the TCP handshake:

```bash
nmap -sT -p 443 example.com
```

For UDP, you can use:

```bash
nmap -sU -p 443 example.com
```

Interpreting UDP results requires caution. Many UDP services do not reply to invalid probe data; filtering devices can also drop packets without sending any notification. Therefore, a tool may report `open|filtered`, meaning it cannot distinguish between an open port that stays silent and filtered packets. You cannot deduce UDP status solely from the lack of a reply.

In Wireshark, use the filters `tcp.port == 443` and `udp.port == 443` to inspect the two protocols separately. You can combine conditions, such as `tcp.port == 53 || udp.port == 53`, to compare DNS traffic across both. When analyzing, check source/destination addresses, ports, protocol, and packet payload rather than just looking at the port number.

## 7. Common Misconceptions

**"Port 443 is open" means HTTPS works.** Not necessarily. You must determine whether it is `TCP/443` or `UDP/443`, whether a matching process is bound, whether the firewall permits traffic, and whether the application actually serves HTTPS or HTTP/3.

**If a process occupies `TCP/9000`, no one can use `UDP/9000`.** Incorrect. Two sockets belonging to different protocols can bind the same port number on the same IP address. Conflicts depend on both protocol and address scope.

**If TCP and UDP share the same port number, data arrives at the same socket.** Incorrect. The operating system classifies packets by protocol before delivering them to the matching socket. `TCP/53` is handled by a TCP socket; `UDP/53` is handled by a UDP socket.

**UDP has no `LISTEN` state, so UDP ports cannot be checked.** Incorrect. Bound UDP sockets can be inspected with `ss`, `Get-NetUDPEndpoint`, or equivalent tools. However, a bound socket does not prove the application will reply to every datagram it receives.

**You only need to check the port number, not the protocol.** Incorrect. Application configuration, firewalls, NAT, testing tools, and packet captures must all distinguish TCP from UDP. Writing the full form `TCP/443` or `UDP/443` helps prevent misdiagnosis.

## 8. Recording and Diagnosing Accurately

When writing operations documentation or incident reports, record endpoints in a format that includes the protocol, such as `TCP 192.0.2.10:443` or `UDP 192.0.2.10:443`. When testing a service that uses both protocols, run tests and check logs separately for each socket. Then cross-reference with firewalls, NAT, and packet captures to confirm whether packets reach the right endpoint.

Remember that a port number is part of a transport-layer identifier. TCP and UDP have independent port spaces; the same port number can represent two separate endpoints with different sockets, behaviors, and network rules. Only when the protocol, IP address, and port number are all specified can you accurately describe the service under investigation.
