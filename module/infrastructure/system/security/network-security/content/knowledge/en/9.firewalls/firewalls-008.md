# Rule matching in firewalls: how traffic is matched to policies

In the **Firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, *rule matching* is the process by which a firewall compares packet or network flow attributes against policy conditions to decide whether to **allow, deny, log, forward to further inspection**, or execute another configured action. Understanding this mechanism helps build layered network defenses, segment trust zones, protect VPN and cloud access, and explain why a connection was permitted or blocked.

When an application fails to reach a server, asking "Is the port open?" is rarely sufficient. A firewall may simultaneously evaluate **traffic direction, network zones, source and destination addresses, protocol, ports, connection state, identity**, schedule, and rule order. Addresses observed at a checkpoint may also have changed due to NAT, proxies, or VPN tunnels.

After this lesson, you will be able to:

- Distinguish *match condition*, *action*, *rule priority*, *default policy*, and *connection state*.
- Predict allow/deny outcomes for traffic traversing an ordered list of rules.
- Explain how NAT, routing, zones/interfaces, IPv4/IPv6, and stateful inspection affect rule matching.
- Identify overlapping, *shadowed*, overly broad, or unreachable rules.
- Design test scenarios and read logs/counters to verify the firewall enforces the intended policy.

## 1. What makes up a firewall rule?

Fundamentally, a rule describes a set of traffic matching conditions and how to handle traffic when those conditions hold.

~~~text
IF traffic matches (source, destination, protocol, port, direction, ...)
THEN apply action (ALLOW / DENY / REJECT / LOG / INSPECT / ...)
~~~

Conceptual policy example:

~~~text
Source      : Application zone (APP)
Destination : DB server 10.20.30.10
Protocol    : TCP
Dest port   : 5432
Direction   : APP -> DATA
Action      : ALLOW
Condition   : Approved API workloads only
~~~

This rule must be translated into syntax and conditions that the **specific firewall actually supports**. If the product supports only subnet objects, a requirement like "approved API workloads only" may need another mechanism such as workload identity, microsegmentation, or host firewalls to achieve the desired precision.

### 1.1. Fields commonly used for matching

| Field | Interpretation | Examples and caveats |
| --- | --- | --- |
| **Source IP / subnet** | Source address or network observed at the filtering point | 10.20.10.0/24; may already be NATed |
| **Destination IP / subnet** | Destination address or network observed at the filtering point | 10.20.30.10/32; may be a private address post-DNAT |
| **L3 protocol / address family** | IPv4 or IPv6; sometimes specific IP protocol checks | An IPv4-only rule does not protect IPv6 |
| **L4 protocol** | TCP, UDP, or other protocol types | TCP/443 and UDP/443 are distinct traffic types |
| **Source port** | Source port; usually a client ephemeral port | 51842; do not assume clients use one fixed range |
| **Destination port** | Target service port | TCP/443, UDP/53, TCP/5432 |
| **ICMP type/code** | Distinguishes ICMP message types | Echo Request, Destination Unreachable, Packet Too Big |
| **Ingress/egress interface, zone, direction** | Packet path and trust zones at the firewall | WAN → DMZ, APP → DATA |
| **Connection state** | New packet, tracked flow, related, or anomalous | NEW, ESTABLISHED, RELATED, INVALID in certain systems |
| **Identity, tag, application, URL, schedule** | Extended conditions on firewalls with those features | VPN user groups, cloud tags, DPI-identified apps |

A common **5-tuple** identifying a flow is:

~~~text
(source IP, source port, destination IP, destination port, protocol)

(10.20.10.25, 51842, 10.20.30.10, 5432, TCP)
~~~

However, **the 5-tuple alone is not enough to determine the final rule**: you must also know which device the packet traverses, which direction/zone, at which stage policy runs, flow state, and address translations.

### 1.2. Matching source port vs. destination port

In a typical TCP connection, the client uses an **ephemeral source port** to contact the **service's destination port**:

~~~text
Client 10.20.10.25:51842  --->  DB 10.20.30.10:5432
              source port                 destination port
~~~

