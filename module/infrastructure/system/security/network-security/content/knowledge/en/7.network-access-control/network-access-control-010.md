# Rule Order and Shadowed Rules in Network Access Control

## 1. Why Does Rule Order Affect Network Security?

In **Network Access Control (NAC)**, ACLs and firewall policies regulate traffic flows between hosts, VLANs, subnets, security zones, services, or identities. A rule typically specifies **match conditions** (such as source, destination, protocol, port, direction, and connection state) and an **action** (allow, deny, log, or pass to further processing).

On many traditional firewalls and ACLs, the device evaluates rules **top-to-bottom** and stops at the **first matching rule with a terminal action** (*first-match, terminal action*). Consequently, **the exact same rules arranged in a different order can produce a completely different policy**.

A **shadowed rule** is a rule that never gets a chance to decide the outcome because earlier rules already matched all the traffic it was meant to handle. A seemingly valid allow rule might never execute; worse, a deny rule can be masked by an overly broad allow rule placed above it.

This is a core topic of the **SECURITY_NETWORK_SECURITY** module, directly tied to network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and secure network/cloud architectures. Accurately evaluating a policy requires determining **how the device processes order**, **which flows match**, and **what actually happens when a rule matches**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the first-match mechanism and how rule ordering impacts allow/deny decisions.
2. Distinguish **full shadowing**, **partial shadowing**, **redundant rules**, and **overlap/conflict**.
3. Analyze rules as traffic sets to pinpoint conditions preventing a rule from taking effect.
4. Recognize systems with non-first-match evaluation models, especially cloud security groups and Kubernetes NetworkPolicy.
5. Review, remediate, and verify rules under a safe change-control process.

## 2. How to Read a Rule

Consider an ingress policy for a web application in a lab network. An illustrative rule might read:

~~~text
ID:            R20
Direction:     ingress
Source zone:   users
Source IP:     10.20.30.0/24
Destination:   192.0.2.10/32
Protocol:      TCP
Destination:   port 443
Action:        ALLOW
Logging:       enabled
~~~

Meaning: If a packet in the **inspected ingress direction** arrives from the **users** zone with a source IP in **10.20.30.0/24**, destined for **192.0.2.10** on **TCP/443**, and satisfies all other policy conditions, the rule permits that flow.

| Attribute | Example | Questions to Check |
| --- | --- | --- |
| Position / priority | Rule 20 | Which rule evaluates first? Does a lower priority number mean higher precedence? |
| Ingress / egress | ingress | At which port, interface, zone, or direction is the rule applied? |
| Source | `10.20.30.0/24` | Is source IP inspected pre- or post-NAT? Are group/identity objects used? |
| Destination | `192.0.2.10/32` | Is it a virtual IP/VIP, real host IP, or post-NAT object? |
| Protocol | TCP | Does it distinguish TCP, UDP, ICMP, and other protocols? |
| Port | `443` | Does it filter destination port, source port, or a service object? |
| Stateful condition | `new`, `established`... | Does session state bypass re-checking part of the policy? |
| Time / identity / app | Work hours, user, app | How are dynamic conditions applied and refreshed? |
| Action | allow / deny / reject | Does matching stop evaluation or only log/mark? |
| Log / counter | Enabled | Are hit counters and logs tracked per rule or per session? |

The address `192.0.2.10` belongs to the TEST-NET-1 example range. The `10.x.x.x` networks are RFC 1918 private addresses; this lesson uses them to explain logic, not to describe a live system.

### 2.1. First-Match: Evaluation Flow

~~~mermaid
flowchart TD
    A["Receive traffic to inspect"] --> B["Identify policy set / direction / zone"]
    B --> C["Check highest-priority rule"]
    C --> D{"Matches all conditions?"}
    D -- "No" --> E["Evaluate next rule"]
    E --> F{"More rules?"}
    F -- "Yes" --> D
    F -- "No" --> G["Apply default action"]
    D -- "Yes, terminal action" --> H["ALLOW or DENY/REJECT"]
~~~

The diagram depicts a **policy set with terminal actions**. In practice, a device may perform pre-policy steps, multi-stage policies, **continue/jump/return** rules, NAT, session lookups, or hardware matching optimizations. Thus, **first-match is a premise to verify on the exact product and rule type**, not a universal law across all NAC solutions.

### 2.2. A Sample Policy Set

Assume top-to-bottom first-match evaluation:

