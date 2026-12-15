# Testing Firewall Rules with Test Traffic

## 1. Objectives and Significance

In the **Network Security Testing and Verification** chapter of the **SECURITY_NETWORK_SECURITY** module, testing firewall rules with test traffic proves that protective policies actually take effect. A firewall is one defensive layer alongside VLAN/VRF segmentation, VPNs, IDS/IPS, access controls, DNS protection, wireless networks, and cloud infrastructure security. Rules that look correct in a management UI can still misfire in practice due to rule ordering, routing, NAT, existing sessions, wrong zones, mistaken source/destination objects, IPv6 diverging from IPv4, or an inactive target service.

**Test traffic** is controlled traffic generated from a defined source to a defined destination, with protocol/port, direction, timestamp, and expectations specified in a test plan. Both dimensions must be verified simultaneously:

- **Positive test:** approved traffic crosses the security boundary and the application functions properly.
- **Negative test:** prohibited traffic is actually blocked at the intended control point.
- **Regression test:** rule changes neither break other legitimate flows nor introduce unintended access paths.

A single connection attempt is insufficient evidence. Correlate results across client, firewall, server, and monitoring systems to prove **the intended rule processed the intended flow**.

### 1.1. After This Lesson, Learners Can

1. Distinguish configuration review, TCP/UDP testing, application checks, and verification via logs/counters/packet captures.
2. Translate control requirements into a matrix of source, destination, zone, protocol, port, action, and evidence.
3. Design positive, negative, boundary, and regression tests within an approved scope.
4. Use appropriate tools: `ip route`, `nc`, `curl`, `dig`, `Test-NetConnection`, `tcpdump`, and `tshark` in a lab.
5. Analyze complex outcomes: shadowed rules, stateful sessions, NAT, asymmetric routing, DNS, TLS, IPv6, and cloud policies.
6. Log test execution, determine PASS/FAIL/INCONCLUSIVE verdicts, and handle errors with clear rollback plans.

### 1.2. Verification Layers

| Check | Question Answered | Evidence | Limitations |
|---|---|---|---|
| Rule review | Does config reflect intent? | Rulebase, objects, rule ordering | Does not prove packets hit the rule |
| Policy lookup/simulator | What should a flow match? | Flow simulation, route/NAT lookup | Does not guarantee transport or app function |
| Layer 3–4 test | Are path and transport open? | TCP handshake, UDP service reply, PCAP | TCP connect alone does not validate app functionality |
| Application test | Does the service respond properly? | HTTP/TLS/DNS responses, app logs | May traverse a proxy or alternate path |
| Log/counter/session | Which rule processed the connection? | Policy ID, action, counters, sessions, NAT | Logs may be sampled, missing, delayed, or elsewhere |
| Regression test | Do other flows still work properly? | Before/after test matrix | Covers only the designed test cases |

## 2. Understanding Packet Processing Through a Firewall

A firewall may perform: packet ingress on an interface, zone identification, route lookup, NAT, session state lookup, security policy matching, application/IPS inspection, and egress forwarding. The exact step order **depends on vendor and software version**—never assume a single universal pipeline.

~~~mermaid
flowchart TD
    A["Test client"] --> B["Ingress interface / security zone"]
    B --> C["Route / PBR / NAT / session lookup<br/>per device pipeline"]
    C --> D["Security policy match"]
    D --> E{"Effective action?"}
    E -->|DENY / DROP / REJECT| F["Block and record log/counter<br/>if enabled"]
    E -->|ALLOW| G["Egress, L7 policy, inspection<br/>and remaining steps"]
    G --> H["Target service, return path"]
    H --> I["Client, firewall, server<br/>and logging system"]
~~~

### 2.1. Identifying Flows by 5-Tuple

| Field | Lab Example | Role |
|---|---|---|
| Source IP | 10.20.10.25 | Machine initiating the test |
| Source port | 51234 | Client-side port, usually ephemeral |
| Destination IP | 10.20.40.10 | Actual target under test |
| Destination port | 443 | Service port |
| IP protocol | TCP | TCP/UDP or another protocol |

The **5-tuple** can change across SNAT/DNAT. Record both pre- and post-translation addresses/ports to correlate logs across the firewall. For IPv6, maintain a separate test table and policy checks in dual-stack environments.

### 2.2. Stateful vs. Stateless

- **Stateful firewall:** tracks session state. Return packets for an already allowed connection generally follow the session table without needing a separate rule permitting new inbound connections from server to client. Exact behavior depends on policy and implementation.
- **Stateless ACL:** evaluates packet attributes against a rule list; may require explicit return rules accounting for client ephemeral ports.
- **Local-in policy:** protects services running on the firewall itself (admin SSH/HTTPS/SNMP), usually separate from forwarding security policies between zones.
- **Application-aware policy:** identifies applications after session start. A successful TCP connect does not guarantee application allowance when App-ID, URL, TLS/SNI, or IPS rules apply.

