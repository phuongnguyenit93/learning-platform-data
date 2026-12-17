# Comparing ICMP, UDP, and TCP Probing

## Learning Objectives

In the **ICMP and Path** chapter of the **NETWORK_TROUBLESHOOTING** module, the same network target might reply to ping, fail to show all hops on a UDP traceroute, yet open TCP/443 normally. These outcomes are not necessarily contradictory. They occur because ICMP, UDP, and TCP generate different packets, encounter different network policies, and expect different response types.

To diagnose accurately, engineers must know **what packet a probe sends, what reply it expects, where the tool measures from, and what limits apply when no reply arrives**. This lesson focuses on targeted probing, reading packets/logs, comparing all three probe types, and avoiding guesswork changes to routes, firewalls, or DNS.

After this lesson, you will be able to:

- Distinguish **ICMP Echo**, **UDP traceroute**, **ICMP traceroute**, and **TCP SYN traceroute**.
- Explain the roles of **TTL/Hop Limit**, **ICMP Time Exceeded**, **ICMP Destination Unreachable**, and **TCP SYN-ACK/RST**.
- Interpret outputs from `ping`, `traceroute`, `tracert`, `Test-NetConnection`, `nc`, and packet captures within their true scope.
- Understand why `* * *`, high RTT at a single hop, or blocked ICMP **does not by itself prove** application packets cannot pass.
- Design controlled comparison tests using the **same client, target IP, time window, protocol, port, and network path**, while accounting for ACLs, NAT, ECMP, and return paths.
- Write evidence-based conclusions to decide the next check across DNS, IP routing, TCP, TLS, or HTTP.

> **Rule:** `ping` and `traceroute` are path-observation tools, not health certificates for a service or proof that a route is broken. Always cross-check against the **real application's protocol and port**.

## 1. One Destination Service, Multiple Probe Types

Suppose an application needs an HTTPS connection to `api.example.test` on TCP/443. After confirming DNS returns IP `192.0.2.20` (a documentation address), an engineer can choose:

| Check Method | Probe Packet | Expected Reply at Target | What Can Be Observed |
| --- | --- | --- | --- |
| **ICMP Echo (ping)** | ICMPv4 Echo Request or ICMPv6 Echo Request | Echo Reply if permitted and host answers | ICMP Echo exchange reachability and round-trip time |
| **UDP Traceroute** | UDP datagram, usually to high destination ports varying per probe | Often ICMP Port Unreachable if port has no listener and packet is unfiltered | Routers returning Time Exceeded, and possible target detection via Port Unreachable |
| **ICMP Traceroute** | Echo Request with incrementing TTL/Hop Limit | Echo Reply at target if permitted | Routers returning Time Exceeded; target returning Echo Reply |
| **TCP Traceroute** | Usually TCP SYN to a chosen port, e.g., 443 | SYN-ACK if port accepts connections, or RST if refused | Time Exceeded path and sign that the target TCP port was reached |
| **TCP Connect Test** | TCP handshake to specific target/port | SYN-ACK then completed handshake on success | Ability to establish TCP connection; does not test TLS/HTTP |

**Key point:** a TCP **RST** reply from a target can be evidence that the TCP path to an endpoint or an RST-generating device works; it does not mean the port is open. An intermediate firewall or proxy can also emit RST or ICMP Unreachable, so verify the reply source and network topology before attributing it to the target server itself.

All three traceroute modes rely on **TTL/Hop Limit**; they differ mainly in the probe packet and how the final reply is recognized.

## 2. TTL, Hop Limit, and ICMP Reply Mechanics

### 2.1. TTL in IPv4

Every IPv4 packet carries a **Time To Live (TTL)** field. During forwarding, routers decrement TTL per IPv4 rules. When a packet's TTL expires before reaching the destination, the router typically drops it and may send **ICMP Time Exceeded** back to the source. `traceroute` sends probes with TTL starting at 1, then 2, 3… to elicit replies from progressively farther routers.

~~~text
Host A          Router R1           Router R2           Router R3           Host B
  |                 |                   |                   |                 |
  | -- TTL=1 ------>|                   |                   |                 |
  |<-- Time Exceeded|                   |                   |                 |
  |                 |                   |                   |                 |
  | -- TTL=2 -------------------------->|                   |                 |
  |<----------------- Time Exceeded ----|                   |                 |
  |                 |                   |                   |                 |
  | -- TTL=3 ---------------------------------------------->|                 |
  |<------------------------------------- Time Exceeded ----|                 |
  |                 |                   |                   |                 |
  | -- TTL=4 ---------------------------------------------------------------->|
  |<------------------------- Target reply per probe type --------------------|
