# Inspecting Rule Order, Match Counters, and Default Policies

## Learning Objectives

In the **Firewall and Policies** chapter of the **NETWORK_TROUBLESHOOTING** module, incidents like "we added an allow rule but still cannot connect," "the rule counter is 0," "we disabled the deny rule but requests still time out," or "IPv4 works while IPv6 fails" often stem from reading the **wrong rule processing order**, the **wrong counter observation point**, or the **wrong default policy**. Finding a plausibly named rule does not prove real packets ever traversed that rule.

This lesson builds a workflow for inspecting firewalls by **specific flow, specific direction, and specific observation point**, connected to diagnostics across DNS → IP/routing → TCP/UDP → TLS → HTTP. Learners will use effective configurations, packet/byte counters, conntrack, logs, and packet captures to verify hypotheses before proposing configuration changes.

After this lesson, you can:

1. Describe **rule match**, **verdict**, **chain**, **hook**, **priority**, **stateful inspection**, and **default policy**.
2. Trace the processing path of packets entering **INPUT**, traversing **FORWARD**, or originating from the host **OUTPUT**; determine the effect of **DNAT/SNAT**.
3. Distinguish the **first terminal verdict** model inside a chain from **multiple base chains** in nftables, cloud firewall policies, and Kubernetes NetworkPolicy.
4. Read **packet/byte counters** at two timestamps; explain why a zero, increasing, or unchanged counter still requires verification.
5. Distinguish **DROP**, **REJECT**, **ACCEPT**, **LOG**, **JUMP/RETURN**, and **end-of-chain default policy**.
6. Detect **shadowed rules**, mismatches against post-DNAT addresses, wrong interfaces/zones/directions, IPv4/IPv6 mismatches, and rules in namespaces or devices that do not handle the actual traffic.
7. Use **read-only** commands on Linux and bounded packet capture tools; interpret Windows/cloud/Kubernetes results within proper scope.
8. Write evidence-backed reports citing the **exact 5-tuple, connection state, timestamp, chain, and rule**, without disabling firewalls or altering policies by guesswork.

> **Principle:** A rule appearing in configuration **does not mean** that rule executed; a rule counter of 0 **does not mean** no packets arrived; an ACCEPT **is not necessarily the final decision across every firewall layer**. First establish the path and where packets actually arrive.

## 1. Read the Exact Flow: Which Packet Is the Firewall Evaluating?

For TCP/UDP over IPv4, a flow can be described by its **5-tuple**:

~~~text
(protocol, source IP, source port, destination IP, destination port)

TCP request example:
(tcp, 10.10.1.25, 51514, 10.20.0.8, 8443)

Forward direction:
10.10.1.25:51514  --TCP SYN--> 10.20.0.8:8443

Return direction:
10.20.0.8:8443 --TCP SYN-ACK--> 10.10.1.25:51514
~~~

When checking an allow/deny rule, record:

- Protocol: **TCP, UDP, ICMP, ICMPv6**, or another protocol.
- **Actual source/destination IP:port at the moment the firewall matches**.
- **Ingress/egress interface**, zone, VRF, network namespace, VLAN, tunnel, or cloud subnet.
- Direction: **client → server** or **server → client**; with stateful policies, the return direction may be handled via conntrack.
- **UTC timestamp** and a specific packet/attempt such as a TCP SYN or DNS query.
- Which **device**, table/chain, and **IPv4/IPv6 family** the rule belongs to.

You cannot infer "the firewall allowed HTTPS" just from seeing TCP port 443 in a rule. Packets might be arriving at **port 8443 post-DNAT**, using IPv6, traversing another interface, or already DROPPED at an upstream device.

### 1.1. A Request Can Traverse Multiple Policy Enforcement Points

~~~text
Client
  |
  | Host outbound firewall / VPN policy
  v
Edge firewall / cloud subnet ACL
  |
  | DNAT/SNAT at gateway, if present
  v
Host firewall on service
  |
  | Container / Kubernetes CNI / eBPF policy
  v
Application listener
  |
  | TLS, HTTP, gRPC, authentication / WAF policy
  v
Response
~~~

An ACCEPT rule at the edge firewall **does not prove** the host firewall, security group, CNI policy, WAF, or application also ACCEPTs. Components have **different semantics and enforcement points**: a WAF may return HTTP 403; an L3/L4 firewall may DROP SYN; a reverse proxy may return HTTP 502 after an upstream connection failure.

**Documentation address examples:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are illustrative ranges only; they are not real production targets.

## 2. Chains, Rules, Matches, Verdicts, and Policies

A firewall using a rule-chain model may execute as follows:

~~~text
Packet enters a hook/chain
   |
   v
Rule 1: Match?
   | no -> Rule 2
   | yes -> target/verdict or additional action
   |
Rule 2: Match?
   | no -> Rule 3
   | yes -> target/verdict or additional action
   |
...
   |
   v
End of chain -> policy / RETURN / continue to next chain
~~~

Core terms:

| Term | Meaning | What to Verify |
| --- | --- | --- |
| **Match** | Conditions on address, port, protocol, interface, state, mark, etc. | Do the **real packet's** fields satisfy every condition? |
| **Rule** | Conditions and action/verdict at a given position | Position, priority, handle, configuration source |
| **Chain** | Set of rules evaluated in a context | Built-in/base chain or user-defined chain? |
| **Hook** | Point in the network stack where processing occurs | INPUT, FORWARD, OUTPUT, PREROUTING, POSTROUTING... |
| **Priority** | Order among hooks/base chains when applied | Same chain or multiple base chains? |
| **ACCEPT** | Allows traffic within the scope of the evaluated verdict | Can another chain/hook/device still DROP it? |
| **DROP** | Discards packet, usually without sending a direct reply | Source of DROP and counters/logs? |
| **REJECT** | Denies packet, may return ICMP error/TCP reset per policy | May look different from a silent timeout |
| **LOG** | Logs when matched | LOG is usually **not** a pass/drop terminal verdict |
| **JUMP/RETURN** | Branches to another chain and returns per engine semantics | Is there a terminal verdict in the called chain? |
| **Default policy** | Decision when no rule terminates processing within the chain | Actual policy on the exact base/built-in chain |

Not all firewalls follow a **sequential scan stopping at the first matching rule**. When interpreting rules, know the **engine and policy model**: iptables, nftables, zone-based appliances, cloud security groups, network ACLs, Kubernetes NetworkPolicy, Windows Defender Firewall, service mesh, or WAF.

## 3. Rule Order in iptables: Terminal Verdicts and Shadowed Rules

In a standard **iptables chain**, rules are evaluated **in order**. When a packet matches a **terminating verdict like ACCEPT/DROP/REJECT**, evaluation of subsequent rules **within that chain** stops per verdict semantics. Non-terminating targets like LOG can log and continue evaluation; JUMP/RETURN alter traversal flow.

### 3.1. Example of a Shadowed Rule

**Illustrative INPUT policy table**, not commands to apply:

| Order | Match | Action | Notes |
| ---: | --- | --- | --- |
| 1 | `ctstate=ESTABLISHED,RELATED` | ACCEPT | Permits packets belonging to matching tracked flows |
| 2 | `src=10.10.1.0/24, tcp dport=22` | ACCEPT | Includes `10.10.1.55` |
| 3 | `src=10.10.1.55, tcp dport=22` | DROP | May **never see a matching new SYN** because rule 2 already ACCEPTED |
| 4 | `tcp dport=22` | LOG | Logs if packet reaches this position |
| Policy | No prior verdict matched | DROP | Applies only after traversing the relevant chain |