| Order | ID | Source | Destination | Protocol/Port | Action | Intent |
| ---: | --- | --- | --- | --- | --- | --- |
| 10 | R10 | `10.20.0.0/16` | `192.0.2.10` | TCP / any port | **DENY** | Block users network group |
| 20 | R20 | `10.20.30.0/24` | `192.0.2.10` | TCP / 443 | **ALLOW** | Allow admin group HTTPS access |
| 30 | R30 | `10.30.0.0/16` | `192.0.2.10` | TCP / 443 | **ALLOW** | Allow backend group HTTPS access |
| 40 | R40 | Any source | Any destination | Any protocol | **DENY** | Deny remaining flows |

When `10.20.30.5 → 192.0.2.10:443/TCP` arrives, the packet matches **R10** before R20 because `10.20.30.5` falls inside `10.20.0.0/16`. The outcome is **DENY**; R20 is never reached for this flow.

Meanwhile, `10.30.5.5 → 192.0.2.10:443/TCP` misses R10/R20, matches **R30**, and gets **ALLOW**.

**Problem:** R20 was intended to let admins reach HTTPS, yet R10 blocks it completely. This is a **fully shadowed rule**.

## 3. What Is a Shadowed Rule and Why Does It Occur?

Let **M(R)** be the set of all flows matching rule R's conditions, accounting for zone, IP, protocol, port, direction, schedule, identity, and any other active criteria.

In **a first-match sequence with terminal actions**, the subset of traffic still able to reach rule Rk is:

\[
E(R_k) = M(R_k) \setminus \bigcup_{i<k} M(R_i)
\]

Here **E(Rk)** is the *effective match set* of Rk, while the union of earlier sets represents traffic already handled before reaching Rk.

- **Full shadowing:** E(Rk) is empty. No flow can ever reach Rk.
- **Partial shadowing:** E(Rk) is non-empty, yet strictly smaller than M(Rk). The rule handles **only part** of its intended traffic.
- **Unshadowed:** E(Rk) equals M(Rk). Preceding rules do not intercept any traffic belonging to Rk.

**Important:** Rk can be completely shadowed by **a single preceding rule** or by the **union of multiple preceding rules**. Comparing only pairs of rules misses cases shadowed by multiple rules combined.

### 3.1. Full Shadowing

~~~text
R10: DENY   src=10.20.0.0/16    dst=192.0.2.10   TCP any-port
R20: ALLOW  src=10.20.30.0/24   dst=192.0.2.10   TCP 443
~~~

Every flow matching R20 also matches R10. Because R10 comes first and terminates evaluation, **R20 has zero effect** in this policy.

Causes include ordering mistakes, inserting a broad rule at the top, editing a subnet inside an object, or importing policies across zones/devices without re-checking order.

### 3.2. Partial Shadowing

~~~text
P10: ALLOW  src=10.20.0.0/24    dst=192.0.2.10   TCP 443
P20: DENY   src=10.20.0.0/23    dst=192.0.2.10   TCP 443
~~~

Here `10.20.0.0/23` spans two subnets: `10.20.0.0/24` and `10.20.1.0/24`.

- Traffic from `10.20.0.0/24` hits P10 first and gets ALLOW, never reaching P20.
- Traffic from `10.20.1.0/24` misses P10, hits P20, and gets DENY.

P20 is **partially shadowed**. If the designer wanted to block all of `10.20.0.0/23`, the policy fails that intent. If they wanted to permit the `10.20.0.0/24` branch and block the rest, this ordering may be **entirely intentional**.

### 3.3. Full Shadowing by Multiple Rules

~~~text
Q10: DENY  src=10.20.0.0/25     dst=192.0.2.10  TCP 443
Q20: DENY  src=10.20.0.128/25   dst=192.0.2.10  TCP 443
Q30: ALLOW src=10.20.0.0/24     dst=192.0.2.10  TCP 443
~~~

Neither Q10 nor Q20 **alone** covers Q30. Yet the union of both `/25` subnets covers the entire `/24`, making Q30 **fully shadowed**.

This is why dedicated analyzers often compute over **IP sets, port intervals, protocols, identity conditions, and multi-rule unions** rather than performing pairwise text comparisons between two policy lines.

## 4. Shadowing, Redundancy, Overlap, and Conflict

These terms are often conflated, yet the distinctions change how you remediate them.

