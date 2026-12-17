# Identifying the Impact of ECMP When Only Some Flows Fail

An internal application sometimes works and sometimes throws `TCP connection timed out`. Notably, two hosts on the same VLAN connect to the same destination IP and port 443, yet host A succeeds while host B repeatedly fails. Or on the very same host, one new connection succeeds while another hangs. You cannot declare "the network is flaky" from that symptom alone. One hypothesis to test is **ECMP (Equal-Cost Multi-Path)**: the routing device has multiple equal-cost next-hops and picks one path per flow using a distribution algorithm. If only one branch has an issue, flows mapped to that branch can fail while other flows keep working.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to practice defining symptoms and impact scope, and using measurements, routes/FIB, packet captures, and firewall/NAT logs to isolate failures across IP/routing, TCP, TLS, HTTP, and DNS where relevant; configuration changes happen only after gathering evidence. All addresses, devices, and outputs in this lesson are **simulated data for learning**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain ECMP, next-hop, FIB, the role of hashing, and the difference between **per-flow** and **per-packet** distribution.
2. Describe how one group of flows hashes to a healthy branch and another to a failing branch even when both share the same destination address.
3. Recognize the limits of `ping`, `traceroute`, `mtr`, TCP/443 tests, and retrying multiple times.
4. Collect complete flow characteristics (5-tuple), timestamps, routing/forwarding tables, next-hop state, and per-branch evidence.
5. Distinguish ECMP branch failures from ACLs/NAT, MTU/PMTUD, asymmetric return paths, load balancers, and backend errors.
6. Propose reproducible control checks and prove the application recovered after changes.

## 2. How Does ECMP Work?

### 2.1. One Destination, Multiple Equal-Cost Next-Hops

A typical routing device looks up the destination by **longest-prefix match**, then selects a forwarding entry in the FIB (Forwarding Information Base). When multiple paths to the **same prefix** with equivalent cost/preference are installed in the FIB, the device can implement **ECMP** to distribute traffic across multiple next-hops. The number of paths selected, weights, hash algorithm, and failure detection depend on the router, network OS, line card, ASIC, protocol, and configuration.

```text
                  ECMP to 10.50.0.0/24
                      ┌─────────────┐
Client 10.10.20.25 ──►│ Router R1   │
                      │ FIB: 2 NH   │
                      └──────┬──────┘
                             │
                  ┌──────────┴───────────┐
                  │                      │
            Branch A: R2-A         Branch B: R2-B
             192.0.2.2             192.0.2.6
                  │                      │
                  └──────────┬───────────┘
                             ▼
                     VIP 10.50.0.20:443
```

If branch A has an ACL blocking TCP/443 or a return-path failure, only flows placed on branch A may fail. Branch B still forwards normally, so "having one successful HTTPS connection" does not rule out a fault on branch A.

**Important:** ECMP is the capability to use multiple **equal-cost routing paths**. It does not mean every router automatically creates ECMP; nor does it mean all paths have identical capacity, are split 50/50 in a small sample, or have identical health. Some systems implement UCMP (unequal-cost multipath), weighted ECMP, or resilient hashing: always inspect the real device configuration.

### 2.2. Per-Flow Hashing and the 5-Tuple

Many devices pick a next-hop via a hash of fields in the packet. A common model is the **5-tuple**:

| Field | Example | Potential Effect |
|---|---|---|
| Source IP | `10.10.20.25` | Two different source hosts may land on two branches |
| Destination IP | `10.50.0.20` | Different destination can change branch even from the same host |
| IP Protocol | `TCP` (6), `UDP` (17) | ICMP ping and TCP/443 may not take the same branch |
| Source port | `55001` | Two new TCP connections can hash differently |
| Destination port | `443` | TCP/443 and TCP/8443 can pick different branches |

This is a **conceptual model**. Not every router hashes all 5 fields: some devices use source/destination IPs, MAC addresses, VLANs, MPLS labels, tunnel inner/outer headers, or other fields; ECMP seeds can also vary across routers/devices. Hashing is commonly implemented to keep **packets of one flow** on the same path, reducing packet reordering.

**Simulated example:**

```text
TCP 10.10.20.25:55001 -> 10.50.0.20:443  => hashes to branch A (fails)
TCP 10.10.20.25:55002 -> 10.50.0.20:443  => hashes to branch B (works)
TCP 10.10.20.26:55001 -> 10.50.0.20:443  => hashes to branch B (works)
ICMP Echo 10.10.20.25 -> 10.50.0.20      => may take branch B
```

This simulated table is **not an actual hash computation**. You cannot look at port `55001` and determine with certainty which branch it takes without FIB/hash/counter data from the system. Source ports can also be **changed by NAT** upstream of ECMP, making the downstream hash differ from the 5-tuple observed at the client.

### 2.3. Per-Flow, Per-Packet, and Flowlet

