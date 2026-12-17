# Comparing Packet Loss at the Destination Against Missing Replies at Intermediate Hops

When running traceroute or MTR, engineers often see a mid-path router report **90% packet loss** or rows of asterisks while subsequent hops and the destination host reply steadily. A common reaction is to conclude "that router is dropping 90% of packets," then alter routes or escalate to the carrier. However, ICMP measurements targeting the **intermediate router itself** are not equivalent to measuring packets that the router **forwards** to the destination. A router may rate-limit control-plane ICMP, suppress replies to expired-TTL probes, or send replies along a different return path—behaviors that do not necessarily drop application traffic.

This lesson belongs to the **ICMP and Path** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to build skills in defining symptoms and impact scope, separating **packet loss at the destination** from **missing replies at intermediate hops**, using ping/traceroute/MTR/pathping within their proper limits, comparing ICMP against TCP/TLS/HTTP, and verifying via captures, counters, and logs before stating a root cause. All IP addresses, topologies, measurement outputs, and timestamps below are **illustrative examples**, not measurements from a live production network.

## 1. First: Which Packets Are Being Counted as "Lost"?

Different measurements count completely different kinds of responses:

| Observation | Packets Sent and Typical Replies | What Is Actually Measured | What Must Not Be Inferred Directly |
| --- | --- | --- | --- |
| Ping to destination host | ICMP Echo Request and Echo Reply (when allowed) | Ratio of requests with returning Echo Replies in the window; RTT of replies | Loss rate of all TCP/UDP traffic or exact fault at a specific hop |
| Traceroute / tracert | Probes with incrementing TTL/Hop Limit; routers may send ICMP Time Exceeded | Which hops emitted TTL-expired replies that returned to the source | That any hop showing asterisks definitely drops forwarded traffic |
| MTR | Repeated probes toward target with incrementing TTL, summarized per hop | Reply reception and RTT per TTL/hop over the sampling window | That "loss at hop N" always equals the % of app packets dropped at router N |
| TCP connect to service | SYN, SYN-ACK/RST, or timeout | Whether that specific TCP port/flow can establish a connection | ICMP behavior of routers or health of every application |
| Application HTTP/TLS | DNS, TCP, TLS, request, and response | End-to-end symptom of the real transaction | Exact fault location without intermediate logs/captures |

**Two core distinctions:**

- **Missing reply from a hop:** probes sent with TTL expiring at that router receive no ICMP Time Exceeded—either the router did not generate/prioritize/send it, or the ICMP reply dropped on the return path. The router **may still forward** packets passing through it.
- **End-to-end packet loss:** from the source's view, a fraction of probes sent to the destination received no reply within the timeout. This can involve the forward path, return path, destination host, ICMP policy, or background load, and does not automatically equal the same loss rate for application data.

Any mention of "packet loss" in a report must include **the test target, probe type, sample count, direction, timestamp, and known ICMP policies**. "Hop 4 missed 80% of ICMP Time Exceeded" is a far more accurate observation than "the link loses 80% of packets."

## 2. Why Can a Hop Not Reply Yet Still Forward Normally?

In IPv4, the **TTL** field decrements at each router. When TTL expires during forwarding, the router normally discards that probe and may send **ICMP Time Exceeded** back to the source. In IPv6, the equivalent field is **Hop Limit**, which can likewise trigger ICMPv6 Time Exceeded. Traceroute leverages this mechanism by sending probes with TTL/Hop Limit 1, 2, 3...

~~~mermaid
flowchart LR
    S["Source A"] --> R1["Router R1"]
    R1 --> R2["Router R2"]
    R2 --> R3["Router R3"]
    R3 --> D["Target B"]
    R2 -. "Probe TTL=2 expires:<br/>may send Time Exceeded" .-> S
    S -. "Probe TTL=4<br/>forwarded to B" .-> D
~~~

Routers generally separate a **data plane/forwarding plane**, optimized for forwarding normal transit packets, from a **control plane** that processes traffic addressed **to the router itself** or exceptions such as TTL expiry. Priority, rate limits, and ICMP filtering can differ between these two paths.

Common reasons a hop does not reply:

1. **ICMP rate limiting or control-plane policing (CoPP):** the router caps how many self-generated ICMP Time Exceeded/Echo Reply packets it emits. Transit forwarding may remain unaffected.
2. **ACL/firewall:** the device or return path disallows the required ICMP type, even while TCP/UDP application data to the target is permitted.
3. **Divergent return path:** router-generated ICMP may use a different source IP or return path than application traffic and get routed/filtered elsewhere.
4. **Low processing priority:** under CPU/control-plane load, the router prioritizes forwarding and delays/drops diagnostic probes.
5. **MPLS, tunnels, NAT, hop-hiding configs:** certain components hide internal hops compared to a plain traceroute view.
6. **ECMP/load balancing:** probes with differing ports, protocols, or flow hashes traverse different branches; one traceroute line need not reflect a single application path.

A router omitting ICMP Time Exceeded may not appear in traceroute, yet if **subsequent hops or the destination still reply**, that is evidence higher-TTL probes were forwarded across the relevant zone. It does **not** prove the router has zero drops across every flow or load level.

## 3. Reading Asterisks and Loss Tables Without Misconcluding

**Illustrative** MTR example with 100 probes per hop in a single test run:

~~~text
Host                  Loss%   Snt   Last   Avg   Best   Wrst  StDev
1. 192.0.2.1           0.0%   100    1.0   1.2    0.7    4.0   0.5
2. 198.51.100.1       75.0%   100    8.0   7.1    5.0   10.0   1.5
3. 198.51.100.9        0.0%   100   13.0  12.5   10.2   20.0   1.9
4. 203.0.113.80        0.0%   100   16.0  16.4   13.0   25.0   2.1
~~~

**Supported conclusion:** hop 2 answered only ~25% of probes sent via MTR's mode, while hop 3 and the destination answered fully in this sample. This pattern matches **capping/dropping of hop 2's ICMP replies** or their return path. **There is no evidence in this table that 75% of packets to the target dropped at hop 2.**

Second example, also **illustrative only**:

~~~text
Host                  Loss%   Snt   Last   Avg   Best   Wrst  StDev
1. 192.0.2.1           0.0%   100    1.0   1.1    0.7    3.0   0.4
2. 198.51.100.1        0.0%   100    7.0   7.2    5.0   11.0   1.0
3. 198.51.100.9        9.0%   100   13.0  13.0   10.0   28.0   3.0
4. 203.0.113.80       10.0%   100   17.0  18.1   13.0   45.0   6.2
~~~

**Supported conclusion:** during the measurement window, a fraction of probes to the destination received no reply; hop 3 saw similar reply loss. The region around hop 3 is a **candidate for investigation**. However, because each TTL/hop receives its own probes and emits separate replies, the data cannot prove "router 3 drops 9% of forwarded packets." Correlate counters, captures, application protocols, load, and the return path.

### Quick Reading Heuristics (Not Absolutes)

| Pattern | Initial Assessment | Next Step |
| --- | --- | --- |
| One hop 80–100% loss; later hops/target ~0% | Likely missing **that hop's own diagnostic replies** | Test target using app protocol; look for CoPP/rate limits rather than blaming forwarding loss |
| One hop shows asterisks; target still replies | Hop does not answer traceroute, yet path to target may work | Check TCP/ICMP traceroute, TCP connect results, ICMP policy |
| Loss starts in one zone and continues to target | End-to-end issue in sample; may involve that path segment or return path | Compare multiple sources/targets, two-sided captures/counters, and policies |
| Target fails ping yet HTTPS works | Host/network may block ICMP Echo while allowing TCP/HTTPS | Evaluate app TCP/TLS/HTTP; do not call it a network outage |
| Middle hop has high RTT while later hops are low | Hop may answer ICMP slowly / at low priority | Do not treat that high RTT as forwarding delay through the hop |
| Target RTT/loss rises at peak hours alongside TCP retrans | End-to-end symptom worth investigating | Correlate load, queue drops, interface errors, and captures over time |

**Never "subtract loss percentages" between hops** to compute a single router's drop rate. TTL-scoped probes are not one continuous packet stream recorded at checkpoints; sample counts can vary, and results depend on return paths, ICMP policies, and ECMP.

## 4. Designing Comparable Measurements

Before running tools, log a test profile:

| Condition | Example to Record | Significance |
| --- | --- | --- |
| Source | Client 192.0.2.10, interface eth0, VLAN 120, VPN off | Distinguishes networks and routes |
| Target | Server 203.0.113.80, TCP 443 | Ties test to application task |
| Objective | Compare hop reply loss against target TCP/HTTPS errors | Prevents aimless testing |
| Time window | 10:00–10:10 UTC+7, under high background load | Matches logs and counters |
| Probe protocol | ICMP Echo, UDP traceroute, TCP SYN 443 | Probes may traverse different paths/policies |
| Sample count, cadence | 50-packet ping, 100-cycle MTR at authorized rate | Short samples invite noise |
| Source IP/interface | Source IP, chosen route or interface | Critical on multi-NIC/VPN hosts |
| Application result | DNS IP, TCP connect, TLS handshake, HTTP response | Separates network faults from app issues |
| Network evidence | ARP/ND, routes, interface drops, firewall counters, captures | Isolates underlying mechanism |

**Safety principle:** test only authorized systems and paths with moderate probe traffic. Increasing probe frequency to "make the fault clearer" can trigger ICMP rate limits, create false positives, or add load. Never run ping floods or bulk scans in production.

Repeat measurements **multiple times** under the same conditions and, where possible, compare against another host in the same VLAN or an equivalent target topology. A single brief snapshot does not capture hourly intermittent issues.

## 5. Linux Commands: From Symptoms to Path

IPs **192.0.2.0/24, 198.51.100.0/24, and 203.0.113.0/24** are for documentation. In labs, substitute real authorized sources/targets. Check installed tool flags, as many Linux distros omit traceroute/mtr by default or use different syntax.

### Verify IP, Route, and Gateway First

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
ip -4 route show
ip -4 neigh show
~~~

If **route lookup picked the wrong interface/next hop**, traceroute will measure the wrong path. If ARP/ND for the gateway fails, check IP configuration, VLAN, switchport, and gateway before blaming WAN hops.

### Measure Target Replies with Ping

~~~bash
ping -n -c 50 -i 1 -W 2 203.0.113.80
~~~

`-c 50` caps requests at 50; `-i 1` spaces them ~1 second apart; `-W 2` sets reply timeout per common Linux iputils syntax. Record sent/received/loss, RTT min/avg/max/mdev, and timestamp. Flags vary across OSes.

Example:

~~~text
50 packets transmitted, 48 received, 4% packet loss
rtt min/avg/max/mdev = 16.1/21.4/60.2/8.3 ms
~~~

Appropriate conclusion: **2/50 Echo Requests received no recorded Echo Reply** in this measurement. From this alone you cannot tell whether requests dropped en route, replies dropped returning, the target replied too slowly, or ICMP was rate-limited. Nor can you state HTTP loses exactly 4%.

### Observe Hops with Traceroute

~~~bash
traceroute -n -q 3 -w 2 203.0.113.80
~~~

Many Linux `traceroute` builds default to **UDP** to high ports; Windows `tracert` typically uses ICMP Echo. Record **probe mode**, as firewalls/NAT/load balancers handle protocols and ports differently. `-n` avoids slow reverse-DNS lookups or misreading slow DNS as network lag; `-q` sets probes per TTL in common Linux syntax.

When authorized to test HTTPS:

~~~bash
sudo traceroute -n -T -p 443 203.0.113.80
~~~

`-T` selects TCP SYN on certain Linux traceroute builds and may require elevated privileges; not all implementations support it. TCP traceroute **comes closer to HTTPS traffic type and port**, yet may still differ in 5-tuple, source port, DSCP, NAT state, return path, or firewall policy from the real app.

### Gather Per-Hop Statistics with MTR

~~~bash
mtr -n -r -c 100 203.0.113.80
~~~

MTR report mode (`-r`) with 100 cycles shows loss/RTT over time instead of just a few quick probes. Depending on version, MTR defaults to ICMP and may support UDP/TCP (`-u` or `-T`) with appropriate privileges. Avoid running multiple dense sessions concurrently; devices apply ICMP protections and probe traffic can skew measurements.

To test TCP probes on port 443 if supported by your MTR build:

~~~bash
sudo mtr -n -r -c 50 -T -P 443 203.0.113.80
~~~

Log tool version, privileges, target, timestamp, and how loss is counted; never compare two modes and blame a router for dropping packets merely because their outputs differ.

## 6. Windows Commands and Key Differences

PowerShell or Command Prompt:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
route print -4
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
ping -n 50 -w 2000 203.0.113.80
tracert -d 203.0.113.80
pathping -n 203.0.113.80
~~~

