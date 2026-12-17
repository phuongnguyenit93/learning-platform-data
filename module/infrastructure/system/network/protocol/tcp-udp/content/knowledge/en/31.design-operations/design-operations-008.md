# Evaluating IPv4, IPv6, NAT, and Firewall Compatibility

A TCP/UDP service can work smoothly over IPv4 yet fail when clients use IPv6, when DNS returns both A and AAAA records, or when traffic traverses NAT, firewalls, or single-stack networks. Therefore, checking that "the port is open" is not enough. You must evaluate the entire path from name resolution, address selection, socket binding, routing, address translation, and packet filtering through to the return path.

IPv4 and IPv6 both carry TCP/UDP, yet differ in headers, addressing, neighbor discovery mechanisms, and certain packet-handling rules. NAT, ubiquitous in IPv4, is not mandatory in IPv6. Firewalls still need to govern IPv6 traffic; omitting IPv6 from policies can create a different access posture than IPv4.

After this lesson, you will be able to:

- Determine whether an application supports IPv4, IPv6, or dual-stack.
- Verify DNS A/AAAA records, routes, socket bindings, and client address selection.
- Explain NAT44, CGNAT, NAT64, DNS64, and 464XLAT at an operational level.
- Distinguish NAT from stateful firewalls and understand why IPv6 still requires firewalls.
- Test TCP and UDP across IPv4/IPv6, including both forward and return paths.
- Identify ICMP, Path MTU Discovery, fragmentation, and IPv6 Neighbor Discovery issues.
- Use Linux and Windows tools to verify compatibility.
- Build a compatibility test matrix and a safe dual-stack rollout plan.

## 1. IPv4, IPv6, and Dual-Stack

IPv4 uses 32-bit addresses, typically written as four decimal octets, such as `192.0.2.10`. IPv6 uses 128-bit addresses, typically written as colon-separated hexadecimal groups, such as `2001:db8:10::10`.

TCP and UDP run over both address families. Differences lie at the IP layer and in how applications and OSes create sockets, resolve names, route traffic, and process packets.

| Property | IPv4 | IPv6 |
|---|---|---|
| Address length | 32 bits | 128 bits |
| Example | `192.0.2.10` | `2001:db8::10` |
| Base IP header | 20 bytes, longer with options | Fixed 40 bytes; extension headers when present |
| Broadcast | Has IPv4 broadcast | No broadcast; uses multicast and anycast |
| Neighbor discovery | ARP | Neighbor Discovery over ICMPv6 |
| Router fragmentation | Possible if DF is not set | Routers do not fragment; sender may use Fragment header |
| IP header checksum | Has IPv4 header checksum | No IPv6 header checksum |
| Common NAT | NAT44/PAT is common | No NAT needed for address expansion; NAT66/NAT64 may exist by architecture |

**Dual-stack** means a host or service can communicate over both IPv4 and IPv6. It does not automatically guarantee both paths work: DNS, sockets, routes, firewalls, NAT, and upstreams must all be configured accordingly.

```text
                    DNS: A + AAAA
                         |
                 +-------+-------+
                 |               |
              IPv4 path        IPv6 path
                 |               |
             NAT44/route      IPv6 route
                 |               |
             Firewall v4     Firewall v6
                 |               |
                 +-------+-------+
                         |
                    TCP / UDP
                         |
                      Service
```

A server might listen on IPv4 while failing to listen on IPv6, or vice versa. A firewall might allow TCP/443 over IPv4 while blocking TCP/443 over IPv6. A client might resolve both A and AAAA records while only one route actually works.

## 2. DNS A/AAAA and Address Selection

DNS commonly uses:

- **A record:** maps a name to an IPv4 address.
- **AAAA record:** maps a name to an IPv6 address.

Illustrative example:

```text
api.example.test.  A      192.0.2.40
api.example.test.  AAAA   2001:db8:40::40
```

A dual-stack client can receive both record types. How the client orders and attempts addresses depends on OS, resolver, networking library, and address-selection algorithm. Never assume clients always try IPv4 first or IPv6 first.

### Happy Eyeballs

Happy Eyeballs refers to techniques helping dual-stack clients avoid long stalls when one address family has a broken path. Clients can attempt connections across IPv6 and IPv4 addresses with controlled stagger delays, then adopt the first valid connection that succeeds. Modern behavior is described in RFC 8305.

Happy Eyeballs improves client experience, yet it cannot fix misconfigured servers or firewalls. If IPv6 consistently fails and clients fall back to IPv4, the service may appear healthy even though the IPv6 path is broken.

### Checking DNS

Linux/macOS:

```bash
dig A api.example.test
dig AAAA api.example.test
getent ahosts api.example.test
```

Windows:

```powershell
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
```

Inspect both record types, TTLs, the active resolver, and results from actual client networks. A machine may use a different DNS resolver over a VPN, inside a container, or on an enterprise network.

### DNS64