| Distribution Mode | Principle | Diagnostic Implication |
|---|---|---|
| **Per-flow / per-connection** (common) | Same flow stays on one next-hop per hash | One TCP connection can fail consistently; a new connection with a different source port may succeed |
| **Per-packet** | Packets of the same flow can be split across multiple next-hops | Can cause reordering and makes it hard to infer "flow X belongs to branch A"; do not assume this mode is active |
| **Flowlet/adaptive** (some systems) | Switches packet bursts based on inter-packet gaps or load | Same flow can shift branches over time; requires dedicated telemetry/config inspection |
| **Resilient hashing** | Reduces how many flows move next-hops when membership changes | Does not eliminate a broken branch; limits disruption during certain path changes |

Exact behavior can change after a router reboot, next-hop count change, FIB update, or rebalancing. Do not assume as a rule that the **same 5-tuple will forever take the same path** on every device at all times.

### 2.4. How Does ECMP Differ from LACP and Application Load Balancers?

- **ECMP** selects paths at the IP/forwarding layer across routing next-hops.
- **LACP/port-channel** bundles Ethernet links into a logical group. LAG itself also hashes per flow, so a symptom of "some flows failing" **can be caused by a bad LAG member**, not ECMP.
- **L4/L7 load balancers** select backends or proxy based on connections, cookies, hostnames, HTTP requests, etc. One unhealthy backend also makes a fraction of connections fail even when ECMP is completely fine.
- **NAT/stateful firewalls** can differentiate flows by connection state; outbound and return traffic crossing different stateful devices can be dropped even though routes exist.

Therefore, find **where the working and failing flows first diverge** before asserting an ECMP fault.

## 3. Symptoms Suggesting an ECMP Branch Problem

| Measured Phenomenon | Why Think of ECMP? | What Still Needs Ruling Out? |
|---|---|---|
| Same destination IP/port; one client group always succeeds, another always times out | Different hash by source IP | Source-network policies, ACLs, NAT, proxies, different DNS |
| Same client; some new TCP connections succeed, others hang | New source port can change hash | Backend pool, ephemeral port/NAT, firewall state, server limits |
| Ping to destination IP succeeds, yet TCP/443 fails selectively | ICMP and TCP can hash differently or hit different policies | ICMP/TCP filtering, port policies, TLS/app |
| Repeated traceroutes show different intermediate branches | Multiple paths exist or probes alter hash | Probe-based load balancing, unclear ECMP, ICMP response policies |
| Failures began after adding an ECMP next-hop / changing routing | Membership/hash may have changed | New-path ACLs, interfaces/MTU, simultaneous backend changes |
| Some flows show SYN retransmissions, others finish handshakes | Branch may drop SYN or SYN-ACK | Stateful firewall, return route, listener, NAT |
| Connections handshake, yet large payload transfers stall selectively | Branches have different PMTU or congestion | PMTUD, TCP MSS, TLS/app timeout, backend load |
| Only HTTP/3/QUIC fails, HTTP/2 over TCP works | UDP and TCP may travel/be handled differently | UDP/443 firewall, QUIC migration, NAT timeout |

**Suggestive symptoms are not conclusions.** Actual impact depends on traffic mix, hash inputs, branch count, and hop policies. Do not use "about half the requests fail" to assert a router has exactly two next-hops.

### 3.1. Flow and Request Are Not Always One-to-One

A single TCP connection can carry **multiple HTTP requests** via keep-alive, HTTP/2 multiplexing, or long-lived connections. If all requests on one TCP connection succeed while opening new connections fails, per-5-tuple ECMP differences are a reasonable hypothesis.

Conversely, if **one HTTP request on an otherwise healthy TCP connection** returns `503` while the previous request returned `200`, do not assume ECMP re-picked a branch per request. Check the backend, proxy, app, and whether the connection was actually re-opened.

## 4. Locking Down Scope and Flow Identity Before Testing

Record at minimum:

1. **Symptom and timing:** timeout at DNS, TCP connect, TLS handshake, HTTP, or data download? Specific frequency and time window?
2. **Actual source/destination:** source IP, destination IP, IPv4/IPv6, client interface/VPN/proxy; does the same FQDN return multiple IPs?
3. **Flow 5-tuple:** protocol, source/destination addresses and ports, start timestamp, handshake status; with NAT, capture **both pre- and post-NAT** 5-tuples if available.
4. **Comparison point:** one working flow and one failing flow sharing the same service/destination IP, close in time and under similar conditions.
5. **Topology:** which router has multiple next-hops, which uplinks/port-channels/firewalls/VRFs sit between source and destination, and what the return route looks like.
6. **Recent changes:** added/removed next-hops, enabled ECMP, ACL/NAT updates, MTU changes, LAG member changes, backend shifts, router upgrades.

Do not cite a "30% failure rate" without sample size, sampling method, number of distinct connections, and the connection-to-request relationship. A test repeating 100 requests over **one** HTTP/2 connection may actually test only **one hashed flow**.

### 4.1. Comparable Log Table Template

| Timestamp | Source:Port | Dest:Port | Protocol | TCP/TLS/HTTP Outcome | Confirmed Next-Hop |
|---|---|---|---|---|---|
| 09:10:01 | `10.10.20.25:55001` | `10.50.0.20:443` | TCP | SYN timeout | R2-A per forwarding telemetry |
| 09:10:05 | `10.10.20.25:55002` | `10.50.0.20:443` | TCP | TCP + TLS + HTTP 200 | R2-B per forwarding telemetry |
| 09:10:12 | `10.10.20.26:55003` | `10.50.0.20:443` | TCP | HTTP 200 | R2-B per forwarding telemetry |