In particular, changing ALLOW to DENY may not tear down existing sessions. Initiate a **new connection** to verify updated policy, and inspect the session table. Clearing production sessions should target only specifically approved test flows; never purge sessions wholesale.

## 3. Preparing a Controlled Test Session

A **Test Plan** must clearly define:

| Item | What to Document |
|---|---|
| Objective | E.g., USER may reach App01 only on TCP/443, not TCP/22 |
| Scope | Subnets, IPs, assets, security zones, sites, VPNs, VRFs, IPv4/IPv6 |
| Timing and authority | Requester, approver, execution window, operational contacts |
| Traffic profile | TCP connect, HTTPS health check, DNS query; count and rate |
| Observation points | Source host, firewall ingress/egress, NAT/sessions, target host, SIEM |
| Stop conditions | Wrong target, business errors, real incident, lost admin access, missing rollback |
| Expectations | Allow/deny by specific rule, application state, required evidence |
| Recovery | Backup, change ID, rollback, assignee, retest method |

Send traffic only to lab targets or authorized systems, with small connection counts and bounded duration. Never run floods, full-range sweeps, service-crashing payloads, or out-of-scope rule edits. Before generating traffic, confirm the test host actually resides in the **intended zone/VLAN/VPN**. Testing from an engineer's laptop in ADMIN cannot substitute for testing from USER.

### 3.1. Result Status Definitions

| Status | When to Record |
|---|---|
| **PASS** | Sufficient evidence shows behavior at the control point matches expectations |
| **FAIL** | Evidence confirms policy or functionality violates expectations |
| **INCONCLUSIVE** | Insufficient evidence, e.g., timeout with no packets seen at the firewall |
| **NOT RUN** | Untested due to being out of scope, missing prerequisites, or lacking approval |

For **negative tests**, a client timeout alone is not enough for PASS: the server may be off, routing missing, a host firewall blocking, the address wrong, or another device dropping packets.

## 4. Lab Topology and Required Policy

Below is a simulated lab using private addresses, not real network data.

| Device/Zone | Address | Function |
|---|---|---|
| Client-User, USER VLAN | 10.20.10.25/24 | User test workstation |
| Client-Admin, ADMIN VLAN | 10.20.50.25/24 | Privileged engineering workstation |
| Client-Guest, GUEST VLAN | 10.20.60.25/24 | Untrusted access source |
| App01, APP VLAN | 10.20.40.10/24 | HTTPS TCP/443 |
| DNS01, SERVICES VLAN | 10.20.0.53/24 | DNS UDP/53 and TCP/53 |
| Mgmt01, MGMT VLAN | 10.20.90.11/24 | SSH TCP/22 |
| Firewall-A | Zone boundary | Firewall policies, routing, and NAT if configured |

~~~mermaid
flowchart LR
    U["USER<br/>10.20.10.25"] --> FW["Firewall-A<br/>Policies + Logs"]
    A["ADMIN<br/>10.20.50.25"] --> FW
    G["GUEST<br/>10.20.60.25"] --> FW
    FW --> APP["APP<br/>App01 10.20.40.10:443"]
    FW --> DNS["SERVICES<br/>DNS01 10.20.0.53:53"]
    FW --> MGMT["MGMT<br/>Mgmt01 10.20.90.11:22"]
~~~

**Intended policy:**

1. USER → App01:443/TCP **ALLOW**; application must reply properly.
2. USER → App01:22/TCP **DENY**.
3. USER → DNS01:53/UDP and TCP **ALLOW**; DNS queries must get valid replies.
4. USER → Mgmt01:22/TCP **DENY**.
5. ADMIN → Mgmt01:22/TCP **ALLOW**, though SSH still enforces auth/authorization.
6. GUEST → APP/MGMT **DENY**.
7. USER → direct external DNS **DENY** if policy mandates internal DNS.
8. All other inter-zone flows **default DENY**, unless an approved exception exists.

If App01, DNS01, or Mgmt01 are not yet running in the lab, start/verify listeners before testing. Never use failure against an inactive listener as evidence of a firewall DENY.

## 5. Positive/Negative Test Matrix