To permit the client to reach the DB, a rule typically matches **destination port = 5432** on the initiating packet. Do not mistakenly write "source port = 5432," which would match return packets or unintended traffic instead. On stateful firewalls, return packets are handled via established flow state; on stateless filters, return paths require separate design.

Port numbers are only **service hints**, not proof of application content. Another process can listen on TCP/443; an ordinary L3/L4 firewall does not verify valid HTTPS.

## 2. Processing steps before a rule is selected

Rule matching does not occur in isolation from the datapath. A packet can be dropped in pre-policy checks, routed around the firewall, or enter a different policy than expected.

~~~mermaid
flowchart TD
    A["Packet enters interface / zone"] --> B{"Preliminary checks valid?\n(route, anti-spoof, validity...)"}
    B -- "No" --> X["Drop or handle per device"]
    B -- "Yes" --> C["Determine direction, zone, and NAT context"]
    C --> D{"Tracked flow / matching stateful entry?"}
    D -- "Yes" --> E["Handle per matching state/policy"]
    D -- "No or requires evaluation" --> F["Evaluate rules in applicable policy"]
    F --> G{"Matching rule found?"}
    G -- "Yes" --> H["Execute rule action"]
    G -- "No" --> I["Apply default action"]
    E --> J["Continue processing and forward if permitted"]
    H --> J
    I --> J
~~~

This diagram shows **analytical flow**, not a universal pipeline across all products. In practice, NAT, routing, state inspection, anti-spoofing, and policy can occur at different hooks or stages. Some firewalls evaluate multiple rule layers such as ingress, egress, forward, security, application, or global policies, so final verdicts reflect multiple stages.

To analyze a packet accurately, verify:

1. Does the packet actually **traverse the firewall**, or is it routed directly, taking an alternate path, or dropped earlier?
2. On which **interface/zone** and in which direction is the packet observed?
3. Are the evaluated addresses and ports **pre-NAT or post-NAT**?
4. Is this a **flow-initiating packet** or part of a connection already known to connection tracking?
5. Which **policy/chain** governs the traffic, and how is ordering evaluated?
6. Which specific rule matched, and do logs, counters, or traces prove it?

## 3. Order and precedence: first match, default action, and variants

### 3.1. The first-match model

In many **ordered** ACLs and firewall policies, the device evaluates from higher priority to lower priority; **the first matching rule** determines the action for the packet or session under that model.

Suppose a device uses *first-match, top-down* evaluation and all conditions apply to **new flows** in the same policy:

| Order | Source | Destination | Dest protocol/port | Action | Meaning |
| --- | --- | --- | --- | --- | --- |
| 10 | 10.20.50.0/24 (GUEST) | 10.20.30.10 (DB) | TCP/5432 | DENY + LOG | Guests cannot reach DB |
| 20 | 10.20.10.0/24 (APP) | 10.20.30.10 (DB) | TCP/5432 | ALLOW | APP can reach DB |
| 30 | 10.20.99.0/24 (ADMIN) | 10.20.10.10 (WEB) | TCP/22 | ALLOW | SSH admin from designated zone |
| 40 | Any | 10.20.10.10 (WEB) | TCP/443 | ALLOW | Users access HTTPS over TCP |
| 50 | Any | 10.20.30.10 (DB) | Any | DENY + LOG | Block remaining DB access |
| 90 | Any | Any | Any | DENY | Illustrative default policy |

Assumptions: the policy attachment correctly reflects zones/paths, addresses represent what the policy **actually sees**, and the device permits return packets for allowed sessions via stateful tracking. Numbers 10, 20, 30 are **illustrative order numbers**: some platforms prioritize lower numbers first, while others differ.

Test several flows:

| Connection-initiating packet | Matching sequence | Verdict |
| --- | --- | --- |
| 10.20.10.25:51842 → 10.20.30.10:5432 TCP | Rule 10 misses source; **rule 20 matches** | ALLOW |
| 10.20.50.8:53000 → 10.20.30.10:5432 TCP | **Rule 10 matches first** | DENY + LOG |
| 10.20.60.7:53001 → 10.20.30.10:5432 TCP | Misses 10/20; **rule 50 matches** | DENY + LOG |
| 10.20.99.8:51000 → 10.20.10.10:22 TCP | **Rule 30 matches** | ALLOW |
| 198.51.100.18:52000 → 10.20.10.10:443 TCP | **Rule 40 matches** if internal dest IP is evaluated post-DNAT | ALLOW |
| 10.20.50.8:53002 → 10.20.10.10:22 TCP | No specific rule matches; **rule 90** | DENY |