**Warning:** the next-hop column in this table represents **values confirmed by devices/capture points**; never fill it in manually based on ping or source port. When the chosen path is unknown, write "unidentified" to avoid treating guesses as evidence.

## 5. Choosing Tests Matching the Flow Under Investigation

### 5.1. DNS, Routing, and Protocol Must Be Fixed

First check whether the hostname reliably resolves to the same IP:

**Linux:**

```bash
getent ahosts app.internal.test
ip -br addr
ip -4 route
ip -4 rule show
ip -4 route get 10.50.0.20
```

**Windows PowerShell:**

```powershell
Resolve-DnsName -Name app.internal.test -Type A
Resolve-DnsName -Name app.internal.test -Type AAAA
Get-NetIPConfiguration
route print
Test-NetConnection -ComputerName 10.50.0.20 -Port 443 -InformationLevel Detailed
```

`ip route get` on the client only tells you **the route and nearest next-hop the client plans to use**; it does not show whether intermediate router R1 distributes ECMP to R2-A or R2-B. If the network uses a proxy/VPN, the real path may not even start from the expected interface/destination.

Use a fixed destination IP so DNS-based CDN/load balancing does not obscure the hypothesis. When testing HTTPS against a specific IP while needing the right hostname for **SNI, certificate validation, and HTTP Host**, use `curl --resolve` where permitted.

### 5.2. Testing Multiple New TCP Connections in a Controlled Way

On Linux, an example using `curl` with the exact destination IP; confirm no proxy alters the path:

```bash
# Each line runs a new curl process using the same destination IP, hostname, protocol, and port
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health
```

Each process typically opens a new connection, though the **OS/NAT-selected source port may differ**; use captures/logs to see what it actually was. If `curl` connects via a proxy, `--resolve` does not necessarily force the client→proxy IP; check proxy environment variables and `NO_PROXY` policies before interpreting.

In an **authorized lab**, you can explicitly specify source ports to create distinct 5-tuples:

```bash
curl -4 -v --connect-timeout 4 --max-time 15 \
  --local-port 55001 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --local-port 55002 \
  --resolve app.internal.test:443:10.50.0.20 \
  https://app.internal.test/health
```

`--local-port` can collide with ports in use or `TIME_WAIT`; two tests **do not guarantee** hitting two different branches because hashing depends on the device. NAT may rewrite the source port, proxies open separate connections, and some devices hash on IPs while ignoring ports. Do not use this command to generate heavy load or force behavior on production systems.

**Windows:** `curl.exe` also supports `--local-port` depending on version; `Test-NetConnection` is a convenient TCP test but **does not let you choose a source port the same way**. To identify the actual port, inspect packet captures/logs or the socket table while the connection is active.

### 5.3. Separating TCP, TLS, and HTTP Milestones

```bash
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  --resolve app.internal.test:443:10.50.0.20 \
  -w 'remote=%{remote_ip} local=%{local_ip} sport=%{local_port} code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.internal.test/health
```

The `%{local_port}` variable and some format fields require a recent enough `curl` version. These timings are **cumulative milestones from test start**, not independent stage durations. A non-zero `time_connect` indicates TCP to the endpoint completed; `time_appconnect` and HTTP status help distinguish TLS from application processing. If the flow fails at TCP SYN, do not jump to fixing certificates or HTTP backends based on pure guesswork.

### 5.4. Measuring from the Actual Client and a Control Point

If one host fails and another succeeds, record:

- Actual source IP, VLAN/VRF, subnet, policy routes, NAT, and VPN for each host.
- **Identical** destination IP and identical port/protocol.
- Did the attempt open a new connection, or use HTTP/2 keep-alive or connection pooling?
- Accurate timestamps; same time window to avoid routing/load changes at another time.
- Failure type: SYN timeout, RST, TLS error, HTTP 403/502/503/504, or large payload stall.

Do not conclude ECMP just because hosts A and B behave differently: subnet/address ACLs, split-horizon DNS, and user-based policies may explain it better.

## 6. Traceroute and MTR: Very Useful, Yet Potentially Misleading

### 6.1. Why Can Traceroute Show Multiple Branches?

On many Linux systems, default `traceroute` sends UDP probes with **changing destination ports** across TTLs and probes. If ECMP hashes on port, probes within **the same command** can traverse different branches. The printed per-hop output can stitch multiple real paths into one imaginary path, even showing routers that never connect sequentially for a single packet.

```text
Probe TTL 1: picks branch A --> router A1 replies
Probe TTL 2: picks branch B --> router B2 replies
Probe TTL 3: picks branch A --> router A3 replies

Printing A1 -> B2 -> A3 does not prove that is a continuous path!
```

For ICMP, ICMP-based traceroute / Windows `tracert` can also hash differently based on varying fields/identifiers or be shaped by ICMP policies. A `* * *` line means no matching reply arrived before timeout; routers may rate-limit ICMP Time Exceeded rather than dropping application traffic.