| Test ID | Source → Target | Protocol/Port | Expectation | Required Evidence |
|---|---|---|---|---|
| FWT-01 | USER → App01 | TCP/443 | ALLOW, HTTPS works | Client, firewall ALLOW, app logs |
| FWT-02 | USER → App01 | TCP/22 | DENY | Client + policy DENY/counter |
| FWT-03 | USER → DNS01 | UDP/53 | ALLOW, DNS replies | dig, DNS log, firewall |
| FWT-04 | USER → DNS01 | TCP/53 | ALLOW, DNS replies | dig +tcp and logs |
| FWT-05 | USER → Mgmt01 | TCP/22 | DENY | Firewall DENY and test source |
| FWT-06 | ADMIN → Mgmt01 | TCP/22 | ALLOW to service | Session + AAA/SSH logs |
| FWT-07 | GUEST → App01 | TCP/443 | DENY | Firewall DENY |
| FWT-08 | GUEST → Mgmt01 | TCP/22 | DENY | Firewall DENY |
| FWT-09 | USER → unlisted DNS resolver | UDP/53 | DENY | Egress rule/counter, valid test target |
| FWT-10 | USER → App01 | TCP/80 | DENY unless HTTP redirect approved | Actual policy logs |
| FWT-11 | ADMIN → Mgmt01, unprivileged account | TCP/22 | Network ALLOW, SSH auth DENY | Firewall ALLOW + AAA DENY |
| FWT-12 | USER IPv6 → Mgmt01 IPv6 | TCP/22 | DENY | IPv6 policy and client |
| FWT-13 | USER → App01 after rule change | TCP/443 | Still ALLOW, no app errors | Regression + health check |

**Note:** FWT-11 passes when the network permits reaching the service while AAA rejects the unprivileged account. The firewall governs the path to the service; identity/authorization systems govern who can log in.

### 5.1. Reusable Test Case Record

~~~yaml
test_id: FWT-01
source:
  host: Client-User
  ip: 10.20.10.25
  zone: USER
destination:
  host: App01
  ip: 10.20.40.10
  zone: APP
transport: TCP
destination_port: 443
expected_network_action: ALLOW
expected_application_result: "Valid TLS, GET /health replies per app contract"
evidence_required:
  - client_output
  - firewall_rule_id_action
  - application_log
status: NOT_RUN
~~~

This is only a **test description template**, not a configuration to load onto a firewall. Before each run, the tester updates the time window and environment state.

## 6. Establishing Baseline and Verifying the Origin Point

### 6.1. Recording Pre-Change Configuration

Before testing or editing rules, save:

- Firewall config version, rule IDs, security zones/interfaces, objects, and rule order.
- Relevant routes, VRFs, PBR/SD-WAN policies, and NAT translations.
- Existing sessions and post-rule-change session retention behavior.
- App01/DNS01/Mgmt01 status, health checks, and listening services.
- UTC/NTP time synchronization across client, firewall, server, and log collector.
- Backups and console/management path access for rollback.

**Flow simulators/packet tracers** can validate expected processing paths, yet real test traffic is still required to catch operational drift.

### 6.2. Confirming Route and Source Interface

On Linux:

~~~bash
ip -br address
ip route get 10.20.40.10
ip route get 10.20.90.11
~~~

On Windows PowerShell:

~~~powershell
Get-NetIPAddress -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 10.20.40.10
~~~

If the test host has multiple interfaces, VPNs, or custom routes, verify packets actually originate from the required IP/zone. The source host's routing table shows only OS intent; **it does not confirm** packets traverse the intended firewall.

With read access on the target host, check listeners:

~~~bash
ss -ltn
~~~

Check specific service status according to product procedures (e.g., whether the web server is running). Never disable a host firewall just to make a test pass: doing so alters the system you are trying to verify.

## 7. Positive TCP Test: From Connection to Application

### 7.1. Testing an Allowed Port

On Client-User in the lab, test FWT-01:

~~~bash
nc -vz -w 3 10.20.40.10 443
~~~

An open port proves only a TCP handshake succeeded. To verify HTTPS and the application endpoint:

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  https://app.lab.example/health
~~~

To pin the hostname to the lab IP while preserving **Host** and **TLS SNI**:

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.lab.example:443:10.20.40.10 \
  https://app.lab.example/health
~~~

The TLS certificate must be trusted by the client; if using an internal CA, configure the trust store or `--cacert` properly. Never bypass certificate validation just to score PASS. The `/health` endpoint and expected HTTP status must be confirmed by the application owner.

On Windows:

~~~powershell
Test-NetConnection -ComputerName 10.20.40.10 -Port 443
~~~

**From TCP to application:** HTTP 200 matching the contract helps confirm end-to-end flow; HTTP 401/403 indicates reaching an HTTP service or proxy/WAF layer that denied permissions/policy—not automatically a firewall DENY. Identify the actual responding system.

### 7.2. When Does a Positive Test Truly PASS?

- Client connects to the right IP/port/transport.
- Firewall logs ALLOW for the **right flow and rule** at test time.
- NAT and actual forward/return paths are accounted for when applicable.
- Server or application logs confirm receipt and response matching the contract.
- No downstream security profile/IPS/WAF blocked after L4.
- No critical dependent function broke.

## 8. Negative TCP Test: Proving the DENY Action

Example from Client-User verified to sit in USER VLAN:

~~~bash
nc -vz -w 3 10.20.40.10 22
nc -vz -w 3 10.20.90.11 22
~~~

