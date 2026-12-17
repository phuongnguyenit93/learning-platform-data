# Diagnosing Hairpin NAT and Accessing Services via Public Addresses from the Internal Network

An application is published to the Internet at public address `198.51.100.10`. External customers open `https://app.lab.test` normally, and employees on the same LAN reach the private address `10.20.0.20` directly without issue, yet when employees use the **public domain name** `app.lab.test`, the browser times out. Why does a service that works both from the Internet and over its private IP fail **from inside the network toward its own public IP**?

One hypothesis to test is **hairpin NAT**, also called *NAT loopback*, *NAT reflection*, or *NAT U-turn* depending on the vendor and docs. When an internal client sends to a public address mapped to an internal server, the NAT device must handle **outbound and return paths** consistently. If it rewrites only the **destination address** while return packets travel straight from the server to the client, connection state mismatches and the application fails. Still, not every failure accessing a public FQDN from the LAN is a hairpin bug: split-horizon DNS, IPv6, proxies, ACLs, VPNs, CDNs, load balancer configs, and TLS can produce identical symptoms.

This lesson belongs to the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module. The approach is to identify symptoms and blast radius, compare DNS/IP/routing/TCP/TLS/HTTP, gather evidence from packet captures, connection-tracking tables, and logs, and **isolate the exact failing hop before editing configuration**.

> **All examples are simulated.** `198.51.100.10`, `203.0.113.45`, and `.test` domains are for illustration only, not live testable endpoints. RFC1918 `10.20.0.0/24` addresses represent a lab topology. Run commands only on authorized networks/devices/services; sample commands are **read-only, observational, or bounded GET requests**, not production configuration templates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe **hairpin NAT** and explain why an internal client calling the **public IP/FQDN** of an internal server creates a special case.
2. Diagram packets **before and after DNAT/SNAT**, explaining why return traffic must traverse the device holding NAT state.
3. Distinguish **DNAT port forwarding**, **hairpin SNAT/MASQUERADE**, **conntrack**, routing, ACLs, split DNS, and TLS termination.
4. Design a control matrix testing from LAN/other VLANs/Internet against private IP, public IP, FQDN, and service port without confounding variables.
5. Use `dig`/`Resolve-DnsName`, `ip route get`, `curl --resolve`, `ss`, `tcpdump`, `nft list`, `iptables -t nat -S`, `conntrack -L`, and Windows tools to gather layer-appropriate evidence.
6. Separate **missing SYN**, **bypassed SYN-ACK**, **RST**, **missing conntrack entry**, **TLS cert mismatch**, and **HTTP backend errors**.
7. Choose the right architectural solution per security requirements, write an evidence-backed root cause, and verify both internal and Internet paths post-change.

## 2. What Is Hairpin NAT? One Service, Two Paths

### 2.1. Simulated Network

```text
                        Internet
                           |
                  External client
                  203.0.113.45
                           |
                     WAN / Firewall
                public IP 198.51.100.10
                           |
                 Router/NAT R1
                 LAN IP 10.20.0.1
                           |
            +--------------+---------------+
            |                              |
      Internal client                  Web server
      10.20.0.30                     10.20.0.20:443

Public DNS: app.lab.test -> 198.51.100.10
Port forward: 198.51.100.10:443 -> 10.20.0.20:443
```

- **Internet clients** send to `198.51.100.10:443`; the router/firewall forwards to server `10.20.0.20:443` per the publishing rule.
- **Internal clients** accessing `https://10.20.0.20` (ignoring TLS hostname checks if using IP) may take a direct L2 path to the server; this **does not test** port-forwarding rules via the public address.
- **Internal clients** accessing `https://app.lab.test` may resolve `198.51.100.10` and send packets **into the router and back out to the LAN**. That is a hairpin/U-turn flow when the NAT device receives and forwards it in that fashion.

In the diagram, client and server share the **same subnet** `10.20.0.0/24`. This highlights the need to keep the return path crossing NAT. If client and server sit on **different subnets** and routing forces both directions through the same NAT device, DNAT alone can work without the same kind of SNAT; it depends on topology, routing, stateful firewalls, and the device. **No "every hairpin must use SNAT" rule holds across every architecture.**

### 2.2. Two Common Approaches

| Approach | Behavior | When Used |
|---|---|---|
| **Hairpin NAT / NAT reflection** | LAN client hits public IP; gateway applies translations to forward to private server and reverse return packets | Keep one public FQDN/IP for both internal and external users |
| **Split-horizon DNS / split DNS** | Internal resolver returns service's private IP; external resolver returns public IP | Used to avoid U-turns through public NAT for internal apps |
| **Unified reverse proxy / LB** | Public FQDN points to a proxy/VIP reachable by servers; proxy/LB terminates or forwards connections | Architecture built to serve multiple networks and policies |
| **Direct private IP access** | Client calls private IP/server endpoint | Reachability probe or specific ops need; may break TLS hostname matching |

These approaches can be combined. **Split DNS does not "fix" a broken hairpin rule**; it changes the **internal client's path** and can be a sound architectural choice if all apps/clients are served properly. Conversely, if an app hardcodes a literal public IP or uses an independent resolver, split DNS may have no effect.

### 2.3. "Going Out and Coming Back" Does Not Require Leaving the Enterprise

Hairpinning does not require packets to actually exit to the Internet and come back. Often the router receives packets destined for the WAN/public IP **on its LAN interface** and applies DNAT/SNAT internally—even on the same physical LAN interface. Thus a packet capture on the router's WAN interface **may show zero hairpin packets** even while the gateway handles the flow. Never cite "WAN capture saw no packets" as proof hairpin traffic never reached the router if it is handled internally.

## 3. Packet Trace: Standard External Port Forwarding

For an external host:

```text
External client: 203.0.113.45:55000
Public VIP:      198.51.100.10:443
Private server:  10.20.0.20:443

1. WAN ingress:
   203.0.113.45:55000 -> 198.51.100.10:443

2. Router post-DNAT, LAN egress:
   203.0.113.45:55000 -> 10.20.0.20:443

3. Server reply routed via gateway (since 203.0.113.45 is off-subnet):
   10.20.0.20:443 -> 203.0.113.45:55000

4. Router reverse NAT on reply, WAN egress:
   198.51.100.10:443 -> 203.0.113.45:55000
```

This is the usual path: the server replies to an off-subnet destination via its default gateway/NAT, which holds the mapping state and **reverses DNAT**. Never infer LAN hairpin behavior from successful external access: many routers apply port-forwarding only on **WAN** ingress, ignoring packets to the same public IP arriving from LAN.

If the service traverses **upstream NAT/CGNAT** or the public IP belongs to a cloud LB/CDN rather than R1 directly, packets may hit another device entirely; check IP ownership before assuming R1 can reflect the flow.

## 4. Client and Server on the Same Subnet: Why DNAT Alone Fails

### 4.1. Incomplete Flow When the Router Rewrites Only Destination

Internal client `10.20.0.30:53000` sends TCP SYN to `198.51.100.10:443`. Suppose the router accepts the packet from LAN and **applies DNAT only**:

```text
Client -> R1 (pre-NAT):
  10.20.0.30:53000 -> 198.51.100.10:443 [SYN]

R1 -> Server (DNAT only):
  10.20.0.30:53000 -> 10.20.0.20:443 [SYN]

Server sees client 10.20.0.30 on same subnet:
  sends directly 10.20.0.20:443 -> 10.20.0.30:53000 [SYN-ACK]
  (bypasses R1, missing reverse translation)

Client is expecting:
  198.51.100.10:443 -> 10.20.0.30:53000 [SYN-ACK]
But receives:
  10.20.0.20:443 -> 10.20.0.30:53000 [SYN-ACK]
```

The client's TCP stack rejects SYN-ACK from `10.20.0.20` as belonging to the socket connecting to **`198.51.100.10`**. The client may drop it or emit RST depending on state; across host/firewall/capture, you see only SYN retransmissions or unexpected RSTs. This is an **asymmetric return path bypassing NAT**: the router rewrote the destination outbound yet never sees the reply to reverse the translation.

**Crucial distinction:** do not ask only "did the DNAT rule match?" Ask **which IP/port does the server reply to, along which route, and does NAT see the reply?**

### 4.2. Complete Flow When Hairpin Has Matching SNAT

A common setup adds source translation specifically for hairpin traffic. Outbound toward the server, the device substitutes its own LAN IP as source:

```text
Client -> R1:
  10.20.0.30:53000 -> 198.51.100.10:443

R1 -> Server, post-DNAT + SNAT:
  10.20.0.1:61000 -> 10.20.0.20:443

Server -> R1, since source was translated to 10.20.0.1:
  10.20.0.20:443 -> 10.20.0.1:61000

R1 -> Client, after reverse NAT:
  198.51.100.10:443 -> 10.20.0.30:53000
```

Port `61000` is **illustrative**; NAT may preserve the source port if free of collisions or pick another per policy. The essential point is that **the server replies through R1**, which holds the state to restore the tuple the client expects.

| Observation Point | Source IP:port | Destination IP:port |
|---|---|---|
| Client egress | `10.20.0.30:53000` | `198.51.100.10:443` |
| NAT LAN ingress | `10.20.0.30:53000` | `198.51.100.10:443` |
| NAT egress to server | `10.20.0.1:61000` | `10.20.0.20:443` |
| Server reply | `10.20.0.20:443` | `10.20.0.1:61000` |
| NAT egress to client | `198.51.100.10:443` | `10.20.0.30:53000` |

Note that SNAT makes the server see the **gateway IP instead of the client's real IP**. This can impact auditing, rate limiting, source ACLs, session affinity, and application logic. Never treat SNAT as zero-cost; verify source-IP preservation requirements and LB/reverse proxy architecture before proposing it.

### 4.3. DNAT and SNAT Act Conditionally, Not on "Every Packet"

A well-scoped reflection rule restricts **permitted internal sources**, **published public destination/port**, **target private service**, **interface/zone/VRF**, and **valid paths**. Overly broad SNAT can mask source IPs of unrelated internal connections, losing security visibility or enabling unintended access. Conversely, if DNAT matches only `iifname wan`, LAN packets skip translation even while external port-forwarding works.

Some firewalls offer a GUI **NAT reflection** toggle that auto-generates DNAT/SNAT; others use policy NAT, central SNAT, or proxies instead of netfilter chains. Checking **post-translation packets** and NAT session/flow tables is therefore more reliable than guessing rule behavior from feature names.

## 5. How Does Connection Tracking (Conntrack) Fit In?

### 5.1. NAT Does More Than Rewrite One Packet Header

Stateful NAT must preserve flow mappings so return packets are reverse-translated consistently. In Linux netfilter, **conntrack** tracks traffic by tuple, protocol state, timeout, and—when NAT applies—translation metadata.

```text
Original flow (seen by client):
  10.20.0.30:53000 -> 198.51.100.10:443 TCP

Forwarded packet post-hairpin translation:
  10.20.0.1:61000 -> 10.20.0.20:443 TCP

Reply packet at server:
  10.20.0.20:443 -> 10.20.0.1:61000 TCP

Reply packet post-reverse translation:
  198.51.100.10:443 -> 10.20.0.30:53000 TCP
```

Depending on kernel/toolchain, `conntrack -L` displays **original tuple, reply tuple, state, and flags** using its internal model. Do not expect the table to print **each individual packet stage** like the diagram above; correlate original/reply fields and post-NAT addresses against captures. Especially with multi-tier NAT, conntrack on one gateway reflects only **that gateway's** state.

### 5.2. Commonly Observed States

| Observation | Conditional Interpretation |
|---|---|
| TCP SYN appears and entry shows `SYN_SENT` / `[UNREPLIED]` | Conntrack saw one direction without a matching reply; verify whether it actually forwarded |
| Reply traffic arrives and entry transitions | Device saw the return path; does not prove app/TLS/HTTP succeeded |
| TCP `ESTABLISHED` / `[ASSURED]` | Implementation-level state evidence; does not replace business-level confirmation |
| Entry missing during client test | Traffic may bypass the device, hit bypass/offload/notrack, expire, hit quota, or query ran in wrong namespace/zone |
| Entry exists yet client times out | Translation/route/policy may be wrong, reply missing, firewall dropping, or app unresponsive |
| Conntrack table near/at capacity | Risk of new connections failing, but check counters/logs and live load conditions |

**Conntrack is not firewall allow.** A packet can create/match tracking state and still be dropped by a filter rule, or processed via hardware offload or custom policy. Conversely, an incrementing NAT hit counter does not prove TCP, TLS, or HTTP completed.

### 5.3. First-Packet Matching and Conntrack Lifetime

In many stateful NATs, the NAT decision on the **first packet of a flow** establishes the mapping for subsequent packets. Right after editing a NAT rule, an existing flow may retain its prior mapping, making tests look as though "the new rule didn't work." Never wipe the conntrack table to force results on a live system: that can drop active connections. Instead, test with an **authorized new connection**, record its tuple and timestamp, and inspect the fresh session entry.

UDP has no TCP handshake; conntrack estimates state and timeouts differently. For DNS, QUIC/UDP443, or VoIP, **seeing no SYN is not an error**; analyze UDP requests/replies and protocol timeouts/sessions.

## 6. Separating Symptoms Before Blaming Hairpinning

| Observation | Priority Hypothesis | Distinguishing Evidence |
|---|---|---|
| External→public OK, internal→private OK, internal→public timeout | Hairpin translation/routing/ACL, DNS, and proxy | Pin public IP; capture client/NAT/server |
| Internal FQDN fails yet pinning public IP succeeds | DNS/AAAA/split view/cache/DoH | Compare resolvers, A/AAAA answers, and real IP |
| Internal→public completes TCP SYN-ACK yet TLS reports cert error | TLS SNI, cert/chain/clock, TLS terminator | Inspect TCP handshake, served cert, verify error |
| Internal→public gets immediate TCP RST | Active firewall reject, listener/VIP, default local service | Identify RST sender via multi-point captures |
| Server sees SYN from private client and replies directly to client | DNAT-only with same-subnet reply bypassing NAT | Capture server egress and NAT reply ingress |
| Server sees only gateway source IP while client connects cleanly | Hairpin SNAT is active | Inspect NAT translation and app log/source-IP requirements |
| Internal→public fails on TCP/443 only while UDP/443 works | Port/protocol-specific NAT/policy, HTTP/3 routing | Test exact TCP/UDP and endpoints separately |
| Internal→public fails on a single VLAN | Source-based NAT policy, gateway/VRF, DNS view | Multi-VLAN matrix, route/NAT logs |
| Internal→public fails only after idleness | NAT/conntrack timeout, keepalive, session reuse | Check conntrack lifetime, return packets, app logs |
| Fails only via HTTPS proxy, direct works | Proxy/DNS/inspection and downstream TLS hop | Verify actual IP/port the client connects to |

