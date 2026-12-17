# How IP Addresses and Port Numbers Identify Endpoints

When an application sends data over a network, the operating system needs to know which host or network interface the data must go to, and then which process on the destination host should receive it. Two network layers handle two different parts of this work:

- **The IP address** helps route packets to a reachable network interface.
- **The port number** helps the transport layer deliver data to the correct application socket on that interface.

Therefore, to describe an application endpoint, we typically need at least **the IP address, transport protocol, and port number**. An IP address alone is usually not enough to identify a service; a port number alone is also not enough to identify the destination host.

After this lesson, you will be able to explain the roles of IPs and ports, read a source/destination address pair in a packet, distinguish TCP sockets from UDP sockets, and use basic network tools to find the cause when a service cannot be reached.

## 1. Where Does an IP Address Identify a Network Interface?

IP is a **network layer** protocol. An IP address is a logical address assigned to a network interface, such as an Ethernet card, Wi-Fi adapter, or a virtual interface of a virtual machine or container. Routers read the destination IP address to decide which path to forward the packet along.

A machine can have multiple interfaces and multiple IP addresses at the same time. For example, a computer may have one address on Wi-Fi, one address on a VPN network, and a loopback address. Therefore, saying "the machine's IP" is sometimes not precise enough; you need to know which interface the address belongs to and from where it can be routed.

### IPv4 and IPv6

**IPv4** uses 32-bit addresses, typically written as four decimal numbers separated by dots. For example:

~~~text
192.168.1.25
203.0.113.18
~~~

**IPv6** uses 128-bit addresses, written as groups of hexadecimal digits separated by colons. Consecutive groups of zeros can be compressed according to IPv6 rules. For example:

~~~text
2001:db8:12:34::25
fe80::a4b2:19ff:fe21:7788
~~~

The `2001:db8::/32` range is reserved for documentation and examples. Addresses in this range are not public Internet addresses for real services.

### Common Address Types

| Address Type | Examples | Meaning |
|---|---|---|
| Private IPv4 | 10.0.0.8, 172.16.4.2, 192.168.1.25 | Used in internal networks; not directly routed on the public Internet. |
| IPv4 Loopback | 127.0.0.1 | Sends data back to the same host running the application. |
| IPv6 Loopback | ::1 | The IPv6 equivalent of IPv4 loopback. |
| IPv4 Unspecified | 0.0.0.0 | Commonly used when binding to listen on all local IPv4 interfaces; not a normal destination host address. |
| IPv6 Unspecified | :: | Commonly used to bind on all local IPv6 interfaces. |
| IPv6 Link-local | fe80::/10 | Meaningful on the same network link; routers do not forward this address type to other links. |