| Term | Set-Theoretic Description | Example | Consequence |
| --- | --- | --- | --- |
| **Full shadowing** | All of M(R) is already handled by earlier rules | DENY TCP any-port before ALLOW TCP 443 for same scope | Later rule never decides anything |
| **Partial shadowing** | Only part of M(R) is handled earlier | ALLOW a `/24` before DENY `/23` | Behavior across the range splits by order |
| **Redundant rule** | Removing the rule does not alter preserved behavior per criteria | Two identical ALLOW rules, no differing logs/counters/side effects | Can be cleaned up after verifying whole-policy intent |
| **Overlap** | Two rules share intersecting flow sets | TCP 443 on a `/24` and TCP 443 on a `/23` | Not enough alone to call it an error |
| **Conflict** | Two rules express opposing actions/intents on their intersection | ALLOW and DENY covering the same scope | Order or evaluation mechanism dictates behavior |
| **Unreachable rule** | No execution path reaches the rule in the policy context | Rule placed after a terminal deny-all | May be caused by control structure, not just IP/port |

**Shadowing concerns reachability during evaluation**, whereas redundancy concerns **whether removing a rule changes policy behavior**. They are related, not identical.

Example:

~~~text
S10: ALLOW  src=10.20.0.0/16  dst=192.0.2.10  TCP 443
S20: ALLOW  src=10.20.30.0/24 dst=192.0.2.10  TCP 443
~~~

S20 is fully shadowed by S10 and appears redundant in its **ALLOW** outcome. Yet if S20 was kept for separate logging, QoS, content-inspection profiles, time windows, or staging a future change, **never delete it solely because the actions match**.

Conversely:

~~~text
S10: ALLOW  src=10.20.0.0/16  dst=192.0.2.10  TCP 443
S20: DENY   src=10.20.30.0/24 dst=192.0.2.10  TCP 443
~~~

S20 is fully shadowed, and here the **security impact** can be severe: traffic from `10.20.30.0/24` is permitted by S10, contradicting S20's deny intent. This is definitely not a case for auto-deleting S20 to “clean up policy.”

## 5. Is Rule Order the Same Across All Platforms?

**No.** Always check documentation and live configuration for each mechanism before concluding a rule is shadowed.

| Platform / Mechanism | Typical Evaluation Characteristics | Review Implications |
| --- | --- | --- |
| **Ordered router/switch ACL** | ACE entries evaluated sequentially, typically stopping at first match | Broad earlier rules shadow narrow later ones |
| **First-match firewall policy** | Policies matched by order/priority with terminal allow/deny; may add state, app, security profiles | Check both action and session/policy-stage context |
| **AWS Network ACL (NACL)** | Numbered rules, lowest number first; **stateless**, separate inbound and outbound | Sequential shadowing applies; verify return traffic and ports |
| **AWS Security Group** | Allow rules are **aggregated**; no ordered first-match deny/allow, and SG mechanism is stateful | Cannot apply “deny above shadows allow below” as in ordered ACLs |
| **Azure Network Security Group (NSG)** | Rules prioritized by **lowest priority number first**, first-match per direction, includes default rules | Higher-priority (lower number) rules can shadow later ones |
| **Standard Kubernetes NetworkPolicy** | Policies matching a pod **combine** permitted conditions; no ACL-style ALLOW/DENY line ordering | Analyze ingress/egress isolation and **union of allows**, not first-match shadowing |
| **Extended CNIs, WAF, service mesh** | May have numeric priorities, multiple policy tiers, `continue` actions, or explicit denies | Read the exact product's execution model and precedence rules |

**Critical example:** AWS Security Groups have no explicit DENY rules like NACLs; you cannot “move a deny rule to the top of a Security Group” to block traffic. You must edit the **allow rules** granting broad access or enforce denial at another capable layer.

With **Kubernetes NetworkPolicy**, once a pod is selected and isolated in a direction, allowed traffic is the union of applicable policies in that direction under the standard model. A broad allow policy and a narrow allow policy do not create first-match shadowing. If using an extended CNI supporting deny/priority/tiers, analyze using **the extension's semantics**, not standard Kubernetes assumptions.

### 5.1. Mechanisms Not to Confuse

- **Route selection / longest-prefix match:** Routers pick routes by most-specific prefix and routing metrics; this is **not** ACL first-match order.
- **Security policy and NAT policy:** Depending on product, NAT may occur before or after certain checks. Addresses/ports visible to rules must match the active processing stage.
- **Connection tracking:** Return traffic of a stateful session may pass based on session state without re-evaluating every rule like a fresh SYN packet.
- **Implicit default action:** Some platforms default-deny, while others deploy different default rules. Never assume every system runs an identical “deny any any” at the bottom.
- **Non-terminal rule actions:** Matching a log/mark/continue rule may **not** stop evaluation of subsequent rules.

