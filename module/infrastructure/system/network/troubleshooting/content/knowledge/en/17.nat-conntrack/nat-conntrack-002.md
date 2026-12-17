# Distinguishing Client Ephemeral Port Exhaustion from SNAT Port Exhaustion

An application opens many short-lived HTTPS connections and starts reporting timeouts. On the client host, the operations team sees thousands of `TIME_WAIT` sockets. On the NAT firewall, the connection graph also climbs. Someone proposes widening the ephemeral port range on the client; another wants to add a public IP address to the NAT gateway. **These two changes address two different resources.** Without knowing where ports are running out, either change may fail to resolve the outage.

This lesson belongs to the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to build an evidence-backed diagnostic workflow: identify symptoms and blast radius, read TCP state on the client, inspect SNAT translation tables and conntrack, correlate packets before/after the network device, and verify DNS, IP, routing, TCP, TLS, and HTTP at the right boundary. Do not change configuration by guesswork.

All IPs, hostnames, counts, and outputs in this lesson are **illustrative examples**, not measurements from a real system. Only run tests and collect logs on hosts, devices, or systems you are authorized to access.

## 1. Two Kinds of Port Exhaustion, Two Different Allocation Points

An **ephemeral source port** is the port the initiating host's operating system normally picks automatically for TCP or UDP when the application does not bind a specific port. An **SNAT port** is the external source port chosen by the NAT device during Source NAT so multiple flows can share one or more egress IP addresses.

~~~mermaid
flowchart LR
    A["Client A<br/>10.20.1.10:51001"] -->|"Pre-NAT<br/>SYN: 10.20.1.10:51001 → 203.0.113.80:443"| N["SNAT gateway"]
    N -->|"Post-NAT<br/>SYN: 198.51.100.10:42001 → 203.0.113.80:443"| S["Server<br/>203.0.113.80:443"]
    S -. "SYN-ACK to 198.51.100.10:42001" .-> N
    N -. "Reverse-translated to 10.20.1.10:51001" .-> A
~~~

In the example, **51001** is the client's source port; **42001** is the external SNAT port. NAT may **preserve** port 51001 if available or translate it to another port, depending on algorithm and policy. Never assume every flow changes its port or every flow preserves its port.

| Criterion | Client Ephemeral Port Exhaustion | Gateway SNAT Port Exhaustion |
| --- | --- | --- |
| Who selects the port? | Client TCP/UDP stack or application bind | NAT gateway/firewall/egress proxy performing SNAT |
| Source address involved | Local source IP of the host/namespace | Post-SNAT egress IP or address in the NAT pool |
| Typical failure stage | Client cannot allocate a suitable local address/port pair before or during connection init | Client emitted the flow to the gateway, but the gateway cannot allocate an SNAT mapping |
| Application symptoms | May hit `EADDRNOTAVAIL`, `EADDRINUSE`, or local bind/connect errors; OS/API-dependent | Usually timeouts/retransmissions, sometimes RST/ICMP or gateway errors; device-dependent |
| Key evidence | Socket/bind errors, port range, local sockets, and actual source IP | SNAT allocation failure, NAT pool/port utilization, flows on both sides of NAT |
| Blast radius | One host, source IP, network namespace, or process | Multiple clients sharing NAT egress, a destination/pool, or a gateway |
| Potential mitigations | Reduce connection churn, pooling, manage `TIME_WAIT` and port range by design | Reduce churn, expand SNAT capacity/pool, distribute egress, or adjust allocation policy |

**The same application can hit both limits**, or neither. High TCP `TIME_WAIT`, SYN retransmissions, or HTTP timeouts **do not by themselves prove** port exhaustion.

## 2. A TCP Connection Is Identified by a Tuple, Not a Single Port

In principle, a TCP connection is identified by:

~~~text
(protocol, source IP, source port, destination IP, destination port)
~~~

Example:

~~~text
TCP 10.20.1.10:51001 -> 203.0.113.80:443
TCP 10.20.1.10:51001 -> 203.0.113.81:443
~~~

Because the two tuples have **different destinations**, they are not the same connection. Some TCP stacks can reuse the same local port for connections to different destinations per their rules. Therefore, never conclude that "a host with 28,000 ephemeral ports can open at most 28,000 total TCP connections across all destinations." The limit depends on source IP, destination tuple, bind/connect usage, socket state, reserved ports, and OS policy.

At the NAT gateway, each flow needs a translation allowing external replies to return to the right internal source. When multiple clients share **one SNAT IP** toward the same remote destination, the gateway may need **distinct external source ports** to avoid colliding external tuples.

~~~text
Client A 10.20.1.10:51001 -> 203.0.113.80:443
    SNAT to 198.51.100.10:42001 -> 203.0.113.80:443

Client B 10.20.1.11:51001 -> 203.0.113.80:443
    SNAT to 198.51.100.10:42002 -> 203.0.113.80:443
~~~

Some NAT implementations **can reuse the same external IP:port across different destinations** depending on mapping/filtering policies; other platforms require or reserve resources differently. Consequently, capacity cannot be calculated simply as "65,535 ports × number of public IPs" without knowing the device's algorithm, reserved ports, protocol, configuration, and per-destination/per-private-IP quotas.

### TCP, UDP, IPv4, and IPv6 Have Different Limits