Suppose a new SYN from `10.10.1.55:52000` to `10.20.0.8:22` enters the INPUT chain:

1. Rule 1 does not match because a new flow is not yet ESTABLISHED/RELATED.
2. Rule 2 matches subnet `10.10.1.0/24` and port 22, and ACCEPTs.
3. Rule 3 DROP **is not evaluated**.
4. Rule 4 LOG and default DROP **are not evaluated** for this packet.

When checking for shadowed rules, compare **all actual match conditions**, not just two IP addresses. An earlier rule may restrict interface, ctstate, mark, IPv4 family, or protocol, changing the outcome.

### 3.2. Why LOG Does Not Block Packets

A LOG rule normally records metadata and lets the packet continue to subsequent rules. For example:

~~~text
Rule 1: tcp dport=443 LOG prefix="fw-observe"
Rule 2: src=10.10.1.25 tcp dport=443 ACCEPT
Rule 3: tcp dport=443 DROP
Policy: DROP
~~~

A packet from `10.10.1.25` to 443 can **increment rule 1's counter** and **increment rule 2's counter**. A packet from another address to 443 can **increment rule 1's counter** and **rule 3's counter**. Therefore, **the sum of packet counters across rules can exceed physical packet counts**, so you cannot add all rule counters together as total unique traffic.

### 3.3. JUMP and RETURN Affect Execution Order

~~~text
INPUT rule 1 -> JUMP to WEB_RULES
    WEB_RULES rule 1 -> match trusted client -> ACCEPT
    WEB_RULES rule 2 -> LOG
    WEB_RULES end -> RETURN
INPUT rule 2 -> deny source 10.10.1.55 -> DROP
INPUT policy -> DROP
~~~

If `WEB_RULES` ACCEPTs, subsequent rules in `INPUT` are skipped for that packet. If `WEB_RULES` hits `RETURN`, the packet returns right after the `JUMP` in `INPUT` and may be DROPPED. A **user-defined chain** in iptables does not have a base policy like built-in chains; understand how `RETURN` flows back to the caller chain.

**Never infer a verdict just by spotting a final rule.** Trace through the **entire control flow**, including sub-chains, `RETURN`, and built-in policy.

## 4. Nftables: Order Within a Chain, Priority Across Base Chains, and Limits of ACCEPT

In **nftables**, rules are also evaluated sequentially within a chain via expressions/verdicts, but there can be **multiple base chains attached to the same netfilter hook with different priorities**. An **ACCEPT in one base chain** does not necessarily prevent another base chain at that hook or a subsequent hook from **DROPPING** the packet. Conversely, DROP immediately halts packet processing in the evaluated pipeline.

**Logical illustration**, not to be applied to a host:

~~~text
Base chain A: hook forward, priority -10, policy accept
  Rule A1: ip saddr 10.10.1.25 counter accept

Base chain B: hook forward, priority 0, policy drop
  Rule B1: ip daddr 10.20.0.8 tcp dport 8443 counter drop

Flow:
10.10.1.25 -> 10.20.0.8:8443

A1 may ACCEPT in A and increment counter A1.
When the packet reaches B, B1 can still DROP it.
~~~

**Key takeaway:** "The allow rule counter increased" **does not guarantee an end-to-end allow** in nftables when other chains/hooks retain DROP authority. Always inspect **table, family, chain, hook, priority, policy, and all related chains**.

### 4.1. Priority and Same-Priority Chains

Numerically lower priority values (e.g., `-10`) are generally evaluated before higher priority values (e.g., `0`) on the same hook under nftables rules. If there are **multiple base chains on the same hook with the same priority**, do not rely on a specific relative order between them as a stable design guarantee; consult documentation/design and avoid writing rules that depend on ambiguous ordering.

### 4.2. Base Chain Policy and Rule Counters

Hypothetical chain configuration:

~~~nft
# SYNTAX ILLUSTRATION ONLY; DO NOT RUN TO MODIFY A FIREWALL.
table inet firewall_demo {
  chain input {
    type filter hook input priority filter; policy drop;
    ct state established,related counter accept
    iifname "lo" counter accept
    ip saddr 10.10.1.0/24 tcp dport 22 counter accept
    counter log prefix "fw-demo-unmatched "
    # End of chain: policy drop
  }
}
~~~

In this example:

- The policy is **DROP** when the chain finishes without a terminating verdict.
- The final `counter log` rule records packets not matching prior allow rules; it **does not ACCEPT**.
- A new TCP SYN to an unpermitted port can be counted at the final log rule and then hit the DROP policy.
- Return packets belonging to ESTABLISHED/RELATED can ACCEPT early at rule 1, so they do not increment the final log counter.
- Policy packet counts do not always appear like an ordinary **rule counter**; to measure unmatched traffic, check the engine's actual counter/logging mechanism.

**Nftables only increments counters when an explicit `counter` statement or appropriate telemetry is present.** Do not assume every nft rule exposes packet/byte counters. Never add counters or enable tracing on production if that constitutes an unapproved configuration change.

### 4.3. Table Family Also Matters

A rule in `table ip` applies only to IPv4; `table ip6` applies to IPv6; `table inet` can handle both IPv4 and IPv6 in appropriate contexts. With an `ip saddr` rule inside an `inet` table, that match is IPv4-only; IPv6 traffic requires an IPv6 expression such as `ip6 saddr`.

If a hostname has both A and AAAA records, clients may use IPv6 even when you are reading **only the IPv4 table**. Record the connection's actual IP and family before inspecting counters.

## 5. Default Policy: When No Rule Issues a Terminating Verdict

**Default policy** is the behavior of a base/built-in chain when traversal completes without a terminating verdict under engine rules. In iptables filter, the built-in chains are typically **INPUT**, **FORWARD**, and **OUTPUT**; nftables sets policy on each base chain.

### 5.1. Reasoning with a DROP Policy

~~~text
INPUT policy DROP
  1. ctstate ESTABLISHED,RELATED -> ACCEPT
  2. lo -> ACCEPT
  3. src 10.10.1.0/24, tcp dport 22 -> ACCEPT

Packet: TCP SYN from 10.20.0.25:50100 to host:443
Does not match 1, 2, 3.
=> End of INPUT chain -> policy DROP.
~~~

You do not need an explicit rule stating `tcp dport 443 DROP` for the packet to be blocked: the **default policy may be the cause**. However, when diagnosing, confirm the packet **actually reached that chain**, rather than being DROPPED earlier or ACCEPTED in another chain/scope.

### 5.2. INPUT, FORWARD, and OUTPUT Are Not Interchangeable

| Packet | Path on a Typical Linux Host Firewall | Filter Chain to Inspect |
| --- | --- | --- |
| From client to service running **directly on the gateway** | Ingress → local delivery | **INPUT** |
| From client passing **through the gateway** to backend | Ingress → route → egress | **FORWARD** |
| Originated by the **gateway itself** to upstream | Local process → egress | **OUTPUT** |
| Reply to a socket on the gateway itself | Ingress → local delivery | **INPUT**, usually stateful |
| Reply forwarded through the gateway between two hosts | Forwarding between interfaces | **FORWARD**, usually stateful |

