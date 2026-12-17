# Using ping, traceroute, tracepath, or tracert to Probe Network Paths

When a user reports "accessing the application is very slow" or "cannot connect to the server", the first question is not "what command fixes this?", but rather **how far do packets travel, along which path, under what test conditions, and what evidence is still missing?** `ping` and hop-tracing tools observe part of the IP-layer path, yet by themselves they cannot confirm that a TCP, TLS, or HTTP service is working properly.

This lesson belongs to the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to build the discipline of gathering symptoms and impact scope, using measurement tools and logs to trace paths, and combining those findings with DNS, IP/routing, TCP, TLS, and HTTP checks when needed. All examples use **simulated** addresses and outputs; replace them with destinations you are authorized to test in real environments.

## 1. What You Will Be Able to Do After This Lesson

1. Distinguish `ping`, `traceroute`, `tracepath`, and `tracert` in terms of probe type, output, and limitations.
2. Explain why incrementing **TTL / Hop Limit** discovers intermediate routers, and why a hop returning `*` does not prove traffic is blocked there.
3. Run common commands on Linux, macOS, and Windows; choose IPv4/IPv6, name resolution, timeout, probe count, and protocol options.
4. Correctly interpret **RTT, packet loss, ICMP unreachable, time exceeded, PMTU**, and signs of per-hop instability.
5. Combine path probing with tests against **the actual service** and evidence from multiple vantage points to isolate incidents without guesswork configuration changes.

## 2. Understanding Exactly What Is Being Measured

### 2.1. `ping`: Is There an ICMP Echo Reply?

For IPv4, `ping` typically sends an **ICMP Echo Request** and waits for an **ICMP Echo Reply**. For IPv6, it uses ICMPv6 Echo Request/Reply. When replies arrive, the command generally reports:

- **RTT (Round-Trip Time):** time from sending the probe until receiving the reply on the measuring host; includes outbound transit, reply processing, and return transit.
- **Packets transmitted/received, observed loss percentage:** reflects only the ICMP probes in this test, not packet loss for all applications.
- **TTL/Hop Limit in the reply** (OS-dependent): the remaining value of the **Echo Reply packet** on the return path; you cannot directly subtract this to find exact hop count without knowing the destination's initial TTL/Hop Limit.

A successful `ping` proves that the ICMP probe and its reply traversed the network at the time of measurement. A failed `ping` is **not sufficient** to conclude "the server is down" or "the HTTPS service is broken": firewalls may block ICMP, devices may deprioritize ICMP replies, or the network may rate-limit responses.

### 2.2. `traceroute` and `tracert`: Probing with Increasing Hop Limits

Routing devices decrement the **TTL** field of IPv4 packets or the **Hop Limit** field of IPv6 packets when forwarding. When the value reaches 0, a router usually drops the packet and *may* send back **ICMP Time Exceeded** toward the source.

Path-tracing tools exploit this mechanism:

1. Send a probe with TTL/Hop Limit set to `1`; the first router may reply `Time Exceeded`.
2. Send subsequent probes with limits `2`, `3`, ... to observe further hops.
3. Stop when an appropriate response arrives from the destination or when the hop/timeout limit is reached.
4. Print the IP address of the router **that sent the reply** and the RTT of each probe, if received.

```text
Client A                R1                 R2                 Target B
  |                     |                  |                      |
  |-- TTL=1 ----------->|                  |                      |
  |<-- Time Exceeded ---|                  |                      |
  |                     |                  |                      |
  |-- TTL=2 ----------->|----------------->|                      |
  |<---------------------- Time Exceeded --|                      |
  |                     |                  |                      |
  |-- TTL=3 ----------->|----------------->|--------------------->|
  |<-------------------------- reply from B (depends on probe) ---|
```

Replies at intermediate hops measure **RTT from A to that router and back to A**, not the latency of the R1→R2 link alone. Probes at different hop numbers may take different paths when the network uses ECMP, load balancing, or policy routing.

### 2.3. What Does the Destination Reply With?

The termination condition depends on the **probe type**:

| Probe | Typical Reply Used to Identify Destination | Things to Remember |
|---|---|---|
| **ICMP Echo** | Echo Reply from destination | May be blocked by policy/firewall even while TCP services are running |
| **UDP to an unlistened port** | ICMP Destination Unreachable: Port Unreachable | On Linux, default `traceroute` typically uses UDP to high ports; firewalls may block it |
| **TCP SYN to a chosen port** | SYN-ACK if listening, or RST if refused; depends on tool interpretation | TCP/443 tracing aligns closer to HTTPS/TCP paths, but **does not test TLS/HTTP** |