## 6. Analyzing Shadowed Rules Using Set Thinking

To tell whether R1 shadows R2 in a first-match policy, check **every condition dimension**:

~~~text
Source IP range of R2          ⊆ source IP range of R1?
Destination IP range of R2     ⊆ destination IP range of R1?
Protocol of R2                 ⊆ protocol of R1?
Ports/service group of R2      ⊆ ports/service group of R1?
Zone/interface/direction of R2 ⊆ enforcement scope of R1?
Identity/app/schedule of R2    ⊆ corresponding conditions of R1?
Does R1's action terminate evaluation before R2?
~~~

If **one earlier rule** covers every dimension, R2 is fully shadowed. If not, still check the **union of multiple earlier rules**.

### 6.1. Examples With CIDR and Ports

| Rule | Source | Destination | Protocol | Port | Covers Later Rule B? |
| --- | --- | --- | --- | --- | --- |
| A | `10.20.0.0/16` | `192.0.2.10/32` | TCP | any port | Covers B |
| B | `10.20.30.0/24` | `192.0.2.10/32` | TCP | `443` | B lies completely inside A |
| C | `10.20.0.0/16` | `192.0.2.10/32` | UDP | `443` | **Does not** cover B (different protocol) |
| D | `10.20.0.0/16` | `192.0.2.20/32` | TCP | `443` | **Does not** cover B (different destination) |
| E | `10.20.0.0/16` | `192.0.2.10/32` | TCP | `80` | **Does not** cover B (different port) |
| F | `10.20.0.0/16` | `192.0.2.10/32` | TCP | `443–8443` | Covers B if port range includes `443` |

**Port note:** In firewall rules, a “service” may include **protocol + source port + destination port** or extra attributes. “TCP/443” usually means *destination port 443*, yet always inspect the exact service object. Never compare port numbers while ignoring protocol.

### 6.2. Complexity Increases With Object Groups

A rule may reference dynamic objects:

~~~text
R10: DENY  source=ALL_CORPORATE_SUBNETS  destination=APP_INTERNAL
R20: ALLOW source=PAYROLL_TEAM           destination=APP_INTERNAL TCP/443
~~~

If `PAYROLL_TEAM` is nested inside `ALL_CORPORATE_SUBNETS`, R20 may be shadowed. Yet groups can change daily—via identities, dynamic addresses, FQDNs, or centralized policy updates. Analysis reports must record the **timestamp and object version** used for conclusions.

Similarly, a time-windowed rule may only partially shadow another rule in time. An **application-identity** rule cannot be reduced cleanly to TCP/443 if application detection occurs at a different stage of the session.

## 7. Remediation: Restoring Intended Access

Returning to the earlier rule set:

~~~text
R10 DENY  10.20.0.0/16    -> 192.0.2.10   TCP any
R20 ALLOW 10.20.30.0/24   -> 192.0.2.10   TCP 443
R30 ALLOW 10.30.0.0/16    -> 192.0.2.10   TCP 443
R40 DENY  any             -> any          any
~~~

If the business requirement is verified as **only the admin group `10.20.30.0/24` may reach the app on TCP/443**, one fix for a first-match policy is placing the narrow exception ahead of the broad deny:

~~~text
R20 ALLOW 10.20.30.0/24   -> 192.0.2.10   TCP 443
R10 DENY  10.20.0.0/16    -> 192.0.2.10   TCP any
R30 ALLOW 10.30.0.0/16    -> 192.0.2.10   TCP 443
R40 DENY  any             -> any          any
~~~

**Expected outcomes:**

- Admin `10.20.30.5 → 192.0.2.10:443/TCP` matches R20 and gets **ALLOW**.
- Same admin accessing `TCP/22` misses R20 and hits R10 (**DENY**).
- User `10.20.40.5 → 192.0.2.10:443/TCP` misses R20 and hits R10 (**DENY**).
- Backend `10.30.5.5 → 192.0.2.10:443/TCP` matches R30 and gets **ALLOW**.
- Other sources are denied by R40 if no earlier rule matches.

However, **moving an allow above a deny** effectively opens new narrow access. Before changing it, operations must verify that this privilege **is genuinely approved**, rather than an invalid or obsolete rule. Other options may fit better:

1. **Keep the deny:** If those users should not have access, delete or disable the shadowed allow after verifying no logging/profile side effects are needed.
2. **Adjust the deny scope:** Split subnets/objects so the deny does not cover legitimate exceptions when the policy model calls for separate expression.
3. **Move the narrow exception up:** Only when the allow behavior matches approved policy.
4. **Standardize groups and service objects:** Replace overly broad IP groups with well-owned groups scoped to least privilege.
5. **Split policy sets/zones:** When rules serve distinct trust boundaries, consider a clearer policy structure.

Never apply “put DENY before all ALLOW” or “put ALLOW before all DENY” mechanically. **Ordering must express exceptions and least privilege** within the platform's real semantics.

## 8. Reviewing a Live Policy Set

### Step 1. Pull the Exact Deployed Config and Scope

Record device/tenant, software version, policy set name, ingress/egress direction, zone/interface, source/destination objects, rule priorities, and default policy. When pending edits exist, distinguish **committed/pushed config** from management-console drafts.

### Step 2. Verify Evaluation Semantics

Confirm on the exact device type:

- Are rules **first-match, last-match, priority-based, or additive**?
- Which actions terminate evaluation? Are there **continue** actions, policy tiers, or exceptions?
- Is there stateful tracking, pre-rules/post-rules, NAT, identity mapping, or application-based matching?
- In which direction and at what stage along the packet path are rules evaluated?

### Step 3. Flag High-Risk Rules

Prioritize inspecting **broad allow before narrow deny**, broad deny before narrow allow, zero-hit rules, overly wide source/destination objects, any-any rules, expired temporary policies, or ownerless object groups.

**Hit count = 0 does not prove shadowing.** There may simply be no traffic yet, counters may have reset, packets may traverse another path, or hardware offloading may count per session. Conversely, non-zero hit counts do not prove every condition inside the rule has been tested as intended.

### Step 4. Analyze Match Sets

Compare M(R) against M(preceding rules) across IP, port, zone, identity, application, schedule, and other critical conditions. To declare **full shadowing**, prove complete coverage; for **partial**, pinpoint which subset remains reachable.

### Step 5. Verify Intent and Accountability

Cross-reference change tickets, application requirements, data flows, system owners, and data classification. A seemingly “redundant” rule may actually be a mandatory block or a shadowed exception.

### Step 6. Simulate Changes and Test

Build sets of flows expected to **ALLOW** and flows that must **DENY**. Use the device's built-in policy simulator/packet-tracer if available, plus an approved staging/lab environment. Then review the proposed config, get approval, apply per change process, watch logs, and keep rollback ready.

### Step 7. Verify Post-Change

Test permitted flows, denied flows, new/existing sessions, return traffic, DNS, and VPN or NAT paths where relevant. Record config version, deployment timestamp, test results, and owner.

## 9. Hands-On First-Match Analysis in Python

This lab runs locally on simulated data without connecting to network devices or altering live firewalls. First, it models rules R10–R40 from Section 2, then detects when a rule is **fully shadowed by a preceding rule**.

~~~python
from ipaddress import ip_address, ip_network

# dst_ports=None represents "any port" in this simplified model.
rules = [
    {"id": "R10", "src": "10.20.0.0/16",
     "dst": "192.0.2.10/32", "proto": "tcp", "dst_ports": None,
     "action": "DENY"},
    {"id": "R20", "src": "10.20.30.0/24",
     "dst": "192.0.2.10/32", "proto": "tcp", "dst_ports": {443},
     "action": "ALLOW"},
    {"id": "R30", "src": "10.30.0.0/16",
     "dst": "192.0.2.10/32", "proto": "tcp", "dst_ports": {443},
     "action": "ALLOW"},
    {"id": "R40", "src": "0.0.0.0/0",
     "dst": "0.0.0.0/0", "proto": "any", "dst_ports": None,
     "action": "DENY"},
]


def matches(rule, packet):
    if ip_address(packet["src"]) not in ip_network(rule["src"]):
        return False
    if ip_address(packet["dst"]) not in ip_network(rule["dst"]):
        return False
    if rule["proto"] != "any" and rule["proto"] != packet["proto"]:
        return False
    if rule["dst_ports"] is not None:
        if packet["proto"] not in ("tcp", "udp"):
            return False
        if packet["dst_port"] not in rule["dst_ports"]:
            return False
    return True


