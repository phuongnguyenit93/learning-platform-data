# Interpreting Unresponsive Hops Without Assuming a Broken Path

An engineer runs `traceroute` to an HTTPS service and sees `* * *` on the fourth line. They conclude: "The path is broken at router 4." Yet hops 5 and 6 still reply, and the application receives HTTP 200. So what does `* * *` mean? It only tells you **no matching reply was received from that hop within the timeout of the probes sent**. It **does not prove** the router stopped forwarding data packets.

This lesson belongs to the **ICMP and Path** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to read `ping`, `traceroute`, `tracert`, `tracepath`, and `mtr` outputs accurately; explain silent hops, abnormal latency, and intermediate loss using evidence; and then apply DNS, routing, TCP, TLS, HTTP, packet captures, and logs to isolate the failing segment. The overarching rule is **separating missing measurement replies from actual traffic forwarding failures**.

## 1. How Is a Hop in Traceroute Actually Measured?

In IPv4, each forwarding router decrements the **TTL (Time To Live)** field; in IPv6, the corresponding field is **Hop Limit**. When TTL/Hop Limit is no longer sufficient to forward further, the router typically drops the packet and *may* send an **ICMP Time Exceeded** message back to the source. `traceroute` exploits this by sending probes with incrementing TTLs.

~~~mermaid
flowchart LR
    C["Client"] --> R1["R1"] --> R2["R2"] --> R3["R3"] --> D["Server"]
    C -. "TTL=1" .-> R1
    R1 -. "ICMP Time Exceeded" .-> C
    C -. "TTL=2 (via R1)" .-> R2
    R2 -. "ICMP Time Exceeded" .-> C
    C -. "TTL=3 (via R1,R2)" .-> R3
    R3 -. "ICMP Time Exceeded" .-> C
~~~

Example (hypothetical figures, IPs, and device names):

~~~text
$ traceroute -n 203.0.113.20
traceroute to 203.0.113.20 (203.0.113.20), 30 hops max
 1  192.0.2.1      1.2 ms   1.3 ms   1.1 ms
 2  198.51.100.1   4.5 ms   4.6 ms   4.4 ms
 3  *              *        *
 4  198.51.100.9  10.2 ms  10.0 ms  10.1 ms
 5  203.0.113.20  12.8 ms  12.5 ms  12.7 ms
~~~