Routers or firewalls may rate-limit or drop ICMP error messages; NAT and security appliances may alter responses. Therefore, a trace result is an **observation specific to the probe method**, not an absolute map of the entire network.

## 3. Choosing the Right Tool

| Tool | Common OS | Typical Mechanism | Strengths | Key Limitations |
|---|---|---|---|---|
| `ping` | Linux, macOS, Windows | ICMP/ICMPv6 Echo | Measures response time and ICMP loss to a target | Does not identify a broken hop; ICMP may be blocked |
| `traceroute` | Linux, macOS | Linux commonly defaults to UDP probes; supports ICMP or TCP if implementation allows | Observes hops, compares probe types and paths | Output varies with protocol, port, ECMP, and ICMP policy |
| `tracepath` | Linux (iputils package, distro-dependent) | Typically uses UDP probes and ICMP replies | Traces hops and collects **Path MTU** hints; usually needs no root privilege | Fewer options than `traceroute`, not always installed |
| `tracert` | Windows | ICMP Echo with incrementing TTL/Hop Limit | Built-in, convenient for Windows tracing | Cannot choose TCP/443; `*` often means devices do not reply to ICMP |

**Do not assume one tool is "truer" than another.** They test different traffic patterns. For an issue occurring only on HTTPS/TCP 443, a TCP trace to port 443 (if supported) can add insights that ICMP `tracert` cannot provide. If the application uses HTTP/3 over QUIC/UDP 443, TCP/443 does not represent the same application flow.

## 4. Before Running Commands: Fix Your Test Conditions

Gather minimum context first:

| Information | What to Record | Why? |
|---|---|---|
| **Source host** | Hostname, source IP, LAN/Wi-Fi, VLAN/VPN, timestamp, and timezone | Establishes where the measurement starts |
| **Destination host** | FQDN, current IP, IPv4 vs. IPv6, application protocol/port | Avoids testing the wrong target or flow |
| **Symptom** | Timeout, slowness, intermittent drops, affected user group | Guides repeated testing and comparison |
| **Control sample** | Healthy machine on the same network, same machine on a different network, alternate service IP | Identifies differences between source and destination networks |
| **Access constraints** | ICMP firewall, proxy, VPN, capture policy, and device permissions | Explains `*`, permission denied, and path differences |

If you test using a **hostname**, tools may resolve different IPs depending on DNS, time, location, or address family. Record **the IP the command actually selected** and test by direct IP when isolating name resolution. Addresses in the following commands, such as `10.20.8.15`, are illustrative addresses of a simulated internal service.

A single measurement is easily skewed by transient network load or ICMP rate limiting. Measure multiple times within the failure window, note the start time, and keep the source host, destination IP, protocol, probe count, and timeout constant when comparing.

## 5. Practicing `ping` on Linux and Windows

### 5.1. Linux

```bash
# 5 ICMPv4 probes; numeric addresses only, no reverse DNS
ping -4 -n -c 5 -W 2 10.20.8.15

# Test IPv6 if IPv6 address and route actually exist
ping -6 -c 5 2001:db8::15

# Check source IP and route chosen by kernel for IPv4 destination
ip route get 10.20.8.15
```

`-c 5` limits the number of Echo Requests; `-W 2` sets reply timeout (seconds, on common Linux iputils implementations); `-4`/`-6` selects the address family; `-n` avoids reverse DNS lookups on received IPs. Linux `ping` typically runs indefinitely unless `-c` is given.

### 5.2. Windows CMD or PowerShell

```powershell
# 5 Echo Requests, wait up to 2000 milliseconds per reply
ping -n 5 -w 2000 10.20.8.15

# Choose address family, inspect routes and DNS if needed
ping -4 app.internal.test
ping -6 app.internal.test
route print
ipconfig /all
```

On Windows, `-n 5` is the **probe count**, while `-w 2000` is the **timeout in milliseconds**. Depending on host configuration, the same hostname may prefer IPv6 or IPv4; a failure in one address family can be masked if you only test the working family.

### 5.3. Reading Sample Output Correctly

**Simulated Linux output:**

