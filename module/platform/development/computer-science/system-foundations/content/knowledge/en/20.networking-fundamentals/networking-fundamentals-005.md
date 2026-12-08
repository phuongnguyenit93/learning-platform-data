# What MAC Addresses, IP Addresses, Ports, and Domain Names Each Solve

When an application connects to a service over a network, multiple types of addresses participate simultaneously while serving distinct roles. **Domain names** allow humans and applications to refer to services by memorable names; **IP addresses** identify destinations at the network layer so routers can forward packets across networks; **MAC addresses** deliver frames to the next network interface on the same link; and **ports** identify endpoints at the transport layer so data reaches the right socket and process.

These four concepts work together. When opening `https://api.example.com:8443/orders`, the computer must find the IP address for the domain name, determine the route to that IP, find the MAC address of the next hop on the current link, and use port `8443` to deliver data to the appropriate TCP or UDP service. Knowing only one of these addresses is generally insufficient to complete communication.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the roles of MAC addresses, IP addresses, ports, and domain names.
- Identify which layer each address operates at and the scope in which it is used.
- Explain why frame MAC addresses change across routers while destination IP addresses are typically preserved.
- Describe how ARP and IPv6 Neighbor Discovery find the link-layer address of the next hop.
- Explain how DNS maps domain names to IP addresses and why results can change.
- Distinguish IP addresses from ports and describe how TCP/UDP uses ports to deliver data to sockets.
- Trace a request from a URL through DNS, routing, next-hop MAC, and service port.
- Explain the roles of subnets, gateways, DHCP, and NAT in real-world connections.
- Use basic network commands to inspect DNS, IP, neighbor tables, and sockets.

## 1. Four Distinct Questions When Sending Data

An application wanting to send data must answer four questions:

| Concept | Question answered | Primary role |
|---|---|---|
| Domain name | What is the name of the service I want to call? | Memorable name resolved by DNS into addresses or service info; commonly an IP address |
| IP address | Which host or network interface should the packet reach? | Logical network-layer address supporting routing between networks |
| MAC address | Which interface on the current link should receive the frame? | Link-layer address used within a local network or single link |
| TCP/UDP port | Which service/socket endpoint on the destination machine does the data belong to? | Maps transport data streams to sockets and applications |

We can visualize this as follows:

```mermaid
flowchart TD
    NAME[Domain name: api.example.com] --> DNS[DNS resolves name]
    DNS --> IP[Destination IP address]
    IP --> ROUTE[Consult routing table: select next hop]
    ROUTE --> MAC[MAC of next hop on current link]
    IP --> PORT[IP address + TCP/UDP port]
    PORT --> SOCKET[Service socket on destination machine]
    MAC --> FRAME[Build frame and transmit over link]
    FRAME --> ROUTER[Router forwards by IP]
    ROUTER --> SOCKET
```

This diagram is a conceptual model. DNS may return multiple addresses or a CNAME chain; the path may traverse multiple routers, NATs, proxies, or tunnels; and the application protocol may use TCP, UDP, or another transport protocol.

## 2. MAC Addresses: Delivery on the Local Link

A **MAC address** (*Media Access Control address*) is a link-layer address used to identify a network interface in a link technology such as Ethernet or Wi-Fi. Ethernet MAC addresses are commonly displayed as 48 bits, for example:

```text
02:1A:2B:3C:4D:5E
```

This address is typically associated with a network interface, such as an Ethernet card or Wi-Fi adapter. However, a MAC is not necessarily an immutable hardware identifier: the operating system can configure a different address, use locally administered addresses, or randomize MAC addresses to protect privacy on Wi-Fi.

### Where Are MAC Addresses Used?

In Ethernet, frames carry a source MAC and a destination MAC. Switches learn which MAC addresses appear on which ports to forward frames to the correct port within the same Layer 2 network (VLAN/broadcast domain). If the destination is not yet known, a switch may flood broadcast or unknown unicast frames according to its rules.

MAC addresses deliver frames across a link or Layer 2 domain. They are not globally routable addresses across the Internet. Routers typically terminate received frames and construct new frames for the next link.

