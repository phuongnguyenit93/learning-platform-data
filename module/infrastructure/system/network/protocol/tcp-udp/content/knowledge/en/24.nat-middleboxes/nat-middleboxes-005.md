# Outbound Connections Succeed While Inbound Connections Fail

A host inside a private network can open outbound connections to the Internet normally, yet external users cannot open new connections inward to that host. This is commonly a consequence of **NAT (Network Address Translation)** combined with a stateful firewall, though it can also result from a service not listening on the right address, host-based firewalls, asymmetric routing, double NAT, or an ISP's CGNAT.

When an internal device initiates an outbound connection, NAT typically creates an address/port mapping and the firewall records flow state. Reply packets matching the already-opened flow can enter under that state. A new connection initiated from the Internet lacks a corresponding mapping or state and is usually dropped. To accept new incoming connections, you must identify which device holds the public address, create forwarding rules for the right protocol/port, and permit the traffic in the firewall per policy.

## 1. Why does outbound work while inbound fails?

Imagine an internal server with private address `192.168.10.20`, a NAT gateway with public address `203.0.113.10`, and an Internet client wanting to reach TCP port `8443`.

When the internal host initiates an outbound connection, NAT can create state like this:

```text
Inside host:       192.168.10.20:51000
Public NAT:        203.0.113.10:62001
Remote server:     198.51.100.40:443
Protocol:          TCP
```

Reply packets from `198.51.100.40:443` back to `203.0.113.10:62001` match the created state. NAT translates the destination back to `192.168.10.20:51000` and the firewall allows packets belonging to the established flow per policy.

Conversely, an Internet client sending a new SYN to `203.0.113.10:8443` does not necessarily have a mapping to `192.168.10.20:8443`. The gateway does not know which internal machine to forward the packet to; the firewall may also treat it as an unpermitted new connection. The packet is dropped or rejected before reaching the server.

```mermaid
flowchart LR
    H[Internal host] -->|Outbound connection from LAN| N[NAT gateway and stateful firewall]
    N -->|Create mapping and state| S[Internet server]
    S -->|Reply matches state| N
    N -->|Reverse-translate to internal host| H
    C2[Other Internet client] -->|New SYN to public IP:port| N
    N -->|No mapping or allow rule| D[Drop or reject]
    D -.->|Cannot reach| H
```

Key point: **the reply direction of an outbound flow** and **a new inbound flow** are two different cases. Outbound working only proves the path and policies for that outbound/return flow work; it does not prove new inbound connections are permitted.

## 2. NAT translation and firewall filtering are two different functions

NAT modifies IP addresses and sometimes ports in a packet. A firewall decides which packets are allowed through. Both functions often live on the same router, yet they should not be treated as a single concept.

| Function | Question It Solves |
|---|---|
| SNAT (Source NAT) | Changes source address on outbound packets, typically so multiple private hosts share a public address |
| PAT/NAPT | Uses ports to distinguish multiple flows when translating multiple hosts/ports through one public address |
| DNAT (Destination NAT) | Changes destination address, typically used to forward connections from a public endpoint to a private server |
| Stateful firewall | Tracks flow state and decides whether to allow packets belonging to established flows or packets opening new flows |
| ACL/stateless filtering | Filters by packet conditions such as address, protocol, and port without necessarily tracking the full connection lifecycle |

Outbound NAT typically creates SNAT/PAT mappings. Inbound server publishing typically requires DNAT or port-forwarding rules alongside firewall allow rules. Some devices auto-create related rules when configuring port forwarding; others require configuring NAT and the firewall separately.

Not every NAT has the same filtering behavior. Mapping behavior and filtering behavior are two distinct characteristics. A NAT may keep mappings endpoint-independent or endpoint-dependent; a firewall may allow or restrict incoming packets by peer address/port. When handling NAT traversal, you need the exact device behavior rather than just calling it a generic "NAT type."

## 3. Port forwarding: delivering new connections to the right internal host

**Port forwarding** is a rule mapping connections arriving at a public IP/port to a server's private IP/port. Example:

```text
Public endpoint:   203.0.113.10:8443/TCP
Forward to:        192.168.10.20:443/TCP

External client
  -> 203.0.113.10:8443
  -> Gateway DNAT
  -> 192.168.10.20:443
  -> Server application
```

For the rule to work, verify all conditions:

1. The gateway actually owns a public address or an upstream device forwards to it.
2. The rule uses the exact protocol (TCP or UDP), public port, and private destination.
3. The server's private IP is stable, usually statically configured or via DHCP reservation.
4. The gateway firewall permits new connections to that exact public endpoint.
5. The host firewall permits traffic to the private port.
6. The application is listening on the right port and interface.
7. The server has a return path going through the corresponding gateway/NAT.
8. External clients are connecting to the right public IP or DNS record.

Example of an internal TCP HTTPS service:

| Component | Example Value |
|---|---|
| Public IP | `203.0.113.10` |
| Public port | `8443/TCP` |
| Private server | `192.168.10.20` |
| Private port | `443/TCP` |
| Host firewall | Allow TCP/443 from permitted sources |
| Gateway | DNAT `203.0.113.10:8443` to `192.168.10.20:443` |

A TCP/8443 rule does not automatically open UDP/8443. TCP and UDP have separate port spaces and require separate policies.

## 4. Double NAT and CGNAT

Port forwarding on a home router is sufficient only if that router directly owns the public address or an upstream router also forwards properly.

### Double NAT

In a double NAT topology, two NAT devices sit in series:

```text
Internet
   |
[ISP router: upstream address]
   |
[Home router: 192.168.1.1 WAN / 10.0.0.1 LAN]
   |
[Server: 10.0.0.20]
```

If both the ISP modem/router and the personal router perform NAT, inbound connections must traverse both layers. You can:

- Put the ISP device into bridge mode if the provider and hardware support it, so the personal router receives the public IP.
- Configure port forwarding on the ISP device to the personal router's WAN IP, and then configure forwarding on the personal router to the server.
- Use DMZ host on the upstream device only when you clearly understand the scope and security policy; DMZ host usually forwards broad unsolicited traffic to one device, so it is not a safe substitute for individual port-forward rules.

The personal router's WAN IP falling within a private or shared address range is a sign of upstream NAT. However, verify the actual topology and the address assigned by the ISP.

### Carrier-Grade NAT (CGNAT)

An ISP may place multiple subscribers behind a NAT sharing public IPv4 addresses. Your home router receives a WAN address in a private range or shared address space, such as `100.64.0.0/10`, instead of a directly reachable public IPv4 address.

Under CGNAT, you do not control the carrier-side NAT. Configuring port forwarding on your home router cannot create mappings on the CGNAT. Valid options depend on the provider and service requirements:

- Request a public IPv4 address or inbound/static IP service from the ISP.
- Use global IPv6 if provided by the ISP and IPv6 firewalls are configured appropriately.
- Use a VPN/tunnel or reverse tunnel from the internal machine to a public endpoint you control.
- Host the service on infrastructure with a public endpoint.

Do not mistake a `100.64.0.0/10` address for a public IPv4 address. This is Shared Address Space reserved for CGNAT environments.

## 5. NAT mappings are timed, especially for UDP

Many NATs and firewalls maintain state by timeout. Mappings are created when matching traffic is seen and can be deleted after an inactivity period.

- TCP state is usually tracked across handshake, data transfer, and connection closure; timeouts differ for established, closing, and half-open states.
- UDP has no handshake or FIN at the transport layer. Devices typically use an idle timeout for UDP mappings; duration depends on the NAT/firewall type and configuration.
- A UDP service may work right after sending an outbound datagram yet fail to receive inbound datagrams after the mapping expires.

If an application needs to retain the ability to receive UDP replies through an outbound mapping, it can send keepalives at an interval suited to device timeouts. Keepalives consume traffic and do not guarantee every NAT/firewall holds mappings indefinitely. For a service that must accept new datagrams from arbitrary peers, outbound keepalives also do not replace port forwarding or inbound policies.

### TCP keepalive does not open a public listener

TCP keepalive can help detect an unresponsive peer or sustain state for an already-established connection depending on the device. It does not turn an outbound TCP connection into a public server capable of accepting new TCP connections on an arbitrary port. Accepting new connections still requires proper public routes/mappings and firewall policies.

