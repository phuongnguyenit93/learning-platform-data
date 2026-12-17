# Correlating Dynamic Route Changes, Neighbor States, and Route Flapping

An API works normally most of the time, yet every few dozen seconds it times out. Running `ping` at the right moment succeeds, and the current routing table also shows a valid route. However, router logs reveal that the path to the service network has been switching back and forth between two next hops. To analyze this accurately, you must correlate **the timing of route changes, routing protocol neighbor states, Layer 2 next-hop resolution, and packets from the application session**. A single routing table snapshot rarely catches an outage lasting a few hundred milliseconds.

This lesson belongs to the **Routing** chapter of `NETWORK_TROUBLESHOOTING`. Its focus is building a chain of evidence to isolate DNS, IP, routing, TCP, TLS, and HTTP faults without rushing to alter metrics, disable protocols, tweak timers, or flush neighbor caches based on guesswork.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish valid route changes during network convergence from **route flapping** (a route repeatedly appearing, disappearing, or switching next hops).
- Separate **routing protocol neighbors** (BGP, OSPF, IS-IS/BFD) from **link-layer IP neighbors** (ARP/IPv4, Neighbor Discovery/IPv6).
- Correlate a routing daemon's table (control plane/RIB) with the routes selected and installed into kernel/hardware for forwarding (data plane/FIB).
- Gather event timelines using `ip monitor`, `ip route`, `ip neigh`, protocol logs, and packet captures with consistent timestamps.
- Form root-cause hypotheses involving links, BFD, adjacencies, route policies, next-hop resolution, ECMP, or return paths, and propose distinguishing tests.
- Write an incident report separating observed facts, justified inferences, and points that cannot yet be concluded.

## 2. Three Types of State That Must Be Checked Separately

A packet to `10.60.20.15:443` needs more than a route line in a table. The router must **learn the route, select and install it, and actually deliver frames to the next hop**.

~~~mermaid
flowchart LR
    RP["Routing peers<br/>BGP / OSPF / IS-IS"] --> CP["Control plane<br/>Received routes, policy, RIB"]
    CP --> FIB["FIB / kernel route<br/>prefix → next hop, interface"]
    FIB --> NH["ARP / IPv6 ND<br/>next hop → MAC on link"]
    NH --> DP["NIC / switch / next router<br/>actual packet forwarding"]
    DP --> APP["TCP → TLS → HTTP<br/>target service"]
~~~

| Observation Layer | Target | Example State | Meaning and Limits |
| --- | --- | --- | --- |
| **Routing neighbor** | BGP session, OSPF/IS-IS adjacency, BFD (if configured) | BGP `Established`; OSPF `Full`; BFD `Up` | Control protocol has a peer relationship; **does not prove** all prefixes are accepted, installed in FIB, or packets pass |
| **Routing information** | Prefix, next hop, metric, filtering/preference policies in RIB | Route `10.60.20.0/24` via R-B selected | Shows control-plane decision; may differ from kernel FIB due to policy, unresolved next hop, or install failure |
| **Forwarding route** | `ip rule`, kernel/VRF routing table, FIB/ASIC | `10.60.20.0/24 via 10.0.12.2 dev ens3` | Shows expected forwarding decision on measured device; **does not guarantee** links, downstream hops, or return paths work |
| **Link neighbor** | ARP (IPv4) or Neighbor Discovery (IPv6) for next-hop IP | `10.0.12.2 lladdr ... REACHABLE` | Confirms link-layer address at observation time; **does not prove** the entire path to backend works |
| **Application flow** | SYN/SYN-ACK, TLS handshake, HTTP request/response | Retransmissions, TLS alerts, HTTP `504` | Shows real transaction impact; must link timestamps, IPs, and ports with route evidence |

The word **"neighbor" has two important meanings**:

1. **Routing protocol neighbor:** another router exchanging control-plane information. BGP sets up a TCP/179 session; OSPF forms an adjacency; BFD, if configured, can detect loss of reachability rapidly and notify protocols that subscribe to it.
2. **Link-layer neighbor:** a host/next hop on the same link needing ARP (IPv4) or IPv6 Neighbor Discovery to find its MAC address. `ip neigh` displays this type, **not** BGP/OSPF peers.

