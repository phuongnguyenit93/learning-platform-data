# Inspecting Network Interfaces, Routing Tables, Connections, and Packets

When an application cannot reach a service, the cause may lie at several layers: the network card has no link, the interface lacks an address, routing picks the wrong path, neighbor resolution fails, a firewall drops packets, TCP fails to establish a connection, or the application is not listening on the expected port. A single test such as `ping` cannot verify the entire path.

Effective network observation moves from local state to path selection and finally to actual packets: inspect interfaces and addresses, verify which route the kernel selects, check ARP/NDP, inspect sockets, test connectivity at the proper protocol level, and use packet captures when packet-level evidence is needed. This lesson focuses on common Linux tools for operations and system diagnostics; the same principles apply to servers, containers, virtual machines, and cloud networks.

## 1. Layered Network Observation Model

A communication flow typically passes through these steps:

```mermaid
flowchart TD
    A[Application creates request] --> B[TCP/UDP socket]
    B --> C[Route lookup and policy]
    C --> D[Neighbor resolution ARP/NDP]
    D --> E[Network interface / link]
    E --> F[Switch, router, firewall, network]
    F --> G[Destination interface]
    G --> H[Destination socket and application]
    H --> I[Response returns]
```

Each step yields distinct evidence:

| Layer | Question | Common Tools |
| --- | --- | --- |
| Link/interface | Does the interface exist and is the link up? | `ip link`, `ip -s link`, `ethtool` |
| Addressing | Are the IPv4/IPv6 addresses and prefixes correct? | `ip addr`, `ip -6 addr` |
| Routing | Which interface, gateway, and source IP does the kernel choose? | `ip route`, `ip rule`, `ip route get` |
| Neighbor | Has the next hop's MAC address been resolved? | `ip neigh` |
| Socket | Is a process listening or connected? | `ss` |
| Reachability | Does the host/port/service respond? | `ping`, `tracepath`, `nc`, `curl` |
| Packet | Are packets leaving, arriving, and getting replies? | `tcpdump`, Wireshark, `tshark` |

Do not jump straight to packet captures before checking interfaces, addresses, and routes. Conversely, when configuration looks right yet connections still fail, capturing on both ends can distinguish a host issue from an intermediate network issue.

## 2. Network Interfaces and Link State

A network interface is the point where the OS sends or receives frames or packets. It may represent a physical NIC, a virtual interface, or a tunnel.

Common interface types:

- **Physical Ethernet:** a network card connected by copper cable or optical transceiver.
- **Loopback (`lo`):** local host communication, typically `127.0.0.1` and `::1`.
- **VLAN:** a logical interface tagged with a VLAN ID over a parent interface.
- **Bond/team:** aggregates multiple physical interfaces for redundancy or load distribution.
- **Bridge:** connects interfaces at layer 2, commonly used for VMs and containers.
- **Veth pair:** a virtual Ethernet pair typically connecting a network namespace to a bridge or another interface.
- **TUN/TAP:** virtual interfaces for layer-3 or layer-2 tunnels.

### Listing Interfaces

```bash
ip link show
ip -br link
```

`ip -br link` prints a concise view of interface names and states. Example:

```text
lo               UNKNOWN        00:00:00:00:00:00
enp3s0           UP             3c:fd:fe:12:34:56
ens5             DOWN           3c:fd:fe:65:43:21
docker0          UP             02:42:aa:bb:cc:dd
```

`UP` typically reflects administrative state; actual operational status also depends on carrier/link. An interface can be enabled in configuration while lacking a physical signal.

### Administrative State and Carrier

Distinguish two concepts:

- **Administrative UP/DOWN:** state configured by an administrator or network manager.
- **Operational state/carrier:** runtime state reported by the kernel/driver based on link status or interface type.

Inspect details:

```bash
ip -details link show dev enp3s0
cat /sys/class/net/enp3s0/operstate
cat /sys/class/net/enp3s0/carrier
```

`carrier` is usually `1` when the link has signal and `0` when it does not; some virtual interface types do not expose identical carrier semantics to physical NICs.

### Error and Packet Drop Counters

```bash
ip -s link show dev enp3s0
```

Common counters include RX/TX bytes, packets, errors, and dropped packets. Compare two samples over time to see whether counters are actively increasing. A non-zero historical `dropped` count accumulated long ago does not prove an active incident.