~~~

In IPv4, **ICMP Time Exceeded** due to TTL expiry typically uses **Type 11, Code 0**. In IPv6, the equivalent mechanism uses **Hop Limit** and **ICMPv6 Time Exceeded**, usually **Type 3, Code 0** for hop limit exceeded in transit.

A router **may choose not to send** Time Exceeded due to filtering, rate limiting, control policy, or forwarding design. Thus, a missing hop in traceroute does not prove that router fails to forward traffic.

### 2.2. ICMP Time Exceeded vs. ICMP Echo Reply

- **Echo Reply** indicates a peer answered an Echo Request and the reply reached the measurement point.
- **Time Exceeded** indicates a network device processed a probe whose TTL/Hop Limit was insufficient to proceed and generated a notice.
- **Destination Unreachable** carries various types/codes: it may indicate an unserved UDP port, an unreachable network/host, or policy-denied traffic.
- **No reply** can stem from filtered probes, devices suppressing ICMP, blocked return ICMP, or an overly short tool timeout.

In IPv4, **Destination Unreachable, Port Unreachable** typically uses **Type 3, Code 3**. In IPv6, ICMPv6 **Destination Unreachable, Port Unreachable** is typically **Type 1, Code 4**. These messages mean something completely different from Echo Reply or Time Exceeded, and their arrival does not by itself prove an active UDP service on the target.

### 2.3. What Does Per-Hop RTT Measure?

A traceroute might display:

~~~text
1   1.1 ms    1.2 ms     1.3 ms
2   3.8 ms    4.1 ms     4.0 ms
3   96.0 ms   4.4 ms     5.2 ms
4   6.7 ms    7.1 ms     6.9 ms
5   8.0 ms    8.1 ms     8.3 ms
~~~

The RTT at hop 3 is the **round-trip time of the probe that elicited an ICMP notice from that hop**, not the one-way latency of R2→R3 nor the forwarding time of all packets through the router. Routers may process and rate-limit control-plane ICMP separately from data-plane forwarding. When later hops and the destination show normal RTT, **do not conclude hop 3 adds 90 ms to the entire path**.

Per-hop RTTs are also affected by **return paths**, which interface generates ICMP, queueing, CPU load, and probe scheduling. Never subtract hop N−1's RTT from hop N's RTT and treat the result as the exact latency of a physical link.

## 3. ICMP Echo: Convenient, Yet Unrepresentative of Every Service

### 3.1. What Does Ping Actually Check?

`ping` typically sends an ICMP Echo Request and awaits an Echo Reply. In IPv4, Echo Request and Echo Reply are **ICMP Type 8 and Type 0**. In IPv6, the pair is **ICMPv6 Type 128 and Type 129**.

Receiving an Echo Reply provides evidence that the Echo packet and reply traversed an eligible path during that test. **Do not infer** that any TCP port is open or that TLS/HTTP works.

Losing Echo Replies may mean:

- The host, gateway, or firewall **intentionally does not answer Echo**.
- ICMP is filtered or **rate-limited** by source, interface, or message type.
- The forward or return path has packet loss, routing issues, or NAT issues.
- The target address is wrong, the host is down, or DNS returned the wrong IP.
- The tool used IPv6 while the real service uses IPv4, or vice versa.

These are **hypotheses**, not conclusions.

### 3.2. Bounded Testing

Linux/macOS, against a verified IP address:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Three Echo Requests; timeout flag syntax varies by OS.
ping -c 3 192.0.2.20
~~~

Windows PowerShell or Command Prompt:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
ping -n 3 -w 1000 192.0.2.20
~~~

On Linux, to set a per-Echo wait timeout, `ping -c 3 -W 1 192.0.2.20` follows iputils syntax; do not assume macOS/BSD `ping` interprets `-W` identically to Linux.

Record **probes sent/received, packet loss, min/avg/max RTT, actual IP**, OS, timestamp, IPv4/IPv6 family, and VPN/route context. Do not leave continuous pings running indefinitely on a troubled link without clear justification and limits.

### 3.3. Pinging the Gateway Differs from Pinging the Application Target

Successfully pinging the default gateway only proves ICMP reachability to the gateway in that test; it does not ensure the path to the backend through routers, firewalls, VPNs, or the Internet works. Conversely, failing to ping a gateway because it suppresses ICMP **does not prove** the gateway fails to forward TCP.

When suspecting a TCP/443 application failure, test actual TCP/443 alongside ICMP Echo rather than stopping the investigation at a single ping.

## 4. UDP Traceroute: Why Firewalls Easily Skew It

### 4.1. Typical Operation

