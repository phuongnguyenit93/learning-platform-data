# Inspecting Policy Routing, Custom Routing Tables, and Packet Marking

A server with two Internet links can still send an application's traffic down an unintended path even when the main routing table looks completely valid. A packet going through a VPN may succeed while the return packet comes back over another uplink and is dropped by a firewall. In some cases, application A connects normally while application B fails, even though both call the exact same destination address. Here, the question is not just "where is the default gateway?" but **which policy does the packet belong to, which rule is evaluated first, which routing table is queried, and does the packet actually carry the expected mark?**

This lesson belongs to the **Routing** chapter in the **NETWORK_TROUBLESHOOTING** module. You will investigate policy-based routing (PBR), multiple routing tables, and packet marking primarily on Linux: starting from symptoms, impact scope, and route lookups; continuing to rule priorities, source addresses, ingress interfaces, `fwmark`, `nftables`/`iptables` configs, packets, and logs; and finally verifying forward paths, return paths, TCP, TLS, and HTTP. The guiding mindset is to **measure, correlate, and disprove hypotheses** before modifying any configuration.

## 1. How Do Destination-Based Routing and Policy-Based Routing Differ?

Standard IP routing searches for the best matching route to the **destination address** in a selected table. When multiple routes match, the foundational rule is **longest-prefix match**: a more specific prefix takes priority. PBR adds a layer that **selects a table or routing action** based on other criteria, such as source address, ingress interface, mark value, TOS/DSCP field, or application-bound rules.

On Linux, the **Routing Policy Database (RPDB)** is the set of rules displayed by **`ip rule`**. A rule can look up table 100/200, look up `main`, or execute a terminating action such as `unreachable`. A **routing table** holds routes; a **rule** decides when to use that table. These are two separate components.

| Component | Question to Answer | Example |
| --- | --- | --- |
| Default route | Where does the packet go when the current table has no more specific route? | `0.0.0.0/0 via 10.10.10.1` |
| Custom routing table | Which routes does the selected table provide? | `table 200` has `default via 10.20.20.1` |
| Priority rule | Which condition selects the table and in what order is it evaluated? | `priority 100 fwmark 0x20/0xff lookup 200` |
| Packet mark, `fwmark` | Which internal label was attached to the packet for rules to match? | `mark 0x20` |
| Connection mark | Label stored on connection tracking state to assist subsequent packets | `ct mark 0x20` |
| Return path | Does the receiving side reply along a compatible route/NAT/state? | SYN leaves `eth1` yet SYN-ACK returns on `eth0` |

**Marks are internal system metadata**, not fields transmitted inside IPv4/IPv6 headers on the wire. Seeing a packet in `tcpdump` **does not directly reveal** its `fwmark`. To prove a marking rule matched, inspect rules, counters, appropriate traces, or kernel state, then correlate which interface the packet actually exited.

## 2. Rule Selection Order and Routing Tables on Linux

A simple Linux system might display:

~~~text
$ ip -4 rule show
0:       from all lookup local
100:     from all fwmark 0x20/0xff lookup 200
32766:   from all lookup main
32767:   from all lookup default
~~~

**Lower priority numbers are evaluated first.** The **`local`** table typically handles local and broadcast addresses, the **`main`** table holds standard connected/static/default routes; the table named **`default`** is a separate table, usually empty, and is not synonymous with the `0.0.0.0/0` default route. Common default names and IDs include `local = 255`, `main = 254`, `default = 253`. Real systems can have many extra rules added by VPNs, VRFs, containers, NetworkManager, or network software.

General lookup flow:

~~~mermaid
flowchart TD
    A["Packet / route lookup context"] --> B["RPDB: evaluate rules by ascending priority"]
    B --> C{"Does rule match source,<br/>iif, mark, TOS...? "}
    C -->|No| D["Evaluate next rule"]
    C -->|Yes| E["Look up specified table"]
    E --> F{"Table has usable route?"}
    F -->|Yes| G["Longest-prefix match within table"]
    G --> H["Next hop, source, egress; verify forwarding"]
    F -->|No| D
    D --> I{"More rules?"}
    I -->|Yes| B
    I -->|No| J["No route found / return error"]
