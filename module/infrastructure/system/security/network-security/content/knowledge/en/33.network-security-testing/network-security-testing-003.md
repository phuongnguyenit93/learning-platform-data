# Safe and Controlled Port Scanning

## 1. Why Perform Port Scanning in Network Security Testing?

**Port scanning** is the practice of sending purposeful packets or connection attempts to network ports on a target to determine the observable state of each port from a specific network location. It is a technique for **testing network service exposure**, not synonymous with exploiting vulnerabilities and not proof that the application behind a port is secure.

In the **Network Security Testing and Verification** chapter of the **SECURITY_NETWORK_SECURITY** module, port scanning verifies the effectiveness of network segmentation, firewalls, VPNs, IDS/IPS, access policies, DNS, wireless networks, and cloud resources. For example, after deploying a firewall rule allowing only HTTPS to an API gateway, the network team can verify from each trust zone that port 443 is reachable while administrative port 22 is unreachable from the Internet.

A well-executed scan answers verifiable questions:

- Which TCP/UDP ports on an IP or hostname **are actually reachable from the test vantage point**?
- Are administrative ports or internal services exposed to inappropriate zones?
- Do firewall/ACL rules or cloud security groups behave as designed?
- Did a configuration change open extra ports, close the wrong port, or alter routing?
- What differs across Internet, internal network, VPN, and guest Wi-Fi perspectives?

**Mandatory boundary:** scan only systems with explicit testing authorization, within the approved scope, time window, and limits. Even opening a TCP connection can affect legacy devices, sensitive services, or intrusion prevention systems.

After this lesson, learners can build controlled scan plans, choose low-impact techniques, read results accurately, corroborate independently, and report evidence without conflating port state with vulnerability conclusions.

## 2. Port, Socket, and Service: Understanding What You Measure

In TCP/IP, a **port** is a 16-bit transport-layer field distinguishing communication endpoints within an IP address and protocol. TCP and UDP have separate port spaces; TCP/53 and UDP/53 are distinct cases. A socket or flow is typically described by a **5-tuple**: source IP, source port, destination IP, destination port, and protocol.

| Concept | Example | Key Takeaway |
| --- | --- | --- |
| Destination port | TCP/443, TCP/22, UDP/53 | Port number does not guarantee the application protocol matches the well-known name |
| Listening service | Process listening on TCP/8443 | Having a listener does not mean it is reachable from every zone |
| Network path | Client → Firewall → Load balancer → Server | Results depend on origin point and intermediate policies |
| Exposed service | TCP/443 reachable from guest network | Must be reconciled against access design and owner |
| Application security | TLS, authentication, authorization, patch level | Cannot be fully determined from port state alone |
| Local-only binding | Listener on 127.0.0.1 | May appear in host inventory yet remain unreachable via external NICs |

Port scanning confirms **reachability from the scan point**, but does not replace configuration audits, service identity verification, or application testing.

### 2.1. Common Port States in Nmap

| State | Practical Interpretation | What Not to Infer |
| --- | --- | --- |
| **open** | Probes received a response indicating the port is accepting connections or protocol traffic | That the service has no vulnerabilities, or that the responder is the backend host itself |
| **closed** | Target or intermediary returned an appropriate rejection response, such as TCP RST | That the host has no service on any interface or at any time |
| **filtered** | Insufficient response or blocking signal prevents determining open/closed | That a specific firewall definitely blocked it |
| **unfiltered** | Filter state determined via a specific probe type, without concluding open/closed | That the port is definitely open |
| **open\|filtered** | Cannot distinguish open from filtered, common with UDP | That the UDP service is definitely running |
| **closed\|filtered** | Insufficient info to distinguish the two states in certain scan methods | That the target is definitely closed |

Available states and meanings depend on **scan type and response behavior**. For instance, a TCP connect scan that succeeds marks `open`; an unanswered UDP probe can be marked `open|filtered` because many UDP services stay silent upon receiving an invalid payload.

## 3. Legal Boundaries, Scope, and Rules of Engagement (RoE)

**RoE** is the operational agreement specifying exactly what activities are permitted, where, when, and who is accountable. Never start simply because an IP appears in a document or the company appears to own a domain. An asset may belong to a cloud provider, partner, CDN, or third party with its own testing policies.

