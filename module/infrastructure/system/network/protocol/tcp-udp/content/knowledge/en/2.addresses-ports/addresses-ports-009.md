# IPv4, IPv6, and Dual-Stack Applications

A network application needs to identify the destination host and the destination process. The IP address locates a network interface so routers can forward packets to the right network; the transport-layer port number helps the operating system deliver data to the right process socket. Two IP versions are used in parallel: IPv4 and IPv6. An application supporting **dual stack** can communicate over both versions, depending on the addresses the system resolves and network capabilities.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module. It focuses on IPv4, IPv6, and building dual-stack applications; it also relates addresses and ports to TCP/UDP sockets, DNS, and packet analysis.

## Objectives

After this lesson, you will be able to:

- Read and distinguish IPv4 and IPv6 address representations.
- Understand addresses, subnets/prefixes, local addresses, and routable addresses.
- Explain the role of ports and sockets alongside IP addresses.
- Describe how DNS provides A and AAAA records to applications.
- Explain dual stack, IPv6 sockets accepting IPv4 connections, and IPv4/IPv6 transition mechanisms.
- Test whether an application can connect over IPv4 or IPv6 and isolate common failures.

## 1. Why Are There Both IPv4 and IPv6?

IP is a network-layer protocol. It provides source addresses, destination addresses, and packet forwarding across multiple networks. TCP and UDP sit above IP, using IP addresses along with port numbers so data reaches the right endpoint.

**IPv4** uses 32-bit addresses. An address is usually written as four decimal numbers, each representing an octet from 0 to 255, separated by dots. For example, `192.0.2.25`.

**IPv6** uses 128-bit addresses. An address is written as groups of hexadecimal digits separated by colons. For example, `2001:db8:12:34::25`.

IPv6 was designed to provide a much larger address space and improve certain aspects of network architecture. IPv4 remains widespread; therefore, the Internet operates in an era where both versions coexist. A computer, network, or application may support only IPv4, only IPv6, or both.

| Property | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits | 128 bits |
| Notation | Four decimal octets, e.g., `192.0.2.25` | Eight hex groups, compressible, e.g., `2001:db8::25` |
| Address space | Smaller; public addresses are scarce | Very large |
| Broadcast | Has IPv4 broadcast | No broadcast; has multicast and anycast |
| Same-link address resolution | ARP | Neighbor Discovery over ICMPv6 |
| Auto-configuration | DHCPv4 or manual configuration | SLAAC, DHCPv6, or manual configuration |
| Fragmentation | Source and routers may fragment under allowed conditions | Only the source node fragments; routers do not fragment IPv6 packets |

Do not assume IPv6 automatically makes every connection faster or more secure. Connection quality also depends on routing, providers, configuration, applications, and security policies.

## 2. How to Read IPv4 Addresses

An IPv4 address has 32 bits, usually displayed as four octets. For example:

~~~text
192.0.2.25
11000000.00000000.00000010.00011001
~~~

An IP address is typically divided into a network prefix part and a remaining part identifying an interface within that network. Prefix length is written in CIDR notation after a slash. For example, `192.0.2.0/24` represents a 24-bit prefix; the remaining 8 bits belong to the host/interface portion within the subnet.

A subnet mask is an equivalent representation commonly seen in IPv4 configurations. A `/24` prefix corresponds to subnet mask `255.255.255.0`. When a host needs to send a packet to another address, it uses the subnet mask/prefix and routing table to decide whether to send directly on the link or forward the packet to the default gateway.

Some common IPv4 ranges:

- `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`: private addresses, commonly used in internal networks and not routed directly on the public Internet.
- `127.0.0.0/8`: loopback; `127.0.0.1` is commonly used to connect to the current host itself.
- `169.254.0.0/16`: IPv4 link-local, commonly appearing when a device auto-configures an address in certain situations where it receives no DHCP configuration.
- `0.0.0.0`: unspecified address in some contexts; when binding a socket, it usually represents all local IPv4 interfaces.
- `255.255.255.255`: IPv4 limited broadcast within the local link scope.

The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are reserved for documentation and examples. Do not use them as real Internet server addresses.

### Prefixes and Routing

Suppose host A has address `192.168.10.20/24` and host B has address `192.168.10.80/24`. Both share the same 24-bit network prefix, so they can communicate directly on the same subnet if the link configuration allows. If host A sends to `192.168.20.30`, that address lies outside the `/24` subnet; host A normally forwards the packet to its default gateway.

A routing table can hold many prefixes. Routers choose the longest-prefix match, meaning the route with the most specific prefix bits among matching routes. The IPv4 default route is `0.0.0.0/0`, used when no more specific route exists.