`192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are reserved for documentation; this is not a live network test. **Hop 3 did not reply**, yet probes with higher TTLs still received replies from farther points. Therefore, this output **does not prove** the path stops at hop 3.

### Key Points to Understand Correctly

- A **hop** is usually a router or TTL/Hop Limit processing point emitting a reply for a probe. Not every device on the path must appear as a line; tunnels, MPLS, Layer 2 switches, or topology-hiding policies alter what is displayed.
- **Three values on one line** typically represent three separate probes. They may differ in source/destination port or attributes causing ECMP to pick different branches. They are not guaranteed to be three measurements over one fixed path.
- **RTT** is the elapsed time from when the measuring host transmits the probe until it receives the corresponding reply. It includes the forward leg to the hop, router ICMP generation time, and the **return path**—not solely forwarding delay through that router.
- **`*`** simply means no valid reply arrived before timeout, not an official ICMP code meaning "cable cut."
- **Reaching the destination** is detected according to each method's convention: classic UDP traceroute expects ICMP Destination Unreachable/Port Unreachable; TCP traceroute expects SYN-ACK or RST; ICMP traceroute typically relies on Echo Reply. Never interpret one method's destination signal as another's.

## 2. Why Does a Router Forward Traffic Yet Fail to Answer Traceroute?

A router has two distinct jobs to separate:

1. **Data plane / forwarding plane:** forwards transit packets across the device using forwarding tables and policies.
2. **Control plane:** handles packets destined for the CPU or ICMP generation, maintains routing protocols, and handles management.

When a probe's TTL expires, the router may need to generate ICMP Time Exceeded. Generating ICMP can be rate-limited or skipped even while **forwarding packets whose TTL has not expired** continues normally.

| Reason a Hop Does Not Reply | What Happens | Clues to Distinguish |
| --- | --- | --- |
| **ICMP rate limiting** | Router caps how fast it sends Time Exceeded or Echo Reply | Hop replies intermittently; later hops/target remain healthy; rate-limit counters/logs if available |
| **Control-plane policing (CoPP/CPPr)** | Protects CPU by restricting router-generated ICMP | Only management/ICMP probes to the device are capped; transit traffic continues working |
| **ACL/firewall** | Blocks probes or returning ICMP in either forward or return direction | Changing probe protocol gives different results; logs/ACL counters or captures show the point |
| **Router suppresses ICMP Time Exceeded** | Policy/implementation does not send or answer that ICMP type | Downstream hops and application traffic continue working |
| **Asymmetric return path** | ICMP returns to source via a different route and gets dropped/filtered | Forward path to target works, yet ICMP back to client is missing; return-side captures/logs |
| **MPLS/tunnel/overlay** | TTL handling, ICMP tunneling, or path structure differs from plain IP diagrams | Hidden hops, unexpected reply source IPs, paths shifting by tunnel mode |
| **Device prioritizes forwarding over replying** | ICMP generation latency fluctuates under CPU load while forwarding stays normal | Per-hop RTT spikes without corresponding RTT rise at later hops/target |
| **Route change / ECMP** | Probes at different TTLs traverse different branches | Hops vary across runs, ports, or protocols; track 5-tuple |
| **Real forwarding failure** | Packets fail to reach part or all of the target | Loss/timeouts **at the destination and in application traffic**, backed by route, interface, and firewall evidence |

**Remember:** a hop may *not answer packets addressed to itself* or TTL-expired probes while *still forwarding transit packets*. Conversely, when the target is genuinely unreachable, do not dismiss every asterisk by saying "ICMP might be blocked." Additional measurements at the right target and protocol are needed.

## 3. Reading Three Common Asterisk Patterns Correctly

### 3.1. One Hop Shows `* * *` While Later Hops and Target Reply

~~~text
1  192.0.2.1       1 ms  1 ms  1 ms
2  198.51.100.1    4 ms  4 ms  4 ms
3  *               *     *
4  198.51.100.9    9 ms  9 ms 10 ms
5  203.0.113.20   12 ms 13 ms 12 ms
~~~

**What is confirmed:** at measurement time, probes whose TTL expired at hop 3 received no reply; probes reaching farther received replies. **What is unconfirmed:** that the hop 3 router drops application packets. Possibilities include ICMP rate-limiting, filtered replies, or hop suppression.

**Next step:** test real connectivity to the target, especially service TCP port and HTTP response time; if the application works and the target is stable, do not change routing merely because hop 3 is silent.

### 3.2. One Hop Shows Very High RTT While Later Hops Stay Low

~~~text
1  192.0.2.1       1 ms   1 ms   1 ms
2  198.51.100.1  300 ms 290 ms 310 ms
3  198.51.100.9    9 ms  10 ms   9 ms
4  203.0.113.20   12 ms  12 ms  13 ms
~~~

If hop 2 added significant **data-forwarding** delay during that measurement window, we would generally expect that added delay to also appear on packets reaching hop 3 and the destination. Seeing slow **ICMP generated by hop 2** while later hops answer fast suggests hop 2 deprioritizes generating/sending ICMP, or probes traversed different branches/return paths.

**Do not infer that a hop showing 300 ms RTT adds 300 ms to the application.** Compare RTT and loss at downstream hops, real TCP traffic, and multi-cycle samples; keep timing differences and ECMP in mind.

### 3.3. All `* * *` From Hop N Onward, Including Target

~~~text
1  192.0.2.1      1 ms  1 ms  1 ms
2  198.51.100.1   5 ms  5 ms  5 ms
3  *              *     *
4  *              *     *
5  *              *     *
...
~~~

This case **warrants investigation**, yet still does not prove the link broke at hop 3. The path may actually be failing, a router/filter from that segment onward may block probes/ICMP, or the target may not answer the probe type traceroute uses. The target could also lie beyond the command's max TTL limit.

**Discriminating tests:**

- Test TCP to the **exact service IP:port**; if HTTP succeeds or the TCP handshake completes, the transaction path still works even though traceroute never showed the target.
- Compare UDP, ICMP, and TCP traceroutes where permitted by access and network policy; clearly log the **method** used.
- From an authorized host near the target, check whether the server receives probes or SYNs; use segment captures/logs to find where packets stop.
- Inspect routing, ACLs, firewalls, NAT, and network logs; if application packets also fail, evidence from the last replying hop alone is **insufficient** to identify the first broken device.

## 4. An Asterisk Does Not Equal Application Packet Loss

`mtr` displays a `Loss%` figure per hop. This number is easily mistaken for the percentage of packets **forwarded through that hop** that were dropped. In reality, it primarily describes whether **probes targeting that hop received their ICMP/corresponding replies** during the measurement window.

Hypothetical `mtr` example:

~~~text
HOST: laptop             Loss%  Snt  Last  Avg  Best  Wrst
 1. 192.0.2.1             0.0%   20   1.0  1.1   0.8   2.0
 2. 198.51.100.1         65.0%   20   4.0  4.5   3.8   7.0
 3. 198.51.100.9          0.0%   20   9.0  9.2   8.5  11.0
 4. 203.0.113.20          0.0%   20  13.0 13.2  12.0  15.0
~~~

**Accurate reading:** hop 2 answered only part of the probes aimed at hop 2; hop 3 and the destination answered all probes aimed at them. The data **does not support** concluding "65% of application packets drop while passing hop 2." The router may simply cap ICMP in its control plane.

If loss **begins at one hop and persists across every subsequent hop including the target**, it is **far more suspicious**, especially when repeatable and matched by application errors. Even then, you cannot assert that the first hop's loss percentage equals the path's packet loss rate: ICMP may be rate-limited differently, ECMP probes may diverge, or return paths may be filtered. Blaming a specific segment requires logs, counters, captures, or two-sided real tests.

| Observation in `mtr` | Grounded Conclusion | What to Check |
| --- | --- | --- |
| 80% loss at hop 4, 0% at hops 5–7 and target | Probes **to hop 4** were not fully answered | ICMP rate limit/control plane; no proof the app drops 80% of packets |
| High RTT at hop 4, normal at hop 5 and target | Hop 4's own reply time is high | CPU/control plane, return path, ECMP, probe timing |
| Loss starts at hop 4 through target; TCP/HTTP also fails | Genuine sign of path loss/disruption | Captures, interface drops, ACL/firewall, both path directions |
| 100% loss at target yet steady HTTP 200 | Target or network blocks that probe type; HTTP still responds | Check ICMP policy, probe type, actual HTTP route |
| Hop addresses change between runs | Possible ECMP, route shift, or different ICMP source IP | 5-tuple, route flap, Paris/flow-consistent traceroute if available |

**Sample size matters:** 1 timeout out of 3 probes is raw data, not a stable loss percentage. When comparing two time windows, keep the same caller source, target, probe mode, measurement interval, and comparable system load.

## 5. Traceroute Probe Modes Are Not Equivalent

Several tools share the goal of "showing the path" yet send different packets, leading firewalls, QoS, ECMP, and target hosts to treat them differently.

| Common Tool / Mode | Typical Probe | Target Detection | Limitations to Note |
| --- | --- | --- | --- |
| Default Linux `traceroute` (common builds) | UDP to high ports | ICMP Port Unreachable from target | Firewalls may block UDP / related ICMP |
| `traceroute -I` (if supported) | ICMP Echo Request | ICMP Echo Reply | ICMP Echo may be blocked/rate-limited |
| `traceroute -T -p 443` (if supported) | TCP SYN to TCP/443 | SYN-ACK/RST or matching reply | TCP 443 may be permitted while UDP probes are blocked |
| Windows `tracert` | ICMP Echo Request with incrementing TTL | Echo Reply and Time Exceeded | Syntax/timeouts differ from Linux; ICMP may be filtered |
| Linux `tracepath` | UDP probe per tool mechanics | Related ICMP/UDP errors | Useful for PMTU hints, does not prove all IP flows share the path |
| `mtr` | ICMP default on many builds; may support UDP/TCP | Multi-round per-TTL statistics | Hop `Loss%` reflects **probe replies**, not necessarily data loss |

Some versions and OSes use different defaults or omit flags above. **Check `--help`/man pages for the installed tool**, recording protocol, port, probe count, timeout, and privileges. Never interpret TCP traceroute output as if it were traditional ICMP Echo.

### Why Can TCP Traceroute Help with HTTPS Incidents?

Once DNS resolves the target IP, an application uses HTTPS over **TCP/443**, so `traceroute -T -p 443` often aligns closer to the transaction's network policies than high-port UDP. Still, TCP traceroute is not identical to an HTTPS session: source ports can differ, devices may hash ECMP by 5-tuple, TLS is not completed, and middleboxes may treat low-TTL TCP SYNs differently from regular application traffic.

For **HTTP/3 over QUIC/UDP 443**, TCP 443 likewise fails to represent the traffic type. Investigating QUIC issues requires checking UDP 443, UDP return paths, and HTTP client fallback to TCP/HTTP/2.

## 6. Running Layered Checks on Linux

Assume `203.0.113.20` is an **illustrative** service IP. Replace it with a verified IP you are authorized to measure; do not probe documentation IPs and treat timeouts as live outages.

~~~bash
# Inspect the route the OS intends to pick for the target IP:
ip route get 203.0.113.20

# Ping to check ICMP Echo only (if target permits):
ping -c 5 -W 2 203.0.113.20

# Numeric traceroute with bounded probes and timeout:
traceroute -n -q 3 -w 2 203.0.113.20

# Compare with ICMP traceroute if supported by the tool build:
traceroute -n -I -q 3 203.0.113.20

# Compare with TCP SYN traceroute to service port 443:
traceroute -n -T -p 443 -q 3 203.0.113.20

# Tracepath (if available), useful for observing path MTU clues:
tracepath -n 203.0.113.20
~~~

`-n` avoids reverse DNS lookups that slow down or confuse output. `-q` sets probes per TTL in `traceroute` builds supporting it. `-w` controls reply wait time and can be interpreted differently across versions. For full details, inspect `traceroute --help` on the local machine before drawing conclusions; BusyBox, other OS variants, or minimal containers may lack these flags.

### Periodic Sampling with `mtr`

~~~bash
# Example MTR in report mode; -c sets cycle count on common builds:
mtr -n -r -c 30 203.0.113.20

# If the build supports TCP mode and port selection:
mtr -n -r -c 30 --tcp --port 443 203.0.113.20
~~~

Avoid running `mtr` continuously at high rates or across broad target lists without authorization: heavy probing triggers ICMP rate limiting, adds measurement noise, and burdens routers. Verify the exact binary/version and stay within authorized scope.

### Testing Real TCP and HTTPS

~~~bash
# TCP connect (only when netcat supports these flags):
nc -vz -w 3 203.0.113.20 443

# If HTTPS connects by hostname, prefer testing the real URL:
curl -v --connect-timeout 5 --max-time 15 \
  https://app.example.com/health

# Print actual IP, HTTP code, and timing milestones:
curl -sS -o /dev/null \
  -w 'remote_ip=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s status=%{http_code}\n' \
  --connect-timeout 5 --max-time 15 \
  https://app.example.com/health
~~~

`app.example.com` is illustrative and must be replaced with a valid hostname; `nc` to an IP checks only TCP, not SNI/certificates or HTTP. `curl` may use proxies, pick IPv4/IPv6, hit CDNs per DNS policy, or reconnect, so record the **`remote_ip` and actual hostname**. `time_connect`, `time_appconnect`, and `time_starttransfer` are **timestamps from start**, not isolated durations per stage. An HTTP status emitted by a gateway/proxy does not guarantee the origin received the request.

## 7. Windows Practice and Key Differences

In PowerShell or Command Prompt:

~~~powershell
# Windows tracert defaults to ICMP Echo; -d disables reverse DNS lookup:
tracert -d -h 20 -w 2000 203.0.113.20

# Bounded ping to observe Echo Replies:
ping -n 10 203.0.113.20

# Test TCP to the exact application port:
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed

# When real curl.exe is available on Windows:
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.com/health
~~~

`-h 20` caps hops and `-w 2000` in Windows `tracert` is a **timeout in milliseconds**. `-w` in some Linux traceroutes behaves differently; never copy flags or units blindly from Windows to Linux. In Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`, so invoke `curl.exe` explicitly when using curl syntax.