## 6. IPv6: not necessarily NAT, yet still firewalled

In IPv6 networks, hosts usually have routable global unicast addresses without needing NAT44/PAT as in IPv4. However, routers and host firewalls can still block new inbound connections by default.

Therefore, if an IPv6 host works outbound but fails inbound:

- Check whether the host has a global unicast address or only link-local/ULA.
- Check bidirectional IPv6 routes.
- Check firewalls on the router and host.
- Check that the application binds to the right IPv6 address or wildcard.
- Check that DNS has the right AAAA record and the client is actually using IPv6.

IPv6 does not mean "every host is wide open to the Internet." Stateful firewalls still commonly permit return traffic for outbound connections while blocking new connections from the Internet. Not needing NAT does not mean not needing protective policies.

## 7. The service may not be listening on the right address or port

Before concluding NAT is blocking inbound traffic, verify the server truly has a socket open on the expected endpoint.

Common scenarios:

- The application binds only to `127.0.0.1`, so it only accepts connections from the host itself.
- The application binds to a different private IP than the one DNAT forwards to.
- The application only opens TCP while the client uses UDP, or vice versa.
- The port configured on the gateway differs from the port the application is listening on.
- The service is stopped, crashed, or listening only inside another container/network namespace.
- Container port publishing is misconfigured or the host firewall blocks the published port.

On Linux:

```bash
ss -lntup
ss -lntp 'sport = :443'
ss -lnup 'sport = :5353'
```

On Windows:

```powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
netstat -ano
```

`ss`/`netstat` shows local sockets listening/bound and their ports; correlate with the PID/process to confirm the right service. For UDP, there is no TCP-like LISTEN state in a TCP state machine, yet a socket can still bind to an address/port to receive datagrams.

## 8. Return path and asymmetric routing

Even when inbound packets reach the server, the connection can still fail if responses leave via the wrong gateway or are blocked by another firewall.

Example:

```text
Inbound:
Client -> Router A -> Server

Return:
Server -> Router B -> Client
```

If Router B lacks corresponding state or reply packets do not pass through the NAT that created the mapping, the NAT/firewall can drop responses or the client fails to receive them. This is an asymmetric routing issue.

Check:

- Server's default gateway.
- Policy routing, multiple NICs, VPNs, and static routes.
- The source address the server chooses when sending responses.
- Firewall state tables in both directions.
- NAT state and routes between upstream/downstream gateways.

For servers with multiple interfaces or multiple Internet uplinks, ensure requests and responses follow paths compatible with stateful firewalls/NAT. Do not just verify SYN reaches the server and conclude inbound works.

## 9. Hairpin NAT: testing the public IP from inside can fail

A client on the same LAN accessing the router's public IP to reach an internal server is the **NAT loopback/hairpin NAT** scenario. Not every router supports or enables this feature.

For example, a LAN machine accesses `203.0.113.10:8443`, while the real server is `192.168.10.20:443`. The router must handle DNAT and usually SNAT so responses return along the right path. Without hairpin support, internal access via the public IP may fail even though external Internet clients can connect.

To distinguish this, test from a truly external network, such as cellular data bypassing the LAN Wi-Fi. If the external test succeeds while the LAN test via public IP fails, check hairpin NAT or use split-horizon DNS so internal clients resolve directly to the private IP.

## 10. NAT traversal for peer-to-peer applications

Some applications need two peers behind NAT to communicate directly. They can use NAT traversal techniques:

- **STUN** helps an endpoint discover the address/port observed by a STUN server and certain NAT characteristics.
- **ICE** gathers and tests path candidates, potentially choosing a direct path or a relay.
- **TURN** forwards traffic via a relay when direct connectivity cannot be established.
- **Hole punching** has both peers send outbound traffic nearly simultaneously to create suitable mapping/filter state on certain NAT types.

These techniques do not guarantee direct connections across every NAT/firewall. Symmetric mapping, endpoint-dependent filtering, CGNAT, firewall policies, and timeouts can make direct paths fail; relays are a common fallback.