## 3. How to Read IPv6 Addresses

IPv6 has 128 bits, written as eight hex groups of up to four digits each. Full example:

~~~text
2001:0db8:0012:0034:0000:0000:0000:0025
~~~

There are two common shortening rules:

1. Leading `0`s in each group can be omitted. For example, `0db8` becomes `db8`, and `0025` becomes `25`.
2. A contiguous sequence of `0000` groups can be replaced with `::`. The `::` abbreviation can be used **only once** in an address so the exact number of groups can be reconstructed.

Thus, the example above can be written as:

~~~text
2001:db8:12:34::25
~~~

It would be impossible to know how many zero groups were collapsed in each spot if `::` were used multiple times; that is why the rule permits it only once.

### Common IPv6 Address Types

- **Global Unicast:** unicast addresses globally routable per Internet policy, typically from the `2000::/3` space.
- **Link-local:** within `fe80::/10`, used for communication on the same link. Routers do not forward packets with a link-local address as a global destination.
- **Loopback:** `::1`, analogous to IPv4's `127.0.0.1`.
- **Unspecified:** `::`, representing an unspecified address in certain initialization operations; not a normal destination address for contacting another host.
- **Multicast:** within `ff00::/8`, used to send to a participating group of interfaces.
- **Unique Local Address (ULA):** typically within `fc00::/7`, used within private network scopes; most real deployments use `fd00::/8`.

IPv6 has no broadcast. Needs for sending to multiple nodes are met with multicast. IPv6 also has anycast: the same address is assigned to multiple interfaces, and routing delivers packets to an appropriate interface based on routing topology.

### IPv6 Prefixes

CIDR is also used with IPv6. For example, `2001:db8:1234:1::/64` represents a 64-bit prefix. `/64` is the common subnet length on IPv6 LANs, especially in SLAAC deployments, though not every type of IPv6 prefix is required to be `/64`.

Link-local addresses often require specifying the interface or zone when a host has multiple links. On some operating systems, the address is written with a zone identifier, such as `fe80::1%eth0`. The `%eth0` part specifies the interface to use on the local host; it is not part of the 128-bit IPv6 address and is not sent as address data on the wire.

## 4. IP Addresses, Ports, and Sockets Identify Endpoints

An IP address locates a network interface at the IP layer. It does not yet specify which application will receive the data. Transport-layer port numbers help the operating system deliver data to the appropriate socket.

TCP and UDP have separate 16-bit port spaces from 0 to 65535. The same port number can be used simultaneously by TCP and UDP because they are different transport protocols. Port groups are commonly classified as:

- `0–1023`: well-known ports, commonly associated with standard services and may require elevated privileges when binding on some operating systems.
- `1024–49151`: registered ports.
- `49152–65535`: dynamic/private ports under the standard division.

An endpoint is commonly described by IP address, transport protocol, and port. For example, `192.0.2.25:443` indicates a TCP or UDP endpoint depending on the stated protocol. With IPv6, enclose the address in square brackets when pairing with a port in common endpoint syntax:

~~~text
[2001:db8::25]:443
~~~

Square brackets distinguish colons inside the IPv6 address from the colon separating the port number. In URLs, such as `https://[2001:db8::25]:443/`, literal IPv6 addresses are also placed inside square brackets.

A socket is the object/interface a process uses to send and receive data. A TCP connection is identified by the tuple consisting of protocol, source IP address, source port, destination IP address, and destination port (commonly called a 5-tuple). Many connections to the same server can use the same server port while remaining distinguishable by client-side address/port.

## 5. DNS Provides IPv4 and IPv6 Addresses

Applications usually use domain names instead of requiring users to enter IP addresses. DNS has primary address record types:

- **A:** maps a domain name to an IPv4 address.
- **AAAA:** maps a domain name to an IPv6 address.

A domain name can have A records, AAAA records, both, or neither at a given point in time. A resolver can return multiple addresses for the same name. The order and set of addresses depend on DNS configuration, resolver, cache, and system policy.

When an application needs to connect to `service.example`, the operating system or name resolution library can return a list of IPv4 and IPv6 addresses. The application must try addresses compatible with available sockets and networks. Simply having an AAAA record does not guarantee the client has a working IPv6 path; similarly, having an A record does not prove the service is reachable from every IPv4 network.

DNS only provides name and address information. Establishing a TCP connection or sending UDP still requires succeeding through routing, firewalls, sockets, and the destination service.

## 6. Dual Stack: Applications Supporting Both IPv4 and IPv6

A **dual-stack** host or application can use both IPv4 and IPv6. For example, a web server can listen on both IPv4 and IPv6 addresses; a client can receive A and AAAA records and connect using an available IP version.