`pathping` (on Windows builds that include it) combines path discovery with multi-round reply statistics; it takes longer and generates extra probes. Hop loss reported there still carries the same caveats as `mtr`, especially when later hops and the destination show zero loss.

## 8. Combining ICMP, Routing, TCP, and Packet Captures

Traceroute reporting a silent hop 4 is insufficient to pinpoint a faulty device. When the application genuinely fails to connect, expand observation along **client → intermediate devices → server → return path**.

~~~mermaid
flowchart TD
    A["Record source/dest IP, TCP/UDP port, failure timestamp"] --> B["Check DNS, route, proxy, IP family"]
    B --> C["Run ping/traceroute + TCP/TLS/HTTP to same target"]
    C --> D{"Do target or service respond validly?"}
    D -- "Yes" --> E["* does not prove broken path; evaluate ICMP/rate-limit/probe mode"]
    D -- "No" --> F["Trace real packets via captures/counters/logs hop by hop"]
    F --> G{"Packet enters device without leaving, with matching log/counter?"}
    G -- "Yes" --> H["Isolate drop: ACL, firewall, route, NAT, RPF, MTU..."]
    G -- "Not yet" --> I["Add vantage/control points; check return path and ECMP"]
~~~

### Bounded ICMP/TTL and TCP Capture on Linux

