# Rule ordering: how firewalls evaluate rules in sequence

**Rule ordering** defines how rules allowing, denying, or processing traffic are arranged and evaluated on a firewall. In many traditional firewalls and ACLs, when a packet matches **the first rule in evaluation order**, the device executes that rule's action and stops searching the rest of that list. Consequently, **the same set of rules in a different order can produce a completely different policy**: legitimate services get blocked, or prohibited paths are left open.

In the **SECURITY_NETWORK_SECURITY** module, understanding rule ordering helps design network segmentation, firewalls and VPNs, IDS/IPS monitoring, DNS protection, Wi-Fi access, and cloud networks. When threat modeling or investigating an incident, the critical question is not merely "Does a deny rule exist?" but **"Does the packet actually reach that deny rule, or did an earlier rule decide the outcome first?"**

> **Scope:** This lesson uses the **first-match** model as its baseline because it is intuitive and widespread across ACLs and firewalls. Not every platform uses this model: some use additive rule sets, distinct priority chains, or multi-stage pipelines. To draw exact conclusions, always verify the semantics, scope, and evaluation order **of the specific platform in operation**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Trace **top-down** rule evaluation in a list using first-match semantics.
2. Distinguish **explicit allow/deny**, **implicit deny**, **drop/reject**, and **no matching rule**.
3. Identify **shadowing, redundancy, overlap, rule conflicts**, and misplaced exceptions.
4. Analyze how **stateful inspection, NAT, zones, traffic direction, and IPv4/IPv6** interact with rule ordering.
5. Design, test, and manage rule changes around **least privilege** and target access matrices.
6. Read logs, counters, session state, and routing tables to explain why a packet was allowed or blocked.

## 2. What information do firewall rules use to decide?

A rule can include multiple fields depending on the device:

| Condition field | Example | Key consideration |
|---|---|---|
| Source zone/interface | Employee, Guest, WAN, VPN | One IP might arrive via multiple paths; verify which zone the source actually maps to |
| Destination zone/interface | Application, Database, Management | May depend on routing; some devices assign zones pre- or post-NAT |
| Source/destination IP | 10.10.10.0/24 → 10.20.20.10 | Know whether rules inspect **pre-NAT or post-NAT** addresses |
| Protocol | TCP, UDP, ICMP, ICMPv6 | Cannot collapse every protocol into TCP/UDP ports |
| Port/service | TCP/443, UDP/53, TCP/22 | Ephemeral source ports vary; broad source-port rules invite errors |
| Session state | NEW, ESTABLISHED, RELATED | Applies strictly per the platform's connection-tracking semantics |
| Identity/group | Employee role, VPN account, workload group | Depends on authentication and identity-mapping reliability |
| Time/application | Business hours, identified app | Depends on L7 inspection capability, confidence, and service state |
| Action | Allow, Drop/Deny, Reject, Log, Inspect | Not every action halts further rule evaluation immediately |

A rule makes sense only once you know **which traffic scope it applies to**: forwarded traffic, traffic destined for the firewall itself, traffic originated by the firewall, inbound/outbound direction, a security zone, or a specific policy package.

### Conceptual flow of a first-match firewall

~~~text
Packet arrives at checkpoint
          │
          ▼
Identify interface/zone, route, and context
          │
          ▼
Platform processing stages (e.g., state, NAT)
          │
          ▼
Evaluate active rules in sequence
          │
          ├── Rule 1 matches?  Yes ──> execute Rule 1 action
          │                     No
          ▼
     Rule 2 matches?   Yes ──> execute Rule 2 action
          │             No
          ▼
     Rule 3 matches?   Yes ──> execute Rule 3 action
          │             No
          ▼
     ...
          │
          ▼
Default policy if no rule matches
~~~

**This is a conceptual model**, not a fixed pipeline for every appliance. Some firewalls evaluate routing, DNAT, security policy, SNAT, or authentication in different orders. In systems with multiple chains or hooks, "ACCEPT in this chain" does not necessarily terminate all subsequent filtering stages.