### 6.2. Reference Trace Commands

**Linux (common traceroute implementations):**

```bash
# Default UDP traceroute, no reverse DNS
traceroute -n -q 3 -w 2 -m 20 10.50.0.20

# ICMP Echo probe
traceroute -I -n -q 2 -w 2 10.50.0.20

# TCP SYN probe to the exact HTTPS port, if supported by your traceroute
traceroute -T -p 443 -n -q 2 -w 2 10.50.0.20

# Monitor over time, if mtr is available and authorized
mtr -n 10.50.0.20
```

**Windows:**

```powershell
# Windows tracert uses ICMP Echo by default
tracert -d -h 20 -w 1500 10.50.0.20
```

Syntax, privileges, and supported modes vary by version/tool. On many systems `mtr` uses ICMP by default and displays per-hop reply loss/RTT; **loss at an intermediate hop with zero loss at the destination** typically reflects ICMP rate limiting/control-plane policing rather than transit data loss.

### 6.3. Paris Traceroute and Preserving Hash Fields

Tools like **Paris traceroute** are designed to control the fields affecting ECMP selection, making it easier to measure one consistent path in per-flow load-balanced networks. This avoids some "phantom" paths caused by `traceroute` varying UDP destination ports.

However, such tools still **do not guarantee** replicating the application's exact 5-tuple: routers may hash on other fields, NAT/tunnels alter headers, real flows use different TCP/UDP ports, or network state changes. If Paris traceroute is not installed, do not install it onto production just to guess paths; prioritize authorized tools and telemetry.

### 6.4. Traceroute's Biggest Limitations

Traceroute reveals **which routers answered probes at each TTL/Hop Limit**. It does not reliably tell you:

- All application TCP/443 packets follow the exact path displayed.
- A router showing `*` is where all packets are dropped.
- RTT to hop N is the latency of solely the **link before hop N**.
- The return path matches the forward path.
- The printed router is the faulty device; the replying address may belong to another interface.

Use traceroute to **form branch hypotheses**, then confirm with FIB/forwarding counters, firewall logs, and captures of real traffic.

## 7. Checking Routing Tables and FIB on the Router

### 7.1. Reading Routes on a Linux Router (When Authorized)

```bash
# Routing table and policies for the active namespace/VRF
ip -4 route show
ip -4 rule show
ip -4 route get 10.50.0.20
ip nexthop show

# View interface counters, errors, and next-hop neighbors
ip -s link
ip neigh show
```

Illustrative ECMP route syntax on Linux:

```text
10.50.0.0/24
  nexthop via 192.0.2.2 dev eth1 weight 1
  nexthop via 192.0.2.6 dev eth2 weight 1
```

**Do not treat the routing table as proof that every next-hop forwards packets cleanly.** Linux routing policy/VRF/network namespaces can change selected paths by source/mark; FIB offload or hardware may behave differently. `ip route get` for a destination IP returns one specific path, yet still does not describe all hash inputs/flows or the health of downstream devices. Some `iproute2` versions support sample selectors `ipproto`, `sport`, `dport` on `route get`; check your version's help first, and note results only apply to that device/namespace.

### 7.2. On Dedicated Routers/Switches

Cisco IOS/IOS-XE syntax typically includes read-only commands such as:

```text
show ip route 10.50.0.20
show ip cef 10.50.0.20
show interfaces
show logging
```

Some platforms also support CEF/forwarding lookups by source/destination IP pair or 5-tuple, such as variants of `show ip cef exact-route`. **Do not assume an IP-pair lookup considers ports/protocol**; granularity varies by platform and ASIC. On Junos, EOS, NX-OS, FRR, or SDN appliances, use the equivalent route/FIB, next-hop group, ECMP hashing/flow-selection, and interface statistics commands per vendor documentation.

More important than memorizing syntax is collecting:

1. Destination prefix and the **next-hops actually programmed into the forwarding plane** at failure time.
2. Link status, BFD/keepalives, adjacency/ARP-ND, and readiness of each branch.
3. Hash algorithm/fields, branch count, and recent membership changes if telemetry provides them.
4. ACL drop counters, interface errors, queue discards, policers, and NAT/conntrack on each branch.
5. VRFs/policy routes/tunnels and the flow's return route.

If multiple ECMP routers sit in series, a flow can undergo **multiple branch selections**. The hash at R1 does not determine the choice at R3; locate the actual fork point in your infrastructure.

## 8. Packet Captures and Logs: Finding the First Branch Dropping Data

### 8.1. Capture Only the Authorized Test Flow

Suppose a TCP connection is confirmed as:

```text
Client:  10.10.20.25:55001
Server:  10.50.0.20:443
Proto:   TCP
Time:    09:10:01.123 GMT+7
Status:  SYN retransmission; no SYN-ACK at client
```

On the Linux source host, when authorized:

```bash
# Capture exact IP and port of the test connection
sudo tcpdump -ni eth0 -tttt \
  'tcp and src host 10.10.20.25 and src port 55001 and dst host 10.50.0.20 and dst port 443'

# To see both TCP directions, use a symmetric host/port expression
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.10.20.25 and host 10.50.0.20 and port 443'
```