~~~bash
# Collect only a small sample of relevant ICMP and TCP/443 to a verified target:
sudo tcpdump -ni any -c 80 \
  'icmp or (host 203.0.113.20 and tcp port 443)'
~~~

Reference Wireshark display filters:

~~~text
icmp
icmp.type == 11
icmp.type == 3
icmpv6
tcp.port == 443
ip.ttl <= 3
~~~

`icmp.type == 11` is IPv4 **Time Exceeded**; `icmp.type == 3` is IPv4 **Destination Unreachable**, where **code** identifies specifics like port unreachable or administratively prohibited. In ICMPv6, **types differ from IPv4**—ICMPv6 Time Exceeded is type 3 and Destination Unreachable is type 1. Never read `icmpv6.type == 3` as if it were the same code as ICMPv4 type 3. `ip.ttl <= 3` illustrates filtering IPv4 by low TTL; it misses IPv6 (which uses Hop Limit) and cannot prove a router processed the packet if captured at the source.

When capturing ICMP Time Exceeded, the ICMP packet usually contains the start of the original packet so replies can be tied to probes. Match **source/destination IP, protocol, port or identifier, TTL, and timestamp**; an unrelated ICMP message around the same time is not proof for the probe under study. Inspect **inbound/outbound** packets on real interfaces, because `tcpdump -i any` has Layer 2/namespace limitations and may miss traffic under hardware offload or separate VRFs.