```text
$ ping -4 -n -c 5 -W 2 10.20.8.15
64 bytes from 10.20.8.15: icmp_seq=1 ttl=57 time=17.3 ms
64 bytes from 10.20.8.15: icmp_seq=2 ttl=57 time=16.9 ms
64 bytes from 10.20.8.15: icmp_seq=4 ttl=57 time=34.8 ms
64 bytes from 10.20.8.15: icmp_seq=5 ttl=57 time=17.0 ms

--- 10.20.8.15 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss
rtt min/avg/max/mdev = 16.900/21.500/34.800/7.684 ms
```

Observed: **4 out of 5** probes received replies; `icmp_seq=3` did not get a reply within the timeout; one RTT of 34.8 ms is higher than the rest. This is **not enough** to state "the link drops 20% of TCP traffic" or "the third router is faulty". A sample of five packets is too small to conclude long-term loss rates; repeat measurements, compare with a control machine, and verify via application connections.

In environments where ICMP is permitted, a steady RTT series close to baseline helps rule out some suspicions. However, RTT is **bidirectional**, and the Echo Request/Echo Reply paths may be asymmetric.

### 5.4. Interpreting Failure Messages

| Phenomenon | Possible Causes | Additional Test |
|---|---|---|
| `Request timed out` or no Echo Reply | ICMP filtered/rate-limited, packet loss, missing return route, destination silent | Check source route, TCP probe on target port, trace, and logs on both ends |
| `Destination host unreachable` | Source host or router reports host unreachable; could involve ARP/NDP, route, or policy | Check **the sender IP of the ICMP unreachable message**, routes, and neighbors |
| `Network is unreachable` (Linux) | Source kernel has no usable route for the chosen destination/address family | `ip route` / `ip -6 route`, VPN, interface |
| `Time to live exceeded` | Packet exhausted TTL/Hop Limit before reaching target; could involve routing loop or low TTL limit | Check routers/routes, try tracing with a suitable hop limit |
| Echo Reply succeeds but HTTPS fails | ICMP reaches target; fault may be in TCP/443, TLS, HTTP, or proxy/backend leg | `curl`, TCP connect, TLS, and application logs |
| Loss occurs only during rapid bursts | Likely ICMP rate limiting or low ICMP processing priority | Reduce probe rate, compare application RTT/throughput and device logs |

A `Destination host unreachable` message generated by the **source host** has a different meaning from one returned by a **gateway/router**. Always read the source address of the ICMP notice before inferring.

## 6. Practicing `traceroute` on Linux/macOS

### 6.1. Tracing by IP with Timeout and Probe Limits

**Linux using common `traceroute` implementation:**

```bash
# -n: print numeric IPs, skip reverse DNS
# -q 3: 3 probes per hop
# -w 2: wait time per probe (seconds)
# -m 20: maximum 20 hops
traceroute -n -q 3 -w 2 -m 20 10.20.8.15
```

On many Linux distributions, `traceroute` defaults to **UDP to high destination ports**; macOS often defaults to UDP as well. Installed packages, defaults, and flags vary by version and OS. Run the command on the actual affected host or network segment for valid comparisons.

### 6.2. Comparing UDP, ICMP, and TCP Where Supported

```bash
# ICMP Echo traceroute: closer to ICMP used by Windows tracert
traceroute -I -n -q 2 -w 2 10.20.8.15

# TCP SYN traceroute to 443 on Linux implementations that support it
traceroute -T -p 443 -n -q 2 -w 2 10.20.8.15
```

`-I`, `-T`, and `-p` above reflect syntax from certain Linux `traceroute` implementations; these modes may require elevated privileges or may not exist in the installed version. Consult `traceroute --help` or `man traceroute` on **the machine in use** if options fail.

If UDP trace shows many `*` while TCP/443 reaches the target and gets replies, that may reflect a **policy difference between probe types**, not "an intermittent network". Even TCP traceroute only reports path/reply behavior; test the service handshake, TLS, and HTTP with application tools to confirm functionality.

### 6.3. Sample Output and How to Read It

**Illustrative data, not real measurements:**

```text
$ traceroute -n -q 3 -w 2 -m 20 10.20.8.15
traceroute to 10.20.8.15 (10.20.8.15), 20 hops max
 1  10.10.0.1     0.9 ms   1.1 ms   1.0 ms
 2  172.16.1.1    3.8 ms   4.2 ms   4.0 ms
 3  *             *        *
 4  10.20.8.15   12.0 ms  12.6 ms  12.2 ms
```