A **true hairpin fault** requires evidence that packets targeted the **public endpoint** from inside and translation or return handling failed. If split DNS returned a private IP for the FQDN and the client used that private IP, that flow **did not test hairpin NAT**, whether the app succeeded or failed for another reason.

## 7. Building a Control Matrix Before Inspecting NAT

Sources and destinations must be separated: an **FQDN** may resolve to a public IP outside and a private IP inside; a client may also use a proxy or IPv6 and bypass IPv4 NAT altogether.

| Source \ HTTPS Test with Same FQDN/SNI | Via Public IPv4 `198.51.100.10` | Via Private IPv4 `10.20.0.20` |
|---|---|---|
| External E1, no VPN | OK HTTP 200 | Unroutable / N/A |
| Client A `10.20.0.30` same subnet as server | FAIL-TCP, SYN timeout | OK HTTP 200 |
| Client B `10.30.0.40` different subnet | OK HTTP 200 | OK HTTP 200 |

**This is a simulated matrix, not a universal property of NAT devices.** Same-subnet failure via public IP suggests reflection or return-path NAT bypass. Yet testing one host is insufficient to declare the entire LAN broken; include another host on the same VLAN, a different VLAN, and an **actual** external host (no VPN).

For every cell record: timestamp, source IP and source port, DNS A/AAAA, router/VRF/proxy, actual destination IP, TCP/UDP port, HTTP method/path, TLS SNI, trial count, and **first failing step**. Never mark `FAIL-TLS` when TCP SYN never received SYN-ACK. With connection pooling/HTTP2, 20 HTTP requests may share one TCP flow.

### 7.1. Recording One Sample Probe

```text
INC-HAIRPIN-006 (simulated)
Time:         2026-12-08T10:00:00+07:00
Client:       10.20.0.30, LAN-A, no VPN
FQDN:         app.lab.test
Resolved:     A 198.51.100.10; AAAA none
Transport:    TCP/443, new connection
TLS SNI:      app.lab.test
HTTP:         GET /health, cert verification enabled
Result:       5/5 TCP connect timeout via public IPv4
Control:      5/5 HTTP 200 via private IPv4, same hostname
External:     5/5 HTTP 200 from authorized outside host
Unknown:      drop location / reverse NAT
```

Counts and results are examples; keep raw evidence for every cell. If external works while internal fails, candidates include **rules matching WAN ingress only**, **LAN→LAN filtering**, **direct return path**, or **DNS/proxy**. The matrix guides capture placement rather than proving root cause alone.

## 8. Separating DNS from Hairpin NAT

### 8.1. Query the Right Resolver and Observe the Actual IP

```bash
# Use only when lab resolvers are configured at these example IPs
dig @10.20.0.53 app.lab.test A +time=2 +tries=1 +comments +stats
dig @10.20.0.53 app.lab.test AAAA +time=2 +tries=1 +comments +stats

# Current OS resolution and IPv4 route
getent ahosts app.lab.test
ip -4 route get 198.51.100.10
```

If a LAN client gets `10.20.0.20` from split DNS and connects directly to the server, it **never hits IPv4 hairpin**. If a public IPv6 AAAA exists, the client or browser may prefer IPv6; TCP/443 over IPv6 says nothing about IPv4 NAT. `dig`'s resolver may also differ from caches, hosts files, DoH, or application DNS policy.

**Proving hairpinning requires confirming the actual public IP the client connected to**, not just seeing a public domain name in the browser bar.

### 8.2. Pinning IP While Preserving Host/SNI and Verification

```bash
# Test public IP from LAN host while keeping hostname and TLS verification
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:198.51.100.10 \
  https://app.lab.test/health

# Test private IP with identical hostname/SNI and path
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.20.0.20 \
  https://app.lab.test/health
```

Using `https://10.20.0.20` alone changes URL/SNI and certs rarely include private IP SANs, producing TLS failures unrelated to NAT. `--resolve` preserves the hostname while pinning IP for comparison. However, a **forward proxy** can route the client to the proxy rather than the pinned IP; inspect `curl -v`, proxy env vars, and packet captures before interpreting. Never pass `-k` or bypass proxies against policy just to make output look green.

### 8.3. Split DNS Avoids Hairpinning but Requires Design

Internal resolvers can return the private IP for an FQDN while Internet resolvers return the public IP. This avoids NAT U-turns for internal users yet **changes the traffic path**, potentially bypassing WAFs, reverse proxies, access logging, ACLs, or mandatory TLS termination. Clients hardcoding literal public IPs, using private DoH, or spanning VPN views may also miss split DNS.

Split DNS must be approved by app/network/security owners, preserving FQDN/SNI, functionality, access controls, and regression testing. **Never alter public DNS or strip DNS rebinding protections** merely to make internal access work.

## 9. Linux Client: Checking Routes, TCP Handshake, and Reply Addresses

```bash
ip -br addr
ip -4 route
ip -4 rule
ip -4 route get 198.51.100.10
ip neigh show

# Sockets during the probe
ss -nt state syn-sent
ss -nt state established

# TCP connect probe only; does not test TLS/HTTP
nc -vz -w 4 198.51.100.10 443

# Watch SYN/SYN-ACK/RST and actual reply source address
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 443 and (host 198.51.100.10 or host 10.20.0.20)'
```

`ip route get` reports the expected path from the **local host**, not whether the next device applies DNAT/SNAT. `nc` succeeding proves only TCP handshake completion. `ss` may miss `SYN-SENT` if sampled too late. Never assume the interface is `eth0` when bonds, WLAN, VPNs, containers, or VLANs exist.

Three observations to distinguish:

- SYN to `198.51.100.10:443` retransmits with no reply: **undetermined** whether outbound or return path failed.
- Private server `10.20.0.20:443` sends SYN-ACK directly to the client calling the public IP: suspect **DNAT-only with return bypass**; capture at server/router.
- Client receives SYN-ACK from the exact public IP and sends ACK/TLS ClientHello: TCP hairpin **shows signs of working**; if the app still fails, check TLS/HTTP.

Ping/traceroute to the public IP tests ICMP/TTL separately. ICMP may be blocked/rate-limited or answered locally by the router; it cannot prove TCP/443 rules work.

## 10. Windows Client: Separating TCP Ports from HTTPS Service

```powershell
Get-NetIPConfiguration
Get-NetRoute
Get-DnsClientServerAddress
Resolve-DnsName -Name app.lab.test -Type A
Resolve-DnsName -Name app.lab.test -Type AAAA

# Test TCP connect via public and private IPs
Test-NetConnection -ComputerName 198.51.100.10 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.20.0.20 -Port 443 -InformationLevel Detailed

# Test HTTPS preserving SNI/hostname when curl.exe supports --resolve
curl.exe -4 -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:198.51.100.10 https://app.lab.test/health
curl.exe -4 -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:10.20.0.20 https://app.lab.test/health

Get-NetTCPConnection -RemotePort 443 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
```

`TcpTestSucceeded=True` indicates only TCP/443 connected to a responder, not cert/TLS/HTTP health. Windows Wireshark/Npcap or Packet Monitor (`pktmon`) can capture within policy and permissions; bound scope to avoid capturing payloads or sensitive data. Never reset adapters, flush caches, or disable firewalls before preserving a baseline.