**Authorization and operational safety:** packet capture may require root/capabilities; capture strictly within authorized scope, limiting packet count and duration. Packet captures can contain metadata, internal addresses, or sensitive info; protect files and redact data before sharing. Never relax firewalls, disable CoPP protection, or enable excessive debugging just to make traceroute show every hop.

### What Can Be Concluded from ICMP Destination Unreachable?

ICMP Destination Unreachable can be emitted by the target host or an intermediate device with different reason codes. For instance:

- **Port unreachable** from the target host is a standard termination reply in classic UDP traceroute when probing a UDP port without a listener; this may indicate **destination reached**, not a network-wide outage.
- **Administratively prohibited** may indicate policy filtering on a device; verify the ICMP source IP, location, and ACL/firewall logs.
- **Network/host unreachable** may mean a router lacks a matching route or another condition; cross-check the actual path and destination.

Never rely on an ICMP message alone to pinpoint the faulty device if ICMP could have originated at another hop or been altered by NAT/tunnels.

## 9. Two-Way Traceroutes Can Differ Greatly

The **client → server** and **server → client** paths do not have to traverse the same routers. Traceroute displays ICMP replies returning to the probe host, so a hop can vanish simply because the **return path** is filtered or routed differently.

~~~text
TCP forward:    Client → R1 → R2 → R3 → Server
TCP return:     Server → R5 → R4 → Client
ICMP hop R2:    R2 ──────────→ (different return path/ACL) → Client
~~~

