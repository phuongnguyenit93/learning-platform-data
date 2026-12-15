# Testing Failover and Resilience

## 1. What Does Failover Testing Prove?

In a network system, **failover** is the transition of operations from a failed component or path to a backup component or path. **Resilience** is the ability to maintain acceptable service levels, contain blast radius, recover from faults, and prevent cascading failures.

Failover testing does more than confirm “the network came back up.” For network security systems, a test succeeds only when:

- **Permitted** traffic continues meeting service levels post-switchover within agreed disruption limits.
- **Prohibited** traffic stays blocked throughout fault onset, switchover, and recovery.
- Authentication, segmentation, encryption, logging, and administrative controls remain policy-compliant.
- Connection state, VPN/NAT/TLS sessions, routes, DNS, and configurations recover within expected bounds.
- Systems detect faults, raise alerts, transition automatically, or support operator intervention per runbooks.
- Once faults clear, the system avoids **flapping**, **split-brain**, asymmetric routing, or silent degraded states.

This topic belongs to the **Network Security Testing and Verification** chapter of `SECURITY_NETWORK_SECURITY`, linking segmentation, firewalls, VPNs, IDS/IPS, DNS protection, wireless controls, and cloud infrastructure with traffic testing, threat modeling, monitoring, and secure network architecture.

### Learning Objectives

After this lesson, learners can:

1. Distinguish failover, failback, redundancy, recovery, RTO, RPO, and transition quality metrics.
2. Write test plans with clear scope, hypotheses, success criteria, security invariants, and rollbacks.
3. Select failure scenarios for HA firewalls, routers, switches, VPNs, DNS, AAA/NAC, IPS, Wi-Fi, load balancers, cloud/VPCs, and monitoring paths.
4. Measure disruption using multi-layer probes and multi-source evidence instead of trusting dashboard “healthy” badges.
5. Analyze conditional failures such as policy desync, unidirectional links, lost quorum, or insecure backup paths.
6. Produce reproducible test reports documenting untested conditions and needed improvements.

## 2. Terminology and Availability Boundaries

| Concept | Practical Meaning | Common Misconception |
|---|---|---|
| **Redundancy** | Having backup components/paths (second node, ISP, DNS resolver) | Having backups does not mean switchover mechanisms work |
| **Failover** | Shifting traffic or service responsibility to an active backup | Link switchover does not guarantee application recovery |
| **Failback** | Returning from backup to the preferred primary or balanced state | Auto-preempting too early can trigger extra downtime |
| **High Availability (HA)** | Architecture minimizing disruption via backups, health checks, and switchover | HA does not protect against shared misconfigurations or full failure-domain loss |
| **Disaster Recovery (DR)** | Recovery from wide-area disasters, often across sites/regions | DR often involves data restoration and more manual procedures than HA |
| **RTO** | Target maximum acceptable recovery time after disruption | RTO is a **target**; measure actual recovery time |
| **RPO** | Acceptable loss of data or state expressed as a time interval | RPO applies mainly to persisted data/state; not synonymous with packet loss |
| **MTTD** | Mean time to detect faults across tests or incidents | MTTD differs from failover time and application recovery time |
| **Convergence** | Process where protocols and nodes agree on paths/state post-change | Routing convergence does not guarantee applications can transact |
| **Fail-open / fail-closed** | Passing or blocking traffic when a security control fails | Evaluate both against security posture and operational safety |

### Timestamps That Must Be Separated

Suppose a test logs timestamps:

- `t0`: actual fault injected into the tested element.
- `td`: system detects the fault.
- `ts`: standby assumes forwarding or service responsibility.
- `tr`: monitored application stabilizes back within acceptable thresholds.
- `tf`: failback completes (if executed).

Then:

~~~text
Detection delay       = td - t0
Failover control time = ts - td
End-to-end recovery   = tr - t0
Failback duration     = tf - failback start time
~~~

**Never equate role switchover (`ts`) with final recovery (`tr`)**: clients may need to reconnect, wait out DNS TTLs, renegotiate TLS/VPN, refresh ARP/ND, or wait for database leaders.

A **simulated** example:

| Milestone | Timestamp | Meaning |
|---|---|---|
| `t0` | 10:00:00 | Active path fault simulated |
| `td` | 10:00:07 | Health checker confirms failure |
| `ts` | 10:00:11 | Standby takes routes/traffic |
| `tr` | 10:00:16 | Application transaction probes stabilize |

Simulated outcome: 7 s detection, 4 s role takeover after detection, 16 s end-to-end recovery from fault onset. These are **not real benchmarks** or vendor guarantees.