## 3. First-match: order can reverse the decision

Suppose a firewall evaluates a rule list **top-down, first-match**, inspecting this packet:

~~~text
Source: 10.10.10.25
Destination: 10.20.20.10
TCP destination port: 443
State: NEW
~~~

Illustrative list:

| Position | Source | Destination | Service | Action |
|---|---|---|---|---|
| 10 | 10.10.10.0/24 | 10.20.20.10 | TCP/443 | **Allow** |
| 20 | 10.10.10.0/24 | 10.20.20.0/24 | Any | Deny |
| 90 | Any | Any | Any | Deny |

The packet matches rule **10**, is **Allowed**, and never reaches rule 20. If you swap rules 10 and 20, the rule with destination **10.20.20.0/24 + service Any** matches first and **Denies** the packet, even though the specific Allow rule still sits below it.

Key point: **order is not automatically calculated by specificity**. In a first-match list, the device does not promote a smaller subnet rule simply because it looks "more specific." Effective precedence must be set deliberately via ordering or configured priority.

### When should broader rules go last?

Generally, **intentional exceptions** should be evaluated before broader catch-all rules—for example, allowing an admin group to a jump host on TCP/22 and then denying other SSH access within that scope. However, **never turn this into a blind law that "all allows must precede all denies"**: a targeted deny may need to precede a broad allow to block a high-risk target. The goal is **expressing intended policy without earlier rules shadowing later ones**.

## 4. Errors caused by rule ordering

### 4.1. Shadowing: lower rules never execute

**Rule shadowing** happens when one or more preceding rules match the entire set of traffic a later rule targets, leaving the later rule unable to decide outcomes within that scope.

~~~text
10  ALLOW  source=10.10.0.0/16  destination=10.30.30.0/24  service=ANY
20  DENY   source=10.10.50.0/24 destination=10.30.30.0/24 service=TCP/5432
~~~

In a first-match list for the same zone and direction, every packet matching rule 20 also matches rule 10. **Rule 20 is completely shadowed**; it cannot block TCP/5432 from `10.10.50.0/24` as the author intended.

The fix depends on intent: if `10.10.50.0/24` must be denied, place a **narrow Deny** above the broad Allow—or better yet, **tighten the Allow rule** so it never covers unauthorized subnets or targets.

### 4.2. Overlap: two rules match a shared subset

**Overlap** occurs when two rules intersect while each retains unique traffic outside the intersection. Example:

~~~text
10  ALLOW  source=10.10.0.0/16   dest=10.20.20.0/24  TCP/443
20  DENY   source=10.10.50.0/24  dest=10.20.0.0/16   ANY
~~~

A packet from **10.10.50.25** to **10.20.20.10:443** matches both; rule 10 wins under first-match. Yet a packet to **10.20.30.10:22** misses rule 10 and is blocked by rule 20. Thus rule 20 is only **partially shadowed**.

To audit overlap, look beyond rule names: compare **source, destination, service, zone, direction, schedule, and extended conditions** simultaneously.

### 4.3. Redundancy: rules with duplicate effect

**Redundancy** occurs when rules share the same action and identical or subsumed scope, so one rule adds no new decision. Example:

~~~text
10  DENY  source=Guest  dest=Database  ANY
20  DENY  source=Guest  dest=Database  TCP/5432
~~~

With all other conditions equal, rule 20 may never execute. Even though both Deny, rule 20 might exist intentionally for **logging granularity, audit documentation, or operational clarity**. Never delete solely on assumed duplication; check logging actions, counters, schedules, hidden conditions, and change procedures.

### 4.4. Conflicts and misplaced exceptions

Two rules **conflict** when their intersection specifies opposite actions: Allow vs. Deny. A broad subnet allow can inadvertently expose a restricted server; an overly broad deny can prevent a specific HTTPS exception from ever being reached.