### Speed and Duplex with `ethtool`

```bash
sudo ethtool enp3s0
sudo ethtool -i enp3s0
```

`ethtool` displays link detection, speed, duplex, auto-negotiation, and driver/firmware details. Unexpected speed or duplex can cause low throughput, frame errors, or retransmissions. Some virtual devices and drivers do not support all fields.

Do not change speed/duplex during diagnostics without coordinating with switch configuration and network procedures; mismatches can drop the link.

## 3. IP Addresses and Prefixes

An interface needs an appropriate IP address to communicate at the network layer. An IP address pairs with a prefix length defining the network and host portions of a subnet.

```bash
ip addr show
ip -br addr
ip -4 addr show dev enp3s0
ip -6 addr show dev enp3s0
```

Example:

```text
inet 192.0.2.25/24 brd 192.0.2.255 scope global enp3s0
inet6 2001:db8:10::25/64 scope global
inet6 fe80::3efd:feff:fe12:3456/64 scope link
```

- `192.0.2.25/24` is IPv4 with prefix `/24`.
- `2001:db8:10::25/64` is IPv6 global-unicast in the documentation range.
- `fe80::.../64` is IPv6 link-local, valid only on that link and often requiring a zone/interface identifier when referenced by applications.

### Checking for Abnormal Addressing

Watch for signs such as:

- Interface lacks the expected address.
- Address falls outside the designed subnet.
- Multiple addresses of the same family exist, causing source address selection to pick an unintended one.
- IPv4 `169.254.0.0/16` appears when a host falls back to IPv4 link-local, commonly after DHCP failure.
- IPv6 has only link-local without expected global/ULA addresses.
- IPv6 address shows `tentative` or `dadfailed`, indicating Duplicate Address Detection has not completed or detected an address conflict.

An IP address on an interface does not guarantee a route to the destination or that firewalls allow traffic.

## 4. Routing Tables and Kernel Path Selection

The routing table governs which interface, next-hop gateway, and source address an IP packet uses. Linux supports multiple routing tables and policy rules.

View routes:

```bash
ip route show
ip -4 route show
ip -6 route show
```

Example:

```text
default via 192.0.2.1 dev enp3s0 proto dhcp metric 100
192.0.2.0/24 dev enp3s0 proto kernel scope link src 192.0.2.25
10.20.0.0/16 via 192.0.2.254 dev enp3s0 metric 200
```

Meaning:

- `default` is used when no more specific route matches.
- `via 192.0.2.1` specifies the gateway/next hop.
- `dev enp3s0` specifies the egress interface.
- `src 192.0.2.25` hints the preferred source address when the route is chosen.
- `metric` sets preference cost among routes of equal prefix specificity within the same selection context.

### Longest Prefix Match

When multiple routes match a destination IP, the route with the more specific prefix is normally preferred (longest prefix match). For example:

```text
10.0.0.0/8       via 192.0.2.1
10.20.0.0/16     via 192.0.2.2
10.20.30.0/24    via 192.0.2.3
```

Destination `10.20.30.45` matches all three, yet the most specific `/24` route is selected unless policy rules or special conditions alter selection.

### Route Lookup for a Specific Destination

A very useful command:

```bash
ip route get 203.0.113.80
ip route get 10.20.30.45 from 192.0.2.25
```

This asks the kernel how it will route a packet to that destination under current state. Output can report `via`, `dev`, `src`, marks, and other details. This is usually stronger evidence than reading routing tables by eye.

Route lookup can depend on source address, `fwmark`, TOS, UID, VRF, or network namespace. When real traffic carries those attributes, reproduce them when running `ip route get`.

## 5. Default Gateways and Misconfigured Routes

A default route handles destinations outside specifically declared networks. If the default gateway is wrong or unreachable, the host may reach its local subnet while failing to reach external networks.

Signs include:

- Pinging addresses in the same subnet succeeds while external addresses fail.
- `ip route get` returns an unexpected interface or gateway.
- The gateway's neighbor entry sits in `INCOMPLETE` or `FAILED`.
- Multiple default routes exist and the active one has an unintended metric or policy.

Check the gateway:

```bash
ip route get 1.1.1.1
ip neigh show
```