### Source and Destination MAC Change Across Routers

Suppose machine A sends an IP packet to machine B on a different network. A does not send an Ethernet frame directly to the MAC of remote B. A sends the frame to the MAC of the default gateway on the local network.

The router receives the frame, strips the link-layer header, inspects the destination IP, and selects the next hop. The router then encapsulates the IP packet in a new frame with the source MAC of the router's outgoing interface and the destination MAC of the next hop. This process repeats on each link.

```text
LAN A                       Router                 LAN B
Host A ---- frame 1 ----> Gateway ---- frame 2 ----> Host B

Frame 1:
  Source MAC = MAC of Host A
  Dest MAC   = MAC of Gateway on LAN A

Frame 2:
  Source MAC = MAC of Router interface on LAN B
  Dest MAC   = MAC of Host B

Inner IP packet typically keeps:
  Source IP = IP of Host A (unless NAT applies)
  Dest IP   = IP of Host B
```

Consequently, MAC addresses generally have **hop-by-hop** meaning, while IP addresses represent network-layer source and destination across multiple hops. NAT is a case that can modify IP addresses, and sometimes ports as well, at a network boundary.

### Broadcast and Multicast

Ethernet has the broadcast MAC address `FF:FF:FF:FF:FF:FF`, used to send frames to all devices in a broadcast domain. Multicast MAC addresses target a group of interested interfaces. Standard routers do not forward Layer 2 broadcasts to other networks.

## 3. IP Addresses: Identifying Routable Destinations

An **IP address** is a logical address at the network layer. Routers use network prefixes and routing tables to decide which next hop should receive a packet. The two common IP versions are IPv4 and IPv6.

### IPv4

IPv4 uses 32-bit addresses, commonly written as four decimal numbers separated by dots:

```text
192.0.2.25
```

An IPv4 address is divided into a network prefix and a host portion according to a subnet mask or prefix length. For example, `192.0.2.25/24` has the first 24 bits as the network prefix; the subnet containing this address is `192.0.2.0/24`.

### IPv6

IPv6 uses 128-bit addresses, commonly written in colon-separated hexadecimal notation:

```text
2001:db8:1234:1::25
```

IPv6 provides a vastly larger address space than IPv4 and has its own configuration and neighbor discovery mechanisms. The prefix `2001:db8::/32` is reserved for documentation and examples, not for public Internet routing.

### Prefixes and Subnets

The prefix length indicates how many leading bits belong to the network portion. For example:

| Address/prefix | General meaning |
|---|---|
| `192.168.1.20/24` | IPv4 network `192.168.1.0/24` |
| `10.0.5.8/16` | IPv4 network `10.0.0.0/16` |
| `2001:db8:1::20/64` | IPv6 prefix `2001:db8:1::/64` |

Subnets help a host decide whether a destination is on the local link or must be sent via a router. If the destination IP belongs to the same subnet, the host typically resolves the MAC of the destination host itself. If the destination IP lies outside the subnet, the host sends the frame to the MAC of the gateway/next hop.

### Public and Private IPs

Certain IPv4 ranges are reserved for private networks under RFC 1918:

- `10.0.0.0/8`
- `172.16.0.0/12`
- `192.168.0.0/16`

These addresses are generally not routed directly on the public Internet. Edge routers can use NAT so multiple devices with private addresses access the Internet via one or more public addresses.

IPv6 also has special scopes, such as link-local `fe80::/10` and unique local `fc00::/7`. Do not assume every IPv6 address is a publicly reachable Internet address.

## 4. Gateways and Routing: How Hosts Choose a Path

When sending an IP packet, a host consults its **routing table** to determine the path. The table may contain:

- Direct routes to connected subnets.
- Specific routes to other networks.
- A default route, typically pointing to the default gateway.

Suppose a host has address `192.168.1.20/24` and default gateway `192.168.1.1`:

- Destination `192.168.1.50` belongs to the same `/24` subnet; the host can send directly on the LAN.
- Destination `203.0.113.40` lies outside the subnet; the host sends the packet to gateway `192.168.1.1` at the link layer.