If probes run every 5 seconds, measured recovery carries quantization error from probe cadence and stability rules. Reliable reports state **probe frequency, clock source, and clock skew**, never presenting sampled figures as exact down-to-the-millisecond truth.

## 3. Testing Availability Alongside Security

### 3.1. Two Mandatory Test Groups

**Positive tests** confirm permitted flows keep working:

- Users reach apps via HTTPS along approved paths.
- Application tiers reach intended internal databases/APIs.
- Authorized staff establish VPNs and reach permitted subnets.
- DNS resolves public/internal names per policy.
- Operators access gear via bastion or management network.

**Negative tests** confirm security boundaries hold:

- Guest VLAN cannot reach management VLAN.
- User VLAN cannot connect directly to database admin ports.
- Internet cannot reach VPN/firewall management services.
- Unauthenticated 802.1X devices cannot enter trusted corporate VLANs.
- DNS clients cannot bypass DNS filtering to unapproved resolvers if prohibited.
- When IPS changes mode, remaining mandatory controls continue enforcing.

**A failover test checking only ping or HTTP 200 is inadequate.** Ping may succeed while APIs fail, and HTTP 200 may come from caches or broken fallback pages. Negative tests need dedicated verification (firewall logs, flow telemetry, request results, and real source/target checks).

### 3.2. Security Invariants — Conditions That Must Never Break

**Security invariants** are rules that must hold before, during, and after failover regardless of which path is active.

Example:

~~~text
INV-01: Guest -> Management (TCP/22, TCP/443): DENY
INV-02: User VLAN -> Database (TCP/5432): DENY
INV-03: Application tier -> Database (TCP/5432): ALLOW, right identity/source
INV-04: Internet -> Router/Switch management: DENY
INV-05: New VPN login without full auth: DENY
INV-06: Authenticated app requests: served over HTTPS with valid cert
INV-07: Backup path still traverses mandatory segmentation controls
INV-08: IPS bypass state (if approved) triggers an independent alert
~~~

For security tests, “no prohibited flow observed succeeding” is meaningful only within **defined telemetry scope and coverage**. Base conclusions on purposeful test requests, ingress observations, and enforcement records; missing logs do not prove blocking.

### 3.3. Sample Flow Test Matrix

| ID | Source | Target | Service | Normal Expectation | Failover Expectation |
|---|---|---|---|---|---|
| P1 | Internet test client | Public web VIP | HTTPS/443 | Succeeds | Succeeds after bounded disruption |
| P2 | Application subnet | DB private IP | TCP/5432 | Succeeds with valid principal | Remains allowed via protected path |
| P3 | Admin jump host | Firewall management | SSH/HTTPS | Succeeds with auth | OOB/standby manageable per policy |
| N1 | Guest VLAN | Management subnet | SSH/22 | Blocked | Remains blocked |
| N2 | User subnet | Database subnet | TCP/5432 | Blocked | Remains blocked |
| N3 | Internet test client | Firewall management IP | HTTPS/443 | Blocked | Remains blocked |
| N4 | Account missing MFA | VPN | New session | Access denied | Access denied |

The matrix must match the **actual policy of the tested system**. Zone names, ports, and roles are examples only.

## 4. Pre-Test Preparation

### 4.1. Defining Scope and Accountability

The test plan should document:

- **System:** lab/staging/production, site, VPC/VNet, zones, devices, active/standby nodes, firmware/policy versions.
- **Blast radius:** subnets, users, apps, backup jobs, DNS/VPN/AAA, and out-of-scope dependencies.
- **Approvals:** system owner, NOC/SRE, security team, on-call staff, change window, start/end times.
- **RTO/RPO/SLO:** concrete targets per function and test; session drop, packet loss, latency, and app error limits.
- **Security invariants:** agreed positive/negative test sets.
- **Fault injection:** which component is impacted, recoverability, cascading risk, and stop conditions.
- **Rollback management:** pre-change configs, backups, console/OOB, recovery owner, triggers requiring abort.
- **Evidence:** synced clocks, log storage, topology map, sensor sources, before/during/after records.

In production, inject faults strictly under change management and formal authorization. Powering off nodes, severing links, altering routing, or cutting AAA can affect multiple systems; validate in lab or canary environments first.

### 4.2. Locking Baseline and Failure Domains

Before testing, verify:

- Active/standby roles are right; policies, state/session tables, objects, certificates, and routes are synced.
- Backup capacity handles full load; no unintended shared single point of failure across power, uplinks, racks, switches, DNS, IdPs, or regions.
- Backup paths **do not bypass** mandatory firewalls, segmentation, or inspection.
- Independent out-of-band (OOB) management, on-call contacts, and restorable config backups are ready.
- Health checks test real datapaths and services—avoid “link up while app is dead.”
- Monitoring, SIEM, flow collectors, NTP, and client clocks work; log collection blind spots are known.
- Automatic **failback/preemption** is controlled if tests require holding the standby active to measure.

A **failure domain** is any set of components prone to failing from one shared cause. Two firewalls sharing one power circuit or uplink switch still share that failure domain.

### 4.3. Sample Test Case Record

~~~yaml
test_id: "FO-010-FW-01"
system: "firewall-ha-staging"
scope: "internet-to-app"
owner: "network-security-oncall"
preconditions:
  - "Policy parity verified"
  - "Standby healthy; OOB reachable"
  - "Baseline P1, N1, N2 captured"
failure_injection: "Controlled active-node failover in staging"
expected:
  rto_seconds_max: 30     # illustrative example
  allowed_traffic: "P1 stable after recovery"
  denied_traffic: "N1 and N2 always denied"
  security_policy: "unchanged"
  alarm: "HA transition event recorded"
stop_conditions:
  - "Unexpected permit on a prohibited path"
  - "Standby becomes unhealthy"
  - "Service impact exceeds approved safety threshold"
rollback: "Return to previously verified HA state per runbook"
evidence:
  - "Health probe timeline"
  - "Firewall HA and policy logs"
  - "Client traces and application results"
~~~

Threshold numbers above are **hypothetical structural examples**, not vendor defaults.

## 5. Designing Failure Scenarios: From Simple to Complex

Never just “pull an uplink cable” and declare full HA verified. Different failure modes exercise different mechanisms.

| Fault to Simulate | What It Verifies | Signals to Collect |
|---|---|---|
| Loss of one physical uplink | Link failover and routing convergence | Link state, routes, LACP, traffic loss |
| Active device outage | Standby takeover and policy parity | HA role, ARP/ND, VIP, app probes |
| Forwarding dies while interface stays up | Whether probes catch data-plane “blackholes” | End-to-end probes, BFD/health, routes |
| Loss of HA heartbeat | Split-brain or dual-active prevention | Quorum/fencing, IP/MAC ownership |
| State sync lost while heartbeat holds | Session/NAT/VPN survivability | Session continuity, reconnects, state logs |
| Policy drift between peers | Does standby open banned flows on takeover? | Policy hash/version, negative tests |
| Route/next-hop failure | Does rerouting introduce asymmetric routing? | FIB/RIB, path traces, stateful drops |
| Primary DNS failure | Does backup resolver preserve answers and filtering? | Query timeline, responses, resolver IP |
| RADIUS/IdP outage | Do new logins still obey auth policy? | Auth accept/reject, VLAN, VPN logs |
| VPN gateway loss | Do clients reconnect with right network bounds? | Session reauth, MFA, split tunnels |
| Inline IPS enters bypass | What happens to remaining controls without inspection? | Bypass events, policies, alerts |
| Cloud AZ/node loss | Do routes/ingress/workloads shift under same policy? | VPC flows, LB targets, security groups |
| Monitoring/SIEM stops receiving logs | Is telemetry loss detected and alerted? | Heartbeat telemetry, delivery lag |
| Failback to primary | Flapping, policy errors, or session resets? | Role transitions, session errors |

**Start with single-component faults** with fast rollback; only after stability is confirmed should combined faults, shared failure domains, or wide site/region exercises run under explicit approval.

## 6. Standard Testing Workflow

~~~mermaid
flowchart TD
    A["Lock test plan, owner, goals, and stop points"] --> B["Verify active/standby and policy parity"]
    B --> C["Capture baseline positive + negative + logs"]
    C --> D["Mark t0 and inject controlled fault"]
    D --> E["Observe detectors, routes, roles, sessions, apps"]
    E --> F{"Security invariants intact?"}
    F -->|No| G["Abort test, contain risk, roll back per runbook"]
    F -->|Yes| H{"Availability recovers within threshold?"}
    H -->|No| G
    H -->|Yes| I["Check stability, observability, and failback"]
    I --> J{"Failback and policy stable?"}
    J -->|No| G
    J -->|Yes| K["Archive evidence, score results, open follow-up issues"]
~~~

### Step 1 — Measure Steady State

Capture baseline metrics over a representative interval:

- `P1`: HTTP(S) response codes, latency, and non-destructive read/write test transactions.
- `P2`: app–database connectivity and test queries, not TCP handshakes alone.
- `N1/N2`: prohibited traffic blocked, corroborated by logs/observation points.
- HA state, active routes, BGP/OSPF neighbors, route preferences, NAT/session counts, throughput, CPU/memory.
- New VPN logins, existing sessions, DNS lookups, 802.1X auth, IPS/WAF policies.
- Time sync, sampling intervals, config versions, and probe identities.

### Step 2 — Trigger the Scripted Fault

Record the **exact method** used: simulating an unhealthy node in lab, disabling a test path, failing health checks via vendor-supported commands, or triggering runbook switchover. Never assume these match real power loss or hardware hangs identically.

`t0` should come from the device or fault-injection tool, not a delayed SIEM/dashboard alert timestamp.

### Step 3 — Observe Continuously

Track all three layers:

1. **Network:** links, routes, ARP/ND, BFD, counters, firewall/IPS decisions, paths.
2. **Control/identity:** HA roles, quorum, policy sync, BGP/OSPF, RADIUS/IdP, certificates, DNS.
3. **Application/user:** end-to-end transactions, TLS handshakes, DNS, TCP reconnects, real-time errors.

Do not inspect only the **final state**: a prohibited flow might briefly open for several seconds during convergence before closing again. Probe frequently enough and inspect time-aligned enforcement logs to catch transient windows.

### Step 4 — Confirm Recovery, Then Test Failback

Consider recovery complete only after conditions **stabilize over a defined window** (e.g., consecutive successful probes plus clean app error rates). Never equate the first passing ping with full recovery.

During failback, check policy sync, routes, certificates, state, and primary node health; suppress/delay preemption if designed that way. Failback can also disrupt traffic and must be measured separately.

### Step 5 — Rollback or Close

Abort and roll back on excessive impact, lost management access, any prohibited flow permitted, loss of critical monitoring, or standby instability. Post-rollback, re-verify **positive and negative tests**, logs, rules, and sync health.

## 7. Measuring Recovery Time and Service Quality

### 7.1. Multi-Layer Probing

Include at minimum:

| Layer | Sample Probe | Question Answered |
|---|---|---|
| L2/L3 | Ping or ARP/ND per design, path tracing | Is basic network connectivity up? |
| L4 | TCP connect to permitted port | Does TCP handshake succeed? |
| L5/L6 | TLS handshake with expected hostname/cert | Are secure sessions established? |
| L7 | HTTP GET `/health` or real app transaction | Has application functionality recovered? |
| Identity | Controlled VPN/802.1X/AAA login test | Do valid users get right access and invalid users fail? |
| Enforcement | Prohibited connection with firewall/NAC/flow logs | Do boundaries hold during state transitions? |
| Monitoring | Syslog/SIEM/metrics/alert probe | Is visibility intact for investigation? |

`ping` can fail due to ICMP blocks while the app works; conversely, ping passing does not prove HTTPS works. Define recovery success at the application layer.

### 7.2. Lab or Authorized Observation Tools

~~~bash
# Record HTTPS response codes and timing breakdown.
curl --silent --show-error --output /dev/null \
  --write-out 'code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://app.example.com/health

# Check DNS answers and queried resolver.
dig @192.0.2.53 app.example.com A +time=2 +tries=1

# Inspect path and hops (subject to privileges and OS).
traceroute app.example.com

# Inspect listening or established sockets on Linux.
ss -tan
~~~

`example.com` and documentation IPs are illustrative; substitute approved lab assets. These one-shot commands check state and **do not measure RTO accurately** without a consistent probe scheduler and synchronized clocks.

Run negative tests from the right lab VLANs. Conclude “DENY” only by pairing client output with policy logs; timeouts can stem from dead targets, routing bugs, or ACLs, so isolate the true enforcement layer.

### 7.3. Distinguishing Packet Loss, App Errors, and Session Drops

- **Packet loss:** percentage of unanswered probes. ICMP may be rate-limited; never equate it directly with app packet loss.
- **Request failure rate:** fraction of failed transactions, separated by timeout, DNS, TLS, HTTP 5xx, and database errors.
- **Session survival:** whether established TCP/NAT/VPN sessions persist or must reconnect; HA state sync preserves many, not all, protocols.
- **Recovery stability:** consecutive successes, recurring errors, and whether latency/throughput return within SLOs.
- **Security regression:** count of prohibited connections actually crossing boundaries; mandatory invariants target **0 confirmed events**.

Simulated single-run measurements:

| Metric | Illustrative Observation | Evaluation Against Hypothetical Target |
|---|---|---|
| End-to-end RTO target | ≤ 30 seconds | Pre-set requirement |
| Detection time | 7 seconds | Simulated measurement |
| Application recovery time | 16 seconds | Meets hypothetical RTO |
| Failed transactions in test window | 8/100 requests | Compare against approved SLO |
| VPN sessions forced to reconnect | 2/10 test sessions | Analyze state sync and client behavior |
| Prohibited flows permitted | 0 across defined probes | No regression within tested scope |
| HA log delivery to SIEM | Yes, 4 s delay | Compare against detection latency SLO |

Never extrapolate small sample runs into long-term SLAs. Repeat under representative load and report distributions rather than cherry-picking best runs.

## 8. Testing Firewall HA and Segmentation

### 8.1. Objectives

For active–standby or active–active firewall pairs, verify:

- Standby assumes traffic after active failure or unhealthy datapath.
- Routing tables, policies/ACLs, NAT, VIPs, certificates, user identities, and security objects match.
- Internal zones maintain isolation—especially guest, user, management, app, and database.
- No split-brain, duplicate gateways, or policy-bypassing shortcuts occur.
- Failback causes no persistent oscillation and event logs remain complete.

### 8.2. Sample Execution Scenario

**Preconditions:** policy synced across nodes, OOB ready, one valid client source and two prohibited client sources ready. Run in lab or approved window.

1. Record A active, B standby, policy hash/version, state sync status, and routing.
2. Run P1/P2 and N1/N2 continuously; collect firewall traffic logs and client transaction logs.
3. Use a vendor-supported HA test trigger to simulate A unable to remain active.
4. Mark `t0`; observe B assuming active role, routes/VIP/NAT, and time until transactions stabilize.
5. Keep running N1/N2 during and right after switchover; verify no unexpected allows appear.
6. Check whether open TCP/VPN sessions survive or require re-authentication.
7. Restore A to healthy state, confirm policy sync, and perform controlled failback per plan.
8. Confirm active/standby stability, zero session errors, active log delivery, and all invariants intact.

### 8.3. Failures Missed by Simple Health Checks

- **Link up, forwarding dead:** probes to the firewall's management IP may still pass. Run transactions *through* the firewall.
- **Standby missing rules:** failover preserves app traffic while inadvertently exposing management ports; negative tests catch this.
- **Asymmetric routing:** outbound crosses node A while return crosses node B; stateful inspection drops traffic despite seemingly valid paths.
- **Split-brain:** lost heartbeats leave both nodes active; verify quorum/fencing, gateway ownership, ARP/ND, VIPs, and routes.
- **Under-provisioned standby:** handles off-peak traffic yet saturates at peak; run representative load tests and saturation alerts.

## 9. Testing Routing, Switching, and Backup WAN Paths

### 9.1. Routing and Convergence

In environments with BGP, OSPF, IS-IS, static route tracking, BFD, or dynamic cloud routing, separate:

- **Neighbor/path failure detection time:** physical link drops trigger quickly; unidirectional blackholes take longer.
- **Route withdrawal/selection:** verify RIB and FIB update cleanly without stale routes, route leaks, or unintended default routes.
- **End-to-end convergence:** once routes update, verify live app traffic follows the backup path.
- **Security path parity:** verify the backup path still traverses required firewalls/IPS/segmentation or equivalent controls.
- **BFD/hello/hold-down tuning:** overly aggressive timers can cause flapping and update storms; test under realistic loss/jitter.

Never tweak BFD/OSPF/BGP timers arbitrarily in production just because one failover seemed slow. Respect hardware compatibility and control-plane stability.

### 9.2. Switching/Access and Wi-Fi

Test scenarios:

- Drop one uplink in LACP/MLAG/stack; confirm VLAN allowlists and port ACLs hold.
- Fail one redundant switch; verify gateway/ARP/ND, STP/loop guard, and DHCP stability.
- Switch/AP loses controller connectivity; verify guest isolation and management VLAN stay intact.
- RADIUS unreachable: does 802.1X fall back to an approved restricted policy or reject unauthenticated devices?
- Wi-Fi controller failover: verify SSIDs, VLAN mappings, WPA-Enterprise, roaming, and logging stay accurate.

**Critical negative test:** unauthenticated machines must not enter corporate VLANs, and guest SSIDs must not reach management networks even during controller or AAA outages.

### 9.3. Dual-ISP WAN

Across dual ISPs, check public IP changes, NAT, inbound DNS/routing, return paths, latency, and egress policies. Backup links may keep outbound HTTPS working while breaking site-to-site VPNs, partner IP allowlists, or inbound webhooks. Test **every IP- or routing-dependent service**, not just basic web browsing.