~~~

This diagram illustrates the typical flow and does not show every possible rule action. A rule with an **`unreachable`/`prohibit`/`blackhole`** action or an **`unreachable`/`blackhole`** route can terminate lookup with an error or drop. When a table lookup finds no matching route, the system usually falls through to the next rule; **never assume that lacking a default route in a custom table drops all packets**. Inspect the actual rules and route types.

### Common Selectors

| `ip rule` Selector | What Does It Distinguish? | Practical Checkpoints |
| --- | --- | --- |
| **`from`** | Source address/prefix | Does the app's source match the expected IP? |
| **`to`** | Destination address/prefix | Is there a special rule for a service range? |
| **`iif`** | Ingress interface (for forwarded packets) | Did the packet enter on the expected VLAN/tunnel/interface? |
| **`oif`** | Outgoing interface when specifiable, typically local packets/bound devices | Did the application bind an interface? |
| **`fwmark/mask`** | Internal packet mark and bitmask matched | When is the mark set; are value and mask right? |
| **`tos/dsfield`** | Type of Service/DS field | Was QoS/DSCP set or altered along the path? |
| **`uidrange`** | UID of originating process in certain local contexts | Which process sent the packet? Is it running under the expected UID? |

Selectors and behavior depend on kernel/`iproute2` version. On systems with **VRFs**, `l3mdev` rules can also direct lookups to a VRF's table. Do not infer the entire path solely from the `main` table when VPNs, namespaces, or VRFs exist.

### Priority and Prefix Are Two Different Kinds of Precedence

Suppose you have:

~~~text
100:     from 10.20.20.0/24 lookup 200
120:     from all fwmark 0x20/0xff lookup 300
32766:   from all lookup main
~~~

If a packet has source **`10.20.20.10`** and `fwmark` **`0x20`**, rule priority **100** is checked first. If table 200 has a matching route, lookup ends at table 200; `fwmark` rule priority 120 is not used, regardless of whether table 300 contains a more specific destination route. **Longest-prefix match happens inside the selected table**, rather than comparing all prefixes across every table first and picking the longest route.

If table 200 has no matching route and returns "no route," the next rule can be evaluated unless a terminating action is hit. This is crucial when analyzing lookup outputs that seem to "disobey rules."

## 3. Lab Topology: Two Uplinks, One Custom Table

Assume a dual-NIC Linux machine in an authorized lab environment:

~~~text
                           Internet / destination network
                             /          \
                         Gateway A    Gateway B
                        10.10.10.1    10.20.20.1
                             |            |
                       eth0  |            |  eth1
                        10.10.10.10    10.20.20.10
                              \          /
                                Linux Host

Goal:
- Normal packets exit via uplink A (eth0).
- Packets with fwmark 0x20 exit via uplink B (eth1).
- When needed, traffic sourced from 10.20.20.10 also selects B.
~~~

Hypothetical **`main`** table:

~~~text
10.10.10.0/24 dev eth0 proto kernel scope link src 10.10.10.10
10.20.20.0/24 dev eth1 proto kernel scope link src 10.20.20.10
default via 10.10.10.1 dev eth0
~~~

Hypothetical custom table **200**:

~~~text
10.20.20.0/24 dev eth1 scope link src 10.20.20.10
default via 10.20.20.1 dev eth1 src 10.20.20.10
~~~

Hypothetical rules:

~~~text
0:       from all lookup local
100:     from all fwmark 0x20/0xff lookup 200
110:     from 10.20.20.10 lookup 200
32766:   from all lookup main
32767:   from all lookup default
~~~

Expectation: unmarked packets without a special source going to a remote destination consult `main` and select gateway A; packets marked `0x20` consult table 200 and select gateway B. Packets with source `10.20.20.10` also consult table 200 if rule 100 does not match and rule 110 matches. **Do not create a default via B just because interface B is up**: confirm that router B knows the forward path, return path, NAT, and security policies.