In both cases, the destination IP in the packet remains the destination address the application wants to contact. The destination MAC of the frame depends on the next hop on the current link.

### ARP: Finding MAC From IPv4

On Ethernet/IPv4, **Address Resolution Protocol (ARP)** finds the MAC address corresponding to an IPv4 address on the same link. If a host needs to send to gateway `192.168.1.1` and does not yet know its MAC, it can broadcast an ARP request asking "who has this IPv4 address?". The device owning that address responds with an ARP reply containing its MAC.

The host caches the result in its neighbor/ARP table for a period of time to avoid querying for every packet. ARP resolves mappings only on the local link; it does not find MAC addresses of remote machines across the Internet.

### Neighbor Discovery: Finding Neighbors in IPv6

IPv6 does not use ARP. It uses **Neighbor Discovery Protocol (NDP)**, built on ICMPv6. Neighbor Solicitation and Neighbor Advertisement resolve link-layer addresses of neighbors; Router Solicitation/Advertisement assist with router discovery and network configuration.

Neighbor Discovery also provides capabilities such as reachability verification and duplicate address detection. Therefore, NDP should not be called "IPv6's ARP" as if it only does one job; it encompasses multiple neighbor and router management functions.

## 5. Domain Names: Stable, Human-Readable Names for Services

IP addresses are suited for routing but hard to remember and can change when services move servers, use CDNs, or alter infrastructure. **Domain names** provide a hierarchical, readable name such as `api.example.com`.

**DNS (Domain Name System)** is a distributed system for querying name records. When an application needs to connect to a domain name, a resolver can query DNS to retrieve one or more appropriate IP addresses.

Example:

```text
api.example.com.  A     203.0.113.10
api.example.com.  AAAA  2001:db8:100::10
```

`A` provides an IPv4 address; `AAAA` provides an IPv6 address. Example addresses belong to documentation ranges.

### DNS Does Not Always Return a Single Fixed IP

DNS may return multiple addresses to support load balancing or redundancy. Results can vary by resolver location, time, CDN policy, record type, and caching. A domain name may point through a CNAME chain to another name before resolving to A/AAAA records.

DNS also supports many other record types:

| Record | Purpose |
|---|---|
| `A` | Maps a name to an IPv4 address |
| `AAAA` | Maps a name to an IPv6 address |
| `CNAME` | Alias pointing to another canonical name |
| `MX` | Specifies mail servers for a domain |
| `NS` | Specifies authoritative nameservers for a zone |
| `TXT` | Stores text data, commonly used for domain verification and policies |
| `PTR` | Reverse lookup mapping an IP address to a name |

### Domain, Hostname, and URL

A domain name is a hierarchical name in DNS. In `api.example.com`, `example.com` is the domain and `api` is the host/service label; the full `api.example.com` is the full name used for lookup. In practice, "hostname" is often used for this full machine or service name. A URL also contains a scheme, hostname, optional port, path, query, and fragment.

Example:

```text
https://api.example.com:8443/v1/orders?limit=10
```

- Scheme: `https`
- Hostname: `api.example.com`
- Explicit port: `8443`
- Path: `/v1/orders`
- Query: `limit=10`

Domain names locate the server's address; path and query are passed to the application protocol once connected. DNS itself does not route to a specific endpoint like `/v1/orders`.

## 6. TCP/UDP Ports: Selecting the Right Service on a Machine

A server can run multiple services on a single IP address: a web server, SSH, DNS, a database, and other applications. A **port** is a 16-bit number in the TCP or UDP header used to distinguish transport endpoints on a host.

An endpoint is typically represented by an IP address, transport protocol, and port. For example:

```text
TCP 203.0.113.10:443
UDP 203.0.113.53:53
```

TCP and UDP have separate port spaces. TCP port 53 and UDP port 53 are two distinct endpoints despite sharing the same port number.

### Source Port and Destination Port

When a client opens a TCP connection to a server, segments carry:

- Source port: an ephemeral port used by the client.
- Destination port: the service port on the server.

Example:

```text
Client: 192.168.1.20:51524
Server: 203.0.113.10:443
Protocol: TCP
```

The server listens on TCP port 443; the client uses source port `51524` to distinguish the connection locally. A connected TCP socket is typically identified by the 4-tuple (source IP, source port, destination IP, destination port) plus protocol. Consequently, a server can maintain many simultaneous connections to the same port 443 from different clients.

### Common Port Ranges

According to IANA classification:

| Port range | Name | Meaning |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Widely registered ports for common services |
| 1024–49151 | User / Registered Ports | Ports registered for applications and services |
| 49152–65535 | Dynamic / Private Ports | Range commonly used for dynamic/ephemeral ports |

Operating systems may choose ephemeral ports from their own configured range; not every system uses the exact same bounds. A port number does not authenticate a service; an application can listen on any port if configured to do so.

### A Port Is Not a Process ID

A port is not a PID, nor is it permanently tied to one specific program. The kernel uses sockets and network state to dispatch segments/datagrams to the right endpoint. One process can open many sockets; multiple processes can share or inherit a socket; and a socket may be managed through a runtime or proxy.

## 7. One Connection Request: How Do the Four Addresses Coordinate?

Consider the URL:

```text
https://api.example.com:8443/v1/orders
```

Suppose the application needs to open a TCP connection from machine `192.168.1.20/24`, gateway `192.168.1.1`, to a service with IP `203.0.113.10`.

### Step 1: Domain Name Resolution

The application or library invokes the resolver to find an address for `api.example.com`. The resolver may return a cached answer or query DNS. Assume the result contains A record `203.0.113.10`.

### Step 2: Determine Service Port

The URL explicitly specifies port `8443`. The application creates a TCP socket and requests a connection to `203.0.113.10:8443`. If the URL omits a port, the client uses the default port for the scheme—for example, HTTPS is typically 443.

### Step 3: Consult Routing Table

The host compares the destination IP against subnet `192.168.1.0/24`. `203.0.113.10` is outside the subnet, so the host selects default gateway `192.168.1.1` as the next hop.

### Step 4: Find Gateway MAC

If no neighbor entry exists, the host uses ARP to find the MAC of `192.168.1.1`. Suppose the gateway's MAC is `02:AA:BB:CC:DD:01`.

### Step 5: Encapsulate and Send Frame

The host builds an IP packet with its own source IP and destination IP `203.0.113.10`. The packet is placed in an Ethernet frame with the client's source MAC and the gateway's destination MAC. The inner TCP segment carries an ephemeral source port and destination port `8443`.

### Step 6: Router Forwarding

The gateway receives the frame, looks up the destination IP, selects the next hop, and sends the packet in a new frame. The destination MAC changes for the next link. If NAT is present, IP addresses and/or ports may also be translated at the network boundary.

### Step 7: Server Delivers to Socket

When the packet arrives at the server, the network stack processes IP and TCP. TCP uses the connection's addresses and ports to locate the matching socket. If a process is listening on TCP port `8443`, the kernel can deliver the connection to that socket once the handshake completes.

```mermaid
sequenceDiagram
    participant App as Client application
    participant DNS as DNS resolver
    participant OS as Network stack
    participant GW as Gateway / Router
    participant Server as Server
    App->>DNS: api.example.com?
    DNS-->>App: 203.0.113.10
    App->>OS: connect(203.0.113.10, TCP 8443)
    OS->>OS: Lookup route, pick gateway
    OS->>OS: ARP for gateway MAC if needed
    OS->>GW: Frame to gateway MAC, dest IP 203.0.113.10
    GW->>Server: Forward packet across hops
    Server->>Server: IP + TCP port 8443 -> socket
    Server-->>App: TCP response via return path
```

This flow shows that domain names, IPs, MACs, and ports do not compete; they solve different parts of the same journey.

## 8. NAT: When IP Addresses and Ports Are Modified