Tracing rules against a **concrete packet scenario** works better than reading lines in isolation. Even on TCP/443, a packet from Internet to WEB and one from WEB to Internet have different sources, destinations, directions, and states; they do not necessarily hit the same rule.

### 3.2. When a specific rule is shadowed

Consider two rules evaluated in the same first-match policy:

~~~text
10  ALLOW  src=any             dst=10.20.30.10  tcp/5432
20  DENY   src=10.20.50.0/24  dst=10.20.30.10  tcp/5432
~~~

Every packet matching rule 20 **also matches rule 10 before it**. Rule 20 is completely *shadowed* and never decides an outcome in this context. This is dangerous because the config appears to block guests while live traffic is still permitted.

The fix depends on **policy intent**: if only APP should reach the DB, replace rule 10 with an APP allowlist while keeping the DB deny; if GUEST must be blocked ahead of a broader allow rule, place the GUEST deny first. There is no universal rule that "DENY always goes before ALLOW" across every platform or use case.

Beyond *shadowing*, distinguish:

- **Overlap:** two rules share intersecting traffic sets; the earlier rule handles part of the later rule's scope.
- **Redundancy:** removing a rule leaves policy outcomes unchanged within the considered scope.
- **Conflict:** two rules specify opposing actions on overlapping traffic; precedence determines the live result.
- **Unreachable rule:** a rule that can never be evaluated due to an unused chain/zone, impossible condition, or full coverage by earlier rules.

A rule with zero hit counters **is not necessarily shadowed**: traffic may not have occurred yet, counters may have been reset, or the rule handles an infrequent branch.

### 3.3. Not every firewall uses first-match

Evaluation semantics must come from the documentation and config of the **actual platform**:

| Model | Typical decision method | What to verify |
| --- | --- | --- |
| **Ordered first-match** | Stops or decides on the first matching rule in the policy | Evaluation direction, rule order, chain/jump semantics, special rules |
| **Numeric priority policy** | A priority field orders evaluation | Whether lower or higher numbers win; global/group overrides |
| **Additive allowlist** | Multiple allow rules combine into the permitted traffic set | Whether explicit deny exists; whether another policy layer still blocks |
| **Multi-tier policy** | Decisions pass through distinct SGs/ACLs/host firewalls or chains | Which control runs first and whether traffic must pass all layers |
| **Application-aware / NGFW** | May require app/user identification or deeper inspection | How provisional or fallback rules behave before app ID completes |

For example, cloud **security groups** in several providers operate as additive *allow rules* without explicit denies inside the group, whereas **network ACLs** on the same platform evaluate numbered rules sequentially and statelessly. Never transfer one product's precedence rules mechanically to another.

### 3.4. Implicit deny and default action

When no rule matches, the outcome depends on the policy/chain's **default action**. Under least privilege, many designs use **default deny**, forcing new connections to be explicitly permitted. Other systems default to allow in certain directions, zones, or profiles; inspect configuration rather than guessing.

*DENY/DROP* typically discards packets silently without direct replies. *REJECT* can send a refusal such as TCP RST or an appropriate ICMP error depending on protocol and device. Whether a client sees **timeout** or **connection refused** is a clue, **not definitive proof** of which rule matched.

## 4. Stateful vs. stateless: direct impact on rule matching

### 4.1. Stateless: evaluating each packet independently

A **stateless** filter typically relies solely on each packet's headers and attributes. If a rule permits client → server without an appropriate rule for server → client, return packets can be blocked.

Example:

~~~text
Client 10.20.10.25:51842 -> Server 10.20.30.10:5432 : TCP SYN
Server 10.20.30.10:5432 -> Client 10.20.10.25:51842 : TCP SYN+ACK
~~~