In real topologies, consider routes to internal networks/private services as well. If table 200 only has a default route via B, a marked packet destined for a server right inside LAN A could be wrongly diverted to B because rule 100 wins before `main`. Exceptions or specific routes must be designed inside custom tables per business requirements; that is why you must know exactly *which destinations get marked*.

## 4. Read-Only Reconnaissance Commands Before Editing

On Linux, execute inside the **exact network namespace/VRF of the failing process**. The following commands use `iproute2` and are read-only:

~~~bash
date -Is
ip -br link
ip -4 address show
ip -4 rule show
ip -4 route show table main
ip -4 route show table 200
ip -4 route show table all
ip -4 neigh show
~~~

When a custom table shows empty, check whether it has been created/populated or if a different table name/number is used. Table name-to-number mappings may be configured in the `iproute2` directory, such as **`/etc/iproute2/rt_tables`** or your distribution's equivalent config file. There is no need to rename tables for diagnosis.

Check IPv6 as well if the application is dual-stack:

~~~bash
ip -6 rule show
ip -6 route show table all
~~~

Do not assume `ip -4 rule` and `ip -6 rule` are identical: they belong to two address families and can have different selectors, tables, and default gateways. For IPv6 specifically, a **`fe80::/10`** next hop on an interface is normal.

### Querying the Selected Path with `ip route get`

With test destination address **`198.51.100.80`** (documentation-reserved prefix), compare in the same context:

~~~bash
ip -4 route get 198.51.100.80
ip -4 route get 198.51.100.80 mark 0x20
ip -4 route get 198.51.100.80 from 10.20.20.10
ip -4 route get 198.51.100.80 from 10.20.20.10 mark 0x20
~~~

If supported by the system, you can also simulate an ingress selector for forwarded packets:

~~~bash
ip -4 route get 198.51.100.80 from 10.30.30.15 iif eth2
~~~

Note: **`route get` only simulates the lookup decision with the provided parameters**. It does not run packets through `nftables`/`iptables` to mark them like real application traffic. Missing a needed mark, source, `iif`, UID, VRF, or namespace argument can make `route get` output differ from the real path. An output line with **`via, dev, src`** helps form a hypothesis, while packet captures/counters check where packets actually exit.

Also measure next hops and interface status:

~~~bash
ip -s link show dev eth0
ip -s link show dev eth1
ip -4 neigh show to 10.10.10.1 dev eth0
ip -4 neigh show to 10.20.20.1 dev eth1
~~~

Having no usable neighbor mapping on Ethernet can keep packets from leaving the device even when PBR chose the right table. Distinguish **route selection failures** from **ARP/Layer 2 failures or a gateway lacking an onward route**.

## 5. Where Are Packet Marks Created? Packet Mark vs. Connection Mark

`fwmark` (often called **packet mark**, skb mark) is a value attached to a packet inside the OS by the kernel or components like `nftables`/`iptables`, socket options, traffic control, or networking software. Rule **`fwmark 0x20/0xff`** matches bits under mask `0xff`, meaning marks whose low byte is **`0x20`** match; mark `0x120` shares that low byte and can also match. To match an exact full value, check the appropriate mask/rule.

**Connection mark (`ct mark`)** is an attribute on the connection-tracking entry (conntrack), **distinct** from the skb packet mark. Setting `ct mark` alone does not ensure `ip rule fwmark` will match; a rule to **restore/copy from `ct mark` to `meta mark`** at the appropriate hook may be required. Conversely, setting a packet mark on one packet does not automatically save it into conntrack for subsequent packets.

| Mark Type | Stored Where? | Used For? | Common Mistakes |
| --- | --- | --- | --- |
| Packet `fwmark` | Kernel metadata on packet | Select policy rule, QoS, mark-based filtering | Mark set **after** routing decision, or overwritten by another rule |
| Connection mark | Conntrack entry | Maintain consistent classification across packets of a connection | `ct mark` exists, yet forgot to copy/restore to packet mark |
| DSCP/TOS | Field in IP header | QoS classification, some policy routing selectors | Confusing on-the-wire DSCP with internal `fwmark` |
| Socket mark | Socket/application attribute, if supported | Assign policy to an application's connections | Process lacks privileges/binds wrong socket or runs in another namespace |