- **TCP and UDP** have separate protocol port spaces and different timeouts/connection tracking.
- **QUIC/HTTP/3** typically uses UDP/443; you cannot infer UDP NAT status from TCP `TIME_WAIT` counts.
- With **end-to-end IPv6 without NAT**, clients still need ephemeral ports, but there is no corresponding IPv4 SNAT pressure at the gateway.
- A system may use **NAT64, NAT66, or a proxy**; in that case, map the actual port-allocation points instead of assuming all IPv6 goes direct.
- **NAT and a TCP proxy differ**: a proxy can terminate one TCP session and initiate a new TCP session, creating **a new ephemeral-port exhaustion point** on the proxy side in addition to any SNAT.

## 3. Ephemeral Port Range: Read the Actual Value, Do Not Memorize Defaults

On Linux, the automatic allocation range for many IPv4/IPv6 connections is configured via **net.ipv4.ip_local_port_range** in the applicable network namespace. Illustrative example:

~~~text
32768 60999
~~~

Inclusive of both endpoints, this range contains:

\[
60999 - 32768 + 1 = 28232\ \text{ports}.
\]

This is only the **number of port values in the configured range**, not a guarantee of concurrent TCP connections across all remote endpoints. Reserved ports, bound ports, tuple collisions, `TIME_WAIT`, and how the application allocates ports all affect how many connections can be opened.

### Checking on Linux

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
cat /proc/net/sockstat
ss -s
~~~

**Meaning:**

- `ip route get` indicates the expected **source address and route** for the destination in that lookup context. On multi-NIC hosts, VPNs, or policy routing setups, verify the exact source, mark, and network namespace if applicable.
- `ip_local_port_range` and `ip_local_reserved_ports` show the allocation range and excluded ports; these are read-only checks.
- `/proc/net/sockstat` and `ss -s` provide aggregate socket statistics from the perspective of the host being queried.
- These readings are **snapshots**; record timestamps and compare against the failure window. A single high value outside the incident window is insufficient.

If the system runs containers, commands inside a container may reflect an **isolated network namespace**; do not substitute the host's socket count for a workload pod's, or vice versa, without knowing which layer initiates the connection.

### Checking on Windows

~~~powershell
Get-Date -Format o
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
Get-NetTCPConnection | Group-Object State |
  Sort-Object Count -Descending |
  Select-Object Count, Name
Get-NetTCPConnection -State SynSent
~~~

Windows has a configurable dynamic TCP port range; a common range on some releases is 49152–65535, but you **must read the actual configuration** rather than assuming all Windows hosts match. For UDP applications, check the UDP dynamic port range separately. Listing all connections on a heavily loaded host can produce huge output and consume resources; prefer filtering by process, state, and destination rather than polling frequently.

A controlled destination-filtered check:

~~~powershell
Get-NetTCPConnection |
  Where-Object {
    $_.RemoteAddress -eq '203.0.113.80' -and $_.RemotePort -eq 443
  } |
  Group-Object State |
  Select-Object Name, Count
~~~

If the application routes through an HTTP proxy, the remote address seen by the OS may be the **proxy**, not the target website; analyze by the actual TCP endpoint.

## 4. `TIME_WAIT`, `SYN_SENT`, and Socket Errors: Read the State Accurately

TCP sockets have multiple states, and they do not carry the same meaning regarding resource exhaustion.

| State / Sign | What It Describes | Interpretation Limits |
| --- | --- | --- |
| **ESTABLISHED** | TCP connection is established | May be idle, pooled, or actively transferring data |
| **SYN_SENT** | Initiator sent SYN and is awaiting handshake progress | Route/firewall/server/SNAT may cause timeout; does not pinpoint where drops occur |
| **TIME_WAIT** | One side holds state after TCP close to handle duplicate/late segments | Can hold a tuple for a period; not inherently an error |
| **CLOSE_WAIT** | Peer closed its side; local app has not finished closing the socket | Sustained growth may suggest the app is leaking sockets |
| **EADDRNOTAVAIL** | Cannot use local address for the socket operation; sometimes due to no suitable port | Could also be a nonexistent source IP or bad bind; check context |
| **EADDRINUSE** | Local bind/tuple conflict per OS rules | Does not by itself prove the entire ephemeral range is full |
| **EMFILE/ENFILE** | Process or system ran out of file descriptors | FD resource limit, distinct from port exhaustion |
| **ETIMEDOUT** | Connection/operation timed out waiting for completion | Does not by itself point to SNAT, routing, or the server |

Linux examples:

~~~bash
ss -s
ss -tan state syn-sent
ss -tan state time-wait
ss -tan state established '( dst 203.0.113.80 and dport = :443 )'
~~~

Note: state-listing commands can produce massive output. On production hosts, **bound output size and frequency** or use supported summary metrics; avoid dumping millions of socket lines unnecessarily.

**High `TIME_WAIT` does not mean ephemeral ports are exhausted.** It is one factor that can reduce tuple reuse in certain scenarios, particularly many short connections to the same destination. However, TCP stacks have reuse rules, multiple source IPs, and distinct remote tuples; you need to observe **local port or socket allocation errors**, port ranges, and actual SYN behavior.

**High `SYN_SENT` does not necessarily mean client port exhaustion.** If the client emitted a SYN, a local port was already allocated for that attempt. Check the bidirectional path, NAT mapping, and response; do not blame client ports solely from `SYN_SENT` counts.

## 5. SNAT Mappings and the Conntrack Table Are Related but Not Identical

**Conntrack** tracks flow state to support stateful firewalling, NAT, and related features. An **SNAT mapping** records the rewritten source IP/port for a flow. A flow can be tracked **without being SNATed**; conversely, SNAT across different platforms may manage resources and quotas outside the traditional Linux conntrack model.

