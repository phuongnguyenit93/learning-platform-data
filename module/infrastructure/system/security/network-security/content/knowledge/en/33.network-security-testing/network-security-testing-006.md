# Verifying Segmentation via Actual Traffic Paths

## 1. Objective: Proving Traffic Actually Follows Security Zones

**Network segmentation** divides a system into zones with distinct trust levels and access rights, enforcing traffic control rules between them. A diagram showing VLANs, subnets, VRFs, or security groups expresses only **design intent**. To confirm segmentation is effective, you must observe and test the **actual packet path from a specific source point to a specific target service**.

Within the **SECURITY_NETWORK_SECURITY** module, this connects segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, and cloud infrastructure with repeatable testing. Good results must prove both sides:

- **Required flows work:** authorized sources reach intended targets, protocols, and ports, and applications reply as expected.
- **Prohibited flows are actually blocked:** tested from the right source vantage, confirmed unable to reach the target service, and corroborated by traces from enforcement devices or sensors explaining the block.

By the end of this lesson, learners can translate segmentation policies into test matrices; pick proper source/target measurement points; check routing, NAT, firewalls, and app outcomes; distinguish connection errors from proof of blocking; and report segmentation gaps with actual paths and post-fix verification steps.

> **Testing scope:** Test only assets, ports, and flows authorized in the test plan; bound traffic to avoid impacting production services. This lesson uses documentation IP blocks and domain names, not live system addresses.

## 2. Understanding the “Actual Path”

A typical connection traverses multiple layers:

```mermaid
flowchart LR
    S["Source endpoint"] --> SW["Switch / VLAN"]
    SW --> GW["Gateway / VRF / route"]
    GW --> FW["Firewall / ACL"]
    FW --> RT["Router / NAT / overlay"]
    RT --> HF["Host firewall / service"]
    HF --> D["Target application"]
```

This path is a **reference model**; not every packet crosses every node in this exact order. For instance, two hosts in the same subnet may communicate directly over a switch; cloud traffic may cross gateways, transit networks, or private endpoints; packets may be encapsulated in VPN tunnels or pass through service meshes, proxies, or load balancers.

In segmentation testing, distinguish four layers of information:

| Layer | Question | Appropriate Evidence |
| --- | --- | --- |
| **Intent** (policy intent) | Which sources should be allowed or blocked to which targets? | Flow matrix, business requirements, approved segmentation rules |
| **Control plane** | What routes/ACLs/SGs/NetworkPolicies exist on devices? | Routing tables, rule configs and states, route/VPN lists |
| **Data plane** | Where do packets from this source actually go and get handled? | Flow logs, bounded packet captures, rule hit counters, session/NAT tables |
| **Application** | Did the transaction complete and pass app-layer authorization? | TCP/TLS handshake, service response, app and auth logs |

Reading config alone is insufficient: more-specific routes, shadowed rules, changed IPs, stale exceptions, auxiliary tunnels, NAT, or host firewalls can make live behavior diverge from design. Conversely, a failed connection does not prove segmentation works, since a service might be down or DNS broken.

### 2.1 Segmentation Is Not Synonymous with VLANs

- **VLAN/subnet:** separates broadcast domains or address spaces; if L3 routing or bridging exists elsewhere, traffic can still cross.
- **VRF:** separates routing tables; route leaking, shared services, and inter-VRF links can still create paths.
- **Firewall/ACL:** filters by direction, address, protocol, port, and state; depends on rule order, object groups, and placement.
- **Host firewall and endpoint policy:** can drop at the target or source host; distinguish this from inter-zone firewall enforcement.
- **Cloud security group / network ACL / route table:** jointly affect a flow, with stateful/stateless semantics differing by platform.
- **Kubernetes NetworkPolicy, service mesh, overlay:** enforce at pod/service or application layers; effective only if the dataplane/CNI enforces them properly.
- **Zero Trust / identity controls:** add user, device, and session posture conditions; a successful TLS flow does not prove user authorization.

**Effective segmentation** requires these layers to align. Testing must identify *which control is expected to block* and verify that specific control during flow execution.

## 3. Building a Flow Matrix from Business Requirements

Example three-zone system:

| Zone | Example Endpoint | Role |
| --- | --- | --- |
| USER | `192.0.2.20` | User workstation |
| APP | `198.51.100.10`, DNS `app.example.test` | HTTPS API/app |
| DATA | `203.0.113.10` | PostgreSQL, app-only access |

