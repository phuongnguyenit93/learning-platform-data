# Fail-open and fail-closed in firewalls

## Learning objectives

After this lesson, you will be able to:

1. Accurately explain **fail-open** and **fail-closed** for a network traffic control point when the controlling component fails or cannot reach a decision.
2. Distinguish **failure-state behavior** from **policy default allow/default deny**, **HA failover**, and a system **stopping logging**.
3. Identify components that can fail: power, datapath, inline appliance, policy engine, DNS/identity dependencies, session tables, HA sync, and telemetry systems.
4. Select failure behaviors suited to **each network path's trust level**, availability targets, operational safety, and policy integrity.
5. Design HA, controlled bypasses, policy caching, monitoring, and recovery so failures do not inadvertently open unauthorized access paths.
6. Build a **failure testing matrix** in a lab, observe live valid and invalid traffic, and collect evidence before claiming a firewall failed open or closed.

## 1. What do fail-open and fail-closed mean?

A firewall is a **policy enforcement point**: for traffic crossing a network boundary, it evaluates conditions and permits or blocks flows per rules, session state, and configured security features. But what happens if that enforcement point itself fails?

- **Fail-open** (*fail-allow, fail-to-bypass* depending on context): when a control component stops functioning properly, **traffic on the affected path continues passing or shifts onto a bypass path**, potentially bypassing part or all of the security policy/inspection that component provided. The usual goal is preserving connectivity or availability.
- **Fail-closed** (*fail-block, fail-secure* in some designs): when policy can no longer be enforced reliably, **traffic depending on that control point is blocked**, usually to avoid granting access without security evaluation.

**Both terms describe outcomes for a specific failure at a specific checkpoint.** An architecture might fail closed on Internet → device management paths while maintaining certain internal operational routes via fallback policies. Always specify:

> **Which component failed? Which flows are affected? Which fault condition was detected? For how long? Which protections remain active?**

Example with an inline firewall between a guest network and internal services:

```text
Normal operation:
Guest LAN ----> [ Firewall: policy allow/deny ] ----> Internal services
                  |                           |
                  |-- valid traffic --------->|  per rules
                  |-- unauthorized traffic -X |

If firewall fails with FAIL-OPEN design:
Guest LAN ----> [ Hardware/software bypass ] ------> Internal services
                      Inspection at this point may be skipped

If firewall fails with FAIL-CLOSED design:
Guest LAN ----> [ Blocked path / link down ] --X--> Internal services
                      Prevents access, yet disrupts affected path
```

This example is intentionally simplified. In real appliances, bypass behavior depends on hardware, cabling, and operating modes. A two-port Ethernet firewall **does not by default** bridge its ports together on power loss.

### 1.1. Three concepts frequently confused

| Concept | Question answered | Example |
|---|---|---|
| **Default deny** | When no rule matches during normal firewall operation, what happens? | No allow rule → drop |
| **Fail-closed** | When the enforcement point fails, does it block traffic within its scope? | Policy engine cannot permit → block new sessions |
| **HA failover** | When the primary node fails, does another node take over and **keep enforcing policy**? | Firewall A fails; Firewall B continues processing with equivalent rules |

**Default deny does not prove fail-closed.** A default-deny appliance wired with a **power-loss bypass link** can still fail open for traffic traversing that link.

**Successful HA failover does not mean fail-open.** If the backup firewall keeps inspecting and enforcing policy properly, the system is still **enforcing**—only the active node changed. Conversely, a failed failover that blocks traffic is a **fail-closed outcome** for that path, not the desired behavior of healthy HA.

## 2. Why is this choice an architectural security decision?

In `SECURITY_NETWORK_SECURITY`, firewalls sit among network segmentation, remote VPN/ZTNA access, management paths, IDS/IPS, DNS security, wireless networks, and cloud infrastructure. On firewall failure, network behavior directly impacts two properties:

- **Confidentiality / Integrity:** preventing unauthorized traffic from reaching data, management planes, or modifying resources.
- **Availability:** preserving essential communication so systems, production, or life-safety operations keep running.

Choosing fail-open keeps traffic flowing yet opens an **uninspected or unenforced window**. Choosing fail-closed protects boundaries better yet causes an **outage**—which in safety-critical or specialized operational environments can carry severe consequences.

There is no blanket law to "always fail closed everywhere" or "always fail open to avoid outages." Assess **per-flow risk**, compensating controls, fault detection, recovery mechanics, and verification methods.

### 2.1. Illustrative scenarios