`1.1.1.1` is merely an example public IPv4 destination; in enterprise networks, choose an endpoint permitted and reachable under network policy.

Do not add a new default route experimentally without understanding current routes. Changing routes can sever SSH sessions or cut off remote management access.

## 6. Policy Routing, Multiple Tables, and VRFs

Linux supports **policy routing**: routes can be selected using rules beyond destination IP, such as source IP, `fwmark`, or ingress interface.

Inspect rules and tables:

```bash
ip rule show
ip route show table main
ip route show table local
ip route show table 100
```

A rule can direct traffic from a specific source subnet to consult a separate table. This is common on hosts with multiple uplinks, VPNs, or isolated networks.

Conceptual example:

```text
from 198.51.100.0/24 lookup 100
```

This rule directs packets sourced from that subnet to consult table `100` in rule order. Table `100` must contain a matching route; otherwise lookup continues to later rules or fails depending on configuration.

**VRF (Virtual Routing and Forwarding)** isolates routing domains on the same host. Interfaces bound to a VRF use its routing table. During diagnostics, verify which VRF a process or socket resides in; inspecting only `main` may fail to explain actual routing.

## 7. Network Namespaces and Container Networking

A network namespace provides an isolated network stack with its own interfaces, routing tables, neighbor tables, sockets, and firewall state. Containers typically connect to the host through a `veth` pair and a bridge or CNI plugin.

Commands to inspect namespaces:

```bash
ip netns list
ip netns exec app-ns ip -br addr
ip netns exec app-ns ip route
```

Container runtimes may not register named namespaces in `ip netns list`; in that case, locate a process PID and run:

```bash
nsenter -t 1234 -n ip addr
nsenter -t 1234 -n ip route
```

`1234` is an illustrative PID inside the namespace. Appropriate privileges are required, and verify the PID before acting.

When a containerized application cannot connect, running `ip route` on the host alone is rarely enough. Inspect routes and addresses inside the application's network namespace, then trace across `veth`/bridge/host routes outward.

## 8. Neighbor Tables: ARP and NDP

To transmit an Ethernet frame to an IPv4 next hop on the same link, the host must resolve its MAC address. **ARP** maps IPv4 to MAC. For IPv6, **Neighbor Discovery Protocol (NDP)** uses ICMPv6 Neighbor Solicitation/Advertisement along with Router Solicitation/Advertisement.

Inspect neighbor tables:

```bash
ip neigh show
ip -4 neigh show dev enp3s0
ip -6 neigh show dev enp3s0
```

Common Linux states:

| State | General Meaning |
| --- | --- |
| `REACHABLE` | Neighbor was recently confirmed reachable. |
| `STALE` | Entry exists but has not been recently confirmed; may be re-verified on use. |
| `DELAY` | Kernel is waiting before sending a verification probe. |
| `PROBE` | Actively sending probes to verify the neighbor. |
| `INCOMPLETE` | Link-layer address resolution has not completed. |
| `FAILED` | Neighbor resolution failed. |
| `PERMANENT` | Static entry that does not expire automatically like dynamic entries. |

If a same-subnet gateway entry stays `INCOMPLETE` and turns `FAILED`, check VLANs, switch ports, cabling, bridges, ARP/NDP filtering, or the gateway itself. For off-subnet destinations, the host only resolves the gateway's MAC, not the remote destination's MAC.

Do not flush neighbor entries as a first step. Entries refresh automatically; flushing can disrupt traffic and mask symptoms.

## 9. Sockets and Listening Ports

A host with valid IPs and routes still cannot serve traffic if no process is listening on the expected port.

`ss` is the modern socket inspection tool:

```bash
ss -tulpen
ss -ltnp
ss -lunp
ss -tan state established
```

- `-t`: TCP.
- `-u`: UDP.
- `-l`: listening sockets.
- `-n`: numeric addresses/ports, no name resolution.
- `-p`: display owning process if privileges permit.
- `-e`: extended socket info.

Example:

```text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:* users:(('api-server',pid=2100,fd=7))
LISTEN 0 4096 127.0.0.1:9000 0.0.0.0:* users:(('worker',pid=2200,fd=9))
```

A service listening on `127.0.0.1:9000` accepts only loopback connections; clients on other hosts cannot connect to the host's LAN IP on that port. If a service must accept external network traffic, check its bind address, firewalls, and deployment architecture.