The second filter retains packets for that IP pair involving port 443 on one end; narrow by `tcp.stream` in Wireshark or exact ports once the real 5-tuple is known. On switches/routers or firewalls, use device mirror/SPAN, built-in packet capture, or flow telemetry if permitted.

**Do not leak sensitive payloads.** In most ECMP incidents, 5-tuple headers, TCP flags, timestamps, and packet counts suffice to distinguish branches; HTTPS/TLS payloads are encrypted anyway and should not be captured unnecessarily.

### 8.2. Choosing Observation Points Along Hops

```text
Client      R1             Branch A R2-A          Server/VIP
  |          |                |                        |
  | SYN -----|--------------->| ----- X ?              |
  |          |                |                        |
  |          |----- Branch B R2-B -------------------->|
  |          |                  <----- SYN-ACK --------|
```

Aim to answer **three questions**:

1. **Did R1 receive the failing flow's SYN?** If not, the fault may lie between client and R1, on another route, source policy, or wrong capture point.
2. **Did R1 forward SYN to branch A or B?** Use egress counters/flow telemetry/captures on branch interfaces, accounting for NAT/tunnels and exact timestamps.
3. **Did SYN reach the destination and did SYN-ACK return?** If SYN reached the server yet SYN-ACK never reached the client, investigate the return path, firewall state, NAT, or policies; do not blame the entire problem on the outbound path.

With **asymmetric routing**, SYN may traverse branch A while SYN-ACK returns via branch B. This can be completely valid in plain IP routing, but **stateful firewalls** or NAT devices not sharing state may drop the reply. Asymmetry is not automatically an error; the root cause to prove is the **actual policy/state/NAT dropping packets**.

### 8.3. Distinguishing "Packet Not Seen" from "Packet Dropped"

Not seeing SYN in a capture has many possible reasons: the flow took another interface, traffic was NATed/encapsulated, capture was placed at the wrong point, SPAN dropped packets, ASIC/hardware offload bypassed capture, wrong filter, or skewed time windows. To conclude a hop dropped a packet, combine in/out evidence on both sides with matching logs/counters.

Example:

| Evidence Source | Same-Flow, Same-Time Observation | Conditional Inference |
|---|---|---|
| Client capture | Repeated SYN, no SYN-ACK | Client has not received a TCP reply |
| R1 ingress | Receives failing flow's SYN | Client→R1 path is delivering packets |
| R1 egress branch A | Transmits SYN toward A | R1 selected branch A |
| Firewall A log | `deny tcp src 10.10.20.25:55001 dst 10.50.0.20:443` | Deny policy matches flow; verify exact rule/action |
| R2-B log of working flow | Connection allowed, handshake succeeds | Branch B provides control comparison |
| Server capture | No SYN seen for failing flow | Consistent with flow blocked before server, if capture is valid |

When Firewall A's log proves a drop, you do not need to infer from a traceroute `*`. However, addresses/ports at the firewall may differ from the client due to NAT; correlate translation/session IDs and flow direction. Logs are sometimes aggregated by counter, delayed, or omit source ports; match certainty to actual evidence.

## 9. Case Study A: Two ECMP Branches, One Blocks TCP/443

**Simulated context:** Employees from `10.10.20.0/24` access HTTPS `app.internal.test` at VIP `10.50.0.20`. Router R1 has two ECMP next-hops to prefix `10.50.0.0/24`. Users report some connections work while others time out. DNS, destination IP, and port are all fixed.

### Step 1 — Collect Enough Results to See Per-Flow Divergence

Suppose in a set of isolated connection tests, TCP logs show:

| Flow | Destination | Outcome | Notes |
|---|---|---|---|
| `10.10.20.25:55001` → `10.50.0.20:443` | TCP | SYN timeout | No SYN-ACK received |
| `10.10.20.25:55002` → `10.50.0.20:443` | TCP | HTTP 200 | TLS and `/health` path succeed |
| `10.10.20.25:55003` → `10.50.0.20:443` | TCP | SYN timeout | New connection |
| `10.10.20.25:55004` → `10.50.0.20:443` | TCP | HTTP 200 | New connection |

Do not conclude odd ports go to branch A and even ports go to branch B: this is just a **simulated sample**. Query the router/telemetry to confirm each flow's **actual next-hop**.

### Step 2 — Check Routes and FIB at R1

Router output shows two equal-cost next-hops both installed in the FIB:

```text
Prefix 10.50.0.0/24
  next-hop 192.0.2.2, interface Eth1 -> R2-A
  next-hop 192.0.2.6, interface Eth2 -> R2-B
  ECMP members: 2, both forwarding
```

"Both forwarding" only states **the paths are installed and used by the router**, not that R2-A handles TCP/443 properly. Simulated per-flow logs at R1 show ports `55001/55003` went to R2-A and `55002/55004` went to R2-B. This supports the hypothesis that **branch A has an issue**.

### Step 3 — Correlate Packets and Policies on Branch A

R1 egress capture toward A shows SYN of the failing flow; Firewall A logs:

```text
09:10:01.126 policy=deny src=10.10.20.25:55001 dst=10.50.0.20:443 proto=tcp
09:10:07.141 policy=deny src=10.10.20.25:55003 dst=10.50.0.20:443 proto=tcp
```

Server capture sees no SYN for the failing flows, while branch B completes handshakes and returns HTTP 200. On this basis, you can conclude **a deny policy on branch A matches the failing flows**. To conclude the **root cause**, check the policy's intent, zone/interface, rule order, recent changes, and why R2-B has a different policy.

### Step 4 — Propose Scoped Remediation and Verify

The firewall owner confirms this is a **configuration drift** from approved policy and adjusts the specific rule per procedure. Do not open `allow any-any` or remove ECMP to make the error "vanish": that does not prove you fixed the real cause and alters security/availability.

After the change, re-test **new connections confirmed to traverse each ECMP next-hop** and client groups; check TCP handshakes, TLS, HTTP bodies, deny logs, and counters. Running one successful HTTPS request and closing the incident may leave the broken branch untested.

**Scope of conclusion:** this case proves selective flow failures tie to one ECMP branch, yet the real fault is the policy on branch A; ECMP merely determines which flows encounter that fault.

## 10. Case Study B: Asymmetric ECMP Across Stateful Firewalls

**Simulated context:** Two firewalls `FW-A` and `FW-B` act as ECMP next-hops of a router, yet session state **is not shared** or configuration requires symmetry. Client SYN goes through FW-A to the server; the return route hashes through FW-B.

```text
Client 10.10.20.25
     | SYN
     v
   R1 -- ECMP --> FW-A -- SYN --> Server
                     |
               TCP state on FW-A

Server -- SYN-ACK --> FW-B -- drop? --> R1 --> Client
                       no state for SYN
```

If FW-B drops `SYN-ACK` packets belonging to no known session, the client retransmits SYN even though the server replied. This is an illustrative model; HA firewalls may sync state or support asymmetric flows depending on platform, so **never assume ECMP through firewalls is always broken**.

### How to Prove It

1. Client capture shows SYN, no SYN-ACK.
2. Server capture shows SYN and sends SYN-ACK.
3. FW-A capture/logs show outbound SYN arrived and created state.
4. FW-B capture/logs show return SYN-ACK and drop due to missing session state, if telemetry supports it.
5. Bidirectional routing/FIB tables explain why forward and return paths hit two different firewalls.

Remediation depends on architecture: adjust routing/policies to ensure a valid stateful path, implement properly engineered HA/state synchronization, or use another approved design. Never blindly add a vague "allow established" rule without understanding session/NAT/security models.

### NAT Can Also Shift Hashes

SNAT/DNAT or tunnels can change source/destination IPs, source/destination ports, and the selected route. Obtain the **translation map** (original tuple ↔ translated tuple), determine whether ECMP sits **before or after NAT**, and only then compare hashes/packets across branches. If IP/port changed, filtering downstream captures on the original tuple will miss packets even when flowing normally.

## 11. Case Study C: Only Large-Payload Flows Stall Due to PMTU on One Branch

**Simulated context:** Both next-hops complete TCP/443 handshakes fine. Some connections uploading large files or sending large HTTP payloads hang; small `/health` requests always succeed. Branch A traverses a tunnel with a lower effective PMTU than branch B.

### Possible Mechanism

IP packets larger than PMTU can be dropped when **IPv4 forbids fragmentation (DF)** or in IPv6 when routers do not fragment. Path MTU Discovery requires proper ICMP messages (IPv4 `Fragmentation Needed`, IPv6 `Packet Too Big`) or alternative probing. If those notifications are filtered, the app may retransmit large segments until timeout. Some devices use MSS clamping or PLPMTUD depending on stack; verify behavior via real measurements.

**Suggestive symptom, not a conclusion:** TCP SYN/SYN-ACK succeed, while TLS ClientHello or large data stalls/slows on one branch while flows to the same destination hashing onto the other branch succeed. Distinguish MTU issues from slow backend processing of large payloads or network congestion.

### Additional Tests and Data

```bash
# Linux, probe IP path; tracepath may not follow the app's ECMP hash
tracepath -n 10.50.0.20

# IPv4 size probes with DF in an authorized lab; 1472 + 8 ICMP + 20 IP = 1500
ping -4 -c 3 -M do -s 1472 10.50.0.20
ping -4 -c 3 -M do -s 1372 10.50.0.20
```

**Do not use ping success/failure as confirmation of PMTU for a TCP flow**: ping is ICMP, its hash may differ from TCP/443, and IP options/tunnel headers and ICMP policies alter the test. Inspect TCP MSS, packet direction, retransmissions, ICMP replies, and packet captures **on both branches A and B**, alongside real application payload tests. If only branch A has lower MTU, the fix belongs on the tunnel/PMTUD/MSS per design, not arbitrarily lowering MTU on every host.

## 12. Distinguishing ECMP Faults from Similar Phenomena