Many Unix/Linux `traceroute` implementations default to sending **UDP** to high destination ports, often starting near **33434**, with incrementing TTL. The port may increment across probes. When TTL expires, intermediate routers may emit **ICMP Time Exceeded**.

If a probe reaches the target on a UDP port with no listening application, the target may reply with **ICMP Port Unreachable**; many traceroute implementations treat this as the destination-reached signal and stop.

~~~text
Source A                Router R1          Router R2              Target B
  | UDP dport 33434 TTL1 -->|
  |<--------- Time Exceeded |
  | UDP dport 33435 TTL2 ----------------->|
  |<------------------------ Time Exceeded |
  | UDP dport 33436 TTL3 ----------------------------------->|
  |<------------------------------------- Port Unreachable --|
~~~

**Caution:** UDP port rules and target handling vary by tool, OS, and flags; do not assume every UDP traceroute uses a fixed port.

### 4.2. When Does UDP Traceroute Fail to Reach the End?

- A firewall or ACL blocks the **high UDP destination ports** traceroute uses, while permitting TCP/443.
- Routers or the target suppress or block ICMP Time Exceeded and Port Unreachable replies.
- NAT/middleboxes alter flow fields so replies cannot be matched to probes.
- ECMP/load balancing picks different paths for probes with different UDP ports.
- The return path from routers/target is filtered, or outbound ICMP is rate-limited.
- The target runs a real UDP service on that port or handles UDP silently, producing no Port Unreachable even though packets arrived.

**A UDP traceroute stopping at hop 8 does not prove hop 8 or hop 9 is broken.** It only proves the tool did not receive the expected replies beyond that position under those test settings.

## 5. ICMP Traceroute: How Reading It Differs from Ping and UDP

An ICMP traceroute typically sends **ICMP Echo Requests** with TTL 1, 2, 3… The target may reply with **Echo Reply**, while intermediate routers may reply with **Time Exceeded**.

This differs from ping because normal ping sets TTL high enough to **head straight for the destination**, whereas traceroute intentionally lowers TTL to probe hops.

On Windows, `tracert` traditionally uses **ICMP Echo Requests** to trace paths. On Linux, ICMP mode can be selected with `traceroute -I` if supported by the build.

### 5.1. Strengths and Limitations

- ICMP traceroute may progress farther than UDP traceroute if network policy allows Echo while blocking high UDP ports.
- It may fail to show the destination if the target blocks Echo Reply even while a TCP service works.
- ICMP Time Exceeded at intermediate routers can still be rate-limited or filtered independently of Echo Reply.
- Differences between ICMP and UDP paths may reflect firewalls or **protocol/flow-based ECMP hashing**, not actual routing config changes.

When comparing ICMP traceroute with UDP traceroute, measure **the same IP, source, and nearby timestamps**, recording tool and probes per hop. Never compare ICMP to hostname A against UDP to a different DNS-returned IP from another time and blame the protocol.

## 6. TCP Traceroute: Closer to Application Flows, Still Not Enough

Where supported, TCP traceroute can send **TCP SYN** to a specific application port, such as TCP/443. This tests a path subject to network policies closer to HTTPS traffic than high-port UDP or ICMP Echo.

If SYN reaches the endpoint and the port is allowed, the source may receive **SYN-ACK**. If the port is refused, it may receive **RST**. A firewall or proxy can also synthesize replies on behalf of the real destination; read results alongside topology and source addresses.

**Do not confuse:** receiving SYN-ACK in TCP traceroute **does not prove** a complete TCP session, TLS handshake, or HTTP request works. Checking the real service requires a separate TCP connect or HTTPS test.

### 6.1. Scenarios Requiring Attention

| TCP Traceroute Signal | Possible Meaning | Limitation |
| --- | --- | --- |
| SYN-ACK from appropriate endpoint | TCP SYN reached a listening peer; SYN-ACK return path works | Does not show how the app handles TLS/HTTP |
| RST | A device refused the connection or port is closed | RST may come from firewall/middlebox, not necessarily the server |
| No response | Probe or reply may be filtered/lost, timeout | Does not pinpoint the exact failing hop |
| Some hops omit Time Exceeded yet end gets SYN-ACK | TCP data forwarding works across those hops | Silent hops do not prove failure |
| Differs from ICMP/UDP traceroute | Policies or flow paths differ | Does not prove a routing change |

In networks with SYN proxies, load balancers, or NAT, the TCP handshake may terminate at an intermediate device. Therefore, **the actual destination IP the application connects to** and intermediate device behavior must be known.

## 7. Comparison Command Suite on Linux