Distinct scenarios:

1. **Conntrack table near/at limit:** no room to track new connections; can drop many types of traffic, including flows that do not require SNAT.
2. **SNAT port allocation failure:** flow-tracking capacity may remain, yet no suitable external tuple/port is left for the requested mapping.
3. **Firewall policy drop:** a packet is blocked by ACL, state, or security policy, unrelated to port availability.
4. **NAT mapping exists but reply never returns:** asymmetric routing, missing state on an HA node, upstream outage, or return-path fault.
5. **Application connection limit:** the server, proxy, or SDK hit its connection or file descriptor limit; not NAT port exhaustion.

**Do not treat a high `nf_conntrack_count` as proof of SNAT port exhaustion.** You need drop reasons or allocation-failure logs/counters, mapping counts scoped to the NAT pool/destination, and packet captures.

### On a Linux NAT Gateway

Read-only commands requiring appropriate tools and privileges:

~~~bash
date -Is
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
conntrack -S
~~~

If authorized to read conntrack entries for a target flow:

~~~bash
sudo conntrack -L -p tcp \
  --orig-src 10.20.1.10 \
  --orig-dst 203.0.113.80
~~~

Not every `conntrack` version or NAT type formats output identically; verify your deployment's syntax. Running `conntrack -L` on a large gateway can be expensive and expose client addresses/ports; use filters and short windows, and never dump the whole table without authorization.

An **illustrative** entry:

~~~text
tcp ... ESTABLISHED
  src=10.20.1.10 dst=203.0.113.80 sport=51001 dport=443
  src=203.0.113.80 dst=198.51.100.10 sport=443 dport=42001
  ...
~~~

The first tuple shows the original pre-NAT direction; the reply tuple helps deduce the external SNAT IP/port. Exact flags, timeouts, and formatting depend on kernel version, flow offload, netfilter hooks, and NAT implementation. Never extrapolate all gateway mappings from a single sample line.

### When NAT Uses nftables/iptables or a Vendor Appliance

Read NAT rules **when authorized**, for example:

~~~bash
sudo nft list ruleset
sudo iptables -t nat -S
~~~

Both commands are read-only, but output can be very long and expose sensitive topology and policies; both tools are not necessarily active together. Pick the system's actual tool and extract only the parts relevant to egress IPs/NAT pools; **do not edit rules** during an investigation check.

On firewall appliances or cloud NAT gateways, consult official documentation/metrics for fields corresponding to **active translations**, **failed allocations**, **port utilization**, **dropped sessions**, **per-destination capacity**, and **configured egress IPs**. Metric names, units, and limits vary by vendor; do not apply one product's hard thresholds to every device.

## 6. Which Measurements Distinguish the Two Cases?

Suppose client A sends HTTPS to server D through gateway N.

~~~mermaid
flowchart TD
    A["App reports connect failure / timeout"] --> B{"Explicit local socket error?"}
    B -->|"EADDRNOTAVAIL / bind error"| C["Check local IP, ephemeral range, socket tuples, TIME_WAIT"]
    B -->|"Timeout / SYN retries"| D["Capture SYN at client and pre-NAT"]
    C --> E{"Did client emit SYN for failing attempt?"}
    E -->|No| F["Prioritize local bind/port/resource hypothesis"]
    E -->|Yes| D
    D --> G{"Does SYN appear post-SNAT?"}
    G -->|No| H["Check SNAT allocation, conntrack, ACL, route, capture loss"]
    G -->|Yes| I["Check server, return SYN-ACK, firewall, TCP"]
    H --> J["Correlate logs/counters by timestamp and mapping"]
    F --> J
    I --> J
    J --> K["Conclude mechanism only with sufficient evidence"]
~~~

**The single most important question:** when the application fails, is a **corresponding SYN emitted by the client**? If `connect()` fails immediately because no local port can be allocated, normally **no SYN leaves for the rejected attempt**. If the client emitted SYN and the NAT gateway failed to create a mapping, **SYN may appear pre-NAT but be absent post-NAT**. However, the device might also drop due to a firewall ACL, route, MTU, or capture miss—so you need **allocation failure counters/logs** to separate causes.

| Evidence | Preferred Hypothesis | Must Rule Out |
| --- | --- | --- |
| Client logs `EADDRNOTAVAIL` on connect; no corresponding SYN | Likely local source address/port allocation failure | Wrong source IP, explicit bind, interface down, capture miss |
| Ephemeral source port range heavily occupied toward one endpoint; local errors rising | Supports client port/tuple pressure | Connection leaks, FD limit, address binding policy |
| Client emits SYN; pre-NAT sees SYN; post-NAT lacks SYN; SNAT allocation failures rising | Supports SNAT port or mapping-policy exhaustion | ACL drop, capture fidelity, routing, platform quota |
| Both pre/post NAT see SYN; server sends no SYN-ACK | Insufficient to claim SNAT exhaustion | Server listener/firewall or loss on the path |
| Server emitted SYN-ACK; client never receives it | Prioritize return path, NAT state/filtering, or capture | Asymmetric routing, HA state, capture drop |
| `nf_conntrack_count` near `nf_conntrack_max` and table-full logs | Conntrack table saturation is a candidate | Separate SNAT port shortage; non-NAT flows also affected |
| Multiple clients behind one public IP fail only to the same destination | Possible per-destination SNAT port pressure | Destination capacity, CDN IP, rate limiting, LB |