Both packets reverse source/destination IPs and ports. With stateless filtering, return rules must be tightly scoped by direction, packet flags/types, and valid port ranges; a broad "allow high ports" rule can create unintended exposure.

### 4.2. Stateful: tracking flow state

A **stateful** firewall typically maintains a connection table (*connection tracking/conntrack*), linking reply packets to approved sessions. Common conceptual states:

| Conceptual state | Meaning | Handling considerations |
| --- | --- | --- |
| **NEW** | Packet initiating a flow not yet confirmed/recorded as active | Match against connection-initiation rules by source, dest, service |
| **ESTABLISHED** | Packet belonging to a recorded flow; exact labeling depends on engine | Typically permitted to continue per session policy |
| **RELATED** | Traffic linked to an existing flow via a supported tracking mechanism | Permit only when required and helpers/inspection are trustworthy |
| **INVALID** | Packet inconsistent with known state or unclassifiable validly | Commonly blocked/logged per policy |

These labels reflect the conventions of **certain conntrack engines**, not standard TCP states. TCP defines SYN-SENT, ESTABLISHED, FIN-WAIT, TIME-WAIT, and so on with its own semantics; a firewall may use a different internal state representation.

**UDP** has no SYN/ACK/FIN handshake like TCP. A stateful firewall can create temporary state upon seeing an outbound datagram and match returning datagrams by tuple and timeout. This **does not mean UDP inherently provides reliable connections**.

Common points of confusion:

- **Permitting a new connection** does not guarantee all replies get through: asymmetric routing, state timeouts, broken NAT, or downstream device policies can still interfere.
- **Modifying a rule** while a session is open does not always terminate that session immediately. Behavior depends on platform, *session re-evaluation* settings, and state flushing.
- **State tables are finite:** heavy traffic, DDoS, or long timeouts can exhaust connection tracking capacity.
- **A LOG rule** does not always record every packet; many platforms log on session start, session end, denial, or sampling.

## 5. NAT, routing, and zones can alter match conditions

### 5.1. DNAT and pre-/post-translation destination addresses

Suppose an Internet user accesses public HTTPS:

~~~text
Client: 198.51.100.18:52000
Public VIP: 203.0.113.20:443
DNAT -> Private WEB: 10.20.10.10:443
~~~

If security policy is evaluated **post-DNAT**, the destination your rule must match may be **10.20.10.10**. If the product evaluates rules against **pre-NAT addresses**, the object to match may be **203.0.113.20**. Systems also differ in whether NAT rules, security rules, logs, and session tables show original or translated addresses.

**You cannot infer NAT and filtering order from one universal rule for all firewalls.** Study the vendor's packet flow, determine which stage evaluates policy, and inspect session logs.

### 5.2. SNAT, VPNs, and proxies alter the source

An internal client reaching the Internet may have its **source IP** rewritten by SNAT. Remote VPN users may appear with VPN pool IPs rather than their original Wi-Fi/ISP addresses. When a proxy opens a new connection to a backend on a client's behalf, the backend sees the proxy's IP, while original client identity resides only in conditionally trusted application headers.

Thus, when designing a rule for "remote employees reaching servers," confirm which firewall sees **pre-/post-NAT or post-VPN-decryption source IPs** and whether that IP reliably maps to trusted accounts/devices.

### 5.3. Routing, zones, and asymmetric paths

Firewalls may bind policies by *from-zone → to-zone*, ingress/egress interface, or hook type such as *input*, *forward*, *output*. If a packet enters an unexpected interface, it may hit **a different rule** or miss the intended policy altogether.

~~~text
Traffic sent via:    APP -> Firewall A -> DATA
Replies return via:  DATA -> Firewall B -> APP
~~~

If Firewall B lacks state for the session established through Firewall A, return packets may be rejected as invalid. With HA or multi-path topologies, design **path symmetry, state synchronization**, or suitable routing and test failover.

Another pitfall: missing routes or non-listening hosts can cause connection failures **before concluding a firewall blocked anything**.

## 6. Special match conditions and practical limits

### 6.1. IPv4, IPv6, ICMP, and packet fragmentation

