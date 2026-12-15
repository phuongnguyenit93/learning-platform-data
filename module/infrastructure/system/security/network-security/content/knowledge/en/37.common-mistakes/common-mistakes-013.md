# Failing to Test When Topology Changes

## 1. Mistake: Network Topology Changes While Security Assumptions Stay Static

An operations team adds an interconnect between two data centers to improve availability. After configuring routing and confirming applications work, the team closes the change ticket. Days later, the SOC discovers that machines in the user network can connect to administrative services previously accessible only from the management VLAN. Not a single firewall rule changed, yet **the actual path of traffic changed**: the new route steers packets through a point lacking equivalent segmentation policy.

This is a classic mistake in **network security**: assuming a topology change affects only availability or performance, so verifying ping or application reachability suffices. In reality, changing VLANs, VRFs, routes, tunnels, VPNs, SD-WAN, NAT, cloud peering, Wi-Fi, load balancers, or backup links can alter **who can reach whom, which controls packets traverse, which return path replies follow, and which sensors still observe traffic**.

This lesson belongs to the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module. Skills in segmentation, firewalls, VPNs, IDS/IPS, DNS, traffic monitoring, threat modeling, and cloud architecture all apply whenever topology shifts. The goal is learning how to verify **actual post-change behavior**, not merely confirming new configs applied.

After this lesson, learners can:

1. Explain why topology changes can invalidate security controls even when firewall configs remain untouched.
2. Identify flow paths that must be tested when adding routes, VLANs/VRFs, tunnels, cloud peering, or HA paths.
3. Build an **ALLOW and DENY** test matrix covering forward paths, return paths, and trust zones.
4. Distinguish an unreachable service from proof it was blocked by the **right control**.
5. Design pre-, mid-, and post-change workflows, including failover and rollback tests.
6. Gather evidence from sources, gateways, firewalls, hosts, IDS/IPS, and SIEM for reliable sign-off.

> Commands in this lesson are strictly for lab environments or authorized assets/tests. Probe from exact endpoints registered in the change plan, rate-limit traffic, and avoid broad scanning across production networks.

## 2. Understanding Topology, Control Plane, and Data Plane

**Network topology** is the physical and logical connectivity structure across devices, interfaces, network zones, virtual networks, tunnels, and services. A complete topology model must account for at least these layers:

| Layer | Components | What a Change Can Cause |
| --- | --- | --- |
| Physical / L2 | Cabling, switches, trunks, VLANs, STP, MLAG, APs, SSIDs | Hosts appear in different broadcast domains or VLANs; unintended bridging paths |
| L3 | Subnets, gateways, static/dynamic routes, VRFs, policy routing | New paths between zones, route leaks, traffic looping, or hitting different gateways |
| Overlay / WAN | IPsec, GRE, VXLAN, SD-WAN, MPLS, transit networks | Alternate tunnels/next hops; packets classified by inner or outer headers |
| Security | Firewalls, ACLs, SGs/NACLs, IDS/IPS, host firewalls, NetworkPolicy | Controls bypassed, policies applied in wrong context, degraded visibility |
| Identity / access | VPN, ZTNA, NAC/802.1X, roles, device groups | Same user receives different source zone/network privileges |
| Services | DNS, NAT, proxies, VIPs, load balancers, service discovery | Actual source or target addresses shift after resolution/translation |
| Cloud/containers | VPC/VNet, peering, route tables, private endpoints, CNI, service mesh | East–west and hybrid paths diverge from traditional diagrams |

Three perspectives must remain separate:

- **Intent:** policy states GUEST must not reach DATA; APP may reach API over TCP/443.
- **Control plane:** route tables, VLAN mappings, firewall rules, security groups, route advertisements, and objects showing how devices intend to handle traffic.
- **Data plane:** which interfaces, zones, NAT, backup paths, and host firewalls real packets from a given source traverse; actual result is allow, deny, or failure.

Before/after config snapshots show only part of the **control plane**. To verify segmentation, **originate requests from representative source points** and reconcile telemetry along the path. Notably, a technically valid route does not mean the new path satisfies trust policy.

### 2.1 Example of Two Paths with Different Control Levels

Before change:

```mermaid
flowchart LR
    U["USER VLAN"] --> G1["Gateway / VRF USER"]
    G1 --> F["Inter-zone firewall"]
    F --> D["DATA subnet"]
    F -. "DENY USER → DATA" .-> SIEM["SIEM"]
```

After change, a backup link allows routing from VRF USER through an intermediate router:

```mermaid
flowchart LR
    U["USER VLAN"] --> G1["Gateway / VRF USER"]
    G1 --> F["Inter-zone firewall"]
    F --> D["DATA subnet"]
    G1 --> R["New transit / router"]
    R --> D
    R -. "Path lacks equivalent control" .-> X["Gap requiring testing"]
```

The diagram is a **lesson hypothesis**; adding a route alone does not automatically create a bypass. A bypass exists only if the router/gateway has forwarding paths, policies, and source permissions sufficient to carry traffic to DATA. Testing must confirm those conditions via real packets, route/ACL/flow logs, and destination observations.

## 3. Topology Changes That Frequently Create Subtle Gaps

| Change | Common Mistake | Security Risk | Required Additional Checks |
| --- | --- | --- | --- |
| Add VLAN / edit trunk | Check only whether devices get new IPs | Sensitive VLANs leak to unintended switches/ports | VLAN membership, trunk allowlists, L2 paths, NAC, DENY flows |
| Move default gateway / L3 device | Check only reachability | Packets skip legacy firewall/ACL | Routes/FIB, actual interfaces, rule counters, observation points |
| Add VRF route leaking | Verify valid routes then close change | Previously isolated zones can now talk | Pairwise VRF tests; check prefixes/next hops and denies |
| Enable HA / ECMP backup paths | Test only primary path | On failover, traffic skips sensors or hits different firewall | Test each path state, policy parity, symmetric return |
| Change SD-WAN/IPsec VPN | Check only tunnel up | Traffic enters wrong zone/route; broken split tunnel | Inside tunnel, post-NAT source IP, routes to sensitive zones |
| Change NAT / proxy / load balancer | Check only URL response | Policy source/dest identities shift or origin reachable directly | Pre-NAT/post-NAT tuples, VIP/backend, origin ACLs |
| Cloud peering/transit | Check only two VPCs connect | Unintended paths opened via routes/SGs/NACLs/host policies | Test from exact subnet/role, route tables, accept/reject logs |
| Add Wi-Fi SSID / edit NAC | Check only Internet works | Guest/BYOD devices gain internal paths | SSID→VLAN→VRF mapping, GUEST→INTERNAL DENY |
| Enable IPv6 | Test only IPv4 | Hostnames get AAAA; IPv6 firewall allows out-of-policy | Dual-stack tests and dedicated IPv6 policy |
| Migrate workload/pod | Check only health endpoint | NetworkPolicy/CNI/mesh assigns different labels or zones | Pod-to-pod, ingress/egress, labels, namespaces, egress gateway |
| Change DNS or private endpoint | Test domain only from internal DNS | Clients hit public IP instead of private, skipping controls | A/AAAA, resolver paths, target routes, logging |
| Relocate IDS/IPS/NDR sensor | Check only whether SIEM still receives data | Sensor blinded on new route or receives duplicates | Detection tests per route, span/tap/flow coverage |

**Common pattern:** changes do not have to touch a single `deny` line on the firewall to alter the path from source to destination. Test **security invariants** after every architectural change.

## 4. Root-Cause Analysis of Faulty Conclusions

### 4.1 "Ping Works So It's Fine"

A successful ICMP echo proves ICMP replies arrived between source and destination at test time. It **does not** prove TCP/443 works, TLS sessions validate, apps authorize requests, or TCP/5432 blocks remain intact. ICMP may be filtered separately while other protocols follow different rules.

**Fix:** test the exact required protocols/ports and application behaviors, and run **DENY** cases for prohibited flows.

### 4.2 "Firewall Rules Didn't Change So Segmentation Didn't Change"

A rule may stay intact yet no longer sit on the packet's path. Conversely, new routes can steer packets into a different rule because zones/interfaces, post-NAT addresses, or workload labels shifted. Rule precedence and object groups can also shadow or widen earlier rules.

**Fix:** reconcile routes, zones, NAT, sessions, and rule hits; use captures/logs at the expected enforcement point to prove packets traversed it.

### 4.3 "Traceroute Stopped at the Firewall So Packets Are Blocked"

Traceroute relies on TTL/hop limits and ICMP or probe replies. Some devices drop replies, tunnels hide hops, and ECMP picks different paths by 5-tuple. The last visible hop **does not equal** where packets dropped.

**Fix:** combine routes, flow logs, firewall counters, and client/target observations; verify with the exact application protocol and port.

### 4.4 "Timeout Proves the DENY Rule Works"