In an IPv6-only network, clients may only be able to send IPv6 packets while a target server only has an IPv4 address. DNS64 can synthesize an AAAA record from an A record by embedding the target IPv4 address inside an IPv6 prefix reserved for NAT64. The client connects to the synthesized IPv6 address, and the NAT64 translator converts traffic to IPv4.

DNS64 is not ordinary DNS inventing a real server address. The synthesized address is meaningful only when the client routes through the matching NAT64 translator. End-to-end DNSSEC validation and applications inspecting raw DNS responses may require explicit DNS64 compatibility.

## 3. IPv4 and IPv6 Sockets

The Socket API generally separates address families:

- `AF_INET`: IPv4 socket.
- `AF_INET6`: IPv6 socket.
- `SOCK_STREAM`: typically used for TCP.
- `SOCK_DGRAM`: typically used for UDP.

Python example creating separate TCP sockets per address family:

```python
import socket

ipv4_listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
ipv4_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ipv4_listener.bind(("0.0.0.0", 8080))
ipv4_listener.listen()

ipv6_listener = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
ipv6_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ipv6_listener.bind(("::", 8080))
ipv6_listener.listen()
```

This example uses two separate listeners. Whether both sockets can bind port 8080 simultaneously depends on `IPV6_V6ONLY`, OS, and system configuration. If an IPv6 wildcard socket also accepts IPv4-mapped connections, binding a separate IPv4 wildcard socket on the same port can conflict.

### IPv4-Mapped IPv6 Addresses

Some systems allow a dual-stack IPv6 socket to accept IPv4 connections and represent the IPv4 peer as an IPv4-mapped IPv6 address, such as `::ffff:192.0.2.25`. This is an API representation; packets on the wire remain IPv4.

Applications must normalize addresses before applying ACLs, logging, rate limiting, or comparing client identities. Otherwise, the same IPv4 client can appear in two different formats depending on which socket accepted it.

### `IPV6_V6ONLY`

The `IPV6_V6ONLY` socket option controls whether an IPv6 socket accepts IPv4-mapped connections or IPv6 only. Defaults vary by OS and system configuration; do not rely on implicit defaults.

If you want an IPv6-only listener:

```python
import socket

sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
sock.bind(("::", 8080))
sock.listen()
```

If you want dual-stack via a single socket, verify OS support and set `IPV6_V6ONLY` explicitly, then test connections from both IPv4 and IPv6 clients. For services needing consistent cross-platform behavior, two dedicated listeners are often easier to observe and control.

### Wildcards vs. Specific Addresses

| Bind address | Meaning |
|---|---|
| `0.0.0.0:8080` | Listens on eligible IPv4 interfaces |
| `127.0.0.1:8080` | IPv4 loopback only |
| `192.0.2.10:8080` | One specific IPv4 address |
| `[::]:8080` | IPv6 wildcard; dual-stack capability depends on `IPV6_V6ONLY` |
| `[::1]:8080` | IPv6 loopback only |
| `[2001:db8::10]:8080` | One specific IPv6 address |

Binding to loopback limits access to the host itself. Wildcard binds expose the service across interfaces, requiring firewalls to restrict allowed sources appropriately.

### IPv6 Link-Local and Zone IDs

IPv6 link-local addresses typically belong to `fe80::/10` and are valid only on a single link. On multi-interface hosts, a zone ID identifies the interface, such as `fe80::1%eth0` in certain CLIs or APIs. Never use link-local addresses as network-wide server addresses.

## 4. NAT44, PAT, and CGNAT

**NAT44** translates IPv4 addresses to IPv4 addresses. **PAT** (Port Address Translation), often called NAT overload, lets multiple private clients share one public IPv4 address by mapping distinct source ports.

Example:

```text
Client A 10.0.0.10:51000 ----+
                              +--> NAT gateway
Client B 10.0.0.11:51000 ----+       |
                                      +--> 198.51.100.5:62001 -> server
                                      +--> 198.51.100.5:62002 -> server
```

The NAT gateway stores mappings so return packets translate back to the right client. Mappings can expire based on TCP/UDP timeouts or get cleared when state tables fill, nodes fail over, or configuration changes.

### Carrier-Grade NAT (CGNAT)

CGNAT places NAT inside the service provider's network. A customer router may already NAT private addresses to a shared address range `100.64.0.0/10`, which the ISP then NATs again to a public IPv4 address. Users may sit behind two or more layers of NAT.

Operational consequences:

- Inbound connections to clients are difficult or impossible without supported relays or mappings.
- Public source ports may differ from local ports.
- Multiple subscribers share one public IPv4 address; logs containing only public IPs cannot identify individual subscribers.
- UDP mapping timeouts can disrupt voice, games, VPNs, or real-time protocols.
- Port forwarding on a home router cannot control ISP-side CGNAT.

When diagnosing, check whether the router's WAN address is a public IPv4 address or falls in a private/shared range. Under CGNAT, coordinate with the ISP or use outbound tunnels/relays instead of adjusting home-router NAT alone.