**Do not deduce cause solely from "Cannot assign requested address."** It commonly occurs when no suitable local ephemeral port is free, but it can also happen if the app tries to bind a nonexistent IP or the network namespace lacks that source address. Read the command/socket code and route/source IP.

## 7. Capturing Pre- and Post-SNAT Evidence with Packet Capture

Place observation points in the topology:

~~~text
Client A     Gateway N (inside)    Gateway N (outside)     Server D
  [C1]  -->       [C2]         -->          [C3]       -->    [C4]

C1: actual packet leaving client
C2: packet arriving at NAT device before translation
C3: packet leaving NAT device after translation
C4: packet arriving at server (if you administer it)
~~~

### Bounded `tcpdump` Examples

On client A:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 -c 200 \
  'tcp and host 203.0.113.80 and port 443'
~~~

On the NAT gateway's inside interface (e.g., `lan0`):

~~~bash
sudo tcpdump -i lan0 -nn -tttt -s 0 -c 200 \
  'tcp and src host 10.20.1.10 and dst host 203.0.113.80 and dst port 443'
~~~

On the gateway's outside interface (e.g., `wan0`):

~~~bash
sudo tcpdump -i wan0 -nn -tttt -s 0 -c 200 \
  'tcp and src host 198.51.100.10 and dst host 203.0.113.80 and dst port 443'
~~~

The names `eth0`, `lan0`, and `wan0` are illustrative. The filter outside NAT uses the **translated IP**, not private IP `10.20.1.10`. If the device has multiple WANs, policy routing, offload, or captures outside netfilter hooks, capture locations may differ; document the exact interface, hook, or TAP/SPAN point and observation method.

**Important:** missing SYN at C3 does not prove the gateway dropped it—NAT may have chosen another IP, traffic may have taken another interface, the filter may be wrong, capture buffers may have dropped packets, routes may have changed, or hardware offload may bypass capture. Correlate **timestamps, TCP flags, IP/port tuples, NAT mappings/logs, and packet counters** before concluding.

### Matching a Single Connect Attempt Properly

| Point | Illustrative Observed Packet | Meaning |
| --- | --- | --- |
| C1 client | `10.20.1.10:51001 → 203.0.113.80:443`, SYN | Client allocated port and sent SYN |
| C2 inside | `10.20.1.10:51001 → 203.0.113.80:443`, SYN | SYN reached the gateway |
| C3 outside | `198.51.100.10:42001 → 203.0.113.80:443`, SYN | SNAT mapping created and sent out |
| C3 outside | `203.0.113.80:443 → 198.51.100.10:42001`, SYN-ACK | Reply arrived at NAT WAN |
| C2 inside | `203.0.113.80:443 → 10.20.1.10:51001`, SYN-ACK | Gateway reverse-translated and sent to LAN |
| C1 client | Corresponding SYN-ACK | Client can complete handshake |

With devices that originate a new connection (L7 proxies), the two sides can have independent TCP sequences/ports; you cannot use the table above as a one-to-one NAT translation. In that case, use proxy/request IDs and both separate TCP sessions.

### Investigating When Packets Never Reach NAT

If C1 sees SYN but C2 does not, check VLAN, switch, local gateway, ARP/ND, tunnels, routes, and capture setup; there is no basis yet to claim "SNAT is out of ports." If C2 sees SYN and C3 does not while NAT logs report an ACL drop, that is a **policy drop**, not port exhaustion.

## 8. Distinguishing SNAT Exhaustion from a Full Conntrack Table

On Linux conntrack, table state can be checked via:

~~~bash
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
conntrack -S
~~~

If count hits max, logs show **table full** events, and new flows fail to be tracked, the candidate mechanism is **conntrack entry exhaustion**. It can break non-SNAT traffic as well. Conversely, a gateway may have plenty of conntrack table space left yet **no suitable external source tuple** in its SNAT port pool for a given destination.

| Scenario | Conntrack Occupancy | SNAT Port Pool | Confirmatory Signs |
| --- | --- | --- | --- |
| Conntrack full | Near/at max | Ports may still be free | Table-full/drop counters and logs |
| SNAT pool exhausted | May not be high | Allocation limit reached for that scope | SNAT allocation failures, per-destination/egress-IP metrics |
| ACL block | May be normal | Sufficient | Firewall policy drop logs |
| Server down | May be normal | Translations still created | Post-NAT SYN exits with no reply |
| Client ephemeral exhausted | Gateway sees no SYN for failed attempts | Not necessarily exhausted | Local socket error, client port pressure |

Some NAT gateways use **port block allocation** per client IP, instance, or destination; **reserved/allocated** ports differ from ports **currently carrying active flows**. Know whether a metric measures allocated blocks, open mappings, attempts, or failures to interpret it accurately. Never compare two graphs with different units and conclude "20% left is plenty."

## 9. Capacity Model: Why Connection Churn Creates Pressure

Suppose an application opens many short-lived connections to the same endpoint through a gateway sharing an SNAT IP. Each connection needs a valid translation until NAT removes the entry per state/timeout. High creation rates combined with long entry retention can drive up concurrent mappings sharply.

Approximate with the simple relationship:

\[
N \approx \lambda \times T
\]

Where **N** is the average concurrent mappings, **λ** is the new-mapping creation rate (mappings/second), and **T** is the average lifetime (seconds). This is only an **operational estimate**, not an exact quota formula for every NAT.

For example, 400 new mappings per second retained for an average of 90 seconds require roughly:

\[
400 \times 90 = 36\,000\ \text{concurrent mappings}.
\]

If all target a single external destination through one SNAT IP and the device enforces a lower limit for that scope, allocation failures can appear. If spread across multiple destinations and the device allows conditional port reuse, the outcome differs. If per-client quotas or reserved port blocks apply, the outcome also differs.

### Factors That Drive λ or T Higher

- Application **does not reuse HTTP keep-alive**, opening TCP/TLS per request.
- Retry storms when the backend slows down, retries without backoff, or overly short deadlines.
- Proxies/sidecars opening separate upstream connections per request.
- Clients timing out when a server is unreachable while NAT holds waiting state for a long time.
- Idle timeouts or TCP state timeouts mismatched to the traffic pattern.
- Many pods/nodes routed through a **single public SNAT IP** to one service.
- Batch jobs, health checkers, or crawlers firing simultaneously.

**Preferred mitigations usually target reducing connection churn** via connection pooling/keep-alive, HTTP/2 or long-lived gRPC connections where appropriate, retry backoff, and concurrency limits. However, verify whether the service requires connection isolation; HTTP/2 pooling is not an automatic fix for every architecture.

## 10. Confounding Scenarios That Resemble Port Exhaustion

### 10.1 File Descriptor Exhaustion

If the application or OS hits its FD limit, creating a new socket can fail with `EMFILE`/`ENFILE` before source port selection even occurs. On Linux, inspect with appropriate permissions:

~~~bash
ulimit -n
cat /proc/net/sockstat
ss -s
~~~

Do not raise `ulimit` or system limits blindly. Distinguish FD leaks, unclosed sockets, service limit settings, and actual connection volume.

### 10.2 Local Bind to Wrong Address

An application binding to a source IP that **does not exist** on the interface/namespace can receive `EADDRNOTAVAIL` even when the ephemeral range is wide open. Check `ip address`, route lookups, bind source settings, and VPN failover.

### 10.3 Server or Firewall Connection Rate Limiting

The client sends SYN and post-NAT shows SYN; the server or an upstream firewall drops by rate/policy. TCP SYN retries cause timeouts resembling SNAT exhaustion, yet NAT allocation has not failed.

### 10.4 DNS/CDN Changing Destinations

DNS A/AAAA records can rotate requests across multiple IPs over time. Per-destination NAT capacity and port-reuse eligibility can differ, so record the **actual IP** each connection uses, not just the FQDN.

### 10.5 TCP `TIME_WAIT` vs. Conntrack Timeout

`TIME_WAIT` on the client and state timeouts on the NAT gateway **are not the same counter**. A NAT device can retain mappings for a different duration than the host and apply its own reuse policy. Do not equate the client's `TIME_WAIT` count with the number of occupied SNAT ports.

### 10.6 Proxies and Double NAT

In Kubernetes, traffic may traverse **pod ephemeral port → node SNAT/masquerade → central egress gateway SNAT**. An HTTP forward proxy can also open a **new TCP connection** upstream. Failures at node SNAT, central gateway, or outbound proxy can all surface as timeouts in the pod; identify each translation point before tuning client ports.

## 11. Reproducible Diagnostic Workflow

1. **Confirm the symptom:** is the failing operation connect, DNS lookup, TLS handshake, or HTTP response? Record the original error code, timestamp, frequency, and rate.
2. **Identify the flow:** source IP/port, destination IP/port, TCP/UDP protocol, DNS result, interface, gateway, namespace/VPN, and proxy if present.
3. **Scope the impact:** one host/process or many hosts sharing a NAT IP; one destination or many; does it align with batch workloads?
4. **Collect local socket evidence:** ephemeral range, reserved ports, `ss`/`netstat` states and connection counts per destination, process logs (`EADDRNOTAVAIL`/`EMFILE`/`ETIMEDOUT`).
5. **Confirm SYN emission:** capture at client and pre-NAT for the failing attempt; cross-check socket errors to isolate local allocation.
6. **Inspect SNAT:** mapping tuples, NAT pool/public IP, allocation counters, per-destination limits, pre/post-NAT captures, and timestamps.
7. **Separate conntrack from policy:** count/max, table-full logs, ACL/NAT rule hits, routes, and HA state; never conflate separate counters.
8. **Check the return path:** after seeing post-NAT SYN, does SYN-ACK arrive on WAN and return translated to the client?
9. **Verify TCP/TLS/HTTP:** does an actual connection to the hostname and service work rather than just ping; correlate via request IDs when needed.
10. **Propose the lowest-risk mitigation**, obtain approval, and define rollback and re-measurement criteria. Never flush conntrack, change sysctl, delete sessions, or restart gateways to "test" before capturing evidence.

### Quick Decision Matrix

| Finding | Priority Hypothesis | Next Measurement |
| --- | --- | --- |
| Single process reports `EADDRNOTAVAIL`, no SYN | Local bind / source IP / ephemeral port | `ip route get`, local range, process socket metrics |
| Multiple pods on one node fail while central NAT is normal | Pod/node ephemeral or node SNAT | Measure inside namespace/pod and node egress |
| Multiple clients sharing a NAT IP fail to one destination, local SYN present | SNAT per-destination port pressure | NAT allocation failure metrics and pre/post-NAT captures |
| NAT logs table-full, multiple flow types fail | Conntrack saturation | Conntrack count/max, drops, memory/policy |
| NAT SNATed SYN and sent it out | No port-exhaustion proof for that flow | Server SYN-ACK, return path, firewall |
| HTTP 429/503 after TCP/TLS succeeds | Server/app throttling or backend error | HTTP response headers, app logs, limits |

