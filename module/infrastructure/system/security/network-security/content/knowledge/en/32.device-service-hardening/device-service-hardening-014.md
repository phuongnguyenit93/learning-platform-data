# Fail-Safe Configuration When Devices Fail

## 1. Objective of Fail-Safe in Network Device and Service Hardening

A network device can suffer hardware faults, power loss, CPU overload, hung processes, memory exhaustion, lost connectivity to authentication servers, link failures, or bad configurations. If a system is engineered only for when every component is healthy, a single element failing can disrupt services, drop security controls, or inadvertently open unauthorized access paths.

**Fail-safe** is a design principle ensuring that when a component fails or cannot determine state, the system transitions into a **predefined state evaluated as safe for the assets being protected**. In network security, a safe state may mean **denying an access flow**, **sustaining security controls through a redundant device**, or **providing strictly controlled minimal functionality**. No single mode fits every device.

This topic belongs to **Network Device and Service Hardening** in the **SECURITY_NETWORK_SECURITY** module. Knowledge of network segmentation, firewalls, VPNs, IDS/IPS, DNS, connection authentication, wireless networks, cloud, intrusion monitoring, and secure network architecture all inform selecting safe failure states.

Examples:

- An edge firewall fails: if it **permits all traffic through**, services may continue, yet the defensive boundary vanishes.
- A NAC system loses RADIUS connectivity: if **every device lands in an internal VLAN**, an authentication outage turns into an access-control breach.
- An HA firewall pair maintains full config and state sync: the standby takes over forwarding, **keeps enforcing policies**, and minimizes disruption.
- A VPN gateway loses its IdP: accepting arbitrary logins to preserve availability is unsafe; backup plans must retain **trusted authentication**.
- A DNS resolver fails: traffic can fail over to a secondary resolver enforcing identical policies rather than forwarding sensitive queries to unapproved public DNS.

**Learning objectives:** understand fail-open/fail-closed/fail-secure modes, choose failure states per device type, design HA and backup paths, configure under control, test failovers, and build operations/rollback workflows.

## 2. Distinguishing Fail-Safe, Fail-Secure, Fail-Open, Fail-Closed, and Failover

These terms are related yet not synonymous.

| Term | Meaning | Example | Key Nuance |
|---|---|---|---|
| **Fail-safe** | Upon failure, system enters a safe state aligned with chosen risk goals | When auth verification fails, management ports reject unauthenticated sessions | “Safe” must be defined in context |
| **Fail-secure** | Prioritizes preserving boundaries, privilege policies, and confidentiality/integrity on failure | A failing firewall does not auto-bypass across sensitive segments | May reduce availability |
| **Fail-closed** | Denies access or blocks flows when prerequisites cannot be verified | Refuses new VPN sessions if identity checks cannot run | Often suited to privileged access and sensitive data |
| **Fail-open** | Skips a control step when that step fails, preserving traffic flow | An inline IPS switches to hardware bypass on power loss | Preserves availability while losing inspection/blocking |
| **Failover** | Shifts duties to a backup component or path | Active firewall fails; standby assumes VIP/routes and policies | Preserves security only if the backup enforces equivalent controls |
| **Fail-static / hold last state** | Retains last-known config/state when controller disconnects | Forwarding plane retains last programmed policy | Risks stale or expired policy; requires limits and recovery |
| **Degraded mode** | Continues providing restricted capabilities to contain risk | Permits only rescue/monitoring ports; suspends non-essential services | Requires authorization, time limits, logging, and clear decision owners |

**Fail-open does not always mean fail-safe.** For security boundaries, fail-open can itself be the **unsafe** state. Conversely, in systems where lost communications endanger human life, physical safety may prioritize keeping emergency communications open. Proper handling rests on concrete risk assessment rather than chanting “always fail-closed”.

A system can also **fail-closed on management flows** while **failing over to keep production traffic flowing**. That reflects layered decision design, not contradiction.

### Three Planes to Evaluate Separately

1. **Data plane:** are packets still forwarded, passing through security checks, without dropping NAT sessions or routes?
2. **Control plane:** are routing adjacencies, HA heartbeats, DNS/AAA signaling, policy controllers, certificates, and auth states healthy?
3. **Management plane:** do operators retain protected SSH/HTTPS/console/OOB paths to remediate faults without widening access?

For instance, a firewall may keep forwarding packets while losing contact with its policy controller. Keeping “last known good policy” lets the data plane operate safely for a limited window, yet you must watch for policy drift, expiring keys/certs, and inability to push urgent updates.

## 3. Selecting Safe States by CIA and Risk Level

Three security properties often balanced are **Confidentiality**, **Integrity**, and **Availability**.