### 3.1. Questions That Must Be Answered Before Scanning

1. **Who approves?** System owner, security/network teams, change coordinator, and third parties if applicable.
2. **Which assets are authorized?** List of IPs, hostnames, subnets, interfaces, tenants, clusters, or instance IDs; state exclusions explicitly.
3. **From where is it permitted?** Source IP/zone, VPN, jump host, or cloud test point; set up access and logging.
4. **Which techniques?** TCP connect, targeted port checks, controlled UDP, service detection, or config review only.
5. **Maximum traffic?** Concurrent targets, port count, probe rate, per-host timeout, retries, and maintenance window.
6. **When must you stop?** Rising app errors, critical IDS/IPS alerts, CPU spikes, packet drops, or owner/on-call request.
7. **Who gets notified?** NOC/SOC/on-call, escalation channel, start/stop times, and scan source identity.
8. **How is data retained?** Output files, logs, timestamps, addresses, and service fingerprints; access control, retention, and transfer paths.

A concise RoE sample:

| Item | Approved Example |
| --- | --- |
| Test ID | CHG-EXAMPLE-1042 |
| Objective | Verify only TCP/443 is open from application VLAN to API gateway |
| Asset | 192.0.2.10, a designated test address |
| Source | Scanner in TEST VLAN, IP registered with SOC |
| In-scope | TCP/22, 80, 443, and 8443 on one host |
| Out-of-scope | Broad UDP, exploit scripts, brute-force, stress testing |
| Time | 02:00–02:20 UTC inside maintenance window |
| Limits | One host at a time, low probe rate, limited retries |
| Stop conditions | Error rate spike, production alarm, on-call request |
| Contacts | Network on-call and API owner |
| Evidence preservation | XML/text output, UTC, command, version, and change ticket |

Addresses 192.0.2.0/24, 198.51.100.0/24, and 203.0.113.0/24 in this lesson are **documentation blocks**, not live scan targets; replace them with lab or authorized assets during practice.

### 3.2. Assets Requiring Separate Evaluation

Do not apply the same scan intensity to every system:

| Asset Group | Considerations |
| --- | --- |
| Standard servers/VMs | Low-rate scan per RoE; monitor metrics and logs |
| Firewalls/routers/VPN appliances | Control-plane CPU, rate limits, IDS/IPS, management planes are easily affected |
| ICS/OT, medical, legacy network gear | May be fragile to unusual probes; prefer passive inventory or specialized approval |
| Cloud managed services | Follow provider, tenant, and third-party service ownership policies |
| Load balancers/CDNs/WAFs | Results may reflect edge/VIP rather than origin |
| Kubernetes/service mesh | Traffic via service VIP, sidecar, and policies differs from node interfaces |
| Wi-Fi/guest networks | Constrained by 802.1X, client isolation, SSID, VLAN, NAC, controller policies |

For sensitive systems in particular, **do not actively scan** without an owner-approved plan. Start from configuration inventory, firewall logs, or flow telemetry.

## 4. Impact Model and Load Control

Port scanning generates real traffic and can stress state tables, log pipelines, endpoint connection handlers, authentication policies, or IDS/IPS. Risk rises as target count, port count, retries, and parallelism increase.

| Factor | Risk | Control |
| --- | --- | --- |
| Scanning large IP blocks | Generates many sessions and logs, impacting network gear | Start from an exact IP allowlist and few ports |
| High retries when filtered | Prolongs traffic and firewall load | Cap retries and host-timeout; re-evaluate rather than forcing replies |
| High host/port concurrency | Increases connection backlog, CPU, session table use | Cap concurrent hosts and probe rate |
| Service/version detection | Sends unexpected application payloads | Use only when needed, authorized, and on specific ports |
| UDP scanning | Prone to silent drops, may trigger real services | Approved ports only; abort early on impact |
| Uncontrolled scripts/automation | Exceeds scope or loops indefinitely | Review commands, dry-run plans, set time limits |
| IDS/IPS/WAF reaction to scans | Blocks, rate-limits, or false positives | Notify SOC, monitor, never evade or disable controls |

No rate is guaranteed “safe” for every system. **Even 5 packets/second can pose risk to a very weak device or wrong protocol.** Start conservatively and increase only with owner approval and observed impact metrics.