| Zone / path | If fail-open | If fail-closed | Typically sound approach |
|---|---|---|---|
| Internet → firewall management UI | May expose admin plane | Direct admin access lost on that path | Fail-closed design with OOB/bastion recovery |
| Guest Wi-Fi → internal network | Guests can reach restricted zones | Guests lose internal reachability | Fail-closed at internal boundary |
| App workload → sensitive DB | May bypass segmentation | App fails when DB unreachable | Prioritize data protection; use HA for availability |
| Inline IPS on an industrial link | Loses IPS inspection while link stays up | Production line halts / ops disruption | Decide via safety analysis and compensating controls |
| Corporate office Internet egress | Loses outbound inspection | Staff lose Internet access | Depends on data/risk; use HA and controlled backup paths |
| Log shipping to SIEM | Service continues with telemetry blind spot | Blocking apps over log lag risks outage | Buffer/queue locally, alert, set risk-based thresholds |

This table offers **analytical guidance**, not default settings for every business. Industrial or critical services need dedicated operational safety analysis; never insert casual bypasses in front of sensitive assets.

## 3. "Firewall failed" has many meanings

Fail-open and fail-closed make sense only once the **failure mode** is specified.

| Failure mode | What actually happens | Questions to verify |
|---|---|---|
| **Total power loss** | Firewall and NICs may stop forwarding packets | Does hardware include a **bypass relay**? Which ports bridge? |
| **Data plane / forwarding crash** | Packet forwarding stops or stalls | Are packets dropped, kept on old flows, or bypassed? |
| **Control / management plane fault** | Cannot log in or push new policies | Does data plane keep enforcing the **last active rules**? |
| **Policy decision engine / PDP unreachable** | Cannot fetch verdicts for new sessions | Does PEP deny, allow, cache, or time out? Does cache expire? |
| **HA primary fault** | Standby node may take over | Are rules, routes, NAT, and session state synced? Any split-brain? |
| **NIC / link / switch fault** | Physical path drops or degrades | Does another route exist around the firewall? |
| **CPU / session table overload** | Device drops/times out or sheds features | How are existing vs. new sessions handled? Any overload guard? |
| **DNS / IdP / AAA outage** | FQDN/user rules lack current context | Decide from cache, wrong user, or deny? |
| **Collector / logging failure** | Traffic may pass while visibility drops | Does logging failure block traffic? Are local buffers and alerts present? |
| **Bad deployment config** | Active policy differs from intent without hardware fault | Are versioning, rollback, approvals, and canaries used? |

Failures can be **partial**. For example, a firewall's Web UI freezes while its data plane keeps filtering traffic. Calling that "firewall failed open" without checking live traffic is inaccurate.

### 3.1. Failure states and transitions

```mermaid
stateDiagram-v2
    [*] --> HEALTHY
    HEALTHY --> DEGRADED: Dependency fault / rising load
    HEALTHY --> FAILED: Lost node / link / data plane
    DEGRADED --> HEALTHY: Recovered and verified
    DEGRADED --> FAILED: Threshold exceeded
    FAILED --> ENFORCING_STANDBY: HA takes over with policy intact
    FAILED --> BYPASS: Fail-open policy applied
    FAILED --> BLOCKED: Fail-closed policy applied
    ENFORCING_STANDBY --> HEALTHY: Stabilized and verified
    BYPASS --> HEALTHY: Recovered + bypass cleanly removed
    BLOCKED --> HEALTHY: Recovered + re-verified
```

This diagram shows **possible states**, not a guarantee every product implements them all. In practice, define who or what can trigger `BYPASS` and **how operators detect if a system stays stuck out of protected mode**.

## 4. Hardware-layer fail-open: inline appliance bypass

Some **inline IPS**, NGFW, or network security appliances support **hardware fail-open/bypass**. They use optical/copper relays or bypass NICs to bridge two ports upon power loss or watchdog faults. The goal is maintaining physical link continuity, typically **without full appliance inspection**.

### 4.1. Why trace physical paths explicitly?

Suppose:

```text
Router A ---> [ Inline IPS: Port 1 | Port 2 ] ---> Router B
```

Normally, traffic passes through the inspection engine. When the engine fails:

- An appliance **with properly configured hardware bypass** bridges Port 1 ↔ Port 2 to continue forwarding (fail-open for IPS inspection).
- An appliance **without bypass** drops links or halts forwarding (fail-closed for the link).
- External switches/routers rerouting automatically may keep paths alive; confirm whether the alternate path crosses an equivalent checkpoint or skips inspection.

**IPS failing open does not mean all firewall policies disappeared.** If a separate firewall remains inline, it still enforces segmentation. Conversely, if one inline device is the sole boundary control and enters full bypass, the risk is far greater.

### 4.2. Verification checklist before enabling bypass

1. Exact **port pair** and **physical path** bridged during bypass.
2. Does bypass trigger on **power loss**, **software crash**, **watchdog timeout**, or specific faults?
3. Does hardware support **fail-to-wire** for the deployed speed and media type?
4. Which policies are skipped: IPS, ACLs, stateful firewalling, NAT, TLS inspection, rate limiting?
5. Do L2/L3 dependencies work when relays close (ARP/ND, MAC learning, LACP, MTU, routes)?
6. Does another independent control still shield internal networks from untrusted sources?
7. Does bypass emit **independent telemetry**, alerts, and controlled recovery?