An ACCEPT rule in INPUT **does not save** a packet forwarded through FORWARD. A FORWARD ACCEPT rule **does not open a listening port on the gateway itself**. If services run in containers/namespaces, the path can be more complex depending on bridges, CNI, DNAT, and offload; inspect the actual datapath.

### 5.3. An ACCEPT Policy Still Does Not Guarantee the App Works

A packet can be ACCEPTED by a host chain, yet the server may still:

- Have no process **LISTENING** on the exact IP:port; TCP may return RST.
- Be DROPPED at a **cloud security group/ACL**, intermediate firewall, or CNI.
- Have wrong **routing / asymmetric return path**.
- Fail TLS certificate/ALPN/mTLS checks after TCP connect.
- Receive HTTP 401/403/429/503 from the application, API gateway, or WAF.

**Bounded conclusion:** "Chain X passed the packet per counter/capture" differs from "the service successfully processed the request."

## 6. Stateful Firewalls: ESTABLISHED/RELATED Can Keep New Rules from Being Evaluated

Stateful firewalls typically use **conntrack** to match packets to existing flows. Many configurations accept `ct state established,related` near the top of a chain to allow return traffic and established sessions.

### 6.1. An Old Session Is Not Like a New Session

~~~text
INPUT:
  1. ctstate ESTABLISHED,RELATED -> ACCEPT
  2. src 10.10.1.25 tcp dport 8443 -> DROP
  3. tcp dport 8443 -> ACCEPT
Policy: DROP
~~~

If a TCP connection from `10.10.1.25` **is already ESTABLISHED and tracked by conntrack**, subsequent packets can be ACCEPTED at rule 1 **before** rule 2 is evaluated. When the client opens **a new TCP connection**, SYN can match rule 2 and be DROPPED.

Thus, after a rule change, if "old sessions keep working while new connections fail," that can be valid stateful behavior rather than proof rule 2 does not work.

### 6.2. INVALID, RELATED, and UNTRACKED

| State / Concept | General Meaning | Caution |
| --- | --- | --- |
| NEW | New flow or conntrack sees session-initiating traffic per protocol | Does not guarantee TCP handshake completed |
| ESTABLISHED | Conntrack has seen bidirectional communication per its logic | Does not prove TLS/HTTP succeeded |
| RELATED | Packet linked to another session, e.g., some ICMP errors in context | Must verify helper/connection context |
| INVALID | Cannot be matched or is invalid per conntrack | Not every INVALID packet proves an attack |
| UNTRACKED | Traffic intentionally untracked or outside active tracking scope | Do not apply ESTABLISHED/RELATED assumptions |

If a rule uses `ctstate` or `ct state`, record what state the real flow is in **on that device**. NAT mappings, timeouts, asymmetric routing, offload, and conntrack zones can make state differ from the investigator's expectation.

### 6.3. Do Not Delete State to Force a New Rule Immediately

Flushing conntrack or firewall state tables can disrupt large numbers of active connections. Never run `conntrack -F`, delete sessions, or restart the firewall as an initial "measurement." To verify a new rule, prefer **an authorized new test connection**, controlled and timestamped; if modifying state is strictly required, ensure an owner, impact assessment, and rollback plan exist.

## 7. DNAT/SNAT Change Match Conditions by Hook

A common mistake is writing rules with **pre-NAT** addresses/ports while the chain evaluates **post-NAT** values.

### 7.1. Example: DNAT VIP:443 → Backend:8443

Suppose:

~~~text
Client:     198.51.100.77:53000
Public VIP: 203.0.113.10:443
DNAT ->     10.20.0.8:8443
Gateway:    Linux router G
~~~

In a common Linux/netfilter forwarded traffic path:

~~~text
WAN ingress:
  src=198.51.100.77:53000 -> dst=203.0.113.10:443

PREROUTING DNAT:
  dst becomes 10.20.0.8:8443

Routing decision:
  route to backend 10.20.0.8

Filter FORWARD:
  src=198.51.100.77:53000 -> dst=10.20.0.8:8443

LAN egress:
  src=198.51.100.77:53000 -> dst=10.20.0.8:8443
~~~

If filter FORWARD only allows `dst=203.0.113.10:443` using a **current destination** match, the rule may **fail to match** because the packet was already DNATed to `10.20.0.8:8443`. That does not mean NAT failed.

### 7.2. Original Destination Can Be Queried Separately

Some engines support matching the **original destination in conntrack** in a post-DNAT chain, though this requires exact syntax and understanding its complexity/cost. Never assume a normal `ip daddr VIP` rule matches the original destination after DNAT.

### 7.3. SNAT Usually Applies Near Egress

For forwarded IPv4 traffic in standard netfilter, SNAT/MASQUERADE typically runs in **POSTROUTING** after routing and filter FORWARD, so an earlier FORWARD filter may still see the **private source**, whereas a WAN egress capture sees the public source. Depending on bridges, tunnels, XDP/TC, NAT offload, or L7 proxies, observation points vary.

**Do not infer hook timing solely from interface names.** Combine routes, NAT/conntrack mappings, chain paths, and pre/post-NAT captures when authorized.

### 7.4. The Return Path Must Also Traverse the Right Stateful Device

A forward rule may match and increment its counter, yet SYN-ACK from the backend **takes a different path**, lacking conntrack state on the return firewall. The client still times out. Verify **return route, reverse NAT mapping, HA state sync, and reverse cloud ACLs** before concluding an allow rule had no effect.

## 8. Match Counters: Packets, Bytes, and Time Windows

Counters typically track at least **packet counts** and **byte counts** matching a rule or dedicated counter object. These numbers **do not equal application request counts**:

- One TCP request can generate many packets: handshake, ACKs, retransmissions, and keepalives are all packets.
- One UDP datagram can undergo IP fragmentation; counting depends on hook, observation point, and implementation.
- A LOG rule that continues evaluation can count the same packet as a subsequent ACCEPT/DROP rule.
- Two rules in different chains/hooks can both count **the same packet**.
- Counters normally accumulate since rule creation/reset/reload, **not just since the incident began**.

### 8.1. Use Deltas, Not Absolute Values

Take two snapshots of the same rule over a fixed interval:

~~~text
T1 = 02:10:00 UTC
Rule A packets = 14,000
Rule A bytes   = 9,800,000

T2 = 02:10:30 UTC
Rule A packets = 14,120
Rule A bytes   = 9,914,000

30-second delta:
packets = 120
bytes   = 114,000
rate ≈ 4 packets/s
~~~

**What this proves:** Rule A's counter increased by 120 packets in the 30-second window. **What it does NOT prove:** that all 120 packets came from **one client** if the rule matches a broad subnet, that the backend received them, or that packet loss is 0.

If rules were reloaded, counters reset, overflowed, or tables/chains recreated during the interval, subtraction is meaningless. Record config hashes/versions/changes if available.

### 8.2. Zero Counter: Competing Hypotheses