Never assume a rule named **"Critical Deny"** automatically takes precedence. In a first-match list, **actual position and matching scope** decide. A rule tagged critical yet placed beneath a covering Allow loses effect.

## 5. Explicit deny, implicit deny, drop, and reject

An **explicit deny** is a rule explicitly written with a deny action. An **implicit deny** is the default behavior when no rule matches in a default-deny policy. Both can block traffic, yet differ in **evaluation position, logging configurability, and device visibility**.

| Mechanism | Meaning | What to watch |
|---|---|---|
| Explicit Deny | Specific rule denying traffic matching its conditions | Is it shadowed by an earlier rule? Is logging enabled? |
| Implicit Deny / Default Drop | Denies when no allow rule matches in the active policy | Logging varies by platform; hard to trace if unmonitored |
| Drop | Discards packet, usually without a firewall-generated reply | Client may time out; timeout alone never proves firewall drop |
| Reject | Denies and may return a protocol-appropriate error | Changes observed client symptoms; varies across platforms |
| Allow/Accept | Permits packet/flow at that checkpoint | Downstream layers/hooks/policies may still reject; app acceptance not guaranteed |

For instance, an explicit final **Deny Any → Any** rule can log unapproved connection attempts cleanly. Where an implicit deny already exists without needing separate categorized logs, a trailing explicit rule may serve a different operational role. Choose according to policy and platform capabilities.

**Operational trap:** moving "Deny Any → Any" to the top of a first-match chain blocks all Allows beneath it. Moving "Allow Any → Any" to the top neutralizes all specific Denies below it.

## 6. How does statefulness affect rule order?

A **stateful** firewall stores session state—such as a TCP connection initiated via an Allow rule. Many platforms evaluate traffic **already belonging to an accepted session** separately from **new connection** rules.

A common Linux conntrack pattern:

~~~text
1. Drop ct state INVALID packets per policy.
2. Accept ct state ESTABLISHED,RELATED packets.
3. For ct state NEW: evaluate source/destination/service allowlist.
4. No matching rule: Drop by default.
~~~

**Note:** This is a common pattern, not a universal rule across all firewalls. A device may re-evaluate policy mid-session, expose dedicated state controls, or keep pre-existing sessions alive after rule edits. Learn your system's **state labels** and **policy evaluation order**.

### Example of a pre-existing session

Suppose before 10:00, the firewall allowed Employee → API TCP/443 and a TCP session opened. At 10:00, an admin inserts a higher-priority Deny Employee → API rule. **Some firewalls let the old session continue** until it closes, times out, or state is cleared, while **NEW connections** after the change are denied.

Accordingly, when verifying a new rule, always test **a genuinely new session** and inspect state/session tables. If an incident requires terminating active sessions immediately, operations may need to clear/revoke sessions per procedure—bearing in mind service disruption risks.

### "ESTABLISHED" is not a blanket exemption

Accepting **ESTABLISHED/RELATED** in the right chain **is not equivalent** to Allow Any → Any for new connections. However, if policy lets NEW connections open too broadly, the state table validates replies for those broad flows too. Exercise strict care on **session-initiation rules**.

## 7. NAT and rule ordering: check pre- or post-translation addresses?

**Network Address Translation (NAT)** can rewrite destinations (DNAT), sources (SNAT/PAT), or both. Firewall security policies may inspect addresses **pre-NAT** or **post-NAT** depending on architecture and vendor.

Suppose an internal HTTPS service is published:

~~~text
External client:    198.51.100.25:52000
Public VIP:         203.0.113.10:443
Actual backend:     10.20.20.10:443

Client -> 203.0.113.10:443
             |
        [DNAT / Firewall]
             |
          10.20.20.10:443
~~~

Addresses `198.51.100.0/24` and `203.0.113.0/24` are documentation examples. If a firewall evaluates security rules using the **original destination IP**, the rule may target `203.0.113.10`. If it evaluates using the **post-DNAT destination IP**, the rule may need to target `10.20.20.10`. You cannot deduce which one applies from a network diagram alone.