| Situation | Why It Can Resemble ECMP | Distinguishing Evidence |
|---|---|---|
| **Faulty LAG member** | Flow hashing sends some connections onto a bad member link | Inspect port-channel/member status, member errors, traffic counters; ECMP FIB may have only one next-hop |
| **Load balancer with bad backend** | Some connections land on backend A | LB session/target logs, health checks, backend capture; router path may be identical |
| **Multi-A/AAAA DNS** | Clients pick different destination IPs | Pin destination IP, IPv4/IPv6 family, resolver/cache before comparing |
| **Source/port ACL** | Certain clients or ports are blocked | Firewall rules, zones, policy logs; no multiple next-hops needed |
| **NAT port exhaustion / conntrack limit** | New connections fail unevenly | NAT allocation/state counters, session table, failures correlating with time/load |
| **Congestion on one link** | Flows on that branch see high RTT/loss | Interface queues/drops, link utilization, RTT/retransmissions per branch |
| **Asymmetry across stateful firewalls** | SYN and SYN-ACK take two branches | Bidirectional captures, state tables, deny logs |
| **Different routing policy/VRF** | Different sources get different paths | Source-based rules, VRFs, policy routes/marks, per-context FIB |
| **HTTP keep-alive and connection pooling** | Requests alternate working and failing | Record TCP connection ID/5-tuple and backend request ID; HTTP requests != flows |
| **TLS/HTTP application error** | Some requests/hosts/backends fail | TCP handshake completed; TLS alerts or HTTP codes, app/proxy logs |

Because many mechanisms yield similar symptoms, **decisive evidence** requires observing both the forwarding choice in the FIB and packets/flows traversing the failing branch—never rely solely on statistical failure dispersion.

## 13. A Pragmatic Diagnostic Flowchart

```mermaid
flowchart TD
    A["Some clients/connections fail, others succeed"] --> B["Lock down DNS, dest IP, protocol, time, proxy/VPN/NAT?"]
    B --> C["Capture 5-tuples and compare one working vs. one failing flow"]
    C --> D{"Failure at TCP connect or later?"}
    D -->|"TCP SYN fails handshake"| E["Capture SYN and SYN-ACK both ways; check ACL/NAT"]
    D -->|"TCP OK; TLS/HTTP fails"| F["Check TLS/proxy/backend & payload; still compare flows if needed"]
    E --> G["On relevant router: does ECMP exist in FIB?"]
    F --> G
    G --> H{"Do working and failing flows take different next-hops?"}
    H -->|"Unclear"| I["Measure FIB/hash/counters/captures at fork & branches"]
    H -->|"Yes"| J["Check firewall, MTU, uplink, return route on each branch"]
    H -->|"No"| K["Check policy/host/backend/common path & application"]
    I --> J
    J --> L["Confirm cause with two-sided logs and control checks"]
    K --> L
    L --> M["Apply scoped fix per procedure; test multiple flows & workflows"]
```

In practice, record **observation, hypothesis, distinguishing test, outcome** at every step. All tests on live networks must respect access controls and traffic limits; avoid firing excessive test connections that worsen an outage.

## 14. Reasoning Traps to Avoid

1. **"Two next-hops means exactly 50% of connections hit each branch."** Hashes can skew, weights can differ, sample sizes can be small, flow keys repeat, or resources vary.
2. **"Pinging the destination works, so both ECMP paths are healthy."** ICMP ping typically hits only one hash/method; TCP/443 can take the other branch.
3. **"Traceroute shows router X with asterisks, so X drops app traffic."** ICMP Time Exceeded may be rate-limited or take another return path; probe type differs from app traffic.
4. **"Many HTTP requests succeeded, proving multiple ECMP flows are healthy."** HTTP/2 or keep-alive can reuse the same TCP connection.
5. **"Changing source port definitely changes the branch."** Routers may exclude ports from hashing, NAT rewrites ports, or multiple ports fall into the same bucket.
6. **"ECMP itself is the bug whenever flows behave differently."** Usually the root issue is a policy, link fault, MTU, or device on one branch; ECMP just decides which traffic hits it.
7. **"Pulling one ECMP branch out of the FIB is enough diagnosis."** Changing routes impacts other traffic and hides root cause; get read-only evidence first and follow change management.
8. **"Forward and return paths must be identical."** IP routing can validly be asymmetric; only when stateful policy/NAT or other logic requires symmetry does it break.
9. **"Not seeing packets in destination capture means the nearest router dropped them."** Capture may use the wrong interface/filter, tunnel/NAT changed headers, or offloading hid them.
10. **"IP route shows ECMP, so the ASIC splits just as printed."** Hardware forwarding, nexthop groups, BFD/adjacencies, and policies can differ from control plane; verify FIB/telemetry.
11. **"A path healthy this morning stays healthy after changes."** Hash seeds, next-hop membership, route policies, NAT mappings, and load change over time.
12. **"HTTP 503 is definitely ECMP."** An HTTP status means an application/proxy component replied; check backend logs and request IDs to isolate service faults.

## 15. Practice Exercises with Solutions

**Exercise A.** Same client/destination/port 443: connection from source port 55001 times out, port 55002 gets HTTP 200. Is that enough evidence to conclude ECMP hashes by source port?

*Hint:* No. You need the actual post-NAT 5-tuple and router forwarding selection; test multiple controlled flows, rule out proxy/LB, and compare FIB/captures. Different ports could be mere correlation.