## 5. Choosing the Right Technique

### 5.1. TCP Connect Scan

**TCP connect scan** uses the OS connect call to attempt a full TCP connection. Advantages include straightforward interpretation, no raw packet privileges needed in many environments, and suitability for checking connectivity to a few approved ports. Each attempt may create a session or log entry on the target.

### 5.2. TCP SYN Scan

**TCP SYN scan** observes responses to SYN packets without completing a standard TCP connect handshake. Execution depends on raw socket privileges and platform; security devices may still log, block, or be impacted by it. For **controlled testing**, TCP connect is often easier to govern as a starting point. Never use techniques to evade monitoring or spoof/hide sources.

### 5.3. UDP Scan

UDP has no three-way handshake. A valid UDP service may ignore malformed packets silently; ICMP errors may be filtered or rate-limited. Thus UDP scans often report **open|filtered**. To verify DNS, NTP, or other UDP services, prefer **protocol-compliant minimal queries** approved by the owner rather than relying solely on broad UDP scans.

### 5.4. Service Detection and OS Fingerprinting

Service version scanning sends application-layer payloads; OS fingerprinting uses varied probes. Both **differ from basic port verification**, carry higher impact risk, and require separate scope/approval. Do not enable full detection modes by default just to get a port list.

| Option | Question Answered | Consideration Level |
| --- | --- | --- |
| Read host listeners | Which processes listen on which ports? | Does not verify remote network reachability |
| TCP connect on specific ports | Does the path establish TCP to the port? | Good starting point for authorized testing |
| Authorized SYN scan | SYN response state from scanner's view | Requires understanding behavior and tool privileges |
| Protocol-specific UDP query | Does the resolver/service reply validly? | Only when protocol is known and authorized |
| Service/version probe | Which application service responds? | Use only when deeper evidence is needed |
| Vulnerability scan | Are known config/weakness signs present? | Separate scope; not synonymous with port scan |

## 6. Safe Scanning Workflow from Planning to Verification

~~~mermaid
flowchart TD
    A[Approve RoE and owner] --> B[Lock IP, port, protocol, scan source lists]
    B --> C[Check health, backups, and timing]
    C --> D[Select low-impact method and low rate]
    D --> E[Scan one host and few ports first]
    E --> F{Alerts or abnormal load?}
    F -->|Yes| G[Stop, save evidence, notify on-call]
    F -->|No| H[Correlate listeners, firewall, flows, and app]
    H --> I{More scans needed in scope?}
    I -->|Yes| J[Proceed in small batches, monitor continuously]
    J --> F
    I -->|No| K[Consolidate results, risks, and retest]
~~~

### 6.1. Preparation Phase

- Confirm actual asset IPs and FQDN/DNS mappings at test time.
- Obtain expected firewall, ACL, cloud security group, or network policy configs; document expected open/closed per source.
- Check backups and config recovery procedures in case of operational issues.
- Notify SOC/NOC to distinguish test traffic from real attacks; **never disable IDS/IPS or auditing** to make a scan look “clean.”
- Select health metrics to monitor: request error rate, latency, control-plane CPU, firewall session drops, packet loss, log rate.
- Finalize stop procedure, escalation contacts, and output storage.

### 6.2. Execution Phase

Start with **one target** and **a few ports**, without broad discovery or extra scripts. Expand scope only if no impact appears and within RoE bounds. Record start/end times, source IP, command, Nmap version, and monitoring alerts.

### 6.3. Verification Phase

Do not conclude from scanner output alone. Cross-check with host listeners, firewall policies, and logs on both source and destination sides; examine differences by zone, NAT, VPN, and load balancer. Any unexpected open port requires owner confirmation of whether it is real and intentional.

## 7. Lab: Highly Bounded TCP Connect Scan with Nmap

Examples apply only to **lab hosts or authorized assets** using documentation IP 192.0.2.10. These commands illustrate syntax and must never be treated as instructions to scan public systems.

### 7.1. Selecting a Few Approved Ports

~~~bash
# Single host, three TCP ports; standard TCP connections only.
# No service detection, NSE scripts, OS fingerprinting, or UDP scanning.
nmap -sT -n -p 22,80,443 \
  --max-retries 1 --max-rate 5 --max-parallelism 1 \
  --host-timeout 120s \
  -oA scan-lab-192-0-2-10 \
  192.0.2.10