When the final destination remains reachable, there is no basis to alter routing merely because traceroutes from the two ends differ. If the application times out, inspect **actual packets matching the same 5-tuple**:

- Did the client send TCP SYN? Which interface and source IP?
- Did the server receive SYN and emit SYN-ACK?
- If the server emitted SYN-ACK yet the client never saw it, does the return path cross a stateful firewall, NAT, ACL, or a device blind to the forward leg?
- Does ECMP/PBR/VRF send traceroute probes along a different path than real TCP traffic?

**Reverse traceroute** from server back to client is still a separate measurement: it uses a different protocol, ports, source, and timing from the original session's SYN-ACK. It helps form hypotheses rather than proving the path of individual TCP packets.

## 10. Factors That Easily Shift or Hide Hops

### 10.1. ECMP and Changing 5-Tuples

Many routers split equal-cost traffic by hashing source/destination IP, protocol, and port fields. Classic UDP traceroute may change destination ports between probes, causing **each TTL to be measured along a different branch**. Output can show unfamiliar hops, skipped hops, or confusing sequences without any real routing loop.

Where a **Paris traceroute**-style tool or flow-consistent mode is available, it can reduce hash skew within tool limits. Even so, routes can still shift over time, return paths can differ, and devices may hash on other fields. When comparing flows, explicitly record protocol, source/destination ports, and IP family.

### 10.2. MPLS, GRE, IPsec, and Overlays

In MPLS or tunnels, TTL propagation/decrement, ICMP handling, and intermediate address visibility depend on deployment design. Underlay nodes may stay invisible, reply with unfamiliar addresses, or collapse into fewer hops. A short trace **does not prove** the topology has few routers, and a `*` hop inside a tunnel **does not prove** the tunnel is broken.

Check tunnel status, inner/outer routes, encapsulation logs, and application packets at suitable observation points. With VPNs, tracing from a host outside the tunnel may not represent the path of tunneled workloads.

### 10.3. ICMP Source Addresses and Unroutable Return Addresses

Routers may emit ICMP Time Exceeded using a loopback or another interface address. The IP shown in traceroute may differ from the IP of the interface the probe actually entered. A private, CGNAT, or loopback IP appearing at an intermediate hop **does not prove** packets took the wrong network; verify against diagrams and routing.

If the ICMP source address has no route back to the measurement host, the hop may appear silent while transit packets continue forwarding.

### 10.4. DNS Reverse Lookup Display Effects

Traceroute without `-n` attempts PTR reverse-DNS resolution on hop IPs. Reverse DNS names can be stale, wrong, or imply misleading geographic locations. **Hop hostnames are not proof of routing configuration.** Record numeric IPs and timestamps first during initial triage, using reverse DNS only as supplementary context.