With UDP, `LISTEN` does not carry the same semantics as TCP; a UDP socket can bind a port without performing a handshake.

## 10. Reachability Checks with `ping`

`ping` sends ICMP Echo Requests and awaits Echo Replies:

```bash
ping -c 4 192.0.2.1
ping -6 -c 4 2001:db8:10::1
```

`ping` helps test basic IP reachability and measure round-trip time (RTT) and packet loss. However:

- Firewalls may drop ICMP while TCP services remain reachable.
- Some routers rate-limit or deprioritize ICMP.
- Successful Echo Replies do not prove an application TCP/UDP port is open.
- Failed `ping` does not prove the target host is down.
- RTT includes endpoint processing as well as network propagation, not merely link latency.

Specifying a particular source or interface:

```bash
ping -I enp3s0 -c 4 192.0.2.1
ping -I 192.0.2.25 -c 4 203.0.113.80
```

Choosing an interface or source address reproduces a specific path. On multi-homed hosts, default `ping` might pick a different source or route than the real application.

## 11. Testing TCP and UDP at the Transport/Application Layer

To verify whether a TCP port accepts connections, test TCP directly rather than relying solely on `ping`:

```bash
nc -vz 203.0.113.80 443
nc -vz -w 3 192.0.2.40 5432
```

`nc -vz` attempts a TCP handshake without sending application payload. Success shows the TCP handshake completed at that moment; it does not prove HTTP, TLS, authentication, or application logic works.

With UDP, there is no handshake equivalent to TCP. `nc -u` can transmit datagrams, yet zero error output does not prove the remote application received or processed them. Check protocol responses, logs, or packet captures on the receiving side.

### Testing HTTP/HTTPS with `curl`

```bash
curl -v --connect-timeout 3 https://example.test/health
curl -I --connect-timeout 3 http://192.0.2.40:8080/
```

`curl -v` prints client-side resolution, TCP connect, TLS handshake, and HTTP exchange steps. `-I` sends a HEAD request if supported by the server. An HTTP status code proves an HTTP server responded; statuses like 401/403 still confirm network reachability to an HTTP server while access was denied.

Never leave tokens, cookies, or sensitive credentials in command lines or logs when sharing output.

## 12. Tracing Routes and Identifying Path Interruptions

`traceroute` or `tracepath` discovers intermediate hops by incrementing TTL (IPv4) or Hop Limit (IPv6). Routers decrement TTL/Hop Limit and, upon reaching 0, may reply with ICMP Time Exceeded.

```bash
tracepath 203.0.113.80
traceroute -n 203.0.113.80
traceroute -6 -n 2001:db8:20::80
```

Output shows intermediate hops and RTTs. However, a hop showing `*` is not necessarily dropping packets: a router may suppress ICMP replies, rate-limit control traffic, or block traceroute probes while forwarding regular traffic normally.

`traceroute` can use UDP, ICMP, or TCP depending on tool and flags. If a firewall permits only certain protocols, results differ across modes. For HTTPS services, TCP traceroute to port 443 can resemble real traffic more closely, though it still does not replace an actual application connection.

## 13. MTU and Path MTU Discovery

**MTU (Maximum Transmission Unit)** is the maximum link-layer payload size configured for an interface. Standard Ethernet uses a 1500-byte IP MTU; tunnels and VPNs reduce effective MTU due to encapsulation overhead.

If a packet exceeds a link's MTU:

- IPv4 may fragment if DF is unset and policy permits.
- IPv6 routers do not fragment packets; the sender must shrink packet size upon receiving ICMPv6 Packet Too Big.
- If required ICMP messages are blocked, Path MTU Discovery fails, producing connections that complete handshakes yet hang when transferring large payloads.

Check interface MTU:

```bash
ip link show dev enp3s0
```

Probe path MTU with `tracepath`:

```bash
tracepath 203.0.113.80
```

On IPv4 Linux, test unfragmented packets with `ping`:

```bash
ping -M do -s 1472 -c 3 192.0.2.1
```

In IPv4, an 8-byte ICMP header plus 1472-byte payload produces a 1500-byte IP packet (excluding Ethernet headers). Adjust size according to target MTU and path; syntax varies across operating systems. Large ping failures can reflect ICMP blocking rather than a lower MTU.