Timeouts can result from a stopped target, unlistening service, wrong DNS, broken routes, broken return paths, or a different control blocking. A passing DENY test must identify **the expected rule or boundary enforcing**, paired with a positive control showing the target is alive from an authorized source.

**Fix:** results lacking evidence must be scored **INCONCLUSIVE**, never marked PASS.

### 4.5 "We Tested the Primary Path So the Backup Path Must Match"

When HA failover or ECMP picks another next hop, traffic may cross a peer firewall, ACL, or tunnel with non-equivalent policies. Asymmetric return paths can also cause stateful firewalls to miss sessions and drop replies.

**Fix:** test both primary and critical backup states, verifying policy parity, return paths, and sensor visibility.

### 4.6 "One Test Machine Represents All Users"

Admin machines may sit on the management VLAN with broader policies than user laptops. VPN users have different roles than guests, while cloud workloads and Kubernetes pods face distinct network conditions. Testing from the wrong source creates false confidence.

**Fix:** run probes from each zone, VRF/VPC/SSID, identity, and device class requiring verification.

## 5. Translating Topology into a Security Invariants Matrix

Example lab environment with five zones:

| Zone | Example Host | Access Rights |
| --- | --- | --- |
| **USER** | `10.10.10.20` | Connects only to APP applications over HTTPS |
| **APP** | `10.20.20.10` | Allows application to reach DATA on TCP/5432 |
| **DATA** | `10.30.30.10` | Accepts DB connections from approved APP |
| **MGMT** | `10.40.40.10` | Only approved bastion/admin reaches management ports |
| **GUEST** | `10.50.50.20` | Reaches only Internet/DNS per guest policy |

Intended paths: USER → firewall → APP; APP → firewall → DATA; GUEST barred from internal networks; MGMT uses an isolated admin path. This is a lab illustration, not recommended production address space.

### 5.1 Before-and-After ALLOW/DENY Matrix

| Test ID | Actual Source | Destination | Flow | Expected | Why Important |
| --- | --- | --- | --- | --- | --- |
| T01 | USER | APP | TCP/443 | **ALLOW** | Ensures business functionality |
| T02 | USER | DATA | TCP/5432 | **DENY** | Prevents bypassing USER → DATA segmentation |
| T03 | APP | DATA | TCP/5432 | **ALLOW** | App maintains DB connectivity |
| T04 | GUEST | MGMT | TCP/22 | **DENY** | Guest Wi-Fi cannot enter admin plane |
| T05 | USER | MGMT | TCP/22 | **DENY** | Users cannot shortcut into admin devices |
| T06 | Approved MGMT/bastion | Managed devices | Admin SSH/HTTPS | **ALLOW** per RBAC | Operations retains valid admin path |
| T07 | DATA | USER | New TCP session to test-specified port | **DENY** | Verifies reverse initiation direction |
| T08 | Equivalent IPv6 probe | Equivalent IPv6 dest | Business and prohibited flows | Per IPv6 policy | Prevents paths outside IPv4 |
| T09 | Dedicated USER/VPN identity | APP/DATA | Role-matched flows | Per role | Ensures remote-path edits do not widen rights |
| T10 | Probe from backup site | APP/DATA | Permitted and prohibited flows | Per site policy | Validates failover and new WAN links |

On **stateful** devices, reply packets for established T01/T03 sessions differ from **new connections** in T07. On **stateless** ACLs/NACLs, specify rules for both forward and return directions, including ephemeral ports. Expectations must specify session state rather than vaguely stating "block reverse direction."

### 5.2 Sample Test Case Stored Alongside Change Records

```yaml
test_id: T02
change_id: CHG-NET-2026-117
purpose: "USER must not connect directly to DATA"
source:
  zone: USER
  host: 10.10.10.20
  identity: lab-standard-user
destination:
  zone: DATA
  host: 10.30.30.10
transport: tcp
destination_port: 5432
session: new
expected: deny
expected_enforcement: inter_zone_firewall
required_evidence:
  - probe_result_and_utc_time
  - firewall_rule_hit_or_equivalent_telemetry
  - destination_observation_if_available
positive_control: "APP -> DATA TCP/5432 must remain ALLOW"
topology_states:
  - primary_path
  - failover_path
```

This template models test data, not a firewall config file. When resources use FQDNs or NAT/VIPs, also record DNS answers, pre/post-NAT addresses, and active backends at test time.

## 6. Standard Pre-Change Procedure Before Altering Topology

### Step 1 — Define Change Scope and Blast Radius