In home or enterprise networks, many devices use private IPs while sharing one public IPv4 address. **Network Address Translation (NAT)** modifies addressing information at a network boundary so packets can traverse different address scopes.

With **PAT** (*Port Address Translation*, often called NAT overload), the gateway can rewrite both the source IP address and source port to distinguish multiple outbound connections.

Example:

```text
Before NAT (LAN):
192.168.1.20:51524 -> 203.0.113.10:443

After NAT (Internet side):
198.51.100.5:62001 -> 203.0.113.10:443
```

The gateway stores a mapping so that when the response returns to `198.51.100.5:62001`, it knows to translate it back to `192.168.1.20:51524`. Example addresses belong to documentation ranges.

NAT typically modifies IPs and potentially ports; it does not alter frame MAC addresses in the same way. MAC addresses are still handled link by link as described earlier. NAT is also not a complete security mechanism: firewall policies, state tracking, and service configuration remain essential.

## 9. DHCP: How Machines Obtain IPs and Gateways

A device joining a network usually needs an IP address, subnet prefix, default gateway, and DNS resolver. **Dynamic Host Configuration Protocol (DHCP)** provisions this configuration automatically.

In IPv4, the common process is remembered as DORA:

1. **Discover:** client broadcasts to locate a DHCP server.
2. **Offer:** server proposes an address configuration.
3. **Request:** client requests to use the offered configuration.
4. **Acknowledge:** server confirms the lease.

DHCP can supply an IPv4 address, subnet mask, default router, DNS servers, and address lease duration. IPv6 uses SLAAC and DHCPv6 for differing configuration needs; Router Advertisements also play a major role in providing prefixes and default routers.

DHCP does not replace DNS. DHCP can tell a client the address of a DNS resolver, while DNS performs domain name lookups. DHCP is also not a packet-routing mechanism; it provides parameters so the host can configure its interface and choose paths.

## 10. DNS and Ports Are Separate Tasks

DNS answers the question "which address or service info corresponds to this name?". A port answers the question "on that host, which endpoint does this transport data belong to?".

For instance, a DNS A record may return `203.0.113.10`, without indicating whether the application should use TCP port 443 or 8443. The port usually comes from the URL, application configuration, or protocol convention. Certain DNS records like SRV can describe a hostname and port for a specific service type, though ordinary web access usually takes the port from the URL or scheme default.

DNS itself uses transport ports: traditional DNS queries commonly use UDP port 53, while TCP port 53 is used for cases like truncated responses or zone transfers. DNS over TLS typically uses TCP port 853; DNS over HTTPS uses HTTPS, commonly over TCP port 443 or QUIC/UDP depending on version and deployment.

## 11. Common Misconceptions

**Assuming MAC addresses are used for Internet routing.** MAC addresses operate on Layer 2 links; routers move packets across networks and construct new frames for each hop.

**Assuming frames always carry the final destination machine's MAC.** If the destination IP is on another network, the destination MAC on the LAN is typically the gateway's MAC, not the remote host's MAC.

**Assuming IP addresses identify applications.** IP identifies network-layer interfaces/destinations; ports and sockets dispatch data to the right transport service.

**Assuming ports are PIDs.** A port is a TCP/UDP endpoint number; the kernel maps packets to sockets, while a socket may be managed by one or more processes.

**Assuming a domain name is an IP address.** A domain is a name; DNS resolves names to IPs or other DNS records. One name can return multiple IPs and results can change.

**Assuming DNS returns default ports for every service.** DNS A/AAAA records return only IP addresses. Ports normally come from URLs or configuration, except for service-discovery mechanisms like SRV.

**Assuming MAC addresses never change.** MAC addresses can be configured or randomized; the displayed address is not necessarily a fixed manufacturer-burned value.

**Assuming ARP finds the MAC of any machine on the Internet.** ARP only resolves MAC addresses on the local link. For destinations outside the subnet, a host resolves the MAC of the gateway.

**Assuming NAT and firewalls are the same thing.** NAT translates addresses/ports; firewalls decide whether to allow or block traffic. One device may perform both functions, yet they are distinct.