## 11. Linux Router/Firewall: Inspecting DNAT, SNAT, Filter, and Conntrack

**Use only authorized privileges; these are read-only commands, not configuration edits.** Vendor appliances or cloud NATs have separate policy/logging systems; do not project netfilter semantics onto every router.

### 11.1. Inspecting NAT and Routes on nftables

```bash
# List without changing rules (may require admin privileges)
sudo nft list ruleset
ip -br addr
ip -4 route
ip -4 rule

# Conntrack tools when installed on the device
sudo conntrack -L -p tcp
sudo conntrack -S
```

Read alongside the topology:
- Does DNAT to the private server match packets arriving on **LAN ingress**, or only `iifname wan`?
- After rewriting destination, does the router forward toward `10.20.0.20` on the right interface/zone?
- Is there appropriate SNAT for **clients on the server's subnet** to keep replies passing through R1?
- Does the firewall allow the **LAN→LAN/hairpin path** across zones and stateful policies?
- Does conntrack record matching original/reply tuples and receive the reply?

`nft list ruleset` can expose internal network structure; avoid sharing full configs outside operations. Kernel/hardware flow offload can hide packets from CPU counters/captures. A DNAT rule hit counter **does not prove** TCP handshake or TLS succeeded.

### 11.2. When the Device Uses iptables or Compatibility Frontends

```bash
sudo iptables -t nat -S
sudo iptables -t nat -L -n -v
sudo iptables -t filter -S
sudo iptables -t filter -L -n -v

# Read-only; do not delete conntrack state
sudo conntrack -L -p tcp
sudo conntrack -S
```

Some systems use `iptables-nft`, policy routing, namespaces, or container/k8s networks with extra translation layers. Know which device actually holds NAT state. **Never run** `iptables -F`, `nft flush ruleset`, `conntrack -F`, reset the firewall, or swap `MASQUERADE` to "test"; those can break active sessions en masse.

### 11.3. Meaning of a Conntrack Entry

Abbreviated illustrative output, **not representative of every kernel**:

```text
tcp ... SYN_SENT src=10.20.0.30 dst=198.51.100.10 sport=53000 dport=443 [UNREPLIED] ...
```

Lines typically show original direction, reply tuple, state, timeout, and sometimes NAT/zone metadata. Do not assume printed field order matches packets on every interface. `UNREPLIED` only indicates conntrack **has not yet seen a matching reply**; the server might not have received SYN, replies might bypass the router, or the query missed the flow. `ESTABLISHED`/`ASSURED` does not guarantee HTTP 200.

If no entry appears, check network namespace, conntrack zone, hardware offload, `notrack`, and snapshot timing before blaming "NAT didn't match." If the table is near capacity, check counters/drops, traffic, and logs in the failure window; never clear all conntrack state or raise limits by guesswork.

### 11.4. First-Packet NAT and Existing Sessions

Many stateful NATs lock the mapping on the **first packet of a flow** and reuse it for the rest. Right after an approved rule change, an existing connection may retain its prior translation. To verify the new rule safely, open an **authorized new connection**, record its source port/5-tuple and timestamp, and inspect the new session entry. Never wipe the network-wide session table to "force" a packet onto a new rule.

## 12. Multi-Point Capture: Following One Flow Pre- and Post-NAT

### 12.1. Observation Points and Visibility Limits

```text
                   R1 NAT: 10.20.0.1 (LAN)
             +------------------------------+
Client       | LAN ingress     LAN egress    |       Server
10.20.0.30 --+--> DNAT ------> SNAT --------+----> 10.20.0.20:443
     ^       |       ^             |         |          |
     |       |   reverse NAT <-----+---------+<---------+
     +-------+------------------------------+
```

A hairpin flow can **enter and exit the same router interface**; an empty WAN capture does not prove NAT loopback is broken. Always record which bridge/vSwitch/namespace/hook you captured at, and whether it sits pre- or post-translation. Capturing on `-i any` or a SPAN port can show the same packet twice; never count duplicates as retransmissions.

### 12.2. Packet-Capture Commands at Each Point

```bash
# Client: see SYN and any SYN-ACK/RST from either public IP or private server
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 443 and (host 198.51.100.10 or host 10.20.0.20)'

# Server: see NATed source IP/port and return direction
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.20.0.20 and port 443'

# R1: br-lan is illustrative; filter covers pre/post-translation
sudo tcpdump -ni br-lan -tttt -c 150 \
  'tcp and port 443 and (host 10.20.0.30 or host 10.20.0.20 or host 198.51.100.10)'
```

Filters may miss **packets SNATed to the router's IP** if you filter solely by client IP; match on post-NAT 5-tuples, session logs, and TCP sequence/timestamps. Keep windows small and handle PCAP data per security policy.

### 12.3. Three Capture Patterns to Distinguish

**A — DNAT only, reply bypasses NAT:**

```text
Client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 to server:   10.20.0.30:53000 -> 10.20.0.20:443 SYN
Server egress:  10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
Client ingress: 10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
R1 reply:       no reply observed passing through R1
```

The same-subnet server replies directly to the client, bypassing router reverse translation. When captures are reliable, this is strong evidence of a **faulty return path for public-IP connections**.

**B — No DNAT from LAN:**

```text
Client egress:  SYN to 198.51.100.10:443
R1 LAN ingress: receives SYN
R1 egress:      no SYN seen toward 10.20.0.20
DNAT match:     WAN incoming interface only (simulated)
```

Likely due to a WAN-only rule, the router treating the public IP as local input, or firewall/filter drop; **it is premature to discuss SNAT** when DNAT has not happened yet.

**C — Hairpin Working for TCP/443:**

```text
Client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 to server:   10.20.0.1:61000 -> 10.20.0.20:443 SYN
Server reply:   10.20.0.20:443 -> 10.20.0.1:61000 SYN-ACK
Client ingress: 198.51.100.10:443 -> 10.20.0.30:53000 SYN-ACK
Client egress:  ACK to 198.51.100.10:443
```

After the three TCP steps, verify SSL/TLS, SNI, and HTTP responses. **Missing packets** in one capture can stem from wrong filters/interfaces, offload, incomplete SPAN, separate state/NAT zones, or fast paths; correlate logs and ingress/egress pairs.

## 13. Layer-by-Layer Hairpin Decision Workflow

1. **DNS:** did the client actually pick R1's public IPv4? Are split-view DNS, proxies, IPv6, DoH, or CDNs involved?
2. **Route:** which gateway does the client send SYN/UDP datagrams to?
3. **Gateway ingress:** did R1 receive the packet from LAN?
4. **DNAT:** was destination IP/port translated to the server? If not, check LAN/local-address NAT matching.
5. **Filter/forward:** post-translation, did ACLs/zones/VRFs/`rp_filter` or policy routing drop it?
6. **SNAT/return path:** what source does the server see, and where does it send replies?
7. **Conntrack:** does the flow have a matching reply tuple/state, and do reverse-translated replies reach the client?
8. **TCP/TLS:** did the client receive SYN-ACK from the public tuple, and are cert/SNI valid?
9. **HTTP/app:** after TLS, are there redirects, auth, proxy, or backend errors?
10. **Controls:** do Internet and private-IP paths still work after approved changes?