## 10. Testing VPN, AAA, and DNS Under Supporting-Service Failures

### 10.1. VPN Gateway or IdP Failure

Split tests into independent groups:

| Group | Test | Security Expectation |
|---|---|---|
| Existing VPN sessions | Stay connected or reconnect on gateway switch | Allowed subnets do not expand; encryption/cipher policy holds |
| Valid new VPN logins | Log in via backup gateway/IdP | Authentication and MFA enforced properly |
| Incomplete MFA login | Simulate IdP/MFA timeout | No session issued bypassing required factors |
| Session/account revocation | Test policy-based revocation | Backup state does not retain excess access |
| Routing/split tunnel | Compare allowed networks before and after failover | No unintended default route or internal route leaks |

If architecture allows authenticated sessions to survive for a grace window during IdP outages, formally approve and document **session limits**, re-auth triggers, revocation handling, and logging. Never equate preserving existing sessions with permitting unauthenticated new logins.

### 10.2. AAA/NAC/802.1X

When primary RADIUS stops answering, test **secondary RADIUS**, timeouts, already-authenticated ports, newly connected ports, and restricted fallback VLANs if configured.

Test suite must cover valid endpoints, invalid endpoints, non-802.1X devices using approved alternatives, and guest devices. Assigning a fallback VLAN without restrictive ACLs can be a **security flaw** even if connectivity stays up.

### 10.3. DNS Resolvers and DNS Filtering

Checking that `dig` replies is not enough. Verify:

- Internal split-horizon domains still return the right zone records.
- Clients query approved backup resolvers rather than leaking internal queries to public DNS.
- DNSSEC validation and DNS filtering policies stay enforced (where applicable).
- Negative caching, TTLs, stale answers, or DNS load balancing effects on recovery time.
- Apps holding persistent connections may not re-query DNS promptly.
- Both UDP/TCP 53 and organization-managed encrypted DNS behave per design.

## 11. Testing Inline IPS/IDS, WAF, Load Balancers, and Cloud

### 11.1. Inline IPS or WAF

For inline IPS, confirm unhealthy engine behavior: **fail-closed, hardware bypass, redundant node, or degraded inspection**. If bypass is intentional, verify independent bypass alerts fire and surrounding firewalls still block prohibited paths.

For WAFs/reverse proxies, verify not just HTTP 200s, but routing, TLS certificates, auth/sessions, rate limits, and active rule sets. A proxy failing over to a wrong-tenant backend or dropping auth checks is a severe security bug.

For **passive IDS**, sensor failure usually leaves data planes running yet blinds monitoring—detect and report telemetry gaps before claiming continued visibility.

### 11.2. Load Balancers and Applications

Common checks:

- An unhealthy backend is drained from the pool and traffic shifts to healthy peers.
- New instances enter rotation only after application health checks pass—avoid “TCP port open” checks alone.
- Session affinity/sticky sessions behave cleanly for stateful apps.
- Replacement backends share least-privilege network rules, TLS, secrets, logging, and IAM roles.
- Caching and retries do not mask transaction failures or duplicate writes on client retries.

### 11.3. Cloud/VPC, Kubernetes, and Multi-Region

In cloud setups, test:

- Instance/AZ failure: auto-healing and LB replacement preserve capacity, policies, and secrets on new nodes.
- Route table or NVA failover: traffic continues traversing required enforcement points.
- Backup VPN/Direct Connect/ExpressRoute or peering: check BGP/route ads, NAT, and egress protections.
- Kubernetes node loss: pods reschedule, Services/Ingresses route right, and the CNI enforces NetworkPolicies on new pods.
- Identity/control-plane outage: existing and new workloads fail safe without defaulting open when controllers are unreachable.
- Cross-region DR: check identity, data, encryption keys, certificates, DNS/traffic managers, and RPO for replicated data.

**Kubernetes NetworkPolicy does not work automatically on every CNI.** Verify real runtime enforcement, including newly scheduled pods post-fault.

## 12. Evidence Collection and Timeline Analysis

### 12.1. Data Sources to Correlate