A BGP peer can remain `Established` while a prefix is withdrawn or has its attributes changed. Conversely, a BGP peer can drop its session while traffic keeps flowing via a backup path. A gateway ARP entry being `REACHABLE` also does not guarantee a backend several hops away is healthy.

### Why Can RIB and FIB Differ?

A routing daemon may know multiple paths to a prefix (candidates), apply policy, and pick a best path. The OS or forwarding hardware may have its own installation rules and limits. Linux also has **policy routing** (`ip rule`), multiple routing tables, VRFs, and namespaces. Thus:

- A route received via BGP **does not mean** it became the best path.
- A route selected in the routing daemon **does not mean** it was installed into the FIB; check installed/forwarding state.
- A route present in the FIB **does not mean** the next hop resolved ARP/ND or packets have a return path.
- A route change in the daemon's table that **does not alter the active forwarding route** cannot immediately be blamed for application timeouts.

## 3. Distinguishing Route Change, Convergence, and Route Flapping

When a primary link goes down, routing protocols withdraw the invalid route and switch to a backup path. That may be **normal convergence**. The issue appears when the same prefix/path is repeatedly withdrawn and re-learned, or the next hop alternates back and forth over a short period.

| Observation | Appropriate Term | What Still Needs Clarification |
| --- | --- | --- |
| Primary link drops; route moves to backup once and stays stable | **Failover / convergence** | Was the brief disruption within expected bounds? |
| Same prefix repeatedly withdraws/reannounces; next hop flips back and forth | High probability of **route flapping** | Which peer/next hop, cadence, cause, and FIB impact? |
| OSPF peer cycles `Full → Down → Full` repeatedly | **Adjacency/neighbor flapping** | Does it actually withdraw/reinstall the service route? |
| BGP peer stays `Established` yet a prefix changes best path repeatedly | **Route churn / best-path oscillation** | Policy, path attributes, upstream changes, ECMP? |
| Route stays stable yet next-hop ARP/ND goes `FAILED` and recovers | **Neighbor resolution instability** at link layer | L2, VLAN, ARP/ND, MAC, or gateway issues? |
| Path changes due to valid per-flow ECMP load balancing | May be **normal load distribution** | Are hashes/flows different, or was a path actually withdrawn? |

There is no universal "three times in one minute" threshold valid for every system. Report the exact change count in the observation window, affected prefixes, and measured impact. Two route changes during maintenance may be harmless; a path flapping every few seconds can cause timeouts, but conclude only from the **event chain**.

### A Route Event Does Not Necessarily Drop All Connections

A new path can keep forwarding existing TCP flows normally if stateful firewalls/NAT retain matching state, the return path stays valid, and packet loss stays low. However, failover can change the post-NAT source IP, alter the return path, introduce asymmetry through a stateful firewall, and trigger drops/retransmissions. TLS/HTTP impact must be measured, not assumed for every next-hop change.

## 4. Practical Scenario: API Intermittently Times Out

An application host `10.50.1.22` calls `https://api.internal.example.test/orders`, mapped to internal VIP `10.60.20.15:443`. From the app host, the default route goes to gateway `10.50.1.1`. Beyond the gateway, router `R-Core` has two dynamically learned paths to `10.60.20.0/24`:

| Component | Example Address | Role |
| --- | --- | --- |
| App source | `10.50.1.22` | Initiates connections to API |
| App's gateway | `10.50.1.1` | First hop from app subnet |
| R-Core | Has two uplinks | Chooses route toward service network |
| Peer R-B via `ens3` | Next hop `10.0.12.2` | Preferred path per example policy |
| Peer R-C via `ens4` | Next hop `10.0.13.2` | Backup path |
| Destination VIP | `10.60.20.15:443` | HTTPS connection endpoint |

The `.test` domain and addresses in the diagram are for lab/documentation only; replace with real addresses authorized for testing. Assume the routing daemon on R-Core learns two BGP paths with policy preferring R-B, and BFD is configured for failure detection. Not every network uses BGP/BFD or Linux.