## 5. IPv6 Does Not Need NAT for Routing, Yet Still Needs Firewalls

IPv6 has a vast address space and commonly assigns global unicast addresses directly to interfaces. That does not mean every IPv6 host should be reachable from the Internet.

In IPv4, many networks rely on NAT44 and inadvertently treat the absence of inbound mappings as a security boundary. NAT does not replace firewall policy. With IPv6, stateful firewalls must permit desired traffic and block unwanted traffic by address, protocol, port, interface, and connection state.

Principles:

- Enforce ingress and egress policies for both IPv4 and IPv6.
- Open only required TCP/UDP ports and restrict source prefixes where appropriate.
- Maintain state tracking to allow return packets for permitted flows.
- Permit required ICMPv6 messages for Neighbor Discovery and Path MTU Discovery.
- Review IPv6 extension header and fragment policies against actual needs.
- Ensure logging, monitoring, and incident response cover IPv6 as well.
- Never rely on NAT as an access-control mechanism.

If a firewall only defines IPv4 rules, IPv6 traffic may hit a different default policy. This is a common reason services become "unexpectedly exposed" or "broken on IPv6 only."

## 6. NAT64, DNS64, and 464XLAT

IPv6-only networks still need access to many IPv4 services. Several transition mechanisms exist.

### NAT64

NAT64 translates packets between IPv6 clients and IPv4 servers. In common stateful NAT64 deployments, the translator keeps mappings for bidirectional translation. The client sends IPv6 packets to a synthesized address under a NAT64 prefix; the translator converts them to IPv4 toward the server.

NAT64 does not make every IPv4-only application work automatically. Apps that hardcode IPv4 literals, embed IPv4 addresses inside payloads, or use protocols unsupported by the translator can fail.

### DNS64

DNS64 synthesizes AAAA records from A records when an IPv6 client queries a name that only has IPv4 records. The IPv6 client connects to the synthesized address, and routing carries packets through NAT64.

```text
IPv6-only client
       |
       | DNS query AAAA
       v
     DNS64 ---- IPv4 server's A record
       |
       | synthesized AAAA
       v
Client sends IPv6 packet
       |
       v
     NAT64 translator
       |
       | IPv4 packet
       v
   IPv4-only server
```

If an application performs end-to-end DNSSEC validation or inspects raw DNS records itself, verify compatibility with DNS64 synthesis. Also test using the exact resolver the client uses.

### 464XLAT

464XLAT combines a client-side translator (CLAT) with a network-side translator (PLAT, typically NAT64). It lets certain IPv4-only apps run across IPv6-only access networks by translating the app's IPv4 packets to IPv6 and back at the provider edge.

The application sees IPv4 while the access network carries IPv6 underneath. Behavior depends on OS, carrier, and implementation; never assume every IPv6-only device has a CLAT.

## 7. Stateful Firewalls with TCP and UDP

Stateful firewalls track flows to apply policy to new packets and packets belonging to established flows.

### TCP

Firewalls can identify connection-opening SYNs, track state, and permit matching response packets. However, firewall state tracking is not identical to a full endpoint TCP state machine. A rule allowing TCP/443 can still fail if SYN-ACK returns along another path, NAT mappings mismatch, or a policy blocks one direction.

### UDP

UDP has no transport handshake. Firewalls usually create pseudo-state when observing outbound datagrams or policy-matched datagrams, then permit responses until an idle timeout expires. If a flow goes idle too long, state expires and subsequent datagrams may be treated as new traffic.

For UDP services receiving unsolicited inbound traffic, firewalls need explicit inbound rules. You cannot rely on "UDP established" in the same sense as TCP.

### IPv4 and IPv6 Policies Must Match Intentionally

Verify individually:

- Source/destination address family.
- Ingress/egress interface or zone.
- Protocol (TCP/UDP/ICMP/ICMPv6).
- Source/destination ports.
- Connection state and timeouts.
- NAT/translation rules if present.
- Logging and default action.

IPv4 rules do not automatically cover IPv6. A rule for `0.0.0.0/0` does not include `::/0`.

## 8. ICMP, ICMPv6, and Path MTU Discovery

ICMP is not just for `ping`. ICMP messages are essential for network operation and for endpoints to detect path errors.

### IPv4

ICMPv4 carries Destination Unreachable, Time Exceeded, and Fragmentation Needed (used in Path MTU Discovery scenarios). Blocking all ICMPv4 on a firewall can break PMTU Discovery, causing connections to finish handshakes yet stall when sending large payloads.

### IPv6

ICMPv6 is even more critical because foundational IPv6 functions rely on it:

- Neighbor Solicitation/Advertisement for Neighbor Discovery.
- Router Solicitation/Advertisement for router discovery.
- Packet Too Big for Path MTU Discovery.
- Time Exceeded and Destination Unreachable for error reporting.
- Certain multicast management messages.

Never block ICMPv6 wholesale. Firewalls should permit required ICMPv6 types with appropriate scope and rate limits. Blocking Packet Too Big creates PMTU black holes; blocking Neighbor Discovery can stop hosts from resolving their next hop.