- For **security boundaries guarding sensitive data or privileges**, unauthenticated access can cause greater harm than brief downtime. Prefer fail-closed or failover to a policy-enforcing path.
- For **critical operational services**, outages carry severe consequences. Prioritize HA, multi-layer redundancy, minimal degraded modes, and controlled emergency channels.
- For **out-of-band detection sensors**, a sensor outage need not halt traffic; alert on “loss of visibility” and compensate with other telemetry.
- For **operational technology/OT safety systems**, failure behavior depends on system and vendor safety analysis; never blindly apply office-network policies to industrial controls.

### Illustrative Decision Matrix

| Asset or Function | Risk of Unchecked Pass-Through | Risk of Halting Service | Default Direction to Evaluate |
|---|---|---|---|
| DB/production segmentation firewall | Unauthorized access to sensitive assets | Halts transactions/apps | HA enforcing identical policy; fail-closed if boundary disappears |
| Internet firewall for general systems | Exposes internal services broadly | Loses Internet access | HA/multi-path; never auto-revert to “allow any” |
| Inline IPS ahead of high-availability apps | Loses exploit prevention during bypass | Drops apps if inline box hangs | Choose bypass/closed per risk acceptance; add compensating controls |
| Passive IDS / log collector | Telemetry blind spot | Normally no data-plane outage | Continue data plane, alert, and restore monitoring |
| NAC for internal devices | Unknown devices enter trusted VLANs | Valid devices disconnected | Redundant RADIUS; designed restricted/critical VLAN; never grant full access |
| VPN/SSO/IdP | Accepts spoofed identities or unverified sessions | Blocks remote access | Redundant IdP, policy-bound active sessions; fail-closed on unverified new logins |
| DNS resolver/forwarder | Query leakage, bypasses DNS filtering | Apps lose name resolution | Redundant resolver with matching policy; block unapproved fallbacks |
| Network management systems | Anyone can reconfigure devices | Hard to recover during faults | Protected OOB, break-glass, never drop authentication |
| Guest network / guest Wi-Fi | Guests reach internal networks | Guests lose Internet | Keep guest isolation active; deny or severely restrict access |
| Life-safety communication links | Potential uncontrolled access | Lost communications endanger safety | Dedicated safety analysis and approved emergency modes |

The key question is not merely “does the device keep forwarding packets?”, but **“which packets, under which policy, into which zones, for how long, and with what evidence?”**

## 4. Failure Analysis Before Configuring

Fail-safe engineering starts by identifying **failure modes**, not toggling a vendor checkbox.

| Failure Scenario | Symptoms | Impact If Unengineered | Measures to Consider |
|---|---|---|---|
| Total device power loss | Link down, lost heartbeat, lost telemetry | Outage, potentially triggers hardware bypass | Redundant power/UPS, HA, bypass controls |
| Hung data plane or overload | Interfaces up yet packets drop | Traffic blackhole, prolonged outage | End-to-end path health probes, datapath-driven failover |
| Lost control plane/routing | Adjacencies drop, routes withdrawn or stale | Misrouted traffic, blackholes/asymmetry | Routing redundancy, route-hold limits, post-adjacency loss policy |
| Lost HA heartbeat | Nodes cannot see each other | Split-brain, IP/MAC conflicts, or dual-active | Quorum/fencing, multiple independent heartbeats, active election rules |
| Lost state sync | NAT/VPN/session tables uncopied | Failover drops established sessions | Stateful HA/state sync where supported, session-recovery tests |
| Expired cert/key or NTP fault | TLS/AAA/VPN fails, skewed log times | Auth fails or insecure bypass if verification disabled | Time sync, rotation, expiry alerts, safe backup auth |
| Lost DNS/AAA/IdP | Timeouts, auth failures, resolution failures | Outages or privilege bypass | Matching-policy secondaries, cache bounds, fail-closed where needed |
| Bad deployed rule | Management lockout, wrong deny/allow | Ops paralyzed or unintended exposure | Canaries, commit-confirmed/auto-rollback if supported, OOB |
| Controller/Cloud API unavailable | Cannot push new policies | Policy drift, new workloads get ambiguous state | Pre-provisioned policies, bounded last-known-good, alerts, rollback |
| Lost monitoring link | Logs/heartbeats miss SIEM | Blind detection while traffic flows | Coverage alerts, log buffering, independent monitoring |

**A single component fault must never collapse every security boundary.** Identify which devices may *fail-open*, which flows *must fail-closed*, and where **redundancy** prevents a forced choice between security and availability.

### Abbreviated FMEA

A Failure Mode and Effects Analysis table helps structure decisions:

| Component | Failure | Consequence | Impact | Detection | Safe State | Recovery Plan |
|---|---|---|---|---|---|---|
| HA Firewall A | Packet processing hangs | Flows through A drop | High | Cross-dataplane probe | B takes over with policy | Restore A after root cause |
| Inline IPS | Power loss | Link drops or bypasses | Flow-dependent | Link/health + OOB alert | Per approved decision | Place backup IPS inline |
| RADIUS 1 | Timeout | 802.1X stops new grants | Medium/High | AAA health | Try RADIUS 2, then restricted | Repair AAA connectivity |
| DNS resolver 1 | Unresponsive | Client timeouts | Medium/High | Functional DNS query | Resolver 2 with same policy | Restore service 1 |
| VPN IdP | API fault | Blocks new logins | High | Synthetic auth test | Reject unverified logins | Backup IdP, controlled break-glass |

“High/Medium/Low” thresholds must reflect real systems, data sensitivity, downtime costs, and operational obligations.

## 5. HA Architecture That Preserves Security Controls

**High Availability (HA)** reduces the need for fail-open by shifting traffic to a peer **enforcing an equivalent policy**. Still, HA does not guarantee fail-safe: both nodes can share a bad config, share power, rely on the same DNS/AAA, or fail to sync session state.

### Illustrative Architecture

~~~mermaid
flowchart LR
  C["Client / Internet"] --> R["Router or Load Balancer"]
  R --> F1["Firewall A (Active; policy P)"]
  R -.->|Failover| F2["Firewall B (Standby; policy P)"]
  F1 <-->|Heartbeat + policy/state sync| F2
  F1 --> Z["Applications in trusted zone"]
  F2 --> Z
  O["Independent monitoring + OOB"] -.-> F1
  O -.-> F2
~~~

Minimum checks:

1. **Policy parity:** both nodes enforce identical rules, address objects, NAT, ACLs, TLS inspection, certificates, and compatible versions. A “standby” missing rules is not a safe path.
2. **Independent data paths:** power, uplinks, switches, cabling, zones, and AZs where needed; avoid single points taking down both nodes.
3. **Heartbeat and data-plane health:** link-up does not prove forwarding works. Health checks must test real services, not just ping device IPs.
4. **Prevent split-brain:** use product-supported election, quorum/fencing; stop both nodes from advertising the same gateway/default route.
5. **State sync:** NAT, session tables, IPsec/SSL VPN, connection tracking where supported. Without it, accept session resets and test reconnection.
6. **Routing convergence:** ARP/ND, VRRP/HSRP, BGP/OSPF, load balancers, and route propagation per architecture; watch asymmetric routing across stateful firewalls.
7. **Emergency management channel:** OOB/console, controlled independent AAA, config backups, and recovery steps if admin paths break.

### Detecting Faults and Avoiding Flapping

Health checkers often combine **interface**, **route**, **forwarding**, **service request**, **state sync**, and **peer presence** probes. Choose thresholds and intervals carefully so intermittent jitter does not cause rapid role flipping.

Illustrative pseudocode logic (not product configuration):

~~~text
IF data_path_probe_failed_consecutively >= threshold
AND standby_healthy
AND standby_policy_version == approved_policy_version
AND fencing_or_quorum_prevents_dual_active
THEN transition_traffic_to_standby
ELSE maintain_defined_failure_policy_and_alert

AFTER failover:
  verify traffic reaches intended destination
  verify denied paths remain denied
  verify NAT/session behavior
  notify on-call and record incident
~~~

Thresholds, probe counts, hold-down timers, and preemption must be tested under realistic load and failure models. **Automatic preemption** can disrupt traffic a second time when the primary recovers; many operations teams prefer controlled manual failback.

## 6. Fail-Safe for Firewalls, Routers, and Switches

### 6.1. Firewalls and Segmentation

At security boundaries, the core rule is **never drop policy simply because an engine fails**. Defaults should deny unapproved flows, log critical decisions, and use HA where backup paths keep enforcing policy. Distinguish:

- **Stateful policy failover:** standby takes over; security depends on rule/state synchronization.
- **Virtual/cloud firewalls:** route tables shift to another appliance or use cloud-native HA; ensure routes cannot swing directly onto a bypass path.
- **Rule misconfigurations:** can open unintended access even when devices report “healthy”. Behavior checks, diffs, and approvals matter as much as hardware health.
- **Established sessions:** existing connections may drop on failover; never open “allow any” just to salvage sessions.

Policy intent example:

~~~yaml
# PSEUDOCONFIG - policy description, not directly deployable config.
security_boundary: app_to_database
default_action: deny
allowed_flows:
  - source_zone: application
    destination_zone: database
    protocol: tcp
    destination_port: 5432
    principals: approved_application_workloads