Never infer behavior from a model name or a generic "fail-open" toggle while ignoring hardware datasheets, licenses, NIC cards, and real topology.

## 5. Fail-closed at policy decision points

Many modern architectures separate:

- **PDP** (*Policy Decision Point*): verifies identity, posture, and authorization to issue verdicts.
- **PEP** (*Policy Enforcement Point*): enforces verdicts at gateways, firewalls, switches, proxies, or agents.
- **PAP** (*Policy Administration Point*): authors and distributes policies.

If the **PEP loses connectivity to the PDP**, common options include:

| Handling mode | Behavior | Risk / trade-off |
|---|---|---|
| **Deny when no verdict** | Blocks sessions needing a fresh decision | Prevents unauthorized access; may disrupt services |
| **Allow when no verdict** | Permits access under fail-open fallback | Preserves availability; increases unauthorized access risk |
| **Last-known-good (LKG) policy** | Retains most recently verified rules | Needs cache TTL limits, revocation rules, and new-grant rules |
| **Grace period** | Honors prior verdicts for a bounded window | Smooths brief blips; revoked access may linger briefly |
| **Fallback local policy** | Applies minimal local policy stored on PEP | Must be pre-designed, consistent, and least-privilege |
| **HA PDP / replica** | Switches to secondary decision node | Preserves inspection; still requires sync verification |

**LKG is neither purely fail-open nor purely fail-closed.** A cached policy may allow already-approved sessions, deny others, or temporarily retain recently revoked rights. Assess **each traffic class** and verdict age rather than applying one blanket label.

### 5.1. Example: policy gateway for sensitive apps

A user accesses an admin dashboard. The PEP may let an **already-authenticated, unexpired, permitted session** continue while denying **new** sessions if the PDP is unreachable. This is a hybrid design:

- Existing sessions carry short TTLs and active monitoring.
- New sessions require a **fresh verdict** and never auto-allow during PDP failure.
- At TTL expiry, reauthentication/reauthorization runs; if the PDP remains down, deny.
- When policies or user statuses change, timely revocation/reauth mechanisms exist.

This works only if the **PEP actually enforces expiration** and cuts overdue sessions—merely storing timestamps in a database is insufficient.

## 6. Stateful firewalls, NAT, and existing flows

Stateful firewalls track TCP/UDP session state, NAT mappings, routes, and conditions. On failure, **new traffic** and **established traffic** can behave differently.

### 6.1. Questions to answer

| Scenario | What to verify |
|---|---|
| Active node loses power | Does the standby take over? Do existing sessions survive? |
| Policy updated without flushing state | Do pre-existing connections continue until closed or timed out? |
| HA syncs policy without syncing sessions | New connections work; old connections may reset or time out |
| NAT firewall failover | Do public IPs, NAT mappings, ports, and return paths change? |
| Asymmetric routing | Do forward and return legs hit the same stateful devices? |
| UDP "sessions" | Firewalls track pseudo-state via timeouts without handshakes |
| TLS / QUIC | Apps keep sessions alive while middleboxes lose state or shift paths |
| Dual stack | Could IPv4 block while IPv6 keeps an unmonitored open path? |

**Removing an allow rule does not always kill active sessions immediately.** Some devices retain connection state until teardown or timeout; behavior varies by product, direction, and policy. If **immediate** revocation is required, use tested session-table/conntrack clearing or reauthorization controls.

### 6.2. Example separating three test outcomes

```text
Before fault:
  Valid app TCP/443:                 ALLOW
  Guest -> management TCP/22:        DENY
  Established HTTPS session:         ACTIVE

When primary node fails:
  A. New valid HTTPS connection:     ?
  B. New unauthorized SSH attempt:   ?
  C. Existing HTTPS session:         ?
```

Testing only A is insufficient. An architecture might **keep A available**, **keep B denied** via HA, yet **drop C** due to missing session sync. That is HA lacking seamless session continuity—**not a security fail-open**.

## 7. High availability (HA) and policy-preserving failover

To preserve both availability and enforcement, architectures favor **redundant checkpoints carrying matching policies** instead of bypassing all firewalling when one node fails.

```mermaid
flowchart LR
    C["Source network"] --> R["Route / HA selection"]
    R --> A["Firewall A\nactive"]
    R --> B["Firewall B\nstandby/active"]
    A --> D["Destination network"]
    B --> D
    A <-. "Policy + state sync where supported" .-> B
    H["Health checks / monitoring"] -.-> A
    H -.-> B
```

HA topologies include active/passive, active/active, clusters, or route failover; session and NAT sync details vary widely across products.

### 7.1. Properties to verify