### Processing Hooks Affecting Route Lookup

For **forwarded** packets, marks used for route selection normally must be set during **`PREROUTING` before the routing decision**. For **locally originated** packets, `nftables` provides chains of type **`route` hook `output`** designed to trigger kernel route re-evaluation when relevant fields, including mark, change. Using a `filter` chain too late can leave marking rules existing without affecting the path as intended.

~~~mermaid
flowchart LR
    A["Forwarded packet<br/>enters interface"] --> B["PREROUTING<br/>classify / set mark"]
    B --> C["Routing policy lookup"]
    C --> D["FORWARD / POSTROUTING"]
    E["Local process creates packet"] --> F["Output processing<br/>mark before / trigger route reevaluation"]
    F --> G["Final route / egress"]
    G --> D
~~~

This is a high-level diagram; exact ordering among Netfilter, TC, conntrack, and routing depends on hook type, priority, kernel version, and application. **Do not assume from a chain name alone that packets were marked before lookup**; verify via counters/traces and actual routes.

## 6. Reading `nftables`, `iptables`, and Counters

The following commands are read-only, require appropriate permissions, and can produce long output:

~~~bash
sudo nft -a list ruleset
sudo iptables -t mangle -S
sudo iptables -t mangle -L -n -v
sudo ip6tables -t mangle -S
~~~

Modern systems commonly use **`nftables`** or the `iptables-nft` compatibility layer. Do not assume `nftables` and `iptables-legacy` share all rules; verify which mechanism is active before concluding a rule is missing.

When reading, ask:

1. **Which rule sets the mark?** Does it match by source subnet, destination IP, protocol/port, UID, interface, or conntrack state?
2. **At which hook and priority does the rule run?** Local output packets differ from forwarded traffic.
3. **Does another rule overwrite or clear the mark afterward?** Two rules modifying `meta mark` can create order-dependent outcomes.
4. **Do counters increment when reproducing the failure?** If not, traffic may not traverse that chain, may not match the selector, may live in another namespace, or may hit an offload mechanism.
5. **Is `ct mark` used?** Check save/restore mark rules and connection direction.
6. **Which mask does the `ip rule` use?** Marks `0x20` and `0x2000` differ; a wrong mask can push unintended traffic into a custom table.

If TC is used for classification:

~~~bash
tc -s qdisc show dev eth1
tc -s filter show dev eth1 ingress
~~~

Not every system has TC ingress filters; empty output does not mean there are no eBPF, socket marks, XDP, `nftables`, or other policies. Read the entire processing pipeline relevant to the system.

### Why Doesn't `tcpdump` Display `fwmark`?

`tcpdump` captures packets per interface and shows Ethernet/IP/TCP/UDP headers; `fwmark` is kernel-internal metadata and **does not appear as a field on the wire**. Captures are still useful to prove:

- whether SYN exits **`eth0` or `eth1`**;
- what source address appears after route selection/NAT;
- which interface return packets arrive on;
- whether there are retransmissions, ICMP unreachable, or TCP RSTs.

Example bounded captures on each uplink:

~~~bash
sudo tcpdump -i eth0 -nn -c 100 \
  'host 198.51.100.80 and (tcp port 443 or icmp)'
sudo tcpdump -i eth1 -nn -c 100 \
  'host 198.51.100.80 and (tcp port 443 or icmp)'
~~~

To watch `nftables` rule matching, **`nft monitor trace`** can assist, but only when **`nftrace`** is enabled on matching traffic via an appropriate rule. Enabling trace on production paths can generate heavy logs, so restrict packets/destinations and duration. Correlate with counters incrementing during reproduction and flow/conntrack logs where permitted.

## 7. Testing Configuration in an Isolated Lab

This section illustrates **how the pieces connect**; run it only on a lab host you manage, with console access and a rollback plan. Never copy verbatim onto production hosts or remote SSH sessions: altering routes/rules can drop your active connection.

Assumed lab conditions: `eth0 = 10.10.10.10/24`, `eth1 = 10.20.20.10/24`; gateway A = `10.10.10.1`, gateway B = `10.20.20.1`; `main` already has default via A. **Verify both gateways and lab routing/NAT before proceeding.**