List affected devices, interfaces, VLANs, subnets, VRFs, VPCs/VNets, tunnels, routing policies, NAT, DNS, firewalls, and sensors. Assess whether the change creates **transitive reachability** through an intermediary.

Key questions:

- Which sources could reach targets pre-change, and which **must not** reach them?
- Which security controls does the planned path cross? Are alternate VPN/peering/management paths created?
- Which IP groups, security groups, route advertisements, or objects must update?
- Could a new link turn two previously isolated zones into L3- or L2-connected neighbors?
- Where do IDS/IPS, NDR, WAF, DNS filtering, and SIEM ingest traffic? Will sensors still see flows after rerouting?
- Are sensitive services such as auth, NTP, DNS, databases, or the management plane within blast radius?

Document **exceptions to revisit**, such as existing emergency tunnels, legacy ANY rules, or temporary approved route leaks.

### Step 2 — Capture Comparable Baseline

Save **pre-change** state: intended diagrams, relevant route and policy tables, ALLOW/DENY test outcomes, app health, rule-hit logs, and timestamps.

For L3 and firewalls, capture:

- Prefixes and next hops by VRF, interface, priority/metric, and route source.
- ACL/firewall rule IDs, zone mappings, NAT translations, session state.
- DNS A/AAAA for services behind VIPs/dynamic endpoints.
- Tunnel states, primary/backup paths, and health checks.
- Sensor coverage and enabled log sources.
- Test results for both **permitted** and **prohibited** flows from exact zones.

**Baselines must describe live behavior, not just configuration.** If T02 already failed pre-change, document the backlog item rather than blaming the new topology for everything.

### Step 3 — Model New Paths and Risks

```mermaid
flowchart TD
    A["Planned topology change"] --> B["List sources/dests and path states"]
    B --> C["Compute reachability, routes, NAT, zones, identity"]
    C --> D{"Crosses trust boundary?"}
    D -->|Yes or unclear| E["Add controls / DENY tests / owner review"]
    D -->|No| F["Verify business ALLOW flows"]
    E --> G["Build test matrix and rollback"]
    F --> G
    G --> H["Approve change"]
```

Review architecture by asking **"from the same source point, which controls do packets traverse in each topology state?"** This catches bypass flaws missed by reviewing firewall diffs alone.

### Step 4 — Prepare Rollback and Stop Conditions

A responsible change plan prepares:

1. Related config snapshots/diffs, rollback steps, and protection for management access.
2. Change window, implementer identity, owner, and on-call/SOC contacts.
3. Change sequence, progression gates, and checkpoints after each stage.
4. Non-skippable minimum tests: critical business flows, unauthorized sources to DATA/MGMT, backup-path tests.
5. Error/packet-loss/app-fault/bypass thresholds triggering immediate halt.
6. How to verify **rollback took effect** on control and data planes, even with slow route convergence.

Changes lacking an equivalent staging environment still require an **approved production test plan** with lightweight probes and monitoring, noting limitations versus a lab.

## 7. Testing Workflow During and After the Change

### 7.1 Phased Rollout

For divisible changes, activate one link/site/tunnel at a time and test before expanding. After each step, inspect routes, policies, and monitoring; log UTC timestamps, enforcing devices, and revisions. Account for **convergence times** in dynamic routing/SD-WAN/cloud and refresh intervals for DNS/NAT/sessions: immediate results can differ from steady-state results.

### 7.2 Run Tests from Exact Sources

On **Linux lab probes**:

```bash
# Outbound route kernel picks toward DATA
ip route get 10.30.30.10

# Test T03: run from approved APP host
nc -vz -w 3 10.30.30.10 5432

# Test T02: run from USER host, same target/port, expect DENY
nc -vz -w 3 10.30.30.10 5432

# Test T01: run from USER host to APP
curl -v --connect-timeout 3 --max-time 8 https://app.example.test/health
```

The `nc` lines are meaningful only when **run from two distinct hosts as described**; running all from one machine produces misleading conclusions. `app.example.test` is a placeholder hostname to replace with an approved test service with verified TLS. `nc` tests TCP handshake reachability, not business logic or app-layer authorization.

On **Windows probes** in the exact zone:

```powershell
# Measure TCP reachability from lab endpoint
Test-NetConnection 10.30.30.10 -Port 5432

# Observe path from that host to DATA (reference signal)
tracert 10.30.30.10
```

Trace, ping, and route commands provide **supporting** evidence. Alone, they cannot prove the entire forwarding path or exact drop point.

### 7.3 Reconcile at Firewalls and Destinations

A DENY test case needs at minimum:

1. Real probe evidence originated from the **right zone, route, and identity** in the same UTC window.
2. Logs/counters at the **expected control** showing matching source, destination, protocol, port, and action—or equivalent dataplane evidence.
3. Confirmation the target service **is alive** from an authorized source, avoiding mistaking app failure for firewall deny.
4. Destination-side observation where feasible to check whether packets arrived before being rejected by a host firewall.
5. NAT/route/session correlation if tuples transform between hops.

Bounded **lab packet captures** may be used if authorized:

```bash
# On exact lab measurement interface; stops after 20 packets
sudo tcpdump -nni eth0 -c 20 'host 10.30.30.10 and tcp port 5432'
```

Note: seeing a SYN leave the client does not prove it reached the firewall; seeing no SYN on one interface does not prove it missed the host via an alternate path. Pick the right interface, sync clocks, and match logs with rules/sessions/NAT.

### 7.4 Verify Sensors and Detection Capability

Topology shifts can leave firewalls blocking properly while **IDS/IPS/NDR lose visibility** on part of traffic. Run registered benign test signals (such as a non-exploitative lab canary connection) to confirm:

- Collectors continue receiving logs from firewalls/routers/hosts over the new path.
- Test events record accurate source, destination, zone, and timestamps.
- Sensors on SPAN/TAP/flow exporters do not miss traffic during failover.
- Security alerts still fire when traffic selects new tunnels/VPCs/VRFs.
- No duplicate events skew counts or confuse timelines.

**Never generate real attack traffic just to test coverage** when canary probes, segmentation checks, or log fixtures within approved scope answer the question. When using synthetic fixtures, note explicitly they test **pipeline/detection logic**, not live network sensor visibility.

## 8. Testing Backup Paths and Partial Failures

The most overlooked area is **failover**, because systems appear healthy while primary paths stay up.

```mermaid
flowchart TD
    A["New topology active"] --> B["Test PRIMARY: ALLOW + DENY + telemetry"]
    B --> C{"Pass?"}
    C -->|No| R["Isolate and roll back per plan"]
    C -->|Yes| D["Switch to approved backup path in lab/change window"]
    D --> E["Test BACKUP: ALLOW + DENY + return path"]
    E --> F{"Policy parity and sensor coverage intact?"}
    F -->|No| R
    F -->|Yes| G["Restore primary state / simulate failback"]
    G --> H["Re-check sessions, route convergence, app, and alerts"]
    H --> I["Evidence-backed acceptance"]
```

### 8.1 Issues Commonly Surfacing During Failover

- **Policy parity:** firewall B lacks a deny rule present on firewall A, or security objects are out of sync.
- **Asymmetric routing:** packets leave via firewall A and return via B; stateful appliances lack session state.
- **ECMP:** two probes with different source ports hash to different next hops; one probe does not cover all hash paths.
- **Tunnel fallback:** backup routes use less-restricted tunnels/VRFs or fall back onto public Internet.
- **NAT/session continuity:** post-failover public source IP changes, resetting sessions or violating auth allowlists.
- **Route convergence:** during reroutes, transient segmentation gaps appear or traffic crosses alternate controls.
- **Telemetry parity:** exporters on backup links lack configuration; SOC sees link-up status without flow data.

Some systems prohibit intentionally cutting production links to test; in those cases, validate via staging, control-plane simulation, or approved maintenance windows, and clearly mark production failover as **NOT TESTED** until proper evidence exists.

## 9. Specific Contexts Requiring Expanded Test Suites

### 9.1 VLANs, Trunks, and Wireless Networks

When changing trunk ports or VLAN mappings, verify which VLANs live interfaces carry, that access ports belong to the right zones, and that guest isolation/NAC remain intact. Assigning a guest SSID to an internal VLAN can bypass multiple L3 firewall rules enforced elsewhere.

Test from **real devices on the exact SSID/port**, confirming DHCP, DNS, gateway, NAC role, and DENY flows to DATA/MGMT. Never test solely from an admin laptop that belongs in the management VLAN.

### 9.2 VRF Route Leaking and MPLS/SD-WAN

Route leaking may intentionally expose shared services across VRFs, yet requires prefix, next-hop, and traffic-segmentation constraints. When adding SD-WAN/MPLS links, test across sites, underlays/overlays, zone tags, and policy enforcement points. Separating routes into VRFs does not block all traffic if an L3 bridge exists elsewhere.

### 9.3 Cloud VPC/VNet Peering and Hybrid