- **Health detection:** what detects faults—heartbeats, dataplane probes, interface monitors, or process monitors?
- **Policy parity:** do rules, objects, certificates, identity mappings, and versions match across nodes?
- **State synchronization:** are sessions, NAT mappings, VPN tunnels/sessions, or SSL inspection states synced?
- **Routing convergence:** on switchover, do default routes, ARP/ND, dynamic routes, and return paths converge?
- **Split-brain:** can two nodes claiming active simultaneously create loops, NAT errors, or inconsistent policy?
- **Capacity:** can the surviving node handle full load when a peer leaves?
- **Failure domains:** do both nodes share power, upstream switches, cloud zones, control planes, or IdP/DNS dependencies?
- **Recovery:** when the repaired node returns, does it reclaim roles and sync policy/state safely?

Sound HA **does more than move packets**—it keeps mandatory security controls intact across every post-failover path.

### 7.2. No security single point of failure

If one switch fault forces **both** firewalls into unintended bypass, the design fails. Similarly, a router with a backup static route directly from Internet to backend turns **network failover** into **security bypass**.

To catch this, map **all possible routes**—primary, backup, peering, overlays, VPNs, and cloud routes—marking the **actual enforcement point** and policy on each.

## 8. Designing policies around data sensitivity and segmentation

Policy should reflect asset classification and connection direction:

| Traffic class | Protection requirement | Suggested failure behavior |
|---|---|---|
| Internet/public → management plane | Very high; strict admin control | **Deny**; emergency access via hardened OOB/bastion |
| Guest/BYOD → production | Very high; zero direct business need | **Deny**; never bridge bypasses into production |
| User → sensitive systems | Authentication, segmentation, app controls | **Deny or bounded LKG**, accounting for granted sessions and token age |
| Internal app → DB | Sensitive data, high availability need | HA with matching policy; block if reliable enforcement disappears |
| Monitoring/backup → managed hosts | Approved operational flows | Narrow fallback by exact source-target and dedicated accounts |
| DNS / NTP / PKI / IdP | Core dependencies; failure causes cascading outages | Redundant services, bounded caches, targeted controls over blanket allows |
| Low-sensitivity Internet egress | Weigh data risk and fault tolerance | Optional backup path guarded by minimal baseline policy |
| Specialized OT/safety infrastructure | May carry physical safety mandates | Safety analysis, isolated zones, response plans, compensating controls |

**Core question:** if a flow must stay up without full inspection, can you **narrow scope, reduce functions, cap duration, and add compensating controls**? For instance, a bypass path might permit one controlled service while severing admin access instead of bridging two entire zones wide open.

### 8.1. Risk-appropriate "fail securely"

In security design, **fail securely** means a fault state **does not expand unauthorized privileges**. That usually means denying when authorization evidence is missing, tempered by operational safety, monitoring, and backup firewall availability.

**Separate two objectives:**
- **Security invariant:** management interfaces stay unreachable from guest/Internet; confidential paths traverse equivalent checkpoints.
- **Availability objective:** valid business services restore or continue within target downtime limits.

Never silently break a security invariant for an availability target. If an exception is approved, assign **an owner, formal approval, expiration, monitoring, and control-restoration steps**.

## 9. Example policy and failure states

Suppose a firewall guards an internal payment system. Customers reach only the HTTPS frontend, the frontend reaches only the service API, and the API reaches only the database on a defined protocol. A bastion serves as the separate admin entry.

### 9.1. Protected flow matrix

| Source | Destination | Traffic | Normal | Firewall failure without HA |
|---|---|---|---|---|
| Internet | Payment frontend | TCP/443 | Allow with inspection | Block if no alternative enforcement exists |
| Internet/guest | Database | Any protocol | Deny | **Mandatory Deny** |
| Payment frontend | Payment API | TCP/443 | Scoped allow | Block if uncontrollable; prioritize HA recovery |
| Payment API | Database | Approved DB port | Scoped allow | Block if uncontrollable |
| Bastion | Management interface | SSH/HTTPS per RBAC | Allow + MFA/AAA | Emergency OOB admin; never open direct |
| Any workload | Management interface | Any protocol | Deny | **Mandatory Deny** |

This example **does not claim every payment system must halt completely** on a single hardware fault; it illustrates data-protection invariants and how HA avoids forcing a choice between bypass and outage.

### 9.2. Decision pseudocode

```python
def decide_flow(flow, health, last_known_policy, now):
    # Illustrative model, not a complete firewall algorithm.
    if flow.crosses_protected_management_boundary:
        if not health.enforcement_available:
            return "DENY"

    if health.enforcement_available:
        return evaluate_current_policy(flow)

    # Time-bounded cache may be used for selected low-risk operational flows.
    if (
        flow.category == "low_risk_operational"
        and last_known_policy.is_verified
        and now < last_known_policy.expires_at
        and last_known_policy.explicitly_allows(flow)
    ):
        return "ALLOW_WITH_LIMITED_FALLBACK"

    return "DENY"
```