The numbered columns `1`, `2`, `3`, `4` are **the probe's TTL/Hop Limit values**, typically corresponding to hop distance in a stable network. Each line records individual RTTs to whichever device **replied to the probe at that TTL**. Three `*` at hop 3 mean only that the tool **received no matching reply before timeout**. Because hop 4 still replies, at least the probes reaching the destination traversed the network; there is no evidence that all packets are dropped at hop 3.

Likewise, "hop 2 = 180 ms, hop 3 = 15 ms, destination = 18 ms" does **not prove** the link at hop 2 adds 165 ms to all traffic. Router hop 2 may process or rate-limit ICMP directed at its CPU slowly while forwarding transit datagrams normally.

**Note:** traceroute displays the IP of the **responding interface**; a hop may show a loopback address, another interface, a NAT device, or no reply. Do not infer physical geography or the "exact data-plane path" solely from printed hostnames/IPs.

### 6.4. Unreachable Annotations in Traceroute

Some `traceroute` implementations display annotations like `!H` (host unreachable), `!N` (network unreachable), `!X` (communication administratively prohibited), or equivalents per ICMP code. These are **ICMP messages returned by a device** and can suggest a route or policy denying the test flow.

For example, `!X` at hop 3 is a clue to check ACLs/firewalls in that zone, though it does not confirm the exact rule or leg failing for real HTTPS traffic. Correlate source/destination IPs, protocol, port, timestamp, and firewall logs/counters.

## 7. Practicing `tracert` on Windows

```powershell
# Windows defaults to ICMP Echo and prints reverse DNS names when available
tracert app.internal.test

# Disable reverse DNS for cleaner IP output; max 20 hops; wait 1500 ms
tracert -d -h 20 -w 1500 10.20.8.15

# Select IPv4 or IPv6 for hostnames with multiple records
tracert -4 -d app.internal.test
tracert -6 -d app.internal.test
```

**Parameter distinctions:** `-d` skips reverse DNS per hop, reducing timing noise and clutter; `-h` sets max hops; `-w` is timeout in **milliseconds**; `-4`/`-6` chooses the address family. Windows `tracert` has no option to switch to TCP/443 probes like `traceroute -T` on some Linux distributions.

**Illustrative output:**

```text
Tracing route to 10.20.8.15 over a maximum of 20 hops

  1     1 ms     1 ms     1 ms  10.10.0.1
  2     4 ms     4 ms     5 ms  172.16.1.1
  3     *        *        *     Request timed out.
  4    12 ms    13 ms    12 ms  10.20.8.15

Trace complete.
```

Appropriate conclusion: **during this test**, ICMP Echo probes with sufficiently large TTL received replies from the target, even though the device at TTL 3 did not provide replies within the chosen timeout. Do not conclude "hop 3 drops 100% of data packets"; those were three probes whose TTL intentionally expired at that hop, and the ICMP replies were missing.

When Windows uses a VPN or multiple interfaces, cross-check `route print`, `ipconfig /all`, and the OS-selected route. `tracert` results from a Windows machine on a different network do not substitute for measuring directly from the failing machine.

## 8. `tracepath`: Tracing Hops and Discovering Path MTU

`tracepath` on Linux traces paths and often reports the estimated **Path MTU (PMTU)** to the destination. This is the largest **IP packet** size that can traverse the current path without fragmentation under the active mechanism. PMTU can be smaller than the NIC's MTU due to VPNs, tunnels, PPPoE, or intermediate links.

```bash
# If the Linux host has tracepath installed
tracepath -n 10.20.8.15

# Or observe an IPv6 path when IPv6 connectivity is present
tracepath -6 -n 2001:db8::15
```

`tracepath` generally relies on UDP probes and ICMP errors, requiring no root privileges on standard Linux setups. Some hosts only have `traceroute` and lack `tracepath`; do not install software onto production machines without change authorization.

**Illustrative abbreviated example (format varies by version):**

```text
 1?: [LOCALHOST]                      pmtu 1500
 1:  10.10.0.1                         1.1ms
 2:  172.16.1.1                        4.2ms
 3:  172.16.2.1                        7.1ms
 3:  172.16.2.1                        pmtu 1400
 4:  10.20.8.15                       12.0ms reached
     Resume: pmtu 1400
```