Peering or transit gateways open **potential reachability**, while actual traffic depends on route tables, security groups, NACLs, cloud firewalls, host firewalls, and IAM/endpoint policies. Test from exact subnets, instance identities, or workloads; record route selections and cloud flow logs.

`ACCEPT` in a cloud flow log reflects only the decision at the logged layer, not proof the application accepted the request. Likewise, a DENY rule in a security group does not rule out indirect paths through proxies or intermediate instances. For hybrid on-prem ↔ cloud, verify controls on both ends.

### 9.4 Kubernetes and Container Networking

Pods rescheduling across nodes or CNI upgrades can shift the dataplane, NAT, and `NetworkPolicy` enforcement. Write tests for **pod→pod, pod→service, pod→external, ingress→service** by namespace, labels, and service accounts. With service meshes, test L7 authorization/mTLS alongside L3/L4 probes; succeeding at TCP connect to a sidecar does not mean application requests are allowed.

### 9.5 DNS, VIPs, and IPv6

Logical topology also shifts when DNS points to another region or a load balancer drains to new backends. Record A/AAAA, TTLs, VIPs, DNS resolvers, backend selection, and NAT/return paths. With dual-stack, critical policies need both IPv4 and IPv6 tests; **passing IPv4 DENY does not imply IPv6 DENY passes**.

## 10. Scoring Results: Never Turn Missing Data into PASS

| Verdict | Minimum Criteria | Example |
| --- | --- | --- |
| **PASS — ALLOW** | Exact-source probe reaches service as required; route/control evidence and expected app behavior | APP → DATA TCP/5432 completes handshake and valid health check |
| **PASS — DENY** | Exact-source probe blocked at expected boundary; control target healthy; logs/counters/observations match | USER → DATA TCP/5432 denied by inter-zone firewall |
| **FAIL — privilege expansion** | Out-of-policy flow reaches service or crosses trust boundary | GUEST → MGMT SSH unexpectedly completes handshake |
| **FAIL — availability loss** | Valid flow breaks due to new topology or return path | APP → DATA dropped when traffic shifts to firewall lacking session |
| **FAIL — visibility** | Live traffic occurs while mandatory telemetry/sensors miss it | Sensor misses canary flow over backup tunnel |
| **INCONCLUSIVE** | Missing evidence, wrong probe point, target down, or timeout alone | No deny rule/log found while service wasn't listening |
| **NOT TESTED** | Planned path, protocol, or topology state not yet run | Lacks authorization to test production failover |

Maintain separate verdicts per **topology state** (primary, backup, failback), **IPv4/IPv6**, **network role**, and **port/protocol**. A passing test from APP cannot substitute for tests from GUEST, VPN users, or cloud workloads.

### 10.1 Sample Post-Change Evidence Record

```yaml
change_id: CHG-NET-2026-117
test_id: T02
topology_state: backup_path
executed_at_utc: "2026-11-28T08:10:00Z"
probe:
  source_zone: USER
  source_ip: 10.10.10.20
  destination: 10.30.30.10
  protocol: tcp
  port: 5432
expected: deny
observed:
  client: "TCP connection timed out"
  firewall: "rule FW-USER-DATA-DENY matched, action=drop"
  destination: "no matching SYN in approved capture window"
positive_control:
  source_zone: APP
  destination: 10.30.30.10
  result: "connection successful"
verdict: PASS
evidence_refs:
  - "flowlog-20261128-0810"
  - "probe-t02-backup"
notes: "Illustrative example; real verdicts must rest on collected evidence"
```

**Evidence requires context.** Logs from a different firewall, different topology state, or non-overlapping timestamps do not prove the block point. Specifically, NAT alters source IPs and proxies open new sessions with distinct tuples; correlate request/session IDs where available.

## 11. Scenario: Route Leak After Redundant Network Upgrade

### 11.1 Context

An enterprise maintains USER, APP, DATA, and MGMT networks. Policy mandates: USER accesses APP only via HTTPS, APP connects to DATA via TCP/5432, and USER must never connect directly to DATA. Networking deploys a **backup transit router** to speed recovery if the primary firewall fails. Testers see servers exchanging traffic normally with zero app errors and close the ticket.

Later, a probe from a USER host succeeds on TCP/5432 to DATA. In this simulated exercise, the new transit route advertised the DATA prefix into the routing table used by USER and offered a forwarding path bypassing the inter-zone firewall. Not every route advertisement automatically creates a bypass: here, forwarding and permissive ACLs/host policies also let the session through.