When reviewing:

1. Determine the appliance's pipeline: in what order do route lookup, DNAT, security policy, and SNAT run in this context?
2. Identify which IP/zone objects actually appear in rule match fields.
3. Correlate pre- and post-NAT logs and authorized packet captures.
4. Check whether a broad VIP rule exposes unintended backend hosts.
5. Verify hairpin NAT, VPNs, proxies, and IPv6 against the actual topology.

**NAT does not replace access control.** DNAT publishes an entry path; the firewall must still restrict sources, destinations, ports, and context.

## 8. Rule ordering across multiple chains, policies, and devices

A packet may cross **multiple checkpoints**: switch ACLs, inter-VLAN firewalls, host firewalls, VPN firewalls, and cloud security groups. Order within **one list** explains only part of the outcome.

~~~text
   Client VLAN
       |
   [Switch ACL]      Rule may block before reaching firewall
       |
   [L3 Firewall]     Zone policy + state + NAT
       |
   [Host Firewall]   Policy enforced on server itself
       |
   [Application]     Independent authN/authZ
~~~

If the switch ACL already dropped the packet, downstream firewall counters will not increment. Conversely, if the firewall allows the packet and the app returns HTTP 403, that is likely an **application denial**, not a network rule-ordering bug.

### 8.1. iptables/nftables and multiple chains

On Linux, rules reside in **chains** for incoming, outgoing, or forwarded traffic, each with its own evaluation rules. In **nftables**, **base chains** attach to hooks with priorities; chains on the same hook run in **ascending priority number order (lower numbers first)**.

A common pitfall: **accept in one base chain does not guarantee a packet cannot be dropped in a subsequent base chain**. A drop terminates processing accordingly. Furthermore, NAT and filtering run on separate hooks/stages.

Therefore, when auditing a Linux firewall, inspect the **entire relevant ruleset**—tables, chains, hooks, priorities, and jumps—not just a few rules inside one chain.

### 8.2. Cloud firewalls do not share one precedence model

| Technology / mechanism | Ordering semantics | Design warning |
|---|---|---|
| **AWS Security Group** | Allow rules are **additive**, with no first-match order across SG rules; SGs lack explicit deny rules | You cannot "put Deny above Allow" inside an SG; tighten Allows and pair with other controls |
| **AWS Network ACL (NACL)** | Rules evaluated by **ascending rule number** per ingress/egress direction; first match wins | NACLs are **stateless**; configure return paths and ephemeral ports explicitly |
| **Azure Network Security Group (NSG)** | Rules use priorities; **lower numbers run first** across active rules; includes default security rules | Check inbound/outbound direction, stateful behavior, subnet/NIC scope, and default rules |
| **Standard Kubernetes NetworkPolicy** | Allowed traffic is **additive** across policies selecting a Pod; standard API has no ordered deny/allow | Enforcement requires CNI support; ordered denies may be platform-specific extensions |

These mechanisms do not replace one another: a cloud workload may simultaneously face route tables, network ACLs, security groups, and host firewalls. Never apply a physical firewall's "rule 10 beats rule 20" logic to predict Security Group or NetworkPolicy behavior.

## 9. A testable first-match rule design

Suppose an organization has these subnets:

| Zone | Illustrative range | Role |
|---|---|---|
| Employee | **10.10.10.0/24** | Employee laptops |
| Administrator | **10.10.20.0/24** | Admin workstations |
| Guest | **10.10.50.0/24** | Guest devices |
| Application | **10.20.20.10/32** | Internal API |
| Database | **10.30.30.10/32** | Database |
| Jump host | **10.40.40.10/32** | Admin access gateway |

Business requirements:

- Employees may reach **Application TCP/443**, with no direct Database access.
- Only Application may open **Database TCP/5432**.
- Administrators may reach **Jump host TCP/22**, with additional auth and monitoring.
- Guests may not initiate connections to any internal assets.
- All undeclared flows must be denied by policy.