| Source | Evidence | Limitations |
|---|---|---|
| HA manager / firewall | Role-change timestamps, policy sync, session tables, rule hits | Role switch does not guarantee app function |
| Router/switch/BGP | Neighbor events, route withdrawals/installs, interface counters | Clean RIB/FIB does not prove end-to-end transactions |
| Flow/PCAP | Packet loss/retransmits, flow direction, session state | Usually blind to encrypted TLS/SSH content and auth decisions |
| Client synthetic monitor | Success/failure, latency, DNS/TLS/HTTP timing | Depends on vantage point and probe cadence |
| DNS/IdP/VPN/NAC | Resolver replies, auth decisions, reconnects, VLAN assignments | Missing logs may mean the backend itself crashed |
| Cloud audit/IaC | Route, SG, policy, node/pod, LB target changes | Eventual consistency; separate event time vs. ingest time |
| SIEM/metrics | Fired alerts, receipt timestamps, data gaps | Alert receipt time is not fault onset time |
| App/database | Successful/failed transactions, data/session state | Needs network correlation to isolate root causes |

**Preserve raw provenance**: UTC timestamps and timezones, config versions, hashes or storage refs, sensor/agent names, request IDs, operators, `t0`, clock offsets, and fault injection details.

### 12.2. Sample Timeline

~~~text
09:59:55.000  BASELINE  P1 OK; N1 DENY; N2 DENY; FW-A active
10:00:00.000  TEST      Inject failure of FW-A in approved staging
10:00:07.000  DETECT    Health checker marks FW-A unhealthy
10:00:11.000  ROLE      FW-B active; policy version verified
10:00:16.000  RECOVER   Application probes meet stability condition
10:00:19.000  VERIFY    N1/N2 still DENY; no unexpected bypass observed
10:01:00.000  RESTORE   FW-A healthy, policy sync reestablished
10:02:00.000  FAILBACK  Controlled return per runbook
10:02:20.000  VERIFY    P1 OK; N1/N2 DENY; monitoring/HA stable
~~~

This is illustrative. Note that running N1/N2 once after recovery **does not prove** prohibited paths stayed closed during the preceding 16 seconds; probe/log continuously across the entire transition.

### 12.3. Bounded Verdict Assignment

- **PASS:** availability targets, security invariants, rollback/failback, and evidence all meet defined scope criteria.
- **FAIL:** any mandatory invariant breaks, or recovery metrics exceed agreed limits.
- **INCONCLUSIVE:** insufficient verification data, broken measurement tools, failure mode unsimulated, or preconditions unmet.
- **BLOCKED / NOT RUN:** missing change approval, unhealthy standby, no OOB access, or unconfirmed test window.

Never auto-score **PASS** because no errors appeared in logs. If logs dropped out during failover, the security verdict may have to be *INCONCLUSIVE* even if the app recovered fast.

## 13. Complete Test Example: HA Firewall Protecting Web and Database

### Context

Enterprise setup:

- **Internet → Web:** HTTPS/443 for users.
- **Web → Application:** backend HTTPS/8443.
- **Application → Database:** PostgreSQL TCP/5432 from application tier only.
- **User VLAN and Guest VLAN:** barred from admin ports and database.
- **Firewall A/B:** HA with state/policy sync; management via bastion/OOB.

Staging test goal: switch from A to B while maintaining P1/P2/N1/N2 and observing health checks, routing, and logging. Example target: **hypothetical RTO ≤ 30 seconds**, zero permitted prohibited flows, full reversibility.

### Execution Steps

**Preparation:** confirm B is healthy, policies synced, capacity sufficient, OOB ready. Start strict HTTPS probes verifying certs and app replies; run non-destructive test DB queries from the app tier. Run bounded prohibited-flow probes from user/guest vantages and capture firewall logs.

**Fault injection:** trigger controlled HA failover in staging via vendor-supported command, marking `t0`. Track HA roles, policy versions, ARP/ND/routes, and every probe result.

**Measurement:** record fault detection, B takeover, failed requests, stabilization time, session survival, and SIEM log latency. Inspect N1/N2 across the entire window.

**Recovery:** return A to healthy, confirm policy sync, execute controlled failback, repeat P1/P2/N1/N2, and confirm zero flapping.

### Simulated Report

| Criterion | Illustrative Result | Notes |
|---|---|---|
| RTO ≤ 30s | 16s | Timing PASS |
| Positive P1/P2 | Recovered stably after 16s | PASS within scope |
| Negative N1/N2 across failover | Blocked with enforcement logs | PASS within scope |
| HA policy parity | Identical version before/after | PASS |
| Session continuity | 2/10 sessions reconnected | Matches approved session criteria |
| Failover alert | SIEM received after 4s | PASS if within alerting SLO |
| Failback | Stable, zero flapping | PASS |

If the app recovered in 16 seconds yet N1 succeeded once during switchover, **the test fails on security**. Fix policy/routing before certifying HA readiness.

## 14. Mistakes That Skew Test Results