~~~

Explanation:

| Option | Purpose |
| --- | --- |
| **-sT** | TCP connect scan, attempts connections via OS |
| **-n** | Avoids reverse DNS lookups for target addresses |
| **-p 22,80,443** | Scans only three approved ports |
| **--max-retries 1** | Limits Nmap probe retransmissions; reduces duration but may raise false negatives |
| **--max-rate 5** | Caps probe rate via Nmap's scheduler; not a guarantee of zero service impact |
| **--max-parallelism 1** | Limits outstanding probes in the scan engine |
| **--host-timeout 120s** | Caps total time spent on one host |
| **-oA** | Writes normal, XML, and grepable outputs with a shared prefix for verification |

Timing parameters are **illustrative**, not safety standards for OT devices or specialized appliances. If blocked by IDS/IPS, results may vary across runs; stop and investigate rather than attempting to evade filters.

If host discovery fails prior to scanning because ICMP is blocked, Nmap may report the host down despite active TCP services. Subject to the RoE, you may test **against a single confirmed IP** by skipping host discovery:

~~~bash
# Use -Pn only when target is verified and authorized.
nmap -sT -Pn -n -p 443 \
  --max-retries 1 --max-rate 3 --host-timeout 90s \
  -oA scan-lab-443 \
  192.0.2.10
~~~

**-Pn is not a firewall bypass**: it merely tells Nmap to treat the target as up to perform the scan even when host discovery yields no reply. Using it on large target lists increases probes and duration; therefore avoid it on broad unverified CIDRs.

### 7.2. Testing a Single Port on Windows

In PowerShell on an authorized test client:

~~~powershell
# Output reflects the TCP path from this exact client machine.
Test-NetConnection -ComputerName 192.0.2.10 -Port 443
~~~

The key output is TCP connect status from that **specific origin point**. This tool cannot validate DNS, proxy, TLS, HTTP, or backend application layers.

### 7.3. Checking Local Listeners

With read access on the target Linux server:

~~~bash
# Read listening sockets only; -p may require appropriate privileges.
ss -lntup

# Confirm the host's own interface addresses and routes.
ip -br addr
ip route show
~~~

A listener on 0.0.0.0:443 or [::]:443 binds more broadly than 127.0.0.1:443, yet host firewalls, service meshes, policy routing, or cloud security groups can still block remote access. If Nmap reports `open` while the server lacks a matching listener, check VIPs, reverse proxies, NAT, transparent proxies, or whether the wrong asset was scanned.

## 8. UDP Scan: Checking Few Ports and Acknowledging Uncertainty

A lab example authorized to test UDP/53:

~~~bash
# One UDP port only; review service impact beforehand.
nmap -sU -n -p 53 \
  --max-retries 1 --max-rate 2 --host-timeout 120s \
  -oA scan-lab-udp53 \
  192.0.2.10
~~~

If the result is **open|filtered**, never state definitively that “DNS is running” or “the firewall blocked it.” A UDP server may ignore the scanner's probe payload. For an authorized DNS resolver, a protocol-compliant query with a clear test question is usually more informative:

~~~bash
# Run a benign query against an authorized resolver.
dig @192.0.2.10 example.test A +time=2 +tries=1
~~~

Inspect the response code, answer, and timing; if no reply arrives, check network paths, DNS ACLs, query policies, and logs. Never run queries that alter config, request zone transfers, cause amplification, or impose heavy load unless separately scoped. A successful DNS query also proves only that the **tested case** works.

For NTP, SNMP, SIP, VPN, or OT protocols, know valid request payloads before probing; prefer logs, configurations, and native owner-approved tests. **Do not perform broad UDP scans by default.**

## 9. Interpreting Results by Scan Location

A port showing `open` from the application network yet `filtered` from the guest network can be **working as designed**, not a contradiction.

| Origin | Target | TCP/443 | TCP/22 | Sample Interpretation |
| --- | --- | --- | --- | --- |
| VLAN APP | API VIP | open | filtered | Application reaches HTTPS; admin restricted |
| VLAN GUEST | API VIP | filtered | filtered | Guest blocked per segmentation |
| VPN ADMIN | Device management IP | closed | open | SSH for admin; no HTTPS listener on this IP |
| Internet | Public WAF VIP | open | filtered | HTTPS published; admin not exposed at edge |