On Windows, `ping -n` is **packet count** and `-w` is timeout in **milliseconds**—different from Linux. `tracert -d` skips DNS lookups. `pathping` takes time to sample and presents per-hop statistics; **it also relies on ICMP replies**, so it cannot bypass router CoPP or ICMP filtering. `Test-NetConnection` to TCP 443 answers whether that specific port establishes a connection under the tool's check.

Do not compare `pathping` and `MTR` loss percentages as if each sample used identical packets, probe types, and timing. If Windows uses a VPN, multiple NICs, or a corporate proxy, record the real route and interface before assuming traceroute matches the application path.

## 7. Hop RTT Is Not Forwarding Delay Through That Hop

A router at hop 3 may answer ICMP Time Exceeded slowly because it handles control packets at low priority, while hardware-forwarding packets onward to hop 4 quickly.

Example:

~~~text
Hop 1:   1 ms
Hop 2:   5 ms
Hop 3: 180 ms
Hop 4:  14 ms
Target: 17 ms
~~~

Assuming a relatively stable path, **you cannot claim hop 3 adds 175 ms of forwarding delay** from this table alone. Traceroute measures RTT **to each hop's own reply address and back**, not synchronized per-segment timings on a single packet. One hop may use a different source address and return path than others.

If high RTT **begins in a region and persists through subsequent hops and the target**, alongside rising application latency, congestion or suboptimal routing is a stronger hypothesis. Even then, compare concurrent timestamps, probe modes, background load, and routing, as ECMP can create per-probe differences.

### ECMP / Load-Balancing Effects

Many routers distribute flows by hashing the 5-tuple (source IP, destination IP, protocol, source port, destination port) or other fields. UDP traceroute may vary destination ports across probes, sending each probe down a different branch; output can look like "route jumps," "parallel links," or false loops.

To reduce skew, use **Paris traceroute** or tools that keep flow-hash fields constant when available; still verify the path of the **real application flow**. Never draw a single topology map from one traceroute output whose probes belong to different flows.

## 8. Separating ICMP Issues from Application Failures

When users report "HTTPS is slow," ping/traceroute are **supporting tools**, not the final verdict.

### Separate DNS from IP Reachability

~~~bash
dig api.example.test A
dig api.example.test AAAA
ip route get 203.0.113.80
~~~

If the hostname resolves incorrectly, pinging a different IP does not prove DNS is healthy. With dual-stack apps, IPv6 has its own path; verify A/AAAA and the IP actually connected to. If the app uses a proxy or DoH, name resolution may differ from terminal `dig`.

### Test TCP/TLS/HTTP

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

In a lab, to force the exact target IP while keeping matching Host and TLS SNI:

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  --resolve api.example.test:443:203.0.113.80 \
  https://api.example.test/health
~~~

These commands are **syntax templates**, not live Internet URLs/IPs to run verbatim. Inspect DNS, TCP connect, TLS handshake, time-to-first-byte, and HTTP status; to break out curl timings:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
~~~

Record proxies, TLS settings, caches, load balancers, and the actual IP curl connected to. **HTTP 500/503 does not mean packet loss**, just as 5% ping loss does not prove HTTP loses 5%. If TCP is slow and captures show retransmissions, distinguish path congestion, return-path issues, host CPU/buffers, packet reordering, and middleboxes.

## 9. From Measurements to Drop Location: Captures, Counters, and Logs

When target measurements show a real fault, use multiple timestamped vantage points.

~~~mermaid
flowchart LR
    C["Client"] --> A["Switch / Gateway A"]
    A --> R["Router / WAN"]
    R --> B["Gateway B / Firewall"]
    B --> S["Server"]
    C -. "Capture 1<br/>sent packets / received replies" .-> A
    R -. "Interface errors / queue drops<br/>flow logs" .-> B
    B -. "Capture 2<br/>packets before server" .-> S
~~~

A bounded ICMP capture on Linux:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -c 150 \
  'icmp and host 203.0.113.80'
~~~

During traceroute analysis, to see ICMP Time Exceeded **sent by intermediate routers**, filtering strictly by `host 203.0.113.80` **misses router-sourced replies**; use a broader or probe/flow-scoped filter carefully:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -c 150 \
  'icmp or (udp and portrange 33434-33534)'
~~~

These filters illustrate common probe patterns, **may not match every traceroute implementation**, and client-side tcpdump sees only packets sent/received by the client. Record timestamps, ICMP type/code, sequence/identifier if present, source/dest IPs, TTL, and interface. Captures can drop packets if SPAN is overloaded or capture buffers fill; "not seen" does not prove absolute absence.