- **IPv4 and IPv6** may use separate tables or policies. Configuring IPv4 rules alone does not block services reachable over IPv6.
- **ICMP/ICMPv6** serve many types/codes for diagnostics and normal network operation. Blocking all ICMP breaks Path MTU Discovery; IPv6 also relies on specific ICMPv6 messages to function properly.
- **Packet fragmentation** can leave non-initial fragments without TCP/UDP port headers. L4 matching depends on how the firewall reassembles fragments, tracks fragment state, and enforces fragment policy.
- **IPv6 headers and extensions** can affect upper-layer protocol identification. Policies should account for how the product handles unusual extension chains.

### 6.2. FQDNs, dynamic objects, and shifting workload IPs

Rules using domain names, FQDN objects, IP sets, or cloud tags are convenient for services whose IPs change, provided you verify:

- How, how often, and at what TTL the device refreshes addresses when DNS records change?
- Are multi-record A/AAAA responses, CDNs, or shared IPs handled accurately?
- Does the rule match the **connection IP**, or can it inspect **domain names in application traffic**?
- If DNS, the identity provider, or cloud APIs fail, does the rule retain stale addresses or fail differently?

**An FQDN rule does not equal domain-level application identification or authorization.** Also distinguish standard DNS queries from DoH/DoT and account for HTTPS encryption hiding metadata.

### 6.3. Application, user, and TLS inspection

Next-generation firewalls may evaluate user identity, app signatures, URL categories, or TLS metadata. These conditions may require **several initial packets** of a flow before classification finishes; pre- and post-classification behavior varies by vendor. Encrypted TLS/QUIC restricts payload visibility unless decryption is configured.

Never use `application=HTTPS` as an unconditional substitute for IP/port scoping and server authentication. Conversely, merely opening TCP/443 **does not prove** traffic is valid HTTPS. When the threat model requires data or identity assurance, combine TLS, certificate validation, authN/authZ, and application defenses.

### 6.4. Ordering among policy, logging, IPS, and exceptions

On some devices, a flow **ALLOWED** by the firewall rule can still be blocked by IPS, application policy, or DoS protection. A `LOG` rule may also be an auxiliary action that does not alter allow/deny. Depending on the platform, exceptions or global policies can override local verdicts.

Distinguish three outcomes:

- **Rule match:** which conditions matched?
- **Policy verdict:** allow, deny, reject, or pass to another chain/engine?
- **Final forwarding outcome:** is the packet actually forwarded, NATed/routed, and answered by the service?

These three outcomes are related, **not always identical**.

## 7. Designing effective rules from threat models and least privilege

Good rules start from **legitimate business flows** and boundaries needing protection. Suppose the architecture is:

~~~mermaid
flowchart LR
    I["Internet"] --> F["Firewall / Edge"]
    F --> W["WEB 10.20.10.10"]
    W -->|TCP 5432| D[("DB 10.20.30.10")]
    M["ADMIN 10.20.99.0/24"] --> F
    G["GUEST 10.20.50.0/24"] --> F
    F -. "Flow logs" .-> S["SIEM / Monitoring"]
~~~

Sample *security requirements*:

1. Internet reaches **WEB only on TCP/443** via controlled VIP and DNAT.
2. Only **required** web/API workloads can contact **DB on TCP/5432**; never grant the entire internal network DB access.
3. SSH to WEB is allowed only from the authenticated **management zone**; remote admin access must traverse approved VPN/ZTNA.
4. GUEST cannot directly reach APP, DATA, or MANAGEMENT.
5. Denials at critical boundaries must be logged per policy, with alerting where appropriate.

From these, define a rule record:

~~~yaml
rule_id: FW-APP-DB-01
description: "Allow approved API workloads to the database"
from_zone: APP
to_zone: DATA
source: "Approved API workload group"
destination: "DB service 10.20.30.10"
protocol: TCP
destination_port: 5432
action: ALLOW
log: "Session start/end according to platform policy"
owner: "Network/Platform"
justification: "API requires database connectivity"
review_trigger: "Service, workload identity or DB topology changes"
~~~

This is a **policy specification example**, not a config ready to paste onto an appliance. If the firewall lacks workload-identity support, document the breadth of the IP/subnet actually used, add host policies or identity controls, and record residual risk.