### Conceptual ordered rule matrix

Assume these rules sit in **the same first-match policy** for **NEW** sessions crossing the firewall:

| Order | Source | Destination | Service | Action | Purpose |
|---:|---|---|---|---|---|
| 10 | Guest | Internal zones | Any | **Deny + Log** | Isolate guest network |
| 20 | Administrator | Jump host | TCP/22 | **Allow + Log** | Controlled admin entry |
| 30 | Employee | Application | TCP/443 | **Allow** | API usage |
| 40 | Application | Database | TCP/5432 | **Allow + Log** | Application data access |
| 50 | Employee | Database | Any | **Deny + Log** | Highlight improper access attempts |
| 90 | Any | Any | Any | **Default Deny** | Block unapproved flows |

In this table, rule 50 is **redundant for final verdict** given default deny and no other Allow covering Employee → Database, yet remains valuable for targeted logging and policy clarity. Zone names must map to real sources/destinations in config; the table alone does not depict IPsec, routing, or NAT placement.

**A dangerous mistake:** if someone inserts **Allow 10.10.0.0/16 → 10.30.30.0/24 Any** ahead of rule 50, the Employee subnet gains access to the Database despite the explicit deny below. The sustainable fix is **narrowing the Allow** and testing thoroughly—not merely dragging a Deny to the top while leaving an unnecessarily broad Allow intact.

## 10. Method for reviewing rule order and change impact

Before adding or moving a rule, execute these steps:

1. **Define objective:** which business flows must be Allowed, which must be Denied, and why.
2. **Identify enforcement point:** which firewall, zone/direction, policy package, pre-/post-NAT route; are multiple devices involved?
3. **Verify engine semantics:** first-match, numeric priority, or additive; pre- vs. post-translation match fields.
4. **Normalize conditions:** source/destination subnets, protocol, port, identity, schedule, interface, and NEW/ESTABLISHED state.
5. **Check overlap:** locate every preceding rule that could match the same packets as the new rule.
6. **Detect shadow/redundancy/conflict:** trace representative packets across intersections, including subnet boundaries and `Any` services.
7. **Predict impact:** which new sessions change, whether old sessions persist, and whether apps, DNS, VPNs, or health checks depend on it.
8. **Run pre- and post-change tests:** test both allow **and** deny from appropriate sources/zones; capture logs and rule hits.
9. **Document and monitor:** record owner, rationale, timestamp/policy version, rollback plan, and live results.

### Using sample packets to test boundaries

For the Section 9 policy, use this table as **test cases**:

| Test | Source | Destination | Protocol/port | Expected | Rule verified |
|---|---|---|---|---|---|
| R-01 | 10.10.10.25 | 10.20.20.10 | TCP/443 | **Allow** | 30 |
| R-02 | 10.10.10.25 | 10.30.30.10 | TCP/5432 | **Deny** | 50 |
| R-03 | 10.10.50.25 | 10.20.20.10 | TCP/443 | **Deny** | 10 |
| R-04 | 10.10.20.25 | 10.40.40.10 | TCP/22 | **Allow** | 20 |
| R-05 | 10.10.20.25 | 10.30.30.10 | TCP/5432 | **Deny** | 90 |
| R-06 | 10.20.20.10 | 10.30.30.10 | TCP/5432 | **Allow** | 40 |
| R-07 | 10.10.10.25 | 10.20.20.10 | TCP/22 | **Deny** | 90 |

These test cases describe **expected outcomes for NEW sessions**; they do not specify return packets for previously authorized sessions. For each test, add IPv6, VPN paths, NAT, routing, and supporting apps where present in your environment.

## 11. Academic example with nftables

On Linux, **nftables** evaluates rules sequentially within chains. The snippet illustrates a **forward** policy for Section 9's addresses. It fits only a matching lab setup; **never copy it to a production firewall** without evaluating full routing, IPv6 rules, supporting services, and other base chains.