### Step 1: Create Table 200 for Path B

~~~bash
sudo ip route add 10.20.20.0/24 dev eth1 \
  src 10.20.20.10 table 200
sudo ip route add default via 10.20.20.1 dev eth1 \
  src 10.20.20.10 table 200
ip -4 route show table 200
~~~

### Step 2: Add an `fwmark` Rule with Explicit Priority

~~~bash
sudo ip rule add pref 100 fwmark 0x20/0xff lookup 200
ip -4 rule show
ip -4 route get 198.51.100.80
ip -4 route get 198.51.100.80 mark 0x20
~~~

**Application traffic is not marked yet:** `route get` with `mark` only simulates lookup. It should show the difference between `main` and table 200 if matching routes exist, without proving which hook will set the mark.

### Step 3: Mark a Specific Lab Destination on Local Output

Example `nftables` on Linux supporting **`type route hook output`** chains:

~~~bash
sudo nft add table inet pbr_lab
sudo nft 'add chain inet pbr_lab output { type route hook output priority mangle; policy accept; }'
sudo nft add rule inet pbr_lab output \
  ip daddr 198.51.100.80 meta mark set 0x20
sudo nft -a list table inet pbr_lab
~~~

The rule targets only a sample IP, not the whole Internet. Replace `198.51.100.80` with an **authorized lab address** if sending real packets. Behavior depends on other existing policies; do not assume example rules can be arbitrarily added to production firewalls.

A lab TCP/capture check toward an authorized target:

~~~bash
ip -4 route get 198.51.100.80 mark 0x20
sudo tcpdump -i eth1 -nn -c 50 'host 198.51.100.80'
~~~

Start the capture, then generate test traffic per lab rules and verify whether actual packets exit `eth1` and return. If packets exit `eth1` yet still carry **source `10.10.10.10`** because the app bound before marking, the return path may break; check source selection, SNAT, and routes on gateway B. **A `route get` output showing `src 10.20.20.10` does not guarantee sockets already bound elsewhere will change source.**

### Step 4: Roll Back What Was Created

Only in the lab where you just created these exact items and confirmed no other software uses them:

~~~bash
sudo nft delete table inet pbr_lab
sudo ip rule del pref 100
sudo ip route flush table 200
~~~

Never run `flush` on shared tables or tables containing routes managed by other systems. In real environments, save a snapshot before changes and use configuration management to revert only what you own. Deleting a rule by assumed priority can delete a different rule if state changed.

## 8. Diagnostic Workflow When PBR Takes the Wrong Path

| Step | Question | Collectible Evidence | Avoid Hasty Conclusions |
| --- | --- | --- | --- |
| 1. Define scope | Which app/UID, subnet, VLAN, or destination IP fails? | Timestamp, source/destination, port, interface, namespace/VRF | "ISP B is down" when only app A fails |
| 2. Check rules | Are `from`/`iif`/`fwmark` rules right? Priority and mask? | `ip -4/-6 rule show`, VRF, `ip rule detail` if supported | "Rule exists, so it definitely applies" |
| 3. Check tables | Does the custom table have connected, default, and exceptions? | `ip route show table N`, route types | "No route in custom table means all packets drop" |
| 4. Simulate lookup | Which source/mark/iif do packets have? | `ip route get ... from/mark/iif` | "Normal `route get` equals the app's route" |
| 5. Verify marks | Did the mark rule match and run before routing? | `nft`/`iptables` counters, hook/priority, `ct mark`, bounded trace | "`tcpdump` shows no mark so it wasn't marked" |
| 6. Verify data path | Which interface/source IP do packets exit; next hop reachable? | Uplink capture, `ip neigh`, counters, flow logs, NAT | "Right route means TCP succeeds" |
| 7. Check return path | Do SYN-ACK/ICMP replies return to valid state/routes? | Dual-end capture, conntrack, reverse-path filtering, ACLs | "No reply at client means outbound fault" |
| 8. Confirm application | Do DNS/TCP/TLS/HTTP work after remediation? | `curl -v`, request ID, server logs, re-measure under prior conditions | "Ping means incident resolved" |