~~~mermaid
flowchart LR
    A["App 10.50.1.22"] --> GW["Gateway 10.50.1.1"]
    GW --> CORE["R-Core<br/>RIB / FIB"]
    CORE -->|"Preferred<br/>10.0.12.2"| B["R-B / ens3"]
    CORE -->|"Backup<br/>10.0.13.2"| C["R-C / ens4"]
    B --> VIP["VIP 10.60.20.15:443"]
    C --> VIP
~~~

**Note on observation point:** `ip route get 10.60.20.15` run on the application host may always return `via 10.50.1.1`. That **does not rule out** R-Core flipping paths between R-B and R-C. Measure on the **router making the routing decision** and correlate with the application's flows.

### An Illustrative Timeline

| Time (local +07:00) | Control/Forwarding State on R-Core | Application Measurement |
| --- | --- | --- |
| 09:12:00.000 | Best path `10.60.20.0/24 → 10.0.12.2/ens3` | TCP/TLS/HTTP succeed |
| 09:12:14.120 | BFD peer R-B transitions `Down` (if integrated with BGP) | Unknown yet which flows are affected |
| 09:12:14.180 | Route via R-B withdrawn from best path | Some SYN/ACK packets may drop during switchover window |
| 09:12:14.340 | FIB selects `10.0.13.2/ens4` | Retries may succeed via R-C |
| 09:12:32.400 | Peer R-B recovers; control plane receives path again | Application may see no errors |
| 09:12:33.010 | Policy restores best path back to R-B | Packets may shift paths again |
| 09:13:01.000 | Down/Up cycle repeats | Request timeouts coincide with churn windows |

All timestamps and behaviors are **hypothetical**. Never call a single failover "route flapping": confirm repeated changes, routes actually installed in the FIB, and application failure timing. Also never immediately blame BFD as the root cause: BFD reporting lost liveness may simply be a **symptom** of link/CPU/control-plane congestion or overly aggressive timers.

## 5. Measuring in the Right Place and Preserving Timestamps

Before running commands, record:

- Failure start/end interval, timezone, and clock skew across application host, router, firewall, load balancer, and logging system.
- Actual source IP, hostname, DNS-selected destination IP, TCP/UDP port, protocol, and request/trace ID of failing sessions.
- Router/VRF/routing table/namespace governing the service prefix; expected uplink interfaces and next hops.
- Which routing protocol supplies the route, expected peers, and whether BFD/ECMP/NAT/stateful firewalls are present.
- Impact scope: one prefix, multiple prefixes, one site, one source, or all clients; outbound, return, or both directions?

**Keep timestamps on a common baseline.** Verify NTP/time sync or record known offsets. For example, an app log at `2026-12-08T09:12:14.250+07:00` versus a router log in UTC must be converted properly. A 2-second clock skew can cause false causal links for a 300 ms outage.

### 5.1. RIB/FIB and Source/Next-Hop Snapshots on Linux

On a Linux R-Core or Linux-based router:

~~~bash
# IPv4 routing table, policy rules, multiple tables/VRFs if present
ip -4 route show table main
ip -4 route show table all
ip -4 rule show

# Which next hop/interface does the kernel expect to use for the service IP?
ip -4 route get 10.60.20.15

# Link config and basic stats of uplinks
ip -d link show dev ens3
ip -d link show dev ens4
ip -s link show dev ens3
ip -s link show dev ens4
~~~

Illustrative result on **R-Core**, not on the app client:

~~~text
$ ip -4 route get 10.60.20.15
10.60.20.15 via 10.0.12.2 dev ens3 src 10.0.12.1
~~~

This only shows the **path chosen by the kernel at query time**. Such a snapshot does not prove the route was stable 10 minutes earlier. `ip route get` also does not force downstream devices to forward cleanly. If the system uses VRFs or network namespaces, run checks in the exact right context; the default table may differ completely from the table carrying app traffic.

### 5.2. Monitoring Changes as an Event Stream

While reproducing the issue, use read-only commands to watch kernel notifications:

~~~bash
# Print timestamps and notifications of route, link, and ARP/ND changes
ip -t monitor route link neigh