~~~nft
table inet segmentation_filter {
    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        # 10: deny guests to defined internal subnets
        ip saddr 10.10.50.0/24 ip daddr { 10.20.20.0/24, 10.30.30.0/24, 10.40.40.0/24 } drop

        # 20: administrators to jump host
        ip saddr 10.10.20.0/24 ip daddr 10.40.40.10 \
            tcp dport 22 ct state new accept

        # 30: employees to API
        ip saddr 10.10.10.0/24 ip daddr 10.20.20.10 \
            tcp dport 443 ct state new accept

        # 40: application to database
        ip saddr 10.20.20.10 ip daddr 10.30.30.10 \
            tcp dport 5432 ct state new accept

        # 50: explicit deny to preserve business boundary
        ip saddr 10.10.10.0/24 ip daddr 10.30.30.10 drop
    }
}
~~~

Explanation and limitations:

- **policy drop** is the chain's default behavior when no rule yields an effective allow verdict.
- **ct state established,related accept** processes valid return flows ahead of new-connection rules. Therefore, **do not conclude from this ordering that every Guest packet in any state is denied**: if active sessions must be terminated unconditionally, redesign placement and state handling accordingly.
- The Guest source rule lists only **three sample target subnets**, not all internal assets of every real network.
- **`ip saddr`/`ip daddr`** conditions match IPv4 only; an `inet` table does not automatically synthesize equivalent IPv6 policies.
- The snippet omits logging, NAT, anti-spoofing, egress controls, ICMPv6, DNS, and other dependencies; infrastructure tooling may also inject additional chains.
- In many systems, zone attribution relies on more than IP alone; verify interfaces/VRFs and bindings before trusting that a packet truly came from Guest or Employee.

**Read-only verification commands on an authorized Linux host:**

~~~bash
sudo nft list ruleset -a
sudo conntrack -L
ip route
ip -6 route
~~~

Depending on the system, `conntrack` may not be installed or may require elevated privileges. **Rule handles/counters** in output (if present) and session state help confirm which rule fired, yet do not replace properly placed packet captures and controlled test results.

## 12. Reading logs and counters to confirm rule evaluation

A firewall typically provides one or more telemetry sources:

| Source | What it can show | What cannot be concluded immediately |
|---|---|---|
| **Rule hit counter** | How many times the rule matched per device counting rules | Rising counters do not ensure the app received and processed requests |
| **Session/connection table** | Active tracked connections, states, NAT mappings | A tracked session does not prove application policy is right |
| **Traffic log (allow/deny)** | Addresses, ports, zones, actions, rule IDs, timestamps when configured | Missing logs do not mean packets never existed or were not blocked |
| **Route/ARP/ND table** | Next hops, interfaces, local forwarding paths | An existing route does not prove the firewall permits it |
| **Packet capture** | Actual packets observed at a specific interface/timestamp | Not seeing packets on one interface does not prove that firewall dropped them |
| **Application/proxy log** | HTTP status, TLS handshakes, auth, app permissions | Application errors are not automatically firewall bugs |

Sample simulated log:

~~~text
2026-11-28T09:00:00+07:00
src_zone=guest src=10.10.50.25:52412
dst_zone=application dst=10.20.20.10:443
protocol=tcp session=new
action=deny rule_id=10
reason=guest-to-internal
~~~

This is an **illustrative log**, not vendor-specific syntax. Verify timestamp, source zone, NAT translation, rule ID, and path before drawing conclusions.

### When a Deny rule counter does not increment

Common possibilities:

1. Packets were handled by an **earlier Allow/Deny** (shadowing).
2. Packets never reached the firewall due to routing, switch ACLs, DNS, host firewalls, or VPNs.
3. Packets traversed a **different firewall/policy/chain** (failover path or east–west traffic).
4. Another rule condition differed (zone, state, schedule, post-NAT IP, IPv6), preventing a match.
5. Counters/logs were reset, disabled, or update asynchronously.