## 14. Packet Capture with `tcpdump`

`tcpdump` captures packets on an interface and filters using Berkeley Packet Filter (BPF) expressions. It is a key tool for proving whether packets appear at an observation point.

List capturable interfaces:

```bash
sudo tcpdump -D
```

Basic captures:

```bash
sudo tcpdump -ni enp3s0
sudo tcpdump -ni any host 203.0.113.80
sudo tcpdump -ni enp3s0 'tcp port 443'
```

- `-n`: do not resolve addresses or ports to names.
- `-i`: select interface; `any` on Linux captures across interfaces using cooked capture.
- `host`: filter by source or destination IP.
- `tcp port`: filter TCP by port.

Save a capture for offline analysis:

```bash
sudo tcpdump -ni enp3s0 -s 0 -w /tmp/https-test.pcap 'host 203.0.113.80 and tcp port 443'
```

Read the file:

```bash
tcpdump -nn -r /tmp/https-test.pcap
```

`-s 0` requests full packet snaplen in modern `tcpdump` implementations. `.pcap` files can contain payloads, cookies, or sensitive data; restrict file permissions, capture duration, and retention.

### Capturing on the Right Interface

If a host has multiple interfaces, bridges, VLANs, or namespaces, capturing on `any` helps survey quickly but makes it harder to tell which interface carried a packet and can duplicate packets crossing hooks. Once you know the path, capture on the specific ingress/egress interface for clarity.

For containers, capture inside the container namespace or on the corresponding `veth`/bridge/host interface. Capturing on the physical host NIC does not always show packets in the same form or at the desired pre/post-NAT point.

## 15. Reading TCP Handshakes and Failure Signatures

TCP establishes connections via a three-way handshake:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN, ACK
    C->>S: ACK
    Note over C,S: TCP connection established
```

In `tcpdump`, flags such as `S`, `S.`, `.`, or `R` represent SYN, SYN-ACK, ACK, and RST depending on output format.

Common patterns:

| Capture Signature | Possibilities to Check |
| --- | --- |
| Repeated SYN, no SYN-ACK | Packets never reach server, server unresponsive, firewall drop, or broken return path. |
| SYN arrives at server, server sends RST | No listening socket or host/network policy actively resets connections. |
| SYN and SYN-ACK seen on server, client never receives | Return path failure, firewall/NAT issue, or packets dropped after leaving server. |
| Handshake succeeds, then immediate RST | Application, proxy, or policy closes connection right after setup. |
| Heavy retransmissions | Packet loss, congestion, link errors, buffering, or middlebox issues. |
| Zero window | Receiver advertises no remaining receive buffer space at that instant. |

A capture on one endpoint only shows what that endpoint saw. To isolate where packets are lost, capture simultaneously on client, server, and/or intermediate hops where authorized.

## 16. Analyzing DNS, ICMP, and UDP

### DNS

DNS normally uses UDP port 53 and sometimes TCP port 53; DNS over TLS/HTTPS uses different transports. Capture traditional DNS queries:

```bash
sudo tcpdump -ni any 'udp port 53 or tcp port 53'
```

If DNS queries receive no response, check resolvers, routes to DNS servers, firewalls, split DNS, or network policy. If DNS returns the expected IP yet the application still fails to connect, the fault lies beyond DNS.

### ICMP

ICMP conveys control messages such as Echo, Destination Unreachable, Time Exceeded, and Fragmentation Needed (IPv4). IPv6 relies on ICMPv6 for essential operations including NDP and Packet Too Big.

Do not blindly block all ICMPv6, as doing so breaks Neighbor Discovery and Path MTU Discovery. Firewall policies must allow required ICMPv6 types per network design.

### UDP

UDP sends datagrams without establishing a connection beforehand. Lack of a handshake means the sender gets no built-in transport acknowledgment. If an application requires reliability, it must implement timeouts, retries, sequencing, or acknowledgments at the application layer.

## 17. Capturing by Direction and Vantage Point

When troubleshooting a client-to-server connection, capture simultaneously on both sides:

```bash
# On client
sudo tcpdump -ni enp3s0 'host 203.0.113.80 and tcp port 443'