### Principles to avoid overly broad rules

- **Specific sources/destinations:** prefer defined services or networks; minimize Any–Any.
- **Specific ports/protocols:** open only needed TCP or UDP; avoid Any protocol without justification and evidence.
- **Proper direction:** users accessing an app do not automatically permit the app to initiate reverse connections to users.
- **Authentication and authorization:** firewall-permitted connections must still be authenticated and authorized by the target service/app.
- **Clear boundaries:** separate guest, user, app, data, and management; curb lateral movement if one zone is compromised.
- **Time limits and ownership:** temporary rules require expiration dates, tickets, approvers, and owners.
- **Observability:** log according to risk, monitor policy hits, and tune volume to prevent log storms.

## 8. Verifying rule matching with logs, counters, and packet captures

**Never treat configuration alone as sufficient proof.** Test both **permitted** and **blocked** flows, then correlate rule hits with actual connection results.

### 8.1. Test suite for the example

Assuming the first-match policy from Section 3 is active as intended:

| Test | New flow | Expected | Evidence to collect |
| --- | --- | --- | --- |
| **P1** | APP 10.20.10.25 → DB 10.20.30.10 TCP/5432 | ALLOW (rule 20) | Session and rule 20 hit counter; DB listening, connection succeeds |
| **N1** | GUEST 10.20.50.8 → DB TCP/5432 | DENY (rule 10) | Rule 10 deny log; DB receives no valid connection |
| **N2** | USER 10.20.60.7 → DB TCP/5432 | DENY (rule 50) | Rule 50 deny log; confirm path traverses firewall |
| **P2** | ADMIN 10.20.99.8 → WEB TCP/22 | ALLOW (rule 30) | Rule hit and SSH response from listening service |
| **P3** | Internet 198.51.100.18 → public VIP TCP/443 | ALLOW if DNAT & security rule align | NAT/session log, rule hit, TCP/TLS handshake |
| **N3** | GUEST 10.20.50.8 → WEB TCP/22 | DENY (rule 90) | Default deny or matching deny log |
| **N4** | Unapproved APP → DB TCP/5432 | DENY in **workload-tightened** policy | Log from new policy; confirm no overly broad subnet allow |
| **R1** | DB reply to allowed TCP session | Permitted by state if stateful | Session table and symmetric/synced return path |

**Testing conditions:** execute only against authorized hosts, networks, and addresses; disruptive rule tests belong in staging or change windows with rollback. Addresses `198.51.100.0/24` and `203.0.113.0/24` are documentation ranges, not live public hosts to probe.

### 8.2. Observing from Linux and managed appliances

In an authorized Linux environment, useful **read-only state** commands include:

~~~bash
# View listening TCP services on the destination host.
ss -lnt

# Check the route the host uses toward the destination.
ip route get 10.20.30.10

# List nftables policy if using nftables; may require elevated privileges.
sudo nft -a list ruleset

# Observe selected packets of APP -> DB; capture only on authorized systems.
sudo tcpdump -ni any -c 30 'host 10.20.30.10 and tcp port 5432'

# View state table if Linux has conntrack tools installed.
sudo conntrack -L
~~~

`nft` does not cover every deployment; systems may use `iptables`, dedicated appliances, or cloud APIs. Captures can contain sensitive data; stay within collection scope and protect captured files. Do not equate "no packet seen on host" with "firewall dropped it": the packet may never have reached that path.

Firewalls typically offer these evidence sources:

- **Traffic/session logs:** timestamp, source/dest IPs and ports, protocol, interface/zone, session ID, policy ID, action.
- **NAT translations/sessions:** original and translated addresses where applicable, avoiding pre-/post-NAT rule confusion.
- **Hit counters:** which rule matched; note reset intervals and granularity.
- **Packet trace/policy simulator:** walks processing stages to reveal the deciding rule and drop point.
- **Routing/state tables:** verify paths and active session tracking.

Logs may show pre-NAT source IPs, post-NAT IPs, or partial fields depending on product. Verify **the exact meaning of each column** before editing rules based on logs.

### 8.3. Root-cause workflow when packets are blocked or leak through