STUN is not a tool to arbitrarily open ports on a router and does not replace firewall rules. TURN relays require an accessible public service and incur bandwidth/latency costs. ICE typically combines multiple candidates and tests connectivity rather than assuming a single NAT type suffices to predict results.

## 11. UPnP, NAT-PMP, and PCP

Some gateways support protocols for LAN devices to request port mappings:

- **UPnP IGD** allows applications to ask the gateway to create or delete port mappings.
- **NAT-PMP** and **PCP (Port Control Protocol)** provide ways to request mappings through a NAT gateway per their specifications.

These mechanisms can be convenient for games, media, or peer-to-peer apps, though support and policies depend on the router/ISP. Do not enable broad automatic mapping management on untrusted networks; restrict which devices may request mappings, lease durations, and open ports. A mapping successfully created on a home router also cannot bypass upstream CGNAT unless the ISP supports corresponding mapping requests.

## 12. Hop-by-hop diagnostic workflow

When outbound works but inbound fails, do not start by changing multiple firewall rules at once. Identify where the packet stops.

### Step 1: verify the public endpoint

- Check the public IPv4/IPv6 assigned by the ISP and compare it with the router's WAN address.
- If the WAN IP is private or in `100.64.0.0/10`, look for upstream NAT/double NAT/CGNAT.
- Check that DNS A/AAAA records point to the current public address.
- Confirm the test client is outside the LAN to rule out hairpin NAT.

### Step 2: verify the service on the host

- Confirm the service is running.
- Check that the TCP listener or UDP socket is bound to the right private IP/port.
- Check that the bind address is not solely loopback.
- Check the host firewall, container port publishing, and namespaces.
- Try connecting from another host on the same LAN to the private IP/port.

### Step 3: verify NAT and the gateway firewall

- Check that the DNAT/port-forward rule matches the right protocol, public port, and private destination.
- Check firewall allow rules for the required sources.
- Check rule order, zones/interfaces, and drop logs.
- If double NAT is present, check mappings on both the upstream device and personal router.
- If CGNAT is present, determine an appropriate public endpoint or tunnel option.

### Step 4: capture packets at multiple points

| Capture Point | Question |
|---|---|
| Outside the gateway | Does the SYN or UDP datagram arrive at the public IP? |
| LAN behind the gateway | Was the packet DNATed and forwarded to the private host? |
| On the server | Does the packet reach the host NIC/socket? |
| Return direction | Does the server send SYN-ACK/UDP response, and which gateway does it traverse? |

For TCP:

- No SYN on WAN: check client, DNS, ISP routing, or upstream firewalls.
- SYN on WAN but no SYN on LAN: check DNAT and the gateway firewall.
- SYN on server but no SYN-ACK: check service listener, host firewall, and TCP stack.
- SYN-ACK on server but client does not receive it: check return routes, NAT state, and return-path firewalls.
- Handshake completes but application fails: check protocol, TLS, authentication, and service logic.

For UDP, there is no standard handshake to verify the path. Use dual-end packet captures, application-layer sequence/message IDs, and protocol responses/telemetry if available. One successful outbound datagram does not prove a new inbound datagram will be permitted.

## 13. Observation tools and packet capture

### Linux

Check sockets:

```bash
ss -lntup
ip route
ip rule
```

Capture TCP SYN to the service port:

```bash
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

Capture UDP to the service port:

```bash
sudo tcpdump -nn -i any 'udp port 5353'
```

Inspect conntrack on Linux if tools and modules are available:

```bash
sudo conntrack -L
sudo conntrack -E
```

`conntrack -L` displays currently tracked flow states; `conntrack -E` streams state events. Appropriate privileges and the corresponding package are required. Output depends on the kernel and conntrack configuration.

### Windows

Check routes and sockets:

```powershell
Get-NetRoute
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
Get-NetFirewallProfile
```

You can use Windows Defender Firewall logging or Windows Filtering Platform diagnostics to find drop rules. `Test-NetConnection` is useful for TCP from a client machine:

```powershell
Test-NetConnection 203.0.113.10 -Port 8443 -InformationLevel Detailed
```

This command tests TCP connectivity from where it is run; it does not test UDP and does not replace captures on the server/gateway.

### Wireshark display filters

| Filter | Purpose |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | New SYN from client |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | Returning SYN-ACK |
| `tcp.port == 8443` | TCP traffic with one side using port 8443 |
| `udp.port == 5353` | UDP traffic with one side using port 5353 |
| `icmp || icmpv6` | Error or unreachable ICMP/ICMPv6 messages |

Host captures can be affected by offloading; for NAT issues, simultaneous captures on the gateway's WAN and LAN are usually more helpful than a single capture on the server.

## 14. Example analysis of a failed inbound TCP connection

Suppose:

```text
Public endpoint: 203.0.113.10:8443/TCP
Private server:  192.168.10.20:443/TCP
Client:          198.51.100.77:53000
```

Packet capture on the gateway WAN shows:

```text
198.51.100.77:53000 -> 203.0.113.10:8443  SYN
```

Yet the LAN capture shows no packet to `192.168.10.20:443`. This narrows the investigation to the gateway: unmatched DNAT rule, firewall drop, wrong interface/zone, wrong protocol/port, or rule not applied to the right public IP.

If the LAN capture shows:

```text
198.51.100.77:53000 -> 192.168.10.20:443  SYN
```

yet the server returns no SYN-ACK, check `ss -lntp`, bind address, host firewall, and TCP stack state. If the server sends SYN-ACK yet the WAN capture does not show it leaving, check gateway state, return routes, and return-path policies.

Do not conclude NAT is working just because SYN appears on WAN; you must see the packet translated/forwarded properly into the LAN and the reply returning to the right client.

## 15. Misconceptions to avoid

**"Outbound working means inbound ports are open too."** Incorrect. Outbound creates state/mappings for specific flows; new inbound connections require separate mappings and policies.

**"NAT and firewall are the same function."** Incorrect. NAT translates addresses/ports; a firewall decides which packets are allowed through. They often cooperate but must be checked separately.

**"Port forwarding on a home router is always enough."** Incorrect if double NAT or CGNAT sits upstream. Mappings are needed at each layer, or a public endpoint capable of accepting connections.

**"IPv6 has no NAT so inbound is always open."** Incorrect. Stateful firewalls on routers or hosts can still block new connections.

**"TCP keepalive opens a port for new clients to connect inward."** Incorrect. Keepalive belongs to an existing TCP connection and does not create listeners or arbitrary inbound server mappings.

**"UDP has no handshake so you cannot tell whether packets arrived."** Not entirely true. UDP has no standard ACK, yet applications can define responses, sequence IDs, or telemetry to confirm at the application layer.

**"Testing the public IP from inside the LAN always reflects results from the Internet."** Incorrect. The router may not support hairpin NAT; test from an external network.

**"STUN automatically opens ports on every NAT."** Incorrect. STUN helps discover addresses and NAT characteristics; direct traversal can still fail and require a TURN relay.

## 16. Troubleshooting checklist

When an internal host connects outbound fine yet fails to receive inbound connections:

1. Note exact protocol, public IP, public port, private IP, private port, and test client source.
2. Verify the service is listening/bound to the right address and port on the host.
3. Test from another machine on the LAN to isolate host/application errors from NAT.
4. Compare the router's WAN IP with the public IP observed from the Internet to spot double NAT/CGNAT.
5. Check DNAT/port forwarding and firewall rules across every NAT layer.
6. Check host firewall, container mappings, and network namespaces.
7. Capture packets on WAN, LAN, and server to pinpoint where packets stop.
8. Check return routes, multiple NICs, VPNs, and asymmetric routing.
9. For UDP, inspect mapping timeouts, keepalives, sequence IDs, and application responses.
10. For IPv6, verify global addresses, routes, and firewalls instead of looking for NAT port mappings.
11. Test from a truly external network to rule out hairpin NAT.
12. After fixing, open only the necessary protocol/port and source scope; document rules and verify with bidirectional captures.

Outbound success alongside inbound failure usually stems from the difference between reply traffic for a stateful flow and a new connection from the Internet. Checking the public endpoint, NAT mapping, firewall policy, service listener, and return path hop by hop reveals where packets stop. Port forwarding solves only part of the path; the gateway, host, and application must all be configured properly.