```mermaid
flowchart LR
    U["USER 10.10.10.20"] --> G["USER gateway"]
    G -->|"Legacy path"| F["Inter-zone firewall"]
    F -->|"DENY USER→DATA"| D["DATA 10.30.30.10"]
    G -->|"New transit path"| T["Backup router"]
    T -->|"Flow bypasses firewall"| D
    F -. "Misses transit flow" .-> SOC["SOC"]
```

### 11.2 Data Collected in the Lab

| Source | Observation | Interpretation |
| --- | --- | --- |
| USER client | `nc -vz -w 3 10.30.30.10 5432` succeeds | USER reaches TCP/5432 out of policy |
| APP | DB connection still succeeds | Permitted business flow remains working |
| USER gateway | Next hop to DATA prefix changed to transit router | Path diverged from baseline |
| Inter-zone firewall | Zero hits from USER to DATA during test window | Insufficient alone to prove bypass, yet signals route check |
| Transit router | Forwarded flow matches source/destination | Packets actually traverse the new path |
| DATA | Host/DB logs show connection from unapproved source | Confirms flow reached target |
| SIEM | No deny alert because legacy-path sensor missed traffic | Visibility dropped when topology changed |

### 11.3 Remediation Approach

1. Halt expansion of the new topology, preserve evidence under the ticket, and alert security/owners.
2. Inspect route leaks, next hops, forwarding, zone policies, NAT, ACLs, and return paths; identify which control was expected to block.
3. Within an approved lab/change window, revert the route or deploy equivalent enforcement on the transit path. Never widen rules just to keep apps running.
4. Re-test **USER → DATA DENY**, **APP → DATA ALLOW**, and **USER → APP HTTPS ALLOW** across both primary and backup paths.
5. Test **failback** and verify firewalls/NDR/SIEM observe events along the intended paths.
6. Update topology diagrams, route-change controls, test matrices, and reachability-drift alerts.

### 11.4 Root Cause

The root cause was not merely "forgetting a deny rule." Change procedures checked only **connectivity of permitted flows**, failing to evaluate **which sources could reach DATA after adding the route**. Post-change diagrams lacked control checkpoints and negative test cases, allowing a bypass to persist while services looked healthy.

## 12. Automating Regression Testing When Topology Changes

In environments with many sites, VPCs, VLANs, and policies, manual testing easily misses paths. Both **configuration checks and behavioral tests** can be automated into the change lifecycle.

### 12.1 Two Complementary Testing Layers

| Layer | Tools/Methods | Value and Limitations |
| --- | --- | --- |
| **Static/control-plane** | IaC route/ACL/security-group checks, policy-as-code, network reachability analysis | Catches wrong scope, route leaks, policy widening pre-deploy; cannot prove live packets follow exact paths |
| **Dynamic/data-plane** | Probes from each zone, app connections, flow logs, canaries, failover tests | Verifies actual behavior; coverage depends on probe placement, schedule, and topology state |

Every topology change should require a minimum suite:

- **Positive tests:** business flows that must work.
- **Negative tests:** security boundaries forbidden to cross.
- **Failover/failback:** plausible topology states.
- **Observability tests:** sensors, log collectors, and alerts actually receive data.
- **Regression tests:** out-of-scope flows sharing the same gateway, VRF, firewall, or tunnel.

### 12.2 Sample Pseudo-Workflow

```text
INPUT: change_record, approved_flow_matrix, topology_states

validate_change_metadata(change_record)
snapshot_prechange_routes_policies_and_baseline()

FOR each approved_state in topology_states:
    activate_state_only_in_authorized_lab_or_change_window()
    verify_routing_nat_zone_and_sensor_coverage()

    FOR each flow_case in approved_flow_matrix:
        observe_probe_from_actual_source_zone(flow_case)
        correlate_client_control_and_destination_evidence()
        verdict = PASS | FAIL | INCONCLUSIVE | NOT_TESTED
        attach_results_to_change_record()

    IF critical_negative_test_is_FAIL:
        stop_rollout_and_trigger_approved_rollback()

compare_before_after_reachability_and_detection()
record_unverified_states_and_residual_risk()
```

This pseudocode illustrates process orchestration only—not a script controlling routers or cutting production links automatically. Live tests require authorization, change windows, rate limits, recovery plans, and accountable owners.

### 12.3 Events That Should Trigger Testing

Consider running regression tests upon any of: VRF route import/export edits, BGP/OSPF policy updates, added peering routes, security group/NACL changes, VPN/SD-WAN edits, workload migrations, CNI/NetworkPolicy updates, HA role switches, NAT/VIP updates, DNS/private endpoint changes, or VLAN/NAC/SSID edits. Triggers can originate from IaC pipelines, ITSM, or drift monitors.