The table shows **hypothetical results**; `closed` can come from an intermediary and `filtered` from timeouts, rate limiting, or routing faults. Record timestamps, source IP, topology, and firewall policies to interpret accurately.

### 9.1. Scanning from the Internet vs. Inside a VPC

A server behind a load balancer may have port 22 open **on its private IP** without a direct Internet route. Conversely, a public VIP may show port 443 `open` because the edge proxy accepts TCP even while backends are down. Never infer backend state directly from VIP scan results.

In dual-stack setups, IPv4 and IPv6 can enforce different firewall policies. If AAAA records exist and endpoints listen on IPv6, test IPv6 within approved scope; scanning IPv4 alone cannot prove “no Internet exposure.”

### 9.2. DNS and Scanned Targets

A hostname can return multiple A/AAAA records by region, TTL, or backend health; two machines may resolve two different IPs. Record the **actual IP tested by the scanner**, resolver, answer, and timestamp. For CDNs or third-party SaaS services, follow owner testing rules; never treat hostname ownership as license to scan every underlying IP.

### 9.3. NAT, Proxies, WAFs, and Tunnels

NAT translates IPs/ports; L7 reverse proxies terminate TCP and initiate new upstream connections; VPNs encapsulate outer traffic. Scanning proves only **reachability to the probe responder**, and cannot bypass session/NAT logs to identify real backends. IDS/IPS can also block or rate-limit scans, producing bursts of `filtered` states.

## 10. Reconciling Scanner Output Against Security Policy

Safe port scanning delivers real value when paired with an **expected exposure matrix**:

| Asset and Path | Permitted Ports | Expected Result | Supporting Evidence |
| --- | --- | --- | --- |
| APP subnet → API gateway | TCP/443 | open | Gateway access logs and firewall allow |
| GUEST subnet → API gateway | TCP/443 | filtered or unreachable per policy | Firewall deny, network segmentation policy |
| ADMIN VPN → firewall management | TCP/22 or HTTPS mgmt per design | Open only from ADMIN zone | AAA logs, management ACL, VPN identity |
| Internet → firewall management | No admin ports permitted | Connection fails to establish | Internet-facing policy, device management binding |
| API gateway → backend service | TCP/8443 | open from gateway | Backend listener, host firewall, target health |
| APP subnet → database | Authorized service flow only | No direct access if banned by policy | DB access policy and microsegmentation |

Organizations do not all use identical ports or blocking styles; build the matrix from the **approved architecture**. Every deviation needs an owner, risk, impact, and controlled remediation change.

**Open is an observation, not a vulnerability by default.** Intentionally published services like HTTPS may be completely legitimate, yet still require separate assessment of TLS configuration, authentication, patching, and access control. Nor does a closed port from one zone prove protection against lateral movement from another.

## 11. When Results Do Not Match Expectations

### 11.1. Expected Closed/Filtered, Scanner Reports Open

Form competing hypotheses:

- An unintended listener exists on the host or container.
- A new firewall rule, security group, NACL, or Kubernetes NetworkPolicy opened access.
- The scanner hit a VIP/load balancer/proxy rather than the expected server.
- DNS records or IP mappings shifted after deployment.
- An intermediate device answered on behalf of the backend.
- The scan ran from an allowed zone while the report describes a different zone.

Verify via host sockets/listeners, firewall logs, LB backend mappings, config versions, and owners. Never alter a production rule solely from one scanner line.

### 11.2. Expected Open, Scanner Reports Closed

The listener may be stopped, bound to the wrong interface, rejected by firewall/host RST, restarting, or scanned at an old IP. Check listening processes/ports, OS logs, LB target health, routes, and application-level tests. **Closed does not identify a single root cause.**

### 11.3. Expected Open, Scanner Reports Filtered

Traffic may be blocked by firewall/NACL/IDS, dropped due to packet loss, asymmetrically routed, rate-limited, or timed out by overly short scanner timeouts. Use firewall/session logs and, when truly necessary, dual-point packet captures to inspect SYN/SYN-ACK/RST. Never raise retries, concurrency, or use IDS evasion to force `filtered` into `open`.