| Hypothesis | Low-Impact Check |
| --- | --- |
| Packets **never reached the device** | Ingress capture, upstream hop logs/metrics, routing |
| Traffic takes a **different interface/zone** | Verify routes/policy routing/VRF, ingress metadata |
| Reading **IPv4 rule while flow is IPv6** | Record actual remote IP, A/AAAA, rule address family |
| Rule is in **INPUT instead of FORWARD**, or vice versa | Identify local delivery vs. forwarding path |
| Rule is **shadowed by an earlier ACCEPT/DROP rule** | Check order, ct state, counters of earlier rules |
| Packet matches **post-NAT** IP/port, not pre-NAT | Read DNAT/SNAT mapping and hook |
| Rule matches **NEW** only, while flow is ESTABLISHED | Open an authorized new test connection, check conntrack |
| Rule is in an **unused namespace/zone/table** | Verify dataplane and effective configuration |
| Counter not configured, reset, or read wrong rule | Check counter statement, rule handle/version |
| **Hardware/software flow offload** bypasses some paths after setup | Inspect system offload counters/telemetry |
| Capture command ran at wrong time / lacked target traffic | Attach UTC time, request ID, run one bounded test |
| Packet capture dropped packets or filter too narrow | Check capture stats, filter syntax, another vantage |

**Never glance at a 0-packet rule and say "nobody is accessing it."** That is only the reading of **one counter in one scope**.

### 8.3. Increasing Counter: What Remains Unknown?

An increasing ACCEPT counter shows packets matched **at that rule**, but you still do not know:

- Whether they belonged to the failing flow or another flow.
- Whether another base chain, host firewall, or cloud ACL dropped them afterward.
- Whether routing to the backend is valid.
- Whether a TCP listener is open.
- Whether TLS certificate/ALPN validation succeeds.
- Whether the HTTP/gRPC application returns a valid response.

An increasing DROP counter likewise shows **the rule matched/dropped some packets**, not necessarily the ones tied to the user's error. Correlate exact **source/destination, timestamp, protocol, and counter delta**.

## 9. Log Rules, Rate Limits, and Observing When Logs Are Absent

Firewall logs help link packets to rules or actions, but are often rate-limited, sampled, or disabled due to cost.

### 9.1. Why Missing Logs Do Not Prove ACCEPT

- The rule may lack a LOG target/expression.
- The firewall may log only **part** of traffic via rate limiting or sampling.
- Logs may belong to a **different chain/device**, or the log shipper has latency or ingestion errors.
- DROP may occur at an earlier rule before the log rule.
- A default DROP policy may not have separate logging configured.
- Hardware/fast paths may bypass standard logging paths.
- Packets may never reach the device or may hit a different family/namespace.

**Never enable logging for every packet on a heavily loaded gateway**: it can spike CPU/disk/volume and expose IPs/ports/metadata. When needed, enable logging only with narrow scope, time bounds, sampling/rate limits, and approval.

### 9.2. DROP and REJECT Have Different Symptoms

- **DROP** is typically silent; client TCP SYNs may retransmit and eventually time out.
- **REJECT** can send TCP RST or an ICMP error per rule/implementation, causing the client to fail faster.
- **TCP RST** can also be generated by a non-listening application, a middlebox, or a TCP stack; do not automatically attribute it to a firewall REJECT.
- **ICMP administratively prohibited** can come from a firewall/router; verify the true source and chain/device.

An HTTP **403** status is typically an application/proxy/WAF response after the HTTP path worked; it is not default proof that an L3/L4 firewall issued REJECT. An HTTP **504** from a gateway also does not by itself identify any DROP rule.

## 10. Other Policy Models: Do Not Blindly Apply “First Match Wins”

### 10.1. Stateful Additive Cloud Security Groups

Some cloud providers offer **stateful** security groups whose allow rules are **aggregated** on a resource. There is not necessarily a **linear allow/deny sequence** like an iptables chain. A flow can be permitted by **any matching allow rule** in the applied policy set, while return traffic is handled by the stateful mechanism per policy.

**Verify per cloud provider and product type**: security groups, virtual firewalls, and service firewalls may not share identical rules. Do not assume "rule 10 is shadowed by rule 2" in a union-of-allows model.

### 10.2. Ordered/Stateless Cloud Network ACLs

Many subnet-level Network ACLs have **rule numbers/priorities, first-match evaluation, and default deny**, and can be **stateless**, meaning policies are needed for both forward and return paths. If outbound SYN is permitted while **return SYN-ACK to an ephemeral destination port** is DROPPED by the reverse ACL, the TCP handshake still fails.

**Do not confuse** stateful security groups with stateless network ACLs. Check effective documentation for the specific cloud, rule order, inbound/outbound directions, protocol, ephemeral port range, and exact subnet associations.

### 10.3. Kubernetes NetworkPolicy

In Kubernetes, standard **NetworkPolicy** applies to Pods by namespace and labels. Policies selecting the same Pod are **combined additively across allow rules** for any isolated direction; this is **not a sequential first-match allow/deny list** ordered by object name.

Key items to check:

- Which Pods are **actually selected** by selectors/namespace labels.
- Which direction—**Ingress** or **Egress**—is isolated.
- How other NetworkPolicies selecting the Pod **expand the permitted traffic set**.
- Whether the CNI/dataplane **enforces NetworkPolicy** and any custom extensions.
- Service IP, Pod IP, DNS egress, kube-proxy/NAT, and actual traffic source at the match point.
- If traffic must clear both source Pod egress and destination Pod ingress, verify **both ends** under isolation rules.

Never use YAML ordering or NetworkPolicy creation order to assume "the last allow rule wins." Some CNIs add extended policies with deny/priority; read **that specific product's semantics** without mixing them with standard NetworkPolicy.

### 10.4. Windows Defender Firewall and Zone-Based Appliances

Windows Firewall evaluates rules by **profiles (Domain/Private/Public), direction, program/service, address, port, and action**, with its own precedence rules—do not copy iptables ordering logic directly. Firewall appliances may use **zones, security policy sequences, pre/post rules, implicit deny, session tables, and fast paths**. Inspect **effective policy**, rule hit counters, and logs for the exact product/version.

**Common denominator across platforms:** establish **flow → enforcement point → effective policy → logged action → actual wire/application outcome**.

## 11. Reading Rules and Counters on Linux Without Modifying Configuration

The following commands are **read-only**. Root privileges are usually needed to read rules/counters. Never run edit commands, flush/reset counters, or change production policies during observation.

### 11.1. Check IPs, Routes, and Interfaces First

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Current interfaces and addresses.
ip -br address

# Path this host will choose to the illustrative server.
ip route get 10.20.0.8

# If checking return path, run on the authorized destination host:
# ip route get <CLIENT_IP>

# Packet/error counters on relevant interface.
ip -s link show dev eth0
~~~

These commands inspect the **current host/namespace**. With VRFs, policy routing, containers, or overlays, `ip route get` in the default namespace may differ from the real packet path. Record source address, ingress interface, fwmark/VRF if routing mechanisms depend on them.

### 11.2. iptables: Reading Order, Policy, Packet/Byte Counters

~~~bash
# Read filter INPUT chain, rule numbers, exact packet/byte counters.
sudo iptables -t filter -L INPUT -n -v -x --line-numbers

# Forwarding through router/gateway.
sudo iptables -t filter -L FORWARD -n -v -x --line-numbers

# Syntax form and execution order of rules.
sudo iptables -t filter -S INPUT
sudo iptables -t filter -S FORWARD

# Read NAT table only to understand post-DNAT/SNAT addresses/ports.
sudo iptables -t nat -S