## 12. Scenario A — One Client Exhausts Local Ephemeral Ports

**Hypothetical context:** a Linux worker repeatedly calls **203.0.113.80:443**, opening a new TCP connection per request. After a few minutes, logs show:

~~~text
connect(): Cannot assign requested address (EADDRNOTAVAIL)
Destination: 203.0.113.80:443
Source IP selected: 10.20.1.10
~~~

Additional observations:

~~~text
ip_local_port_range: 32768 60999
Many local tuples to the same destination
TIME_WAIT/ESTABLISHED sockets climbing during the error window
No new SYNs corresponding to rejected connects
SNAT gateway reports zero allocation failures
~~~

**Assessment:** evidence supports local source-port/tuple pressure. However, rule out wrong source IP binding, socket/FD limits, and policy-imposed port limits. If the issue is isolated to this process while other clients sharing the SNAT gateway are unaffected, the client-side hypothesis strengthens further.

**Post-confirmation action:** reduce connection creation rate, enable keep-alive/pooling, add backoff, tune concurrency, and consider ephemeral range adjustments per system standards. Do not expand the range arbitrarily, as it can collide with reserved/service ports and policies; do not shorten `TIME_WAIT` or enable risky reuse options without evaluating TCP semantics.

## 13. Scenario B — Multiple Clients Sharing an Egress IP Hit SNAT Exhaustion

**Hypothetical context:** 100 pods share public SNAT IP **198.51.100.10** to call payment API **203.0.113.80:443**. Each pod has moderate socket counts and no `EADDRNOTAVAIL`, yet all experience TCP SYN retransmissions right when a batch job launches.

~~~text
At pods: SYNs are emitted with distinct local ports
At gateway inside: corresponding SYNs observed
At gateway outside: some SYNs missing after translation
NAT logs: allocation failures for the egress IP / destination rising
Conntrack entry count: nowhere near global limit
~~~

**Direct cause supported by hypothetical evidence:** the gateway cannot allocate an SNAT mapping/port for some flows, even though clients still have ephemeral ports. **Root causes to examine:** high connection churn, too many pods sharing one NAT IP, per-destination quotas, or port-block allocation changes.

**Controlled mitigation:** reduce connection churn/add pooling, backoff, and concurrency limits, distribute egress IPs, or expand SNAT capacity if provider and architecture allow; monitor allocation failures and success rates. **Increasing `ip_local_port_range` inside pods does not increase SNAT ports on the gateway.**

## 14. Scenario C — Conntrack Table Full While SNAT Ports Remain

**Hypothetical context:** a Linux gateway tracks many TCP and UDP flows; during a traffic spike, kernel logs record **nf_conntrack table full** and entry count hits the limit. Simultaneously, internal flows **not traversing SNAT** also fail.

**Interpretation:** this evidences **conntrack table saturation**, distinct from per-destination SNAT port exhaustion. Adding public SNAT IPs is unlikely to help if conntrack max or memory is the bottleneck.

**Measurements:** check `nf_conntrack_count`/`max`, `conntrack -S`, flow/timeout breakdown, affected non-NAT services, and memory. Only adjust quotas, timeouts, or flow leaks once approved; collect logs/counters beforehand so evidence is preserved.

## 15. Scenario D — Client Has High `TIME_WAIT` but Real Fault Is Firewall ACL

**Hypothetical context:** a client shows 8,000 TCP `TIME_WAIT` sockets and pings to the gateway succeed. HTTPS connect times out to a new backend. The NAT gateway still has port capacity, inside sees SYN, but firewall logs record **deny TCP/443** per security policy.

**Conclusion:** high `TIME_WAIT` is a noticeable observation but **does not prove causation**. SYN received a port and reached the firewall; the policy drop is the direct cause per logs and flow trace.

**Action:** review rule/policy changes, verify source/destination/service matches, and obtain least-privilege ACL approval. Do not alter the ephemeral range or expand the SNAT pool when evidence points to an ACL.

## 16. Scenario E — Double NAT at Node and Gateway

**Hypothetical context:** pod **10.244.2.7** calls an API; the Kubernetes node masquerades it to **10.20.2.10**, and then the egress gateway SNATs it to **198.51.100.10**. The pod reports timeouts.

~~~text
Pod:           10.244.2.7:53001 -> 203.0.113.80:443
Node egress:   10.20.2.10:51020 -> 203.0.113.80:443
Central SNAT:  198.51.100.10:42020 -> 203.0.113.80:443
~~~

**Check:** determine where conntrack/NAT state is created at the node and central gateway using captures/logs at each boundary. If the node fails to create a mapping, the central gateway never sees SYN; adding SNAT IPs on the central gateway will not fix mapping exhaustion at the node. If the node translates successfully but the central gateway fails allocation, tuning pod ephemeral ranges will not solve the bottleneck.

**Note:** NAT in Kubernetes depends on the CNI, eBPF, iptables/nftables, host routing, and architecture; do not assume every cluster has two NAT layers like the example.

## 17. Scenario F — Backend Receives SYN but Replies Never Return

**Hypothetical context:** the client observes SYN retries and concludes NAT is out of ports. Captures show:

~~~text
Client: sends SYN 10.20.1.10:51001
Gateway outside: sends SNATed SYN from 198.51.100.10:42001
Server: receives SYN, emits SYN-ACK
Gateway outside: does not see SYN-ACK return
NAT allocation failure counter: flat
~~~