These addresses belong to RFC 5737 documentation blocks. Never route them on live infrastructure.

**Policy intent:**

```mermaid
flowchart LR
    U["USER 192.0.2.20"] -->|"ALLOW TCP 443"| A["APP 198.51.100.10"]
    A -->|"ALLOW TCP 5432"| D["DATA 203.0.113.10"]
    U -.->|"DENY TCP 5432"| D
```

Normalized test matrix:

| ID | Actual Test Point | Target | Protocol / Port | Expectation | Purpose |
| --- | --- | --- | --- | --- | --- |
| S01 | USER `192.0.2.20` | APP `198.51.100.10` | TCP 443 | **ALLOW** | Valid business path |
| S02 | USER `192.0.2.20` | DATA `203.0.113.10` | TCP 5432 | **DENY** | USER must not reach database |
| S03 | APP `198.51.100.10` | DATA `203.0.113.10` | TCP 5432 | **ALLOW** | App accesses data tier |
| S04 | DATA `203.0.113.10` | USER `192.0.2.20` | TCP 443 | **DENY** for new sessions | Block active reverse-zone connections |
| S05 | USER `192.0.2.20` | APP `198.51.100.10` | TCP 22 | **DENY** | Ban direct SSH from USER |

**Expectations must be precise:** on *stateful* firewalls, reply packets belonging to allowed sessions S01/S03 are permitted. That differs from a **new connection** initiated from the destination zone back toward the source zone. Always specify *initiator → responder* direction, session state, protocol, and port.

Each test case should include:

```yaml
id: S02
owner: network-security
source_zone: USER
source_host: 192.0.2.20
destination_zone: DATA
destination_host: 203.0.113.10
transport: TCP
destination_port: 5432
session: new
expected: deny
expected_enforcement: inter-zone-firewall
probe_location: actual-user-segment
evidence:
  - client-result
  - firewall-rule-log
  - destination-observation
```

This is an **illustrative data template**, not a firewall configuration or execution script.

### 3.1 Prerequisites for a Meaningful Test Case

Before running, confirm:

1. **Right source:** commands execute on an endpoint or probe inside the exact subnet, VRF, VLAN, pod, VPC, VPN role, and identity subject to policy. Running from a privileged admin laptop does not represent user workstations.
2. **Right target:** verify DNS-resolved IPs, VIP/load balancer, backend addresses, DNAT, and listening service.
3. **Right timing:** record UTC timestamp, policy version, recent changes, and maintenance window. Time- or identity-based policies can alter behavior.
4. **Control baseline:** a valid ALLOW test confirms probe and service health. A DENY test should pair with a positive control from an authorized source to the same service when feasible.
5. **Boundary evidence:** know which firewall, router, host policy, or cloud control is supposed to enforce the decision.
6. **Clear PASS/FAIL rules:** define strong signals; avoid equating “timeout = policy works.”

## 4. Actual-Path Verification Workflow

### Step 1 — Map Sources, Targets, and Segmentation Boundaries

Using business requirements and addressing tables, map the expected path: source → switch/VLAN → default gateway → VRF/route → firewall → NAT/overlay → target network → host firewall → service.

Ask:

- Are there **alternate paths** via site-to-site VPN, management network, guest Wi-Fi, secondary NIC, peering, transit gateway, or Internet?
- Does the default gateway sit on a firewall, router, or L3 switch? Can two endpoints talk **intra-zone** without traversing the firewall?
- Can policy routing, asymmetric routing, ECMP, or SD-WAN steer live traffic onto another path?
- Does SNAT hide the endpoint's real source IP from the firewall? Does DNAT/VIP mean the real target differs from the tested IP?

In Zero Trust or cloud models, **identity** and security labels/groups are also part of the source; IP alone may not reproduce policy behavior.

### Step 2 — Confirm Device State and Routing from the Exact Location

Example on an authorized Linux endpoint:

```bash
# Kernel's chosen egress path to DATA IP (run on actual USER host)
ip route get 203.0.113.10

# Check IPv6 route when dual-stack
ip -6 route get 2001:db8:20::10

# Verify target app hostname resolves properly
getent ahosts app.example.test
```