```mermaid
flowchart TD
    A["LAN client cannot reach public FQDN"] --> B["Verify DNS, IP, port, proxy, IPv4/IPv6"]
    B --> C{"Actually targeting NAT public IP?"}
    C -->|"No"| D["Check DNS views, proxies, other endpoints"]
    C -->|"Yes"| E["Capture at client and gateway"]
    E --> F{"Gateway receives request?"}
    F -->|"No"| G["Check client route/VLAN/VRF/firewall"]
    F -->|"Yes"| H{"Does DNAT forward to server?"}
    H -->|"No"| I["Check ingress match, firewall, local delivery"]
    H -->|"Yes"| J{"Where does server reply go?"}
    J -->|"Straight to client"| K["Check hairpin SNAT or routing design"]
    J -->|"Through NAT"| L{"Client gets reply with right tuple?"}
    L -->|"No"| M["Check conntrack/reverse NAT/return filter"]
    L -->|"Yes"| N["Check TLS/HTTP/application"]
    D --> O["Document evidence and controls"]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
```

The flowchart organizes questions and does not replace actual topology. NAT vendors vary in rule and hook names; prove behavior with pre/post packets and real reply paths.

## 14. Firewall Zones, Policy Routing, and NAT on Separate Devices

### 14.1. A Packet Can Enter and Exit the Same LAN Interface

A firewall having `WAN→LAN allow 443` may not permit `LAN→LAN` or hairpin `LAN→WAN-IP→LAN`. Filter rules may evaluate packets **post-DNAT**, or by original destination, policy zone, and connection state depending on platform. If the public IP is a **local address on the gateway**, LAN packets to it may enter local input rather than forwarding to the server unless DNAT matches properly.

To distinguish, verify **NAT ingress matching**, post-translation routing, filter actions, egress SNAT, and reply tuples—never assume from a chain name like `WAN-PORT-FORWARD`.

### 14.2. Asymmetry Between NAT Routers

Suppose R1 forwards SYN with DNAT+SNAT, yet the server replies via gateway R2 lacking NAT state. The client can time out even though R1 forwarded outbound properly. In pure IP routing, asymmetry can be valid; in stateful NAT, replies hitting a stateless peer usually fail. Check server routes, VRFs, ECMP, failover state sync, and NAT sessions on the right gateway. Never delete or edit routes blindly without understanding impact on other flows.

**SNAT is not mandatory in every topology:** if client and server sit in different subnets whose **return path already passes through R1** holding state, DNAT alone may suffice in some designs. When client and server share a subnet, SNAT to the gateway IP is a common way to force replies through R1, provided policy scope and logging impacts are evaluated.

### 14.3. Double NAT, CGNAT, Cloud, and CDN

```text
External user -> ISP CGNAT / CDN / Cloud LB
                     |
                Edge router R1
                     |
                 LAN clients + private server
```

The public IP in DNS may **belong to an ISP, cloud, or CDN rather than the LAN router**. In that case R1 cannot just add a local reflection rule and expect public-IP requests to hit it. Identify the IP owner, routing, upstream port-forwards, cloud LBs/proxies, and actual TLS termination points.

A Kubernetes/VM service may also pass through NodePort/ingress/controllers, service DNAT, node SNAT, and vSwitch/bridges. `conntrack -L` on the wrong host or namespace will miss translations. Diagram **every device authorized to modify tuples**.

### 14.4. Bridge Hairpin Mode Differs from L3/L4 NAT Reflection

Some Linux bridges/vSwitches offer a *hairpin mode* allowing frames to reflect back out the same bridge port. That is an **L2 feature** and does not perform IP/TCP DNAT/SNAT. The shared word "hairpin" refers to different mechanisms; never enable bridge hairpin as a "NAT loopback fix" unless L2 bridge forwarding is proven broken.

## 15. Once TCP Completes, Continue with TLS and HTTP Diagnostics

| Observation | Proven So Far | Next Investigation Target |
|---|---|---|
| SYN timeout | TCP did not complete at client | DNAT/filter/return path/conntrack |
| SYN-ACK from private IP when client called public IP | Signs of reply bypassing NAT | Server route/SNAT |
| SYN-ACK from public IP and ACK sent | Client progressed through/past TCP handshake | Confirm server received ACK and test TLS |
| TCP OK, cert hostname mismatch | Reached TLS, name/cert mismatch | SNI, SAN, TLS terminator |
| TCP OK, cert expired/not-yet-valid | Client evaluates cert outside validity | Verifier UTC clock, chain, node |
| TLS OK, HTTP 301/302 to new URL | Server/proxy returned redirect | Location, DNS, new scheme/port |
| TLS OK, HTTP 403 | Application layer denied request | Identity, WAF, ACL, post-SNAT source IP |
| TLS OK, HTTP 502/504 | Gateway returned app/upstream error | Proxy→backend TCP/TLS/logs |
| HTTP 200 yet login fails | Business flow differs from health check | Callback URLs, cookies, CSRF, sessions, proxy |

If SNAT makes all hairpin clients appear as `10.20.0.1`, the app can lose **real client IPs** needed for auditing, anti-abuse, rate limiting, geo policies, or ACLs. A reverse proxy can pass original client IPs in a header handled along a **trusted proxy chain**; L3/L4 NAT does not insert `X-Forwarded-For`. Never trust client-supplied headers outside an authorized proxy boundary.

TLS warnings after TCP succeeds **are not missing-hairpin bugs**. Never add `curl -k` to fake a fix, and never open TCP ACLs when HTTP is already returning explicit error codes.

## 16. QUIC/UDP: Hairpin Is Not Just TCP SYN

For HTTP/3, QUIC runs over **UDP/443**, with no TCP SYN/SYN-ACK/ACK. NAT reflection may also need UDP translation:

```text
Client 10.20.0.30:54000 -> Public 198.51.100.10:443/UDP
R1 DNAT/SNAT if topology requires -> Server 10.20.0.20:443/UDP
Server reply -> R1 reverse NAT -> Client
```

**Sending UDP and getting no reply** does not prove a port is open or closed. QUIC Initials, tokens, versions, Retries, anti-amplification, and encryption can keep an endpoint silent if datagrams are malformed or handshakes fail. Use an actual HTTP/3/QUIC client and server logs when available—never fire random text with `nc -u` and conclude hairpin is broken.

```bash
# Only if curl -V shows HTTP/3 support in your build
curl -V

# Against an authorized lab endpoint, force QUIC/HTTP3
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health

# Control test with HTTP/2 over TCP/TLS
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health
```

Without `-only`, `--http3` in some `curl` builds can fall back to TCP; fallback success does not prove UDP hairpin works. For idle UDP flows, NAT/conntrack mappings can expire and drop late replies, yet UDP/443 can also be policy-blocked, QUIC servers may require tokens, or VPN/PMTU may drop large Initial packets. Check bidirectional captures and conntrack counters during the failure window.

## 17. Case Study A — DNAT-Only and Direct Reply Cause TCP Timeout

**Simulated context:** a company published `app.lab.test` to the Internet. External HTTPS and internal private HTTPS both work, yet laptop `10.20.0.30` on the same subnet as server `10.20.0.20` cannot reach the public FQDN.

### Step 1 — Control Results

```text
Outside:         203.0.113.45 -> 198.51.100.10:443  OK
Inside/private:  10.20.0.30 -> 10.20.0.20:443     OK
Inside/public:   10.20.0.30 -> 198.51.100.10:443 FAIL-TCP
DNS inside:      app.lab.test -> 198.51.100.10
```