Never reorder a rule immediately upon seeing 0 hits; first reproduce **a controlled test flow** while checking all its match conditions.

## 13. Change management and safe testing

Changing rule order can cause wide side effects because it alters verdicts for **every packet in the intersecting scope**, not just the troubleshooting case at hand. Follow a structured workflow:

- **Document intended policy:** source, destination, service, conditions, owner, rationale, and business priority.
- **Evaluate overlap/shadowing:** inspect rules both above and below the insertion point, including nested address groups and service objects.
- **Check session state:** determine whether existing sessions survive rule edits; plan session clearing if needed.
- **Build a test matrix:** cover cases that must Allow, must Deny, subnet boundaries, TCP/UDP, IPv4/IPv6, VPN, guest, and admin.
- **Deploy under change control:** snapshot config versions, get approvals, use change windows, prepare rollback, and monitor impact.
- **Monitor post-change:** measure successful connections, denies/drops, rule hits, app errors, latency, and IDS/IPS alerts.
- **Optimize periodically:** narrow broad exceptions, review unused rules, audit cloud permissions, and remove stale accounts/hosts.

### Rule test record

~~~text
Test ID:                 FW-ORDER-01
Source / zone:           [actual IP / Employee, Guest, VPN...]
Destination / zone:      [IP, service name, actual zone]
Protocol / port:         [TCP/443, UDP/53...]
Connection state:        [NEW or existing session]
Expected action:         [ALLOW / DENY]
Expected rule:           [ID, name, priority]
Observed action:         [actual outcome]
Actual rule / policy:    [ID read from log/counter]
NAT addresses:           [pre- and post-translation if any]
Route / path:            [verified path]
Evidence:                [logs, capture, app check]
Result:                  [PASS / FAIL / INCONCLUSIVE]
~~~

Use **INCONCLUSIVE** whenever you cannot prove packets reached the checkpoint. A connection failing because a target service is down or a route is missing is not proof the firewall enforced Deny properly.

## 14. Scenario: a Deny rule exists, yet guest network still reaches the database

**Hypothetical scenario:** Security mandates that the Guest network cannot access the database. The administrator sees a **Deny Guest → Database** rule in policy, yet authorized testing from Guest still connects to TCP/5432.

Current rules:

| Priority | Source | Destination | Service | Action |
|---:|---|---|---|---|
| 100 | 10.10.0.0/16 | 10.30.30.0/24 | Any | **Allow** |
| 200 | 10.10.50.0/24 | 10.30.30.10/32 | TCP/5432 | **Deny** |
| 900 | Any | Any | Any | Deny |

Guest uses `10.10.50.25`, DB `10.30.30.10`. New TCP/5432 packets match **rule 100** because the source falls inside `10.10.0.0/16` and the destination inside `10.30.30.0/24`; in a first-match policy, the appliance executes Allow before reaching rule 200. **Rule 200 is completely shadowed for its packet set.**

### Evidence-based remediation

1. **Verify it is truly first-match:** inspect the policy engine, active ruleset, and exact attachment; rule out another policy overriding it.
2. **Confirm live flow:** verify subnets, source zone, target, NAT, state, routing, and matching logs; use NEW sessions only when testing ordering.
3. **Analyze rule 100:** why is all of `10.10.0.0/16` allowed to all of `10.30.30.0/24`? Which groups actually need that access?
4. **Tighten the Allow:** keep only required sources and services—for example, Application → DB TCP/5432 per business design—instead of All internal → All database.
5. **Place protective Denies properly:** place narrow Denies ahead of broad Allows if valid reasons require keeping a broad Allow for other targets; confirm no reverse shadowing breaks legitimate flows.
6. **Retest:** Guest → DB must Deny; Application → DB must Allow; Employee → API remains unaffected; logs must cite the expected rules.
7. **Manage pre-existing sessions:** if the device keeps sessions opened before the edit alive, verify revocation policy and clear per operations procedure.