failure_policy:
  if_primary_unavailable: use_healthy_standby_with_same_policy
  if_no_valid_policy_enforcer: deny_unapproved_flows
  alert: immediate
~~~

This is a logical requirement. Exact representations via ACLs, security groups, policy APIs, or HA configs vary by vendor; never paste this YAML onto devices.

### 6.2. Routers, Dynamic Routing, and Backup Paths

Backup paths must be engineered **not to bypass mandatory firewalls/IPS**. When one router fails, routing may converge onto a secondary path. Evaluate:

- BGP/OSPF adjacencies, import/export policies, next-hop reachability, route filtering, and actual data-plane forwarding.
- BFD or fast-failure detection where appropriate and supported; overly aggressive timers can induce flapping.
- Route hold/convergence timers: clinging to dead routes too long causes blackholes.
- Graceful restart and stale-route behaviors per architecture; never assume they automatically sustain availability safely.
- Route-leak protections, VRF isolation, and traffic-direction controls remaining intact post-failover.

A secondary path preserving policy through a backup firewall is **sound failover**. A secondary path routing directly from the Internet into internal subnets boosts availability at the cost of breaking the security boundary.

### 6.3. Switches and the Access Layer

In LANs, uplink failures, power loss, STP loops, EtherChannel/LACP faults, chassis-stack issues, or control-plane faults can sever links. Fail-safe hardening includes:

- Redundant uplinks, loop prevention, fault detection, and broadcast-storm controls.
- Limiting permitted trunks/VLANs; never merge guest VLANs into production VLANs upon failover.
- Preserving 802.1X, DHCP snooping, DAI, port security, ACLs, and management VLANs across surviving paths.
- Defining behavior when switches lose controller connectivity: how are installed policies retained, do they expire, and can new grants occur?
- OOB or console management, config backups, and rollback steps.

Some platforms support retaining *last-known-good forwarding* when controllers go unreachable. Clarify which policies stay active and how newly connected devices/identities behave while isolated.

## 7. Fail-Safe for IDS/IPS, WAFs, and Inline Appliances

### 7.1. Passive IDS vs. Inline IPS

**Passive IDS** observes mirrored traffic via TAP/SPAN and raises alerts; sensor failure generally leaves the data path intact while causing **loss of detection**. Fail-safe here means alerting on sensor offline, checking telemetry coverage, buffering logs if possible, and restoring promptly.

**Inline IPS** sits directly in the traffic path. When overloaded, hung, or unpowered, depending on the appliance it may:

- **Fail-closed:** drops traffic when unable to inspect. Useful when uninspected traffic is unacceptable, though it causes downtime.
- **Fail-open/bypass:** packets traverse a bypass link. Preserves connectivity while dropping intrusion inspection/blocking.
- **Failover to another IPS:** backup path continues applying proper inspection; usually safer when engineered and tested well.
- **Degraded inspection:** applies a minimal ruleset or temporarily disables heavy features; must be assessed, approved, and monitored.

**Hardware bypass** may engage during power loss, though actual behavior depends on NICs, cabling mode, config, topology, and vendor. Never assume “fail-open” permits all traffic: upstream firewalls and ACLs may still block flows.

### 7.2. Risks of Bypassing Inspection

Suppose an inline IPS guards a public web app. If the IPS enters bypass, front-end firewalls must still block unpublished services, and WAFs/reverse proxies must continue enforcing auth and rate limiting. If the IPS was the sole control mitigating a severe attack vector, fail-open elevates risk significantly.

Determine in advance:

- Which flows may bypass versus which must fail-closed?
- Which independent controls remain active during bypass?
- Do bypass alerts reach SOC/NOC via a channel independent of the sensor?
- How long may degraded mode run, and who can authorize extensions?
- When the appliance recovers, does resuming inspection drop live sessions?

Reverse-proxy WAFs also need policies for engine faults or failed rule updates. Avoid shifting all requests into indefinite bypass without backup controls.

## 8. Fail-Safe for VPNs, Network Auth, and NAC/802.1X

### 8.1. VPNs and Identity Systems

A VPN may keep its data path while losing the ability to verify new logins if an IdP, RADIUS, LDAP, or MFA provider fails. Separate:

- **New logins:** never grant substandard access when identity/MFA cannot be verified; fail over to vetted backup auth sources or reject logins.
- **Previously authenticated sessions:** policy may retain sessions until expiry and require re-auth appropriately; assess revocation, token TTLs, and risk while backend identity is down.
- **Emergency access:** break-glass accounts authenticated and logged over a controlled independent path; never use unaudited shared accounts or blanket-disable MFA.
- **Backup VPN paths:** secondary devices and links must maintain equivalent tunnel encryption, routing policies, split-tunnel restrictions, and segmentation.