Dual stack means two protocol stacks coexist on the device and network. It **does not automatically translate** an IPv4 packet into IPv6. If one side has only IPv4 and the other side has only IPv6, the two sides need an appropriate translation or intermediary mechanism to communicate.

### IPv4 and IPv6 Sockets

In BSD/POSIX-style socket APIs, the address family is typically chosen when creating a socket:

- `AF_INET`: IPv4 socket.
- `AF_INET6`: IPv6 socket.

With TCP, applications usually create a stream socket; with UDP, a datagram socket. Applications use `getaddrinfo` to resolve service names and obtain an appropriate list of addresses rather than parsing address strings manually or assuming results are always IPv4.

A server can implement dual stack in two common ways:

1. Open separate IPv4 and IPv6 sockets, bound to their respective addresses or wildcard addresses. This allows separate configuration, logging, and firewall policies per address family.
2. Open an IPv6 wildcard socket `::` in a mode that accepts IPv4-mapped addresses if the OS permits. In this case, IPv4 connections can be represented inside the socket API as mapped IPv6 addresses.

How an IPv6 socket handles IPv4 connections depends on the operating system and the `IPV6_V6ONLY` option. When this option is enabled, the IPv6 socket accepts only IPv6. When disabled, some systems allow the socket to accept IPv4 as well via IPv4-mapped IPv6 addresses, typically formatted as `::ffff:192.0.2.25`. Defaults can differ between operating systems or configurations, so server applications should set and verify this behavior explicitly.

An IPv4-mapped IPv6 address is a way of representing an IPv4 address in an IPv6 socket/API. It does not turn an IPv4 packet into an IPv6 packet on the wire. Applications must also normalize logging and access-control checks so they do not misclassify the same client under two different address representations.

### Example Flow in a Client Application

A client connecting to a domain name can follow this sequence:

~~~text
1. Receive hostname and service port.
2. Call getaddrinfo(host, service, ...) to obtain IPv4/IPv6 addresses.
3. Create a socket matching the address family of each result.
4. Attempt connections using an appropriate strategy with timeouts.
5. Use the successful connection to exchange data.
6. Close remaining trial sockets.
~~~

An application can try addresses sequentially, yet waiting too long for a broken IPv6 path before trying IPv4 makes the service feel slow to users even when IPv4 works. **Happy Eyeballs** is a standardized approach that starts IPv6/IPv4 attempts with a short delay between them and prefers whichever connects early, reducing wait time when one address family performs poorly. Applications should use a library or mechanism implementing the standard properly rather than writing a naive connection-racing algorithm lacking proper cancellation and resource cleanup.

### Which Address Should a Server Listen On?

- Binding to `127.0.0.1` accepts only IPv4 loopback connections from the same machine.
- Binding to `::1` accepts only IPv6 loopback connections from the same machine.
- Binding to `0.0.0.0` usually listens on all IPv4 interfaces.
- Binding to `::` usually listens on all IPv6 interfaces; whether it also accepts IPv4 depends on `IPV6_V6ONLY` and the operating system.

A wildcard address is not an address for remote clients to use as a destination address. It is a server-side bind address instructing the OS to listen across multiple local interfaces.

## 7. Coexistence and IPv4/IPv6 Transition Mechanisms

During transition, not every network upgrades at the same time. Common mechanisms include:

- **Dual stack:** devices run both IPv4 and IPv6. This is the direct coexistence approach when both ends and the network path support it.
- **Tunneling:** encapsulating packets of one IP version inside packets of the other version to cross a portion of the network that does not yet support the desired protocol. Tunneling requires configuration and can affect MTU, paths, or troubleshooting points.
- **NAT64/DNS64:** helps certain IPv6-only clients access IPv4 services. DNS64 can synthesize AAAA records from A records; NAT64 translates traffic between IPv6 and IPv4. Requires proper deployment on the network side.
- **Other translation mechanisms:** some operators use solutions like 464XLAT to support IPv4-only devices or applications over an IPv6 access network.

These mechanisms have different goals and limitations. When diagnosing, determine whether the client, server, and intermediate network are using IPv4, IPv6, or a transition mechanism. Do not assume that merely adding an AAAA record turns an IPv4-only service into an IPv6 service.

## 8. Testing IPv4 and IPv6 Connectivity

When a domain name is unreachable, break the process down into steps: name resolution, address selection, routing, connecting to the port, and application processing.

Useful commands:

~~~bash
# Check address and interface configuration (Linux)
ip address
ip -6 route

# Check DNS resolution
nslookup -type=A example.com
nslookup -type=AAAA example.com