**Assessment:** a NAT mapping was created for this flow; there is no evidence of SNAT port exhaustion. Prioritize checking the return route, upstream firewalls, return path, ECMP, DDoS filters, or captures on another path. If SYN-ACK reaches outside but not inside, inspect NAT state, session policies, and HA failover.

## 18. Pitfalls When Using Ratios and Thresholds

| Misleading Statement | More Accurate Phrasing |
| --- | --- |
| "There are 30,000 TIME_WAIT sockets, so the client used up 30,000 ports." | "There are N TIME_WAIT sockets on the measured source/destination set; local port allocation failure is not yet verified." |
| "NAT is 20% free so it cannot be out of ports." | "The aggregate metric shows 20% free; check per-destination, public IP, and allocated port-block quotas." |
| "High conntrack count means SNAT is out of ports." | "Conntrack occupancy is high; check table-full and SNAT allocation counters separately." |
| "SYN timeout means client ports are exhausted." | "The client sent SYN; check where SYN/SYN-ACK traveled and was dropped." |
| "TCP 443 is failing, so UDP 443 must also be exhausted." | "TCP and UDP have separate states, timeouts, and pools per implementation; measure separately." |
| "Adding one public IP always doubles capacity." | "Impact depends on distribution algorithm, quotas, destination scope, and pool config." |
| "Changing timeouts is enough." | "Understand state timeouts, connection churn, retries, and long-session impacts before editing." |
| "Ping works after fixing NAT, so sign off." | "Verify TCP/TLS/HTTP connection success rates and SNAT allocation failures from the affected sources." |

**Note on HTTP/gRPC:** a single HTTP/2 connection can multiplex many requests, and gRPC typically keeps channels open long-term. Connection reuse lowers source-port and NAT mapping churn, but a single TCP/TLS connection can become a throughput or stream-limit bottleneck. Size pools and concurrency to application SLOs rather than blindly collapsing everything onto one connection.

## 19. Safe Interventions and Acceptance Criteria

| Action | When to Consider? | Risks / What to Verify |
| --- | --- | --- |
| HTTP keep-alive / connection pooling | High connection churn, many short connections | Idle timeouts, backend stream limits, stale connections |
| Retry backoff + jitter + concurrency limit | Retry storms driving mapping rate | Application deadlines, user-facing latency, fairness |
| Expand local ephemeral range | Verified host source-port pressure | Reserved ports, app bind behavior, OS policy, rollback |
| Add source IPs or adjust source address policy | Verified client per-source tuple limit | Routing, firewall policy, DNS/service identity |
| Expand SNAT IP pool / capacity | Proven gateway allocation failures | Public IP cost, quotas, NAT rules/routes, target allowlists |
| Shard egress by workload/destination | Single egress IP or destination bottlenecked | Observability, NAT consistency, deterministic routing |
| Tune conntrack max/timeout | Verified table saturation | RAM, CPU, state loss, session semantics |
| Roll back recent change | Matching change diff and evidence | Approval, downstream system impact, re-measurement plan |

**Never run operations like flushing conntrack, clearing NAT translations, changing sysctl, altering firewall rules, or restarting gateways** just to see if errors go away. They alter live state, break sessions, and destroy evidence. In severe incidents needing emergency mitigation, capture minimal snapshots/logs/counters, record change ID, approver, and rollback procedure.

### Before–After Metrics

1. Client connect success/timeout rates and `EADDRNOTAVAIL`/`EMFILE` errors.
2. Local socket counts by state and destination over the same time window.
3. NAT allocation failures, active mappings, and port-pool usage per public IP/destination.
4. Conntrack occupancy, table-full logs, and per-protocol drops if available.
5. Pre/post-NAT SYN and SYN-ACK match rates in an authorized sample.
6. DNS resolution, TCP connect, TLS handshake, HTTP/gRPC status, and latency for real workloads.
7. Load/concurrency levels and results from both affected and control source groups.

Measure under **comparable conditions** (same source, destination, time-of-day/load, and egress path). If errors vanish only because traffic dropped, that does not prove the configuration change fixed the issue.

## 20. Port Exhaustion Investigation Report Template

~~~text
Incident ID, timestamp, and timezone:
User symptom, verbatim app error, failure rate:
Client host/process/pod/namespace, source IP, OS/kernel:
Local ephemeral range, reserved ports, socket counters:
Local error EADDRNOTAVAIL/EADDRINUSE/EMFILE/ETIMEDOUT (if any):
FQDN, DNS A/AAAA, remote IP:port, and TCP/UDP protocol:
Route/next hop, NAT topology (how many layers), proxy:
Pre-NAT tuple at client/inside, observed SYN:
Post-SNAT tuple, egress public IP, port mapping:
SNAT rule/pool, quota scope, allocated ports/blocks:
SNAT allocation-failure logs/counters, timestamp:
Conntrack count/max, table-full logs, and non-NAT flows:
Captures at client, pre-NAT, post-NAT, server/return path:
Capture fidelity, drops, NAT/flow logs, and clock offset:
Connection churn trends, retry rate, TIME_WAIT, timeouts:
Failing/healthy groups, control sources and destinations:
Hypotheses for local port, SNAT port, conntrack, ACL, server:
Falsification tests for each hypothesis:
Verified direct cause and evidence:
Root cause / related change if any:
Approved mitigation, rollback, owner:
Post-fix TCP/TLS/HTTP/gRPC success and NAT metrics:
Preventive actions and exit criteria:
~~~