# IPv6 uses its own tool/family if ip6tables is active.
sudo ip6tables -t filter -L INPUT -n -v -x --line-numbers
~~~

Explanation:

- `-n` avoids DNS/service name resolution when printing, keeping IPs/ports clear.
- `-v` displays stats/extra conditions; `-x` prints exact unrounded integers.
- `--line-numbers` shows position in the chain at **read time**; if rules change, line numbers shift.
- A header like `Chain INPUT (policy DROP 17 packets, 1020 bytes)` reflects the built-in chain's policy/counter per implementation, **not** an ACCEPT/DROP rule from which all host drops can be deduced.
- `iptables -S` shows match/target structure clearly where `-L` summarizes details.
- `iptables` may be the legacy backend or an nftables compatibility frontend; check the real dataplane/config before concluding.

**Never run** `iptables -Z` (zero counters), `-F` (flush), `-P` (change policy), `-A/-I/-D` (add/delete rules), or `iptables-save` to a new file in this lesson. If a read command lacks privileges, do not escalate privileges outside policy.

### 11.3. nftables: Viewing Base Chains, Hooks, Priorities, Handles

~~~bash
# Requires real table/chain names; these names are illustrative only.
sudo nft -a list chain inet filter input
sudo nft -a list chain inet filter forward

# If full config inspection is needed and authorized, this command
# can produce large output containing sensitive data:
# sudo nft -a list ruleset
~~~

`-a` prints **handles** to identify rules more reliably than snapshot line numbers. Focus on **table family, chain type, hook, priority, policy, expressions, and counters**.

If the system lacks `inet filter input` or `inet filter forward`, the command reports not found: that may simply mean **different table/chain names**, not proof of an empty firewall. Never create new tables just to run a check.

### 11.4. Reading Conntrack by Flow If Available

~~~bash
# May require conntrack-tools and read privileges on the right gateway.
sudo conntrack -L -p tcp --orig-src 10.10.1.25 --orig-dst 10.20.0.8
~~~

Syntax/filters may vary by version. Inspect **original/reply tuples, TCP state, timeouts, and NAT mappings**; output reflects the state of the **inspected device/namespace**, not the whole network. Missing an entry can mean wrong namespace/zone, offload, timeout, wrong filter, or the flow never arrived.

**Never delete conntrack** to test whether counters increment. Since an ESTABLISHED flow can match an early rule ACCEPT, testing a deny rule for NEW requires an **authorized new test connection** without disrupting user sessions.

## 12. Windows: Viewing Profiles and Effective Rules by Direction

On Windows, do not project iptables ordering onto Windows Defender Firewall. Read **active profile, direction, and rules/actions**:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Domain/Private/Public profiles and default actions.
Get-NetFirewallProfile |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Which profile each interface belongs to.
Get-NetConnectionProfile |
  Select-Object InterfaceAlias, NetworkCategory, IPv4Connectivity, IPv6Connectivity

# Filter enabled inbound rules; output can be large.
Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True |
  Select-Object DisplayName, Action, Profile, Direction

# TCP listener: is an actual process listening on the target port?
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

This reflects the **running Windows machine**. Combine rules with **port/address/application/service filters**, not just `DisplayName`. Inspect filters for an identified rule using `Get-NetFirewallPortFilter`, `Get-NetFirewallAddressFilter`, and `Get-NetFirewallApplicationFilter` per permissions and policy. Never disable firewall profiles to "prove" connectivity works.

**Note:** Windows has rule precedence and multiple policy sources (local, Group Policy, MDM...). Use **effective policy** rather than isolated config files; seeing an allow rule listed does not prove the flow is not blocked by another effective policy.

## 13. Two-Sided Packet Capture Helps Pinpoint DROP Locations

If counters/logs do not explain the issue, run short captures at **exact hops**, when authorized.

Example investigating TCP from client `10.10.1.25` to backend `10.20.0.8:8443`:

~~~bash
# Bounded to 15 seconds or 150 packets, 128-byte snaplen.
# Replace interface/IP/port with values verified in your environment.
sudo timeout 15 tcpdump -ni eth0 -c 150 -s 128 \
  'tcp and host 10.10.1.25 and host 10.20.0.8'
~~~

If the firewall is a router:

- Capture **ingress** to see if packets arrive at the device.
- Capture **egress** to see if packets were forwarded out the interface.
- Correlate **conntrack, rule counter deltas, firewall logs, and routes** in the same window.
- If DNAT/SNAT alters addresses/ports, use appropriate filters **on each side** rather than filtering a post-NAT interface with a pre-NAT 5-tuple.
- If ingress capture sees SYN while egress does not, **do not immediately conclude firewall DROP**; routing failures, other policies, queues, capture loss, or offload remain possible.

### 13.1. Result Reading Matrix

| Ingress Capture | Matching DROP/REJECT Counter | Egress Capture | Initial Interpretation |
| --- | --- | --- | --- |
| SYN present | Increments in window, matching tuple | No SYN | Supports rule/policy drop on device if data is complete |
| No SYN | Does not increment | No SYN | Packet may not have arrived or capture/filter is wrong |
| SYN present | ACCEPT counter increments | SYN on egress | This hop shows forwarding evidence; check next hop / return path |
| SYN present | ACCEPT counter increments | No egress seen | Possible other chain/hook, routing, offload, or wrong capture |
| SYN present | No relevant counter found | No egress seen | Identify dataplane, hook, policy, and counter instrumentation |
| SYN present | No DROP seen | SYN-ACK enters ingress, does not exit LAN | Suspect return direction/state/policy or reverse NAT path |

A single pcap cannot determine which router dropped a packet. Paired captures must synchronize **UTC clocks**, and record interface, direction, VLAN/NAT point, tool-reported dropped packets, and filter used. For TLS/HTTP2, unencrypted pcaps may show only TCP/TLS records without readable HTTP request/stream payloads; do not infer from that the firewall blocked the application.

### 13.2. SYN Without SYN-ACK Does Not Prove Firewall Involvement

If the client repeats TCP SYN and times out, competing possibilities include:

- Firewall DROP on the forward path.
- Server has no return route or replies are DROPPED by a return-path firewall.
- Listener down / backlog overload / host TCP stack failing to respond in time.
- Wrong routing/NAT/VRF/overlay.
- Packet capture on wrong interface or capture drops.
- An intermediate device resetting/blackholing traffic.

To distinguish them, check the **last point seeing SYN**, whether the server receives it, whether the server emits SYN-ACK, which device handles the return path, and policies in both directions. **Never change allow rules on intuition** before knowing which hop stops the packet.

## 14. Reading Counters at Three Levels: Interface, Rule, Application

These metrics have distinct units and scopes:

| Level | Example Data | What You Can State | What You Cannot State |
| --- | --- | --- | --- |
| Interface | RX/TX packets, drops/errors | Traffic/errors on NIC or interface | Which firewall rule dropped |
| Firewall rule | Rule packets/bytes | Packets matching rule within counter scope | That the app received the request |
| Transport/conntrack | TCP state, SYN/retrans/timeout | Flow state at measurement point | That TLS/HTTP succeeded |
| Application | HTTP status, gRPC code, access log | How far the handler/gateway processed | That packets traversed every hop via one specific path |