# When focusing solely on routes
ip -t monitor route
~~~

Simulated example (exact formatting depends on `iproute2`/kernel version):

~~~text
[09:12:14.18] Deleted 10.60.20.0/24 via 10.0.12.2 dev ens3
[09:12:14.34] 10.60.20.0/24 via 10.0.13.2 dev ens4
[09:12:33.01] 10.60.20.0/24 via 10.0.12.2 dev ens3
~~~

`ip monitor` only displays notifications emitted while it **is running**; it does not retrieve history from before you opened the terminal. Some control-plane churn never appears if routes are learned/withdrawn without changing the kernel FIB. Therefore, combine it with routing daemon logs or historical telemetry.

To avoid losing evidence, write output into an **approved logging system** with proper timestamps. If an event logs in the same second as a timeout, that is **temporal correlation**, not yet proof of causation until path and flows are correlated.

### 5.3. Inspecting the Routing Daemon and Routing Neighbors

If the device runs **FRRouting (FRR)**, the following commands are **read-only status checks**, making no config changes:

~~~bash
# Overview of IPv4 unicast BGP peer states
sudo vtysh -c 'show bgp ipv4 unicast summary'

# View BGP paths known for the service prefix
sudo vtysh -c 'show bgp ipv4 unicast 10.60.20.0/24'

# View route selected by daemon vs. kernel route
sudo vtysh -c 'show ip route 10.60.20.0/24'

# If OSPF is deployed, check neighbors
sudo vtysh -c 'show ip ospf neighbor'

# If BFD is deployed, check peers
sudo vtysh -c 'show bfd peers'
~~~

Command names/fields vary by FRR version, address family, and VRF. Only run commands for protocols actually deployed. If using BIRD, commercial network appliances, or SDN controllers, pull equivalent data from that platform's CLI/telemetry.

Read outputs in order:

1. **Peer state:** Is BGP `Established` or `Idle/Active/Connect`? Is OSPF adjacency `Full` on network types requiring Full? Does BFD report Up/Down and last transition time?
2. **Prefix from peer:** Is route `10.60.20.0/24` received, filtered by policy, withdrawn, or changing next hop/attributes? Peer Up does not guarantee the prefix exists.
3. **Selected path:** BGP may know many paths, but which is best? Did the routing daemon install the route into the FIB? Is there a recursive next hop needing IGP/static resolution?
4. **Timeline data:** Current session uptime does not replace history; get logs of Down/Up transitions, route updates, and policy edits.

Example querying logs for the incident window on a Linux machine using FRR:

~~~bash
# Understand current logging setup; not every system logs to a systemd unit
sudo journalctl -u frr \
  --since '2026-12-08 09:11:00' \
  --until '2026-12-08 09:14:00' --no-pager
~~~

If FRR logs to syslog or another file, check the configured sink. **Never assume "no lines in `journalctl`" means peers didn't flap.** In environments with centralized logs, correlate events across all involved routers and identify prefixes/peers.

## 6. Distinguishing Routing Neighbors from ARP/Neighbor Discovery

Suppose the kernel route to `10.60.20.15` goes via `10.0.12.2 dev ens3`. The ARP target on this link is typically **`10.0.12.2`**, not backend IP `10.60.20.15` several hops away.

~~~bash
# IPv4 neighbor cache and detailed stats
ip -4 neigh show
ip -s neigh show dev ens3

# Inspect entry for a specific next hop
ip neigh show to 10.0.12.2 dev ens3

# For IPv6 paths, inspect Neighbor Discovery on the exact interface
ip -6 neigh show dev ens3
~~~

Common NUD (Neighbor Unreachability Detection) states:

| State | Short Meaning | Diagnostic Interpretation |
| --- | --- | --- |
| `REACHABLE` | Neighbor confirmed reachable recently per system mechanism | Evidence next hop responded recently; **does not prove** entire destination network works |
| `STALE` | Address mapping exists but not recently confirmed | Does not mean broken; kernel can still use it and verify later |
| `DELAY` / `PROBE` | Delaying or actively probing neighbor reachability | Watch whether it recovers or transitions to `FAILED`, and check packet loss |
| `INCOMPLETE` | Link-layer address resolution unfinished | May not have received ARP reply/NA yet; observe on wire |
| `FAILED` | Neighbor validation/resolution failed | Suspect link, VLAN, ARP/ND, peer, or filter; still need two-sided capture |
| `PERMANENT` / `NOARP` | Static entry or link not using standard ARP | Do not interpret as a dynamically verified neighbor |

Correlate time-aligned packet evidence:

~~~bash
# Capture ARP frames and service TCP traffic on the next-hop interface
sudo tcpdump -eni ens3 'arp or (host 10.60.20.15 and tcp port 443)'

# If suspecting IPv6 neighbors, use ICMPv6 ND and matching IPv6 traffic
sudo tcpdump -eni ens3 'icmp6'
~~~

`tcpdump` reads packets passing the **capture point**; NIC offloads, VLAN stripping, policies, and capture placement can alter what appears on the wire. Seeing only ARP requests from R-Core with no replies requires capturing on the peer port and checking switch VLANs/ACLs and the originator before blaming the routing daemon. Conversely, a `REACHABLE` neighbor cache with TCP timeouts may indicate faults farther downstream, firewalls, return routes, or the application.

### Distinguishing Event Sequences

| Simultaneous Observation | Priority Hypothesis | Distinguishing Verification |
| --- | --- | --- |
| BGP peer Down/Up; prefix withdrawn and reinstalled | Link between routing neighbor and route churn | BGP/BFD logs, timers, control plane, link counters, FIB updates |
| BGP peer stays `Established`; same prefix withdraws/reannounces | Upstream changing prefix or policy/path attributes | Per-prefix update logs, policies, next-hop tracking, other path states |
| OSPF neighbor stably `Full`; BGP next hop fails to resolve | Unstable IGP/recursive route or policy despite OSPF Up | IGP route to BGP next hop, RIB/FIB, next-hop tracking logs |
| FIB route unchanged; next-hop ARP cycles `INCOMPLETE/FAILED` | L2 or next-hop reachability issue | Dual-end ARP/ND captures, link/VLAN/port security |
| Route and ARP stable; only HTTP `504` | Likely backend/upstream timeout, proxy/app, or another flow | TCP capture, proxy/backend logs, request IDs, and timeouts |
| FIB shifts to backup; client still succeeds | Backup path genuinely worked during tests | Monitor latency/error rates; do not treat every route change as an outage |

## 7. Why Can a Route Change Continuously?

Causes can live at multiple layers. Do not use a vague "network unstable" label to skip proving the cause:

| Cause Category | Common Indicators | Required to Confirm |
| --- | --- | --- |
| Physical link, SFP, NIC, LACP/bond | `link down/up`, CRC errors, port or bond member flaps | Interface counters, `ethtool`, switch logs on both ends, bond/LACP state |
| Overly sensitive BFD/keepalives or loss/CPU | BFD Up/Down repeatedly while link remains UP | BFD events, latency/loss, CPU scheduler, UDP check path, actual timers |
| OSPF/IS-IS adjacency | Neighbor state changes, repeated LSA/LSP or SPF runs | Hello/dead timers, MTU/auth, router ID, protocol logs, topology |
| BGP peer resets or session instability | BGP `Established ↔ Idle/Active`, TCP/179 resets, hold timer | Notification/reset reason logs, TCP capture, policy, BFD if integrated |
| Upstream withdraws/reannounces prefix | Peer Up yet prefix or path attributes change | BGP update logs, route collector/telemetry, source ASN/peer |
| Route policy, preference, metric oscillation | Best path flips despite stable peers and links | Policy/RIB history, metrics, local-pref, MED, IGP cost, recursion |
| Next-hop tracking or ARP/ND | Route depends on next hop; neighbor `FAILED` or reachability shifts | Recursive routes, `ip neigh`, VLAN, MAC, captures |
| ECMP or asymmetric return path | Some flows fail, some succeed; hash varies by flow | Per-flow source/dest/port, bounded traceroute, firewall/NAT sessions |
| Automated controller/config changes | Route changes match deploy or automation cadence | Audit logs, change records, controller events, approved config diffs |