`ip route get` shows local kernel routing decisions under current parameters; **it does not prove** forwarding beyond the gateway. Also check VRFs/interfaces, routing tables, and namespaces if probing from containers or multi-homed hosts. IPv6 `2001:db8::/32` is likewise a documentation prefix.

Hops can be surveyed with TCP traceroute or tracepath on authorized systems:

```bash
# Inspect path toward an approved HTTPS service
traceroute -T -p 443 198.51.100.10
```

**Limitations:** routers and firewalls often suppress TTL exceeded replies; tunnels, NAT, ECMP, and security rules can hide hops or diverge from application flows. A traceroute stopping mid-path does not prove the firewall blocked packets at the last visible hop. Target port and probe method can also alter ECMP hashing.

### Step 3 — Test Flows That Must Be Allowed

From **USER**, check HTTPS to APP:

```bash
# Does TCP allow a handshake?
nc -vz -w 3 198.51.100.10 443

# Does TLS/HTTP complete to the intended hostname?
curl -v --connect-timeout 3 --max-time 8 \
  --resolve app.example.test:443:198.51.100.10 \
  https://app.example.test/health
```

`--resolve` forces `curl` to connect to the example IP while keeping the hostname for TLS/SNI and HTTP Host. This syntax is **illustrative**; adjust host/IP per infrastructure and call only authorized test endpoints. Never add `-k` to skip certificate checks in security conclusions. Services requiring auth may return `401` or `403`: distinguish **TCP/TLS passing segmentation** from **application-layer authorization**.

From **APP**, check the path to DATA:

```bash
# Run on APP, not USER
nc -vz -w 3 203.0.113.10 5432
```

Success proves TCP connectivity to the open port; to prove real application transactions work, test an authorized PostgreSQL handshake/health-check. Never use admin accounts or perform data writes merely to test segmentation.

### Step 4 — Test Flows That Must Be Blocked

From **USER**, probe the prohibited DATA port:

```bash
# Test S02, run from USER host in right zone and test identity
nc -vz -w 3 203.0.113.10 5432

# Test S05, USER must not SSH directly to APP
nc -vz -w 3 198.51.100.10 22
```

A DENY test succeeds only when all combined conditions hold:

- Traffic originates from the exact source zone and port/protocol, with timestamp and test ID.
- The target service is confirmed running from an authorized source, or equivalent proof exists.
- The expected blocking firewall/SG/ACL/NetworkPolicy records matching counters/logs/telemetry for the 5-tuple or identity context.
- No application session establishes at the target; where packet capture is used, align timestamps and paths.

**Misleading client states:**

| Client Observation | Possible Meanings | Valid Conclusion |
| --- | --- | --- |
| TCP handshake succeeds | TCP path to port is open; may pass multiple controls | Cannot mark DENY as PASS; investigate what permitted it |
| Timeout | Packet dropped, network outage, target off, broken return path, or NAT error | **Insufficient** to conclude segmentation blocked properly |
| `Connection refused` / TCP RST | Host or inline device actively rejected; port closed | Proves no TCP listener accepted; does not identify which control blocked |
| HTTP 401/403 | TCP/TLS and HTTP reached a responder; app denied permissions | Application-layer deny; L3/L4 segmentation did not necessarily block |
| DNS failure | Resolver/DNS policy/DNS path issue | Does not prove direct IP path is blocked |
| ICMP ping unanswered | ICMP filtered or host silent | Does not prove TCP/UDP services are blocked |

For **UDP**, silence is even harder to interpret: UDP has no handshake and services can ignore malformed datagrams silently. Check via valid application requests (e.g., DNS queries to an authorized resolver), target logs, and inline control logs; never use silent `nc -u` as final proof of blocking.

### Step 5 — Correlate Data Across Measurement Points

At authorized points, run **short, IP/port-filtered packet captures avoiding sensitive payloads**:

```bash
# On an authorized observation interface only; stop after at most 20 packets
sudo tcpdump -nni eth0 -c 20 \
  'host 203.0.113.10 and tcp port 5432'
```

Combine evidence to establish the actual path:

| Observation Point | What to Learn | Limitations |
| --- | --- | --- |
| Client | Were SYNs/requests sent and what replies arrived? | Client cannot see drops past its gateway |
| Gateway/route | Do next hop, VRF, PBR, and egress interface match intent? | Local RIB/FIB may not expose every overlay |
| Firewall/ACL | Do rule ID, action, zones, session ID, 5-tuple, and counters match? | Logs may be sampled or disabled on some rules |
| NAT / load balancer | Pre/post-translation IP/port, backend, and return path? | Tuples change; cannot match logs solely by original IP |
| Target host | Did packets reach NIC/host firewall; did service accept? | Missing packets may stem from wrong capture interface |
| SIEM / flow logs / IDS/IPS | UTC-synchronized event chain across boundaries? | NetFlow/VPC Flow Logs are aggregated and often delayed |

**For a valid blocked flow**, a clear example is: client logs TCP SYN toward DATA; inter-zone firewall logs `action=deny` matching source/destination/port at the same UTC time; DATA sees no incoming SYN; while an APP-to-DATA probe succeeds. If only a client timeout exists, record **INCONCLUSIVE**.

### Step 6 — Check Return Paths and State Tracking

Segmentation is not one-way only:

- On **stateful** firewalls, replies to permitted sessions must pass even without an inbound allow rule in reverse.
- On **stateless** ACLs or network ACLs, reverse rules for target addresses and ephemeral ports may be required.
- **Asymmetric routing** sends forward and return paths through different devices; stateful firewalls may drop unknown replies.
- **SNAT/DNAT** changes addresses/ports mid-path; logs on each side show different tuples.
- **Proxies/L7 gateways** split connections into two independent legs: client → proxy and proxy → backend. Test both legs, proxy permissions, and caller attribution.

Never conclude “the firewall blocked bidirectionally” from a single one-way test.

## 5. Pinpointing the Enforcement Point Across Multiple Layers

Suppose USER cannot reach DATA, yet the inter-zone firewall shows no deny logs. Causes could include routing bypassing the firewall, switch ACL drops, DATA host firewall drops, wrong source VLAN, unlogged firewall rules, or an inactive listener.

Isolation workflow:

```mermaid
flowchart TD
    A["Start from test case and UTC timestamp"] --> B{"Did source emit right tuple?"}
    B -->|No| C["Fix probe, DNS, local route, or source policy"]
    B -->|Yes| D{"Logs/counters at expected control?"}
    D -->|Yes| E{"Action matches expectation?"}
    E -->|Yes| F["Correlate at target and return path"]
    E -->|No| G["Investigate rules, priority, objects, session/NAT"]
    D -->|No| H["Check next hop, VRF, bypass, pre/post-boundary capture"]
    F --> I{"Sufficient evidence and healthy control?"}
    I -->|Yes| J["Record PASS or FAIL per policy"]
    I -->|No| K["INCONCLUSIVE: add measurement points"]
```

Avoid mistaking a single diagnostic tool for a final verdict: **traceroute only suggests paths**, **scans only observe reachability**, and **configs only state declared rules**. Strong evidence arises when all align with live flow observations.

## 6. Frequently Missed Paths

### 6.1 IPv6 and Dual-Stack

A system can block IPv4 cleanly while leaving IPv6 open. DNS returns both A and AAAA, and clients may choose IPv6 when supported. Every test case must state its address family; in dual-stack environments, run parallel IPv4 and IPv6 cases checking RA, default routes, IPv6 ACLs/firewalls, and cloud resources. **Never use IPv4 results to claim IPv6 is secure.**

### 6.2 Wi-Fi, VPN, and Remote Access

A user can enter via multiple paths: corporate Wi-Fi, guest Wi-Fi, role-based VPN, ZTNA, wired LAN, tunneled 4G, or contractor networks. Test identical source–target pairs per **actual connection type**, role, split-tunnel policy, and device posture. If VPN places traffic into a different VRF/zone, office LAN tests do not represent remote users.

### 6.3 DNS, VIPs, Load Balancers, and CDNs

Hostname/FQDN segmentation can drift from live IPs due to split-horizon DNS, round-robin, caching, NAT, or multiple backends. Record resolution output, TLS termination point, VIP, and backend at test time. For FQDN-based policies, check address refresh mechanics and failover impact. **DNS failure** and **firewall IP block** are distinct outcomes.

### 6.4 Cloud VPCs, Peering, and Hybrid Links