If interface RX rises while the rule counter stays flat, packets may **not match the criteria**, never reach that hook, be handled earlier, or hit an offloaded dataplane. If an ACCEPT rule increments while the server logs no request, **routes, host firewalls, TLS, or the application** still need checking.

### 14.1. TCP Return Direction and Firewall State

Client→server TCP SYN and server→client SYN-ACK **have reversed sources/destinations**. A stateless egress policy may allow outbound 443 yet block inbound replies to **client ephemeral ports** without a return rule. With stateful policies, the return direction can be ACCEPTED via conntrack ESTABLISHED. Explicitly record whether the inspected system is **stateful or stateless**.

### 14.2. ICMP and Path MTU Discovery

Certain ICMP errors support routing/PMTU, especially **ICMPv6 Packet Too Big** for IPv6. Blanket blocking of ICMP/ICMPv6 out of habit can allow TCP handshakes to succeed while large data transfers stall. If symptoms show **small packets work, large packets fail**, inspect MTU, fragmentation, ICMP errors, and protocol-appropriate firewall policies; never assume "just opening TCP/443 is enough for all related traffic."

## 15. Procedure for Inspecting Rule Order, Counters, and Default Policy

### Step 1 — Record Symptoms and a Specific Flow

Record **client/server IP:port, protocol, UTC time, verbatim error, DNS result, interface/VLAN/VRF, NAT/proxy topology**. Pick one authorized test request and minimize retries.

### Step 2 — Identify the Exact Device and Dataplane

Find where traffic **actually flows**: host firewall, router, cloud ACL/security group, Kubernetes CNI, service mesh, or appliance. If the flow does not traverse the device being inspected, observations about its rules are irrelevant.

### Step 3 — Select the Effective Chain/Hook and Policy

- Local server: INPUT/host ingress.
- Forwarded traffic: router FORWARD/hook.
- Gateway local-origin requests: OUTPUT.
- NAT: determine DNAT/SNAT timing and pre/post-translation matching.
- Cloud/Kubernetes: read the **effective policy model**, direction, and resource associations.
- IPv6: inspect corresponding rules/address family.

Record the real default policy: ACCEPT or DROP, implicit deny or allow-only, and where policy attaches.

### Step 4 — Read the Entire Rule Branch Top-to-Bottom

Do not just search for `dport=443`. Check:

1. Does an earlier rule/chain have a terminal ACCEPT/DROP/REJECT?
2. Are there JUMP/RETURN branches, nft base chain priorities, or other policy layers?
3. Does the real packet match address/port/protocol/interface/ct state?
4. Does a broad rule shadow a narrow rule?
5. Which default policy applies if no verdict matches?

### Step 5 — Read Counters Twice, Without Resetting

Record **snapshot T1, T2, delta**, rule name/handle, and config state. If other traffic shares the rule, the delta is only a **rule-level total**, requiring logs/filters/captures. Never use a 0 counter or single snapshot to rule out all hypotheses.

### Step 6 — Correlate Packet Path and Return Path

When needed, take bounded ingress/egress captures in the same window. If forward SYN exists but SYN-ACK does not return, check routes, NAT/conntrack, and return-path policies. If SYN reaches the server and the service emits RST, check the listener/application before claiming a firewall DROP.

### Step 7 — Separate Network from Higher Layers

If TCP succeeds while TLS verify/ALPN/mTLS fails, continue diagnosing TLS. If HTTP returns 403/429/503, inspect WAF/proxy/backend/application logs; do not add TCP/443 allow rules when requests already reached HTTP.

### Step 8 — Record Hypotheses, Falsification Tests, and Controlled Changes

Example: "An IPv4 allow rule does not help because the app uses IPv6." Test: record AAAA/remote IPv6, IPv6 filter policy, and IPv6 trace. If the app actually used IPv4 and the IPv6 path is unused, that hypothesis is not supported.

**Never** disable firewalls, flush rules, reset counters, clear conntrack, or set default ACCEPT in production as a test. If a change is required, secure owner/approval, baseline, canary scope, impact monitoring, and rollback.

## 16. Ten Diagnostic Scenarios with Solutions

### Scenario A — Deny Rule Placed After a Broad Subnet Allow

**Data:**

~~~text
INPUT policy DROP
1. src=10.10.1.0/24 tcp dport=22 ACCEPT
2. src=10.10.1.55 tcp dport=22 DROP
3. tcp dport=22 LOG

Test SYN: 10.10.1.55:53000 -> server:22
Rule 1 counter increments.
Rule 2 counter does not increment.
~~~

**Explanation:** Broader rule 1 ACCEPTED SYN before rule 2 in the same iptables chain. **Verification approach:** check exact match/order/state and ingress capture; if policy correction is needed, use change review to reorder rules properly rather than editing directly on a live SSH host.

### Scenario B — Default DROP, No Explicit Port 8443 DROP Rule

A host INPUT firewall allows SSH, established, and loopback, with **default policy DROP**. New client connections to TCP/8443 time out with no explicit DROP rule for 8443.

**Interpretation:** If packets reach the INPUT chain without matching any allow, **policy DROP** can block them. Verify ingress, conntrack state, chain path, and effective policy; never draw conclusions from a rule listing that omits policy headers.

### Scenario C — DNAT Works, FORWARD Matches Wrong VIP

Gateway DNATs `203.0.113.10:443` to `10.20.0.8:8443`. A FORWARD ACCEPT rule matches only `ip daddr 203.0.113.10 tcp dport 443`. Another FORWARD DROP counter increments.

**Explanation:** In a standard forwarded path, FORWARD sees the post-DNAT destination, so a rule matching the public VIP does not apply. Inspect NAT mappings, exact hooks, and egress captures before proposing a corrected rule match or original-destination matching.

### Scenario D — ACCEPT Counter Increments, Yet Service Remains Unreachable

Nftables base chain A on forward priority `-10` has ACCEPT and increments; base chain B on priority `0` has a DROP rule matching the same traffic.

**Explanation:** ACCEPT in A does not stop B from evaluating per nftables semantics. **Evidence to gather:** all base chains on the hook/priorities, B's DROP counter, and egress capture. Do not call rule A "broken" just because it ACCEPTS while traffic fails to reach the server.

### Scenario E — IPv4 Rule Is Right, Client Uses IPv6

Hostname returns A and AAAA. IPv4 firewall has an ACCEPT TCP/443 rule with zero increments; client chooses IPv6 and fails. Host IPv6 INPUT policy is DROP without a matching allow.

**Explanation:** Wrong **address family** investigated. Measure actual remote IP from the client and IPv6 counters/policies. Do not disable IPv6 system-wide as a hasty workaround; address dual-stack policies by design.

### Scenario F — Existing Connections Work, New Connections Are Denied

Rule 1 accepts ESTABLISHED/RELATED; rule 2 DROPs source `10.10.1.25` for TCP dport 8443. An old TCP connection keeps exchanging data while new test SYNs are DROPPED.

**Explanation:** The old flow hits the stateful priority rule, whereas NEW SYNs reach the deny rule. Test with an authorized new connection, read conntrack and rule order; never flush state in production to "make it visible" without approval.

### Scenario G — Security Group Allows, Subnet ACL Blocks Return

A cloud resource has a stateful security group allowing inbound TCP/443. The stateless subnet ACL permits forward packets to 443 yet blocks **return traffic to the client's ephemeral port**.