Same hostname/SNI and port verified, no VPN/proxy. Do not declare NAT broken from the matrix alone; capture packets.

### Step 2 — Same-Flow Packet Evidence

```text
LAN client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 server-side:     10.20.0.30:53000 -> 10.20.0.20:443 SYN
Server egress:      10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
Client ingress:     10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
R1 sees reply?      No (same-subnet direct reply)
```

The server received SYN and the router performed DNAT, yet the server replied straight to the client; R1 could not reverse NAT. The **mechanical cause** is the missing bidirectional path through translation—typically missing same-subnet hairpin source NAT in this design.

### Step 3 — Options and Verification

The owner evaluates scoped SNAT limited only to the necessary hairpin sources/destinations/ports, or shifting internal access to split DNS/reverse proxy **provided security and logging requirements are preserved**. Post-approved change, server captures show the gateway source/replies returning via R1 (or the new architectural path), the client gets SYN-ACK from the public tuple, and TLS/HTTP complete. Verify external/public and internal/private still work and app logs retain client attribution if required for auditing.

**What not to do:** blindly add `MASQUERADE` for the entire LAN after seeing one DNAT-only failure; broad SNAT masks sources of unrelated connections.

## 18. Case Study B — WAN Port Forward Works but LAN Does Not Match

**Simulated context:** a router forwards `198.51.100.10:443` to `10.20.0.20:443` with a match condition configured **only for packets arriving on the WAN interface**. External access succeeds; internal→public SYN reaches R1, yet the server never sees it.

### Evidence

```text
WAN ingress external: DNAT rule matched -> private server, TCP OK
LAN ingress hairpin:  SYN to 198.51.100.10:443 captured at R1
LAN flow DNAT match:  no match (iifname WAN-only)
Server capture:       no SYN for LAN hairpin flow
```

**Classification:** no DNAT occurs for LAN packets. This is not a post-DNAT missing-SNAT issue because the packet was never forwarded. The router may handle the public IP locally or drop it in local input/filter rules.

### Controlled Remediation

The owner checks whether the firmware supports NAT loopback by design, inspects LAN ingress rules/zones/policies, routing, and firmware constraints. If reflection is permitted, apply an approved policy scoped to the **exact sources, public destination, and published port**; then check reply SNAT if client and server share a subnet.

**Post-check:** LAN client gets the public SYN-ACK and TLS/HTTP succeed; external port forwarding and unpublished ports remain under policy. Do not alter WAN permissions or open all LAN traffic over one unmatched NAT rule.

## 19. Case Study C — DNS Split View Mimics a Hairpin Issue

**Simulated context:** LAN users report the FQDN fails, whereas typing the public IPv4 into a TCP tool gets a response. One client uses internal OS DNS while another client's browser uses DoH.

| Resolver / Path | Returned Record | Live Result |
|---|---|---|
| Internal DNS view | `app.lab.test → 10.20.0.20` | Private HTTPS OK |
| Public/DoH resolver | `app.lab.test → 198.51.100.10` | Hairpin HTTPS timeout |
| Browser via corporate proxy | Proxy resolver picks another backend | HTTPS OK via proxy |

What looked like "same LAN, user A works, user B fails" actually **tested different destination IPs**. Pin the IP with an authorized client preserving hostname/SNI, and compare browser proxy settings and DNS behavior. Only when pinning the public IP fails internally and captures show missing DNAT/SNAT do you have hairpin evidence; if pinning the public IP works while the FQDN fails, prioritize DNS/IPv6/proxy.

**Options:** standardize split DNS by design or support reflection for every client needing the public path. Do not disable DoH enterprise-wide or bypass proxies/WAFs against policy.

## 20. Case Study D — Public IP Belongs to a Provider, Not the LAN Router

**Simulated context:** `app.lab.test` points to a CDN/cloud LB VIP; office hosts fail to reach the public FQDN while external hosts succeed. An engineer plans to add DNAT for that public IP on the internal router.

**Check first:** is that public address actually assigned/routed on the internal device? Which gateway do client packets to that IP hit? Does the CDN use regional edges, WAF/ACLs against the public NAT source, split DNS, or regional policies? If the public IP is external and **the LAN router does not own the traffic as a local VIP**, NAT reflection on R1 is not the fix.

If LAN users traverse **egress SNAT** to the CDN and get blocked by a WAF/rate limit, the fault lies in the **public external path** or service policy, not hairpinning between R1 and a private server. Coordinate with LB/CDN/WAF owners using public-source logs and request IDs; never spoof DNAT for a cloud IP onto a private server without design and authorization.

## 21. Case Study E — Hairpin TCP Succeeds, but Masked Source IP Causes 403

**Simulated context:** after enabling hairpin SNAT, TCP/TLS to the backend work, yet the app rejects API calls because the server sees every internal client as `10.20.0.1`.

```text
Client 10.20.0.30 -> Public VIP -> R1 SNAT 10.20.0.1 -> Server
TCP: SYN/SYN-ACK/ACK complete
TLS: certificate verified, handshake OK
HTTP: 403 from middleware source-IP allowlist
```

This is an **application policy failure caused by changed source identity**, no longer a failure to establish hairpin TCP. Inspect server access logs, WAF/ACL middleware, and client-IP preservation requirements. Potential solutions include a reverse proxy passing trusted client IP metadata, or approved routing/split DNS avoiding SNAT—never open source allowlists to `0.0.0.0/0` just to get HTTP 200.

**Takeaway:** NAT correctness includes **security impact and observability**, not merely getting `curl` to return 200.

## 22. Case Study F — NAT State Unsynced or Mapping Expired

**Simulated context:** two firewalls R1/R2 handle traffic in an HA cluster; during failover, some TCP/UDP sessions via the public IP drop, while new connections occasionally succeed. Logs like `no session` or `untracked` appear on the new node.

### Distinguishing Three Hypotheses

| Hypothesis | Matching Signs | Distinguishing Test |
|---|---|---|
| **State not transferred on failover** | Session existed on R1; replies hitting R2 drop for lacking mapping | Session sync/HA logs, pre- and post-failover captures |
| **Asymmetric routing** | SYN via R1, SYN-ACK via R2 lacking translation | Bidirectional FIB/routes, tuples, device session logs |
| **UDP mapping expired** | Request/response spaced far apart; NAT deleted state | Check timeouts/state aging, timestamps, reply path |

Some new TCP connections work because they build fresh state on the active node, while older connections drop on node switch. For QUIC/UDP, mapping expiry and NAT rebinding may show as retries or connection migration rather than TCP-like resets.

**Must prove:** log failover timestamp, original/translated tuples, session IDs, firewall ingress/egress, and conntrack status for the same flow. `[UNREPLIED]` alone does not prove "conntrack expired"; it can also mean replies took a different path.

**Remediation:** work with HA/routing and app owners to verify state sync, return paths, session timeouts, or designed retry/keepalive behavior. Never flush conntrack globally, set infinite timeouts, or permit uncontrolled asymmetry weakening security.

## 23. Traps That Mislead Hairpin NAT Diagnostics