**Never solve this by blindly pushing all Denies to the top.** Overbroad Denies can break legitimate services and complicate diagnostics. Aim for configuration reflecting **exact permitted flows**, scoped tightly and verified after changes.

### Scenario check questions

1. Is rule 200 evaluated for Guest → DB packets while rule 100 allows them?
2. If rules 100 and 200 swap positions, which flows besides Guest → DB might change?
3. Without counters on rule 200, what other causes besides shadowing must be ruled out?
4. If a Guest → DB session existed before the rule edit, why might it not drop immediately?
5. What design practices reduce recurrence when staff add new broad Allow rules?

## 15. Misconceptions to avoid

| Misconception | Issue | Accurate understanding |
|---|---|---|
| "A Deny exists so traffic is definitely blocked" | Deny may be shadowed by a preceding Allow | Trace processing path, condition intersections, and actual matched rule |
| "Firewalls auto-prioritize the most specific rule" | False for many first-match policies | Verify true rule-engine behavior and rule positions |
| "Always put all Allows before all Denies" | Broad Allows shadow protective rules | Order by specific policy intent and control overlap |
| "Always put all Denies before all Allows" | Broad Denies block legitimate exceptions | Define boundaries/exceptions explicitly and test |
| "A trailing Deny makes the ruleset safe" | Broad Allows higher up can open everything | Audit the Allow set, not just the default action |
| "Zero counter means redundant rule" | Rule may be a safeguard, unlogged, or awaiting infrequent traffic | Check scope, schedule, protective value, and test |
| "Changing a rule cuts all connections" | Existing state may continue processing | Verify session handling and revocation procedures |
| "Public-IP rules always match post-DNAT" | NAT/security policy ordering varies by platform | Verify actual pre-/post-NAT matching |
| "All cloud security rules are first-match" | Additive and numeric-priority models differ | Read semantics per product: SG, NACL, NSG, NetworkPolicy |
| "Firewall Allow means the app will work" | DNS, routing, host firewalls, TLS, and authz still matter | Use end-to-end logs and verify every layer |
| "Only IPv4 needs testing" | IPv6 may have separate rules or routing | Test both stacks in dual-stack environments |

## 16. Self-check questions

1. In a first-match firewall, if a packet matches both an Allow at position 10 and a Deny at position 20, what is the outcome? What could change that answer on another platform?
2. How does full shadowing differ from partial overlap?
3. Why does placing **Deny Any → Any** at the top of a first-match chain disable all rules below it?
4. What operational advantage does explicit deny offer over implicit deny? Must both always be used?
5. Which packet fields does NAT alter, and what must be verified when a rule specifies a destination IP?
6. Why can an existing TCP connection continue after adding a Deny rule for new connections?
7. How do AWS Security Groups differ from AWS Network ACLs in ordering and verdict logic?
8. In nftables, why does **Accept in one base chain** not always guarantee a packet exits the entire filtering system?
9. When a rule's hit counter is 0, what possibilities exist besides shadowing?
10. To prove Guest → Database is blocked by the right policy, what information and evidence are required?

## 17. Key takeaways

**Rule ordering decides outcomes whenever multiple rules can match the same flow.** In a **top-down, first-match** list, the first matching rule dictates the action; a misplaced Allow or Deny can **shadow** downstream rules, create confusing **overlaps**, or nullify **exceptions**. Never apply that single model to every platform: **Security Groups combine permissions additively**, ACLs/NSGs may use **priorities**, and nftables uses **chains and hooks** requiring full-context inspection.

To build secure firewalls, start from a **permitted flow matrix**, enforce **least privilege**, audit rule intersections, confirm interactions with **stateful inspection, NAT, zones, IPv4/IPv6, and VPN/cloud paths**, and test from exact access points. **A syntactically valid rule is not guaranteed to enforce as intended**: verify actual decisions using rule hits, sessions, paths, logs, and application behavior.