**Interpretation:** Security group allows do not guarantee bidirectional ACL passage; check **rule number/priority, inbound/outbound, subnet associations, ephemeral ports, and flow logs**. Do not widen the security group when the block is in the return ACL.

### Scenario H — Kubernetes Pod Selected by Multiple NetworkPolicies

A Pod is selected by NetworkPolicy A allowing TCP/8080 ingress from namespace X, and NetworkPolicy B allowing ingress from namespace Y. A technician claims B "was created later so it overwrites A."

**Explanation:** Under standard NetworkPolicy, allow rules selecting a Pod take effect **additively** for isolated directions. There is no last-rule-wins model by creation order. Inspect labels, namespaces, `policyTypes`, CNI enforcement, and both egress/ingress ends; if using deny/priority extensions, check product-specific semantics.

### Scenario I — Rule Counter Is 0 Because Traffic Uses Another Namespace

An admin checks iptables in the host's default namespace and sees zero packets on the service's ingress rule. The app runs in a container/network namespace or uses an eBPF/hardware-offloaded dataplane.

**Interpretation:** You may be inspecting the **wrong dataplane**; there is no proof traffic missed the host. Inspect interface/VETH/CNI paths, namespaces/zones, host networking, offload telemetry, and appropriate ingress captures. Do not add duplicate rules in the default namespace by guesswork.

### Scenario J — Firewall Does Not DROP, Yet cURL Sees HTTP 403

Client TCP/TLS connects cleanly and sends an HTTP request to an API gateway; the gateway returns HTTP 403 with a request ID and WAF/access policy log. The firewall TCP/443 ACCEPT counter increments.

**Explanation:** The failure is **handled at the HTTP/WAF/application policy layer**, not proof an L3/L4 firewall blocked SYN. Investigate WAF rules, authentication/authorization, client identity, and reverse proxy routes; do not open more ports as a fix.

## 17. Common Reasoning Pitfalls

### 17.1. “Seeing an ACCEPT Rule Means It Applied”

Incorrect. The rule may be shadowed by an earlier terminal verdict, sit in an untraversed chain, match the wrong family/zone, or be bypassed by offload/flow state. Trace paths and counters at the exact timestamp.

### 17.2. “Zero Counter Means Zero Traffic”

Incorrect. Packets may miss the rule due to match criteria/path/wrong dataplane, or counters may not be enabled. Bound conclusions strictly to the **observed rule/counter**.

### 17.3. “Counter Incremented Means No Drops Anywhere Else”

Incorrect. ACCEPT at one point can still be DROPPED by another chain/hook/device; TCP/TLS/HTTP can still fail. Check egress captures and end-to-end outcomes.

### 17.4. “Only the First Matching Rule Decides on Every Firewall”

Incorrect. Models differ across iptables, nftables multi-base chains, additive security groups, ordered ACLs, and additive Kubernetes NetworkPolicies. Always identify the engine.

### 17.5. “A Final Policy DROP Always Has Its Own Counter”

Not always true. Policy counter display varies between iptables and nftables; nftables may require explicit counter statements to measure unmatched traffic. Do not search for a counter rule that isn't there.

### 17.6. “LOG Is a Blocking Action”

Incorrect for standard LOG targets. LOG normally continues evaluation; to know the true verdict, inspect subsequent rules/chains and the default policy.

### 17.7. “No Firewall Log Means Connection Permitted”

Incorrect. Logs may be disabled/rate-limited, or DROP may happen at another hook, default policy, or another device. Use captures/counters/effective config.

### 17.8. “Every DNS Failure Is UDP/53 Blocked”

Not necessarily. It can be DNS SERVFAIL, NXDOMAIN, resolver timeout, routing, TCP fallback, DoT/DoH, or another policy. Record protocol/port and actual responses first.

### 17.9. “Opening TCP/443 Fixes Every HTTPS Error”

Incorrect. TLS handshakes, certificate verification, SNI/ALPN, HTTP status codes, upstream routing, and applications can fail after TCP connect.

### 17.10. “Disabling the Firewall Is a Low-Impact Check”

Incorrect. Disabling/flushing/setting default ACCEPT expands attack surfaces and breaks sessions. Prefer **read commands, counter deltas, logs, narrow captures, and authorized tests**.

## 18. Firewall Rule/Counter/Policy Investigation Report Template

~~~text
Incident ID / collector:
UTC time, incident window, and log timezone:
App/URL/RPC, verbatim error, and scope of impact:
Client IP:port / Server IP:port / protocol / IPv4 or IPv6:
DNS result and actual remote IP used by client:
Firewall device/zone/namespace/VRF/interface measured:
Path client -> gateway -> proxy -> backend:
Host-local INPUT, forwarded FORWARD, or OUTPUT?
Pre/post-NAT: original and translated tuples:
Platform: iptables/nftables/cloud ACL/SG/K8s/Windows/appliance:
Effective table/chain/hook/priority/default policy:
Rule order / chain jumps / return / policy:
Candidate allow/deny rule ID, handle, and full match criteria:
Conntrack state, original/reply tuple, timeout (if applicable):
Counter T1 packets/bytes, timestamp:
Counter T2 packets/bytes, timestamp:
Counter delta and co-matching traffic in window:
LOG event, action, rate-limiting/sampling status:
Ingress capture point/filter/capture drops:
Egress capture point/filter/capture drops:
TCP SYN/SYN-ACK/ACK/RST/ICMP Error (if relevant):
IPv4/IPv6, local listener, routing, and return path:
TLS handshake/HTTP response/gRPC status (if applicable):
Related cloud subnet/SG policy or CNI policy:
Observations E1/E2/E3, sources, and timestamps:
Hypotheses H1/H2; supporting, refuting, and unknown facts:
Low-impact discriminating test, owner, and limitations:
Change (if authorized), baseline, canary, rollback:
Before/after results and bounded conclusion:
~~~

**Example of a verifiable conclusion:**

> During 02:10–02:12 UTC, client `198.51.100.77:53000` sent SYN to VIP `203.0.113.10:443`. Gateway G recorded DNAT to `10.20.0.8:8443`. WAN ingress capture showed SYN; the FORWARD rule allowing `dst=203.0.113.10:443` showed no counter increment, while the DROP rule for `dst=10.20.0.8:8443` incremented within the same window. Evidence supports FORWARD filtering checking post-DNAT destination and the ACCEPT rule matching the wrong destination. Hook, routes, and egress capture must be confirmed before changing policy. **No evidence yet of TLS or backend failure.**

This conclusion **does not claim** all HTTPS flows are blocked; it addresses only one specific flow and measurement point.

## 19. Self-Check Exercises with Answers

### Exercise 1 — Which Rule Decides?

In an iptables INPUT chain:

~~~text
1. src=10.0.0.0/8 tcp dport=22 ACCEPT
2. src=10.1.2.3 tcp dport=22 DROP
Policy DROP
~~~

What verdict will a new TCP SYN from `10.1.2.3` to port 22 hit?

**Answer:** Assuming the same chain and no other rules, rule 1 matches and **ACCEPTs** first; rule 2 DROP is not evaluated. This illustrates a narrow rule shadowed by an earlier broad rule.

### Exercise 2 — Can Default Policy DROP Without an Explicit Deny?