### System Factors Easily Overlooked

**Reverse Path Filtering (`rp_filter`):** On Linux IPv4, check **`net.ipv4.conf.all.rp_filter`** and **`net.ipv4.conf.eth1.rp_filter`**. Strict mode can reject packets whose reverse route to the source does not match the ingress interface, especially when PBR and dual uplinks introduce asymmetry. Loose mode applies a less strict check. Never disable `rp_filter` to try your luck; confirm ingress interface, reverse route, effective setting, and anti-spoofing requirements.

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
~~~

**Source address selection and SNAT:** Flows originating from uplink A's address yet routed via path B may have their source IP rejected by ISP B or cause replies to return via A. With NAT, addresses in pre- and post-NAT captures differ; know the hook order and conntrack state rather than inferring routing solely from an IP seen at one point.

**Connection tracking:** A stateful firewall may drop return packets arriving on a different interface; `ct mark` must be saved and restored in the proper direction if design requires connection-level policy. Distinguish forwarded packets from locally generated packets when selecting hooks.

**VPN/VRF/namespace:** Processes in containers, namespaces, VRFs, or tunnels have separate routing tables and rules. Commands run on the default host can differ completely from the failing process. Always run lookup commands in the right context and respect access permissions.

**Route cache and convergence:** Do not assume a single capture/lookup represents the entire incident window. DHCP, NetworkManager, routing daemons, VPN reconnects, or controller-pushed rules can change within seconds. Record timestamps and repeat tests during the failure.

## 9. Practice Scenario A — Right Mark Value, Wrong Mask

**Hypothetical context:** Policy intends to send payment traffic over uplink B. Configured rules:

~~~text
100: from all fwmark 0x20/0xff lookup 200
32766: from all lookup main
~~~

The software marks payment packets with **`0x200`** instead of **`0x20`**. `main` defaults via A; table 200 defaults via B.

**Illustrative evidence:**

~~~text
ip route get 198.51.100.80 mark 0x200
=> via 10.10.10.1 dev eth0 ...

ip route get 198.51.100.80 mark 0x20
=> via 10.20.20.1 dev eth1 ...

nft counter on the app-marking rule increments during test.
~~~

**Symptom:** Payment transactions exit uplink A despite policy requiring uplink B. **Immediate cause:** `fwmark 0x200` does not match rule `0x20/0xff` (low byte of `0x200` is `0x00`), so lookup falls through to `main`. **Candidate root cause:** A release changed the bitmask convention between the marking component and routing tables without integration tests. Correlate commits/configs and history to confirm root cause.

**Distinguishing test:** Compare rules, actual mark via counters/trace, and `route get` for each value; confirm egress with capture. Do not overhaul routing tables when the issue is a selector mismatch.

## 10. Practice Scenario B — Rule Evaluated, Yet Table Lacks Desired Path

**Hypothetical context:** Table 200 has default via B without an exception for internal server subnet `172.16.40.0/24`, whereas `main` has a dedicated route to that network via an internal router.

~~~text
Rule: 100 fwmark 0x20/0xff lookup 200

table 200:
default via 10.20.20.1 dev eth1

table main:
172.16.40.0/24 via 10.10.10.254 dev eth0
default via 10.10.10.1 dev eth0
~~~

**Symptom:** An application with mark `0x20` cannot call internal API `172.16.40.10`; unmarked apps succeed.

**Immediate cause:** Table 200 lookup picks **default via B** for the internal API because table 200 lacks the specific `172.16.40.0/24` route; `main`'s `/24` route is not consulted once table 200 returns a valid route. **Candidate root cause:** Table 200 lacked an internal network exception or marking became overly broad after adding an app. Remediation depends on policy: add the right internal route in the table, add a higher-priority exception rule, or narrow marking scope.

**Test:** `route get` the same destination with and without mark; capture egress; check whether router B even has a route. This demonstrates how *having a default in a custom table* can still violate requirements.

## 11. Practice Scenario C — Outbound Path Right, Return Path Dropped