def evaluate(ordered_rules, packet):
    for rule in ordered_rules:
        if matches(rule, packet):
            return (rule["id"], rule["action"])
    return ("DEFAULT", "DENY")


def fully_shadows(earlier, later):
    # Valid for this IPv4, terminal first-match, and tcp/udp/any
    # model; does not model zones, source ports, NAT, sessions,
    # schedules, or dynamic object groups.
    if not ip_network(later["src"]).subnet_of(ip_network(earlier["src"])):
        return False
    if not ip_network(later["dst"]).subnet_of(ip_network(earlier["dst"])):
        return False
    if earlier["proto"] != "any" and earlier["proto"] != later["proto"]:
        return False
    if earlier["dst_ports"] is None:
        return True
    if later["dst_ports"] is None:
        return False
    return later["dst_ports"].issubset(earlier["dst_ports"])


admin_https = {
    "src": "10.20.30.5",
    "dst": "192.0.2.10",
    "proto": "tcp",
    "dst_port": 443,
}
backend_https = {
    "src": "10.30.5.5",
    "dst": "192.0.2.10",
    "proto": "tcp",
    "dst_port": 443,
}

print("R10 shadows R20:", fully_shadows(rules[0], rules[1]))
print("Admin before fix:", evaluate(rules, admin_https))
print("Backend:", evaluate(rules, backend_https))

# Reorder in simulator only; does not modify a live firewall.
reordered = [rules[1], rules[0], rules[2], rules[3]]
print("Admin after reordering:", evaluate(reordered, admin_https))
~~~

Expected output:

~~~text
R10 shadows R20: True
Admin before fix: ('R10', 'DENY')
Backend: ('R30', 'ALLOW')
Admin after reordering: ('R20', 'ALLOW')
~~~

**Algorithm limitations:**

- `fully_shadows` only checks whether **one earlier rule covers a later rule**; it does not detect full shadowing caused by **unions of multiple rules** such as Q10 + Q20 in Section 3.3.
- The model covers only IPv4, source/destination, protocol, destination port, and terminal actions. It **does not represent production policies** with NAT, IPv6, stateful inspection, identity, user groups, zones, schedules, application detection, FQDNs, or multi-stage evaluation.
- `ALLOW` in this model represents a simplified policy decision and does not guarantee a live flow will succeed: routing, DNS, service health, TLS, other ACLs, IDS/IPS, and host firewalls can still deny it.
- The lab omits logging, content-inspection profiles, and QoS; therefore **never** use it to auto-recommend deleting rules.

### Extension Exercises

1. Add packet `10.20.30.5 → 192.0.2.10:22/TCP`; predict the output before and after reordering.
2. Add an `ALLOW UDP/443` rule before R20; verify why it **does not** shadow R20/TCP.
3. Model Q10/Q20/Q30 from Section 3.3; explain why pairwise `fully_shadows` returns `False` for each pair even though Q30 never executes.
4. Add reporting for which rule first matched each flow, generating a regression test table before modifying configurations.

## 10. Case Study: Misconfigured Management Network Segmentation

**Hypothetical scenario:** A system has three zones:

~~~mermaid
flowchart LR
    U["Users VLAN: 10.20.0.0/16"] --> F["Firewall / NAC"]
    A["Admin VLAN: 10.20.30.0/24"] --> F
    B["Backend VLAN: 10.30.0.0/16"] --> F
    F --> W["Application: 192.0.2.10 TCP/443"]
~~~

Admin VLAN **is a subnet inside `10.20.0.0/16`** in this addressing example; do not treat the diagram as a recommended VLAN design if the two branches are supposed to be separated at L2/L3. That overlap is the exact scenario under analysis.

### Scenario A: Broad Deny Shadows Valid Allow

Operations had an approved request letting admins reach the app on 443, yet an earlier ACL denied `10.20.0.0/16`. Post-deployment, admins cannot connect. Failed client connection tests are the **symptom**, while the decisive evidence is the rule match path (R10 selected before R20) alongside verified device and direction settings.

**Remediation:** Confirm the approved exception; place the narrow allow rule appropriately or scope the deny accurately; test admins, other groups, and all related flows.

### Scenario B: Broad Allow Shadows Critical Deny

After a policy migration, `ALLOW 10.20.0.0/16 → 192.0.2.10 TCP/443` ends up ahead of `DENY 10.20.40.0/24`. Users in `10.20.40.0/24` gain unintended access violating segmentation; the DENY rule stays present yet never decides this flow.