**BFD is only a liveness-detection mechanism**, not proof the remote router powered off. BFD can miss packets due to CPU congestion, QoS, packet loss, policies, or link issues. Lowering timers arbitrarily can worsen flapping; raising timers to mask errors prolongs failure detection. Similarly, **route flap damping** (if implemented on a platform) can suppress a prefix long after the network recovers. Consider tuning only after understanding topology, recovery goals, and impact on all sites using the prefix.

## 8. Connecting to Packet Data and Application Experience

To prove route flapping **caused** API timeouts, link three data layers:

1. **Path:** at the exact time requests failed, which next hop/interface did the FIB actually pick, and did it change or vanish?
2. **Packets:** did SYN, SYN-ACK, RST, retransmissions, or ICMP unreachable appear before/after route transitions? Did the return path cross a different firewall/NAT?
3. **Application:** do request IDs/timestamps show TCP connect timeouts, TLS handshake failures, HTTP timeouts, or HTTP errors returned by a proxy?

Example on the **application host** (Linux):

~~~bash
# Check DNS and selected IP
getent ahosts api.internal.example.test

# Measure cumulative timings for DNS, TCP, TLS, first byte, and total HTTPS
curl -sS -v -o /dev/null \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s code=%{http_code}\n' \
  https://api.internal.example.test/orders

# Inspect open sockets, retransmissions, and TCP state at source
ss -tnpi
~~~

`curl`'s `time_*` metrics are **cumulative from request start**; a route change mid-attempt can inflate a phase, yet a high value alone does not prove the router caused an error. HTTP `504` may mean a proxy got no timely upstream response, whereas TCP `connect timeout` is a different symptom. If the app uses a proxy, service mesh, connection pool, or IPv6, observe the **exact flow**; `curl` from a different laptop is not equivalent to the real process.

On routers along the path, run bounded captures for the test IP/port:

~~~bash
# Current interface per FIB; substitute real interface and authorized destination IP
sudo tcpdump -nni ens3 'host 10.60.20.15 and tcp port 443'

# If suspecting failover to backup, capture simultaneously on ens4
sudo tcpdump -nni ens4 'host 10.60.20.15 and tcp port 443'
~~~

In high-traffic environments, filter source/destination IPs further or shorten windows, avoiding unnecessary capture of sensitive payloads. With NAT, source addresses differ on each side; match session tables or NAT logs at the exact time. With load balancers, the VIP is the client's destination, while backend traffic is a separate connection.

### Reading Symptoms

| Symptom | Additional Measurement Needed | Cannot Conclude Yet |
| --- | --- | --- |
| Client SYN repeats, no SYN-ACK | Dual-sided captures at router/firewall during FIB shift, return route | Cannot prove route flap is culprit; could be listener/firewall/return path |
| Packets reach dest, dest sends SYN-ACK, client gets none | Return-path capture, stateful firewall/NAT, ECMP, asymmetric routing | Cannot inspect outbound routes alone |
| TCP connects, TLS breaks after path change | TLS packets, resets/source, firewall sessions, MTU, cert/SNI | Route change alone does not explain TLS alerts |
| HTTP `502/504` while peer is Down | Request IDs, proxy logs/upstream timings, backend health | Do not infer from HTTP status alone that BGP caused the error |
| Only long-lived flows break; new TCP tests succeed | State/connection tracking, NAT rebinding, ECMP hash, failover behavior | Do not equate ability to open new TCP with continuity of existing sessions |

`ping` and `traceroute` can supplement evidence but do not replace TCP/HTTPS proof; intermediate routers may not send ICMP TTL exceeded or may rate-limit replies. Different traceroute runs can take different ECMP hashes; changing hop counts alone does not prove control-plane route flapping.

## 9. Timeline-Based Investigation Workflow