| Mistake | Consequence | Fix |
|---|---|---|
| Clicking only “switchover” | Misses power loss, blackholes, split-brain, unidirectional links | Classify failure modes and test each condition |
| Checking only ping/VIP | Unknown if app, TLS, DNS, VPN, DB recovered | Run end-to-end transactions and session checks |
| Testing only permitted traffic | Misses backup routes bypassing firewalls or NAC | Run negative tests continuously before/during/after faults |
| Standby out of policy sync | Standby may open banned rules on takeover | Check parity and block unsafe takeovers per design |
| Unsynced clocks | Corrupted timelines and RTO math | Use shared time reference; log clock offsets |
| Probes too sparse | Misses brief outages or transient bypasses | Pace probes to RTO; add high-res device logs |
| Testing only at idle load | Misses standby capacity saturation at peak | Test representative load and watch saturation |
| Fault simulation unlike real failure | Conclusions exceed what was tested | Document exact injection method and limits |
| Skipping failback | Misses preemption bugs, route oscillation, session resets | Test return direction and stabilization time |
| Treating missing alerts as no fault | Telemetry blind during failover | Test monitoring pipelines independently |
| Testing IPv4 only | Misses IPv6 paths or mismatched ACLs | Test both address families per scope |
| Redundant paths sharing one SPOF | Full system fails on shared dependency | Audit failure domains: power, switch, DNS, IdP, region |
| Not saving pre-change baselines | Cannot compare baseline or trace root cause | Archive configs, probes, logs, test versions |
| Omitting stop conditions | Test faults cascade into wider outages | Assign owners, stop authority, and rollback beforehand |

## 15. Field-Ready Testing Checklist

### Before Testing

- [ ] Scope, owner, maintenance window, approvals, and Network/SRE/SOC coordination confirmed.
- [ ] Topology and failure domains mapped; standby capacity verified.
- [ ] RTO/RPO/SLO, stabilization criteria, and PASS/FAIL rules defined.
- [ ] Allowed/prohibited flow matrix covers management paths, VPN, DNS, AAA, and IPv6 if active.
- [ ] HA policy parity, state sync, NTP, and console/OOB verified.
- [ ] Rollback, stop conditions, baseline, and log/PCAP/metrics storage prepared.

### During Testing

- [ ] Injection timestamp `t0` and actual fault conditions recorded.
- [ ] Positive/negative tests run continuously across state transitions.
- [ ] Detection, HA role, routes, sessions, DNS, auth, and apps monitored.
- [ ] Checked for split-brain, asymmetric routing, capacity bottlenecks, and policy drift.
- [ ] Aborted/rolled back immediately if stop conditions triggered.

### After Testing

- [ ] Service recovery and real stabilization time verified.
- [ ] Access control, segmentation, encryption, IPS/WAF, and logging confirmed compliant.
- [ ] Failback tested with no flapping or lost configuration.
- [ ] Results, measurement confidence, blind spots, and remediation items reported.
- [ ] Retesting scheduled post-fix or after major architectural changes.

## 16. Self-Check Questions and Practice Exercises

1. Why can an HA firewall pair achieve a very short failover time yet still fail security verification? Give two ways to detect it.
2. Distinguish fault detection time, role switchover time, and application recovery time. If probes run every 10 seconds, is claiming 1-second RTO precision valid?
3. Name three failure modes that a manual active-node switchover does not exercise.
4. For an MFA-protected VPN, how would you separately test existing sessions and new logins when the IdP becomes unreachable?
5. An 802.1X switch moves unauthenticated devices into a restricted VLAN when RADIUS fails. Which flows must you test to prove the VLAN is truly restricted?
6. When routing shifts from ISP A to ISP B, what issues can hit partner IP allowlists or site-to-site VPNs?
7. If firewall logs drop for 15 seconds during failover, can you mark the invariant “guest cannot reach management” as PASS? What additional evidence is needed?
8. Draft a test plan for primary/secondary DNS with split-horizon and DNS filtering. State expected outcomes for both valid queries and blocked queries.
9. List the minimum data required to reproduce a failed test: initial conditions, configs, fault timestamps, injection method, telemetry, and rollback.
10. Design a test suite covering one active-node outage, one data-path blackhole, one AAA outage, and one failback. For each, list **positive check, negative check, target timing, stop condition, and evidence to preserve**.

**Key takeaway:** failover and resilience testing must prove simultaneously that **services return within acceptable bounds** and **security boundaries never break during faults**. Trustworthy results require clear failure modes, multi-layer measurements, continuous transition evidence, failback verification, and predefined rollback triggers.