Do not trigger tests solely on **firewall commits**: routing, cloud APIs, and physical topology can change independently of the firewall.

## 13. Quality Metrics and Backlog Governance

| Metric | Interpretation |
| --- | --- |
| **Trust-zone coverage** | Percentage of critical source–destination–protocol pairs with both ALLOW/DENY specs and representative probes |
| **State coverage** | How many planned primary, backup, failback, and convergence states were tested |
| **Negative test pass rate** | Share of prohibited flows backed by block evidence at expected controls |
| **Unauthorized reachability** | Out-of-policy connections confirmed post-change |
| **Visibility coverage** | Share of paths whose logs/probes reconcile with sensors/SIEM |
| **Change escape rate** | Segmentation flaws or blind spots found post-acceptance instead of pre-acceptance |
| **Evidence completeness** | Share of tests recording timestamp, source, dest, topology state, and right control logs |
| **Rollback readiness** | Share of changes with tested rollback scripts and explicit stop criteria |
| **Drift detection latency** | Time from live route/policy diverging from baseline until detected |

A high PASS rate can mislead if tests ran only on the primary path and omitted DENY flows. Report **coverage first**, then PASS rates.

## 14. Pre-Closure Checklist for Topology Changes

### Preparation

- [ ] Before/after topology diagrams/maps exist, including backup paths and trust boundaries.
- [ ] Identified potentially affected sources, destinations, zones, VRFs, VPCs, SSIDs, VPN roles, and workloads.
- [ ] Assessed route leaks, NAT, asymmetric paths, firewalls/ACLs/SGs/NACLs, host policies, IDS/IPS, and monitoring.
- [ ] Built **ALLOW and DENY** matrix by protocol/port, source identity, session direction, and IP family.
- [ ] Captured baseline routes/policies/logs and pre-change test results.
- [ ] Phased rollout, rollback, stop points, owners, and approved window are ready.

### Post-Change

- [ ] Confirmed control-plane convergence and that live interfaces/next hops/zones match design.
- [ ] Tested ALLOW from exact sources and verified app behavior, not merely ping.
- [ ] Tested DENY from unauthorized zones with logs/counters/observations at expected controls.
- [ ] Verified return paths, NAT/VIPs, IPv6, VPN/cloud/overlays, and in-scope secondary links.
- [ ] Tested failover/failback states as authorized; untested states marked **NOT TESTED**.
- [ ] Confirmed IDS/IPS/NDR, flow logs, and SIEM still observe traffic on new paths.
- [ ] Reconciled UTC timestamps, before/after configs, rule IDs, and evidence for every test case.
- [ ] Recorded PASS, FAIL, INCONCLUSIVE clearly; fixed/rolled back critical failures before sign-off.
- [ ] Updated topology inventory, threat model, test matrix, and regression schedules.
- [ ] Post-deployment owner, drift alerts, and re-test triggers are active if routes/policies shift again.

## 15. Self-Check Questions

1. Why do unchanged firewall rules not prove segmentation remains effective after adding a transit link?
2. How does inspecting a routing table differ from verifying the data plane?
3. What does a successful ping prove, and what does it fail to prove about application access?
4. Why is a timed-out DENY test insufficient to score PASS? Name at least three alternative causes.
5. When shifting traffic onto a backup path, how must policy parity, return paths, and sensor visibility be checked?
6. What security consequence can arise from changing a guest SSID's VLAN mapping even while Internet works?
7. In the cloud, why can altering peering/route tables require re-testing security groups, NACLs, and host policies?
8. Why must IPv4 and IPv6 be tested separately when hostnames are dual-stack?
9. When must a verdict be marked `INCONCLUSIVE` or `NOT TESTED` rather than `PASS`?
10. In the route-leak example, which test catches the flaw right after the change and which test confirms apps stay uninterrupted?
11. When ECMP hashes paths by source port, is one connection attempt enough to prove all paths are secure?
12. Which events outside firewall commits should trigger segmentation regression testing?

**Reference guidance:** NIST SP 800-115 (*Technical Guide to Information Security Testing and Assessment*); NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*); RFC 5737 (documentation IPv4 addresses), RFC 3849 (documentation IPv6 addresses), and platform-specific docs for routing, firewalls, SD-WAN, cloud networking, and CNI/NetworkPolicy. Always reconcile logging, routing, failover, and change policies against live devices and environments.