A fail-safe configuration must never degenerate into “MFA down → allow everyone”.

### 8.2. NAC and 802.1X

When switches/APs lose contact with RADIUS:

| Option | Effect | Considerations |
|---|---|---|
| Redundant RADIUS/AAA | Continues valid authentication | Should be primary approach; check timeouts and server ordering |
| **Fail-closed / unauthorized** | Unauthenticated devices cannot join network | Suited to sensitive assets/zones |
| **Restricted/critical VLAN** | Very limited access (e.g., DHCP/DNS and remediation portal) | Use only with explicit ACLs, VLAN scoping, and egress controls |
| MAC Authentication Bypass (MAB) | Uses MAC addresses for non-802.1X gear | MACs are easily spoofed; bounded fallback only, not equivalent to 802.1X |
| Grant full corporate VLAN on AAA fault | Maintains broad access | Normally unacceptable in secure environments; requires formal risk sign-off |

**Critical distinction:** a “critical VLAN” is not automatically safe. If that VLAN can reach critical servers, fallback configs can expose sensitive networks to any unverified device.

### 8.3. Wi-Fi and Guest Networks

When APs/controllers or captive portals lose connectivity, policies may keep SSIDs running in a restricted mode or pause new authentications. Mandatory invariants:

- Guest/client isolation and VLAN separation stay enforced.
- Never silently move guests onto internal SSIDs/VLANs.
- WPA2/WPA3-Enterprise, 802.1X, and certificate checks are never bypassed.
- If using offline forwarding modes, define timeouts, retained policies, and limits on issuing new sessions.

## 9. Fail-Safe for DNS, NTP, Cloud Services, and Data Protection

### DNS

When a resolver stops answering, systems can query a secondary resolver under the same administrative domain and policy. Keep in mind:

- Secondary resolvers must meet internal resolution, logging, DNS security filtering, and DNSSEC validation requirements per policy.
- **Never automatically fall back to public resolvers** if doing so leaks internal queries, bypasses DNS filtering, or returns inconsistent answers.
- Caching/stale answers can aid availability in some setups, but need clear TTLs and serve-stale bounds; stale DNS records carry risks and can misdirect traffic.
- If devices use domain names for policy checks or controller links, assess how DNS outages affect policy enforcement.

### NTP and Certificates

Losing authoritative time sources skews timestamps and breaks Kerberos/TLS/VPNs, complicating forensics and event ordering. Maintain multiple trusted time sources, monitor drift, and never disable certificate verification to “fix” clock errors.

### Cloud and Microsegmentation

In the cloud, failures can strike VMs, route tables, NAT gateways, load balancers, security groups, CNI/network policy controllers, or Identity Providers. Fail-safe design:

- Steer traffic to healthy instances/appliances carrying the same policy version; avoid direct routes bypassing mandatory boundaries.
- Keep “default deny” in security groups or network policies where appropriate; never create wide-open rules to work around API faults.
- With Kubernetes NetworkPolicy, enforcement depends on the CNI; controller disconnects can impact pod creation and policy delivery. Test actual behavior.
- Separate control-plane and data-plane privileges; monitor policy propagation and detect new workloads missing policies.
- Define limits on “last known good”: old policies can grow stale after privilege or threat changes.

## 10. Fail-Safe Design and Deployment Cycle

~~~mermaid
flowchart TD
  A["Catalog assets, data flows, and dependencies"] --> B["Identify failure modes and security/availability goals"]
  B --> C{"Backup path with matching policy exists?"}
  C -->|"Yes"| D["Design HA/failover + state sync + fencing"]
  C -->|"No"| E["Select fail-closed or approved degraded/bypass mode"]
  D --> F["Define health checks and state transition criteria"]
  E --> F
  F --> G["Set up logging, OOB, alerts, rollback"]
  G --> H["Run controlled fault tests and compare actual vs. expected"]
  H --> I{"Preserves security boundaries and SLOs?"}
  I -->|"No"| J["Rollback, revise policy or architecture"]
  J --> B
  I -->|"Yes"| K["Phased rollout, monitor, schedule periodic drills"]
~~~

Execution workflow:

1. **Define protected assets:** which services must stay up, which data is sensitive, which zones must stay isolated, and who holds admin rights.
2. **Document availability and security requirements:** RTO, RPO if state recovery is needed, SLAs/SLOs, latency, acceptable session loss, and bypass risks.
3. **Enumerate failure modes:** power loss, hung processes, unidirectional link faults, flapping links, unresponsive HA peers, lost state sync, IAM/DNS faults, bad policies, resource exhaustion.
4. **Make explicit per-fault decisions:** failover, fail-closed, restricted mode, or conditional fail-open with compensating controls; record rationale and risk owners.
5. **Design detection triggers:** external health probes, policy and data-plane checks, and verification that standby can shoulder load.
6. **Prepare execution and recovery:** save configs, flow diagrams, OOB accounts/paths, change timing, failback plans, and before/after measurements.
7. **Test every scenario:** rehearse in lab/staging or canary; run production tests strictly under approved change windows.
8. **Observe and refine:** measure detection/failover times, dropped sessions, unauthorized traffic, log completeness, health metrics, alert delivery, and business impact.

### Failure Policy Decision Template

~~~yaml
# Design documentation example, NOT directly runnable config.
asset: "firewall-ha-prod"
owner: "network-security-team"
protected_zones:
  - "internet_to_app"
  - "app_to_database"
requirements:
  rto_seconds: 60           # internal example target, not a hardware SLA
  policy_on_unknown_traffic: "deny"
failure_modes:
  - trigger: "active_dataplane_unhealthy"
    preferred_action: "failover_to_policy_equivalent_standby"
    fallback_if_no_standby: "block_unapproved_flows"
    alert_severity: "critical"
  - trigger: "policy_sync_failed"
    preferred_action: "prevent_unsafe_takeover_and_alert"
    recovery: "restore_policy_parity_then_retest"
safety_invariants:
  - "user_vlan_cannot_reach_database_admin"
  - "guest_network_cannot_reach_internal_management"
  - "remote_access_requires_approved_authentication"
approval:
  business_owner: "defined_in_change_record"
  security_owner: "defined_in_change_record"
~~~

`rto_seconds` is an illustrative target showing how to specify requirements. In practice, validate it through drills accounting for detection, rerouting, routing convergence, and application reconnection.

## 11. Testing Fail-Safe: Verifying Both Security and Availability

A good test asks not only “did the service come back up?” but also **“during and after the fault, did prohibited flows stay blocked?”**

### Test Catalog

| Test | Controlled Simulation | Security Expectation | Operational Expectation |
|---|---|---|---|
| Active node power loss | Simulate node shutdown in lab/canary per procedure | Standby holds policy without opening banned boundaries | Measure downtime, session loss, and failover |
| Hung forwarding with link up | Inject simulated fault or datapath health check | No lingering blackhole or arbitrary bypass | Detector triggers and recovers within target |
| Lost HA heartbeat | Drop heartbeat link under control | No dual-active; fencing/quorum works | No continuous flapping |
| Lost state sync | Break sync in lab | Never widen rules to preserve sessions | Document session loss/reconnect behavior |
| Lost RADIUS/IdP | Temporarily isolate auth backend in test | Unauthenticated clients gain no policy-bypass access | Backup or restricted VLAN works as designed |
| Lost DNS resolver | Stop primary resolver in lab | No unapproved external resolver queries | Secondary serves right records/policies |
| IPS enters bypass | Trigger supported bypass in lab | Downstream firewalls still block banned flows; bypass alert fires | Target services remain available |
| Lost cloud policy controller | Simulate control-plane outage | New workloads receive no unchecked permissions | Existing workloads hold defined behavior |
| Bad admin config | Apply test edit with commit-confirmed/rollback | Never disables auth or opens management ports | OOB/console restores access cleanly |
| Recovery and failback | Return node/service to healthy state | Policy unchanged and fully audited | No oscillation loop |

**Never induce real faults outside test systems without formal approval and rollback plans.** Pulling power, breaking heartbeats, deleting routes, or dropping AAA can impact wide user populations.

### Observational Metrics

- **Detection time:** from fault onset to system recognition.
- **Failover time:** from detection to forwarding over the backup path per design.
- **End-to-end recovery time:** until users/apps resume functioning; often longer than rerouting due to reconnects.
- **Session loss:** dropped sessions, auth errors, timeouts, failed transactions.
- **Security regression:** count of prohibited flows turning permitted; must be **0** for defined security invariants.
- **Visibility gap:** duration without logs/telemetry and traceability of decisions.
- **Failback stability:** whether flapping, asymmetric routing, or unintended reroutes occur.

### Security Invariants

Before testing, document conditions that **must always hold true**, even during state transitions:

~~~text
Invariant 1: Guest VLAN cannot reach management VLAN.
Invariant 2: User VLAN cannot directly reach database admin ports.
Invariant 3: No new VPN sessions issued without full auth policy verification.
Invariant 4: All flows over backup paths still traverse mandatory firewall policies.
Invariant 5: If IPS bypass is approved, alerts travel via independent monitoring.
Invariant 6: OOB/break-glass remains usable and audited.
~~~