# On server
sudo tcpdump -ni ens5 'host 198.51.100.25 and tcp port 443'
```

Suppose the client sends SYN:

- If the client sees SYN leave its interface yet the server never sees SYN arrive, suspect the network between hosts, routing, ACLs, or middleboxes.
- If the server sees SYN yet sends no SYN-ACK, inspect listening sockets, local firewall, and kernel network stack.
- If the server sends SYN-ACK yet the client never sees it, check return routing, firewalls, or NAT.
- If both see the full handshake yet the application fails, move up to TLS, HTTP, authentication, and application logs.

These deductions depend on capture vantage points and are not absolute proof: NIC offloads, mirroring, asymmetric routing, NAT, and `any`-interface captures can alter how packets appear.

## 18. Offloads and Differences Between Host Captures and the Wire

NICs and kernels commonly use checksum offloading, segmentation offloading (TSO/GSO), and receive coalescing (GRO/LRO) for performance. Consequently, host packet captures may show:

- Checksums not yet computed by the NIC when `tcpdump` inspects egress packets, causing Wireshark to flag invalid checksums even though wire frames are valid.
- Oversized packets larger than MTU appearing before TSO/GSO splits them into link frames.
- Multiple received packets coalesced prior to the capture hook.

Do not conclude a NIC or network is corrupting checksums solely from checksum warnings in a host capture. When wire-level truth is needed, use a network tap or SPAN/mirror port; disabling offloads for testing can degrade performance and should be done carefully.

## 19. NAT, Firewalls, and Asymmetric Routing

A packet may pass through multiple processing stages before leaving a host:

- Local firewalls like `nftables`/`iptables`.
- Connection tracking (`conntrack`).
- NAT or port forwarding.
- Bridges, container networks, or virtual switches.
- External firewalls and routers.

Read-only inspection commands:

```bash
sudo nft list ruleset
sudo iptables -S
sudo iptables -t nat -S
```

Not every system runs `nftables` and `iptables` independently; `iptables` may be an `nft` compatibility frontend. Verify the active backend and management tooling before interpreting rules.

**Asymmetric routing** occurs when request and response follow different paths. Stateful firewalls seeing only one direction often drop the return flow. When a capture at one point shows traffic in only one direction, inspect routes, policies, and NAT/conntrack on both ends.

## 20. Observing IPv6 Separately

IPv6 is not merely IPv4 with longer addresses. Router discovery, neighbor resolution, and MTU handling differ:

- Router Advertisements (RA) can supply default routers and prefixes.
- Neighbor Discovery uses ICMPv6 instead of ARP.
- Link-local addresses often require zone/interface identifiers to specify scope.
- IPv6 routers do not fragment packets; Path MTU Discovery relies on ICMPv6 Packet Too Big.
- Dual-stack hosts may prefer IPv6 even when the IPv6 path is broken, causing slow connection attempts before falling back to IPv4.

Useful commands:

```bash
ip -6 addr show
ip -6 route show
ip -6 neigh show
ping -6 -c 4 2001:db8:20::1
```

When supported by the application, test IPv4 and IPv6 independently to determine whether the fault affects one address family or all connectivity.

## 21. Inspecting Connections with `ss` and Socket Diagnostics

`ss` shows which states sockets are in and which processes own them:

```bash
ss -s
ss -tan
ss -tan state syn-sent
ss -tan state time-wait
ss -tanp '( sport = :443 or dport = :443 )'
```

Common TCP states:

| State | General Meaning |
| --- | --- |
| `LISTEN` | Socket waiting for incoming connections. |
| `SYN-SENT` | Client sent SYN and is waiting for a reply. |
| `SYN-RECV` | Server received SYN and is waiting for ACK to complete the handshake. |
| `ESTAB` | Connection established. |
| `FIN-WAIT-*` | One side is closing the connection via FIN teardown. |
| `CLOSE-WAIT` | Received FIN from peer; local application has not yet closed the socket. |
| `TIME-WAIT` | Waiting state to absorb delayed packets and protect new connections reusing the 4-tuple. |

Many lingering `CLOSE-WAIT` sockets suggest the application is leaking sockets after peers close. Many `TIME-WAIT` sockets are not automatically a bug; `TIME-WAIT` is normal TCP behavior and must be evaluated alongside connection rates and ephemeral port limits.

## 22. Complementary Tools on Windows

If an endpoint runs Windows, built-in tools are available:

```powershell
Get-NetAdapter
Get-NetIPConfiguration
Get-NetRoute
Get-NetNeighbor
Test-NetConnection example.test -Port 443
netstat -ano
```

- `Get-NetAdapter`: adapter status, link speed, and basic info.
- `Get-NetIPConfiguration`: IP addresses and gateways.
- `Get-NetRoute`: routing table.
- `Get-NetNeighbor`: neighbor cache.
- `Test-NetConnection`: reachability and TCP port testing.
- `netstat -ano`: sockets and owning PIDs.

Packet capture on Windows can use Wireshark/Npcap or built-in utilities like `pktmon` depending on OS version. Commands and capture privileges depend on endpoint configuration.

## 23. Systematic Diagnostic Workflow

When an application fails to connect to `service.example.test:443`, proceed in order:

1. **Identify the target:** which IP(s) does DNS return? Are there multiple A/AAAA records? Does failure occur across all addresses?
2. **Check interfaces:** is the active interface UP with carrier and normal error/drop counters?
3. **Check addressing:** are the source IP, prefix, and address state valid?
4. **Check routing:** which gateway, interface, and source does `ip route get <destination>` select?
5. **Check neighbors:** can the host resolve the next hop's MAC address?
6. **Check target sockets:** is the server bound to the right address and port?
7. **Check reachability:** what do `ping`, `tracepath`, and TCP connect report? Do not rely on one probe as sole proof.
8. **Check firewalls/NAT:** are packets dropped, rejected, or address-translated?
9. **Capture on both ends:** does SYN leave the client, reach the server, and return SYN-ACK?
10. **Move up to the application layer:** once TCP establishes, check TLS, HTTP status, authentication, and service logs.

Record timestamps, source/destination IPs and ports, interfaces, namespaces, commands, and outputs. When multiple engineers investigate, consistent timestamps and 5-tuples make cross-capture comparison far easier.

## 24. Practical Example: Gateway Ping Works, Yet API Is Unreachable

Suppose a host has `192.0.2.25/24`, gateway `192.0.2.1`, and target API `203.0.113.80:443`.

```bash
ip -br link
ip -br addr
ip route get 203.0.113.80
ip neigh show dev enp3s0
ping -c 3 192.0.2.1
nc -vz -w 3 203.0.113.80 443
curl -v --connect-timeout 3 https://api.example.test/health
```

Evidence-based interpretation:

- Interface lacks carrier: check cabling, switch port, VLAN, or virtual switch.
- Missing IP or wrong prefix: check DHCP/static configuration and network manager.
- Route lookup picks wrong gateway: check default routes, metrics, and policy rules.
- Gateway neighbor is `FAILED`: check ARP, VLAN, and link layer.
- Gateway ping succeeds yet TCP times out: check upstream routes, firewalls, NAT, and the target server.
- TCP connects yet `curl` reports TLS error: IP/TCP path works; check certificates, SNI, TLS versions, and proxies.
- HTTP returns 401/403: the server responded; inspect credentials and authorization.

## 25. Common Misconceptions

- **“Interface UP means networking works.”** Administrative UP does not guarantee carrier, IP, routes, or reachability.
- **“Having an IP means Internet access works.”** Routes, next-hop resolution, firewalls, and bidirectional paths are still required.
- **“Ping succeeds, so the service works.”** Ping tests only ICMP Echo; TCP ports and applications are separate layers.
- **“Ping fails, so the host is down.”** ICMP may be blocked or rate-limited.
- **“The default route is always used.”** More specific routes, policy rules, VRFs, or namespaces can choose different paths.
- **“A missing hop in traceroute means packets drop there.”** Routers can skip sending TTL-expired replies while still forwarding traffic.
- **“UDP connect works like TCP.”** UDP has no handshake; verify application-layer responses or server-side captures.
- **“A single client-side capture proves where packets drop.”** Compare vantage points—capture both ends whenever possible.
- **“Incorrect checksums in tcpdump prove network corruption.”** Offloads can leave checksums uncomputed at the host capture point.
- **“You can block all ICMPv6 safely.”** Doing so can break NDP and Path MTU Discovery.
- **“Many TIME-WAIT sockets always indicate a leak.”** TIME-WAIT is normal TCP state; evaluate alongside connection volume and resource limits.
- **“Editing routes remotely is harmless.”** A bad route can drop your management session and lock out the host.

## 26. Security and Privacy During Packet Capture

Packet captures can contain application payloads, internal addresses, DNS queries, cookies, tokens, or personal data. Before capturing:

- Pick the narrowest interface and filter that meets the diagnostic goal.
- Capture only as long as necessary.
- Store capture files in locations with restricted permissions.
- Never share `.pcap` files publicly; inspect and sanitize sensitive data before sending.
- Follow administrative authorization and organizational network monitoring policies.
- Delete captures per retention policy once the investigation concludes.

Capturing on an interface typically requires `root` or capabilities like `CAP_NET_RAW`/`CAP_NET_ADMIN`, depending on tools and setup. Do not grant broad privileges to users or containers merely for `tcpdump` convenience.

## 27. Self-Check Exercises

### Exercise 1: Interface UP, Yet Gateway Unreachable

`ip link` shows the interface UP, yet `ip neigh` shows the gateway as `FAILED`. Which layer should you inspect first?

**Solution:** Check link/carrier, VLAN, switch port, bridge, and ARP/NDP on that link. Administrative UP does not guarantee neighbor resolution succeeds.

### Exercise 2: Route Selection

The routing table has `10.0.0.0/8`, `10.20.0.0/16`, and `10.20.30.0/24`. Which route normally matches `10.20.30.45`?

**Solution:** The `/24` route, because longest prefix match selects the most specific prefix unless policy routing or other rules override it.

### Exercise 3: Ping Works, Yet TCP Times Out

The destination responds to ICMP Echo, yet `nc -vz host 443` times out. What is the right conclusion?

**Solution:** IP reachability via ICMP works, but that does not prove TCP port 443 is reachable. Check listeners, firewalls, NAT, and bidirectional TCP paths.

### Exercise 4: Repeated SYN

Client-side capture shows repeated SYN retransmissions with no SYN-ACK. Where else should you capture?

**Solution:** Capture on the server and accessible intermediate network points. If the server sees no SYN, suspect intermediate paths or firewalls; if the server sees SYN without returning SYN-ACK, inspect sockets and local firewalls.

### Exercise 5: Service Bound to Localhost Only

`ss -ltnp` shows a service bound to `127.0.0.1:9000`. Can another host on the LAN reach port 9000 via the server's LAN IP?

**Solution:** Typically no, because the socket binds only to loopback. Configure an appropriate bind address and check firewalls and security policies.

### Exercise 6: Large Packets Hang

TCP handshakes succeed, yet large file transfers hang over a VPN. What is one likely cause to check?

**Solution:** Path MTU Discovery or tunnel MTU. Run `tracepath`, capture ICMP Packet Too Big / Fragmentation Needed, and check path MTUs while also ruling out application bugs.

## Key Takeaways

- Diagnose networking by layers: interface/link → IP/prefix → route/policy → ARP/NDP → sockets → reachability → packets → application.
- `ip link`, `ip addr`, `ip route`, `ip rule`, `ip route get`, and `ip neigh` are foundational tools for inspecting kernel network state.
- Longest prefix match selects the most specific route; policy routing, VRFs, and network namespaces can differ from the `main` routing table.
- Neighbor tables show whether ARP/NDP resolved next hops; off-subnet destinations require the gateway's MAC address.
- `ss` reveals listening sockets, active connections, and TCP states; sockets bound to loopback do not accept LAN traffic.
- `ping` tests only ICMP; `nc` tests TCP connect; `curl` tests TLS/HTTP; UDP requires inspecting application-layer replies.
- `traceroute`/`tracepath` help infer paths, yet non-responding hops do not automatically mean packet loss.
- MTU and Path MTU Discovery affect large packets; essential ICMP—especially ICMPv6—should not be blocked indiscriminately.
- `tcpdump` gives packet evidence at the capture point; dual-end captures determine whether packets drop before or after the server.
- Offloading, NAT, firewalls, asymmetric routing, and namespaces can make captures differ from simplified path assumptions.
- Limit capture duration, narrow filters, and safeguard `.pcap` files because packets may carry sensitive data.