The three commonly used private IPv4 ranges are `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. A private address can appear in many different home or office networks. Therefore, merely seeing `192.168.1.25` does not mean it is the same device everywhere.

The loopback address is useful when testing a service directly on the host running it. If a program only binds to `127.0.0.1`, another machine on the LAN cannot access the program via that host's Wi-Fi address. Similarly, `0.0.0.0` is a bind address representing all local IPv4 interfaces; you should not enter `0.0.0.0` as a remote server address in a browser or client application.

## 2. How Does a Port Number Determine Which Application Receives Data?

IP brings the packet to the right host or network interface. On the destination host, a question remains: which application does the data belong to? The transport layer solves this with port numbers.

Both TCP and UDP have source port and destination port fields. Each port number is a 16-bit value, so it can represent values from 0 to 65535. A port number belongs to a **transport protocol**; TCP port 443 and UDP port 443 are two different endpoints and can be used independently.

Some familiar service ports:

| Transport Protocol | Port | Common Service |
|---|---:|---|
| TCP | 22 | SSH |
| TCP | 80 | HTTP |
| TCP | 443 | HTTPS |
| UDP and TCP | 53 | DNS |
| UDP | 123 | NTP |
| UDP | 443 | Can be used for HTTP/3 over QUIC |

These are common conventions, not a guarantee that every host using that port is running the corresponding service. A service can be configured to use another port; a port may also have no process listening on it.

### Port Number Ranges

IANA divides port numbers into three main registration ranges:

| Range | Common Name | Purpose |
|---|---|---|
| 0–1023 | System / well-known ports | Common system services. |
| 1024–49151 | User / registered ports | Registered services or those used by applications. |
| 49152–65535 | Dynamic / private ports | Commonly used as ephemeral ports on the client side. |

The operating system usually automatically chooses an **ephemeral port** for a client connection when the application does not request a specific source port. The actual ephemeral range can be configured differently across operating systems and environments; do not assume every host always uses the exact same range.

Port 0 has a special meaning in some bind APIs: the application asks the operating system to choose an available port. After binding succeeds, the application can query the actual assigned port. Port 0 is not a normal choice for a client connecting to a remote service.

## 3. How Are Endpoints, Sockets, and Connections Represented?

A **socket** is the communication endpoint that an application uses to send or receive data over a network. When creating a socket, the application chooses an address family (IPv4 or IPv6) and a transport protocol (TCP or UDP). When binding a socket, the application associates the socket with a local IP address and port number.

You can visualize a transport endpoint as follows:

~~~text
Protocol + IP address  + port number
TCP      + 192.0.2.10  + 53024
UDP      + 192.0.2.10  + 53024
~~~

The two lines above are two different socket endpoints because the protocols differ, even though the IP and port number are identical.

### Server Side and Client Side

A server typically binds to a well-known port so clients can find it. For example, a web server may listen on TCP port 443. Clients typically do not need to choose a fixed source port; the operating system assigns an ephemeral port, such as 53024.

~~~text
Client                                      Server
192.0.2.10:53024  ---- TCP port 443 ---->  198.51.100.20:443
      source IP       protocol, data       destination IP
      source port                          destination port
~~~

The addresses `192.0.2.0/24` and `198.51.100.0/24` in this example belong to ranges reserved for documentation. They help illustrate the structure without pointing to a real server.

The server knows which address and port the listening socket is bound to. With TCP, after a successful handshake, the operating system creates state for the specific connection. One server can serve many clients simultaneously on the same destination port because each connection is distinguished by the endpoint information on both sides.

### Tuple Identifying a Network Flow

A TCP flow is typically identified by a **5-tuple**:

1. Transport protocol, for example TCP.
2. Source IP address.
3. Source port number.
4. Destination IP address.
5. Destination port number.

For example:

~~~text
TCP, 192.0.2.10, 53024, 198.51.100.20, 443
~~~

Another client can connect to the same server endpoint `198.51.100.20:443` while using a different source address or source port. Thus, the two connections remain distinguishable. The reverse direction of traffic has the source and destination pairs swapped.

For UDP, each datagram also carries source/destination IP and port information. UDP does not establish a reliable connection using a handshake like TCP; a UDP socket can receive datagrams from many source addresses. An application can still call the `connect` API on a UDP socket to set a default peer and filter senders, but that operation does not perform a handshake or provide delivery guarantees at the UDP layer.

### How Do TCP and UDP Use Ports?

- **TCP** provides a connection-oriented byte stream. Both sides perform a handshake to establish a connection; TCP uses sequence numbers, ACKs, and retransmission to support reliable, in-order data delivery. The connection is bound to the source/destination endpoint pair and TCP state.
- **UDP** sends independent datagrams, preserves the message boundaries of each datagram, and does not itself provide ACKs, retransmission, or ordering guarantees. The application must handle those requirements itself if needed.

A port only helps deliver data to the appropriate socket. It does not by itself make UDP reliable, nor does it indicate whether the application is processing data properly. A UDP packet arriving at the right port can still be ignored by the application or receive no response.

## 4. Why Can Addresses and Ports Change Along the Path?

In home networks and many enterprise networks, devices commonly use private IPv4 addresses. An edge router may perform **NAT** (Network Address Translation) to allow multiple devices to share one public IPv4 address. With port-translating NAT (PAT/NAPT), the router can change both the IP address and the port number.

Illustrative example:

~~~text
Before NAT:
192.168.1.25:53024  ->  203.0.113.80:443

After NAT on the Internet path:
203.0.113.5:62001   ->  203.0.113.80:443
~~~

The router stores the mapping to forward reply packets back to the right internal device. As a result, the Internet server may see the public endpoint `203.0.113.5:62001` instead of the private endpoint `192.168.1.25:53024`. When reading a packet capture, you need to know whether the capture point is before or after NAT to interpret addresses and ports correctly.

NAT does not replace a firewall. A packet having a valid destination address and port does not mean it is permitted through all network policies. Firewalls, security groups, routers, and port forwarding configurations can all determine whether traffic is forwarded.

## 5. How Are Domain Names, IP Addresses, and Ports Related?

Users typically enter a domain name rather than an IP address. DNS resolves the domain name into one or more IP addresses; the application then uses the IP address to establish communication. DNS does not by itself specify every port for every application.

In a URL, the scheme usually defines the default port. For example:

~~~text
https://example.com/       -> usually uses TCP port 443
http://example.com/        -> usually uses TCP port 80
https://example.com:8443/  -> explicitly specifies port 8443
~~~

An application can use another protocol or port depending on configuration. For instance, HTTP/3 uses QUIC over UDP, usually on port 443. Therefore, when diagnosing a service, you must determine both the transport protocol and the port, not just look at the port number.

After connecting to an IP and port, application protocols such as HTTP can use additional domain name information to select the appropriate website or service. One server can host multiple websites on the same IP address and port; the HTTP `Host` header or TLS SNI helps the server select the right configuration. This information belongs to the application layer and does not replace the connection's IP address/port.

## 6. Inspecting Address and Port Information in Practice

### Viewing the Machine's IP Addresses

On Windows:

~~~powershell
ipconfig
~~~

On Linux:

~~~bash
ip addr
ip route
~~~

Interface commands show the addresses attached to each interface. The routing table helps determine the expected path to the destination network. If the machine has multiple interfaces, check the exact interface in use (Wi-Fi, Ethernet, VPN, or virtual interface).

### Viewing Listening Ports

On Windows:

~~~powershell
netstat -ano
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
~~~

On Linux:

~~~bash
ss -lntup
~~~

These commands help inspect listening sockets and, depending on permissions, the process owning the socket. When reading the output, pay attention to the bind address:

- `127.0.0.1:8080` typically accepts only IPv4 loopback connections.
- `0.0.0.0:8080` typically accepts connections arriving on all local IPv4 interfaces.
- `[::1]:8080` accepts only IPv6 loopback.
- `[::]:8080` is the IPv6 wildcard; whether it also accepts IPv4 depends on configuration and the operating system.

A service may be running but bound only to loopback, preventing other machines from accessing it. This is a common reason why an application works on a developer's machine but cannot be reached from other devices on the LAN.

### Testing Connectivity to a Port

On Windows, you can test a TCP port with:

~~~powershell
Test-NetConnection example.com -Port 443
~~~

On Linux or macOS, if netcat is available:

~~~bash
nc -vz example.com 443
~~~

These commands check the ability to establish a TCP connection to the destination. They do not verify full application functionality, and they do not test UDP in the same way. Ping uses ICMP; a successful ping does not prove a service's TCP port is open, and a failed ping does not necessarily mean the TCP service is unreachable.

### Filtering Packets with Wireshark or tcpdump

In Wireshark, you can use the following display filters:

~~~text
ip.addr == 192.0.2.10
tcp.port == 443
udp.port == 53
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

With `tcpdump` on Linux, for example:

~~~bash
sudo tcpdump -nn 'tcp port 443'
sudo tcpdump -nn 'udp port 53'
~~~

The `-nn` option tells it to display addresses and ports numerically, avoiding name resolution that makes results harder to cross-reference. When inspecting a packet, identify the protocol, source IP, source port, destination IP, and destination port. With TCP, also observe the `SYN`, `ACK`, `FIN`, or `RST` flags to understand connection state. With UDP, do not wait for a TCP handshake; check whether the datagram reaches the right socket and whether the application sends a response at the application layer.

## 7. Troubleshooting Workflow When a Service Is Unreachable

Suppose a client cannot reach an HTTPS service on a server. You can check in the following order:

1. **Verify the exact destination:** check which IP the domain name resolves to; confirm whether the application uses TCP or UDP and which port.
2. **Check the network path:** check the client's IP address, subnet, and route to the destination. If a VPN or multiple interfaces exist, verify the selected route.
3. **Check whether the server is listening:** confirm the server process is bound to the right port and interface. If it is only bound to loopback, clients from other hosts cannot reach it.
4. **Check network policies:** check whether the host firewall, network firewall, security group, NAT, or port forwarding permits the traffic.
5. **Observe both sides:** capture packets on the client and server if possible. If the client sends `SYN` but the server does not see it, check the path or intermediate devices. If the server receives `SYN` and replies with `SYN-ACK` but the client does not receive it, check the return path and NAT/firewall state. If `RST` appears, there may be no matching listening TCP socket or the connection was rejected.
6. **Check the application layer:** if TCP is established successfully, inspect logs and HTTP/TLS or application-protocol responses. A successful network connection does not guarantee business requests succeed.

With UDP, the observation process differs slightly: there is no handshake and no ACK at the UDP layer. If you see a datagram leave the client but not arrive at the server, check routes, ACLs, NAT, and firewalls. If the server receives the datagram but does not reply, check the port/socket, message format, and application logic. If the server sends a reply but the client does not receive it, check the return path and NAT mappings.

## 8. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| An IP identifies the exact process that needs to receive data. | IP delivers the packet to a network interface; the port and socket deliver it to the application. |
| TCP 443 and UDP 443 are the same port. | A port is always tied to a transport protocol; TCP and UDP have separate socket spaces. |
| A server can only serve one client on one port. | Multiple TCP connections can share the destination IP/port while differing in client-side endpoints. |
| Port 443 always means HTTPS. | That is a common convention; you must verify the actual protocol and service configuration. |
| If ping works, the service port must be open. | Ping tests ICMP; it does not verify an application's TCP/UDP socket. |
| 0.0.0.0 is the IP for clients to connect to a server. | It is usually a wildcard address when a server binds on local IPv4 interfaces. |
| UDP connect() creates a reliable connection. | UDP `connect()` only sets a default peer in the socket API; UDP still has no handshake or delivery guarantees. |

## 9. Key Takeaways

- **IP** answers which network interface a packet should be routed to.
- **Port** answers which socket on the destination host the data belongs to.
- **Transport protocol** is part of the identity: TCP port 443 differs from UDP port 443.
- A **socket endpoint** is typically described by protocol, IP, and port. A network flow is typically distinguished by a 5-tuple consisting of protocol, source IP, source port, destination IP, and destination port.
- Servers usually listen on a well-known port; clients usually use an ephemeral port assigned by the operating system.
- NAT can change IPs and ports along the path; firewalls and routes still decide whether traffic reaches the service.
- When troubleshooting, verify the IP, protocol, port, bind address, path, and socket state before concluding the bug is in the application.

### Self-Check

1. A server has IP `192.168.1.10` and listens on TCP port 8080. Why might a client on the same network still be unable to reach the service?
2. Two different clients both connect to `198.51.100.20:443`. Which fields in the 5-tuple allow the operating system to distinguish the two connections?
3. An application binds to `127.0.0.1:3000`. Can another device on the LAN access the application through that machine's Wi-Fi address? Explain.
4. Why does a successful check on TCP port 443 not prove that a UDP application on port 443 also works?
5. When capturing on the server side behind NAT, why can the source IP and port differ from what the client sees on its own machine?