Verify these invariants **before, during, and after** failover. A system can meet RTO yet fail security if policies are bypassed for 20 seconds.

## 12. Real-World Scenarios and Remediation

### Scenario A — HA Firewall Standby Lacks Policy Updates

**Context:** firewall A is active, B is standby. Both report healthy heartbeats, yet the latest rule updates exist only on A. When A fails, B takes over and permits traffic from the user VLAN into the management zone.

**Issue:** HA delivers availability without policy parity.

**Remediation:**

1. Verify sync status and policy versions before permitting standby to assume active role.
2. Enable alerts and block unsafe takeovers where supported; otherwise enforce the approved failure state.
3. Include prohibited-flow checks in failover acceptance criteria.
4. Eliminate the root cause of drift and re-test.

### Scenario B — Inline IPS Fails and Triggers Hardware Bypass

**Context:** an inline IPS protecting public web apps uses fail-open. On power loss, bypass relays close to keep traffic flowing. Monitoring checks only link status, missing that inspection ceased.

**Issue:** services stay up while intrusion prevention silently drops.

**Remediation:** monitor IPS power/health independently, send bypass alerts to SOC, keep WAF/firewall/rate-limit defenses active at other tiers, cap degraded-mode duration, and consider redundant IPS or fail-closed for sensitive flows.

### Scenario C — RADIUS Unreachable, Switch Drops Devices into Default VLAN

**Context:** primary RADIUS fails; the switch lacks backup AAA and places unauthenticated endpoints onto the production VLAN to “avoid disruption”.

**Issue:** an authentication fault becomes unauthorized network access.

**Remediation:** deploy redundant RADIUS, test timeout logic, fail-closed on sensitive ports, use an approved restricted VLAN with ACLs permitting only DHCP/DNS/remediation, and verify unknown hosts cannot reach sensitive servers.

### Scenario D — DNS Falls Back to External Resolver

**Context:** clients cannot reach internal DNS and switch to public DNS. Internal service queries leak to the Internet and corporate DNS filtering vanishes.

**Issue:** partial availability gain at the cost of metadata leakage and bypassed controls.

**Remediation:** deploy policy-equivalent secondary resolvers, lock down client/egress DNS configs, keep internal zones and DNS security internal, and verify that losing primary never routes queries outside approved resolvers.

### Scenario E — Lost Heartbeat Triggers Split-Brain

**Context:** a two-node firewall cluster retains data-plane links yet loses heartbeats; both claim active status and advertise the gateway IP.

**Issue:** ARP/ND and route oscillation, dropped sessions, and split policy/state.

**Remediation:** implement quorum/fencing, run heartbeats over diverse independent paths, define active eligibility without quorum, avoid premature preemption, and log role transitions.

### Scenario F — Cloud Route Failover Bypasses Security Appliance

**Context:** a virtual network appliance fails. Automation rewrites the route directly to the Internet gateway instead of a policy-equivalent backup appliance.

**Issue:** connectivity “recovers” by skipping mandatory security inspection.

**Remediation:** constrain automation to select only healthy, policy-equivalent appliances; add guardrails checking route tables, network policies, security groups, and prohibited flows before confirming success; monitor all route edits.

## 13. Operations, Logging, and Recovery Organization

### Decision Authority

- **Network/SRE:** designs HA, routing, interface states, health probes, alerts, and measures RTO.
- **Security/SOC:** approves trust boundaries, fail-closed/fail-open criteria, compensating controls, and invariants to test.
- **System/business owners:** define downtime impact, minimum acceptable services, and residual risk acceptance.
- **Incident commander or authorized on-call:** coordinates real failures, authorizes emergency changes, documents rationale and policy-restoration timing.

Retain config versions, owners, flow diagrams, pre-change states, test outputs, automation actions, and failback results. An event record should contain at least:

~~~yaml
event_id: "FS-EXAMPLE-014"
observed_at: "2026-11-28T14:20:00+07:00"
asset: "fw-cluster-example"
failure_mode: "primary_dataplane_unhealthy"
previous_state: "node_A_active"
new_state: "node_B_active"
decision_reason: "Standby healthy, policy parity verified, fencing in effect"
security_policy_version: "approved-policy-rev-42"
observed_effects:
  - "Approved application traffic recovered"
  - "User-to-management forbidden path remained denied"
session_disruption: "Some sessions reconnected"
evidence_refs:
  - "ha-event-log-ref"
  - "flow-test-ref"
owner: "oncall-network-security"
next_review: "after incident stabilization"
~~~

Field names and values are illustrative. Production logs must be protected against tampering, stored with accurate timezones and NTP sync, and free of tokens/secrets in tickets.