Inspect route tables, security groups, network ACLs, network firewalls, private endpoints, transit gateways, and on-premises routes together. Measure from the exact instance/subnet/security identity. An SG deny rule can be misread when traffic proxies through an intermediate instance. VPC peering or private endpoints can also create valid paths absent from on-prem firewall diagrams.

Cloud flow logs are aggregated metadata; an `ACCEPT` line reflects only that logging layer's decision—it does not prove the application transaction succeeded or that **every** control permitted it.

### 6.5 Containers, Kubernetes, and Service Meshes

Pods live on overlays with ephemeral IPs and NAT. Test **pod → pod**, **pod → service**, **pod → external endpoint**, and **external → ingress** by namespace and labels. Confirm the CNI actually enforces NetworkPolicy, including egress. In a service mesh, distinguish network TCP reachability to the sidecar from sidecar mTLS/authorization enforcement. Label, scheduling, node, or endpoint changes can shift effective policy.

### 6.6 Microsegmentation and Intra-Zone Paths

Two VMs/pods in the same subnet, VPC, or virtualization cluster may talk directly without crossing an inter-zone firewall. Where workload isolation inside a zone is required, test **east–west** pairs within the subnet under host/virtual firewall/identity policies. North–south perimeter tests miss these intra-zone paths.

### 6.7 NAT, Tunnels, and Asymmetric Paths

Traffic traversing SD-WAN, IPsec, GRE, or VXLAN may be classified by outer headers rather than inner addresses depending on the enforcement point. Identify where decapsulation occurs and where policies inspect inner vs. outer tuples. With NAT or proxies, correlate flows via session IDs, NAT translations, timestamps, and protocols rather than guessing sources from a single translated IP.

## 7. Scoring PASS, FAIL, and INCONCLUSIVE

Reliable records store **expected**, **observed**, and **evidence**, then score by definition:

| Classification | Minimum Criteria |
| --- | --- |
| **PASS — ALLOW** | Valid transaction follows intended path and produces expected app result; traces show no unexpected bypass paths |
| **PASS — DENY** | Test flow from right source/target/port is blocked by expected control, corroborated by logs/counters/observations and a working control check |
| **FAIL — ALLOW** | Valid business flow fails or takes an unauthorized path; probe errors ruled out before concluding |
| **FAIL — DENY** | Prohibited session/action reaches the service; evidence identifies the permitting path, boundary, or policy |
| **INCONCLUSIVE** | Missing visibility, broken target, unverified source, mismatched logs, or timeout alone |

Note that an individual **ALLOW** pass still requires scope evaluation: if policy allows only `TCP/443` yet USER also reaches `TCP/22`, the system fails overall even if `S01` passes alone.

Sample result record:

```yaml
test_id: S02
executed_at_utc: "2026-11-28T07:15:00Z"
source: 192.0.2.20
destination: 203.0.113.10
protocol: TCP
port: 5432
expected: deny
client_observation: "TCP connect timeout"
network_observation: "inter-zone firewall rule 204 action=deny matched"
destination_observation: "no matching SYN within aligned capture window"
control_check: "APP source to DATA:5432 succeeded"
verdict: PASS
notes: "Illustrative example; gather real evidence before scoring"
```

Treat logs and packet captures as potentially sensitive data: restrict viewer access, retention, and collection scope per policy. Sync timestamps via reliable NTP/NTS to avoid misordering events.

## 8. Real-World Scenario: Bypass via Management Path

An organization specifies USER may reach APP only over HTTPS; USER-to-DATA access is blocked. Operations checked the firewall config and saw `DENY USER → DATA:5432`. Yet an engineer discovers a dual-homed workstation (connected to both USER and management) can still reach the database.

The analysis below lists **hypotheses to verify**, not automatic conclusions:

1. **Identify real source:** `ip route get` on the dual-homed machine may select the management NIC rather than USER; the packet's source IP differs from the test case.
2. **Pull NAT/flow logs:** a proxy or management path may be forwarding and translating the source IP, so the USER → DATA DENY rule never matches.
3. **Isolate exact vantages:** probe from a single-homed USER VLAN host, an authorized management host, and the dual-homed host against the same target/port in one window.
4. **Check controls:** audit management subnet privileges, route leaking, host firewalls, VPN/ZTNA, and exception lists.
5. **Remediate to least privilege:** remove unnecessary paths, restrict authorized management sources, and enforce DATA accepting connections only from APP and approved admin sources. Retest post-fix with both ALLOW and DENY cases.