This is a **decision model**, not live switch/firewall code. Notably, if the data plane crashes completely, no code runs to call `decide_flow`; outcomes depend on **physical link state, HA peers, or other checkpoints**.

### 9.3. Policy and enforcement require independent verification

Writing `fallback_mode: deny` in config is only **design intent**. Verify at the **enforcement point**: is live traffic actually blocked, do alternate routes exist, do established sessions persist, and do downstream systems accept out-of-policy packets?

## 10. Failure behavior in cloud firewalls, WAFs, service meshes, and Kubernetes

Fail-open/fail-closed also appears in distributed and application-layer systems. Identify the exact **control point** rather than assuming identical semantics across products.

### 10.1. Cloud network firewalls and security groups

In the cloud, "firewalls" may include:

- **Security groups / NSGs** attached to NICs/VMs: provider-managed data-plane policies.
- **Network firewall appliances** on custom routes: require routing and health checks.
- **Cloud WAFs** at edge/load balancers: enforce HTTP(S) rules.
- **Cloud control-plane APIs** modifying policies: protected by IAM, MFA, and audit logs.

When a cloud firewall appliance becomes unhealthy, whether routes shift to another AZ/node or bypass straight to targets is a **topology choice**. Inspect route tables, target health, autoscaling, endpoints, and firewall policies. Never assume a provider auto-fails open or closed across all services; read service docs and live config.

If the **control-plane API is temporarily down**, the data plane typically keeps enforcing already-applied policies—that is not fail-open.

### 10.2. Web Application Firewall (WAF)

Some WAFs, plugins, or integrations offer a **traffic-bypass mode when the WAF disconnects** to avoid breaking websites. If HTTP requests reach the backend unchecked by WAF rules, that is fail-open for **WAF inspection**.

Conversely, an inline reverse proxy/WAF returning HTTP 5xx or timing out when its engine dies behaves fail-closed on the HTTP path. Check whether clients can reach **the backend directly** via DNS/IP or alternate routes; if so, overall protection is **not fail-closed** even though the proxy blocked traffic.

### 10.3. Service mesh / external authorization

A service proxy may call an **external authorization service** before forwarding requests. On authz timeouts, configuration decides whether to allow or deny. Setting **allow on error** is fail-open for that authorization check.

Principles:

- Bypass authorization only on explicitly classified paths if formally approved.
- Admin endpoints, sensitive data, writes, and privilege changes demand stricter fail-secure behavior.
- Test **in-flight requests, retries, timeouts, circuit breakers**, and proxy caches.
- Never assume **mTLS handshake success** equals full request authorization.

### 10.4. Kubernetes NetworkPolicy and CNI

NetworkPolicy declares pod-to-pod allow/isolate intent; the **CNI and enforcement hooks** dictate live outcomes. If CNI agents, datapaths, or policy distribution fail, behavior varies across implementations. Test:

- Do newly created pods receive policies properly?
- Do existing connections continue?
- Are default-deny namespaces/pods still isolated?
- Do `hostNetwork`, node admin traffic, or special plugins pass through the same enforcement?
- Do control-plane, node, DNS, or API paths bypass pod policies?

**"Deny" intent in YAML is purely declarative; failure behavior must be measured at runtime.**

## 11. Monitoring and alerting: detecting degraded protection

Fail-open is especially hazardous when **apps keep working normally for users**, leaving operators unaware a defensive layer vanished.

| Signal | Possible meaning | Operational action |
|---|---|---|
| Hardware bypass engaged | Inspection engine bypassed | Verify path, trigger security alert, check compensating controls |
| Inspection rate drops while app volume rises | Lost visibility or bypass active | Compare upstream/downstream counters, flow logs, independent telemetry |
| Policy decision timeouts spike | PDP or network link failing | Check allow/deny fallback, cache TTLs, session state |
| HA nodes swap roles repeatedly | Flapping, split-brain, or dependency fault | Check heartbeats, session sync, capacity, route convergence |
| Firewall session table full | Risk of dropping new sessions or degrading | Inspect load, baseline, cause, overload guards |
| Rule/version mismatch across nodes | Divergent enforcement after failover | Block invalid promotions if possible; sync and review policy |
| Syslog/flow logs drop suddenly | Collector, agent, or datapath fault | Run independent health checks, check buffers, verify integrity and alert |
| Unusual management connections during outage | Potential bypass path | Audit sources/targets, firewall logs, independent packet captures |
| Prolonged DNS/IdP/AAA outage | Policy context may go stale | Check caches, timeouts, offline policies, and revocations |

### 11.1. Key timestamps

To investigate a fail-open window, record:

1. `fault_started_at`: first evidence of fault.
2. `enforcement_lost_at`: earliest **evidenced** time enforcement actually dropped, if determinable.
3. `bypass_activated_at`: time bypass engaged.
4. `operator_acknowledged_at`: time an operator acknowledged the alert.
5. `restoration_started_at`: time remediation began.
6. `enforcement_verified_at`: time traffic was verified back under policy.
7. `exception_closed_at`: time temporary exception closed and post-incident review saved.