# Force curl to use each address family
curl -4 -v https://example.com/
curl -6 -v https://example.com/

# Try pinging by address family
ping -4 192.0.2.25
ping -6 2001:db8::25
~~~

On Windows, `ipconfig /all` shows interface and DNS configuration; `route print` shows the routing table. Depending on OS version and tools, syntax may vary. A failed ping does not always mean the TCP/UDP service is down because ICMP may be filtered; also test connecting to the service port and inspect server logs.

In Wireshark, useful display filters include:

- `ip` — IPv4 traffic.
- `ipv6` — IPv6 traffic.
- `tcp.port == 443` — TCP with port 443.
- `udp.port == 53` — UDP with port 53.
- `dns` — DNS messages.
- `icmp` — ICMPv4.
- `icmpv6` — ICMPv6.

When comparing two connection attempts, check source/destination addresses, IP version, ports, DNS responses, `SYN`/`SYN-ACK` if TCP, and relevant ICMP messages. If IPv4 succeeds while IPv6 fails, check AAAA records, IPv6 interface addresses and prefixes, IPv6 default route, firewalls, Neighbor Discovery, and whether the server is listening on IPv6.

### ICMPv6 and Neighbor Discovery

IPv6 uses ICMPv6 for several foundational functions, including Neighbor Discovery (NDP), Router Advertisement, and Packet Too Big messages for Path MTU Discovery. NDP performs link-local neighbor discovery and router discovery, taking the role that ARP commonly fills in IPv4.

Do not block all ICMPv6 indiscriminately. Improper filtering can break Neighbor Discovery, auto-configuration, diagnostics, or Path MTU Discovery, resulting in connections that appear to establish while large data transfers fail. Firewalls should apply informed policies for necessary ICMPv6 types.

## 9. Common Misconceptions

- **"IPv6 is just longer IPv4 addresses."** IPv6 has a different address structure, Neighbor Discovery, multicast, and operational rules; applications must support the proper APIs and behavior.
- **"Having an AAAA record means IPv6 connectivity definitely works."** Interface addresses, routes, firewalls, server listeners, and an IPv6 path are also required.
- **"Dual stack automatically translates IPv4 to IPv6."** Dual stack only means a device runs both stacks. Translating between the two families requires a mechanism such as NAT64 or an appropriate gateway.
- **"Binding to `::` always accepts IPv4."** This depends on `IPV6_V6ONLY`, the operating system, and socket configuration.
- **"An IP address uniquely identifies one process."** An IP address locates an interface; the port and transport protocol select the socket/process.
- **"IPv6 needs no firewall because it needs no NAT."** NAT and firewalls are two different functions. IPv6 networks still require appropriate firewall policies.
- **"All ICMPv6 can be blocked."** ICMPv6 supports essential IPv6 functions; improper filtering can break connectivity.

## 10. Self-Check

**Scenario 1:** A machine has IPv4 address `192.168.1.20/24` and gateway `192.168.1.1`. When sending to `192.168.2.30`, what does the machine usually do?

**Answer:** The destination is outside the `192.168.1.0/24` subnet, so the machine normally sends the packet to the default gateway `192.168.1.1` for the router to forward. This decision is based on the prefix and routing table.

**Scenario 2:** DNS returns both A and AAAA records, yet `curl -4` succeeds while `curl -6` fails. Can we conclude DNS is misconfigured?

**Answer:** Not yet. DNS has provided addresses for both families, while the IPv6 path may lack a route, a firewall may block it, the server may not listen on IPv6, or an intermediate component may have an issue. Each step must be checked separately.

**Scenario 3:** A server binds an IPv6 socket to `::`, yet IPv4 clients cannot connect. What should be checked?

**Answer:** Check the `IPV6_V6ONLY` option, OS defaults, and socket configuration. If the socket accepts only IPv6, the server needs an additional IPv4 socket or appropriate dual-stack configuration.

**Scenario 4:** Why should a dual-stack client have a strategy for trying multiple addresses instead of waiting indefinitely on one address?

**Answer:** A domain name can have multiple addresses and one IP family can suffer routing issues. A strategy like Happy Eyeballs tries IPv4/IPv6 in a controlled manner, reducing wait times and using the better-working connection path.

## Key Takeaways

IPv4 uses 32-bit addresses and IPv6 uses 128-bit addresses; both locate network interfaces and participate in packet routing. TCP/UDP ports together with sockets identify the process receiving data on the destination host. DNS can provide both A and AAAA records, while dual-stack applications must handle address lists, socket families, and operating system behavior. When diagnosing issues, separately verify name resolution, addresses/prefixes, routes, firewalls, sockets, and the service on each IP family.