An INPUT chain with policy DROP only allows ESTABLISHED and SSH from an admin subnet. A new TCP SYN to 8443 matches no rules. Result?

**Answer:** If the packet reaches the end of that chain, **policy DROP** applies; no explicit `dport 8443 DROP` is needed. Confirm the exact chain/hook and that the packet actually traversed it.

### Exercise 3 — Counter A Increments and Counter B Increments on the Same Flow

Rule A LOG precedes rule B ACCEPT, and both match a SYN. Is that contradictory?

**Answer:** No. LOG is a non-terminating action; the same packet is counted at both A and B. Never sum rule counters to deduce unique packet counts.

### Exercise 4 — Does ACCEPT in nftables Guarantee Egress?

Base chain A at forward priority -10 ACCEPTS and increments; chain B at priority 0 DROPs. Can the packet still be blocked?

**Answer:** Yes. ACCEPT in A does not prevent chain B at a subsequent matching hook/priority from processing and DROPPING it. Inspect all relevant chains/hooks/priorities and egress captures.

### Exercise 5 — What Does a 0 Counter on an SSH Rule Mean?

An SSH deny rule has a counter of 0 while clients are connecting. Give at least three explanations.

**Answer:** Shadowed by an earlier ACCEPT rule, traffic uses IPv6 while the rule is IPv4, inspecting wrong interface/chain/namespace, existing connections hit ESTABLISHED ACCEPT, wrong post-NAT port filter, counter reset/unconfigured on the rule, or flow offload. Check exact matches, timestamps, and actual paths.

### Exercise 6 — INPUT or FORWARD?

A Linux router DNATs public VIP:443 to private backend:8443. Which filter chain is normally used for forwarded packets after routing?

**Answer:** **FORWARD** in a standard netfilter forwarding path; not the router's INPUT, unless the service runs on the router itself or uses a special local/bridge path.

### Exercise 7 — Which Destination Matches Post-DNAT?

WAN SYN targets `203.0.113.10:443`, DNATed to `10.20.0.8:8443`. In a standard FORWARD filter, which current destination must a rule match?

**Answer:** `10.20.0.8:8443`. To match the original VIP, you need a supported original-destination match mechanism rather than assuming standard destination matching applies.

### Exercise 8 — Old Connections Keep Running After Adding a Deny Rule

ESTABLISHED/RELATED allow sits at the top of the chain; a later deny blocks a source for new connections. Why does an old connection still pass traffic?

**Answer:** Packets of the old flow match ESTABLISHED and ACCEPT before reaching the deny. Test with a controlled new connection; do not flush state tables in production.

### Exercise 9 — Do Security Groups and ACLs Share Ordering?

A stateful additive security group allows HTTPS, while a stateless subnet ACL denies return ephemeral traffic. Can a timeout occur?

**Answer:** Yes. A security group allow does not override a subnet ACL; the return ACL can block SYN-ACK. Read the two policies under **different models** rather than applying ACL first-match logic to security groups.

### Exercise 10 — Is Kubernetes NetworkPolicy Last-Wins?

Two standard NetworkPolicies select the same Pod, allowing ingress from namespaces A and B respectively. Does the newer policy overwrite the older one?

**Answer:** No. Under standard NetworkPolicy, the allow set for an isolated direction is the **union of rules selecting the Pod**. Check selectors, namespaces, `policyTypes`, and CNI; policy extensions may have custom semantics.

### Exercise 11 — IPv4 Is Open, Why Does HTTPS Still Time Out?

Hostname has AAAA and A; the client selects IPv6, while a technician only checks an iptables IPv4 INPUT allow 443 rule. What should be done?

**Answer:** Identify the actual remote IPv6, check IPv6 policies/family, routes, and corresponding captures. Do not assume an IPv4 allow rule opens IPv6.

### Exercise 12 — Is HTTP 403 a Network Firewall DROP?

Client completes valid TLS and receives HTTP 403 with a request ID from the gateway. L3/L4 firewall ACCEPTS TCP/443. Which layer should be prioritized?

**Answer:** HTTP/WAF/auth/application policy; TCP/TLS already reached the HTTP layer during the test. Do not open extra firewall ports by guesswork.

### Exercise 13 — Reading Counter Deltas

A rule shows 8,200 packets at 10:00:00 and 8,290 packets at 10:00:30, with no reload/reset. What are the delta and average rate?

**Answer:** **90 packets in 30 seconds**, averaging **3 packets/s**. Do not label this 90 requests or 90 packets from one flow if the rule has a broad match.

### Exercise 14 — SYN on Ingress Not Seen on Egress

Gateway ingress capture sees SYN, egress does not, and FORWARD counters/routes have not been read yet. Can you immediately conclude firewall DROP?

**Answer:** No. Routing/NAT, another policy, wrong interface, offload, and capture loss remain possible. Check counter deltas on suspected rules and captures in the exact direction/path, correlating timestamps.

## 20. Checklist for Auditing Rule Order and Policies

- [ ] Recorded exact **5-tuple, direction, IPv4/IPv6, UTC time** of the real flow.
- [ ] Identified exact firewall/dataplane, interface, zone, namespace, VRF, and proxy/NAT hops.
- [ ] Determined whether the flow is **INPUT, FORWARD, or OUTPUT** on the relevant Linux host.
- [ ] Distinguished **pre/post-DNAT/SNAT** matching at the inspected hook.
- [ ] Read **rule order, JUMP/RETURN, terminal, and non-terminal actions**.
- [ ] Checked for broad rules shadowing narrow rules; verified conntrack state NEW/ESTABLISHED.
- [ ] For nftables, inspected **base chain hook/priority/policy** and other chains with DROP authority.
- [ ] For cloud/Kubernetes/Windows, applied the **product's effective policy model** instead of assuming first-match.
- [ ] Recorded the **default policy** or implicit deny of the exact target and direction.
- [ ] Read counters at **two timestamps** and checked for resets/reloads, not just a single snapshot.
- [ ] Avoided treating a 0 counter as no traffic or an incremented ACCEPT counter as end-to-end success.
- [ ] Accounted for LOG rate limiting, missing counters, offload, and wrong namespace/family.
- [ ] Checked ingress/egress captures, return routes, reverse NAT mappings, and return-path firewalls when needed.
- [ ] Distinguished TCP DROP/REJECT/RST from TLS alerts, HTTP 403/503, and gRPC statuses.
- [ ] Verified socket listeners and proxy/backend logs before blaming the firewall.
- [ ] Refrained from flushing rules, setting default ACCEPT, disabling firewalls, zeroing counters, or clearing conntrack for quick testing.
- [ ] If rule changes are needed, secured owner, baseline, canary scope, audit trail, and rollback criteria.
- [ ] Bounded conclusions by **flow/hop/time**, stating supporting evidence, falsified hypotheses, and next steps.

**Lesson summary:** to inspect **rule order, match counters, and default policies**, start from the real flow and trace processing through **chains/hooks and policy layers**. In iptables, an earlier verdict can shadow a later rule; in nftables, ACCEPT in one base chain can still be DROPPED in another chain; in cloud/Kubernetes, policy combination rules may not depend on linear ordering at all. **Counter deltas, direction-accurate logs, NAT/conntrack state, and two-sided captures** turn a vague "the firewall blocked it" claim into an evidence-backed conclusion, avoiding arbitrary port opening or disabling firewalls.