**Never rely solely on alert log arrival time to pinpoint when uninspected traffic began.** Collectors may lag; synchronize NTP and cross-check counters, captures, and upstream/downstream monitors.

### 11.2. Audit and forensic evidence

Protect logs with authenticated shipping, synchronized clocks, separated access rights, and proper retention. When an appliance loses power, local logs may lack teardown events; rely on telemetry **from both sides** of the checkpoint, adjacent switches/routers, and HA controllers.

During bypass intervals, use NetFlow/IPFIX, edge logs, EDR, independent IDS, or backend telemetry to reconstruct traffic—marking **completeness and margins of error**. Never equate "absent from firewall logs" with "no traffic occurred."

## 12. Planning failure tests in a lab

For acceptance testing, build an isolated environment with **clear change authorization**. Never pull power or inject faults on live production firewalls without runbooks, safety safeguards, and approved change windows.

### 12.1. Test topology

Addresses below are **documentation ranges only**:

```text
Authorized client:   192.0.2.10        (Users)
Unauthorized client: 192.0.2.20        (Guest)
Firewall/HA:         Placed between Users/Guest and Server
Authorized server:   198.51.100.20:443 (HTTPS)
Management server:   198.51.100.30:22  (SSH)

Active policy:
- Users -> Server TCP/443:      ALLOW
- Guest -> Management TCP/22:  DENY
- Guest -> Server TCP/443:     DENY
- Internet -> Management:     DENY
```

Measure **pre-fault baseline**: scoped connections succeed, guest attempts block, and logs/counters record cleanly. Then inject one failure mode at a time in the lab: disable inspection using **supported test controls**, fail over HA, sever PDP connectivity, or simulate health-check faults. Every scenario requires rollback and tested OOB recovery.

### 12.2. Mandatory test matrix

| Scenario | Expected when policy mandates fail-closed | Expected if controlled fail-open is approved | Evidence |
|---|---|---|---|
| Active node lost, HA standby healthy | Node B handles traffic **and still blocks guest** | No bypass needed if HA takes over | HA state, rule version, allow/deny probes |
| Full inline engine lost | Dependent flows blocked | Bypass only on designed path | Link counters, hardware bypass state, dual-end probes |
| PDP timeout | New unverified access denied | Only approved exception flows permitted/bounded | Decision logs, cache age, deny probes |
| Existing TCP session on failover | Per design: preserve or drop, never grant new rights | May survive, yet document remaining controls | Session counters, captures, app behavior |
| Policy cache expires | Stale privileges drop, deny, or re-evaluate | Exceptions carry separate TTLs and alerts | Cache timestamps, decision/revocation logs |
| Syslog collector down | Traffic stays under policy; local buffer/alerts | Traffic continues while telemetry buffers per plan | Queue stats, gap alerts, downstream logs |
| HA split-brain / unsynced policy | Zero unauthorized admin paths | Never silently elect a policy-stale node | Policy diffs, routing, route probes |
| IPv6 alongside IPv4 | Deny boundaries hold across both stacks | Approved bypasses must account for IPv6 | IPv4/IPv6 captures and logs |
| Backup Internet/MPLS/VPN paths | Do not bypass security boundaries | Lower-inspection paths require approval and scope | Route tables, path traces, firewall logs |
| Appliance recovery | Policy restored before closing exceptions | Bypass disabled; enforcement tests PASS | Versions, health, deny tests, session review |

**Test one fault per run**, then restore and reconcile before introducing another. Simultaneous multi-fault tests require dedicated lab plans as they can sever management access completely.

### 12.3. Basic observation commands

From an authorized lab client, test connectivity to **exact services** before, during, and after fault injection:

```bash
# From Users client: verify valid HTTPS connectivity
curl --head --connect-timeout 3 --max-time 6 https://app.lab.example.test

# From Guest client: verify TCP/22 to management is blocked
nc -vz -w 3 198.51.100.30 22

# From Guest client: verify TCP/443 to unauthorized server is blocked
nc -vz -w 3 198.51.100.20 443

# Record UTC timestamp on Linux
date -u +'%Y-%m-%dT%H:%M:%SZ'
```

`app.lab.example.test` must exist **in lab DNS**; do not expect it to resolve outside your lab.

**Interpret carefully:**
- `nc` succeeding proves a TCP handshake completed at test time—**not** app authentication/authorization.
- `nc` failing can stem from firewall deny, broken routing, stopped listener, or overloaded server. Check PEP logs/counters and positioned packet captures to distinguish.
- `curl` returning HTTP `401/403` means traffic **reached HTTP** and the app rejected it; never cite that as network firewall blocking.
- `ping` uses ICMP and never substitutes for testing actual TCP/UDP and target apps.
- With stateful sessions, test **both new and pre-existing connections**; an existing flow continuing does not prove new unauthorized flows failed open.