**Impact:** The boundary between unprivileged users and the sensitive application weakens. The firewall continues logging traffic as “allowed,” leaving application authentication and authorization as the remaining limit.

**Remediation:** Restore deny/exception order and approved scope, shrink overly broad allows, inspect unobserved paths, and check authoritative logs to determine whether unauthorized access occurred.

### Scenario C: Traffic Through VPN or NAT Differs From Assumed Policy

A remote user connects via VPN and receives an IP in `10.40.0.0/16`. Policy allows only the office network `10.20.30.0/24`, so the VPN user fails to match. In another design, the device applies NAT before a policy stage, altering the IP used for matching.

**Lesson:** Never diagnose solely from the client's self-reported original IP. Verify the IP/zone seen by the rule engine, address group objects, NAT order, and policy attachment point. **Never** add an any-any rule “just to get the VPN working” before finding root cause.

## 11. Pre- and Post-Reorder Test Matrix

A sample regression test suite for the fixed policy from Section 7:

| Source | Destination | Protocol/Port | Expected Result | Deciding Rule |
| --- | --- | --- | --- | --- |
| `10.20.30.5` | `192.0.2.10` | TCP/443 | **ALLOW** | R20 |
| `10.20.30.5` | `192.0.2.10` | TCP/22 | **DENY** | R10 |
| `10.20.40.5` | `192.0.2.10` | TCP/443 | **DENY** | R10 |
| `10.30.5.5` | `192.0.2.10` | TCP/443 | **ALLOW** | R30 |
| `10.30.5.5` | `192.0.2.10` | TCP/22 | **DENY** | R40 |
| `172.16.1.5` | `192.0.2.10` | TCP/443 | **DENY** | R40 |
| `10.20.30.5` | `192.0.2.20` | TCP/443 | **DENY** | R40 |

Record outcomes at three levels:

1. **Static policy analysis:** Based on config, which rule should match first?
2. **Policy simulation:** What does the device's simulator decide given actual addresses, zones, NAT, and state?
3. **End-to-end validation:** Does reaching the live service (within authorized test scope) match intent across DNS, TCP, TLS, application, and return paths?

The three levels can diverge if policy is attached to the wrong flow, another firewall intervenes, an old session persists, or the service is down. Record exact root causes; never extrapolate from “ping failed” to “the DENY rule worked.”

## 12. Combining Rule Review With Logging and Monitoring

| Signal | How to Use It | Caveats |
|---|---|---|
| **Rule hit counter** | Spot never-matched rules or abnormal frequency shifts | Counters may reset, count per session, offload to hardware, or miss packets |
| **Deny log** | Identify blocked flows and disrupted services | Missing logs do not prove zero denies; check sampling and policy logging |
| **Allow / session log** | Verify sources/destinations and permitting rule | Does not prove the app succeeded or the user was authorized |
| **Traffic flow logs** | Cross-check network relationships across zones/subnets and paths | Many flow logs omit rule IDs and application payloads |
| **Change/audit logs** | Pinpoint when rules, priorities, or address groups changed | Link commits, approvers, and deployment actions |
| **IDS/IPS/NDR** | Detect anomalous activity even inside ACL-permitted flows | Monitoring does not replace access control and can be blinded by encryption |

Alert on changes that could unexpectedly widen access: **allow any-any**, expanding source groups, inserting broad high-priority rules, removing denies, or deleting cross-zone controls. Tune thresholds to avoid alert fatigue on routine approved changes.

## 13. Common Mental Traps

| Misconception | Accurate Understanding |
| --- | --- |
| “An ALLOW rule guarantees the flow is permitted.” | Under first-match, ALLOW can be shadowed by an earlier rule; other controls can also block. |
| “Zero-hit rules should be deleted.” | Low hits may stem from rare traffic, counter resets, wrong interface, or shadowing; verify purpose first. |
| “More specific rules automatically win.” | That applies to **longest-prefix routing**, not ACL first-match; check actual order. |
| “Duplicate-condition rules can always have one deleted.” | Logging, tracking, inspection, schedules, and audit intent may differ; evaluate full policy. |
| “DENY must always go before ALLOW.” | Approved narrow exceptions may need to precede a broad deny; least privilege and valid logic matter most. |
| “Security Groups, NACLs, and Kubernetes NetworkPolicy all evaluate like router ACLs.” | Each has distinct semantics; SGs and standard NetworkPolicy aggregate allow rules. |
| “A shadowed rule means the device is under attack.” | Often a misconfiguration or intentional exception; evaluate impact and evidence. |
| “Policy order stays unaffected when editing objects.” | Changing an address/service group can alter coverage **without** moving rule lines. |
| “Checking the outbound direction is enough.” | Stateless ACLs/NACLs require checking return traffic; stateful systems still have session boundaries and other policies. |
| “Firewall ALLOW means the user can read data.” | App authentication and authorization still apply; the network is just one layer. |