## 21. Practice Exercises with Suggested Answers

### Exercise 1 — Two Ports at Two Boundaries

Client sends `10.20.1.10:51001 → 203.0.113.80:443`; gateway translates to `198.51.100.10:42001 → 203.0.113.80:443`. Which port did the client pick, and which did SNAT pick?

**Hint:** the client chose 51001; the SNAT gateway allocated or maintained a mapping with external port 42001. Correlate the full tuple rather than comparing port numbers alone.

### Exercise 2 — Are 28,232 Ports Equal to 28,232 TCP Connections?

Linux `ip_local_port_range` is 32768–60999. How many port values is that, and can you infer the maximum total TCP connections from that number?

**Hint:** 60999 − 32768 + 1 = **28,232** port values. You cannot infer absolute max connections because source IP, remote tuples, port reuse, bind behavior, and reserved ports all matter.

### Exercise 3 — `EADDRNOTAVAIL`

An app logs `EADDRNOTAVAIL`, no matching SYN exists, and `TIME_WAIT` is high. Is that enough to prove client port exhaustion?

**Hint:** not completely. It is a strong candidate for local allocation failure, but you must verify that the source IP exists, check explicit binds, port range, and FD limits, matched to the exact source/destination/time.

### Exercise 4 — Per-Destination SNAT Exhaustion

Ten pods emit SYNs, the gateway inside receives them, outside misses some; allocation failures climb only toward one destination while conntrack is not full. Will changing `ip_local_port_range` inside the pods fix it?

**Hint:** it does not address the external SNAT mapping limit. Prioritize reducing churn and assessing per-destination SNAT capacity/pool/quotas; cross-check logs, routes, and captures.

### Exercise 5 — Conntrack Full or SNAT Ports?

The gateway reports `nf_conntrack table full`, and internal non-SNAT flows also fail. Which mechanism does this evidence?

**Hint:** conntrack table saturation. Inspect count/max, drops, and memory/timeouts; do not automatically call it SNAT source-port exhaustion.

### Exercise 6 — Is `TIME_WAIT` Enough Evidence?

A client has many `TIME_WAIT` sockets, yet gateway logs record a newly deployed firewall deny matching TCP 443. What is the most plausible direct mechanism?

**Hint:** the policy deny with logs matching tuple/timestamp is strong evidence; `TIME_WAIT` is merely a correlated observation, not the confirmed cause.

### Exercise 7 — Two NAT Layers

Pod → node SNAT → central SNAT. The node fails to create mappings, and the central gateway sees no SYN. Which device needs attention first?

**Hint:** inspect node SNAT/conntrack and resources at the earlier layer, since the central gateway has not received the flow. Adding public IPs on the central gateway alone will not fix it.

### Exercise 8 — SNAT Succeeded, Reply Lost

Outside NAT emitted SYN with a public IP:port; the server emitted SYN-ACK, but the gateway never received it. Can you claim SNAT port exhaustion for this flow?

**Hint:** no. The flow got a mapping and SYN left; check the return path, upstream firewalls, routes, captures, and whether SYN-ACK reached the gateway.

### Exercise 9 — Connection Churn

A workload creates 400 new mappings/sec, and NAT retains them for 90 seconds on average. Estimate average concurrent mappings and state a limitation of the calculation.

**Hint:** 400 × 90 ≈ **36,000 mappings**. This is an estimate, not the gateway's usable port quota; you also need per-destination distribution, timeouts, and port-reuse behavior.

### Exercise 10 — Aggregate Stats Masking Failures

The NAT dashboard reports 20% free capacity in the overall port pool, yet a service times out with rising allocation failures to one destination. Is there a contradiction?

**Hint:** no. Scope-based quotas per public IP/destination, reserved port blocks, or allocation quotas can run out even while the overall percentage looks available. Check metrics with the exact units and scope.

### Exercise 11 — HTTP/2 and gRPC

An application opens a new TCP connection for every gRPC RPC even though the library supports HTTP/2 multiplexing. How can this affect NAT?

**Hint:** it increases mapping creation rate, `TIME_WAIT`, and TLS handshakes; connection/channel pooling and retry backoff can reduce churn if compatible with API/stream limits. Never alter every pool without measuring SLOs.

### Exercise 12 — Stating Cause Proportionally to Evidence

You only have TCP timeouts on the client and high `TIME_WAIT`. A colleague writes "NAT ran out of ports." Rewrite the report and list three additional measurements.

**Hint:** write "Client TCP connect timeouts and elevated `TIME_WAIT` observed; source of port exhaustion undetermined." Collect local socket errors/ephemeral range, SYN captures at client and pre/post-NAT, and NAT allocation counters/conntrack status with matching timestamps; add a control test from another client sharing the same egress.

## Key Takeaways

**Ephemeral port exhaustion is a local source-port/tuple allocation problem at the client; SNAT port exhaustion is an external mapping allocation problem at the gateway.** Both can break connections, yet they differ in bottleneck, blast radius, and remediation. Never jump to conclusions from `TIME_WAIT`, SYN retries, or `conntrack_count` alone. Verify **source IP/namespace, port range, socket errors, SYN at the client, pre/post-NAT tuples, allocation counters, the conntrack table, and the returning SYN-ACK path**. Conclude a mechanism and root cause only when multi-point evidence aligns, then re-verify TCP, TLS, and HTTP/gRPC under equivalent conditions. Changes to NAT, sysctl, and firewalls all require approval, rollback plans, and preservation of evidence.