What can be inferred: the observed path reports a PMTU of **around 1400 bytes**; applications sending IP packets larger than PMTU may require fragmentation (IPv4 if permitted) or sizing via Path MTU Discovery. If ICMP "Fragmentation Needed" (IPv4) or "Packet Too Big" (IPv6) is filtered, some connections may **stall when sending large payloads** even while small requests succeed.

Do not treat a PMTU result as the immediate root cause: inspect actual packet sizes, tunnel config, MSS/PMTUD, packet captures, and HTTPS behavior with varying payload sizes.

### Probing MTU with Ping on Linux: Only a Supplementary Check

On IPv4 with a **20-byte IP header and 8-byte ICMP header** (excluding IP options), a `1472`-byte Echo Request payload creates a `1500`-byte IP packet. `ping -M do` on Linux sets the Don't Fragment flag on the probe's IPv4 packets:

```bash
# Test a 1500-byte packet on an IPv4 path (1472 + 8 ICMP + 20 IP)
ping -4 -c 3 -M do -s 1472 10.20.8.15

# If the path has PMTU 1400: corresponding payload size is 1372 bytes
ping -4 -c 3 -M do -s 1372 10.20.8.15
```

If large sizes fail while smaller sizes succeed, that is a **clue** pointing to MTU or large-packet handling; ICMP policies/rate limits, asymmetric paths, and middleboxes can still influence results. Do not assume "exact PMTU = largest pingable payload + 28" in every scenario, especially with IP options, IPv6, tunnels, or ICMP-filtering devices. Do not change interface MTU based on a single ping test.

## 9. Tool Decision Flowchart

```mermaid
flowchart TD
    A["Confirm symptom, source, target, IP, timestamp"] --> B["Check source IP and actual route"]
    B --> C["Ping target IP: Echo Reply received?"]
    C -->|Yes| D["Record RTT and ICMP loss"]
    C -->|No| E["Cannot yet conclude path is down"]
    D --> F["Trace hops with appropriate probe"]
    E --> F
    F --> G["Compare traceroute / tracepath / tracert and controls"]
    G --> H["Test real service: TCP/UDP, TLS, HTTP"]
    H --> I["Correlate logs and captures at suspected legs"]
    I --> J["Document evidence, hypotheses, verification steps"]
```

The workflow does not require running every command. If HTTP returns `502` with a request ID, prioritize proxy/upstream logs. If the machine has no route to the destination network, check routing before firing hundreds of probes.

## 10. Common Output-Reading Traps

| Observation | Common Wrong Conclusion | Correct Reasoning |
|---|---|---|
| `ping` to target times out | "Server is dead" | Only know no Echo Reply arrived in time; test service TCP/UDP and control host |
| Hop 3 in trace is `* * *`, hop 4 replies | "Network is broken at hop 3" | Hop 3 did not send a matching/timely ICMP reply; probes reaching hop 4 still got replies |
| Hop 2 RTT 250 ms, target RTT 20 ms | "Hop 2 adds 230 ms to the path" | Router may handle ICMP slowly; compare RTTs of later hops and target |
| Only UDP traceroute fails, TCP/443 trace reaches target | "Network is flaky" | Policy may treat UDP and TCP differently |
| `tracert` ends at firewall yet curl HTTPS is OK | "Firewall blocks the application" | Firewall may block ICMP Echo/Time Exceeded while permitting TCP/443 |
| IPv4 ping OK, browser domain still fails | "DNS and app are both fine" | Check A/AAAA, IPv6, DNS cache, proxy, TCP/TLS/HTTP |
| Only one hop shows loss, later hops and target show none | "Link after that hop is dropping packets" | Usually the router deprioritizes/rate-limits ICMP replies to itself |
| Target shows repeated packet loss from multiple sources | "Must be the router right before target" | Must check bidirectional path, target host, load, policy, captures, and logs |

### 10.1. Why Measurements Can Differ for "The Same Target"

- **Load balancing/ECMP:** paths may be selected by 5-tuple (source/dest IP, source/dest port, protocol) or other fields; default traceroute probes vary ports and can take different paths.
- **Asymmetric routing:** Time Exceeded messages may return over a different route; RTT and missing replies depend on the return path too.
- **NAT/proxy/VPN:** traceroute may show tunnel IPs, gateways, intermediate addresses, or hide hops inside a tunnel.
- **MPLS/tunnels and middleboxes:** some physical hops do not appear as expected; line numbers are not literal device counts along the wire.
- **DNS/CDN:** the same hostname can return different IPs across sources and times; comparing two traces requires fixing the same target IP.
- **Control plane vs. forwarding plane:** routers can forward application packets normally while answering ICMP slowly, sparsely, or not at all.