## 12. Inspecting the Four Address Types on Linux

The following commands inspect each layer. Actual results depend on privileges, configuration, and tools installed on the system.

### Viewing IPs, Prefixes, and Interfaces

```bash
ip address show
ip -4 route
ip -6 route
```

`ip address` shows addresses and prefixes bound to interfaces; `ip route` and `ip -6 route` display IPv4/IPv6 routing tables.

### Viewing MACs and Neighbor Cache

```bash
ip link show
ip neigh show
```

`ip link` shows link-layer addresses of interfaces. `ip neigh` shows neighbor entries learned by the kernel via ARP or IPv6 Neighbor Discovery.

### DNS Lookups

```bash
dig api.example.com A
dig api.example.com AAAA
```

`dig` displays DNS answers and TTLs. If `dig` is unavailable, `nslookup` or `getent ahosts api.example.com` can be used. Results may vary by resolver, cache, and timing.

### Viewing Sockets and Ports

```bash
ss -lntup
ss -tan
```

`ss -lntup` lists listening sockets along with protocols and ports; `ss -tan` shows TCP sockets. Appropriate privileges may be needed to view process info or sockets owned by other users.

## 13. Diagnostic Workflow When a Service Is Unreachable

Suppose an application cannot connect to `api.example.com:8443`. Check in order:

1. **Domain name:** does DNS resolve A/AAAA records? Do the results match the expected environment?
2. **IP address and route:** does the host have a valid address, prefix, and default route?
3. **Next hop:** does the neighbor cache contain the MAC of the gateway or same-subnet host? Does ARP/NDP resolve successfully?
4. **IP reachability:** do packets pass properly through gateways, routers, firewalls, and NAT?
5. **Service port:** is the server listening on the expected TCP/UDP port? Is a firewall blocking the port?
6. **Socket and process:** is the service bound to the right interface address? Is the socket in the expected state?
7. **Application protocol:** if TCP connects, does the fault lie in TLS, HTTP, authentication, or application logic?

Useful checks:

```bash
getent ahosts api.example.com
ip route get 203.0.113.10
ip neigh show
ss -lntp
```

`ip route get` reveals which route and interface/next hop the kernel will choose for a destination IP. `ss -lntp` checks listening TCP services. Ping can partially test IP reachability, though ICMP may be blocked; ping failure alone does not prove a TCP port is down.

## 14. Summary of a Real-World Scenario

A laptop on Wi-Fi wants to open an HTTPS page of a cloud service:

- The laptop receives an IP, prefix, gateway, and DNS resolver via network configuration, typically DHCP or the corresponding IPv6 mechanism.
- The browser extracts the hostname from the URL and uses DNS to obtain an IP address.
- The kernel checks routes to determine whether the destination is in the same subnet or requires the gateway.
- If needed, the laptop uses ARP (IPv4) or Neighbor Discovery (IPv6) to find the next hop's MAC.
- TCP or QUIC uses ports and appropriate transport state to establish communication.
- Routers forward packets by IP; each link uses its own frame and MAC addresses. NAT may rewrite IP/port at network boundaries.
- On the server, IP identifies the receiving host/interface; TCP/UDP port enables the kernel to dispatch data to the service's socket.
- The DNS name helps the application locate the service; it does not replace IP, MAC, or port.

This is how the four concepts coordinate in a complete network request.

## Key Takeaways

A domain name is a human-readable name resolved by DNS into addresses or service records. An IP address is a network-layer logical address used by routers to forward packets across networks. A MAC address is a link-layer address used to deliver frames to the next hop on the current link; destination MACs typically change across each router. TCP/UDP ports distinguish transport endpoints on a host so the kernel delivers data to the right socket. Subnets and routing determine whether to send directly or via a gateway; ARP (IPv4) and Neighbor Discovery (IPv6) resolve neighbor MACs; DHCP supplies network configuration; and NAT can translate IPs and ports at network boundaries. When diagnosing issues, check DNS, IP/routes, next-hop MAC, port/socket, and application protocols in sequence.