### 11.4. UDP `open|filtered`

This typically requires protocol-specific or service-config verification. On UDP/53, a valid DNS query confirms resolver response; other protocols need owner guidance. Never assume a service is running merely because no ICMP Port Unreachable returned.

## 12. Safety Monitoring During Scanning

Controlled testing must leave an operational audit trail:

| Observation Source | What to Monitor |
| --- | --- |
| Scanner logs | Command, source, target, UTC time, elapsed time, errors |
| Firewall/NAT sessions | Flow counts, rule matches, drops/denies, session capacity |
| IDS/IPS/WAF | Alerts, blocks/rate-limits, probe-related false positives |
| Application metrics | Error rate, latency, request timeouts, throughput |
| Server/OS | CPU, memory, socket backlog, connection errors |
| Router/switch | Interface drops, control-plane CPU, route adjacencies |
| Cloud/VPC logs | Network policy decisions and flow telemetry on supported resources |
| SOC/NOC incident channel | Active observer and continue/stop authority |

**Stop conditions:** stop on clear operational impact, RoE breaches, unexpected alarms, or owner/operator request. Record the stop timestamp and partial results; resume only after cause and scope are re-evaluated.

For sensitive production, monitoring must be proactive—do not wait for the scan to finish before checking dashboards. “Nobody reported errors” is not absolute proof of zero impact.

## 13. Evidence and Test Reporting

A good report separates **observations**, **design expectations**, and **risk evaluation**.

### 13.1. Illustrative Result Template

~~~text
TEST ID: CHG-EXAMPLE-1042
Objective: Verify only TCP/443 is open from VLAN TEST to API gateway
Owner: Network Security
Date/time: 2026-11-28T02:05:00Z - 2026-11-28T02:07:00Z
Scanner source: VLAN TEST, IP registered in approved scope
Target: 192.0.2.10 (lab/documentation address)
Method: TCP connect, ports 22/80/443, low rate, no scripts

Expected:
  22: not reachable
  80: not reachable
  443: reachable

Observed (hypothetical):
  22/tcp: filtered
  80/tcp: closed
  443/tcp: open

Corroboration:
  - Host listener confirms 443 listening on expected interface
  - Firewall policy allows TEST -> TCP/443, blocks TCP/22
  - No error rate increase recorded during scan window

Limitations:
  - Only one source and one IP tested
  - Did not test UDP, IPv6, TLS, or application vulnerabilities
  - State reflects only the test window

Conclusion:
  - Tested ports match expected exposure
  - Insufficient basis to conclude the entire API or all zones are secure
~~~

Preserve raw outputs with timestamps, Nmap version, exact command, approved scope, and device logs. XML/normal outputs aid re-verification; secure them so service topologies and admin endpoints are not exposed to unauthorized personnel.

### 13.2. Preserving Evidence Provenance

Generate a test session ID and link output files to asset, time window, scanner identity, and RoE/change ticket. Hash outputs to verify integrity when needed:

~~~bash
sha256sum scan-lab-192-0-2-10.xml
~~~

A hash detects file modification after hashing; it does not prove scan accuracy or valid authorization. Retain raw logs, report-processed outputs, and access controls per policy.

## 14. Practical Scenario: Unintended Administrative Port Exposure

**Context:** An API gateway has VIP 192.0.2.10, permitted to publish TCP/443 to the guest network. SSH/22 is allowed only via management VPN. Following a cloud security group change, the test team is tasked with verifying ports from both zones.

### Step 1. Define Expectations

| Test Zone | TCP/443 | TCP/22 |
| --- | --- | --- |
| GUEST | Permitted | Must be blocked |
| VPN ADMIN | Permitted if aligned with design | Permitted for authenticated admin sources |

### Step 2. Scan One IP and Two Ports per RoE

From GUEST, run a low-rate TCP connect scan against 22 and 443 while monitoring apps and logs. Repeat from VPN ADMIN within the approved window. Do not expand to the whole subnet or all 65,535 ports without approval.

### Step 3. Hypothetical Results and Analysis

| Source | 22/tcp | 443/tcp | Assessment |
| --- | --- | --- | --- |
| GUEST | open | open | **Design violation:** admin port reachable from GUEST |
| VPN ADMIN | open | open | Potentially compliant with design |