1. **"It works from the Internet so it must work via public IP on LAN."** Port-forwards may match WAN ingress only without reflection.
2. **"Private IP works on LAN so hairpin already works."** Private IP flows take direct L2 paths bypassing NAT.
3. **"Server received SYN so NAT is fine."** Server may reply straight to client, skipping reverse NAT; check SYN-ACK.
4. **"Hairpin always requires SNAT."** SNAT is typically needed on same-subnet setups to pull replies through NAT; other topologies may already route replies via R1.
5. **"Just checking the DNAT hit counter is enough."** Counters show a rule matched a packet, not that filters, return path, TLS, or HTTP succeeded.
6. **"No entry in `conntrack -L` means client didn't send."** Packets may traverse another namespace/zone, offload, `notrack`, another device, or already expired.
7. **"WAN capture is empty so packets never reached the router."** Hairpin traffic can enter and exit strictly on the LAN interface.
8. **"Ping to public IP works so TCP/443 port-forward works."** The router can answer local ICMP without DNATing TCP.
9. **"SYN timeout definitely means DNAT failed."** Return routes, filter policies, NAT state, server listeners, or bad captures also cause timeouts.
10. **"Same public domain name means two hosts hit the same IP."** Split DNS, DoH, AAAA, CDNs, and proxies can direct them to different endpoints.
11. **"`curl --resolve` always forces the origin IP."** Forward proxies can override the connection target; read verbose output and captures.
12. **"Adding `-k` made HTTPS work so NAT is fixed."** Disabling TLS verification masks cert bugs and proves nothing about security.
13. **"HTTP 403 or 502 means TCP NAT timeout."** An HTTP responder replied; inspect WAF, auth, or upstream logs.
14. **"Enabling bridge hairpin mode fixes NAT."** L2 bridge hairpin is distinct from L3/L4 NAT.
15. **"Turning on LAN-wide SNAT has no side effects."** Source IPs get hidden, breaking audits, rate limits, and source ACLs.
16. **"Flushing the conntrack table is a harmless test."** It can sever every tracked active session.
17. **"One successful request proves all NAT members are healthy."** It may have tested only one 5-tuple, one HA node, or one LB backend.
18. **"TCP/443 works so QUIC/UDP443 must work."** The two protocols use different rules, states, and proxies.
19. **"Public IP in DNS definitely lives on the internal router."** It may belong to a CDN, cloud LB, or ISP CGNAT.
20. **"Once hairpin works, no need to re-test the Internet path."** Overly broad rules can break external port-forwarding or weaken filtering.
21. **"Client sees no SYN-ACK so server didn't reply."** Server may have sent a direct private SYN-ACK or replied along another path.
22. **"Server seeing the gateway source means a bug."** Under hairpin SNAT that is expected behavior, though logging/security needs still must be addressed.
23. **"Identical-looking rules on paper behave identically across zones."** Interface matches, policy routing, and conntrack zones differ.
24. **"Changing DNS affects only name resolution."** Split DNS can bypass WAFs, alter TLS termination, source policies, and endpoints.
25. **"Intermittent failures mean random NAT."** Check 5-tuples, HA failover, conntrack timeouts, ECMP, LB affinity, and timing.

## 24. Practice Exercises with Solutions

**Exercise 1.** External public-IP requests return HTTP 200 and LAN private-IP requests return HTTP 200, yet LAN public-IP requests hit SYN timeout. Can you assert the router lacks hairpin support?

*Answer:* Not yet. Verify the client used the exact public IP on TCP/443, capture on LAN gateway and server, check whether DNAT matches LAN, and check whether SYN-ACK returns through NAT. External port forwarding does not test NAT reflection.

**Exercise 2.** Router DNATs `198.51.100.10:443→10.20.0.20:443`; server and client share `10.20.0.0/24`. Server receives SYN from `10.20.0.30` and sends SYN-ACK straight from `10.20.0.20` to the client. Why does TCP fail?

*Answer:* Client expects peer `198.51.100.10` yet receives a private SYN-ACK missing reverse NAT because the reply bypassed the router. Replies must route through R1—typically via scoped hairpin SNAT or another approved architectural pattern.

**Exercise 3.** Hairpin DNAT and SNAT are active: R1 forwards `10.20.0.1:61000→10.20.0.20:443`. Where does the server send its reply?

*Answer:* `10.20.0.1:61000`, because the server sees the post-SNAT source IP/port. R1 uses state to reverse-translate, presenting the reply to the client as coming from `198.51.100.10:443`.

**Exercise 4.** A port-forward rule specifies `iifname WAN`. A LAN client sends SYN to the public IP; the router receives it, yet the server sees nothing. Is SNAT proven necessary?

*Answer:* Not yet. DNAT did not match LAN, so packets were never forwarded to the server. Investigate local delivery, ingress matching, and firewalls; evaluate SNAT/return path only after DNAT runs.

**Exercise 5.** A LAN client reaches `app.lab.test` normally, yet `curl --resolve` against the public IP fails. What does this suggest?

*Answer:* The normal FQDN likely resolved via split DNS to a private IP or traversed a proxy, avoiding hairpinning. Verify DNS answers/AAAA/DoH/proxies and packets to confirm.

**Exercise 6.** `conntrack -L` shows an `[UNREPLIED]` entry. Did the router definitely drop the return packet?

*Answer:* No. Conntrack has not seen a valid reply, yet the server might not have received the packet, replied via another gateway, or NAT/capture queried the wrong zone. Inspect server egress, return routing, and session logs.

**Exercise 7.** Client receives SYN-ACK from the public IP, sends ACK, and gets HTTP 403. Should you keep calling this "missing hairpin NAT"?

*Answer:* No for that flow; TCP translation succeeded well enough to reach HTTP. Inspect app auth/WAF/ACLs, especially whether SNAT masked the original client IP.

**Exercise 8.** A Windows host gets `TcpTestSucceeded=True` from `Test-NetConnection 198.51.100.10 -Port 443`. Is the TLS service definitely healthy?

*Answer:* No. That is only a TCP connect; test with `curl` using FQDN/SNI and cert verification, followed by HTTP/application checks.

**Exercise 9.** HTTP/2 over TCP/443 works, while HTTP/3 over UDP/443 fails. Can you conclude TCP NAT reflection is broken?

*Answer:* No. The two protocols have distinct rules and states; check QUIC Initial/response, UDP path, conntrack timeouts, tokens/versions, MTU, and HTTP/3 logs.

**Exercise 10.** The public IP in DNS belongs to a CDN, not the LAN router. Should you add a local DNAT for that IP right away?

*Answer:* No. Check ownership/routing, CDN path, WAF/ACL, and TLS termination. Local NAT reflection does not replace upstream architecture and can bypass security controls.

**Exercise 11.** Hairpin SNAT is enabled, so the server sees all internal clients as `10.20.0.1`; abuse protection rate-limits by IP. What is the risk?

*Answer:* Many clients share one identity IP, triggering shared rate limits and hindering audits/authorization. Evaluate trusted proxy architectures, logging, and policies; do not blindly remove SNAT and break return paths.

**Exercise 12.** After a rule fix, one public HTTPS `curl` from LAN succeeds. Is that enough to close the ticket?

*Answer:* No. Test multiple new connections, same-subnet and cross-VLAN sources, TCP/TLS/HTTP, and real business flows; verify external/public, internal/private, unpublished ports, and logs/conntrack show no regressions.

**Exercise 13.** The server sits on a different subnet from the client, and replies always traverse the same NAT gateway. Is hairpin SNAT mandatory?