~~~mermaid
flowchart TD
    A["Specify exact 5-tuple, direction, and timestamp"] --> B{"Did packet reach firewall?"}
    B -- "Unclear / No" --> C["Check DNS, routing, endpoint, captures"]
    B -- "Yes" --> D["Identify ingress/egress zone, NAT, policy"]
    D --> E{"Existing session / return packet?"}
    E -- "Yes" --> F["Check conntrack, timeouts, asymmetric paths"]
    E -- "No" --> G["Check rule order, objects, default action"]
    F --> H["Correlate policy ID, hit counters, logs/traces"]
    G --> H
    H --> I["Check IPS/L7, routing, TLS, and target service"]
    I --> J["Apply controlled fix and retest"]
~~~

Common observations and interpretations:

| Observation | Possibilities to verify | Premature conclusion to avoid |
| --- | --- | --- |
| Client retransmits SYN, no SYN+ACK | Firewall/ACL, routing, dead service, broken return path | "The firewall definitely blocked it" |
| TCP RST returned | Service refused, proxy/firewall reject, or middlebox reset | "Deny rule caused the RST" |
| Firewall logs ALLOW yet app times out | Downstream hop, return path, NAT, service, TLS, L7 inspection | "The whole network is open" |
| New rule has zero hits | Traffic never reached policy, wrong interface/zone, earlier shadowing rule, existing session | "The rule is broken" |
| Traffic still passes after allow→deny change | Existing session, wrong policy edited, bypass route, uncommitted config | "The device ignores deny rules" |
| UDP receives no reply | Target ignores it, filtered, session/NAT timeout, or silent app | "The UDP port is definitely closed" |

### 8.4. Analysis scenario: "DENY exists, yet guest still reaches the DB"

Suppose an admin sees a **DENY GUEST → DB TCP/5432** rule, yet guest tests still connect. A sound workflow:

1. Confirm the actual guest source IP, DB IP/port, and whether traffic traverses that exact firewall.
2. Open session logs/traces to see **which policy ID actually matched** and whether NAT/proxies altered addresses.
3. Check whether an earlier, broader **ALLOW rule** covers guest; if so, the deny rule is *shadowed*.
4. Check for **pre-existing sessions** opened before the policy change, conntrack state, and rule commit timing.
5. Check IPv6 paths, interfaces/zones, and possible bypass routes.
6. After identifying root cause, fix under change control; retest both guest blocked **and** legitimate APP still working.

Simply inserting another DENY without checking priority and packet path may leave the hole open.

## 9. Rule change management to prevent security gaps and outages

A new rule can accidentally widen attack surface or break DNS, monitoring, backups, management access, and return paths. Follow a clear lifecycle:

1. **Request:** document business goal, threat mitigated, source/dest, protocol/port, direction, duration, and owner.
2. **Impact analysis:** review existing policy, NAT, routes, rule shadowing, IPv4/IPv6, and legitimate dependencies.
3. **Design:** prefer specific sources/destinations, least privilege, clear comments, and stable IDs.
4. **Review:** assess necessity, obtain app/network team sign-off, safeguard admin access and rollback plans.
5. **Deploy:** insert into the exact policy at the proper priority; monitor active sessions and have failure recovery ready.
6. **Verify:** run positive/negative tests, check sessions/hits/logs, and ensure critical paths remain intact.
7. **Operate:** audit unused/overly broad rules, review exceptions, expire temporary rules, and re-verify on system changes.

Before deleting a rule, confirm it is truly unused via flow inventories, logs over a representative period, and service owner confirmation. Zero hits during a brief check do not prove a rule is obsolete.

### Reviewer checklist

| Question | Expected evidence |
| --- | --- |
| Which valid flow or threat control does the rule serve? | Ticket, flow diagram, threat ID, and justification |
| Are source/destination/port/direction exact? | Sample 5-tuple, topology, IP/identity objects |
| Is the rule placed in the right policy and priority? | Policy trace, rule ID, active running config |
| Does it overlap or shadow other rules? | Review of preceding/following rules and test outcomes |
| Were NAT, state, routing, and IPv6 considered? | NAT logs, session table, route/zone map, per-family tests |
| What happens when valid vs. unauthorized services connect? | Positive/negative test results and logs |
| Who owns it and when is it reviewed? | Owner, expiry/review trigger, rollback plan |