### Two-Ended Method: Where Was the Same Packet Observed?

Suppose A sends 100 sequenced ICMP Echo Requests to host B, which you administer. Compare time-aligned captures:

| Observation | Supported Conclusion | Cannot Yet Conclude |
| --- | --- | --- |
| A sends seq 40, B does not see seq 40 | Request may have dropped en route or B's capture missed it | Drop at a specific router |
| B sees seq 40 and sends reply 40, A does not see reply | May have dropped on return path, filtered, or missed by A's capture | Request lost on forward path |
| B sees request but sends no reply | Host B/policy/CPU may not respond | Entire WAN dropped the request |
| A receives all Echo Replies yet TCP still times out | ICMP Echo worked in the sample | TCP is allowed through ACL/NAT and app is listening |

Only by matching sequences/timestamps across multiple points, interface drops, or policy logs can you isolate the **segment** or **mechanism** dropping packets. With MTR alone, report a **suspect zone** rather than naming one hop the root cause.

### Which Counters and Logs Help?

- **Link/interface:** CRC/FCS, input errors, output drops, queue tail drops, utilization, overruns, and flaps.
- **Router/switch:** forwarding ASIC drop reasons, CoPP/ICMP policer counters, ACL hits/drops, control-plane CPU.
- **Firewall/NAT:** session state, rule hits/drops, asymmetric routing, zone policies, and NAT mappings for the exact 5-tuple.
- **Host:** TCP retransmissions, socket errors, NIC stats, CPU, packet captures, and application logs.
- **Routing:** route tables, ECMP next hops, policy routing, VPN/tunnel state, BGP/OSPF or interface changes.

Counters usually accumulate since boot; take **two timestamped samples** to check growth rates, watching for counter resets or wraps. Rising ICMP CoPP drops during an MTR run **can explain missing hop replies**, not forwarding packet drops.

## 10. Scenario A — Hop 2 Shows 95% Loss, Target Shows 0%

**Hypothetical context:** the application at 203.0.113.80:443 works normally, yet an MTR report shows:

~~~text
Hop 1     192.0.2.1       Loss 0%   Snt 100
Hop 2     198.51.100.1    Loss 95%  Snt 100
Hop 3     198.51.100.9    Loss 0%   Snt 100
Destination 203.0.113.80  Loss 0%   Snt 100
~~~

**Symptom:** one hop answers only 5/100 probes; users report zero application errors.

**Hypotheses:** hop 2 enforces ICMP Time Exceeded rate-limiting/CoPP; hop 2's ICMP reply return path is filtered; or MTR probes are handled differently from transit forwarding. Check router/ISP counters if authorized and correlate TCP/HTTPS results to the target.

**Valid conclusion:** "Hop 2 missed 95% of probe replies in the sample; target had zero reply loss, so there is no evidence 95% of application data dropped at hop 2." Do not open a router replacement request from this line alone.

## 11. Scenario B — Hop 3 and Target Both Show Loss, TCP Retransmissions Rise

**Hypothetical context:** at peak hours, user VPN uploads slow down. MTR shows 0% loss at hops 1–2, ~8% at hop 3, and ~10% at the target; an application TCP flow exhibits retransmissions and falling throughput.

**Basis to investigate deeper:** timing of ICMP loss, TCP retransmissions, and peak load coincides; target measurements genuinely degrade. Still, **do not assume hop 3 itself is the drop point**. Each probe has its own return path; ECMP, ICMP rate limits, and the target host can produce differing percentages.

Verification steps:

1. Run MTR and TCP tests from **the same source, close in time**, logging VPN path, source IP, target, and protocol.
2. Check load/queue drops on uplinks before and after the suspect region; if needed, cross-test from a source on the other side of the WAN leg.
3. Capture on client and server or before/after the tunnel to identify missing requests/responses.
4. Inspect MTU/fragmentation, tunnel overhead, QoS/policing, errors/CRC, and two-way routes.
5. Only if queue-drop counters climb alongside retransmission rates and captures confirm packet loss across a segment can you identify the direct mechanism; root cause could be QoS design, oversubscription, or config changes, requiring further verification.

## 12. Scenario C — Traceroute Stops at Firewall, HTTPS Still Succeeds

**Hypothetical context:** default UDP traceroute produces:

~~~text
1  192.0.2.1         1 ms
2  198.51.100.1      7 ms
3  * * *
4  * * *
5  * * *
~~~

Meanwhile, `curl` to the HTTPS application returns **HTTP 200**, completing TCP connect and TLS.

**Observation:** UDP traceroute failed to receive needed replies from higher TTLs or the target. A firewall may filter UDP probes or returning ICMP while permitting TCP 443. Using TCP traceroute to 443 may reveal a different path.

**Do not conclude:** "Traffic to target breaks at hop 3." The HTTPS test shows the application flow establishes at test time. Other time/load-dependent faults could still exist, but do not use failed UDP traceroute to prove them.

## 13. Scenario D — Target Ping Loses Packets Yet TCP 443 Never Drops Connections

**Hypothetical context:** pinging a cloud server sees 40% Echo Reply timeouts; TCP 443 flows establish continuously, downloads remain steady, and load balancer logs show no errors.

**Possibilities:** the system caps ICMP Echo addressed to itself, cloud firewalls rate-limit ICMP, ICMP's return path differs from TCP's, or the target deprioritizes ICMP. Measure the application over a comparable long window and examine TCP stats/captures before interpreting ping.

**Appropriate conclusion:** "ICMP Echo to this IP is unreliable as the sole proxy for current HTTPS quality; no evidence the app loses 40% of packets." Rely on protocol-appropriate health checks and SLOs.

## 14. Scenario E — Target Loses Packets in Only One Direction

**Hypothetical context:** from branch A to DC, TCP uploads suffer heavy retransmissions while downloads to A are relatively smooth. A→DC ping/MTR shows target loss, whereas DC→A MTR shows completely different hops and loss.

The two tests **do not measure the exact same per-hop direction**: ICMP replies travel the return path, and networks may route asymmetrically. Still, the discrepancy offers a lead for upload QoS/policing, asymmetric routing, or transmit/receive interface faults.

Check TX/RX counters on each uplink, tunnels, A→DC and DC→A routes, and TCP SYN/SYN-ACK or data/ACK sequences at both ends. If clocks are unsynchronized, document clock skew when correlating. Never conclude the return path has zero loss solely from a 0%-loss DC→A MTR.

## 15. Decision Workflow Before Blaming a Hop

~~~mermaid
flowchart TD
    A["See asterisks or Loss% at hop N"] --> B{"Does target reply in the same run?"}
    B -->|Yes, nearly completely| C["Prioritize hypothesis: hop limits ICMP replies"]
    B -->|Target also loses replies| D["Confirm end-to-end fault via multiple tests"]
    B -->|Target blocks ICMP| E["Use TCP/TLS/HTTP and application logs"]
    C --> F["Check CoPP/ACL/rate-limit, probe type, return path"]
    D --> G["Compare source/target, load, two-way paths, ECMP, captures/counters"]
    E --> H["Evaluate SLA/SLO on the application flow"]
    F --> I["Document conclusion with evidence limits"]
    G --> I
    H --> I
~~~

When a real fault appears, record in the ticket:

1. **User symptoms:** exact failing action, failure rate, timestamp, scope.
2. **End-to-end results:** ping to target (if ICMP allowed), TCP connect, TLS/HTTP, application loss/retransmissions.
3. **Per-hop results:** tool/version, probe type, TTL, source IP, target IP/hostname, sample count, RTT/loss, and timestamps.
4. **Two-way routing:** route lookups, gateways, tunnels/VPNs, ECMP, alternative probe traceroutes if authorized.
5. **Network evidence:** drop/error counters, CoPP, ACL/flow logs, source–target captures, and both sides of the suspect segment if available.
6. **Layered conclusion:** observations; proven direct mechanism; root cause only when logs/configs/history are clear.
7. **Remediation plan:** approved change, rollback, and before/after tests under equivalent conditions.

### Writing a Responsible Conclusion

| Misleading Statement | Evidence-Based Statement |
| --- | --- |
| "Router hop 5 drops 90% of packets." | "90/100 TTL-limited probes at hop 5 lacked ICMP replies; target answered 100/100." |
| "Server access is blocked at hop 3." | "UDP traceroute received no replies from TTL 3 onward; TCP 443 connected and HTTPS returned 200." |
| "Hop 4 pings 200 ms so it adds 200 ms to the network." | "Hop 4's ICMP reply RTT was 200 ms; target RTT was ~25 ms in the same run." |
| "MTR shows the ISP router causes loss." | "Target loss and TCP retransmissions coincide; segment past hop N needs queue/interface and capture checks." |
| "Cannot ping IP means the host is dead." | "ICMP Echo received no reply; check TCP/TLS/HTTP, ICMP policy, and host services." |