### PMTU Black Hole

A connection may finish its TCP handshake because SYN/SYN-ACK are small, while larger data packets drop when exceeding a link's MTU along the path. If ICMP Fragmentation Needed or ICMPv6 Packet Too Big fails to reach the sender, the sender keeps transmitting oversized packets and retransmitting without progress.

Common symptoms:

- Small connections or small pings succeed.
- Certain large requests/responses hang.
- TCP retransmissions cluster on large packets.
- VPN/tunnel or firewall-traversed paths fail while local LAN paths work.

Check MTU on every interface, tunnel overhead, ICMP Packet Too Big/Fragmentation Needed handling, and captures at both ends. Never assume small pings succeeding means all packet sizes can pass.

## 9. Fragmentation: Differences Between IPv4 and IPv6

In IPv4, routers can fragment packets exceeding MTU when DF does not forbid it. The destination endpoint reassembles fragments before passing the datagram up to TCP/UDP.

In IPv6, routers do not fragment packets. When a packet is too large, the router sends ICMPv6 Packet Too Big so the source shrinks packet sizes or fragments at the source under IPv6 rules.

| Aspect | IPv4 | IPv6 |
|---|---|---|
| Router fragmentation | Possible if DF is unset | No |
| Source fragmentation | Can use IPv4 fragmentation | Can use Fragment extension header |
| PMTU signal | ICMP Destination Unreachable / Fragmentation Needed | ICMPv6 Packet Too Big |
| Firewall fragment handling | May require reassembly/state-aware filtering | Extension/fragment header policy must be supported |

Fragmentation increases the risk of losing an entire datagram if a single fragment drops. Firewalls and middleboxes also handle fragments inconsistently; the first fragment carries TCP/UDP ports while trailing fragments lack transport headers, causing port-based ACLs to behave unpredictably.

Good designs avoid relying on IP fragmentation by respecting Path MTU, applying MSS clamping on tunnels where appropriate, and keeping UDP datagrams small enough.

## 10. IPv6 Neighbor Discovery and Multicast

IPv4 commonly uses ARP to resolve the MAC address of an on-link next hop. IPv6 uses Neighbor Discovery Protocol (NDP) over ICMPv6, relying on solicited-node multicast and Neighbor Solicitation/Advertisement to resolve link-layer addresses.

Switches or firewall policies that mistakenly block required multicast/ICMPv6 traffic can cause:

- Hosts failing to resolve the gateway's or on-link peer's MAC address.
- IPv6 connections failing despite valid DNS AAAA records and routes.
- Neighbor entries stuck in `INCOMPLETE` or `FAILED`.
- Router discovery or SLAAC failing to behave as expected.

Inspect on Linux:

```bash
ip -6 neigh show
ip -6 route show
ip -6 addr show
```

Inspect on Windows:

```powershell
Get-NetNeighbor -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetIPAddress -AddressFamily IPv6
```

If neighbor resolution fails, check same-link/VLAN membership, multicast filtering, ICMPv6 policy, and router config. Do not hardcode static MACs or disable NDP just to "make ping work."

## 11. IPv6 Extension Headers and Firewall Middleboxes

IPv6 uses extension headers for optional capabilities beyond the base header, such as Fragment, Routing, Destination Options, and Authentication Header. Not every IPv6 packet places the transport header immediately after the 40-byte base header.

Some firewalls, load balancers, or packet-inspection appliances handle extension headers incompletely or enforce strict policies, dropping IPv6 packets even when TCP/UDP port rules appear correct.

When diagnosing:

- Inspect packet captures for extension headers or fragment headers.
- Verify firewall firmware/version supports the required header types.
- Check drop counters/reasons on middleboxes.
- Do not permit all extension headers indiscriminately; enforce policy per service requirements and security standards.
- Ensure devices do not assume a fixed TCP/UDP header offset immediately after the IPv6 base header.

## 12. TCP and UDP Across NAT and Firewalls

### TCP Through NAT

NATs typically track TCP tuples and state to translate source/destination addresses and ports. TCP connections carry handshakes, sequence numbers, and FIN/RST flags, which NATs/firewalls use to manage mappings and timeouts. A TCP connection can drop when mappings expire, appliances fail over without state sync, or return routing bypasses the NAT.

### UDP Through NAT

UDP has no FIN or handshake. NATs typically create a mapping upon seeing a datagram and retain it for an idle timeout. With no traffic during that window, the mapping can be deleted, causing subsequent datagrams to receive a different public port or lose return reachability.

### What Applications Must Know

- TCP keepalive or application heartbeats can detect dead peers, though intervals should not be overly aggressive.
- UDP application heartbeats can keep NAT mappings alive, balancing traffic cost against timeout length.
- Source ports can change on NAT rebinding or reconnect.
- Never treat public IP/port as a durable user identity.
- UDP protocols need timeouts, retry budgets, deduplication, and resume semantics if sessions matter.