## 14. Self-Check Questions

1. **What does first-match mean?** The first rule whose conditions match and whose action is terminal determines traffic handling within the evaluated policy set.
2. **Why is R20 shadowed in the example?** R20's entire source, destination, protocol, and port set is covered by R10, which precedes R20 and terminates with DENY.
3. **Does full shadowing by two rules differ from full shadowing by one rule?** In effect, both leave the later rule with zero traffic; for detection, you must evaluate the **union of earlier rule sets**.
4. **Is partial shadowing always an error?** No; it can be an intentionally designed exception. Check against business requirements.
5. **Give an example of overlap that does not cause full shadowing.** ALLOW `10.20.0.0/24` TCP/443 before DENY `10.20.0.0/23` TCP/443; `10.20.1.0/24` still reaches the DENY rule.
6. **Why can swapping a broad ALLOW and a narrow DENY increase risk?** If ALLOW comes first, traffic meant to be blocked passes through; the deny is never evaluated.
7. **Why doesn't first-match shadow detection apply to AWS Security Groups?** SGs aggregate allow rules and do not evaluate ordered priority denies like ACLs.
8. **What details are needed before modifying a rule?** Platform semantics, policy set/direction/zone, current order, NAT/state, source-destination-service, owner, access intent, logs, and test cases.
9. **Is a zero-hit rule definitely shadowed?** No. Analyze condition sets and counter observability.
10. **When can a seemingly redundant rule be deleted?** After proving removal changes no required behavior—including decisions, side effects, and audit obligations—and obtaining change approval.

### Scenario Exercise

A first-match firewall contains:

~~~text
10 ALLOW src=10.50.0.0/16  dst=192.0.2.50  TCP 443
20 DENY  src=10.50.8.0/24  dst=192.0.2.50  TCP 443
30 ALLOW src=10.50.8.0/24  dst=192.0.2.50  TCP 22
40 DENY  any               -> any          any
~~~

Determine:

1. Which rule is fully or partially shadowed, and **why (by source, destination, protocol, port)**?
2. Is traffic `10.50.8.10 → 192.0.2.50:443/TCP` blocked or permitted? Which rule decides?
3. Which rule does `10.50.8.10 → 192.0.2.50:22/TCP` match?
4. If the security requirement is “`10.50.8.0/24` may not use 443, and may use SSH only when approved,” propose a new order/scope and matching regression tests.

**Check hints:** Rule 20 is fully shadowed by Rule 10 on TCP/443 because `10.50.8.0/24` is inside `10.50.0.0/16`. Rule 30 is not shadowed by Rule 10 because it uses **TCP/22**, a different port. HTTPS from `10.50.8.10` is currently **ALLOW by Rule 10**, while SSH hits Rule 30. A valid fix places the specific TCP/443 deny before the broad allow, then tests SSH and other subnets; SSH approval requirements must be verified separately.

## 15. Practical Production Checklist

- [ ] Identified policy engine type: first-match, priority, additive, or multi-tier?
- [ ] Selected the exact deployed policy, ingress/egress direction, zone, and interface?
- [ ] Accounted for NAT, VPN, IPv4/IPv6, stateful/stateless handling, and return paths?
- [ ] Expanded address/service/identity groups using current config versions?
- [ ] Checked for full shadowing, partial shadowing, and multi-rule unions?
- [ ] Checked differences between ALLOW/DENY and side effects like logging or inspection?
- [ ] Verified intent, asset owners, and access approvals?
- [ ] Prepared **valid ALLOW** and **mandatory DENY** test cases, including edge cases?
- [ ] Simulated changes and defined deployment/rollback plans?
- [ ] Verified post-deployment state, logs, sessions, and unexpected changes?

**Conclusion:** Shadowed rules reveal that **written policy can differ from what the device actually enforces**. Accurate analysis starts from the platform's rule-evaluation semantics, compares **all flow conditions**, considers the **union of earlier rules**, and reconciles against access requirements. Any safe change must preserve least privilege and be proven with both permitted and denied test cases.