The team must verify **which exact endpoint answered port 22**: VIP, load balancer, forwarding firewall, or backend; check security groups, firewall rules, host listeners, and flow logs. If truly exposed by mistake, notify the owner to remediate via change control. Never disable SSH on a production host blindly without an alternate admin path—doing so can lock out recovery access.

### Step 4. Remediation and Retest

Once the owner applies the approved policy, retest from both GUEST and VPN ADMIN:

- GUEST cannot establish TCP/22; TCP/443 still works.
- VPN ADMIN can still reach the management port per policy.
- Firewall logs and security groups reflect the updated rule with no rise in app errors.
- Before/after timestamped evidence, change ticket, and verifier sign-off are recorded.

**Lesson:** fixing an unintended open port must preserve legitimate administration and check other zones. A `filtered` result from GUEST alone does not prove all other paths are closed.

## 15. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Scanning unauthorized IPs or ranges | Operational and legal risk | Clear RoE with owner, source, target, window |
| Scanning all ports on the first run | Unnecessary traffic and alerts | Start from a small list; expand with approval |
| Assuming defaults are safe | Parallelism/retries may overwhelm weak gear | Set limits, monitor, and define stop conditions |
| Enabling scripts/service detection blindly | Sends unexpected payloads | Use extra techniques only when approved |
| Calling `filtered` “definitely firewall-blocked” | Misdiagnosed root cause | Check routes, IDS, timeouts, packet capture/logs |
| Calling `closed` “host completely secure” | Misses other listeners, paths, or IPv6 | Combine with inventory and multi-zone checks |
| Calling `open` “vulnerable” | False conclusions | Compare against expected design; verify service/policy |
| Forgetting NAT, WAF, LB, CDN | Scans edge instead of backend | Document topology and exact IP tested |
| Skipping UDP and IPv6 when in scope | Misses part of exposure surface | Plan selective protocol/address-family tests |
| Extrapolating from one client to all zones | Misses microsegmentation | Test per approved source and policy |
| Ignoring SYN retransmissions, packet loss | Miscounts or misreads `filtered` | Cross-check flow/PCAP, timeouts, counters |
| Speeding up when blocked | Increases load and triggers harsher IPS actions | Stop and investigate with the owner |
| Not retesting after rule changes | Unknown whether remediation took effect | Retest under identical conditions with negative tests |
| Keeping only screenshots | Lacks context, hard to re-verify | Save raw outputs, commands, UTC, RoE, and logs |

## 16. Safe Port Scanning Checklist

- [ ] Approval and RoE specify asset owner, subnet/host, scan source, window, and techniques.
- [ ] Sensitive assets are excluded or handled via dedicated procedures, especially ICS/OT and legacy gear.
- [ ] Expected ports per architecture and trust zone are known; scanning is not done just for long lists.
- [ ] Real IP, FQDN/DNS answers, asset ID, and relevant NAT/LB/proxy policies are recorded.
- [ ] Low-impact options selected, capping ports/hosts/rate/retries/time and avoiding out-of-scope scripts.
- [ ] NOC/SOC notified; monitoring metrics and stop conditions prepared.
- [ ] Executed in small batches without accelerating or evading IDS/IPS when blocked.
- [ ] Distinguished `open`, `closed`, `filtered`, and `open|filtered` according to scan type.
- [ ] Cross-checked against listeners, firewalls/ACLs, security groups, flow logs, and app health.
- [ ] Verified differences across client zones, VPN, cloud, guest Wi-Fi, and IPv4/IPv6 when in scope.
- [ ] Distinguished port exposure from authentication, TLS config, service versions, and app flaws.
- [ ] Stored commands, tool versions, UTC timestamps, raw output, owner, change ticket, and conclusion limits.
- [ ] Retested after remediation, covering both **allowed** and **must-block** flows.

**Final principle:** port scanning is valuable when it answers a specific test question with the smallest necessary probe volume, from an authorized source, with impact monitoring. Interpret results in the context of firewalls, NAT, VPN, IDS/IPS, DNS, cloud, and application layers; one port-state line is only an observation at a single point and time, not a comprehensive verdict on network security.