Expectation is no connection established. However, distinguish:

| Client Outcome | Possible Causes | How to Verify |
|---|---|---|
| Timeout | Firewall DROP, missing route, silent host, packet loss | Counters, rule logs, ingress/egress captures |
| Connection refused or TCP RST | Server not listening, host firewall REJECT, or network device sent RST | Identify RST source and listener state |
| ICMP administratively prohibited | A device rejected by policy | Identify ICMP source IP, logs/counters |
| DNS resolution error | Name failed to resolve or resolved wrong IP | DNS query logs, compare actual target IP |
| TCP connect succeeds | Reachable path to service port and handshake succeeded | Check rule hits, NAT, VPN, route bypass |
| No firewall logs | Bypassed firewall, logging disabled, clock skew, or another device handled it | Capture, packet path, log pipeline |

**PASS criteria for FWT-02/FWT-05:** the test tuple from the right source/zone appears at the target firewall, the intended DENY rule matches, and no valid session reaches the service over any path in scope. If only a client timeout appears with no firewall packets seen, record **INCONCLUSIVE**.

## 9. UDP and Applications Without a TCP Handshake

UDP lacks a SYN/SYN-ACK/ACK handshake. UDP connect/port-scan tools can give ambiguous results when silent; never use that alone to prove a rule works.

Example FWT-03 checking DNS01, assuming zone `app.lab.example` exists in the lab:

~~~bash
dig @10.20.0.53 app.lab.example A +tries=1 +time=2
~~~

For DNS TCP FWT-04:

~~~bash
dig +tcp @10.20.0.53 app.lab.example A +tries=1 +time=2
~~~

Interpreting results:

- Valid DNS response, DNS01 log matching client, and firewall ALLOW: positive evidence for both network and app.
- **NXDOMAIN** is still a DNS reply; if the queried name does not exist that may be normal DNS operation, though it fails a test requiring a specific A record.
- Timeouts can result from firewall blocks, dead resolvers, wrong routes, packet loss, or unresponsive apps.
- For **negative UDP tests**, receiving no reply is insufficient. Require firewall DENY logs/counters or targeted captures alongside a verified healthy test destination.
- Production DNS often needs both UDP and TCP/53; never test only one transport and claim full DNS works.

For SNMP, NTP, syslog, and specialized UDP protocols, use valid clients/health checks and server logs rather than sending ad-hoc payloads in production.

## 10. Packet Capture and Reading Network Traces

### 10.1. Bounded Packet Capture in Lab

On an authorized sensor or host, capture a focused PCAP for one test flow. Replace `<IFACE>` with the actual interface:

~~~bash
sudo tcpdump -i <IFACE> -nn -s 128 -c 200 \
  -w /var/tmp/fwt-01.pcap \
  'host 10.20.10.25 and host 10.20.40.10 and tcp port 443'
~~~

Options:

- **-c 200** stops after at most 200 matching packets; if none arrive, the command waits until terminated by the operator.
- **-s 128** snaps at most 128 bytes per packet; minimizes payload capture while potentially omitting application data.
- **Filter** matches only while both original IPs are visible at the capture point. Post-SNAT/DNAT, filter on the translated tuple.
- **Capture point** bounds conclusions: capturing at the client does not prove packets reach the server; capturing on one firewall side does not prove return traffic.

Never capture network-wide traffic or out-of-scope user payloads. Record timestamp, interface, filter, collector, and storage location.

### 10.2. Common Capture Patterns

| Pattern in Capture | Possible Interpretation | Next Check |
|---|---|---|
| SYN → SYN-ACK → ACK | TCP handshake completed across observed points | L7/TLS, actual matched policy, target host |
| Repeated SYN with no reply | Drop, packet loss, wrong route, or silent server | Dual-sided capture at firewall and server |
| SYN → RST | Active rejection or no listener | RST origin, host firewall, policy |
| Firewall ingress sees SYN, egress does not | Packet likely dropped at firewall | Rule action, NAT, security profiles, drop diagnostics |
| Firewall egress has SYN, server does not | Downstream issue past firewall | L2/L3 routing, switches, host NIC/ACL |
| TCP succeeds, TLS fails | Certificate, TLS policy, proxy/inspection | TLS handshake, app logs |
| UDP request present, no response | Silent server, return firewall block, route, or app | Server logs, PCAP, sessions/counters |

### 10.3. Analyzing Existing PCAPs

~~~bash
capinfos /var/tmp/fwt-01.pcap

tshark -r /var/tmp/fwt-01.pcap \
  -Y 'tcp.flags.syn == 1 || tcp.flags.reset == 1' \
  -T fields -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport \
  -e tcp.flags.syn -e tcp.flags.ack -e tcp.flags.reset

tshark -r /var/tmp/fwt-01.pcap -q -z conv,tcp
sha256sum /var/tmp/fwt-01.pcap
~~~