## 13. Checking Firewalls on Linux

Linux may use `nftables`, `iptables`, `firewalld`, or another management tool. Inspect the active data plane.

With `nftables`:

```bash
sudo nft list ruleset
```

Inspect rule counters when enabled. Some tables/chains use the `inet` family to cover both IPv4 and IPv6; `ip` covers IPv4 only and `ip6` covers IPv6 only. Read families and hooks carefully before concluding rules cover both families.

With `iptables`:

```bash
sudo iptables -S
sudo ip6tables -S
sudo iptables -L -n -v
sudo ip6tables -L -n -v
```

`iptables` and `ip6tables` typically manage IPv4 and IPv6 rules separately, even when backed by the nft compatibility layer. Never check only `iptables` and assume IPv6 has equivalent protection.

With `firewalld`:

```bash
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all
```

Check zones/interfaces, source bindings, services, and rich rules. Runtime and permanent configs can differ; inspect both when troubleshooting post-reboot changes.

## 14. Checking Firewalls on Windows

PowerShell:

```powershell
Get-NetFirewallProfile
Get-NetFirewallRule -Enabled True
Get-NetFirewallRule -Enabled True |
    Get-NetFirewallPortFilter
```

Inspect address filters and application/service filters when needed:

```powershell
Get-NetFirewallRule -Enabled True |
    Get-NetFirewallAddressFilter
```

Windows Firewall rules can specify `Any`, IPv4, or IPv6 addresses/prefixes in local or remote address scopes. Verify Domain/Private/Public profiles and active interfaces. A rule opening a port does not necessarily permit both TCP and UDP; check the protocol field.

You can also inspect current policies with `netsh advfirewall`:

```powershell
netsh advfirewall show allprofiles
netsh advfirewall firewall show rule name=all
```

Never disable the entire firewall on production machines to test connectivity. Create a tightly scoped test rule matching protocol, port, profile, and allowed source prefix, then delete or restore it afterward.

## 15. Checking Routes and Connectivity by Address Family

Do not test only with a DNS name or plain ping. Force tools to use each address family explicitly so you know which path works.

Linux:

```bash
ip -4 addr show
ip -6 addr show
ip -4 route show
ip -6 route show
ip route get 192.0.2.40
ip -6 route get 2001:db8:40::40
```

Windows:

```powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Test TCP ports on Linux:

```bash
nc -4 -vz api.example.test 443
nc -6 -vz api.example.test 443
```

Options vary across `nc` implementations; check `nc -h`. A successful TCP connection confirms the handshake reached the selected endpoint, not that the application handles requests properly.

Windows:

```powershell
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
```

`Test-NetConnection` may select an address via OS/resolver rules. To force IPv4/IPv6, inspect DNS outputs and use literal addresses or family-explicit socket scripts; do not draw conclusions from a test that does not record which target address was used.

## 16. Testing HTTP/TLS over IPv4 and IPv6

With `curl`, force the address family:

```bash
curl -4 -v https://api.example.test/health
curl -6 -v https://api.example.test/health
```

Compare:

- Actual IP address connected.
- DNS A/AAAA chosen.
- Whether the TCP handshake completed.
- TLS handshake and certificate validation.
- HTTP status and response time.
- Whether redirects or proxy environment variables interfered.

When specifying an IPv6 literal in a URL, wrap it in square brackets:

```text
https://[2001:db8:40::40]/health
```

When using `--resolve`, supply host, port, and address family properly to preserve hostname/SNI while pinning the IP. Never use `-k` or disable certificate validation as a default workaround; doing so hides real TLS errors.

## 17. Testing UDP by Address Family

UDP has no transport handshake, so a successful datagram send command does not prove the receiver received it.

On Linux, `nc` can send UDP test probes depending on implementation:

```bash
printf 'probe-v4\n' | nc -4 -u -w 1 192.0.2.40 9000
printf 'probe-v6\n' | nc -6 -u -w 1 2001:db8:40::40 9000
```

Seeing no reply from `nc -u` does not prove a firewall dropped UDP; the server may not echo, the protocol may ignore the test payload, or the tool may not surface delivery status.

For meaningful tests, use a test receiver logging sequence/request IDs and echoing replies. Capture on both sender and receiver while checking firewall counters, socket bindings, and UDP receive errors.

### IPv6 UDP Socket Bind

```python
import socket

sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
sock.bind(("::", 9000))

while True:
    data, peer = sock.recvfrom(2048)
    print("received", len(data), "bytes from", peer)