**Hypothetical context:** SYN from the Linux host is marked and exits `eth1` via gateway B. At the destination, the server receives SYN and sends SYN-ACK. SYN-ACK arrives back on `eth0` due to asymmetric routing on the server side; the host firewall or `rp_filter` may drop the packet.

| Illustrative Evidence | What It Explains |
| --- | --- |
| `ip route get ... mark 0x20` selects `eth1` | Mark-based PBR lookup chooses uplink B |
| `tcpdump eth1` sees SYN exit toward B | Actual data path transmitted SYN |
| Server-side capture sees SYN and sends SYN-ACK | Forward path reached server; server attempted to reply |
| `eth0` capture sees SYN-ACK return, app still times out | Return path differs from outbound; check filters/state/sockets |
| Firewall/`rp_filter` drop log matches tuple and timestamp | Evidence of the mechanism discarding the reply |

**Symptom:** TCP connect times out even though `route get` picks the desired table. **Immediate cause:** Return packets are dropped at the host/firewall per correlated logs (or fail to reach the socket if no drop log exists). **Candidate root causes:** Dual-uplink PBR design lacked mechanisms to ensure compatible source/NAT and return paths; an upstream policy change broke symmetry. Inspect logs/configs in both directions before modifying.

**Remediation:** Determine whether the design requires return routes, firewall state adjustments, SNAT, or consistent connection marks; fix the right component after verification. Simply disabling `rp_filter` without understanding policy can increase spoofing risk and still fails to resolve stateful firewalls.

## 12. Practice Scenario D — Mark Exists in Conntrack, Never Hits `fwmark` Rule

**Context:** A Linux gateway classifies connections on packet arrival and saves **`ct mark 0x20`**. The RPDB rule relies on **packet `fwmark 0x20`**, yet no step restores `ct mark` into the packet mark before route lookup.

~~~text
Conntrack entry: ct mark = 0x20
Packet at RPDB lookup: meta mark = 0x0
ip rule: fwmark 0x20/0xff lookup 200
Result: packet misses mark rule, consults main table.
~~~

**Symptom:** Classified connections still exit the default uplink. **Immediate cause:** Packet mark and connection mark are not synchronized at the right stage. **Root cause to verify:** A restore-mark rule was omitted when migrating from `iptables` to `nftables`, or runs at the wrong hook/priority; inspect config versions and traces/counters before concluding. Seeing **`ct mark`** in logs is not enough to prove **`fwmark`** at route lookup.

## 13. Common Mistakes and How to Avoid Premature Conclusions

| Misleading Claim | How to Verify |
| --- | --- |
| "Default route is right, so PBR must be right." | Read `ip rule`, custom tables, and `route get` by mark/source. |
| "The `fwmark` rule is in `ip rule`, so all packets use that table." | Prove packets are marked with the right value/mask prior to lookup. |
| "Table 200 has no route to destination, so packets are definitely dropped." | Check route actions and subsequent rules; failed lookup can continue through RPDB. |
| "`main` has a longer `/24` route, so it always beats table 200's default." | The rule picks table 200 first, LPM runs within that table; `main` is not queried if a valid route is found. |
| "`tcpdump` shows no mark, meaning the mark doesn't exist." | `fwmark` is kernel metadata; inspect rules/counters/traces and use captures to verify the interface. |
| "Packets leave `eth1` properly, so the app must work." | Check source IP, next hop, NAT, return route, stateful firewall, and TCP/TLS/HTTP. |
| "Only one UID fails, proving the ISP is broken." | Inspect `uidrange`/socket marks, namespaces, and route lookups in the exact application context. |
| "The issue appeared after a VPN change, so just reset all rules." | Save current state, inspect diffs, and identify the exact rule/table before editing. |

## 14. Reproducible PBR Report Template