### 12.4. Observing both sides of the device

```text
[Client] -- (Capture A) -- [Firewall/IPS] -- (Capture B) -- [Server]
```

When traffic is blocked:

- Capture A shows packets heading toward the checkpoint.
- Capture B shows **no** matching packets (assuming valid routing/topology).
- Drop logs/counters or policy verdicts corroborate the block.

When fail-open occurs:

- Captures A and B both show packets crossing a boundary intended to be denied.
- Logs may be absent on the bypassed firewall.
- Independent telemetry supplies critical proof.

If only one capture point exists or captures drop packets, state **confidence limits** rather than claiming certainty from packet counts.

## 13. Response runbooks for unexpected fail-open or fail-closed

### 13.1. Unexpected fail-open detected

1. **Confirm scope:** affected sources/destinations/ports, zones, paths, nodes, and bypassed policies.
2. **Contain risk per approved plan:** apply upstream/downstream ACLs, steer routes via healthy firewalls, restrict sensitive services, or temporarily shut unneeded paths.
3. **Escalate alerts:** notify operations and security; log timestamps, responders, and change/incident IDs.
4. **Collect evidence:** bypass state, HA state, routes, policy versions, session tables, and independent logs/counters.
5. **Restore enforcement:** fix root cause, sync rules, route traffic back through valid PEPs, and verify **deny tests** before declaring recovery.
6. **Assess exposure window:** query telemetry and server logs for unauthorized flows during the gap without over-extrapolating missing data.
7. **Post-incident review:** harden architecture, add bypass alerts, tighten rollback controls, and update threat models.

### 13.2. Unexpected fail-closed causing an outage

1. Confirm whether **firewall drops** caused it rather than routing, ARP/ND, NAT, server, listener, or DNS faults.
2. Prioritize impacted services and critical flows.
3. Activate HA or backup routes **that still guard boundaries**, or execute pre-approved recovery steps.
4. Inspect health, policy engine, session table, logs, cert/identity dependencies, and CPU/memory.
5. If an emergency exception is unavoidable, restrict **source, destination, port, and duration**, add monitoring, and record approvers—never open the whole network reflexively.
6. Restore standard policy, retest both allow and deny, reconcile sessions, and close the exception.
7. Document downtime, root cause, detection time, recovery time, and preventive actions.

**Prioritize recovery within authorized scope.** In production, altering routes, bypassing, or disabling firewalls affects many users; adhere strictly to change and incident processes.

## 14. Common mistakes

| Mistake | Why it is wrong | How to improve |
|---|---|---|
| "Default deny means fail-closed" | Hardware bypass or alternate routes can remain open | Verify exact failure modes and all paths |
| "All fail-open is bad" | Certain safety-critical paths require continuous connectivity | Perform risk/safety analysis, add compensating controls, scope, and monitor |
| "All fail-closed is safe" | Outages hit critical services; backup routes may bypass | Weigh availability, HA, rollback, and OOB access |
| "HA failover = fail-open" | Standby nodes can still enforce full policy | Verify rules, sessions, and routes on takeover node |
| "LKG policy is completely fail-safe" | Revoked access can linger in caches | Enforce TTLs, revalidation, tight privileges, and audits |
| Testing only allows, skipping denies | Fails to catch bypasses letting unauthorized traffic pass | Run both **positive and negative tests** |
| Using only ping or HTTP 200 | Misses specific rules or authorization checks | Test actual protocols/ports and inspect PEP logs |
| Ignoring existing sessions | State tables/caches may retain old flows | Test both new and existing connections |
| Logging only on a firewall that can die | Bypass windows leave zero local evidence | Use independent health/counters/captures and off-box collectors |
| Forgetting IPv6, NAT, or backup routes | Boundaries leak around IPv4-only policies | Inventory all paths, dual-stack, HA, and SD-WAN |
| Enabling manual bypasses without expiry | Reduced-protection windows drag on post-incident | Require exception IDs, approvals, TTLs, and automated checks |
| Skipping post-recovery checks | Appliance returns without active rules/policies | Verify state, rule versions, and deny tests after restore |

## 15. Self-check exercises

**Exercise 1 — Default deny and hardware bypass.** A firewall has a default `deny all` rule. On power loss, a bypass NIC bridges two ports, letting guests reach internal networks. Did it fail open or fail closed?

**Answer:** **Fail-open for that path** on power loss, because traffic bridges across without firewall enforcement. `Default deny` applies only while the device is actively evaluating rules.

**Exercise 2 — Policy-preserving HA takeover.** Firewall A fails, Firewall B takes over; valid users still use HTTPS, and guests remain blocked from SSH. Is this fail-open?

**Answer:** No. This is **HA failover preserving enforcement**. Continue verifying session sync, NAT, routing, and policy parity.