```

This example creates an IPv6-only socket. To receive IPv4, use a separate IPv4 socket or an OS-verified dual-stack configuration. UDP `connect()` creates no reliability; it merely sets a default peer on the socket.

## 18. ICMPv4/ICMPv6 and Ping/Traceroute Tools

Linux:

```bash
ping -4 -c 4 api.example.test
ping -6 -c 4 api.example.test
traceroute -4 api.example.test
traceroute -6 api.example.test
```

Some systems use `tracepath`, `mtr`, or `traceroute` with different flags. On Windows:

```powershell
ping -4 api.example.test
ping -6 api.example.test
tracert -4 api.example.test
tracert -6 api.example.test
pathping api.example.test
```

Failed pings do not necessarily mean TCP/UDP services are down; firewalls may drop Echo Request/Reply while permitting service traffic. Successful pings likewise do not prove TCP/UDP ports are open.

Traceroute may omit hops when routers/firewalls suppress or rate-limit ICMP Time Exceeded. Do not conclude packets stopped at the last displayed hop if the destination remains reachable via another probe.

## 19. Capturing IPv4, IPv6, ICMP, and NAT

`tcpdump` can filter by address family and protocol:

```bash
sudo tcpdump -ni eth0 'ip and (tcp or udp)'
sudo tcpdump -ni eth0 'ip6 and (tcp or udp)'
sudo tcpdump -ni eth0 'icmp or icmp6'
sudo tcpdump -ni eth0 'host 192.0.2.40 or host 2001:db8:40::40'
```

When diagnosing PMTU, include ICMPv4 Destination Unreachable/Fragmentation Needed and ICMPv6 Packet Too Big in the capture. When NAT rewrites tuples, capture on both sides of the translator and record mappings.

Useful Wireshark display filters:

| Filter | Purpose |
|---|---|
| `ip` | IPv4 packets |
| `ipv6` | IPv6 packets |
| `tcp.port == 443` | TCP port 443 |
| `udp.port == 9000` | UDP port 9000 |
| `icmp` | ICMPv4 |
| `icmpv6` | ICMPv6 |
| `ipv6.nxt == 44` | IPv6 Fragment header via next-header field in matching packet decodes |
| `ipv6.src == 2001:db8::10` | IPv6 source address |
| `ip.src == 192.0.2.10` | IPv4 source address |

Captures can contain payloads or sensitive data. Limit filters, duration, and access permissions; never share raw PCAPs without reviewing contents.

## 20. Compatibility Test Matrix

A dual-stack service must be tested across multiple dimensions, not just "IPv4 pings work."

| Client | Server/listener | Network path | Expectations to verify |
|---|---|---|---|
| IPv4 | IPv4 | IPv4 route/NAT44 | DNS A or IPv4 literal, TCP/UDP, v4 firewall, return path |
| IPv6 | IPv6 | Native IPv6 | DNS AAAA, v6 route, NDP, ICMPv6, v6 firewall |
| IPv4 | Dual-stack | IPv4 | IPv4 listener and v4 policy work |
| IPv6 | Dual-stack | IPv6 | IPv6 listener and v6 policy work |
| IPv6-only | IPv4-only server | DNS64/NAT64 | AAAA synthesis, NAT64 route, translator state, and protocol compatibility |
| IPv4-only | IPv6-only service | Translation/proxy if available | Verify gateway/proxy support; do not assume NAT64 handles this direction |
| Dual-stack | Dual-stack | IPv4 and IPv6 | Client address selection, Happy Eyeballs, TLS, and consistent policies |

Test both TCP and UDP if the service uses both. A TCP connect test does not replace a UDP request/response test. Test from realistic client networks, not solely from loopback or the server's local subnet.

### Checklist for Every Test Cell

1. DNS returns expected A/AAAA records.
2. Client selects the right family/address and a route exists.
3. Server binds the proper address family and port.
4. Firewalls permit required protocols, ports, and source prefixes.
5. NAT/translation mappings work properly if present.
6. Forward packets and return responses travel valid paths.
7. Required ICMP/ICMPv6 messages are not blocked.
8. MTU/PMTU supports actual payloads.
9. Application handles requests and logs peer addresses accurately.
10. Monitoring tracks IPv4 and IPv6 separately.

## 21. Common Compatibility Bugs

| Symptom | Possible cause | How to verify |
|---|---|---|
| DNS has AAAA yet clients cannot connect over IPv6 | Missing IPv6 route, firewall block, server not bound on IPv6 | `ip -6 route`, `ss -lntup`, IPv6 capture, and `curl -6` |
| IPv4 works, IPv6 fails | Missing v6 firewall rules, blocked NDP/ICMPv6, missing IPv6 listener | Check v6 policy, neighbor table, and ICMPv6 |
| Clients connect over IPv4 despite AAAA | Slow/broken IPv6 path, address selection, or Happy Eyeballs fallback | Log chosen address, test `curl -4`/`curl -6` individually |
| IPv6-only clients cannot reach IPv4-only server | Missing DNS64/NAT64 or app hardcodes IPv4 literals | Check DNS synthesis, NAT64 prefix, and app behavior |
| TCP handshake succeeds but large payloads hang | PMTU black hole, blocked ICMP, tunnel MTU | Capture ICMP Packet Too Big/Fragmentation Needed and retransmissions |
| UDP works initially then stops receiving responses | NAT/firewall UDP idle timeout or state eviction | Check flow table, timeouts, and heartbeat intervals |
| Large UDP packets drop more than small ones | IP fragmentation, MTU/tunnel overhead, or buffer truncation | Reduce datagram size, inspect fragments and receive APIs |
| Service listens only on loopback | Bound to `127.0.0.1` or `::1` | `ss -lntup`, `Get-NetTCPConnection` |
| Same port appears twice for IPv4/IPv6 | Dual-stack wildcard and `IPV6_V6ONLY` semantics | Inspect socket options and bind behavior |
| Firewall logs show only IPv4 | Monitoring/rules omit IPv6 | Check v6 rules, log pipeline, and separate counters |
| Clients behind CGNAT lack inbound reachability | Carrier NAT lacks inbound port mapping | Inspect WAN address and evaluate ISP/relay options |

## 22. Designing a Dual-Stack Rollout

Dual-stack rollouts should follow an explicit sequence with clear rollback capability.

1. **Inventory:** list services, ports, protocols, DNS, load balancers, NATs, firewalls, and client networks.
2. **Address plan:** define IPv4/IPv6 prefixes, routes, gateways, DNS A/AAAA records, and reverse DNS if required.
3. **Socket support:** verify `AF_INET`/`AF_INET6`, wildcard binds, `IPV6_V6ONLY`, and peer address logging.
4. **Firewall parity:** build matching IPv4/IPv6 policies, keep intentional exceptions explicit, and allow required ICMP/ICMPv6.
5. **Network path:** verify routes, NDP, NAT64/DNS64/CGNAT where present, tunnel MTUs, and return paths.
6. **Lab validation:** execute TCP/UDP, DNS, TLS, PMTU, failover, and load test matrices across both families.
7. **Canary:** enable IPv6 for a subset of clients or an observable endpoint; track success rates separately.
8. **Monitoring:** separate IPv4/IPv6 metrics for DNS A/AAAA, connect failures, latency, retransmissions, UDP loss, and firewall drops.
9. **Gradual expansion:** broaden scope as telemetry stabilizes; check legacy clients and middleboxes.
10. **Rollback:** remove AAAA or shift traffic per policy during incidents, without leaving AAAA deleted long-term to mask broken IPv6.

Never publish AAAA records before IPv6 routes, listeners, firewalls, and monitoring are ready. A premature AAAA record causes a subset of clients to pick a broken IPv6 path, creating failures seen only on certain networks.

## 23. Separate Monitoring and Logs by Address Family

When a service supports both IPv4 and IPv6, aggregate metrics can hide a failing address family. Track and record separately:

- Connection attempts and successes by `ip_family`.
- TCP connect timeouts/resets and handshake latency by family.
- UDP datagrams received/dropped and application replies by family.
- DNS A/AAAA answers, timeouts, and resolver errors.
- Firewall/NAT/translator drops and state table pressure.
- ICMPv4/ICMPv6 errors, PMTU events, and neighbor failures.
- Selected backend/zone/interface and route path where available.

IP addresses can be sensitive data. If logs only need to distinguish families, log `ipv4`/`ipv6` rather than storing full addresses. Where endpoint correlation is required, apply appropriate pseudonymization and retention policies.

## 24. Common Misconceptions

- **"Dual-stack means both IPv4 and IPv6 work."** No. It describes capability; individual routes, listeners, and firewall paths still require verification.
- **"An AAAA record means the server is reachable over IPv6."** No. DNS only supplies addresses; routing, sockets, and firewalls can still fail.
- **"Happy Eyeballs fixes IPv6 paths."** No. It lets clients pick a faster working path and can mask broken IPv6 behind IPv4 fallbacks.
- **"IPv6 needs NAT like IPv4."** No. IPv6 routes global addresses directly; NAT64/translation is needed only in specific transition architectures.
- **"No NAT means no firewall is needed."** No. Firewalls must still govern inbound/outbound IPv6 traffic.
- **"IPv4 rules automatically cover IPv6."** No. Always verify address families and active policies.
- **"Blocking all ICMP/ICMPv6 is safer."** No. It can break PMTU Discovery, NDP, and basic network health.
- **"Successful ping proves TCP/UDP ports are open."** No. Ping uses ICMP, not TCP/UDP service probes.
- **"Successful TCP connect proves UDP works."** No. The two protocols have separate sockets, firewall states, and semantics.
- **"Successful UDP send proves the receiver got it."** No. UDP has no automatic transport ACK.
- **"NAT64 solves every IPv4-only app."** No. Apps with hardcoded IPv4 literals or embedded payload addresses may fail.
- **"IPv6 routers fragment packets like IPv4."** No. IPv6 routers do not fragment; senders handle it upon receiving ICMPv6 Packet Too Big.
- **"A listener on `::` always accepts IPv4."** No. That depends on `IPV6_V6ONLY` and the OS.
- **"CGNAT can be bypassed via home-router port forwarding."** No. Router port forwarding does not control carrier NAT.

## 25. Hands-On Exercises

1. **Check DNS:** query A and AAAA records for a lab hostname. Record TTLs, resolvers, and returned addresses.
2. **Check routes:** inspect IPv4/IPv6 addresses and routes on Linux or Windows. Identify the egress interface for each family.
3. **Check listeners:** spin up IPv4-only, IPv6-only, and dual-stack TCP listeners in a lab. Use `ss`/`netstat` to verify bind addresses.
4. **Test `IPV6_V6ONLY`:** toggle the option in a lab, try binding an IPv4 socket on the same port, and inspect IPv4-mapped peer behavior on your OS.
5. **Test TCP:** use `nc -4`/`nc -6` or equivalent tools against the test port. Capture SYN/SYN-ACK/ACK separately for each family.
6. **Test UDP:** use a sender/receiver with sequence IDs and echo responses across IPv4/IPv6. Do not rely on the exit status of a single UDP send command.
7. **Check firewalls:** verify TCP and UDP rules separately for IPv4 and IPv6; record counters before and after probes.
8. **Check ICMP:** observe ping/traceroute and ICMP Packet Too Big/Fragmentation Needed in a low-MTU lab.
9. **Simulate NAT:** test NAT44/UDP mapping timeouts in a lab; if a NAT64 environment is available, test DNS64 synthesis and IPv6-to-IPv4 translation.
10. **Check the application:** run `curl -4` and `curl -6`, comparing peer address, TLS, latency, and HTTP status.
11. **Write a rollout checklist:** document DNS, sockets, firewalls, ICMP, MTU, monitoring, canary, and rollback for a lab service.

Only modify firewalls, routes, NAT, or DNS in environments you are authorized to manage. Never disable firewalls globally to test. Use documentation addresses or lab networks, record baseline config, and restore everything afterward.

## 26. Mastery Check

Before wrapping up this topic, make sure you can answer:

- [ ] How do A and AAAA records differ?
- [ ] How does dual-stack differ from IPv6-only and IPv4-only?
- [ ] What problem does Happy Eyeballs solve for clients, and what issues can it mask?
- [ ] How do `AF_INET`, `AF_INET6`, and `IPV6_V6ONLY` affect socket binding?
- [ ] Why can a socket bound to `::` conflict with a socket bound to `0.0.0.0`?
- [ ] What is an IPv4-mapped IPv6 address?
- [ ] How do NAT44/PAT and CGNAT create mappings?
- [ ] How do NAT64 and DNS64 work together for IPv6-only clients reaching IPv4 servers?
- [ ] What scenario does 464XLAT address?
- [ ] Why does IPv6 still need a firewall even without NAT?
- [ ] How is ICMPv6 required for NDP and PMTU Discovery?
- [ ] Why can blocking ICMP create a PMTU black hole?
- [ ] How do IPv4 and IPv6 differ regarding router fragmentation?
- [ ] How do stateful firewalls treat TCP and UDP differently?
- [ ] How do you test TCP and UDP separately by address family?
- [ ] Why must monitoring track IPv4 and IPv6 separately?

You have mastered this topic when you can trace a connection from DNS to socket, route, NAT/translator, and firewall; pinpoint the exact address family in use; and prove both TCP and UDP function across the intended path.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| IPv4 | IP protocol using 32-bit addresses |
| IPv6 | IP protocol using 128-bit addresses |
| Dual-stack | Host/service supporting both IPv4 and IPv6 |
| A record | DNS record mapping a name to an IPv4 address |
| AAAA record | DNS record mapping a name to an IPv6 address |
| Happy Eyeballs | Client technique trying multiple address families to reduce connection delay |
| `AF_INET` | IPv4 socket address family |
| `AF_INET6` | IPv6 socket address family |
| `IPV6_V6ONLY` | Socket option controlling whether an IPv6 socket accepts IPv4-mapped connections |
| IPv4-mapped IPv6 | Representation of an IPv4 address in IPv6 form `::ffff:...` |
| NAT44 | Translating IPv4 addresses to IPv4 addresses |
| PAT | Port translation enabling multiple flows to share an IPv4 address |
| CGNAT | Carrier-grade NAT operated by service providers for multiple subscribers |
| NAT64 | Translator between IPv6 clients and IPv4 servers |
| DNS64 | Synthesizes AAAA records from A records for IPv6-only networks |
| 464XLAT | Combines client-side CLAT and network-side PLAT/NAT64 to support IPv4 apps on IPv6 access |
| Stateful firewall | Firewall tracking flow state to decide whether to permit packets |
| NDP | IPv6 Neighbor Discovery over ICMPv6 |
| ICMPv6 Packet Too Big | IPv6 message reporting a packet exceeded a path segment's MTU |
| PMTU | Path Maximum Transmission Unit, the usable packet size across an entire path |
| PMTU black hole | Condition where oversized packets drop while required PMTU signals fail to reach the sender |
| IPv6 extension header | Additional header carrying information beyond the IPv6 base header |
| CGNAT shared address | The `100.64.0.0/10` range reserved for shared address space in provider networks |