This example uses **documentation IP 192.0.2.20** solely to illustrate syntax. On real systems, substitute a verified IP you are authorized to test. Some TCP/ICMP traceroute modes may require elevated privileges or may not be installed.

### 7.1. Three Probe Types to the Same Target

~~~bash
# Measurement timestamp
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# ICMP Echo to target (three packets)
ping -c 3 192.0.2.20

# Default UDP traceroute per Linux traceroute build
# -n: skip DNS reverse lookup for hop IPs
# -m: max hops; -w: wait timeout; -q: one probe/hop
traceroute -n -m 16 -w 1 -q 1 192.0.2.20

# ICMP Echo traceroute (if supported)
traceroute -I -n -m 16 -w 1 -q 1 192.0.2.20

# TCP SYN traceroute to port 443 (if supported)
traceroute -T -p 443 -n -m 16 -w 1 -q 1 192.0.2.20
~~~

**Compatibility note:** flags `-I`, `-T`, `-p`, `-q`, `-m`, and `-w` in the example reflect common Linux `traceroute` usage. BSD/macOS builds or alternative traceroute tools may not support the same syntax or TCP mode. Check the installed binary's help and record its version before interpreting results. Do not install packages or escalate privileges on production hosts just to run an unapproved test.

`-n` prevents slow or failing reverse-DNS lookups from cluttering path observation. To identify routers, run controlled lookups separately; hostnames shown in traceroute do not prove ownership of a hop.

### 7.2. Testing the Real TCP Port

~~~bash
# Brief-timeout TCP connect test to 443
nc -vz -w 3 192.0.2.20 443
~~~

If the application uses HTTPS by hostname, test **the exact hostname/SNI** with a safe read request so you do not inadvertently trigger certificate name mismatch errors:

~~~bash
# Illustrative example only; replace hostname with an authorized endpoint.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

If DNS returns multiple IPs, record the actual `remote_ip`. An `nc` result to one IP may differ from cURL using a hostname pointing to another IP. cURL timings are **cumulative timestamps** from request start, not independent phase durations; good TCP connect does not guarantee TLS/HTTP success. Avoid `--insecure` to mask TLS errors.

## 8. Windows Command Suite and Limitations

Traditional Windows `tracert` probes with **ICMP Echo** and incrementing TTL. Illustrative commands:

~~~powershell
# UTC timestamp
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Three ICMP Echo Requests, 1-second timeout per request
ping -n 3 -w 1000 192.0.2.20

# ICMP tracert, skip reverse DNS, max 16 hops and 1-second wait/hop
tracert -d -h 16 -w 1000 192.0.2.20