**Exercise B.** UDP traceroute shows R2-A at TTL 4 and R3-B at TTL 5. Is R2-A definitely connected directly to R3-B?

*Hint:* No. UDP probes usually vary destination port/flow hash across TTLs, so each line can belong to a different branch. Use flow-preserving traces like Paris traceroute where appropriate, and cross-check topology/FIB and packet captures.

**Exercise C.** Firewall FW-A receives SYN, server receives SYN and sends SYN-ACK, yet FW-B drops SYN-ACK for having no session. What is the issue, and must ECMP be disabled?

*Hint:* This is asymmetry through stateful firewalls that do not share state/policy; design proper routing/state sync/NAT rather than assuming ECMP must be turned off.

**Exercise D.** `/health` consistently returns 200, yet 20 MB uploads hang for flows taking tunnel branch A. What do you check?

*Hint:* PMTU, TCP MSS, DF/ICMP Fragmentation Needed or IPv6 Packet Too Big, retransmissions, captures, and large-payload traffic across both branches. Small pings are insufficient.

**Exercise E.** R1 has only one next-hop to the server, yet two physical links in a port-channel; some flows time out. Could it be ECMP?

*Hint:* It could be a faulty LAG member rather than L3 ECMP on R1. Check per-member hashing/counters and forwarding telemetry.

**Exercise F.** Ping works, TCP/443 SYN times out, yet TCP/80 connects; both use the same IP. Can you assert port 443 hits a bad ECMP branch?

*Hint:* Not yet. Hashing can consider destination port, yet port 443 ACLs/firewalls and listeners are also hypotheses. Inspect policies/logs and the actual next-hop per flow.

**Exercise G.** Router has two next-hops; Firewall A denied some flows. After updating the rule, one `curl` succeeds. Enough to close the incident?

*Hint:* No. Test new flows confirmed to hash across both A and B, verify TCP/TLS/HTTP, source groups, deny logs/counters, real load, and application regressions.

**Exercise H.** Two flows have the same 5-tuple from the client's viewpoint yet take different paths through R1. Is the router's hashing broken?

*Hint:* Not necessarily. Distinguish timing (FIB/branch changes), NAT/tunnels, VRFs/marks, post-translation headers, flowlet/adaptive balancing, and telemetry. Identical tuples **on the client** do not guarantee identical tuples at the router.

## 16. ECMP Incident Report Template

| Field | Simulated Example |
|---|---|
| Ticket / timestamp | INC-ECMP-007, 09:10 GMT+7, test date |
| Impact | Some TCP connections to `app.internal.test:443` time out |
| Confirmed source and dest | `10.10.20.25` → `10.50.0.20:443`, TCP/IPv4 |
| Control comparison | Source ports 55001/55003 fail, 55002/55004 succeed (measured) |
| DNS/proxy/NAT | DNS returns pinned IP; no proxy used; NAT verified along path |
| Router/ECMP FIB | R1 has next-hops `192.0.2.2` and `192.0.2.6` |
| Confirmed flow→branch | Failing flows via R2-A, working flows via R2-B |
| Packet capture | Client SYN retransmits; R1 egress A has SYN; server sees no failing SYN |
| Confirming logs | Firewall A deny matches 5-tuple/time; R2-B policy allows |
| Proven cause | Misconfigured deny policy on branch A per confirmed design |
| Unknowns | Impact outside port 443, cause of configuration drift |
| Action & verification | Rule approved & updated; tested both branches, TCP/TLS/HTTP, checked logs & regression |

### Completion Checklist

- [ ] Specific symptom, timestamps, scale, protocol, and failure type documented.
- [ ] Locked down **destination IP/IPv4–IPv6**, hostname, VPN/proxy, and DNS; verified whether connections are new.
- [ ] Collected complete **actual 5-tuples** for at least one working and one failing flow, pre-/post-NAT if applicable.
- [ ] Checked routes/FIB on the exact router, VRF, and timestamp, identifying ECMP members.
- [ ] Distinguished per-flow/per-packet/flowlet hashing and LAG/LB where relevant; avoided assuming 50/50 split.
- [ ] Treated traceroute as a clue, noting probe protocol/port and displayed-path limits.
- [ ] Confirmed **flow→next-hop via telemetry/counters/captures**, not guessed from source port.
- [ ] Correlated outbound/return captures, firewall/NAT state, interface errors, drops, and return routes.
- [ ] Checked PMTU/MSS when only large payloads fail; separated TCP faults from TLS/HTTP/backend.
- [ ] Included control tests under identical conditions, open hypotheses, and next checks.
- [ ] If approved changes were made, tested **flows mapped across every branch** and real workflows; checked impact on other sources.

**Core takeaway:** ECMP explains why **the same service can fail on only a subset of flows**: each flow gets a next-hop via a specific forwarding mechanism. To determine whether ECMP is directly involved, prove which branch each flow actually traverses, locate the **first point dropping or altering traffic**, and correlate TCP, TLS, and HTTP states. Separating path selection from the cause of failure on that path is the key to accurate diagnosis.