## 11. Four Real-World Scenarios to Practice Reasoning

### Scenario A — Hop 4 Shows `* * *` Yet the Application Works Normally

**Hypothetical observation:**

~~~text
Traceroute: 1,2,3 reply; 4 = * * *; 5,6,target reply.
TCP to service 443: succeeds.
HTTPS GET /health: HTTP 200, stable response time.
~~~

**Conclusion:** traceroute received no reply at hop 4; there is currently no evidence application traffic is blocked there. Plausible hypotheses are rate limiting, CoPP, or filtered ICMP replies. **Do not alter routes or reboot the router** just to remove asterisks; inspect logs/counters only if further investigation is warranted.

### Scenario B — `mtr` Reports 70% Loss at Hop 5, 0% at Target

**Hypothetical observation:** over 100 probes, hop 5 answered ~30 probes while the target answered all 100 probes aimed at it; the client runs the application smoothly. During the sample, hop 5 RTT also fluctuated wildly while the target stayed stable.

**Conclusion:** evidence aligns with hop 5 deprioritizing or capping ICMP destined for itself. **Do not report "the path loses 70% of packets."** If real users still report intermittent errors at other times, sample during the error window and inspect application TCP/UDP packets.

### Scenario C — Completely Dark From Hop 7 Onward, Yet TCP/443 Succeeds

**Hypothetical observation:** UDP traceroute stops displaying hops at hop 7; TCP traceroute on port 443 reaches the target and `curl` connects cleanly.

**Conclusion:** consistent with a policy blocking UDP probes or returning ICMP along part of the path. This does not prove anything past hop 7 is broken. Verify traceroute mode, relevant ACL/WAF/firewall rules, and continue testing the application on TCP/443.

### Scenario D — `*` From Hop 6 Onward and the Application Also Times Out

**Hypothetical observation:** TCP SYN leaves the client; the server sees no SYN on the right interface capture; a firewall between segments 5 and 6 has drop counters matching the 5-tuple and timestamp. The client receives no TCP reply.

**Conclusion:** now there is much stronger evidence of a **blocking point associated with the firewall segment**. Asterisks merely suggested a direction; logs/captures and ACL design govern remediation. Conversely, if the server saw SYN and sent SYN-ACK, pivot the investigation to the **return path** rather than claiming the forward path broke at hop 6.

## 12. Evidence-Driven Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Record caller source, FQDN/IP, real target, and timestamp"] --> B["Confirm route, IPv4/IPv6, proxy/VPN, service port"]
    B --> C["Run traceroute with explicitly recorded mode and timeout"]
    C --> D{"Any * hops or high RTT?"}
    D -- "Yes" --> E["Check downstream hops and target; compare loss/RTT across runs"]
    D -- "No" --> F["Still test real transaction if user reports errors"]
    E --> G["Test exact service TCP/UDP, TLS/HTTP, and logs"]
    F --> G
    G --> H{"Does real transaction show matching error?"}
    H -- "No" --> I["Mark silent hop as measurement limit; do not assume broken path"]
    H -- "Yes" --> J["Two-way captures/logs; check hops, ACL, route, NAT, MTU, ECMP"]
    J --> K["Isolate provable location and cause"]
~~~

An investigation should proceed as follows:

1. **Identify the exact transaction:** caller host/pod/VPN, source IP, actual destination name/IP, protocol, and port. Record FQDN/A/AAAA since hostnames can return multiple IPs/CDNs.
2. **Hold test conditions steady:** same network, close timestamps, consistent probe count, timeout, traceroute protocol; record tool version and privileges.
3. **Read traceroute as a set of probe replies:** note silent hops, replying downstream hops, and RTT anomalies; separate "limited ICMP reply" from "forwarding packet loss."
4. **Verify the target using the user's actual protocol:** TCP/443, UDP/443, or specific connection; check TLS/HTTP status, request ID, and application logs. Never treat ping alone as the standard.
5. **If the application fails, add observation points:** client/server packet captures, ACL/firewall counters, NAT state, two-way routes, tunnels/VRFs, and ECMP. Look for a hop where packets enter yet do not leave or are explicitly rejected with clear evidence.
6. **Log hypotheses and confidence:** "hop 6 did not answer ICMP" is an observation; "FW-A dropped SYN to port 443, log matches timestamp and 5-tuple" is concrete evidence.
7. **Adjust only for verified causes** and re-verify the real transaction, without weakening CoPP/firewalls or expanding captures recklessly.