## 10. Common misconceptions

1. **"Port 443 open means safe HTTPS."** TCP/443 is only an L4 condition; TLS, certificate validation, and app security remain required.
2. **"A DENY rule anywhere in the list blocks traffic."** In first-match policies, an earlier broad ALLOW shadows a later DENY.
3. **"IPv4 rules automatically cover IPv6."** Address families and their policies must be configured explicitly.
4. **"An ALLOW client → server rule allows all replies."** Only true with proper stateful processing and return paths; stateless filters need explicit return handling.
5. **"Connection failure means the firewall blocked it."** DNS, routes, host firewalls, services, TLS, and IPS can also cause failures.
6. **"Enabling NAT provides a firewall."** NAT translates addresses/ports and does not replace allow/deny policies or authentication.
7. **"Zero hits means the rule is useless."** Traffic may simply not have occurred during observation or sessions never reached that policy.
8. **"Raising rule priority always fixes the issue."** You must understand intent, match point, overlaps, and effects on other flows.
9. **"Changing a rule immediately kills old sessions."** Stateful sessions may persist depending on how the appliance handles policy updates.
10. **"A firewall alone sufficiently protects data."** Firewalls constrain connectivity; authorization, authentication, encryption, and app monitoring remain essential.

## 11. Practice exercises and reference answers

**Exercise 1 – Predicting rule outcomes:** A first-match policy evaluates three rules top-down:

~~~text
10 ALLOW  10.20.10.0/24 -> 10.20.30.10  TCP/5432
20 DENY   10.20.10.25/32 -> 10.20.30.10 TCP/5432
90 DENY   any -> any
~~~

Question: How is a new connection from 10.20.10.25 to DB TCP/5432 handled? What must change to block only that host while allowing other APP hosts?

**Answer:** Rule 10 matches first, resulting in **ALLOW**. Rule 20 is shadowed for that traffic. Either place the `/32` deny before the `/24` allow, or use a granular allowlist containing only authorized sources; test both allowed and denied cases.

**Exercise 2 – Return packets:** Client 10.20.10.25:51842 opens TCP to 10.20.30.10:5432. On a stateless firewall with only a client → DB rule, will responses pass automatically?

**Answer:** Not guaranteed. Reply packets from 10.20.30.10:5432 to 10.20.10.25:51842 have a reversed tuple and may require explicit return conditions. On a stateful firewall, replies can match the approved session if the state table and path align.

**Exercise 3 – NAT:** A request to 203.0.113.20:443 is DNATed to 10.20.10.10:443. A rule matches only destination 203.0.113.20, yet policy runs post-DNAT. What happens?

**Answer:** The rule may **fail to match** because at that stage the destination address is already 10.20.10.10. Check the product's NAT/policy pipeline, adjust the object or enforcement point, and verify via packet trace or NAT/session logs.

**Exercise 4 – Segmentation:** GUEST cannot reach DB while APP can reach DB. Propose at least three verification tests.

**Suggested answer:** (1) Valid APP → DB TCP/5432 **ALLOW**; (2) GUEST → DB TCP/5432 **DENY**; (3) USER or unapproved workload → DB TCP/5432 **DENY**. Each test must confirm the path traverses the firewall and verify logs/rule hits; optionally add IPv6, workload IP changes, and return-traffic checks.

## 12. Key takeaways

**Rule matching** compares **actual traffic at the exact evaluation point** against **the active policy**. Accurately explaining outcomes requires combining multiple facts: *source/destination IP, protocol/port, direction/zone, NAT, connection state, precedence order, default action, and traffic path*.

A well-engineered firewall is more than an ALLOW/DENY list on paper. Policy must reflect network segmentation and threat models, enforce least privilege, and integrate with connection authentication and IDS/IPS/DNS/VPN/cloud monitoring as appropriate. **Final behavior must be proven through positive/negative tests, logs, and live state**, backed by clear rule ownership to maintain and review policies as systems evolve.