A SHA-256 hash proves file bytes remained unchanged since hashing, but **does not prove the capture was complete**, independently establish provenance, or replace evidence collection logs. HTTPS payload content cannot be inferred from encrypted TCP/TLS metadata.

## 11. Firewall Logs, Hit Counters, and Session Tables

Each test should record a **test ID**, UTC window, and firewall entries:

| Field | Values to Read |
|---|---|
| Event time | Device-logged timestamp; check clock skew |
| Source/destination IP | Pre- and post-NAT where applicable |
| Source/destination zone | Confirms correct policy domain |
| Protocol and ports | TCP, UDP, or actual protocol, source and destination ports |
| Rule UUID/name | Actually matched rule, not just expected rule |
| Action and security profile | ALLOW/DENY/REJECT, downstream IPS/WAF/App-ID |
| Session ID/state | Distinguish new/established/reused |
| Route/egress | Interface, VRF, next hop, and actual path |
| Bytes/packets | Corroborating metadata; does not prove payload content |

**Incrementing hit counters** indicate a rule matched but cannot replace application verification. If multiple tests run concurrently, relying on hit counters alone risks misattributing flows. Use timestamps, tuples, and session IDs whenever possible.

An **ALLOW** log can appear when the firewall accepts the opening packet even if the server never replies. **DENY** logging may be partial or sampled by configuration. When logs are missing, check the log pipeline, policy logging flags, filters, timezone, and packet path before concluding no traffic arrived.

## 12. Seven Common Causes of Unexpected Results

### 12.1. Rule Ordering and Shadowing

An example **first-match** policy:

~~~text
RULE-10: ALLOW  USER -> APP  any
RULE-20: DENY   USER -> APP  tcp/22
RULE-30: ALLOW  USER -> APP  tcp/443
~~~

If RULE-10 evaluates first and covers the entire flow, RULE-20 and RULE-30 may never match. Merely “having a DENY rule” does not prove SSH is blocked. Check **actual rule hits** and test results, then refine overly broad/preceding rules per vendor policy semantics.

### 12.2. Existing Sessions Surviving Rule Changes

A firewall switches ALLOW to DENY, yet browsers keep working via connection pools or session state. To verify new rules, open a **brand-new TCP session** within approved scope and inspect the session table. Clear sessions on production only for explicitly identified test flows with operations approval.

### 12.3. NAT Changing Addresses or Ports

Example:

~~~text
Client:              10.20.10.25:52001
Requested VIP:       198.51.100.10:443
Translated server:   10.20.40.10:443
Possible SNAT:       10.20.99.1:52001
~~~

`198.51.100.0/24` is a documentation block. Depending on the product, policies match pre- or post-NAT addresses. Inspect session/NAT translations before claiming the server saw the “wrong IP” or the rule missed an address.

### 12.4. Asymmetric Routing, PBR, SD-WAN, and Bypass Paths

Requests crossing Firewall-A while replies return via another path can trigger stateful drops or hide return logs. VPNs, VRFs, shortcut routes, load balancer paths, or cloud route tables can also carry traffic **around the firewall under test**.

Inspect bidirectional routes, ingress/egress interfaces, packet captures, policy routes, and NAT; traceroute alone is insufficient since ICMP may follow a different path than TCP.

### 12.5. DNS, FQDN Objects, and CDNs

One hostname can resolve to different IPs by resolver, DNS cache, CDN, split-horizon, or IPv6 AAAA. Firewalls using FQDN objects update IPs on their own timers. Record the **actual connected IP**, DNS resolver, active FQDN object state, and Host/SNI for L7 policies. Never assume every request to a hostname hits one IP.

### 12.6. Missing IPv6 Policy Parity

A dual-stack host may accept SSH over IPv6 while IPv4 is properly blocked. In an IPv6 lab, test separately:

~~~bash
nc -6 -vz -w 3 fd20:20:90::11 22
~~~

The address above is an illustrative IPv6 ULA. If no IPv6 endpoint exists to test, record NOT RUN; never claim IPv6 PASS based on IPv4 tests.

### 12.7. Firewall ALLOW, Blocked by IDS/IPS, WAF, or Application Policy

Traffic may pass L4 rules yet be rejected by IPS signatures, URL filtering, WAF, TLS inspection, App-ID, or endpoint authentication. Verify decisions across **security policy**, **security profile**, and **application** separately; never add an allow-any rule to bypass an intentional block at another layer.

Additionally, HTTP/3 over **QUIC/UDP 443** can follow a different path than TCP/443. Where QUIC is supported, test UDP/443 and fallback explicitly rather than assuming `nc` TCP checks cover all HTTPS.

## 13. Isolation Workflow When Tests Fail