**Exercise 3 — PDP disconnected.** A gateway rejects new sessions when IdP/PDP fails while letting already-authenticated sessions continue up to 5 minutes. Is this fail-open or fail-closed?

**Answer:** It is a **hybrid fallback policy**: fail-closed for new verdicts, time-bounded allow for existing sessions. Assess whether cache age and delayed revocation risks are acceptable.

**Exercise 4 — Fail-closed yet alternate path exists.** The main firewall drops all traffic on fault, yet a router automatically reroutes traffic over a direct peering link to the DB. Does the DB architecture fail closed?

**Answer:** **No**, if the backup route bypasses equivalent controls. Measure end-to-end across all routes rather than watching only the primary appliance.

**Exercise 5 — WAF bypassed.** The WAF fails and upstream requests still reach the backend, though the backend requires tokens and enforces RBAC. What was lost and what remains?

**Answer:** **WAF inspection was lost** along the bypass path; application authentication/authorization remain. Neither claim "all security is gone" nor "the system is completely safe." Assess the missing layer and residual risk.

**Exercise 6 — Existing session.** After deleting an allow rule, an old TCP connection keeps working while new connections are blocked. Can you conclude the firewall failed open?

**Answer:** Not enough evidence. This may reflect **stateful conntrack/session persistence**. Check immediate revocation needs and controls over existing sessions.

**Exercise 7 — Interpreting timeouts.** A client cannot reach port 443 during a fail-closed test. Does a `curl` timeout alone merit a PASS?

**Answer:** Not yet. Timeouts can stem from DNS, routing, servers, or listeners. Correlate firewall logs, dual-end captures, and independent verification that the target service is up.

**Exercise 8 — Balancing protection and availability.** A system needs continuous Internet egress without exposing its management interface. Should all traffic be opened if the firewall dies?

**Answer:** No. Engineer HA or backup paths with **equivalent policies** and mandatory deny for management; if low-risk egress exceptions exist, bound scope, time, auditing, and compensating controls.

## 16. Design and acceptance checklist

- [ ] Described the **failed component** and **affected flows** before labeling fail-open or fail-closed.
- [ ] Distinguished **default policy**, **hardware bypass**, **HA failover**, **policy caches**, and **log outages**.
- [ ] Cataloged security boundaries, sensitive assets, availability requirements, and exception flows.
- [ ] Defined security invariants—e.g., guests/Internet can never reach management or DBs.
- [ ] Selected failure modes per path/application with owners, rationale, approvals, limits, and recovery steps.
- [ ] Audited physical links, bypass relays/NICs, routing interactions, and redundant circuits.
- [ ] Verified HA health checks, policy parity, session/NAT sync where needed, capacity, and split-brain guards.
- [ ] Defined PEP/PDP timeouts, LKG cache TTLs, revocation, and new vs. existing session handling.
- [ ] Covered IPv4/IPv6, NAT, VPNs, SD-WAN, cloud peering, DNS, and potential bypass paths.
- [ ] Deployed independent telemetry for power-loss/bypass intervals alongside alerts, runbooks, and recovery checks.
- [ ] Tested **allow/deny**, old/new sessions, pre-/during-/post-fault states, and key failure modes.
- [ ] Refused to mark PASS from a single failed connection; verified via captures, logs, and PEP counters.
- [ ] Maintained OOB/rollback mechanisms to avoid lockouts during policy changes.
- [ ] Tracked every emergency bypass with a ticket, scope, expiry, compensating controls, and post-mortem.
- [ ] Recorded evidence, policy versions, and service impacts, then updated threat models.

## 17. References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall architecture, rules, policies, and operations.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): boundary protection (SC), access control (AC), contingency/recovery (CP), and auditing (AU).
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): policy decision, enforcement, and identity/resource access conditions.
- [RFC 2979 — Behavior of and Requirements for Internet Firewalls](https://www.rfc-editor.org/rfc/rfc2979): firewall behavior and requirements in Internet architectures.
- [RFC 6092 — Recommended Simple Security Capabilities in Customer Premises Equipment for Providing Residential IPv6 Internet Service](https://www.rfc-editor.org/rfc/rfc6092): example recommendations for IPv6 ingress protection.
- [RFC 4787 — Network Address Translation (NAT) Behavioral Requirements for Unicast UDP](https://www.rfc-editor.org/rfc/rfc4787): UDP NAT behaviors relevant to session state.
- [RFC 5424 — The Syslog Protocol](https://www.rfc-editor.org/rfc/rfc5424): event formatting used in monitoring and investigations.

**Key takeaway:** *Fail-open* and *fail-closed* must be evaluated **along actual traffic paths under realistic faults**. The strongest design usually **maintains redundant paths that still enforce policy**, tightly scopes any continuity exceptions, strictly guards non-bypassable boundaries, and proves post-fault behavior through empirical testing.