~~~text
Incident ID, timestamp, and timezone:
Specific symptom, failure rate, impact scope:
Source, IP/prefix, interface, namespace, VRF, UID if relevant:
Destination, protocol/port, DNS result, and actual destination IP:
Routing policy rules (priority, selector, action):
Relevant routing tables (main, table ID, default/connected/special routes):
ip route get results with context-accurate from/mark/iif:
Packet mark, connection mark, mask, and where set:
nftables/iptables/TC hooks, counters, logs/traces:
Egress interface, next hop, ARP/ND, return route:
SYN/SYN-ACK or UDP/ICMP captures at measurement points:
NAT, rp_filter, firewall state, VPN/VRF:
Competing hypotheses and ruling-out evidence:
Verified immediate cause:
Root cause (only if sufficient change history and evidence exist):
Remediation, operator, rollback method:
Before/after control tests and HTTP/TLS app results:
Preventive actions and owner:
~~~

## 15. Self-Practice Exercises with Guided Answers

**Exercise 1 — Rule Priority.** Two rules exist: priority 100 `from 10.20.20.0/24 lookup 200`; priority 120 `fwmark 0x20/0xff lookup 300`. Packet has source `10.20.20.10` and mark `0x20`; table 200 has a default route, table 300 has a `/32` to the destination. Which table is chosen?

*Hint:* Table 200 if the route is valid, because rule priority 100 is evaluated first. The `/32` prefix in table 300 does not win once RPDB terminates at table 200. If table 200 has no matching route and lookup continues, rule 120 may be evaluated.

**Exercise 2 — Wrong Mask.** Rule `fwmark 0x20/0xff lookup 200`; packet is marked `0x120`. Does the rule match? What about mark `0x200`?

*Hint:* `0x120` has low byte `0x20`, so it matches mask `0xff`; `0x200` has low byte `0x00`, so it does not match. Read marks and masks carefully in hexadecimal rather than guessing from visual similarity.

**Exercise 3 — Custom Table and Internal Network.** Table 200 only has a default via ISP B; `main` has `172.16.40.0/24` via a LAN router. A packet to `172.16.40.10` is marked to look up table 200. Will it automatically use `main`'s internal route?

*Hint:* No; if table 200 returns a valid default route, the lookup succeeds and `main` is never consulted. Confirm the design and add an appropriate internal route/exception or adjust marking scope in an authorized environment.

**Exercise 4 — Mark Never Reaches RPDB.** Conntrack logs report `ct mark 0x20`; `route get` with mark `0x20` selects ISP B, yet real packets still exit ISP A. Form two hypotheses and next measurements.

*Hint:* (1) `ct mark` is not restored to skb `fwmark` before lookup; (2) the marking rule runs at an unsuitable hook or is overwritten. Check `nftables` hook/priority/counters, bounded traces, the restore step, and egress captures. `route get` with `mark 0x20` does not prove real packets carry that mark.

**Exercise 5 — Outbound/Return Path.** SYN exits `eth1` and reaches the server; server sends SYN-ACK, yet client has no established socket. Can you conclude "PBR isn't working"?

*Hint:* Not yet. The outbound data path already selected `eth1` and reached the server. Check where SYN-ACK goes, source/NAT, firewall state, reverse path, `rp_filter`, and dual-end captures. If return packets are dropped per logs, identify that immediate mechanism and trace the config causing asymmetry.

**Exercise 6 — Safe Measurement Plan.** After a VPN update, only one container namespace cannot reach external APIs. What should you do before trying route edits?

*Hint:* Record timestamps and the exact namespace; read IPs/rules/routes **inside that exact namespace**, compare against the host's `main` table without inferring from it, check container-related marks/counters, and run `route get` with the app's source/mark. Run bounded captures on interface/`veth`/uplink to compare real packets and the return path. Back up current state, test changes in a lab, and prepare rollback upon approval.

## Remember

To diagnose PBR, distinguish **the rule selecting the table**, **the routes inside the table**, **the mark placed on the packet**, and **the path packets actually traverse**. Rule priority order is evaluated before longest-prefix selection inside a table; the `main` table does not always participate in lookups. A valid `ip route get` output only simulates the supplied context—it does not prove marking rules ran or that the return path is valid. Confirm via logs/counters/captures, inspect next-hop state and both traffic directions, and then verify application TCP, TLS, and HTTP. Modify policies only with a clear chain of evidence and an explicit rollback plan.