~~~mermaid
flowchart TD
    A["Test differs from expectation"] --> B{"Source, target, port, zone,<br/>and timestamp correct?"}
    B -->|No| C["Fix test setup, record conditions"]
    B -->|Yes| D{"Did firewall see packets?"}
    D -->|No| E["Check routes, VLAN, VPN,<br/>PBR, NAT, capture point"]
    D -->|Yes| F{"Matched expected rule?"}
    F -->|No| G["Check rule order, objects,<br/>shadowing, zones, pre/post NAT"]
    F -->|Yes| H{"Action as expected?"}
    H -->|No| I["Check stateful sessions,<br/>L7/security profiles"]
    H -->|Yes| J{"Server got packets and replied?"}
    J -->|No| K["Egress, return path,<br/>host firewall, and listener"]
    J -->|Yes| L["Verify TLS, app,<br/>auth, and determine verdict"]
~~~

### 13.1. Common Diagnostic Table

| Symptom | Suspect | Verification Step |
|---|---|---|
| Negative TCP/22 connect succeeds | Broad allow rule, session reuse, bypass | Actual rule hit, new session, packet path |
| Positive TCP/443 times out | Rule, route, server/host firewall | Dual-sided capture, server listener |
| Firewall ALLOW, app returns 503 | Backend failure or proxy | App health, load balancer logs |
| No firewall logs | Alternate path, logging off, SIEM lag | Routing, capture, logging pipeline |
| DNS UDP OK, TCP 53 fails | TCP blocked, resolver not listening TCP | `dig +tcp`, logs and listener |
| HTTP 401/403 | App/AAA/WAF rejection | HTTP/proxy/app/WAF logs |
| IPv4 DENY, access still works | IPv6 or alternate path | IPv6 ACL, proxy, routing |
| Server sees different source IP than client | SNAT/proxy/load balancer | NAT/session mapping |
| VPN test differs from LAN | Split tunnel, pool/identity, routing | VPN policy, zone, client routes |

**Do not blame the firewall** before verifying traffic actually reached that firewall and the server was ready to answer.

## 14. Before-and-After Change Testing Sequence

Suppose `ALLOW USER → APP any` is overly broad. The goal is narrowing it to `App01:443` while preserving DNS.

**Before change:** record rule IDs and export config; verify USER source, baseline App01/DNS01 health; run FWT-01/02/03/04/05; save packets/logs/counters and PASS/FAIL/INCONCLUSIVE results.

**Implementation:** under change control, replace the broad rule with least privilege. The pseudopolicy below **is not copy-pasteable vendor syntax**:

~~~text
ALLOW USER  -> App01      TCP/443
ALLOW USER  -> DNS01      UDP/53, TCP/53
DENY  USER  -> App01      TCP/22
DENY  USER  -> Mgmt01     TCP/22
ALLOW ADMIN -> Mgmt01     TCP/22
DENY  GUEST -> APP/MGMT   any
DENY  other inter-zone flows unless explicitly approved
~~~

**After change:** initiate new connections and repeat prior tests; confirm FWT-01 still receives valid HTTP/TLS, FWT-02 hits firewall DENY, DNS still works, and GUEST stays closed. Reconcile rule IDs with logs, app health, sessions, and live configuration.

**Rollback when:** critical services break beyond thresholds, admin access drops, rules hit wrong zones, evidence is insufficient to verify the change, or new risks emerge. Roll back to the operations-approved config, then rerun allow/deny smoke tests. A UI message saying “rollback completed” is insufficient without functional verification.

## 15. Specifics for VPN, Wi-Fi, and Cloud

### 15.1. VPN

VPN user vs. VPN admin connections may differ in IP pools, identity groups, split tunneling, routes, and zones. Test plans must record exact **VPN group, assigned IP, routing policy, and path**. Never assume having an internal IP automatically routes through the central firewall.

### 15.2. Guest, Corporate, and IoT Wi-Fi

To test wireless isolation, connect a test device to the exact SSID and confirm VLAN/NAC mapping and gateway. Test from guest/IoT to management or APP per the matrix, observing firewall policies and controller logs. With roaming/dynamic VLANs, verify device identity and policy post-roam.

### 15.3. Cloud

Cloud environments may stack security groups, NSGs, subnet NACLs, route tables, network firewalls, NAT gateways, load balancers, host firewalls, and service meshes. Traffic between two VMs in the same subnet **does not necessarily** cross a central firewall. Identify the exact control points under test and choose sources/destinations accordingly.

Some security groups are stateful while NACLs are stateless or vary across providers; check return rules and ephemeral ports. Cloud flow logs contain only metadata and can lag or sample; always cross-check with endpoint and application logs.

## 16. Evidence-Backed Result Reporting

### 16.1. Consolidated Log Example

These events are simulated data, not exact vendor output:

~~~text
2026-01-15T09:00:00Z TEST id=FWT-01 src=10.20.10.25 dst=10.20.40.10 tcp/443
2026-01-15T09:00:01Z FW   policy=ALLOW-USER-APP action=ALLOW session=8101 src=10.20.10.25 dst=10.20.40.10
2026-01-15T09:00:02Z APP  client=10.20.10.25 GET /health status=200
2026-01-15T09:01:00Z TEST id=FWT-02 src=10.20.10.25 dst=10.20.40.10 tcp/22
2026-01-15T09:01:01Z FW   policy=DENY-USER-SSH action=DENY src=10.20.10.25 dst=10.20.40.10
2026-01-15T09:02:00Z TEST id=FWT-06 src=10.20.50.25 dst=10.20.90.11 tcp/22
2026-01-15T09:02:01Z FW   policy=ALLOW-ADMIN-MGMT action=ALLOW session=8102 src=10.20.50.25 dst=10.20.90.11
2026-01-15T09:02:02Z SSH  user=lab-admin auth=SUCCESS src=10.20.50.25
~~~

FWT-01 has firewall ALLOW and HTTP 200, corroborating both policy and service. FWT-02 has matching firewall DENY, supporting that new packets were blocked. FWT-06 pairs network ALLOW and auth SUCCESS; do not extrapolate from one SSH login to claim all accounts have access.

### 16.2. Sample Results Table

| Test ID | UTC | Expected | Observed | Evidence ID | Verdict |
|---|---|---|---|---|---|
| FWT-01 | 09:00 | HTTPS ALLOW | HTTP 200, FW ALLOW | FW-L01, APP-L01 | PASS |
| FWT-02 | 09:01 | SSH DENY | Client failed connect; FW DENY | FW-L02 | PASS |
| FWT-03 | 09:04 | DNS UDP ALLOW | Valid DNS reply, resolver log | DNS-L01, FW-L03 | PASS |
| FWT-05 | 09:07 | Mgmt SSH DENY | Timeout, no firewall log found | CLIENT-T05 | INCONCLUSIVE |
| FWT-06 | 09:02 | Admin SSH ALLOW | Network ALLOW, auth SUCCESS | FW-L04, AAA-L01 | PASS |
| FWT-12 | — | IPv6 DENY | No IPv6 endpoint available | — | NOT RUN |

Values are illustrative. FWT-05 cannot PASS because no evidence confirms packets reached the firewall and were blocked there.

### 16.3. Evidence Manifest

Record **Test Run ID**, Test ID, source/destination assets, subnet/zone, protocol/port, UTC start/end times, expected/actual, rule UUID, NAT/session, log/capture sources, tester, reviewer, and file hashes where artifacts exist.

Protect PCAPs/logs with least privilege and organizational retention policies; test traffic may contain tokens or sensitive app data. Hashing exported files checks byte-level integrity, not log completeness.

## 17. Measuring Coverage and Testing Quality

**Coverage** spans multiple dimensions:

- Sources: USER, ADMIN, GUEST/IoT, VPN, cloud workloads.
- Destinations: APP, management, DNS, Internet egress, private/public endpoints.
- Protocols: TCP, UDP, IPv4, IPv6, TLS/HTTP, DNS UDP and TCP.
- Directions: inbound/outbound, new connections and return packets.
- Paths: NAT, primary/failover, PBR/VRF/VPN/SD-WAN.
- Policy: allow, deny, implicit deny, exceptions, shadowed rules, and application layer.
- State: before/after change, new/existing sessions, HA/failover if approved.
- Observation: client, firewall ingress/egress, server, SIEM/telemetry.

For example, with 12 mandatory tests—10 PASS, 1 FAIL, and 1 NOT RUN—the pass rate over mandatory tests is **10/12 = 83.3%**. Never hide a critical FAIL behind an aggregate percentage; every FAIL/NOT RUN needs a risk rating, owner, and remediation plan.

Good testing **is not just running many cases**. Cases must originate from the right zones, have measurable outcomes, boundary evidence, separate app vs. network errors, and regression coverage.

## 18. Scenario Exercises

### Exercise 1 — Rule Shadowing

Firewall ordering:

~~~text
10 ALLOW USER -> APP any
20 DENY  USER -> APP TCP/22
30 ALLOW USER -> APP TCP/443
~~~

After adding rule 20, TCP/22 connections still succeed. Explain the situation and propose sufficient corroborating evidence.

**Hint:** in a first-match firewall, rule 10 overshadows rule 20 so packets never reach rule 20. Check rule hit logs, find shadowed rules, narrow allow-all to least privilege, and retest with a new session.

### Exercise 2 — Timeout Does Not Equal DENY

From USER, TCP/22 to Mgmt01 times out with no firewall logs. The tester marks PASS. Evaluate this.

**Hint:** insufficient. Confirm correct source zone/route, packet arrival at ingress, and matching DENY rule or counter/capture. Otherwise mark INCONCLUSIVE.

