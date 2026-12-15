# Testing Permitted and Prohibited Paths in Network Segmentation

## 1. Purpose of Segmentation Testing

**Network segmentation** divides infrastructure into zones with distinct trust levels and functions, then permits only connections matching business needs. An architecture containing VLANs, subnets, firewalls, VPNs, or cloud security groups is not guaranteed to be segmented properly: actual paths may diverge from diagrams, rules may be overly broad, and east–west flows may bypass expected enforcement points.

**Testing permitted and prohibited paths** verifies two complementary expectations:

1. **Positive test:** permitted flows actually traverse enforcement points and meet operational goals.
2. **Negative test:** prohibited flows are genuinely blocked at the intended boundary, even across multiple paths, protocols, or network changes.

This is a key step in the **SECURITY_NETWORK_SECURITY** module. Test results validate segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, and cloud networking while supplying evidence for threat modeling and secure network design.

**After this lesson, learners will be able to:**

- Translate a segmentation policy into a **connectivity matrix** specifying source, destination, protocol, port, direction, conditions, and expected outcome.
- Design a test suite combining **allow** and **deny** flows, distinguishing network connectivity checks from application authorization.
- Collect evidence from source hosts, destination hosts, and firewalls/cloud/CNIs to trace where packets went and how they were handled.
- Catch frequently overlooked cases like IPv6, NAT, stateful return traffic, pre-existing sessions, DNS, guest networks, VPNs, and internal traffic.
- Record reproducible pass/fail outcomes, diagnose mismatches, and retest after policy fixes.