*Answer:* Not necessarily. If DNAT and return path through the stateful device already work, SNAT may be unnecessary; verify with captures and policies instead of blindly copying same-subnet recipes.

**Exercise 14.** On the router, WAN capture shows no packets when a LAN client hits the public IP. Can you assert SYN never reached the router?

*Answer:* No. Hairpin flows can ingress/egress on LAN and be handled locally; capture on LAN/forwarding hooks and check session/NAT counters.

**Exercise 15.** After HA failover, old UDP sessions time out while new UDP requests from the same client get replies. Is the UDP app definitely down?

*Answer:* No. Old conntrack/NAT state may not have synced or mappings aged out; check session IDs/translations, return paths, and HA logs before proposing changes.

## 25. Hairpin NAT Incident Report Template

| Field | Simulated Record |
|---|---|
| Ticket, timestamp, and timezone | INC-HAIRPIN-006, 2026-12-08T10:00:00+07:00 |
| Symptom | LAN hosts on server subnet hit TCP timeout calling public FQDN; external OK |
| Internal client | `10.20.0.30:53000`, VLAN LAN-A, no VPN |
| FQDN and records | `app.lab.test` → A `198.51.100.10`; no AAAA in sample |
| Public service | `198.51.100.10:443/TCP` |
| Private backend | `10.20.0.20:443/TCP` |
| Gateway/NAT | R1 public `198.51.100.10`, LAN `10.20.0.1` |
| External Internet control | External `203.0.113.45` to public IP: HTTP 200 |
| LAN private control | LAN `10.20.0.30` to private IP, SNI preserved: HTTP 200 |
| Internal public test | 5/5 SYN timeouts in measurement window |
| Client egress capture | SYN to `198.51.100.10:443` |
| Router egress to server | Post-DNAT: `10.20.0.30:53000→10.20.0.20:443` |
| Server reply | `10.20.0.20:443→10.20.0.30:53000` direct |
| Conntrack | No matching reply observed through R1 in window (confirm exact zone) |
| Proven conclusion | Return path bypasses NAT after DNAT-only in same-subnet topology |
| Evidence limitations | Other ports/VLANs/IPv6 and HA state not yet tested |
| Proposed option | Properly scoped hairpin SNAT or policy-approved split DNS/proxy |
| Approved action | System owner logs change ID and rollback plan |
| Post-fix verification | Client receives public SYN-ACK, TLS/HTTP OK; external/private still OK |
| Impacts to monitor | SNAT masking client IP, audit, ACLs, load balancer sessions, abuse limits |

This template is valid only when **every observation rests on real captures/logs**. If you only observed client SYN retransmissions, the root-cause field must state **"SYN/SYN-ACK drop point undetermined,"** not pre-fill `SNAT missing`. Every report must separate **observed packets**, **hypotheses**, and **proven cause**.

### 25.1. Phrasing a Fully Evidenced Conclusion

> During the recorded window, client `10.20.0.30` connected to `198.51.100.10:443` but failed to complete the TCP handshake. R1 DNATed the SYN to `10.20.0.20:443` while preserving the client's private source. The server returned SYN-ACK directly to the same-subnet client without passing through R1, so the client never received a reply from the public tuple it dialed. External Internet and private-path controls worked. Based on topology and three-point captures, return-path bypass around R1 is the mechanical cause of the hairpin failure on the measured flow; remediation must preserve security policies and source-IP visibility.

Never generalize a finding proven for **one flow** into "the entire company's NAT is broken." If multiple public IPs, VPNs/VRFs, or edge devices exist, test each group separately.

## 26. Four-Way Post-Change Verification

Once the administrator deploys the approved fix, re-check:

1. **Internal client on server subnet** → public FQDN/IP: DNS matches design, TCP handshake, TLS hostname/chain, and HTTP/app complete.
2. **Client on another VLAN** → public IP: policies, NAT state, and functionality stay intact; no unintended SNAT scope creep.
3. **True external client** → public IP: port forwarding, WAF/LB, TLS, and HTTP remain operational; no new rule inadvertently broke WAN.
4. **Internal client** → private IP or private endpoint per design: unaffected, source-IP logging/ACLs remain valid.

Also record results for **new connections after idle**, source/translated ports, sample sizes, NAT table counters, and failover events if relevant. For apps using QUIC/UDP443, test **real HTTP/3** separately; HTTP/2/TCP does not substitute. For authenticated apps, test login/callbacks and Host headers, not just `/health`.

If switching to split DNS, verify internal resolvers, DoH/hosts/VPN clients, TTL/caching, IPv6, and that traffic still traverses mandatory proxy/WAF layers. If enabling SNAT, verify source-IP auditing/rate limits and verify **unauthorized** sources remain blocked—not just that one authorized client succeeded.

### 26.1. Case Closure Criteria

Never close a ticket after "one successful curl." Require at minimum: documented pre-fix failing hop, clear change/approval record, repeatable post-fix control passes, zero regression on external/private paths, no widened security exposure, evidence of real application workflows succeeding, and any untested surfaces logged as residual risks to monitor.

## 27. Diagnostic Checklist and Final Takeaway

- [ ] Captured symptom, timestamp, scope, source VLAN/VRF/VPN, and exact app/port.
- [ ] Confirmed whether **FQDN resolves to public or private IP**, checking AAAA/IPv6, DoH, hosts, and proxies.
- [ ] Compared **internal→public**, **internal→private**, and **external→public** with identical FQDN/SNI and criteria.
- [ ] Separated TCP timeout, RST, TLS error, HTTP error, and UDP/QUIC silence.
- [ ] Identified which device owns the public IP: internal router, upstream NAT, CDN, or cloud LB.
- [ ] Captured at client with right interface and 5-tuple, confirming whether SYN/UDP reaches the NAT gateway.
- [ ] Verified DNAT rule **matches LAN ingress**, port, and zone rather than assuming from WAN port-forwarding.
- [ ] Checked post-DNAT routing/filtering to the private server and exact backend/namespace.
- [ ] Captured at server to verify **whether source was SNATed** and whether replies route via gateway or direct to client.
- [ ] Checked conntrack original/reply tuples, flags, timeouts, zone/namespace, and offload caveats.
- [ ] Separated missing DNAT, missing SNAT, wrong return path, and stateful firewall drops.
- [ ] Once TCP/TLS succeed, pivoted to SNI/cert/Host/HTTP/auth/backend instead of continuing to blame NAT.
- [ ] For UDP/QUIC, tested with valid protocol clients and inspected timeouts, mappings, PMTU, and bidirectional packets.
- [ ] Evaluated SNAT impact on original client IP, audits, WAF/ACLs, abuse rate limits, and unauthorized access.
- [ ] Applied changes only via change control, preserving baseline evidence, rollback, and clear ownership.
- [ ] Re-tested across source/destination groups, public/private, external, real apps, and unpublished ports.

**Remember:** Failures accessing a public IP from the LAN can live in **DNS, routing, DNAT, SNAT, conntrack, firewalls, TLS, or HTTP**. True hairpin NAT means internal traffic destined for a **public endpoint** is redirected to an internal service while preserving **bidirectional** translation logic. Accurate diagnosis requires tracking three tuples: **client→public**, **gateway→private server**, and **reply reverse-translated back to client**. Change configuration only after captures/logs prove the failing hop and confirm the intended architecture, never by toggling NAT reflection or editing DNS on instinct.