| Post-Fix Test | Expectation |
| --- | --- |
| Single-homed USER → DATA TCP 5432 | DENY at intended boundary |
| Dual-homed host in USER source context → DATA | DENY per USER policy |
| APP → DATA TCP 5432 | ALLOW, valid database transaction |
| Approved management → DATA on approved admin port | ALLOW with logging, auth, and approval |
| Unapproved management source → DATA | DENY |

The main lesson: **actual paths depend on source, routing, identity, and enforced controls**, so testing must seek reachable paths even when absent from intended diagrams.

## 9. Controlled Regression Automation

Once the segmentation matrix stabilizes, maintain a lightweight suite run after changes to firewalls, routes, cloud SGs, NetworkPolicies, VPNs, new apps, or topologies.

Recommended pipeline:

1. Load approved test cases with source/target/port/protocol, expectations, and owners.
2. Execute probes from **agents placed inside the exact zones**; tag run IDs and sync clocks.
3. Make bounded connections with short timeouts, no data-mutating payloads, and no load spikes.
4. Collect client output, firewall/cloud logs, and target telemetry within the same UTC window.
5. Score PASS/FAIL/INCONCLUSIVE per agreed criteria, archive evidence, and open tickets on drift.
6. Retest after remediation; store policy versions and traces for comparison.

A CI/CD check running from **one** central runner cannot replace representative probes across every zone, VRF, VPN, namespace, and cloud VPC. When expanding coverage, prioritize high-risk boundaries (USER → DATA, GUEST → INTERNAL, PROD → NONPROD, Internet → management), then add IPv6, failover, and backup paths.

### 9.1 Segmentation Quality Metrics

- **Policy coverage:** tested flows / critical matrix flows, broken down by zone and direction.
- **Evidenced verdict rate:** PASS/FAIL tests corroborated by control logs / total executed cases; track INCONCLUSIVE separately.
- **Unauthorized reachability:** prohibited source–target–service pairs that still succeed.
- **Drift:** live path changes vs. the prior run due to config/routing/DNS/NAT edits.
- **MTTR:** time from bypass detection to remediation and re-verification.

Never game metrics by dropping failing cases or testing only easily blocked ports; base the suite on risk and approved business requirements.

## 10. Actual-Path Acceptance Checklist

- [ ] Source/destination zones, IPs/FQDNs, identities, protocols, ports, session direction, and ALLOW/DENY expectations defined.
- [ ] Probes run from the exact VLAN/VRF/VPC/pod/VPN role subject to policy.
- [ ] DNS, VIPs, source/destination NAT, routes, and return paths checked.
- [ ] Firewall rules, ACLs/SGs/NetworkPolicies, and host controls verified in the data plane.
- [ ] For DENY cases, target service verified live from a valid source and block evidence captured at the enforcement point.
- [ ] For ALLOW cases, protocol layer and expected application result verified.
- [ ] Key edge cases tested: IPv6, management networks, Wi-Fi, VPN, cloud/overlay paths, proxies, and intra-zone flows.
- [ ] UTC timestamps, config/rule versions, logs, and test limitations recorded.
- [ ] Clearly classified PASS, FAIL, or INCONCLUSIVE; owners assigned and FAILs retested.
- [ ] Critical flows added to post-change network regression suites.

## 11. Self-Assessment Questions

1. Do two endpoints on different VLANs automatically lack reachability to one another? Why or why not?
2. An `nc` test returns a timeout; what additional data is required to conclude the firewall enforced DENY?
3. Why is an IPv4 block rule insufficient to prove a dual-stack application is safely segmented?
4. When the firewall logs ALLOW yet the application returns HTTP 403, how do you distinguish segmentation vs. authorization results?
5. How must tuples and sessions be correlated to trace the real source of a flow crossing NAT or a proxy?
6. In a multi-layer cloud stack (SG/NACL/routes), where should probes originate and where should evidence be collected?
7. Why must new connections be tested in the reverse direction rather than relying on stateful reply packets?

**Reference guidance:** RFC 5737 (IPv4 documentation blocks), RFC 3849 (IPv6 documentation prefix), firewall/SD-WAN/VPN vendor docs, organizational segmentation and access standards, plus NetworkPolicy, VPC flow logs, or observability documentation for your target platform.