~~~mermaid
flowchart TD
    A["Intermittent API timeouts"] --> B["Lock down src/dst IP:port, timestamps, affected prefixes"]
    B --> C["Check FIB routes and ip monitor on route-selecting router"]
    C --> D{"FIB changes during failure window?"}
    D -->|"No"| E["Check ARP/ND, firewall, TCP/TLS/HTTP, and logs"]
    D -->|"Yes"| F["Correlate RIB, BGP/OSPF/BFD neighbors, and links"]
    F --> G{"Repeated changes affecting packets?"}
    G -->|"Unclear"| H["Measure both sides simultaneously; check return route & flows"]
    G -->|"Yes"| I["Investigate trigger: link, timer, policy, upstream, recursion"]
    E --> H
    H --> J["Write evidence-backed conclusion and verification test"]
    I --> J
~~~

### Operational Steps

1. **Define scope:** which requests fail, which source/destination IPs, which prefix, which site? Distinguish DNS IP rotation from route changes to the same IP.
2. **Measure on the right-hop router:** clients usually see only their default gateway. Identify the router choosing among peers, and confirm VRF/routing table and source interface.
3. **Capture baseline:** snapshot routes/FIB, policy rules, link state, ARP/ND neighbors, and routing peers; save uptime, metrics, next hops, and load conditions.
4. **Collect continuous events:** use route monitors/telemetry, routing daemon logs, timestamped link/BFD event logs, plus application error rate/latency.
5. **Correlate each transition:** was the route withdrawn due to peer Down or a prefix update? Did the kernel actually update the FIB? Did the next hop resolve MAC? Where did packets reach before/after the event?
6. **Check the reverse direction:** which route does the backend use to reply, and do NAT/firewalls keep session state across failover? Never overlook asymmetry.
7. **Conclude with explicit confidence:** state observed facts, likely cause, competing hypotheses, and confirmation tests. Propose timer/policy edits only after understanding root cause and impact-testing plan.

### Incident Report Template

~~~text
Time (ISO 8601, timezone) and clock skew:
Application symptom: TCP / TLS / HTTP timeout / bad data:
Source (host/pod/namespace, IP:port), destination (hostname, IP:port):
Affected prefix, VRF/table, route-selecting router:
Baseline route: protocol, prefix, next hop, interface, metric:
Route add/delete/replace timeline and actual FIB:
Routing peer state (BGP/OSPF/IS-IS) and BFD if applicable:
L2 ARP/ND neighbor state for each next hop:
Link state, errors/drops, MTU, CPU, and change logs:
Two-sided capture (SYN/SYN-ACK/RST/retransmissions), return path:
Proxy/backend logs and request IDs:
Last hop proven healthy:
First hop failing or missing evidence:
Hypotheses, counterexamples, and confirmation tests:
Impact, proposed remediation, post-fix monitoring criteria:
~~~

## 10. Practice Analyzing Simulated Events

This is a **read-only data analysis** exercise you can practice without touching production routes. Assume you receive the following records from R-Core and the application; clocks are synchronized. Timestamps on application lines denote **when the result/error was logged**, not necessarily when the TCP attempt began:

~~~text
09:20:00.000  R-Core  BGP R-B Established, R-C Established
09:20:00.050  R-Core  FIB 10.60.20.0/24 via 10.0.12.2 ens3
09:20:05.100  R-Core  BFD R-B Down
09:20:05.120  R-Core  RIB withdraw path via R-B
09:20:05.180  APP     TCP connect to 10.60.20.15:443 timeout (request r-101)
09:20:05.250  R-Core  FIB replace via 10.0.13.2 ens4
09:20:08.200  APP     HTTPS 200 from same VIP (request r-102)
09:20:22.300  R-Core  BFD R-B Up
09:20:22.900  R-Core  FIB replace via 10.0.12.2 ens3
09:20:30.100  R-Core  BFD R-B Down
09:20:30.190  APP     TCP connect timeout (request r-103)
09:20:30.240  R-Core  FIB replace via 10.0.13.2 ens4
~~~

**Question 1.** Is this route flapping or a single failover? **Hint:** Within 30 seconds, the path via R-B is dropped and re-selected multiple times. There is evidence of repeated route changes; investigate why BFD went Down and whether the backup path is healthy.