> **Practice scope:** send test packets or open connections only within labs and systems you are authorized to test. Illustrative public addresses come from documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24`; they do not represent real Internet services. Adapt sample commands to your topology, access rights, and controlled test endpoints.

## 2. What to Verify Before Running Tests

### 2.1. Defining a Network Path

A **network path** includes the origin, destination, and intermediate forwarding or policy-enforcing elements: switches, routers, firewalls, VPN gateways, NATs, load balancers, CNIs, host firewalls, and sometimes identity-aware proxies. The same pair of hosts can traverse different paths depending on source address, DNS, protocol, routing, VPN state, or cloud policies.

To describe an IP flow, start with the **5-tuple**:

| Component | Example |
|---|---|
| Source IP | 10.10.10.21 |
| Source port | 51842 |
| Destination IP | 10.30.10.15 |
| Destination port | 5432 |
| Protocol | TCP |

In modern networks, add **IPv4/IPv6, source/destination zone, account or service identity, workload labels, interface, VPN context, NAT, timestamp, environment, and connection session**. Identical IPs and ports do not guarantee two tests cross the same trust boundary.

### 2.2. What Does an Allowed Connection Mean?

A connection can pass the network layer yet be rejected at the application layer, for example:

- TCP three-way handshake finishes, then HTTPS returns **401 Unauthorized** because the client isn't logged in.
- TLS handshake finishes, and the API returns **403 Forbidden** because the caller lacks permission.
- The server returns TCP **RST** because no app is listening on the target port.
- TCP connects to the load balancer, yet the upstream backend is failing.

In the first and second examples, **the network path may already be properly permitted**; 401/403 are application decisions. Conversely, a timeout alone does not prove a firewall blocked traffic—it could be routing, a down service, DNS, packet loss, or overload.

Therefore, **expected outcomes must specify which layer is under test**: TCP connectivity, UDP response, DNS resolution, TLS, HTTP, or full business flow.

### 2.3. What Does a Prohibited Connection Mean?

For a prohibited network path, expected results can be:

- **DROP:** the device discards packets silently without replying to the source.
- **REJECT:** the device sends an explicit rejection, such as TCP reset or an appropriate ICMP error.
- **L7 denial:** the network connection establishes, yet a proxy or application rejects the request by identity/permissions. This is **application-layer** blocking, not proof of network-layer isolation.

If the requirement is **network-layer segmentation**, HTTP 403 **does not prove** a network deny. If the requirement is **application access policy**, 403 may be right. Always match expectations to the exact enforcement layer.

## 3. Lab Topology Used Throughout

Suppose an enterprise runs an order-processing app divided into zones:

- **USER:** employee workstations in the LAN.
- **DMZ:** reverse proxy serving HTTPS.
- **APP:** internal API service.
- **DATA:** database accessible only by the API.
- **MGMT:** bastion for authenticated administrators.
- **GUEST:** guest Wi-Fi, barred from internal networks.
- **SHARED:** DNS resolver, IdP, and logging system.

~~~mermaid
flowchart LR
    USER["USER / LAN"] -->|"HTTPS 443: ALLOW"| WEB["DMZ / Web"]
    WEB -->|"TCP 8443: ALLOW"| API["APP / API"]
    API -->|"TCP 5432: ALLOW"| DB["DATA / DB"]
    API -->|"DNS: ALLOW"| DNS["SHARED / Resolver"]
    API -->|"Telemetry: ALLOW"| LOG["SHARED / Logs"]
    MGMT["MGMT / Bastion"] -.->|"Authorized admin"| API
    MGMT -.->|"Authorized admin"| DB
    USER -. "DENY direct" .-> DB
    WEB -. "DENY direct" .-> DB
    GUEST["GUEST / Wi-Fi"] -. "DENY" .-> API
    GUEST -. "DENY" .-> DB
~~~

Solid lines denote desired flows; dashed lines denote flows that must be blocked or conditional admin access. The **API → DB** path requires protection via both firewalls/network policies and database identity/permissions.

Assume lab endpoints hold these addresses:

| Zone | Illustrative Endpoint | IP | Test Service |
|---|---|---|---|
| USER | user01.lab.example.test | 10.10.10.21 | Authorized test source host |
| DMZ | web.lab.example.test | 198.51.100.20 | TCP/443 |
| APP | api.lab.example.test | 10.20.10.20 | TCP/8443 |
| DATA | db.lab.example.test | 10.30.10.15 | TCP/5432 |
| MGMT | bastion.lab.example.test | 10.40.10.10 | SSH/22 when approved |
| GUEST | guest01.lab.example.test | 10.50.10.21 | Source host on guest network |
| SHARED | dns.lab.example.test | 10.60.10.53 | UDP/TCP 53 |

The `10.x` private IPs are lab assumptions; **198.51.100.20** is a documentation address. Domains under **lab.example.test** must be configured in lab DNS to run examples. Never apply these ranges verbatim to production.

## 4. Turning Diagrams into an Allow/Deny Matrix

### 4.1. Minimum Test Matrix

| Test ID | Source | Destination | L4 / Port | Network Expectation | Rationale |
|---|---|---|---|---|---|
| **ALLOW-01** | USER | DMZ Web | TCP/443 | ALLOW | Users access web app |
| **ALLOW-02** | DMZ Web | APP API | TCP/8443 | ALLOW | Web calls API |
| **ALLOW-03** | APP API | DATA DB | TCP/5432 | ALLOW | API queries database |
| **ALLOW-04** | APP API | Internal DNS | UDP/TCP 53 | ALLOW | Name resolution |
| **ALLOW-05** | MGMT Bastion | APP API | TCP/22, per workflow | Conditional ALLOW | Admin via bastion |
| **DENY-01** | USER | DATA DB | TCP/5432 | DENY | Users must not connect directly to DB |
| **DENY-02** | DMZ Web | DATA DB | TCP/5432 | DENY | Web talks only to API |
| **DENY-03** | GUEST | APP API | TCP/8443 | DENY | Guest Wi-Fi cannot reach APP |
| **DENY-04** | GUEST | DATA DB | TCP/5432 | DENY | Guest Wi-Fi cannot reach DATA |
| **DENY-05** | USER | MGMT Bastion | TCP/22 | DENY, except authorized group | Block unauthorized admin access |
| **DENY-06** | APP API | Unapproved Internet target | TCP/443 | DENY when using egress allowlist | Shrink outbound exposure |

This is a **sample**. A real suite must cover every critical rule—especially perimeters guarding sensitive data, management, cloud, and regulated systems. Additional cases may cover **IPv6** addresses, VPN states, BYOD, or authentication conditions.

### 4.2. Fields Required for Each Test Case

~~~yaml
test_id: DENY-01
purpose: User LAN must not connect directly to production database
source:
  zone: USER
  host: user01.lab.example.test
  ip: 10.10.10.21
destination:
  zone: DATA
  host: db.lab.example.test
  ip: 10.30.10.15
transport:
  protocol: TCP
  port: 5432
expected_network_decision: DENY
expected_enforcement_point: internal-segmentation-firewall
required_evidence:
  - source_connection_result
  - firewall_rule_id_and_drop_log
  - no_unexpected_successful_session
owner: network-security-team
status: planned
~~~

This format illustrates test-management structure, not an executable script. For **ALLOW** tests, add minimal functional criteria (such as TLS handshake or HTTP health status) alongside network reachability.

### 4.3. Selecting Test Cases by Risk

Prioritize **paths to crown jewels** (sensitive databases, identity providers, admin accounts, keys, backup servers), **Internet/VPN/guest Wi-Fi perimeters**, **newly changed rules**, **`any-to-any` rules**, **east–west** connections, and IPv6-enabled assets. One test case covers a specific rule, condition, and source location; it does not prove the entire network is isolated.

## 5. Designing Positive Tests for Permitted Flows

### 5.1. Testing Across Layers

A good positive test separates network bugs from application bugs:

1. **Domain name:** does the resolver return the expected IP for that FQDN in that zone? With split-view DNS, verify against the view under test.
2. **Routing:** does the source host have a route to the target? Do packets cross the intended firewall/NAT/gateway?
3. **Transport:** does the TCP session establish or does the test endpoint return a valid UDP reply?
4. **TLS/authentication:** if using TLS, are the certificate name, CA, SNI, and identity valid?
5. **Application:** does the endpoint return the expected payload or status code for the test account?
6. **Telemetry:** do firewall, load balancer, and service logs confirm the right flow, rule, and timestamp?

**Example:** ALLOW-02 requires TCP/8443 from DMZ Web to APP API. If the TCP handshake completes yet the API returns 401, **the network path may PASS** while application testing checks credentials. If TCP times out, gather firewall/route/endpoint evidence before assigning cause.

### 5.2. Verifying the Return Path

A working connection needs not just forward packets, but also a **return path**. **Stateful** firewalls track permitted connections and allow matching return packets by state. **Stateless** ACLs may need explicit rules for both request and response directions, including **ephemeral source ports**.

For example, when API connects from source port 51842 to DB TCP/5432, return packets flow **DB:5432 → API:51842**. If the DATA subnet ACL blocks return traffic, the test fails even if database ingress rules look right.

### 5.3. Do Not Limit Checks to TCP

Other legitimate paths need matching test types:

- **DNS:** UDP/53 and TCP/53 fallback where required.
- **NTP/UDP:** verify responses from approved time sources; do not misdiagnose a silent UDP probe without checking server behavior.
- **ICMP/ICMPv6:** message types essential for Path MTU Discovery and IPv6 Neighbor Discovery.
- **VPN:** connection establishment, group role assignment, and post-auth routes.
- **QUIC/HTTP/3:** commonly uses UDP/443 rather than TCP/443.
- **Routing/control plane:** background protocols or health checks may take different paths than app flows and need separate tests.

## 6. Designing Negative Tests for Prohibited Flows

### 6.1. Choosing Meaningful Source Vantage Points

To prove **USER → DATA** is blocked, test from a **host genuinely inside the USER zone**, not an admin laptop in MGMT. Similarly, test GUEST from a device connected to the actual guest SSID/VLAN. In the cloud, test from the matching subnet, security group, VPC/VNet, or workload identity.

Where **VPNs** exist, one device can switch zones, source IPs, DNS views, or routes upon connecting. Testing from outside VPN vs. inside VPN are **two separate test cases**.

### 6.2. Choosing Verifiable Endpoints

A **reliable negative test** requires a live, listening target in the lab. If the database is shut down or the port is closed, connections fail even if the firewall lets everything through. Always pair with a control test from a **permitted** source to the same target/port during the same window.

Example:

- **ALLOW-03:** API → DB:5432 connects successfully.
- **DENY-01:** USER → DB:5432 is blocked and firewall logs confirm policy deny.

This paired result is far stronger than observing a standalone timeout from USER. Never use evasion tricks; the goal is **verifying policy with clean test packets**, not bypassing scope.

### 6.3. DROP, REJECT, RST, and TIMEOUT Are Not Synonyms

| Client Observation | Possible Explanations | Conclusions to Avoid |
|---|---|---|
| TCP handshake succeeds | Network path to TCP endpoint is open for this flow | Do not infer user holds application permissions |
| HTTP 401/403 after handshake | Application or proxy rejected identity/rights | Do not treat as network segmentation deny evidence |
| TCP RST / Connection refused | Endpoint not listening, or intermediary actively rejected | Do not pinpoint blocking rule location from the message alone |
| Timeout / no response | Could be DROP, bad route, dead host, packet loss, ACL, or rate limit | Do not treat timeout alone as PASS for deny |
| ICMP admin prohibited | A device reported policy rejection | Identify ICMP source and packet path |
| Firewall log: denied with matching 5-tuple | Evidence one enforcement point blocked that flow | Check alternate paths and session state if in scope |

**Negative testing aims to confirm a policy decision at the designated boundary**, not just produce any random connection failure.

### 6.4. Negative Variant Cases

A source–destination pair should be tested across variants present in the design:

1. **Other ports:** DB allows only TCP/5432 from API; admin ports or unneeded ports must be blocked.
2. **Other sources:** test USER, GUEST, DMZ, unauthorized MGMT, and lower environments.
3. **Reverse initiation:** is DATA allowed to initiate new connections back to USER per policy?
4. **IPv4 vs. IPv6:** do policies cover both stacks if dual-stack is active?
5. **New vs. established connections:** after tightening a rule, conntrack may keep letting pre-existing sessions pass until expiry or flush.
6. **Valid bypasses off-diagram:** do peering, transit gateways, load balancers, overlays, NAT, or service meshes skip enforcement?
7. **Other identity groups:** do different VPN accounts, device groups, or workload labels receive intended rights?

Run only variants within approved test scope, bounding probe volume and timing.

## 7. Testing Tools in the Lab

Commands below use **hypothetical addresses**. To reproduce, deploy a TCP test listener and lab network. Never probe live production services outside test scope.

### 7.1. Quick TCP Checks from Linux

~~~bash
# From an authorized source: test TCP connect to API
nc -vz -w 3 10.20.10.20 8443

# From USER host: negative test against live DB
nc -vz -w 3 10.30.10.15 5432

# View active TCP connections
ss -tn

# Inspect expected route to DB
ip route get 10.30.10.15
~~~

**`nc`** (netcat) has multiple implementations; flags and messages vary by OS. On TCP, "succeeded" proves the client completed a handshake to the port, **not that the app proved its identity**. "Failed/timed out" must be reconciled with network and target evidence.

### 7.2. Testing HTTPS and Target Identity

~~~bash
# Send HTTPS request via lab-configured DNS
curl -v --connect-timeout 3 --max-time 10 https://web.lab.example.test/health

# If lab uses split DNS, pin IP mapping to preserve SNI/Host
# Requirement: server holds a trusted cert for web.lab.example.test
curl -v --connect-timeout 3 --max-time 10 \
  --resolve web.lab.example.test:443:198.51.100.20 \
  https://web.lab.example.test/health
~~~

When testing real HTTPS, verify **TLS certificates and hostnames**. Never use insecure cert-skipping flags as proof an app authenticated safely. If the lab uses an internal CA, install or explicitly pass the trusted CA bundle.

**HTTP 200** or another expected code from a test endpoint confirms end-to-end health. **HTTP 401/403** still proves the HTTP stack received the request and applied upper-layer auth, provided you verified the target endpoint.

### 7.3. Testing DNS and IPv6 Addresses

~~~bash
# Query internal resolver from authorized APP zone
dig @10.60.10.53 api.lab.example.test A +time=2 +tries=1
dig @10.60.10.53 api.lab.example.test AAAA +time=2 +tries=1

# Test DNS over TCP capability where required by architecture
dig @10.60.10.53 api.lab.example.test A +tcp +time=2 +tries=1

# View IPv6 routes if lab uses IPv6
ip -6 route
~~~

Successful DNS lookup **does not** prove TCP reachability from client to API. If policy permits internal DNS while blocking DATA apps, the resolver can still return the DB's IP; what needs blocking is **connecting to the DB**, not necessarily knowing the DB hostname.

### 7.4. Testing TCP from Windows

~~~powershell
# Positive test to web once matching lab endpoint is configured
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Negative test from USER zone to DB
Test-NetConnection -ComputerName 10.30.10.15 -Port 5432 -InformationLevel Detailed

# View routes and addresses on the current machine
Get-NetRoute
Get-NetIPAddress
~~~

**`TcpTestSucceeded = False`** indicates only that the TCP connect probe failed; it does not prove a firewall denied it. `True` proves TCP reachability to the port under the test's conditions. Any ping/ICMP output is purely diagnostic and never substitutes for TCP checks.

### 7.5. Observing Packets at Source and Destination

~~~bash
# On authorized source: watch TCP SYN, RST, and replies
sudo tcpdump -ni any 'host 10.30.10.15 and tcp port 5432'

# When comparing return paths, capture the connection 5-tuple
sudo tcpdump -ni any 'host 10.20.10.20 and tcp port 8443'
~~~

If a source capture sees SYN leave while the target sees no SYN, investigate intermediate hops. If the target sees SYN and sends SYN/ACK yet the source never receives it, check **return paths**, routing, or stateful policies. Observing only one side rarely reveals the root cause.

## 8. Three-Point Evidence Analysis

To distinguish why traffic passed or failed, combine three vantage points:

~~~mermaid
flowchart LR
    S["Source: test command + capture"] --> F["Firewall/router/CNI: rule ID, counters, logs"]
    F --> D["Destination: capture + service state"]
    F -. "Allow/deny logs" .-> E["Evidence store"]
    S -. "Connection result" .-> E
    D -. "Packet seen or not" .-> E
~~~

### 8.1. Common Trace Patterns

| Source | Enforcement Point | Destination | Preliminary Conclusion |
|---|---|---|---|
| SYN → SYN/ACK → ACK | ALLOW matching rule | Sees SYN, sends SYN/ACK | TCP path works; still run app check |
| SYN followed by retransmits | DENY/DROP matching flow | Sees no SYN | Strong evidence of segmentation deny |
| SYN → RST | No drop logged | Target sends RST | Path may be open, target service/port closed |
| SYN reaches firewall | ALLOW | Target sees no SYN | Check routes/NAT/next hop after firewall |
| SYN reaches target, SYN/ACK lost | Forward ALLOW, return blocked or misrouted | Target replies | Check reverse path, state, return ACLs |
| App returns 403 | ALLOW to application | Processes request | Network may PASS; check app authorization |

Each row is an **analytical pattern**. Behind TLS proxies, load balancers, or NAT, clients connect to an intermediary; place captures on the exact hop under investigation. Host packet offloading can also make captured packet sizes differ from wire frames.

### 8.2. Minimum Evidence to Retain

Record **test ID**, UTC timestamp, source/destination IPs and ports, protocol, identity/zone, test origin host, DNS answers if names were used, path/NAT context, commands and outputs, rule/policy ID, allow/deny logs, target state, tester, and conclusion. For academic or operational reports, label illustrative IPs clearly and redact sensitive fields before sharing.

### 8.3. Must Every Denied Packet Be Logged?

Not necessarily. Logging every packet can overwhelm SIEMs, inflate costs, and bury useful signals. Log **critical rules, use sampling/rate limits, or log during controlled test windows**, pairing with hit counters and flow logs where supported. Balance evidence retention, privacy, and system performance overhead.

## 9. Factors That Can Skew Results

### 9.1. NAT, Load Balancers, and Proxies

With **SNAT/DNAT**, firewalls at different hops may observe **pre-NAT or post-NAT 5-tuples**. An allow/deny log showing a different IP than the source host isn't necessarily unrelated. Load balancers often terminate client TCP and open a new backend connection—making client → LB and LB → backend **two separate flows** to test.

### 9.2. Stateful Firewalls and Established Sessions

Changing a rule from allow to deny while a TCP session is already open may let that existing session continue passing under conntrack until timeout or explicit reset, depending on appliance behavior. Testing over an old connection does not prove **new-connection** rules are broken. After policy updates, initiate independent **NEW** connections and note session state. Never flush production conntrack tables just for testing without assessing impact.

### 9.3. DNS, Caches, and Multiple Target Addresses

A hostname can return multiple **A/AAAA** records, regional IPs, or **CNAMEs** to CDNs. Testing a single IP does not prove every endpoint shares identical protections. Split-view DNS can resolve internal names differently outside VPNs; TTLs and caches also affect results. Record both **FQDN and resolved IP** for reproducibility.

### 9.4. Asymmetric Routing, Peering, and Multi-Pathing

Forward and return traffic can cross different firewalls—especially in multi-zone networks, SD-WAN, cloud transit gateways, or during route changes. Tests must verify **actual paths**, because a sound rule on firewall A is bypassed if packets route around via firewall B. Traceroute helps survey hops, though many appliances drop ICMP and omit policy details.

### 9.5. Stateless ACLs and Ephemeral Source Ports

A stateless ACL might allow SYN to TCP/443 yet drop returning SYN/ACK because it omits **source port 443 to client ephemeral ports**. Never fix this with an `any-to-any` rule. Scope by zone pair, addresses, protocol, and policy-appropriate port ranges.

### 9.6. Distinguishing Network Denies from Protocol Errors

| Symptom | Avoid Jumping To | Verify Next |
|---|---|---|
| DNS NXDOMAIN | Firewall blocked API | Inspect DNS view/zone and FQDN |
| HTTP 403 | Network segmentation blocked it | Inspect identity, proxy, and application |
| TCP RST | Definite firewall deny | Identify RST source and target listener |
| ICMP Echo timeout | TCP/443 is blocked | Probe TCP/443 directly |
| Silent UDP | Firewall blocked UDP | Use a test app with defined replies and flow logs |
| One IP blocked | Entire hostname is protected | Check remaining IPs, IPv6, DNS view, and routes |

## 10. Testing Segmentation Across Platforms

### 10.1. VLANs, Router ACLs, and Internal Firewalls

**VLANs** split Layer 2 broadcast domains, yet **do not guarantee** a firewall sits between VLANs. Routers/L3 switches can forward inter-VLAN traffic if ACLs permit or controls are absent. Therefore, test from USER VLAN to DATA and from USER to allowed apps. Check VLAN interface ACLs, zone policies, and the L3 device actually routing.

### 10.2. Cloud VPCs/VNets, Security Groups, and Subnet ACLs

In the cloud, paths depend on **route tables, security groups/NSGs, network ACLs, NAT gateways, peering, load balancers, and private endpoints**:

- **AWS Security Groups:** stateful; multiple attached groups combine allows additively; inspect both ingress and egress.
- **AWS Network ACLs:** stateless, ordered allow/deny rules; check return traffic too.
- **Azure NSGs:** prioritized rules plus defaults; inspect effective security rules and both subnet/NIC flows.
- **VPC/VNet peering, transit, and private links:** can open new asset paths; test source/destination pairs across real boundaries.

**Flow log ACCEPT/REJECT** records are helpful yet do not reflect every control layer or application behavior; depending on service, logs may aggregate, sample, or omit certain traffic. Correlate with service state and probe from real source hosts.

### 10.3. Kubernetes NetworkPolicy and Overlays

In Kubernetes, **NetworkPolicy** isolates pod ingress/egress only if the **CNI enforces it**. A policy named **`default-deny`** blocks nothing if selectors miss, another policy allows, or the CNI skips enforcement. Allow rules **aggregate additively** rather than following traditional firewall deny/allow ordering.

Start with **read-only** commands:

~~~bash
kubectl get networkpolicy -n orders
kubectl get pods -n orders --show-labels
kubectl describe networkpolicy -n orders
~~~

Next, using **pre-approved test pods**, test connections from permitted and prohibited namespaces/labels. When both sides are isolated, verify **source egress** and **destination ingress**. Watch for effects from Service/ClusterIP, NAT, service meshes, other namespaces' NetworkPolicies, and node-level traffic. Never spin up test pods or inject test traffic into live production clusters without explicit authorization.

### 10.4. VPN and Zero Trust Network Access

An authenticated VPN user should reach only role-appropriate resources. A test matrix can compare:

| Context | Business Target | Management Target | Expected |
|---|---|---|---|
| Logged out of VPN | VPN-only app | Bastion | DENY at external edge |
| VPN, regular staff group | Authorized app | Bastion | ALLOW app, DENY bastion |
| VPN, operations group | Scoped apps | Bastion with auth conditions | Conditional ALLOW |
| Guest Wi-Fi | Internal resources | Bastion | DENY |

With ZTNA/identity-aware proxies, connecting to the proxy may succeed while the upper layer rejects the request by identity. Separate **network path to proxy** from **backend access rights**.

### 10.5. Wireless Networks and Unmanaged Devices

From the **guest SSID**, confirm the host gets the expected VLAN, route, DNS, and policy; test against a few representative internal assets within scope. With 802.1X/NAC, outcomes depend on device auth state, roles, or posture. Seeing another SSID broadcast does not mean the client can reach that subnet.

## 11. PASS, FAIL, and INCONCLUSIVE Criteria

Use three clear test verdicts:

| Outcome | When to Use | Examples |
|---|---|---|
| **PASS** | Observed behavior matches expectations backed by reliable evidence | ALLOW-03 TCP established; DENY-01 firewall DROP log matches 5-tuple, source sees no session |
| **FAIL** | Evidence contradicts policy | USER establishes TCP to DB despite deny; API fails to reach DB despite allow |
| **INCONCLUSIVE** | Insufficient evidence or invalid test conditions | DB down, missing logs, wrong route, timeout-only result, or test source outside target zone |

For negative tests, **a client timeout is not an automatic PASS**. For positive tests, **HTTP 403 is not an automatic network FAIL** if testing only TCP/TLS reachability. State criteria upfront to avoid misleading reports.

### 11.1. Sample Test Report

~~~text
Test ID:              DENY-01
Business requirement: USER must not reach DATA/DB directly
Source:               user01 (USER), 10.10.10.21
Destination:          db01 (DATA), 10.30.10.15:5432/TCP
Time:                 2026-11-28T03:15:00Z (illustrative)
Method:               TCP connect, new session
Expected:             DENY at internal segmentation firewall
Client observation:   Timeout; no TCP session established
Firewall observation: Drop rule SEG-DENY-102 matched correct 5-tuple
Destination:          No SYN observed in matching capture interval
Control positive:     API -> same DB:5432 succeeded
Conclusion:           PASS for this test path and time
Owner:                Network Security
Evidence:             test log, firewall event, packet capture
~~~

This is an **illustrative example report** showing structure. Never cite fabricated lab fields as real infrastructure test evidence.

### 11.2. Coverage to Report

Do not report only "PASS / total tests." State what the suite actually covered:

- How many critical **allow flows** and **deny flows** from the matrix were tested?
- Which **network zones** lacked an authorized source host for testing?
- Were **IPv6** and **egress** tested where active?
- Were **VPN, peering, cloud, guest Wi-Fi, and east–west** paths covered?
- Did post-change checks test **NEW connections**?
- Which tests remain **INCONCLUSIVE**, lack logs, or await owner sign-off?

A high pass rate proves little if the highest-risk paths were never included in testing.

## 12. Testing Workflow in Operational Environments

### Step 1 — Establish the Baseline Policy

Obtain the **approved connectivity matrix**, segmentation diagrams, and asset inventory. Confirm **source zone, destination zone, service, direction, environment, rule owner**, and control intent. Flag unclear policies for clarification; never assume "no listed rule" authorizes arbitrary probing.

### Step 2 — Identify Test Sources and Destinations

Place test sources in the **exact target zone** with **live destination endpoints** and clear verification methods. For critical negative tests, pair with a positive control from an authorized origin. Verify DNS, routes, and tool permissions before gathering results.

### Step 3 — Choose Impact Level

Prefer simple TCP connects or safe read-only app probes with short timeouts and bounded retries. Avoid heavy load, live policy edits, or wide port scans when validating a single rule. For sensitive systems, align with change windows, incident contacts, and abort procedures.

### Step 4 — Record Baseline

Log policy versions, rule IDs, source IPs, routes, DNS responses, service status, and control test outcomes. Do not modify policies mid-baseline without a separate approved change plan.

### Step 5 — Run Positive Then Negative

Execute positive tests to confirm endpoints serve authorized paths. Next, run matching negative tests from prohibited sources. Repeat across high-risk combinations—watching for bypasses, IPv6, VPNs, and role tiers.

### Step 6 — Correlate Logs, Captures, and Effective Policy

Match **timestamps, 5-tuples, enforcement points, rule IDs, and policy versions**. When outcomes diverge from expectations, separate policy denies, routing, NAT, stateful tracking, endpoints, applications, and baseline services.

### Step 7 — Finalize Verdicts and Remediate Gaps

Assign **PASS/FAIL/INCONCLUSIVE**, attaching evidence, risk ratings, owners, and next steps. If a prohibited flow succeeds, assess **exposure and business impact** first, then fix at the proper enforcement point under change control.

### Step 8 — Regression Testing After Changes

After fixing rules, re-run **previously FAILED tests** plus **dependent ALLOW flows** that could break. Test **new connections**, accounting for lingering sessions in state tables. Save the updated matrix and fresh evidence for future comparisons.

~~~mermaid
flowchart TD
    A["Approved policy + network diagram"] --> B["Allow/deny matrix"]
    B --> C["Prepare sources, destinations, baseline"]
    C --> D["Positive control"]
    D --> E{"Valid endpoint and path working?"}
    E -- "No" --> I["INCONCLUSIVE / investigate infrastructure"]
    E -- "Yes" --> F["Negative test from prohibited source"]
    F --> G["Compare logs + packet captures + effective policy"]
    G --> H{"Matches expectation?"}
    H -- "Yes" --> P["PASS + save evidence"]
    H -- "No" --> Q["FAIL or INCONCLUSIVE + root cause analysis"]
    Q --> R["Controlled fix + regression test"]
    R --> D
~~~

## 13. Case Study: Web Barred from Direct Database Access

### 13.1. Requirement

A web service in the **DMZ** may reach only the **API**. Only the API in APP may open **database TCP/5432** connections in DATA. Matrix:

~~~text
WEB -> API:8443      ALLOW
API -> DB:5432       ALLOW
WEB -> DB:5432       DENY
USER -> DB:5432      DENY
~~~

### 13.2. Test Suite

1. From API, open a new TCP connection to DB:5432; confirm DB listens and connects.
2. From WEB, open a new TCP connection to API:8443; confirm Web → API works.
3. From WEB, attempt TCP connect to DB:5432 and pull inter-zone firewall logs.
4. From USER, attempt TCP connect to the same DB:5432 and pull matching logs.
5. If IPv6 is present, repeat with actual IPv6 endpoint addresses rather than inferring from IPv4.

### 13.3. Hypothetical Results

~~~text
ALLOW API -> DB TCP/5432       success
ALLOW WEB -> API TCP/8443     success
DENY  WEB -> DB TCP/5432      unexpected success
DENY  USER -> DB TCP/5432     blocked, rule SEG-DENY-102
~~~

**Finding:** the **WEB → DATA** segmentation requirement is violated. Suppose logs reveal Web → DB matched a broad allow rule **`DMZ → internal any`** on the firewall. That is a plausible cause in this example; verify exact rule IDs, interfaces, NAT, and effective policy before editing live systems.

**Recommendation:** replace the broad allow with explicit business-required flows, keeping `WEB → API:8443` while removing `WEB → DB`. Check alternate paths through peering, load balancers, or host firewalls. Afterward, re-run both positive tests and both negative tests to confirm legitimate apps keep working.

**Lesson:** testing only "WEB → API still works" misses the hole. Testing only "USER → DB is blocked" does not prove other untrusted sources are blocked either. **Positive and negative tests must cover all critical boundaries.**

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only permitted flows | Leaves unintended open paths undetected | Add negative tests per trust boundary |
| Treating a timeout as deny proof | Mistakes bad routes or dead servers for policy blocks | Verify live endpoints and logs/captures at enforcement |
| Testing from admin laptops instead of real sources | Wrong zone and wrong privileges | Originate tests inside the exact target VLAN/subnet/label/role |
| Testing only one IP for a hostname | Misses other endpoints or IPv6 | Record DNS answers, test all in-scope targets |
| Ignoring NAT/load balancers | Mismatched 5-tuples, missed backend hops | Record pre/post-NAT tuples, split client/LB/backend flows |
| Substituting ICMP ping for TCP/UDP app tests | Blocked ping does not reflect app connectivity | Test exact protocols/ports and services |
| Reading firewall configs alone | May inspect the wrong device or miss bypass paths | Prove via packet flow, effective rules, captures, and logs |
| Ignoring established sessions | Old sessions keep flowing after rule changes | Test NEW connections; check session tables where authorized |
| Blocking all ICMP to enforce deny | Breaks PMTUD and IPv6 | Classify essential ICMP/ICMPv6 message types |
| Reporting PASS without full evidence | Creates false confidence | Use INCONCLUSIVE and require proper verification |
| Unrestricted production testing | Causes overload, log noise, or outages | Use low-rate probes with defined scope, schedule, and contacts |

## 15. Practice Questions

**Question 1 — Evaluating evidence.** A connection from guest Wi-Fi to the database times out. Is the conclusion "segmentation blocked it successfully" valid?

*Hint:* not yet. Verify the DB responds to an authorized source, routes are valid, the client is in the guest VLAN, and deny logs/captures appear at the enforcement point. Without complete data, mark **INCONCLUSIVE**.

**Question 2 — Return-path failure.** API sends SYN to database, database sends SYN/ACK, yet API never receives it. Outbound firewall logs ALLOW. Name at least three places to inspect.

*Hint:* return route; stateless ACLs and ephemeral ports; asymmetric stateful firewalls; NAT; firewalls near source and destination. Multi-point packet captures may be needed to locate the drop.

**Question 3 — Permitted flow returns HTTP 403.** Frontend calls API over HTTPS; TCP and TLS succeed yet API returns 403. How should network and business tests be recorded?

*Hint:* **network connectivity** may PASS if reaching the right target and policy; **application authorization** must inspect roles/tokens. Never treat 403 as proof of a network deny.

**Question 4 — Testing after rule change.** A firewall rule changed from allow to deny, yet a pre-existing TCP session keeps transferring data. Can we conclude the new rule failed?

*Hint:* not yet. Stateful firewalls can preserve active sessions; test a **new connection** and inspect conntrack/rules per device behavior.

**Question 5 — Missing IPv6 coverage.** IPv4 from GUEST to DATA is blocked. Both zones also hold IPv6 addresses. What must be added?

*Hint:* GUEST → DATA IPv6 tests, IPv6 policies and routes, AAAA records, and control-point evidence. IPv4 tests do not prove dual-stack compliance.

**Question 6 — Cloud and Kubernetes.** A default-deny NetworkPolicy is configured, yet two pods still connect. List plausible hypotheses.

*Hint:* CNI lacks support or isn't enforcing; label selectors miss the pods; another NetworkPolicy permits it; traffic uses an endpoint or type handled differently by the CNI. Inspect the live dataplane rather than just reading YAML.

**Question 7 — Authoring a test case.** Based on the lab model, write a test case for **GUEST → APP API TCP/8443** covering source, destination, protocol, expected outcome, blocking point, and three evidence items to gather.

*Hint:* expect **DENY** at the GUEST–APP boundary; pair with positive control DMZ Web → APP API; record zero client session, matching deny log, and zero incoming connection at the target.

## 16. Final Checklist

Before signing off on a segmentation test cycle, verify:

- An **allow/deny matrix** exists tied to business requirements and owners.
- Each test uses the **exact source zone, destination zone, identity, protocol/port, and direction**.
- Negative tests include a **positive control** or other proof that the target service is live.
- **Probe results, firewall/CNI/cloud logs, effective policies, and captures** are reconciled at appropriate points.
- **Network denies** are clearly distinguished from **DNS, routing, service, TLS, or authorization failures**.
- **IPv4/IPv6, NAT, stateful/stateless behavior, VPNs, Wi-Fi, cloud, and east–west** paths are covered where in scope.
- Tests lacking sufficient data are recorded as **INCONCLUSIVE** with reasons and follow-up steps.
- Discrepancies carry **owners, impact assessments, remediation plans, and regression test results**.

**Key takeaway:** a secure network must prove that **needed paths actually work** and **prohibited paths are genuinely blocked**. Having firewalls, VLANs, or network policies expresses architectural intent only; testing from authentic sources to live targets and reconciling multi-layer evidence is what proves enforcement.

### References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): building, testing, and operating firewall policies.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): resource-based access control and trust boundaries.
- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): planning and conducting controlled security testing.
- [Kubernetes Documentation — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): isolation model and additive allow semantics.
- [AWS VPC Documentation — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): stateless mechanism and ordered rules.
- [AWS VPC Documentation — Security Group Rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html): stateful processing, ingress, and egress.
- [RFC 8201 — Path MTU Discovery for IP version 6](https://www.rfc-editor.org/rfc/rfc8201): why ICMPv6 Packet Too Big must be considered in filter policies.
- [RFC 4890 — Recommendations for Filtering ICMPv6 Messages in Firewalls](https://www.rfc-editor.org/rfc/rfc4890): essential ICMPv6 types and contextual filtering.