### Runbook Upon Entering Failure State

1. **Detect:** device, data-plane, authentication, and policy-state alerts.
2. **Assess impact:** which flows halted, which unexpected accesses opened, which customers/systems are impacted.
3. **Verify safe state:** backup paths enforce right policies, boundaries hold, no split-brain or uncontrolled bypass exists.
4. **Mitigate within authority:** shift paths, narrow scopes, enable compensating controls, isolate sensitive zones if needed.
5. **Primary recovery:** repair fault, resync policy/state, check health, and time failback safely.
6. **Post-incident verification:** rerun allowed/prohibited flow tests, measure RTO, audit changes, and update FMEA lessons.

## 14. Common Mistakes When Configuring Fail-Safe

| Mistake | Consequence | Fix |
|---|---|---|
| Equating fail-safe with fail-open | Loses controls during outages | Define safe states per flow/asset |
| Always failing closed without impact review | Needless disruption of critical services | Design policy-equivalent redundancy and approved degraded modes |
| HA without policy parity | Standby leaks assets or blocks validly | Compare policies/state/versions and test security during failover |
| Monitoring only link status or ping | Hung forwarding plane still looks “up” | Use service/datapath health probes with sound thresholds |
| Missing quorum/fencing | Split-brain, route/IP oscillation | Enforce active ownership controls and test heartbeat loss |
| RADIUS failure → full corporate VLAN | Unverified devices enter trusted nets | Redundant AAA or genuinely restricted VLAN |
| Silent IPS bypass without alerts | Prolonged loss of intrusion blocking | Independent monitoring, compensating controls, capped degraded window |
| Backup route bypasses firewall | Traffic flows without segmentation | Route guardrails and invariant checks on backup paths |
| Forgetting NAT/VPN/session state | Unexpected mass session drops on failover | Stateful sync or reconnect plans; measure real recovery |
| Measuring only uptime during failover drills | Misses windows where banned flows opened | Test both allow and deny before, during, and after faults |
| No OOB/rollback | Cannot fix configs when management drops | Console/OOB paths, backups, and controlled rollbacks |
| Overly sensitive preemption | Repeated failover/failback loops | Hysteresis, hold-down timers, stable recovery workflow |

## 15. Fail-Safe Design Review Checklist

- [ ] Identified critical services, network zones, sensitive data, and owners?
- [ ] Documented failure modes: power loss, link failure, hung dataplane, AAA/DNS/IdP loss, policy error, and split-brain?
- [ ] Balanced security and availability requirements with appropriate RTO/RPO/SLOs?
- [ ] Decided and approved failover/fail-closed/restricted/fail-open mode for each fault?
- [ ] Verified every backup path carries equivalent policy, segmentation, NAT, and admin controls?
- [ ] Implemented dataplane health checks and anti-flapping/split-brain guards?
- [ ] Configured alerts and compensating protections if IPS/WAF enters bypass?
- [ ] Verified RADIUS/DNS/VPN/IdP backup plans **preserve security policy**?
- [ ] Established logging, independent monitoring, OOB, and rollback to restore admin access?
- [ ] Tested both **allowed** and **prohibited** flows across state transitions?
- [ ] Verified app recovery, session reconnection behavior, and real error rates?
- [ ] Scheduled drills and review triggers when configs or threat models change?

## 16. Self-Check Questions and Exercises

1. Distinguish fail-safe, fail-open, and failover using an HA firewall protecting a database zone.
2. Why might an inline IPS with hardware bypass still fail security requirements during a power outage?
3. When NAC loses RADIUS, how do fail-closed, restricted VLAN, and full-access VLAN compare? What factors shift the choice?
4. A standby firewall has stale policies yet healthy heartbeats and links. Should it automatically become active? Why or why not?
5. Why can ICMP ping-based health checks miss a hung data plane that stops forwarding packets?
6. Explain split-brain in an HA pair and the role of quorum/fencing when heartbeats fail.
7. An internal DNS resolver fails, causing workstations to switch to public DNS. What security issues arise and what is a proper failover design?
8. Why does keeping RTO under 60 seconds not prove fail-safe compliance? Name three security invariants to test.
9. Draw a failover diagram for a company's firewall, VPN, and DNS; describe each failure impact and how to avoid shared failure domains.
10. Write an FMEA table for an 802.1X access switch covering power loss, uplink loss, AAA outage, and controller fault. Specify expected fallback, test, and rollback for each mode.

**Key takeaway:** Fail-safe configurations must be judged by **post-failure state**, not merely whether a device reboots. Sound architectures clearly specify which flows persist, which privileges must be denied, whether backup paths enforce equivalent protections, and how to prove all of it through controlled testing.