A hop showing `*` **consistently** while the target also fails is a reason to investigate that zone and adjacent hops; by itself it still does not identify which device drops packets.

## 11. Practice Scenario: Narrowing Down a Cross-VLAN Access Failure

**Simulated context:** Staff in Office A use subnet `10.10.0.0/24`, gateway `10.10.0.1`. Internal service `https://app.internal.test` resolves to `10.20.8.15` on TCP/443. Users report application timeouts from VLAN 20 while the management network has access.

### Step 1 — Pin Down Source and Target Details

```bash
# Linux: get route and source IP that will be used
ip route get 10.20.8.15

# Query domain name to verify IP, if dig is available
dig +short app.internal.test A
dig +short app.internal.test AAAA
```

**Simulated output:**

```text
10.20.8.15 via 10.10.0.1 dev eth0 src 10.10.0.25
10.20.8.15
```

Record **source** `10.10.0.25`, **target** `10.20.8.15`, **expected gateway** `10.10.0.1`, and timestamp. Route existence **does not prove** packets reach the destination.

### Step 2 — Test Ping and Trace

```bash
ping -4 -n -c 4 -W 2 10.20.8.15
traceroute -n -q 2 -w 2 -m 15 10.20.8.15
traceroute -T -p 443 -n -q 2 -w 2 -m 15 10.20.8.15
```

**Suppose** ping gets no Echo Reply and UDP traceroute returns `*` after hop 2, whereas TCP/443 traceroute receives a policy-related response from a firewall at hop 3. Then:

- **Observation:** ICMP/UDP probes and TCP/443 probes behave differently; for the selected TCP probe, a device at hop 3 returned policy information.
- **Hypothesis:** An ACL/firewall differentiates by protocol or source subnet; alternatively, another route/policy exists in that zone.
- **Not yet proven:** whether real application traffic is actually blocked by that firewall or which rule applies.

### Step 3 — Test the Real Service

```bash
# Keep hostname to preserve SNI and HTTP Host when connecting
curl -v --connect-timeout 5 --max-time 15 \
  https://app.internal.test/health
```

If `curl` reports **TCP connection timed out**, correlate SYN and SYN-ACK along the service path. If `curl` returns `HTTP 403`, connectivity reached an HTTP component and focus shifts to access policy/WAF/auth. If TLS fails certificate checks, inspect SNI, SAN, and CA. Do not use `ping` or `traceroute` to draw conclusions in place of these checks.

### Step 4 — Gather Control Evidence

Have the admin team test the same IP/port from **a working VLAN** at the same time; check firewall logs matching `10.10.0.25 → 10.20.8.15 TCP/443` and destination-side capture (if authorized). If firewall logs show a deny rule matching the exact flow and capture proves SYN never reaches the server, there is basis to adjust the rule via change management. If SYN reaches the server and SYN-ACK leaves the server but the client never sees it, prioritize return path/NAT/ACL rather than only inspecting outbound routing.

### Step 5 — Close the Verification Loop

After an approved change, repeat the measurements on the exact source host and confirm **HTTPS completes the business request**, recording timestamp, HTTP status, RTT, and logs. A cleaner `traceroute` while the app still times out is **not** considered resolved.

## 12. Practice Scenario: Ping Succeeds but Large Data Transfers Stall

**Simulated context:** VPN users can load small pages, but uploads or large record downloads stall. `ping -c 4` is steady around 25 ms; `tracepath` reports PMTU 1400 across a tunnel hop.

Workflow:

1. Record VPN type, source IP, destination IP, IPv4/IPv6, timestamp, and failing payload size.
2. Run `tracepath -n DEST_IP`; note any `pmtu` notices and corresponding hops.
3. Test IPv4 DF probes with `ping -M do` across sensible sizes, but **do not treat ping as final confirmation**.
4. Compare small vs. large payload transfers in **the real application**, capturing ICMP "Fragmentation Needed"/"Packet Too Big", SYN/SYN-ACK, TCP MSS, and retransmissions.
5. Verify ICMP policies required for PMTUD, tunnel MTU, or MSS clamping with the admin team. Only propose configuration changes after correlating evidence and assessing impact.

**Key takeaway:** Path probing can suggest a PMTU issue, but actual impact must be proven via application traffic and logs/captures, not inferred from a single `pmtu` line.