# Real TCP connectivity to port 443
Test-NetConnection -ComputerName "192.0.2.20" -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port 443` checks TCP to a single port and is **not equivalent** to a TTL-stepped TCP traceroute. Windows `tracert` likewise does not turn into UDP/TCP traceroute when given a port. If TCP/UDP traceroute is needed on Windows, use an organization-approved tool and verify how it crafts probes; never download random binaries onto operational hosts.

**Do not conclude:** `TcpTestSucceeded: True` means the web service is healthy. It means TCP connectivity succeeded in that test, whereas TLS, HTTP status, and application output must be checked separately.

## 9. Reading Asterisks, Final Hops, and Asymmetric Paths

### 9.1. `* * *` Does Not Mean "Broken Router"

Illustrative example with three probes per hop:

~~~text
 1  192.0.2.1       1.0 ms   1.1 ms   1.0 ms
 2  198.51.100.1    3.0 ms   3.2 ms   3.1 ms
 3  *               *        *
 4  203.0.113.9     8.0 ms   8.1 ms   8.0 ms
 5  192.0.2.20     10.0 ms  10.2 ms   9.9 ms
~~~

Hop 3 did not answer probes, yet later hops and the destination responded. This is clear evidence that **not seeing Time Exceeded from hop 3 does not prove traffic is blocked at hop 3**.

Common causes include:

- Router suppresses ICMP Time Exceeded or rate-limits ICMP generation.
- ICMP replies cannot return to the client along the reverse path.
- Firewall filters probes/replies while still forwarding application packets.
- Traceroute spreads probes across different ECMP branches.
- Certain devices/segments do not expose IP hops as expected due to tunneling/MPLS/overlay technologies.

### 9.2. If Every Hop from Hop N Onward Shows Asterisks

Still **insufficient** to prove hop N drops data packets. Possibilities:

1. All downstream routers/target filter Time Exceeded/Echo/Port Unreachable.
2. The probe type is blocked by an ACL while TCP/443 passes.
3. The ICMP return path is filtered elsewhere.
4. The tool's max TTL/hop limit was reached or timeout is too short.
5. The target address does not reply or has no actual route.

Next tests should be **TCP/443 to the exact target**, traceroute with another probe mode, firewall/router logs, or two-ended captures when needed. Do not immediately ask to replace the router at the last numbered hop.

### 9.3. Forward and Return Paths Can Differ

Traceroute observes replies returning to the source; the **outbound path of probes to the target and the return path of ICMP** can differ. The Internet, enterprise VPNs, multi-homed WANs, and asymmetric routing mean one-way paths or hop RTTs cannot be deduced reliably from a single traceroute.

When investigating a one-way issue, coordinate tests from both ends/authorized network points and check actual routing logs, avoiding reading an A→B traceroute as a mandatory map for B→A.

### 9.4. ECMP and Changing Probe Fields

**Equal-Cost Multi-Path (ECMP)** typically selects next hops by hashing flow fields such as source/destination IP, protocol, and ports. Default UDP traceroute may **vary destination ports across probes**, hashing each probe onto a different branch. Thus, two traceroutes to the same target using different protocols or ports **can show different paths** without any routing change.

Tools such as Paris traceroute try to keep flow identifiers consistent to reduce ECMP artifacts, subject to tool support and limits. In real investigations, record probe type, port, source address, and hash-affecting fields, then check routing logs before calling it a "route flap."

## 10. Choosing the Lowest-Impact, Highest-Value Test

| Question Needing an Answer | First Often-Useful Test | Why |
| --- | --- | --- |
| Does the target answer Echo Requests? | 2–3 bounded `ping` packets | Low-overhead ICMP Echo check |
| Do hops generate Time Exceeded for a probe type? | Hop/probe-limited `traceroute` | Observes intermediate replies; does not measure all data traffic |
| Are UDP probes blocked differently from ICMP? | UDP traceroute vs. ICMP traceroute to same IP | Distinguishes protocol/ACL effects |
| Does the network allow the app's TCP/443? | TCP probe/connect to port 443 | Closer to real traffic than ICMP Echo |
| TCP works, why does HTTPS still fail? | cURL/HTTPS with exact hostname and gateway logs | Checks TLS, HTTP, and backend |
| Why is traceroute missing hops? | Read ACL/router control plane, bounded capture | Separates missing ICMP replies from true flow loss |
| Path differs between two runs? | Compare source/destination/protocol/port/ECMP and time | Prevents claiming route changes from differing probe hashes |

**Do not run the full command suite by default for every incident.** Identify the hypotheses to separate and pick the test creating the least load. On an overloaded service, high-hop, multi-flow, or continuous probing adds noise and consumes resources; reduce probe count, max TTL, and duration.

## 11. Packet Capture: Inspecting Real Probe Packets and Replies

When tool output remains ambiguous, a brief packet capture shows **whether outbound packets left the client and what kind of reply returned**. Capture on the exact authorized interface with tight time/packet limits. IP addresses in examples are documentation addresses.

### 11.1. Bounded Capture on Linux

~~~bash
# Example: max 15 seconds or 150 packets, relevant probe protocols only.
# Confirm enp3s0 is the active interface and authorized for capture.
sudo timeout 15 tcpdump -ni enp3s0 -c 150 -s 160 \
  'icmp or icmp6 or (host 192.0.2.20 and (tcp or udp))'
~~~

**Note:** this filter can still capture other TCP/UDP sessions or unrelated ICMP packets on the interface, not only one application. Tighten address/port filters per situation if stricter isolation is needed. Never run unbounded payload captures or full-path debugs during incidents. Protect IPs/MACs, hostnames, and identifiable data in pcaps per organizational policy.

### 11.2. Correlating Replies to Probes

Illustrative example:

~~~text
02:00:00.000 A -> B: UDP dst 33434 TTL=1
02:00:00.004 R1 -> A: ICMP Time Exceeded (quotes UDP probe)

02:00:00.100 A -> B: UDP dst 33435 TTL=2
02:00:00.107 R2 -> A: ICMP Time Exceeded (quotes UDP probe)

02:00:00.200 A -> B: UDP dst 33436 TTL=3
02:00:00.212 B -> A: ICMP Destination Unreachable, Port Unreachable
~~~

ICMP Errors usually embed the start of the offending packet so the sender can match replies to probes. Match **source/destination IP, protocol, port, TTL, and timestamp**; NAT or middleboxes can alter these fields. Never pair replies solely by close timestamps when multiple probes run concurrently.

### 11.3. When Only Half the Flow Is Visible

| Client Capture | Router or Target Capture/Log | Reasonable Inference |
| --- | --- | --- |
| Probe leaves A, no reply seen | Router receives probe and sends ICMP | Suspect return path/ACL/capture point; does not prove router failed to forward |
| Probe leaves A, no reply seen | Router does not receive probe | Suspect fault ahead of router or wrong source/interface; measure closer |
| TCP SYN leaves A, SYN-ACK returns to A | Connection acceptance reply to SYN along tested path | Does not prove TLS or HTTP |
| TCP SYN leaves A, RST returns to A | A peer rejected the connection | Verify RST sender, port/service, and policy |
| ICMP traceroute gets no reply, TCP traceroute does | Probe protocols face different policies/flows | Do not call it "ICMP network down" without checking ACLs/logs |
| UDP probe reaches target, no ICMP Port Unreachable | Target may ignore UDP or ICMP is filtered | Do not conclude UDP packets failed to arrive |

**Single-sided captures have limits.** To pinpoint where packets drop, aim for two-ended captures or add firewall/router logs, accounting for asymmetric return paths and sampled logging.

## 12. Common Misinterpretations

### 12.1. "Ping Timed Out So the Server Is Dead"

Incorrect. The server may block ICMP Echo while still returning HTTP 200 over TCP/443. Stronger evidence: "At time T, ICMP Echo from A received no reply; TCP/443 and HTTPS from the same A to B succeeded."

### 12.2. "Traceroute Shows One Hop at 150 ms So That Link Causes Lag"

Insufficient. RTT of an ICMP Time Exceeded may reflect control-plane policing, while subsequent hops show low RTT and the data path suffers no matching delay. Track destination RTT/loss over time, real traffic, interface errors, and logs.

### 12.3. "UDP Traceroute Stopped While TCP Traceroute Reached Target, So the Router Blocks All UDP"

Unproven. High UDP destination ports may be denied, the target may not return Port Unreachable, or ICMP replies may be filtered. Test the **real UDP service** (if one exists) on its exact port and inspect both ends; do not extrapolate from high-port UDP traceroute to DNS UDP/53 or QUIC UDP/443.

### 12.4. "TCP Traceroute Succeeded Means HTTPS Is Fine"

Incorrect. TCP SYN-ACK only confirms part of the TCP path. TLS certificate/SNI, HTTP Host, status codes, reverse proxies, and backends are separate layers that must be checked.

### 12.5. "Traceroute A Differs from B Means Routing Changed"

Not necessarily. Different DNS-selected destination IPs, VPN/proxy, protocol/port ECMP hashing, return-path asymmetry, or differing load windows all alter results. Conclude a routing change only after checking route tables, devices, and appropriate logs.

### 12.6. "Blocking All ICMP for Security Never Affects Applications"

Not always true. Certain ICMP/ICMPv6 Errors carry critical data for **Path MTU Discovery**, such as IPv4 ICMP Fragmentation Needed or IPv6 ICMPv6 Packet Too Big. Blanket blocking can cause small packets to pass while large packets or application connections hang. Separate ICMP Echo from essential ICMP errors and apply policy by design rather than disabling all ICMP.

## 13. Four Guided Scoping Scenarios

### Scenario A — ICMP Unresponsive, TCP/443 Works

**Symptom:** user reports unable to ping an HTTPS endpoint and assumes the server is down.

Illustrative data:

~~~text
ICMP Echo (3 probes): 100% no Echo Reply
TCP/443 connection: succeeded
HTTPS GET /health: HTTP 200, total 0.180s
~~~

**Observation:** from the specific measurement point, ICMP Echo receives no reply, yet TCP connectivity and HTTPS response succeed. **Appropriate conclusion:** failed ping cannot be used as proof the server is dead during the measurement window. Policy may block Echo or limit replies; finding out why requires reading firewall/router/server configs/logs.

**Do not** conclude every HTTPS endpoint is healthy or that user errors at other times do not exist. The measurement applies strictly to the tested endpoint, timestamp, IP, and path.

### Scenario B — UDP Traceroute Stops at Hop 6, TCP Traceroute Reaches Target

**Illustrative data:**

~~~text
UDP traceroute: Time Exceeded through hop 6; all * afterward
TCP SYN traceroute to 192.0.2.20:443: subsequent hops appear and reach target
HTTPS via cURL with same IP/SNI: HTTP 200
~~~

**Interpretation:** the network permitted TCP/443 during that test; UDP traceroute not showing the target aligns with probe/ICMP handling differences. **Do not yet conclude:** a router at hop 6 drops all UDP, or that UDP and TCP definitely share the exact same path.

**Next test if the app uses UDP:** test **the actual UDP application and port**, inspect firewall/target logs; if the HTTPS app uses TCP, retain the TCP/HTTPS evidence and avoid demanding unnecessary changes to UDP traceroute.

### Scenario C — Unusually High RTT at One Router While Target Is Stable

~~~text
Hop 1: 1 ms
Hop 2: 4 ms
Hop 3: 140 ms
Hop 4: 8 ms
Hop 5 (target): 9 ms
TCP/443 to target: stable
~~~

**Observation:** ICMP from hop 3 replies slower than other hops, yet the target has lower RTT. **Hypothesis:** the router deprioritizes or rate-limits Time Exceeded; gather more samples and logs if an actual impact exists.

**Do not:** subtract 140−4 and claim segment hop 2→3 adds 136 ms to the application. If users experience high latency, measure end-to-end latency/loss over time with TCP/HTTPS and network device metrics.

### Scenario D — Traceroute Shows Many Asterisks, HTTP 504

**Symptom:** an API intermittently returns 504; external traceroute shows many unresponsive hops.

**Observations to record:** TCP connect time, TLS time, HTTP status, TTFB/total from cURL; request ID; concurrent gateway/upstream logs; which traceroute probe mode and target IP were used. HTTP 504 is an **HTTP response from a gateway/proxy component** in the test path, not proof that missing traceroute hops caused it.

**Useful tests:** compare client/gateway/backend timeouts, upstream response times, and bounded packet captures if TCP resets/timeouts appear. Do not raise timeouts or alter routes merely because of `*`.

### Scenario E — Two Traceroutes Take Two ECMP Branches

Two UDP traceroutes to the same IP show different hops despite no routing configuration event. Each probe uses different source/destination ports per the tool.

**Hypothesis:** ECMP hashing sends probes down different branches. **Verification:** log per-probe 5-tuples/ports, inspect next-hop/routing and device logs, or use a test maintaining flow identifiers if supported. Do not claim "route flap" solely from two differing outputs.

### Scenario F — UDP Application Silent While TCP Probe Gets RST

You send UDP to a port without a service and get no reply; TCP to the same port number returns RST.

**Interpretation:** UDP requires no handshake and many devices drop silently, whereas TCP uses reset when refused. These two observations **do not** prove UDP networking is broken or that a TCP service is running. When testing DNS UDP/53, use real DNS queries/responses to the same resolver rather than arbitrary UDP probes.

## 14. Evidence Collection Template for Fair Comparisons

~~~text
Incident ID / collector:
UTC timestamp and failure window:
Vantage point: client/VM/container, interface, source IP, VLAN/VPN:
Target host and actual IP after DNS; IPv4 or IPv6:
Application protocol: TCP, UDP, ICMP; service port:
Known proxy/NAT/load balancer path:
Test 1: ICMP Echo (packet count, loss, RTT, stderr):
Test 2: UDP traceroute (dest port, hops, probes/hop, timeout):
Test 3: ICMP traceroute (hops, timeout, target outcome):
Test 4: TCP traceroute (dest port, SYN-ACK/RST/timeout):
Real TCP/HTTPS/UDP service test: command, exit code, status, timings:
Non-responding hops where later hops still reply:
ACL/firewall events, ICMP rate limits, ECMP/route policy:
Client/router/server packet capture, time window, and filter:
Observations E1/E2/E3 with sources:
Hypotheses H1/H2; potential falsifying results:
Authorized changes (if any), pre-change config, rollback:
Conclusion scoped to vantage point/protocol/port/time window:
~~~

Example conclusion:

> At 02:10 UTC, ICMP Echo from client A to IP B received no reply; UDP traceroute also missed the final hops. However, from the exact same client A, TCP/443 to B completed its handshake and HTTPS GET returned HTTP 200. Current evidence does not support the hypothesis of a total HTTPS service outage; check ICMP/UDP policy separately if operationally required, and do not modify HTTPS routing based solely on traceroute.

The strength of a report lies in **tracing cleanly from conclusion back to measurements**, not pasting endless lines of raw output.

## 15. Self-Assessment Exercises with Answers

### Exercise 1 — Unresponsive Hop

Traceroute shows hop 3 as `* * *` while hops 4, 5, and the target return normal RTTs. Can you conclude the hop 3 router drops traffic?

**Answer:** no. It may simply not send or not be permitted to send ICMP Time Exceeded. Forwarding across that segment can still work; check real service results and logs/captures if investigating a fault.

### Exercise 2 — Ping Fails, TCP Still Connects

From the same client and target IP, ICMP Echo times out while TCP/443 completes its handshake. Which statement is most accurate?

**Answer:** "ICMP Echo received no reply in the test, yet TCP/443 can establish a connection." Insufficient to prove why ICMP was blocked; also does not guarantee TLS/HTTP succeeds.

### Exercise 3 — UDP Traceroute vs. TCP Traceroute

UDP traceroute to high ports stops at hop 7; TCP SYN traceroute to 443 reaches the target. Is there enough basis to conclude a firewall blocks UDP/53?

**Answer:** no. Traceroute's UDP ports and DNS/53 differ, and policies may differ. To investigate DNS, run a DNS UDP/53 query to an authorized resolver and compare request/response packets.

### Exercise 4 — ICMP RTT at an Intermediate Hop

Hop 5 shows 100 ms RTT, while hop 6 and the target show only 15 ms. Should you say the hop 4→5 link adds 85 ms of delay?

**Answer:** no. RTT measures the hop's ICMP reply, not individual link latency; control-plane policing/rate-limiting and return paths can differ. Inspect end-to-end latency and forward-plane metrics if needed.

### Exercise 5 — RST on TCP Port 443

TCP SYN receives an immediate RST. Can you say the HTTPS application server is up and running?

**Answer:** no. Some device refused the connection; the RST may not even come from the real server. Check source IP, firewall/NAT/load balancer, listening port, and logs. For HTTP, verify TCP connect, TLS, and HTTP.

### Exercise 6 — Disconnections Only on Large Packets

Small packets and some TCP handshakes succeed, yet large payload transfers hang. Could blocking all ICMP be related?

**Answer:** possibly. If Path MTU Discovery requires ICMP Fragmentation Needed (IPv4) or ICMPv6 Packet Too Big and those are filtered, connections may fail to discover the right MTU. Inspect PMTU, MTU, required ICMP Errors, and packet captures; do not open all ICMP indiscriminately, nor block all of it.

### Exercise 7 — Path Changes Between Two Measurements

Two traceroutes to the same target IP show different hops, but probes differed in source port and timestamp. Can you declare the route table changed?

**Answer:** not yet. ECMP hashing, NAT, policies, and different return paths can yield different outputs. Record the 5-tuple and check concurrent logs/route tables before concluding routing configuration changed.

### Exercise 8 — DNS, Ping, and HTTP

`dig` returns IP A, pinging the hostname fails, yet `curl` by hostname connects to IP B and returns HTTP 200. What should you do?

**Answer:** first record the **actual destination IPs** used by both tests. DNS may return multiple A/AAAA records, and systems may pick different addresses across IPv4/IPv6 or load balancing; comparing two tests hitting different targets cannot prove ICMP and TCP behave differently on one IP. Only then run controlled tests against the same IP/path.

## 16. Pre-Conclusion Checklist for Path Failures

- [ ] Recorded vantage point, UTC timestamp, source/destination IPs, IPv4/IPv6, interface, VPN/NAT/proxy, and target service.
- [ ] Separated **ICMP Echo**, **UDP traceroute**, **ICMP traceroute**, **TCP traceroute**, and **real TCP connect**.
- [ ] Accounted for traceroute relying on TTL/Hop Limit and Time Exceeded without assuming routers always reply.
- [ ] Recorded protocol, destination port, timeout, probes/hop, max TTL, and tool version.
- [ ] Evaluated RST/SYN-ACK, ICMP Port Unreachable, Time Exceeded, and missing replies accurately.
- [ ] Avoided concluding a fault from one `* * *` hop or high intermediate-hop RTT when later hops/target still reply.
- [ ] Considered ACLs, ICMP rate limits, ECMP/hashing, NAT, proxies, tunneling, and asymmetric return paths.
- [ ] Verified the actual IP used by the application rather than conflating DNS/IPv4/IPv6 mismatches.
- [ ] Chose low-impact tests, bounded packet/hop counts, and avoided continuous path probing or bulk port scanning.
- [ ] When captures/logs were needed, matched probes and replies on the right interfaces while protecting sensitive data.
- [ ] Tested the **real application protocol/port** and proceeded through TLS/HTTP once TCP succeeded.
- [ ] Scoped conclusions to evidence, competing hypotheses, and next tests without altering routes/firewalls by guesswork.

**Lesson takeaway:** ICMP, UDP, and TCP probe different conditions along a path. Traceroute uses TTL/Hop Limit to elicit hop replies, yet a router omitting ICMP does not prove it fails to forward application flows. Comparing probe types against the **same endpoint and context**, inspecting packets/logs when needed, and verifying real TCP/TLS/HTTP or UDP services will pinpoint the true location and nature of an issue without guessing or making hasty configuration changes.