**Question 2.** Can you conclude misconfigured BFD timers caused the timeouts? **Hint:** Not yet. BFD Down precedes route withdrawal and timeouts around the same timestamps, yet what caused BFD Down is unknown. Inspect loss/CPU metrics, interface logs, BFD packets, and policies.

**Question 3.** Can you prove routing was the immediate cause of `r-101`/`r-103` solely from these logs? **Hint:** Not completely. The timestamps show strong correlation; captures or telemetry are needed to confirm whether SYN/SYN-ACK dropped during the switchover and check the return route, ruling out endpoint/firewall issues.

**Question 4.** If `ip neigh show to 10.0.12.2` reports `STALE` when the route returns to R-B, is that proof the next hop is broken? **Hint:** No. `STALE` simply means the mapping has not been verified recently; monitor reuse, `PROBE/FAILED` transitions, and ARP/ND captures.

**Question 5.** If BGP RIB routes change yet `ip monitor route` prints nothing and connections remain healthy, how should you report it? **Hint:** Control-plane route churn occurred, with no evidence of FIB change or traffic impact. Inspect selected/kernel-installed paths and app history before calling it a forwarding incident.

### A Brief Evidence-Defensible Report

> **Observation:** Between 09:20:05 and 09:20:30, the path for `10.60.20.0/24` on R-Core switched repeatedly between `10.0.12.2` and `10.0.13.2`. BFD R-B Down events preceded path withdrawals and FIB replacements. Requests `r-101`/`r-103` logged timeouts near convergence windows; `r-102` succeeded after the backup path was chosen.
>
> **Interim conclusion:** There is **route flapping temporally correlated with TCP connect timeouts**. Evidence is insufficient to confirm BFD, the link, or a firewall as the root cause.
>
> **Next measurements:** Synchronize logs/captures on both uplink ends, check link errors/CPU/BFD loss, and inspect stateful firewalls/return routes during a reproduction cycle. Continue tracking FIB change counts and request error rates after identifying/fixing the trigger.

## 11. Mistakes to Avoid

| Mistake | Proper Understanding and Measurement |
| --- | --- |
| "BGP peer is `Established`, so routes to the API are definitely stable" | Peer state, RIB prefix, best path, and FIB are separate layers; check each layer |
| "`ip neigh FAILED` means BGP neighbor is Down" | `ip neigh` is ARP/ND; use routing protocol tools to inspect BGP/OSPF neighbors |
| "One route change = route flapping" | A single convergence event can be normal; flapping involves repeated transitions and requires impact measurement |
| "Didn't see route change in `ip route show`" | Snapshots miss brief events; use route monitoring and control-plane history |
| "Route is installed, so packets always go through" | Still depends on ARP/ND, link, ACL/NAT/firewall, downstream hops, and return routes |
| "HTTP 504 proves a BGP fault" | Need proxy/backend logs and packet/timeline evidence to establish causation |
| "BFD Down means the network cable was cut" | Could be packet loss, CPU, QoS, policy, or timers; correlate link stats and captures |
| "Enabling damping or raising timers fixes the root cause" | Tuning timers/policies has side effects; adjust only after finding the trigger, evaluating recovery, and testing |
| "One traceroute shows two paths, meaning route flapping" | ECMP/load balancing and ICMP policies can create differences; need route/flow evidence |

## 12. Remember

To correlate dynamic routes and route flapping, always measure **three state streams simultaneously**: **(1) routing peers and RIB**, **(2) FIB + link + next-hop ARP/ND**, **(3) TCP/TLS/HTTP packets and request logs**. Lock down source/destination IPs, prefixes, route-selecting routers, VRFs, and timestamps first. Conclude route flapping caused an application failure only when you prove the route/next hop changed **at the boundary affecting traffic**, while ruling out competing hypotheses such as DNS target rotation, NAT/firewall state loss, return-path faults, or backend timeouts.

Short workflow: **identify failing sessions → build timeline → compare protocol neighbors with RIB prefixes → check FIB and ARP/ND → capture both directions → correlate application logs → confirm hypothesis with reproducible measurements**. That is the evidence-based network diagnostic mindset that a single ping test can never replace.