## 13. Incident Recording Template and Filled Example

Use this form so the next responder can **repeat the test**:

| Field | Example |
|---|---|
| Ticket / timestamp / timezone | INC-123 / 2026-12-08 09:15 GMT+7 (simulated) |
| Source / network | `10.10.0.25` / VLAN 20 / VPN off |
| Target / service | `app.internal.test` → `10.20.8.15` / TCP 443 |
| Symptom | Users cannot open `/health`, client timeout |
| Tools + flags | `ping -4 -n -c 4 -W 2`; `traceroute -T -p 443 -n -q 2 -w 2` |
| Observed result | Ping received no Echo Reply; TCP trace showed ICMP policy at hop 3 |
| Control check | Management subnet `10.30.0.25` curl HTTPS succeeded |
| Ruled out / not ruled out | DNS returns expected IP; ACL, return route, and listener not ruled out |
| Next step | Pull firewall rule/counter logs at 09:15 and capture on server |

Save full outputs alongside timestamps, source interfaces, chosen hostnames/IPs, and test methods. When sharing traces outside the operations team, mask internal IPs, identifiers, and sensitive data per organizational policy.

## 14. Self-Check Exercises (with Solutions)

**Exercise 1.** `ping` to `10.20.8.15` has 100% Echo Reply loss, yet `curl https://app.internal.test/health` reliably returns `200`. Can you say "the network is down"?

*Answer:* No. HTTPS connectivity works; ICMP Echo may be filtered or ignored by the server. Evaluate results at the service layer and separate ICMP from TCP/TLS/HTTP.

**Exercise 2.** `traceroute` shows hop 3 as `* * *`, while hops 4/5 reply around 15–20 ms. Should you fix the hop 3 router immediately?

*Answer:* No. Probes with higher TTLs still reach subsequent hops. Hop 3 may simply not generate or send ICMP replies in time. Only investigate further if the destination or service actually fails, comparing probe types, other sources, and logs.

**Exercise 3.** `tracert` from Windows does not reach the target, while `traceroute -T -p 443` from a Linux host on another network does. Can you conclude the incident is over?

*Answer:* Not yet. Different source machine, different network, different probe protocol. Test from the failing Windows machine, compare the same target IP, and verify TCP/443, TLS, and HTTP there; paths to the two sources may differ.

**Exercise 4.** Hop 2 measures 190 ms while the target measures 22 ms. Is the latency spike definitely caused by hop 2?

*Answer:* No. RTT to router hop 2 depends on the router's ICMP reply handling; if later hops are low and steady, there is no evidence it slows transit traffic. Compare end-to-end RTT, repeat tests, and measure the application.

**Exercise 5.** `tracepath` reports PMTU 1400, IPv4 DF ping with 1472-byte payload fails while 1372-byte payload succeeds. Should you lower MTU on all machines to 1400?

*Answer:* Insufficient grounds. That signal is consistent with a 1400-byte limit on an IPv4 path without IP options, but you still need to check tunnels, PMTUD, repeatability, ICMP policy, MSS, and real data-transfer behavior. Scope and impact must be verified before changing settings.

## 15. Safe Usage Checklist and Summary

- [ ] Described the actual error, timestamp, affected group, and service to test.
- [ ] Confirmed source IP, **actually selected** target IP, IPv4/IPv6, and route/VPN.
- [ ] Used `ping` to measure ICMP Echo and understood RTT/loss apply only to that test.
- [ ] Used `traceroute`, `tracepath`, or `tracert` with appropriate timeout, hop limit, and probe type.
- [ ] Avoided equating `*`, ICMP rate limits, or a single router's RTT with application packet loss.
- [ ] Performed controlled comparisons across source networks, protocols, ports, and matching time windows.
- [ ] Verified actual **TCP/UDP, TLS, HTTP** rather than concluding from ICMP alone.
- [ ] If suspecting PMTU issues, tested appropriate payload sizes and verified via the application.
- [ ] Collected logs/captures and rule/route details at suspected legs before any change proposals.
- [ ] Saved commands, results, hypotheses, unknowns, and post-fix verification steps.

**Key takeaway:** `ping` answers "did this ICMP probe get a reply?", `traceroute`/`tracert` answers "which hops replied to probes with increasing TTL?", and `tracepath` adds observations on path and potential PMTU limits. Reliable diagnostics connect those findings to **real services, controls, and logs/captures** to pinpoint where action is truly needed.