### Exercise 3 — DNS UDP Works, TCP 53 Fails

UDP DNS replies validly while `dig +tcp` times out. Propose an isolation workflow.

**Hint:** check TCP/53 rule separately, TCP listener on DNS01, host firewall, return route, server logs, and firewall logs. Do not declare full DNS PASS.

### Exercise 4 — Firewall ALLOW, App Unusable

Firewall logs ALLOW TCP/443, while curl returns a certificate error or HTTP 503. Should ANY-ANY be opened?

**Hint:** no. Inspect TLS cert/hostname, app health, load balancer, WAF, reverse proxy, security profiles, server logs, and return path.

### Exercise 5 — IPv6 Bypass

IPv4 SSH to Mgmt01 is blocked, yet IPv6 SSH is open. What should the report record?

**Hint:** FAIL for management-plane isolation if IPv6 is in scope; record IPv6 source/target, rule hits, recommend matching IPv6 ACL/firewall rules, and retest.

### Exercise 6 — Propose a Matrix

For the section 4 environment, design at least 8 tests including at least 3 negative, 3 positive, and 1 regression test. For each, list source, destination, zone, protocol, port, outcome, rule ID, and proof method.

**Passing criteria:** tests use proper vantage points, never equate TCP connect with app function, and never mark negative PASS without control-point logs.

### 18.1. 100-Point Rubric

| Criterion | Points | Evidence |
|---|---:|---|
| Scope, authority, and Test Plan | 15 | Clear objectives and stop conditions |
| Allow/deny matrix | 20 | Covers sources, targets, ports, zones |
| TCP/UDP/app execution | 15 | Right tools, listeners verified |
| Firewall/capture/log correlation | 20 | Rule ID, action, NAT/session |
| Failure & false-PASS analysis | 15 | Routing, shadowing, sessions, IPv6 |
| Regression/rollback | 10 | Rule change and recovery plan |
| Reporting and evidence | 5 | PASS/FAIL/INCONCLUSIVE, evidence |
| **Total** | **100** | Evaluated on evidence rather than probe count |

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reading rules without sending traffic | Misses shadowing/bypass | Test exact tuples, inspect hits |
| Using ping instead of TCP/443 | Wrong protocol tested | `nc` + `curl` and server logs |
| Assuming timeout means firewall DENY | False PASS | Ingress capture + rule/counter |
| Assuming TCP connect means HTTPS OK | Misses L7/TLS | Test application endpoint |
| Using wrong VLAN/SSID/VPN group | Wrong policy tested | Verify source/route first |
| Failing to separate UDP and TCP | Misses DNS TCP/53 | Test each transport intentionally |
| Forgetting NAT | Correlates wrong IPs | Original/translated tuples |
| Forgetting existing sessions | Misjudges new rules | Open new connections |
| Forgetting IPv6/QUIC | Leaves unverified alternate paths | Test relevant protocols/stacks |
| Concluding PASS from missing firewall logs | Traffic may have bypassed firewall | Capture, routing, logging health |
| Opening allow-any to fix errors | Expands attack surface | Isolate root cause by layer |
| Skipping regression testing | Legitimate apps may break | Before/after positive tests |
| Missing file evidence and owner | Cannot review or retest | Evidence manifest and ticket |

## 20. Pre-Handover Checklist

- [ ] Test Plan specifies assets/zones, IPs, protocols/ports, approvers, and stop conditions.
- [ ] Test source confirmed in right VLAN/VPN/VRF; target has active listener and service.
- [ ] Pre-change configs, routes, NAT, rule order, and baselines saved.
- [ ] Positive tests check both network flow and application service.
- [ ] Negative tests confirm the intended firewall/rule actually blocked traffic.
- [ ] UDP checked via app response and logs; no conclusions from single timeouts.
- [ ] Rule ID, action, timestamp, source/zone, destination, session, and NAT mapping recorded where relevant.
- [ ] Stateful sessions, shadowed rules, local-in policies, NAT, routing, IPv6, and L7 considered.
- [ ] VPN, Wi-Fi, DNS, proxy, IDS/IPS, and cloud dependencies checked when in scope.
- [ ] Evidence from client, firewall, server, or sensor satisfies each test's criteria.
- [ ] Log/PCAP files are scope-bounded, stored under access control, with evidence ID/hash recorded.
- [ ] Every FAIL, INCONCLUSIVE, and NOT RUN has a reason, owner, and next step.
- [ ] Post-change regression tests, business sign-off, and rollback plan exist.
- [ ] Report separates proven findings, residual risks, and unverified scope.

**Completion criterion:** a firewall rule is verified when test traffic from the **right location and protocol** produces the **intended policy action** with consistent evidence across client, firewall, and target. This elevates network control from “a rule exists in config” to a measurable, retestable capability usable in monitoring and incident response.