## 16. Self-Practice Exercises

### Exercise 1 — One Hop 100% Loss

MTR to server B shows: hop 1 loss 0%, hop 2 loss 100%, hop 3 loss 0%, target loss 0%. The HTTP application works normally. Can you say the hop 2 router drops all traffic?

**Suggested answer:** no. Hop 2 did not reply to TTL-expired probes in the sample, yet higher-TTL probes and application traffic can still traverse it. Check CoPP/ACL/ICMP return path if monitoring this hop matters; never equate 100% hop loss with 100% forwarding loss.

### Exercise 2 — Target Loss Rises During Peak Hours

Ping to target sends 50 packets and receives 45. MTR hop 4 loses 12%, target loses 10%; TCP uploads show retransmissions and WAN uplink queue drops rise. State one testable observation and two follow-up measurements.

**Hint:** **5/50 Echo Requests received no reply**, and the app is also impacted, warranting end-to-end investigation. Measurements: source–target captures to see whether requests or replies are lost; check queue/drop counters on both ends of the WAN concurrently. Insufficient evidence to conclude hop 4 is the sole cause of drops.

### Exercise 3 — UDP Traceroute Fails Yet HTTPS Works

UDP traceroute ends in asterisks while `curl` to the same service returns HTTP 200. Explain why the results do not contradict.

**Hint:** probe types differ: Linux traceroute often uses high-port UDP, whereas HTTPS uses TCP 443. Firewalls/ACLs may drop probes or ICMP Time Exceeded while permitting TCP 443; hops may also rate-limit ICMP. Failed traceroute does not invalidate an observed HTTPS connection.

### Exercise 4 — High Intermediate RTT, Low Target RTT

Hop 3 RTT is 250 ms, hop 4 is 20 ms, target is 24 ms. Someone concludes "hop 3 adds 230 ms latency to the app." Comment?

**Hint:** invalid from existing data. RTT is measured to different devices along different return paths; a router may generate ICMP Time Exceeded slowly while forwarding fast. Check target RTT and TCP/app timings over time, comparing routes/ECMP before stating causes.

### Exercise 5 — Two-Ended Capture Reveals Drop Direction

Client A sends ICMP Echo seq 21. Server B's capture sees seq 21 arrive and B send Echo Reply; A's capture sees no Echo Reply. Can you conclude the request dropped before server B?

**Hint:** no. The request reached B. Assuming reliable captures, the reply likely dropped or was filtered on the return path after B sent it. Check intermediate captures, return route, ACLs, NAT, and ICMP policy; also verify A's capture did not drop packets under load.

### Exercise 6 — Sample Too Small

A single traceroute with three probes/TTL shows hop 6 missing 1/3 replies. An engineer writes "network loses 33% of packets" in an SLA report. Analyze the mistake.

**Hint:** three probes is too small a sample and targets ICMP replies from hop 6, not end-to-end application packets. Report the exact unit observed (1/3 hop replies), gather larger samples at the destination using the application protocol over an appropriate window, and never use this 33% as link SLA loss.

### Exercise 7 — ECMP and Path Changes

Each UDP traceroute shows different third hops, while TCP traceroute to 443 stays consistent. Zero packet loss at target. Do you need to fix routing immediately?

**Hint:** not yet. Flow hashing and ECMP can send port-varying UDP probes down different branches while TCP 443 hashes consistently. Record the 5-tuple, use a flow-consistent probe method if available, and inspect real flows; propose changes only when data-plane failure is proven.

## Key Takeaways

**Missing replies at intermediate hops do not equal packet loss forwarded to the destination.** Traceroute/MTR depend primarily on ICMP control replies that routers may filter, rate-limit, or handle at low priority; per-hop RTTs are not standalone link latencies. Conversely, missing replies at the destination are an end-to-end symptom for **the probe type used**, without pinpointing the drop location or TCP/HTTP error rate by themselves. A sound diagnostic workflow always correlates **target, protocol, direction, time window, sample size, routing, counters, captures, and application behavior** before stating a direct mechanism or root cause with appropriate confidence.