## 13. Self-Assessment Exercises and Solutions

| Observed Data | Question | Reasonable Answer |
| --- | --- | --- |
| Hop 3 `* * *`, hops 4–8 reply, target HTTP 200 | Is the path broken at hop 3? | **Unfounded.** Only TTL=3 probes got no reply; check ICMP policy if needed |
| `mtr` hop 5 loss 90%, target loss 0% | Is 90% of packets dropping across hop 5? | **Unproven.** Suspect ICMP rate-limiting/control plane at hop 5 |
| Hop 2 RTT = 400 ms, hop 3 and target = 15 ms | Is hop 2 router adding 400 ms latency? | **Cannot infer that.** RTT to hop 2's reply differs from forwarding through it |
| All `*` from hop 4, yet `curl` to HTTPS works | Must routing be fixed? | Not just from traceroute; try another protocol, check ICMP filtering and app path |
| All `*` from hop 4, TCP also times out | Is the break definitely at hop 4 router? | Not yet. Capture/log client, server, and middle devices to locate drop point |
| Linux UDP traceroute fails, TCP traceroute/443 succeeds | Contradiction? | No. Different protocols/ports may face different firewall policies and ECMP |
| Two-way traceroutes show different paths, service healthy | Must symmetric routing be forced? | No. Asymmetric routing can be a normal network design |
| ICMPv4 type 3 code 3 from target in UDP traceroute | Is the target unreachable? | Usually **Port Unreachable**, indicating UDP probe hit a target/port not listening |
| ICMPv6 type 3 from router | Is this Destination Unreachable? | No: **ICMPv6 type 3 is Time Exceeded**; types differ from ICMPv4 |
| `tracepath` hints low PMTU; TCP handshake succeeds but large data transfers hang | What to suspect next? | Check path MTU, tunnel overhead, ICMP Packet Too Big/fragmentation needed, and packet capture; do not blame `*` hops directly |

### Field Report Template

~~~text
Timestamp and timezone:
Caller source (host/container/pod/VPN), source IP, interface:
FQDN and actual target IP (A/AAAA), protocol, port, proxy if any:
Tool / version / mode (UDP-ICMP-TCP) / max TTL / timeout / probe count:
Traceroute/mtr output (verbatim, note * hops):
Real TCP/UDP/TLS/HTTP test result, timing, request ID:
Compare RTT/loss at prior hop, * hop, and downstream hops/target:
Relevant forward/return routes, tunnels, NAT, ECMP/PBR, or firewalls:
Captures/logs/counters with location, direction, 5-tuple, and timestamp:
What was observed:
What was proven:
Unverified hypotheses and next measurements:
Authorized adjustments, post-change results, and rollback plan:
~~~

## 14. Key Takeaways

**An unresponsive hop in traceroute is a limitation of reply measurement, not automatically a network break.** Routers can keep forwarding traffic without emitting ICMP Time Exceeded; firewalls may filter probes specifically; ECMP, return paths, MPLS, and tunnels can obscure hop lists.

Inspect **subsequent hops and the destination**, compare probes across multiple runs, distinguish ICMP RTT from application latency, and then test connectivity using the **exact IP, protocol, and port the user relies on**. When the real service fails, use routing, packet captures, and two-way logs to locate where packets drop or are blocked. Base conclusions on **actual packets and proven causes**, never on a single `* * *` line.
