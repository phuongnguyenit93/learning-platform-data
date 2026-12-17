# Determining Routes and Source Addresses with ip route and ip rule

A Linux host has two network interfaces: `eth0` connects to the management network, and `eth1` connects to a partner network. On this host, `ping` to the partner address succeeds, yet the HTTPS service times out. A technician runs `ip route show`, sees `default via 192.0.2.1 dev eth0`, and concludes Linux must send all connections via `eth0`. However, an `ip rule` policy can select a different routing table based on **source address, packet mark (fwmark), incoming interface, or VRF context**. Even once the interface is known, you must still ask: *which source address does the outbound packet carry, and is that address allowed by the partner or routed back properly?*

That is why reading a single `default route` line is insufficient. You must trace **policy lookup rules → routing table → path/next hop → preferred source → actual socket source → packet at the NAT boundary**. An `ip route get` test with a specified source simulates a scenario; it is not proof that the real application uses that source.

This lesson belongs to the **Linux Diagnostics** chapter in the `NETWORK_TROUBLESHOOTING` module. Following the module approach, you build a diagnostic workflow from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP—using measurements, packet captures, and logs to isolate root causes rather than editing configurations by guesswork. This lesson focuses strictly on **determining routes and source addresses with `ip route`, `ip rule`, and supporting evidence**, without turning every timeout into a routing issue.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a routing table (route table), policy lookup rules (Routing Policy Database — RPDB), and a FIB lookup result.
2. Accurately read `ip route show`, `ip route show table all`, `ip rule show`, and `ip route get`.
3. Identify the **egress interface, next hop, preferred source**, and relevant routing tables.
4. Simulate path lookups with `from SOURCE`, `iif IFACE`, `oif IFACE`, `mark MARK`, IP family, and VRF/namespace where supported.
5. Explain when a source-based rule **does not apply** to a process that has not bound a source address.
6. Distinguish `src` in a route entry from `from` in a rule and from the actual source of a TCP/UDP socket.
7. Understand rule priority order, longest-prefix match, `local`/`main` tables, `throw`/`unreachable`/`prohibit`, and fallback behavior.
8. Recognize common pitfalls with multihoming, IPv4/IPv6, fwmark, NAT, VPNs, Docker/Kubernetes, VRF, ECMP, and reverse-path filtering.
9. Correlate **read-only** routing results with sockets, interface counters, DNS, captures, and logs to confirm the real flow.
10. Write transparent conclusions: what a route lookup proves, what it does not prove, and who owns any required change.

> **Scope and safety:** The IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and IPv6 `2001:db8::/32` are example addresses. All outputs/routes below are **hypothetical for learning**, not live host state. Primary commands are used in **read-only** mode. Do not run `ip route add/del/replace/flush`, `ip rule add/del`, modify `sysctl rp_filter`, alter firewall/SNAT rules, or restart networking in production just to "see if the error goes away." On hosts with VPN/VRF/containers, follow the system owner's authorization rules.

---

## 2. Definition: What Does a Route Lookup Result Contain?

A lookup result is more than just "having a default gateway." An IP packet involves these attributes:

| Attribute | Example | Diagnostic Question |
|---|---|---|
| Destination | `203.0.113.50` | What is the **actual** IP after DNS/redirect/LB? |
| Source | `10.20.4.18` | Did the app bind a source or let the kernel pick automatically? |
| Egress interface | `eth1` | Where will the packet leave the network namespace? |
| Next hop | `10.20.4.1` | Sent to a router or directly to an on-subnet target? |
| Routing table | `100`, `main` | Which rule directed traffic into this table? |
| Policy selector | `from`, `fwmark`, `iif` | Does the rule actually match this flow? |
| IP family | IPv4 or IPv6 | Do the two families have different tables/rules/paths? |
| Scope/network namespace | host, pod, VRF | Did the lookup run in the app's exact context? |
| Transport fields (if used) | TCP/443, source port | Does ECMP/policy hashing consider the 5-tuple? |
| NAT boundary | SNAT to `198.51.100.20` | Does the remote see the source **before or after NAT**? |

A route lookup answers: **"Given these assumed attributes, how will the kernel currently try to route the packet?"** It does **not** guarantee neighbor ARP/NDP replies, firewall ACCEPT, VPN health, TCP SYN-ACK arrival, TLS verification, or HTTP request processing.

### 2.1. Path from DNS to HTTP

```text
Application URL: https://api.partner.example/v1/check
           |
           v
DNS resolver -> A/AAAA (possibly multiple IPs, split DNS)
           |
           v
Application selects destination and may bind source/interface
           |
           v
RPDB: ip rule (selector and priority)
           |
           v
Route table lookup -> next hop / dev / preferred src
           |
           v
Neighbor resolution, firewall, qdisc, tunnel, possible SNAT
           |
           v
TCP / UDP -> TLS -> HTTP / gRPC -> application response
```

**Distinction:** If `curl` reports "Could not resolve host," the failure happens before routing to an origin IP. If `ip route get` yields a valid route yet TCP SYN receives no SYN-ACK, you still must check firewall, NAT, return path, or server.

## 3. Three Core Commands, Three Different Questions

| Command | Question Answered | Limitation |
|---|---|---|
| `ip route show` | Which entries exist in the default displayed route table? | Usually shows `main`; does not reflect full policy |
| `ip rule show` | In what order does the kernel evaluate table/action selection rules? | Does not list every route inside each table |
| `ip route get DEST` | What is the lookup result to a destination with the supplied attributes? | A simulated lookup, not a real packet or connectivity test |

Basic observation examples:

```bash
# Address and interface info
ip -br link
ip -br address

# IPv4 main table
ip -4 route show

# IPv4 routing tables that contain entries
ip -4 route show table all

# IPv4 policy rules
ip -4 rule show

# IPv4 lookup result to destination
ip -4 route get 203.0.113.50
```

For IPv6, replace `-4` with `-6` and use an IPv6 address. Do not use an IPv4 route to conclude that a request picking AAAA/IPv6 takes the same path.

### 3.1. Output Without Errors Does Not Mean Connectivity Exists

If `ip route get 203.0.113.50` prints `via 192.0.2.1 dev eth0 src 192.0.2.10`, that is a **host-local** result. Gateway `192.0.2.1` may be unreachable, ARP may fail, a firewall may drop packets, the remote may lack a return route, or a proxy may be mandatory. In all those cases, the socket still times out.

## 4. Understanding ip route Output Syntax

Assume the host has:

```text
eth0 = 192.0.2.10/24
eth1 = 10.20.4.18/24
```

Illustrative `main` table:

```text
default via 192.0.2.1 dev eth0 proto static metric 100
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18 metric 200
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10 metric 100
```

Common components:

- `default`: route for prefix `0.0.0.0/0`, used when no more-specific match exists **in the same table**.
- `via`: next-hop gateway, not necessarily the final destination.
- `dev`: expected egress interface.
- `src`: **preferred source** of the route entry, used when choosing a source address for local traffic.
- `proto kernel/static/ra/dhcp`: origin that installed the route, not a TCP/UDP protocol.
- `scope link`: destination is treated as directly reachable on the link/interface per the route.
- `metric`: tie-breaker/preference among candidate routes that match equally under policy/longest prefix; not bandwidth or latency.
- `table`: where the entry resides; output often omits the table name once resolved.
- `type`: unicast, local, unreachable, blackhole, prohibit, throw, etc., each with distinct behavior.

**Never explain** "metric 100 means 100 ms," "src is the post-SNAT address," or "the default route always beats specific routes."

### 4.1. Longest-Prefix Match

Within a routing table, a route with a more specific prefix typically beats a more general prefix:

```text
default via 192.0.2.1 dev eth0
203.0.113.0/24 via 10.20.4.1 dev eth1
203.0.113.50/32 via 10.20.4.254 dev eth1
```

For destination `203.0.113.50`, `/32` is more specific than `/24`, which is more specific than `/0`. However, **table selection happens first or follows rule evaluation**; do not grab longest-prefix routes across all tables and pick one manually.

### 4.2. Connected Routes Have No via

```text
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18
```

For destination `10.20.4.50`, traffic can go directly out `eth1` and needs ARP/NDP for the target rather than traversing the default gateway. If the neighbor fails to resolve, IP route lookup will still display a valid route.

### 4.3. A Lower-Metric Route Does Not Override Every Policy Rule

If `ip rule` inspects table `100` before `main` and finds a valid route in table `100`, the kernel does not compare metrics between table `100` and `main`. **Rule priority** and **per-table lookup** are two distinct steps.

## 5. ip rule: The Decision Layer Before Checking Route Tables

Linux supports **policy routing** via the Routing Policy Database (RPDB). Each rule has a priority and a selector; when matched, the rule directs lookup to a routing table or performs a special action.

A typical IPv4 output:

```text
0:      from all lookup local
100:    from 10.20.4.0/24 lookup 100
110:    from all fwmark 0x1 lookup 200
32766:  from all lookup main
32767:  from all lookup default
```

Reading it:

1. **Lower priority numbers are evaluated first.**
2. `0` is typically the `local` table: host-owned addresses, broadcast, and local delivery.
3. `100`: for sources in `10.20.4.0/24`, look up table 100.
4. `110`: for packet mark `0x1`, look up table 200.
5. `32766`: fallback to `main`.
6. `32767`: fallback to the table named `default`, which is empty on many systems.

This is **hypothetical output**; real hosts may alter priorities or add rules from VPNs, containers/VRFs, network managers, systemd, cloud agents, or CNIs.

### 5.1. The default Table Is Not the Default Route

Distinguish clearly:

- `default via X dev Y`: a **0/0 route** that can exist in any routing table.
- `lookup default`: the action of looking up **the table named `default`** (conventionally table 253), usually not where standard default routes live.
- `lookup main`: look up the `main` table (254), where the host's primary default route typically resides.

A host with `default via ...` in table 100 can still have **nothing** inside the table named `default`.

### 5.2. Rule Selectors

Depending on kernel/iproute2 version, rules can match:

| Selector | Condition | Example Scenario |
|---|---|---|
| `from PREFIX` | Flow source IP | Multi-homed host, subnet policy |
| `to PREFIX` | Destination IP | Dedicated path to a partner |
| `fwmark VALUE[/MASK]` | Mark on packet/flow | Firewall/service mesh routing |
| `iif IFACE` | Input interface | Router with multiple uplinks |
| `oif IFACE` | Outgoing interface in supported contexts | Socket bound to device |
| `tos/dsfield` | TOS/DSCP field | QoS-linked routing |
| `uidrange` | UID of local process | Per-application/service user policy |
| `ipproto`, `sport`, `dport` | Transport fields on supported kernels | Splitting policy by TCP/UDP/port |
| `l3mdev` | VRF/l3mdev context | Looking up VRF table |
| `suppress_prefixlength` | Suppressing overly broad lookup matches | VPN split/full tunnel |

Do not assume all selectors are present or identically supported by every kernel. **Interpret only rules actually printed and flow attributes that have been verified.**

### 5.3. Matching a Rule Does Not Always End Lookup

If a rule directs lookup to table 100, yet **no matching route exists there** (and there is no terminating action), evaluation normally proceeds to the next rule. If the table contains an `unreachable`, `prohibit`, or `blackhole` route, lookup may terminate with an error or drop instead of falling back.

A `throw` route is specifically used to **stop lookup in the current table and allow policy lookup to continue** by design. Therefore, claiming "rule 100 matched so traffic definitely used table 100" still requires inspecting the entries and actions inside that table.

## 6. Reading All Route Tables Properly

`ip route show` does not print every table by default. Specific read commands:

```bash
# Tables currently containing entries, IPv4
ip -4 route show table all

# Main table
ip -4 route show table main

# Local table, read-only to understand local delivery
ip -4 route show table local

# Table by number if it exists, e.g., 100
ip -4 route show table 100

# IPv6 RPDB rules and route tables
ip -6 rule show
ip -6 route show table all
```

If table 100 has no routes, viewing it may return empty or a notice depending on tool/kernel; **do not create a table** to "fix a missing table" without knowing who owns the routing setup.

### 6.1. Table 100 and main Can Hold Different Default Routes

Example:

```text
# Table 100
default via 10.20.4.1 dev eth1 src 10.20.4.18

# Table main
default via 192.0.2.1 dev eth0 src 192.0.2.10
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
10.20.4.0/24 dev eth1 scope link src 10.20.4.18
```

If rule `from 10.20.4.0/24 lookup 100` applies to the investigated flow, that flow may exit via `eth1`, even though the default route in `main` points to `eth0`.

### 6.2. Do Not Confuse Routing Tables with Network Namespaces

A network namespace has **its own routing tables, rules, addresses, and socket context**. `ip route show` run on the host may differ from inside a container/pod. A route table numbered `100` in namespace A is not automatically the same table or entries as `100` in namespace B.

If an application inside a container fails, the diagnostician must enter or query the right namespace before comparing.

## 7. ip route get: Asking the Kernel for a Hypothetical Lookup

Simple syntax:

```bash
ip -4 route get 203.0.113.50
```

Hypothetical output:

```text
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10 uid 1000
    cache
```

Meaning:

- Queried destination is `203.0.113.50`.
- Expected next hop is `192.0.2.1`.
- Output interface is `eth0`.
- Preferred/chosen source for **this lookup scenario** is `192.0.2.10`.
- `uid 1000`, if printed, reflects the lookup/UID context supplied to the tool, not proof that the real service runs as that UID.
- The `cache` line in output does not mean modern Linux maintains a legacy global route cache.

This is a **kernel lookup**, and generally does not send TCP/UDP traffic to the target. Having a route does not guarantee the next hop is reachable, the firewall passes traffic, or TCP/TLS/HTTP succeeds.

### 7.1. Supplying a Specific Source with from

```bash
ip -4 route get 203.0.113.50 from 10.20.4.18
```

In the source-routing example, output might be:

```text
203.0.113.50 from 10.20.4.18 via 10.20.4.1 dev eth1
    cache
```

The result changes because the question changed: "If a flow has **source 10.20.4.18**, which path does the kernel pick?" It does not prove the app selects that source unless bound. That must be verified via sockets, captures, or logs.

### 7.2. Different Flags Mean Different Hypotheses

| Command | Assumed Condition | What Can Be Concluded |
|---|---|---|
| `ip route get DEST` | No forced input source | Kernel returns egress/source for that lookup |
| `ip route get DEST from SRC` | Source is fixed to SRC | If traffic has SRC, policy/route may differ |
| `ip route get DEST mark 0x1` | Packet carries mark 0x1 | fwmark rule applies for the hypothetical mark |
| `ip route get DEST iif eth1` | Lookup for packet **entering** eth1 | Hypothetical forwarding/inbound path |
| `ip route get DEST oif eth1` | Outgoing interface constraint if supported | Does not prove the app bound the device |
| `ip -6 route get DST6` | IPv6 destination | IPv6 route/source in the current namespace |

**Important:** Changing one parameter in `ip route get` changes the **hypothetical question**. Never use a `"mark 0x1"` lookup result to claim all application packets carry mark `0x1`.

### 7.3. Specifying L4 Fields When Supported

Some iproute2/kernel versions support lookups with `ipproto`, `sport`, `dport`, or `tos`. Illustrative example:

```bash
# Only when your iproute2/kernel version supports these keywords
ip -4 route get 203.0.113.50 \
  from 10.20.4.18 \
  ipproto tcp sport 52000 dport 443
```

ECMP hashing and certain policies can depend on the 5-tuple. Record the tool/kernel version and verify supported syntax; a result for one tuple **does not represent all connections** using other source ports.

## 8. Source Address: src, from, and bind Are Different

The word "source" appears in three places with different meanings:

1. In a route entry: `src 10.20.4.18` — **preferred source** hinting what the kernel should pick for local traffic when no source is fixed yet.
2. In an RPDB rule: `from 10.20.4.0/24 lookup 100` — **match condition** against a flow's source IP.
3. In a socket/application: `bind(10.20.4.18)` or local address configuration — **source explicitly specified by the application** (within system constraints).

```text
Route:   default via 10.20.4.1 dev eth1 src 10.20.4.18
Rule:    100: from 10.20.4.0/24 lookup 100
Socket:  10.20.4.18:52000 -> 203.0.113.50:443
```

These are three layers to cross-check; they may align or conflict.

### 8.1. Why Can a from Rule Miss an Unbound Application?

For a locally originated connection, at the start of route lookup **a source address may not yet be chosen**; the kernel looks up a route using known attributes and then picks a source from the route/interface. Therefore, a `from 10.20.4.0/24` rule **is not guaranteed** to catch every unbound app simply because `eth1` holds `10.20.4.18`.

Example:

```text
ip route get 203.0.113.50
  -> via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 from 10.20.4.18
  -> via 10.20.4.1 dev eth1
```

If the app does not bind, it may take the **first** result. If the app binds `10.20.4.18` and the kernel permits it, the **second** result can apply. Inspect real sockets rather than guessing.

For **forwarded packets** entering a router, the source IP is already present in the client's IP header, so `from` rules behave in a different context than an unbound local process.

### 8.2. `src` in a Route Does Not Rewrite Forwarded Packet Sources

A router forwarding a packet from client `10.20.4.50` to the Internet does not overwrite the source to `10.20.4.18` just because the route entry says `src 10.20.4.18`. The source IP changes only via NAT/encapsulation or explicit translation. Route `src` exists for **selecting the source of host-originated packets**, not as a substitute for SNAT.

### 8.3. Socket bind Can Fail If the Source Is Invalid

If an app binds an address absent from the namespace/VRF or lacks a valid route, connecting can fail before any SYN is sent. Do not treat `ip route get DEST from SOURCE` as proof that the app is allowed to bind that address; verify `ip addr`, namespace, socket options, and app logs.

### 8.4. IPv6 Source Selection Has Additional Rules

An IPv6 host may have multiple global, temporary, stable, deprecated, or tentative addresses. Source selection involves policies, lifetimes, and address-selection rules rather than a single `src` string. `ip -6 route get` answers within the lookup context, but an app may bind a specific IPv6 address or pick a different AAAA target. Check `ip -6 addr show` and the live flow.

## 9. Basic Read-Only Workflow on a Linux Host

Below is a set of commands you can run on **the host under investigation** once the owner confirms scope. They only observe and do not alter routes:

```bash
# 1. Interface up/down, addresses, and current network namespace
ip -br link
ip -br address

# 2. IPv4 and IPv6 route/rule tables
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all

# 3. Look up real destination, first without forcing source
ip -4 route get 203.0.113.50

# 4. Test same destination with source belonging to another interface
ip -4 route get 203.0.113.50 from 10.20.4.18

# 5. Inspect open TCP/UDP sockets (process info may be omitted depending on permissions)
ss -tanp
ss -uanp

# 6. Neighbor cache for next hop (if on same L2)
ip neigh show
```

Do not run `ip route flush cache` to "refresh" during data gathering; it can alter kernel state and erase evidence on sensitive systems. When reading policy, clearly separate `show/get` from `add/del/replace`.

### 9.1. Findings to Record in Your Notes

```text
Target IP: 203.0.113.50
Lookup without from: dev=eth0 next-hop=192.0.2.1 src=192.0.2.10
Lookup with from 10.20.4.18: dev=eth1 next-hop=10.20.4.1
Matching rule: pref=100 from 10.20.4.0/24 lookup 100
Main table default: via 192.0.2.1 dev eth0
Table 100 default: via 10.20.4.1 dev eth1
Actual app local socket: to be confirmed by ss/capture
Actual wire source after SNAT: to be confirmed at NAT boundary
```

Never fill in `"actual"` fields from simulated lookups before actually measuring them.

## 10. ip route get and fibmatch: Effective Lookup vs. Matching Entry

Some iproute2 versions support the `fibmatch` modifier:

```bash
# Only if "ip route get help" on your version supports this modifier
ip -4 route get fibmatch 203.0.113.50
```

When supported, `fibmatch` displays the **matching FIB route entry** rather than only the resolved route result, which helps explain which prefix/branch matched. Syntax and behavior vary by iproute2/kernel version; do not assume it exists everywhere.

**Do not use `fibmatch` in place of `ip rule show`.** Read policy rules and route tables separately; to know which route applies, combine all three views and verify source/mark/namespace.

## 11. Is the Source Address in route get Before or After NAT?

For a private client:

```text
Client process:
  10.20.4.18:52123 -> 203.0.113.50:443
       |
       v
Linux route lookup (for local packet before SNAT)
  dev eth1, src 10.20.4.18
       |
       v
Gateway SNAT
  198.51.100.20:45001 -> 203.0.113.50:443
       |
       v
Partner firewall
  sees public source 198.51.100.20
```

`ip route get` on the client normally reports the source IP **on the host prior to gateway SNAT**, not the public IP seen by the partner. If NAT runs directly on the host or involves complex mark/NAT policy routing, processing order also depends on netfilter hooks. Do not read a private IP from `ip route get` and ask the remote side to allowlist that private IP.

When a partner returns HTTP 403/deny based on public IP allowlists, check NAT/egress/proxy logs and the remote endpoint; do not assume routing is wrong when routing already delivered packets to the right gateway.

## 12. Check DNS Before Running ip route get

Applications call hostnames, not an IP you guess. Example:

```bash
# DNS resolution via host-managed resolver
getent ahosts api.partner.example

# Only when the system uses systemd-resolved
resolvectl query api.partner.example
resolvectl status
```

A hostname can return different A/AAAA records across VPNs, containers, regions, times, or proxies. Before running `ip route get`:

1. Identify the **exact destination IP** chosen by the process during the failure.
2. Note the IP family (IPv4/IPv6) and TTL/cache/hosts file.
3. Record proxy mode: with a forward proxy, the local socket connects to the **proxy IP**, and the proxy resolves the origin itself.
4. With CDNs/LBs, one hostname has multiple IPs, and each IP may follow a different route.

**Example:** `getent ahosts` returns three A records, and the app picked `203.0.113.51`; running `ip route get 203.0.113.50` does not prove the path of the failed request.

## 13. Separating Route Decisions from Neighbor Resolution and TCP Connectivity

A route:

```text
203.0.113.50 via 10.20.4.1 dev eth1 src 10.20.4.18
```

does not prove gateway `10.20.4.1` has a valid ARP/NDP entry. Read-only check:

```bash
# Assuming next hop belongs to eth1
ip neigh show dev eth1

# Link stats without modifying configuration
ip -s link show dev eth1
```

Neighbor states can be `REACHABLE`, `STALE`, `INCOMPLETE`, `FAILED`, etc. It is only a cache snapshot to correlate with packets/logs; `STALE` does not mean communication is broken.

If a TCP SYN leaves the host via the right route but gets no SYN-ACK, remaining causes include OUTPUT/FORWARD firewalls, the gateway, the return path, SNAT, network policy, an unlistening target, or drops. Investigate TLS/HTTP only after obtaining appropriate TCP/UDP transport evidence.

## 14. Policy Routing with Source Address: Two-Egress Example

Assume the host has two interfaces:

```text
eth0 192.0.2.10/24     -> ISP-A gateway 192.0.2.1
eth1 10.20.4.18/24     -> VPN-B gateway 10.20.4.1

ip rule:
  0:      from all lookup local
  100:    from 10.20.4.0/24 lookup 100
  32766:  from all lookup main
  32767:  from all lookup default

table 100:
  default via 10.20.4.1 dev eth1 src 10.20.4.18

table main:
  default via 192.0.2.1 dev eth0 src 192.0.2.10
```

Test A:

```bash
ip -4 route get 203.0.113.50
```

May return `via 192.0.2.1 dev eth0 src 192.0.2.10` because the lookup has no explicit source and falls through to `main`'s default route.

Test B:

```bash
ip -4 route get 203.0.113.50 from 10.20.4.18
```

May return `via 10.20.4.1 dev eth1` because the source rule matches table 100.

**Accurate conclusion:** A specific source address changes the routing decision in this example. The next step is verifying **whether the application actually binds that source** or whether forwarded packets carry that source. Do not immediately edit rules just because the two results differ.

### 14.1. A Source Rule Does Not Equal "Every App on NIC eth1"

Two processes on the same host can use different sources if:

- One process binds a local IP on its socket.
- Another process uses the kernel's automatically selected source.
- One process runs in a separate VRF/network namespace.
- A firewall/sidecar sets an fwmark.
- An app connects via a proxy IP instead of the origin.
- Routing is evaluated inside a container network namespace.

Hence "the host has `eth1`" does not prove "the app went out `eth1`"; verify the actual socket/local address and outbound packets.

## 15. Policy Routing with Marks (fwmark)

A system may use packet marks to select a routing table:

```text
0:     from all lookup local
110:   from all fwmark 0x1 lookup 200
32766: from all lookup main
```

Hypothetical table 200:

```text
default via 10.20.4.1 dev eth1 src 10.20.4.18
```

Test:

```bash
# Without supplying mark
ip -4 route get 203.0.113.50

# Simulating a flow carrying mark 0x1
ip -4 route get 203.0.113.50 mark 0x1
```

If the outputs differ, it proves **mark is an input that affects lookup**. However, `ip route get ... mark 0x1` **does not apply marks to real packets**. To confirm an app flow is marked, locate the mark source (socket `SO_MARK`, netfilter, tc/eBPF, proxy/VRF, service mesh) and observe counters/logs at the right time.

### 15.1. Marks and Traversal Through Netfilter

Some setups set marks before route lookup or trigger rerouting depending on hooks, flow direction, and kernel. A mark applied **after the routing decision is already fixed** will not necessarily shift traffic into the new table as naively expected. When investigating:

1. Confirm the mask used by the rule, e.g., `fwmark 0x1/0xff`.
2. Confirm **the flow's packets** actually receive that mark.
3. Confirm the mark is applied at a **stage** effective for route lookup.
4. Inspect routes in the target table and whether NAT/VRF alters the outcome.
5. Do not edit mangle/mark rules just because an `ip route get mark` simulation differs from expectations.

### 15.2. ip route get Does Not Automatically Read Conntrack Marks

Packet marks and conntrack marks can be distinct attributes copied or restored per policy. `ip route get mark` simulates only a supplied flow mark in the lookup; it **does not query full conntrack state** for a live request.

## 16. When a Router Forwards Packets: Simulating with iif

Most `ip route get DEST` examples demonstrate lookups from **the local host**. On a Linux router/gateway, packets arriving on another interface already carry source/destination IPs and need policy routing for **forwarded traffic**.

Example:

```bash
# Simulate a packet entering from lan0, client source, partner destination.
# Only valid when lan0 is an actual interface in that namespace.
ip -4 route get 203.0.113.50 \
  from 10.20.4.50 \
  iif lan0
```

`iif lan0` indicates lookup for a packet **entering interface lan0**. An `iif lan0` rule may select a dedicated table; a `from 10.20.4.0/24` rule may also match since the forwarded packet's source is already known.

**Do not use this result to describe local sockets** on the gateway. `iif` introduces a condition that locally originated connections normally lack; use the packet model matching what you are testing.

### 16.1. OIF and Application Binding

Some sockets bind a device/interface (e.g., `SO_BINDTODEVICE`), representing a different condition than automatic interface selection. `ip route get ... oif eth1` constrains the lookup where supported by the kernel, yet **does not prove the application bound the device**.

### 16.2. The Reverse Path Is a Different Lookup from the Forward Path

Reply packets from a partner have reversed source and destination. Checking the return path requires inspecting **rules/routes where the reply arrives**, not simply swapping the two IPs in a command on the client host and assuming every Internet router obeys that result. A client host cannot read the partner's FIB.

## 17. Special Routes: unreachable, prohibit, blackhole, and throw

Not every route resolves to "via gateway." Route types to recognize:

| Route Type | General Behavior | Diagnostic Meaning |
|---|---|---|
| `unicast` | Forward via next hop/interface | Standard route |
| `local` | Destination is an address on this host | Does not go out a gateway to reach it |
| `unreachable` | Reports destination cannot be reached | Active policy rejection |
| `prohibit` | Administratively/policy denied | May return prohibited-style error |
| `blackhole` | Drops traffic silently without normal error reply | May appear as timeout |
| `throw` | Ends lookup in current table so rules continue | Used for controlled fallback |

Example table:

```text
unreachable 203.0.113.0/24
default via 10.20.4.1 dev eth1
```

A lookup to `203.0.113.50` can fail with unreachable even though a default route exists. The more specific route wins within the table. This differs from a physical gateway failing to answer ARP.

**Do not delete an `unreachable` route** without confirming it is not an intentional policy by the security/network owner.

## 18. Metric, Route Scope, and Protocol: Reading Meanings Correctly

Sample output:

```text
default via 192.0.2.1 dev eth0 proto dhcp metric 100
default via 10.20.4.1 dev eth1 proto static metric 200
10.20.4.0/24 dev eth1 proto kernel scope link src 10.20.4.18
```

- Two default routes in **the same table** can be prioritized by metric when both are valid.
- `proto dhcp` means the route was installed by DHCP, **not** that packets use UDP.
- `metric 100` has no units of ms or Mbps.
- Routes on a down interface may be removed/altered by the kernel or network manager; the output is a point-in-time snapshot.
- ECMP/nexthops can put multiple next hops in one route; reading one text line may miss per-flow variation.

On policy-routed networks, the rule picking another table usually overrides metrics between two tables. Always read **rules first**, then the route table selected by the matching rule.

## 19. IPv4 and IPv6 Have Separate Policy Routing

A DNS name can return both A and AAAA; an application might pick IPv6 even when a technician only tests IPv4. On Linux:

```bash
# Inspect IPv6 addresses (including temporary/deprecated if any)
ip -6 addr show

# IPv6 policy rules and all route tables
ip -6 rule show
ip -6 route show table all

# Simulate lookup to an IPv6 destination
ip -6 route get 2001:db8:50::50

# Simulate if the application binds a specific IPv6 source
ip -6 route get 2001:db8:50::50 from 2001:db8:20::18
```

IPv6 source selection depends on lifetimes, temporary addresses, prefix matching, and app choices. **Do not treat IPv4 source selection as a universal model for IPv6.** Kernel or app logic may pick a different IPv6 source/route under address selection policies.

### 19.1. If IPv4 Works While IPv6 Times Out

Check:

- Does the hostname return AAAA; which family did the live process pick?
- IPv6 default/ULA/GUA routes in the right namespace.
- `ip -6 rule` and kernel-selected IPv6 source.
- Interface/address states (tentative/deprecated, DAD).
- IPv6 firewalls and ICMPv6 Packet Too Big.
- Neighbor discovery, next-hop reachability, asymmetric routes.
- Does the server have an IPv6 listener and TLS virtual host?

Test `curl -4` and `curl -6` when authorized to **isolate the address family**; through an HTTP forward proxy, client family flags affect the hop to the proxy, not necessarily which family the proxy uses to reach the origin. Record the actual remote IP.

## 20. Multi-Address Interfaces: Multiple Source IPs on One NIC

One interface can hold multiple addresses:

```text
eth0:
  192.0.2.10/24
  192.0.2.11/24
  192.0.2.12/24
```

The connected route might show:

```text
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
```

An unspecified-source lookup typically returns `src 192.0.2.10`, yet an app binding `192.0.2.11` can open sockets with source `192.0.2.11` on the same NIC if policy and routes allow. The partner service might allowlist only `192.0.2.11`.

**How to investigate:**

1. `ip -br addr` and `ip addr show dev eth0`: verify assigned addresses, states, and families.
2. `ip route get DEST`: inspect the kernel's preferred source for an unbound lookup.
3. `ip route get DEST from 192.0.2.11`: simulate the specific source.
4. `ss -tanp` or socket logs: confirm the process's actual local address.
5. Outbound capture and NAT/proxy logs: confirm the actual source leaving the host.

Do not change route `src` right away when one service needs a different source: understand **how that service binds** and whether other apps would be impacted.

## 21. ECMP and Multipath: One Destination Can Have Multiple Next Hops

A route can contain equal-cost next hops:

```text
default
  nexthop via 192.0.2.1 dev eth0 weight 1
  nexthop via 10.20.4.1 dev eth1 weight 1
```

`ip route get DEST` may pick **one next hop** for the supplied parameters while other connections pick another next hop via flow hashing, kernel config, and protocol. Do not conclude "all connections to that IP use eth0" from one lookup when ECMP is present.

When suspecting partial connection failures:

- Capture actual source/destination ports, IP family, and protocol.
- When supported, test `route get` with different `ipproto`/`sport`/`dport`.
- Record `ip route show` and multipath/nexthop objects.
- Compare packet captures across each egress, not just a single `route get`.
- Check next-hop health and SNAT/IP allowlists per path.
- Compare connection success by 5-tuple, destination, and timestamp.

**Do not reset hash policy or remove nexthops** just to "pin one path" without verifying the fault and HA impact.

## 22. VRF: Different Routing Domains Yield Different Results

Linux VRF separates routing domains; interfaces can belong to different VRFs, and the kernel may use `l3mdev` policy. For example, the host has VRF `blue` for a partner link, while an app does not run/bind inside that VRF.

Read-only inspection when VRF is used:

```bash
# List VRFs if iproute2 supports it
ip -d link show type vrf

# Route table in VRF, syntax per iproute2 version
ip route show vrf blue

# Hypothetical lookup inside VRF when supported
ip route get vrf blue 203.0.113.50

# Inspect rules for l3mdev or other policies
ip rule show
```

If your version lacks that syntax, check the local tool's `help`/`man` rather than editing configs. Do not run `ip route get DEST` in the default VRF and claim an app in VRF `blue` takes that path.

### 22.1. VRF Is Not a Proxy or Namespace

VRF mainly switches route/L3 context, network namespaces isolate broader network stack components, and HTTP proxies establish separate connections. They can coexist, but are not interchangeable in diagnostic diagrams.

## 23. Network Namespaces: Host Routes Differ from Container Routes

An app running inside a container/pod may see:

```text
Inside container/pod:
  eth0 10.244.3.17/24
  default via 10.244.3.1 dev eth0

Host/node:
  eth0 192.0.2.10/24
  default via 192.0.2.1 dev eth0

CNI/host routing:
  Pod -> veth -> bridge/overlay/egress gateway -> SNAT
```

If an operator runs `ip route get` on the **host**, that lookup does not represent the lookup occurring **inside the pod namespace**.

### 23.1. Read-Only Commands in an Authorized Namespace

If a named namespace managed by the owner exists:

```bash
# Read-only route/rule inspection in an existing named network namespace
ip netns exec appns ip -br addr
ip netns exec appns ip -4 rule show
ip netns exec appns ip -4 route show table all
ip netns exec appns ip -4 route get 203.0.113.50
```

For a process's network namespace identified by PID, administrators may use `nsenter -t PID -n ...` **when authorized**, avoiding snooping on other users' PIDs or sensitive namespaces. Authorized example:

```bash
# PID=12345 is only an example; admin privileges may be required
sudo nsenter -t 12345 -n ip -4 route get 203.0.113.50
```

Running `nsenter` with `ip route get` observes routes in another namespace; it does not alter routes, though **namespace access itself requires authorization**.

### 23.2. Pod Policy Is More Than Linux Routing

Kubernetes NetworkPolicy/CNI, eBPF/tc/XDP, sidecars, cloud security groups, or service meshes can block or redirect traffic **after route lookup**. Thus, a pod `ip route get ... dev eth0` result does not prove packets pass CNI/firewalls or reach the destination.

A debug pod with different labels or service account may face different policies; test the real workload/namespace or note that it is only a control reference.

## 24. VPN Split Tunnel: Routes and Rules Change When VPN Connects

A VPN can install:

- Routes to specific private networks over the tunnel.
- A dedicated default route if full-tunnel.
- Policy rules selecting a VPN table by destination, mark, or source.
- Split-horizon DNS causing a hostname to resolve to a different private IP.
- Tunnel MTU/PMTU, encapsulation, route metrics, or VRF.

Example:

```text
Before VPN:
  api.partner.example -> 203.0.113.50
  route -> eth0 via 192.0.2.1, src 192.0.2.10

With VPN:
  api.partner.example -> 10.90.0.50
  route -> tun0, src 10.8.0.12
```

The two checks target **different destination IPs**; a route change is not automatically an error.

### 24.1. Controlled Verification Workflow

1. Confirm VPN state via system/owner without disabling a required VPN policy.
2. Record the actual DNS answer used by the failing process.
3. Read `ip rule show` and `ip route show table all` **while the VPN is connected**.
4. Run `ip route get` for the exact IP chosen by the app.
5. Check chosen source/interface, tunnel next hop, and MTU.
6. Inspect sockets/captures on the inner tunnel interface; the outer interface shows only encapsulated traffic.
7. If routing is correct yet HTTP is slow or times out, investigate NAT, ACLs, PMTU, and TCP/TLS rather than blaming policy routes.

### 24.2. Full Tunnel Does Not Necessarily Force Every Packet Over VPN

Some VPNs have approved bypass rules for management traffic, local subnets, or emergency routes. Seeing only a VPN default route in `ip route show` may miss exceptions in `ip rule`/fwmark. Follow approved policy; never add bypasses just to fix one API.

## 25. Asymmetric Return Paths and Source Policy

Assume a server has two uplinks:

```text
Client 198.51.100.50 --> Server NIC-A 192.0.2.10
                                      |
                               Server reply route
                                      |
                                      +--> NIC-B 10.20.4.18 ?
```

If requests arrive via NIC-A yet replies leave via NIC-B with a source disallowed by firewall/NAT/ISP policies, the client may never receive SYN-ACK. This is an example of **asymmetric routing**.

To isolate it:

- What exact destination/local address did the client connect to?
- Which source/local address is bound/accepted on the server socket?
- What is the server's route lookup back to the client IP **from the server socket's source**?
- Does `ip rule` match that source, mark, or VRF?
- Do captures on both NIC-A and NIC-B show SYN-ACK?
- Do stateful firewalls on ingress/egress permit asymmetric flows?
- Does SNAT/DNAT or a reverse proxy rewrite source/destination mid-path?

Example lookup for server reply toward client:

```bash
# Assuming server received the request on address 192.0.2.10
ip -4 route get 198.51.100.50 from 192.0.2.10
```

This simulates the server's reply route for that source, **not a firewall decision**. Confirming requires captures, socket local tuples, and logs.

### 25.1. Checking One-Way Routing Is Never Enough

A TCP flow requires both directions:

```text
Client SYN        -> Server
Client            <- Server SYN-ACK
Client ACK        -> Server
Application data  <-> Both directions
```

`ip route get SERVER` on the client proves only a hypothetical forward direction. The server may reply via a different path; you cannot infer the full return path from the client's FIB alone. When lacking access to the server or ISP, state clearly that **the return path was not observed**.

## 26. rp_filter: Reverse-Path Filtering Can Drop Packets

Linux IPv4 includes reverse-path source validation, typically configured via `rp_filter`. Overview:

| Value | Meaning |
|---|---|
| `0` | Disables reverse-path filtering under this mode |
| `1` | Strict mode: return path to source IP is expected to match the incoming interface per lookup |
| `2` | Loose mode: source is considered reachable via at least one interface per lookup |

This is a technical overview; effective behavior depends on kernel configuration, policy routing, and marks. On Linux, the effective value is typically the **maximum between `conf/all` and `conf/interface`**.

### 26.1. Reading Configuration Without Modifying It

```bash
# Read-only. Interface eth0 is an example; substitute real interface.
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# For policies using marks in reverse-path lookup, also check:
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth0.src_valid_mark
```

With `rp_filter=1` on an asymmetric path, inbound packets may be rejected because the reverse lookup picks a different interface than ingress. However, merely seeing strict mode **does not prove** packets were dropped. Verify via interface captures, counters/logs, and reverse route policy.

### 26.2. Why PBR and rp_filter Interact Subtly

Reverse-path validation can involve policy routing and marks per configuration, while packets arrive on a different interface than the kernel selects to reach the source. If source validation fails, packets never reach the application despite a valid forward route. When suspected, correlate packets and routes using the **actual mark/source/interface**; any change to `rp_filter` must be approved by the security/network owner due to anti-spoofing impact.

**Never recommend disabling `rp_filter` as a default fix.** Fix the routing/policy alignment in a controlled way, understanding security tradeoffs.

## 27. NAT/SNAT/DNAT: The IP in route get Is Not Always What the Outside Sees

### 27.1. SNAT at an Egress Gateway

```text
Client:
  10.20.4.18:51000 -> 203.0.113.50:443

Route on client:
  via 10.20.4.1 dev eth1 src 10.20.4.18

Gateway after SNAT:
  198.51.100.20:45001 -> 203.0.113.50:443
```

Remote allowlists must evaluate the **post-NAT public source**, not the client route's `src`. Policy routing that picks `eth1` properly can still be blocked remotely if the SNAT pool is wrong.

### 27.2. DNAT Makes the Router's Lookup Differ from the Original Destination

A gateway receiving packets for virtual address `198.51.100.100:443` may DNAT and forward them to backend `10.90.0.20:8443`. On the gateway, forwarding lookup occurs at the corresponding netfilter stage; routing to the post-DNAT backend need not match a lookup to the pre-DNAT VIP.

If a technician runs `ip route get VIP` and compares it to `FORWARD` logs for the backend, those two checks examine **different destinations at routing time**.

### 27.3. Conntrack and Two Tuples

On a NAT gateway, a connection has original and reply tuples plus mappings. Bounded read-only inspection when authorized:

```bash
# Read-only; may require privileges, must filter by source/destination/time
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50
```

`conntrack` helps correlate pre/post-NAT sources and ports, not replace `ip route`. Never flush conntrack to "retry" an unisolated fault.

## 28. Mandatory Proxy: Client Route Is Not Origin Route

A forward proxy splits traffic into **two paths/connections**:

```text
Client 10.20.4.18 -> Proxy 10.30.0.8:8080
Proxy public egress -> Origin 203.0.113.50:443
```

On the client, the right command to check the socket route to the proxy is:

```bash
ip -4 route get 10.30.0.8
```

Running `ip -4 route get 203.0.113.50` **does not describe the connection the client actually opens** if the app connects through the proxy. The proxy has its own DNS, routing, NAT, and source selection. Read proxy upstream logs/counters and run `route get` **on the proxy** when authorized.

If direct routing to the origin fails while the proxy route passes in a proxy-only environment, that may be an **intended security policy**, not a reason to add a direct default route.

### 28.1. Route Is Valid Yet CONNECT 403/407 Still Fails

- `407 Proxy Authentication Required`: proxy authentication, not routing.
- CONNECT `403`: proxy destination/identity policy, not a missing iproute2 route.
- CONNECT `200` then TLS to origin fails: CA/SNI/mTLS/proxy inspection; check TLS logs.
- Origin HTTP `403`: possible IP allowlist/authz behind the proxy.

**Do not edit routes when higher layers report clear proxy/HTTP errors** unless evidence proves an upstream leg has a wrong route.

## 29. Rules by UID, Interface, Port, and Observation Limits

Some systems have rules such as:

```text
90:    from all uidrange 1001-1001 lookup 100
100:   from all fwmark 0x20/0xff lookup 200
200:   from all iif lan0 lookup 300
32766: from all lookup main
```

Questions to ask:

- Does the **process's actual UID** fall inside the rule's range?
- Does the app run under a systemd service user, container user, or interactive shell?
- Is the mark actually applied to the real flow before route lookup?
- Does rule `iif lan0` apply to forwarded traffic or local processes?
- Are L4 selectors supported by this kernel and do port/protocol match?
- Does a lower-numbered priority rule match earlier and stop lookup?

A technician running `ip route get` from a shell with a different UID than the service may get a different result. Never assert "every process on the host uses the same route" when RPDB contains `uidrange`.

### 29.1. Observing UID/Process Without Exposing Data

When authorized:

```bash
# Local/remote sockets, UID or process depending on flags/permissions
ss -tanpe

# Inspect service process via authorized service management tools
# Do not post output containing full command lines/tokens to public tickets.
```

Never attach debuggers arbitrarily or dump environments containing secrets just to find a service UID. Use process owner/systemd unit metadata and socket tuples from trusted sources.

## 30. ECMP, Marks, and Source Ports: Why Two Requests to the Same Hostname Take Different Paths

If routes/policies use ECMP or multipath hashing, different source ports can choose different next hops. A single default `ip route get` **does not represent all connections**, especially under 5-tuple hashing.

When investigating "1 in 5 requests times out":

1. Collect 5-tuples of succeeding and failing requests.
2. Check destination A/AAAA records, DNS TTL, and proxy/edge.
3. Review routing tables/nexthop policies and kernel/config hashing behavior.
4. Where supported, test `route get` with the exact source and L4 fields.
5. Capture on every candidate egress interface.
6. Check NAT source/return paths, upstream health, and firewalls.
7. Do not blame every timeout on ECMP if TLS/backend logs show anomalies.

Success on one source port does not prove all source ports succeed.

## 31. Read-Only Command Set to Correlate Routes, Sockets, Firewalls, and Packets

Run **in the right namespace/VRF with appropriate permissions**:

```bash
# Interfaces/addresses
ip -br addr
ip -br link

# IPv4/IPv6 policy and routes
ip -4 rule show
ip -4 route show table all
ip -6 rule show
ip -6 route show table all

# Destination/source lookup
ip -4 route get 203.0.113.50
ip -4 route get 203.0.113.50 from 10.20.4.18

# Local socket addresses and peers
ss -tanp
ss -uanp

# Neighbor cache & interface stats
ip neigh show
ip -s link show dev eth1

# Kernel routing-related diagnostics if authorized
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:10:00' --no-pager
```

For egress firewalls, commands depend on platform:

```bash
# Read-only; may contain sensitive policy details
sudo nft -a list ruleset

# If system uses iptables or compatibility layer
sudo iptables -S
sudo iptables -t nat -S
```

Having no host nft/iptables rules **does not prove** there is no CNI/eBPF/cloud firewall/WAF or proxy policy. Restrict access and sharing of outputs per owner rules.

### 31.1. Packet Capture to Confirm Actual Source When Needed

In routing troubleshooting, capturing on the exact egress interface reveals the real source IP/port **prior to any external NAT**:

```bash
# Only within an authorized test window; limit to 100 packets and snaplen 128
sudo tcpdump -ni eth1 -tttt -s 128 -c 100 \
  'host 203.0.113.50 and tcp port 443'
```

Capturing does not prove packets reached the remote side; WAN sources after SNAT can differ. If zero packets appear, check the interface/BPF/time window, proxy, namespace, or pre-NIC drops. Absence of captured packets **does not automatically prove the app sent nothing**.

### 31.2. Reading Live Sockets During Connection

In `ss -tanp` output:

```text
ESTAB  0  0  10.20.4.18:52000  203.0.113.50:443
```

Local tuple `10.20.4.18:52000` is the socket's source before gateway NAT (in the inspected namespace). If output shows only `SYN-SENT` or nothing, check timing/duration: short-lived sockets may vanish before the snapshot.

**Never alter routing based on an old closed socket** without matching request IDs and timestamps.

## 32. Distinguishing Routing Errors from DNS, TCP, TLS, and HTTP Errors

| Symptom | Could Route/Source Be Involved? | Additional Data |
|---|---|---|
| DNS timeout to a specific resolver | Yes — route to resolver, interface/source | Real DNS server, UDP/TCP 53 or DoH |
| `Network is unreachable` | Yes — lookup found no valid route | `ip route get`, `ip rule`, selected table |
| `No route to host` | Possibly — route/prohibit/neighbor/ICMP | Neighbor, route type, packet/log |
| Repeated SYN-SENT, no SYN-ACK | Possibly — source allowlist/return path | Two-sided captures, firewall/NAT |
| Fast TCP refused | Route may be fine; check listener/RST | RST source, service listener |
| TLS certificate verify failed | Usually not routing, though wrong IP/endpoint can cause it | SNI, cert chain, DNS/remote IP |
| Proxy CONNECT 403/407 | Route to proxy may be fine; auth/policy failed | Proxy access log |
| HTTP 403 from origin | TCP/TLS reached origin; authz/allowlist may see wrong public source | Request ID, remote logs, NAT |
| HTTP 502/504 from gateway | Possibly upstream route or backend | Proxy upstream connect/TLS/timeouts |
| IPv6-only failure | Possibly IPv6 route/source/rp_filter/ACL | `ip -6 rule/get`, v6 capture |
| Single pod failing | Possibly namespace/CNI/source policy | Pod labels, CNI logs, namespace route |
| Low bandwidth despite right route | Routing does not tell throughput | RTT/loss, QoS, CPU, iperf3, app timing |

A route that is "right by design" **does not rule out** failures at subsequent steps; conversely, if TLS verified and the server returned 403 authz with a request ID, do not randomly open new routes.

## 33. Ten-Step Diagnostic Workflow

### Step 1 — Pin Down the Failing Request and Actual Target

Record source host/process/pod, hostname, real destination IP, IP family, port, protocol, request ID, and timestamp. If behind a proxy, record the proxy IP, not just the origin URL.

### Step 2 — Identify Network Namespace/VRF

Local service, container, pod, VRF, or VPN sandbox? Run `ip route`/`ip rule` in **the right context**; do not treat host routes as representative.

### Step 3 — Verify Available Source Addresses

Run `ip -br addr`, inspect IP/mask, interface states, multiple addresses, IPv6 tentative/deprecated flags, and service bind settings.

### Step 4 — Read RPDB Before Assuming the Default Route

Run `ip -4 rule show` or `ip -6 rule show`. Note priorities, selectors, tables/actions, marks/UID/l3mdev, and which conditions the live packet meets.

### Step 5 — Read Candidate Routing Tables

Run `ip route show table all`, focusing on `local`, `main`, and tables referenced by rules. Check prefixes, metrics, next hops, `src`, and route types.

### Step 6 — Perform Controlled Route Lookups

Run `ip route get DEST` first, then `ip route get DEST from SRC`; test `mark`/`iif`/`oif`/VRF only with evidence the flow uses them. Record the **assumed inputs** and result of each test.

### Step 7 — Verify Actual Source and Egress

Check `ss`, app logs, and, if needed, bounded `tcpdump` at egress. With NAT/proxies, record actual sources at each hop and the public source seen by the partner.

### Step 8 — Inspect Return Path and Blocking Policies

Check neighbor/NDP, firewall, `rp_filter`, stateful ACLs, SNAT/conntrack, ICMP, and partner allowlists. If SYN leaves yet no reply returns, gather evidence on both sides of the boundary.

### Step 9 — Separate Higher-Layer Errors

If TCP/TLS succeed, examine TLS verify/SNI, HTTP status, gRPC status, proxy 403/407, request IDs, and backend logs. Never loosen routes or firewalls when the root cause is app authorization.

### Step 10 — Conclude and Verify Under Control

Report what was proven, remaining hypotheses, owner, risks, and post-fix verification steps. Changes to PBR/routes/VRF/`rp_filter` require change control and a rollback plan; never edit production ad hoc.

## 34. Common Mistakes When Using ip route and ip rule

| Mistake | Why It Is Wrong | Right Practice |
|---|---|---|
| "`ip route show` has default eth0 so all packets use eth0" | RPDB may select another table | Check `ip rule` and routes in each table |
| "`route get` says `src X` so the app uses X" | App may bind or use VRF/namespace/mark | Check `ss`/capture/app config |
| "Rule `from X` catches every app on NIC with IP X" | Unbound local flows may not match | Compare lookup with/without `from`; check socket |
| "Metric 100 is faster than metric 200" | Metric has no speed or latency units | Understand intra-table selection; measure performance separately |
| "Default route beats /24 route" | Longest-prefix match applies per table | Identify the most specific route |
| "`default` table is the default route" | Table name differs from 0/0 prefix | Distinguish `lookup default` and `default via` |
| "Only `ip route show` is needed, not `ip rule`" | Misses source/fwmark/uid/VRF policies | Inspect both rules and tables |
| "`route get` proves port 443 is open" | Does not send real TCP/TLS traffic | Use sockets, captures, firewalls, curl/logs |
| "`src` in `route get` is the public egress IP" | NAT/proxy can translate IP/port | Check gateway/partner logs |
| "Simulating `mark` means the app carries that mark" | `route get mark` only tests an assumption | Verify mark source/hook |
| "Host route is fine so pod route is fine" | Namespaces/CNI/mesh differ | Run inside the app's real context |
| "IPv4 works so IPv6 works" | Rules/addresses/routes differ | Measure the actual family |
| "`iif` is the egress interface of a local app" | `iif` is the incoming interface in lookups | Separate `iif`/`oif` and local/forward |
| "One `route get` covers all ECMP flows" | Hashing depends on tuple/mark | Check individual flows and nexthops |
| "SYN went out so remote surely received it" | Drops/NAT/return path can differ | Capture both sides, check remote logs |
| "`rp_filter=1` alone proves packets dropped" | Needs reverse lookup/packet evidence | Correlate routes, counters, timestamps |
| "No route found so add a default gateway now" | May be an intentional policy block | Get owner approval after diagnosis |

## 35. Hypothesis and Controlled-Test Matrix

| Hypothesis | Prediction If True | Read-Only Test / Control | What Would Refute or Weaken It |
|---|---|---|---|
| Wrong automatic source chosen | `route get DEST` src differs from requirement | `route get DEST from SRC`, socket check | Socket uses right source and WAN capture matches |
| PBR `from` misses local app | Unbound lookup hits `main`, bound source hits table 100 | Compare two `route get` calls, app bind/logs | App actually binds and rule matches |
| Fwmark selects dedicated table | `route get mark 0x1` differs from unmarked | RPDB + mark provenance + capture | Flow carries no such mark |
| Wrong VRF/namespace | Host route differs from pod/VRF route | `ip netns exec` or `ip route get vrf` | Both real contexts output same path |
| Asymmetric return path | SYN enters NIC-A, SYN-ACK exits NIC-B | Server-side captures, `route get from local IP` | Reply takes the expected path and reaches client |
| `rp_filter` drop | Packet hits NIC, vanishes before socket, strict mode | sysctl, reverse lookup, counters | Packet reaches socket/app with no drop |
| Wrong SNAT public IP | Partner denies public source, host route looks good | conntrack/gateway/remote logs | Partner sees allowlisted IP and fails at TLS/HTTP |
| Mandatory proxy | App local socket goes to proxy, not origin | `ss`, proxy config/logs | App truly connects direct validly |
| Missing IPv6 route | IPv4 lookup OK, IPv6 unreachable | `ip -6 rule/get`, A/AAAA | IPv6 route valid and reply succeeds |
| One ECMP next hop broken | Failures correlate to hash/nexthop | 5-tuple capture, ECMP table | All next hops pass/fail equally |
| Valid route, firewall drop | SYN exits, no reply, ACL denies | Bounded captures/counters | Failure occurs at TLS/authz with HTTP response |
| Split-horizon DNS | Hostname resolves to private vs. public IP | Resolver/path output | Process uses exact intended IP |
| `prohibit` route type | FIB returns administrative reject | `ip route get`, table/rule type | Lookup succeeds, error is downstream |

Never rely on one command to "prove" every hypothesis. A strong test specifies concrete predictions and discriminating evidence.

## 36. Practical Case A — main Default on eth0, but App Needs eth1

### Symptom

An app on a dual-NIC host times out calling a partner API. Table `main` defaults via `eth0`, table `100` defaults via `eth1`, and RPDB has a source rule.

```text
ip -4 rule show:
  0:     from all lookup local
  100:   from 10.20.4.0/24 lookup 100
  32766: from all lookup main

ip route get 203.0.113.50:
  203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 from 10.20.4.18:
  203.0.113.50 from 10.20.4.18 via 10.20.4.1 dev eth1
```

### Analysis

The two lookups differ because `from` is **a supplied input attribute**. The service might not bind `10.20.4.18`, so it actually routes out `eth0`. However, lookups alone are not conclusive proof.

### Verification

Read the socket's local address via `ss -tanp` during a request; run bounded captures on `eth0`/`eth1`; check which source IP the partner allowlists. If the app does not bind, the app/network owner must decide how to configure source/policy per design rather than flipping the host's main default route.

## 37. Practical Case B — Numerically Lower Rule Priority Beats Higher Priority

### Data

```text
100: from 10.20.4.0/24 lookup 100
200: from all lookup 200
32766: from all lookup main

table 100: default via 10.20.4.1 dev eth1
table 200: default via 192.0.2.1 dev eth0
```

Someone sees `table 200` has metric 10 and `table 100` has metric 200, so they think table 200 wins.

### Analysis

Rule **priority 100** is evaluated before priority 200. When the source matches `10.20.4/24` and table 100 returns a valid route, metrics across the two tables are not compared as one combined list.

### Conclusion

Read rule order, match conditions, and routes inside the selected table. Metric is a route attribute, **not a substitute for RPDB priority**.

## 38. Practical Case C — Rule Matches, but Table Lacks a Route

### Data

```text
100: from 10.20.4.0/24 lookup 100
32766: from all lookup main

table 100:
  10.90.0.0/16 via 10.20.4.1 dev eth1

table main:
  default via 192.0.2.1 dev eth0
```

Flow `10.20.4.18 → 203.0.113.50` matches rule 100, yet table 100 has no route to `203.0.113.50`.

### Analysis

When lookup in table 100 finds no terminating match, RPDB can continue and select the default route in `main`. Thus, "rule matched" is different from "that table routed the packet."

### Evidence

Run `ip route get 203.0.113.50 from 10.20.4.18` and inspect all relevant tables; never judge from a rule line alone.

## 39. Practical Case D — Post-SNAT Source IP Differs from route get

### Symptom

Host `10.20.4.18` sees `src 10.20.4.18` in `ip route get`, yet partner logs record source `198.51.100.20` and deny it because only `198.51.100.10` is allowlisted.

### Analysis

The egress gateway SNATed the private source to a different public address. Client-side `route get` **cannot reveal post-gateway public sources**.

### Verification

Using the exact connection tuple, read NAT/conntrack or egress firewall logs, remote request ID, and public source; if the public IP violates design, file a change request with the right owner. Do not ask the partner to allowlist private IPs or change client routes arbitrarily.

## 40. Practical Case E — DNS Returns AAAA; IPv6 Route Differs from IPv4

### Data

```text
api.partner.example:
  A    203.0.113.50
  AAAA 2001:db8:50::50

IPv4 ip route get: via eth1, src 10.20.4.18
IPv6 ip route get: network unreachable
```

### Analysis

The app may pick IPv6 and fail before TCP; a technician checking only IPv4 routes misses the divergence.

### Verification

Record the resolved/remote IP actually used, `ip -6 route show table all`, `ip -6 rule show`, `ip -6 route get`, and IPv6 addresses. If policy supports IPv4 only, resolve with the app/DNS/network owners per architecture rather than blindly deleting AAAA or disabling IPv6 system-wide.

## 41. Practical Case F — Pod Route Differs from Node Host Route

### Symptom

A Kubernetes node defaults via `eth0`, and a pod defaults via `eth0` inside the pod namespace (actually a veth); CNI egress gateway policy may steer traffic afterward. An operator runs `ip route get` on the node and insists pods always exit with the node IP.

### Analysis

Node and pod are **two separate network namespaces**, and CNI can apply SNAT/overlay/egress gateways. Sharing the interface name `eth0` does not mean sharing the NIC or routing table.

### Verification

Within authorized scope, run route/rule checks inside the pod namespace, record pod IP, veth/sidecar, CNI policies, and NAT mappings; verify the public egress IP at the final hop. Never extrapolate from node host IPs or debug pods with mismatched labels.

## 42. Practical Case G — Only fwmark 0x1 Selects VPN

### Data

```text
110: from all fwmark 0x1 lookup 200

ip route get 203.0.113.50:
  via 192.0.2.1 dev eth0 src 192.0.2.10

ip route get 203.0.113.50 mark 0x1:
  via 10.20.4.1 dev tun0 src 10.8.0.12
```

### Analysis

Lookups with and without a mark differ; however, that **does not prove** real HTTPS requests actually receive mark `0x1`.

### Verification

Find the rule/hook/owner applying the mark, service UID/port conditions, and timing relative to route lookup; correlate live sockets, egress captures, and logs. Do not alter firewall marks to test.

## 43. Practical Case H — SYN-ACK Exits Wrong Interface on Multi-NIC Server

### Symptom

TCP SYN arrives at the server on NIC-A, and the server replies with SYN-ACK on NIC-B; client times out. Server `ip route get CLIENT from SERVER_IP` selects NIC-B via source policy.

### Analysis

Asymmetric return paths can trigger ACLs/stateful firewalls, upstream anti-spoofing, NAT failures, or routing problems. However, asymmetry is not **automatically** broken if path devices are configured to allow it.

### Verification

Capture both directions on client/server/gateway, verify TCP tuples, routes/rules/marks, firewall counters, and post-NAT source IPs. Conclude a boundary drop only when packets enter one side and fail to leave the other under reliable capture conditions.

## 44. Practical Case I — Strict rp_filter Meets Asymmetric Route

### Data

A Linux router receives a packet on `eth1`, yet reverse lookup toward the client source selects `eth0`; effective configuration has `rp_filter=1`.

### Analysis

Strict source validation risks dropping the packet. However, the configuration alone does not prove **that specific packet** was dropped; correlate counters/captures and policy routes under live conditions.

### Handling

The owner should review return-path architecture, marks/`src_valid_mark`, and anti-spoofing rules. **Do not globally disable `rp_filter`** just because a packet failed to reach a socket.

## 45. Practical Case J — route get Origin IP Is Irrelevant Behind a Proxy

### Symptom

An app sets `HTTPS_PROXY=http://10.30.0.8:8080`. A technician sees `ip route get 203.0.113.50` has no route, yet the app still occasionally gets HTTP 200 from the origin.

### Explanation

The app **does not connect directly to the origin**. Its local socket connects to `10.30.0.8:8080`; the proxy opens the upstream connection with its own routing/DNS/NAT. Direct client routes to the origin may intentionally be absent or blocked by policy.

### Verification

Check the process's actual proxy mode, `ss` showing destination proxy, `ip route get 10.30.0.8`, and proxy upstream logs. Never bypass the proxy as a "fix."

## 46. Practical Case K — Different Source Ports Hit Different ECMP Next Hops

### Data

An API fails roughly 1 in 4 connections. Failing flows hash to next hop B, while successful flows hit A. Destination IP is identical, only source ports vary.

### Analysis

ECMP distributes flows by hash; an issue on one next hop/link/allowlist produces intermittent failures. One `ip route get DEST` cannot represent every flow.

### Test

Record exact 5-tuples, routes/nexthops, captures, and counters per path, plus `ip route get` with L4 fields if supported. After the owner fixes B, test multiple connections varying source ports rather than a single successful request.

## 47. Practical Case L — Valid Route, Wrong TLS Certificate

### Evidence

`ip route get 203.0.113.50` returns the expected VPN route and source; TCP handshake completes. Client `curl` reports certificate hostname mismatch; the server presents another vhost's certificate.

### Analysis

Route lookup does not validate TLS identity. DNS/SNI/hostname, reverse proxy, or cert config may be wrong, yet nothing indicates a routing change is needed based on a TLS error alone.

### Conclusion

Inspect hostname, SNI, certificate SAN/chain, ALPN, and proxy ingress logs; do not treat `curl -k` as "fixed" and do not adjust routes without proof of misrouting.

## 48. Practical Case M — unreachable Route Blocks Specific Destination

### Data

```text
table 100:
  unreachable 203.0.113.0/24
  default via 10.20.4.1 dev eth1
```

A client source matches rule lookup into table 100; TCP to `203.0.113.50` fails fast rather than timing out.

### Analysis

The specific `unreachable` route overrides the default route and terminates lookup with an error. This may be an **intentional security policy**, distinct from a gateway lacking connectivity.

### Handling

Document the route type, table/rule, owner, and policy rationale; do not delete `unreachable` or "temporarily open" the network to test.

## 49. Practical Case N — uidrange Routes Service Differently from Shell

### Data

The technician's UID 1000 shell sees `ip route get` pick `eth0`; the systemd service at UID 1001 routes via `eth1` due to rule `uidrange 1001-1001 lookup 100`.

### Analysis

Lookups under a different user context can diverge from the service's lookup. Depending on tool support, `route get` simulates the current UID or supplied context, yet does not verify the service's actual identity, marks, or sockets.

### Verification

Inspect `ip rule`, unit/service metadata, socket local addresses, and egress captures. Avoid testing as an admin account and treating it as proof of daemon behavior.

## 50. Route and Source Address Diagnostic Report Template

```text
Incident: HTTPS request from app-vpn-worker times out
Window: 2026-12-08T10:05:00+07:00 .. 10:15:00+07:00
Source context:
  Linux worker app-vpn-worker-07
  namespace: host (verified)
  UID/process: service account confirmed; secrets not logged
Target:
  hostname api.partner.example
  resolved IPv4 used by process 203.0.113.50
  TCP destination port 443
Network:
  eth0 192.0.2.10/24
  eth1 10.20.4.18/24
RPDB:
  priority 100 from 10.20.4.0/24 lookup 100
  priority 32766 from all lookup main
Table main:
  default via 192.0.2.1 dev eth0
Table 100:
  default via 10.20.4.1 dev eth1 src 10.20.4.18
Lookup without source:
  ip route get 203.0.113.50
  -> via 192.0.2.1 dev eth0 src 192.0.2.10
Lookup with source:
  ip route get 203.0.113.50 from 10.20.4.18
  -> via 10.20.4.1 dev eth1
Actual app socket:
  local=192.0.2.10:52000; remote=203.0.113.50:443
Packet evidence:
  bounded capture sees SYN on eth0, no matching SYN on eth1
  gateway/remote evidence not yet available
Assessment:
  Local application uses source/address path through main route,
  inconsistent with design expecting VPN source 10.20.4.18
Not yet proved:
  Whether firewall/remote will accept VPN route after correction
Owner:
  App/network team; review binding/policy design and change control
Verification:
  Recheck source socket, route lookup with actual attributes,
  two-sided packet path, TCP/TLS verification, HTTP status
Security:
  No route/fwmark/rp_filter modification performed during diagnosis
```

This template is a **hypothetical scenario**, not a live log. If actual sockets/captures were not observed, record `UNKNOWN` rather than assuming a `from` rule applied.

## 51. Self-Practice Exercises with Answers

### Exercise 1 — How does ip route show differ from ip rule show?

**Answer:** `ip route show` usually prints entries in the default routing table (normally `main`); `ip rule show` prints RPDB selector/action order, determining which tables are tried. Diagnosing policy routing requires inspecting **both rules and routes inside each relevant table**.

### Exercise 2 — Is `src` in route output the post-NAT public IP?

**Answer:** Not by default. `src` is the preferred/selected source for host-local lookups. Final public source may change at an SNAT gateway/proxy; check NAT/remote logs.

### Exercise 3 — Two route get outputs differ when adding from

**Prompt:** `route get DEST` picks `eth0`; `route get DEST from 10.20.4.18` picks `eth1`.

**Answer:** Source IP is an input that changes the policy-routing path. Do not claim the app uses `eth1` until verifying the app binds/selects `10.20.4.18` or forwarded packets carry that source.

### Exercise 4 — Rule 100 vs. rule 200: which is evaluated first?

**Answer:** The rule with the **lower priority number** (`100`) is generally evaluated first. Do not compare route metrics 100/200 to reorder RPDB rules.

### Exercise 5 — A rule matches, but its table has no default route

**Answer:** If lookup produces no terminating result, RPDB can continue to the next rule and match a route in another table. Inspect table entries, route types, and live `ip route get`.

### Exercise 6 — Table 100 holds both /32 and /0 routes to the same target

**Answer:** The more specific `/32` route is normally chosen within that table for that target. Rules pick the table first, then prefix selection occurs inside it; routes across all tables are not pooled into one global list.

### Exercise 7 — Are the `default` table and the default route the same?

**Answer:** No. `lookup default` queries a table named `default`; `default via ...` is a `0/0` prefix route that can live in `main`, table 100, or elsewhere.

### Exercise 8 — Does metric 100 mean 100 ms latency?

**Answer:** False. Route metric is a route-selection preference value, carrying no units of time or bandwidth. Measuring RTT or throughput requires dedicated network measurements.

### Exercise 9 — Does `ip route get DEST mark 0x1` tag the app with a mark?

**Answer:** No. It merely simulates a lookup assuming the flow **already has that mark**. Verify the real mark source, mask, and timing in the live packet path.

### Exercise 10 — Does `ip route get DEST iif lan0` mean a local app sends out lan0?

**Answer:** No. `iif` denotes the **incoming interface** in a lookup, primarily for forwarded paths. Locally originated sockets require a different model; do not confuse `iif` with `oif`.

### Exercise 11 — Does `ip route get DEST` send a TCP SYN?

**Answer:** No. It queries the kernel's route lookup and does not verify gateway reachability, open ports, or TLS/HTTP success.

### Exercise 12 — IPv4 route is OK, yet app fails when hostname has AAAA

**Answer:** Check the actual IP selected by the app, `ip -6 rule`, `ip -6 route get`, IPv6 sources/ACLs/PMTU, and listeners. IPv4 routing does not prove IPv6 works.

### Exercise 13 — Can host ip route get and pod ip route get differ?

**Answer:** Yes. Each network namespace has its own routes, rules, interfaces, and addresses; CNI/sidecars/egress gateways may further alter later hops. Always inspect the right namespace.

### Exercise 14 — VRF blue has a route, while the host default VRF does not

**Answer:** An app inside VRF `blue` can use a different path than a process in the default VRF. Check `ip route show vrf blue` and VRF lookups where supported; confirm the app actually runs/binds in that VRF.

### Exercise 15 — Why does a forwarded packet's source differ from the route's preferred source?

**Answer:** A router normally preserves the client's source IP when forwarding; route `src` sets preferred source for router-originated packets. Only NAT or explicit translation alters forwarded packet sources.

### Exercise 16 — `unreachable 203.0.113.0/24` alongside a default route in the table

**Answer:** The more specific `unreachable` route rejects destinations in that `/24` despite the default route. Never delete it before confirming whether it is intentional policy.

### Exercise 17 — SNAT makes the partner see another public IP

**Answer:** Client `ip route get` shows client-local private source/routing. Inspect NAT/conntrack/egress logs for the post-NAT public source, then verify allowlists and return paths.

### Exercise 18 — With HTTPS proxy enabled, should we run route get to origin IP on client?

**Answer:** Check the route to the **proxy IP** first, since the client opens its socket to the proxy; the proxy connects to the origin separately. Client `route get origin` may be unrelated to the real request path.

### Exercise 19 — One source port succeeds, another times out on ECMP

**Answer:** ECMP/hashing/policy may pick different next hops by tuple. Record 5-tuples, routes/nexthops, captures, and logs per path rather than relying on one default `route get`.

### Exercise 20 — Which commands inspect strict rp_filter?

**Answer:** Use `sysctl net.ipv4.conf.all.rp_filter` and `sysctl net.ipv4.conf.IFACE.rp_filter` (plus `src_valid_mark` if marks apply), **read-only**. Concluding a drop requires packet/counter/reverse-lookup evidence; never disable `rp_filter` by default.

### Exercise 21 — `ss` shows no socket; does that mean the app never connected?

**Answer:** Not necessarily. Sockets can be short-lived, already closed, in another namespace, or missing process metadata due to permissions. Correlate app logs, request IDs, timings, and bounded captures.

### Exercise 22 — route get looks right, yet TCP SYN retransmits

**Answer:** Could be firewall, NAT, neighbor, return path, remote listener, or downstream routing. Capture at egress and boundary edges and check firewall/remote logs; route lookup does not measure connectivity.

### Exercise 23 — Should we run `ip route flush cache` to "refresh" during diagnosis?

**Answer:** Not unilaterally. It is not a read-only command and can affect state/evidence. Inspect `ip route get`, `ip rule`, route tables, counters, and policy ownership first.

### Exercise 24 — Service UID 1001 uses table 100, shell UID 1000 uses main

**Answer:** A `uidrange` rule or per-process policy can cause divergence. Observe the real service rather than treating an admin shell's lookup as universal truth.

### Exercise 25 — When do we have sufficient grounds to claim "root cause is policy routing"?

**Answer:** When an evidence chain connects: specific rule/table selector + actual flow attributes + chosen route/source conflicting with design + packet/log confirmation at that boundary + control test or post-approved-change verification. One `ip route show` command is never enough.

## 52. Checklist Before Reporting a Cause

- [ ] Recorded source process/pod/namespace/VRF, UID if relevant, IP family, timestamp, and request ID.
- [ ] Recorded hostname **and actual destination IP** chosen by the app; accounted for A/AAAA/split DNS/proxy.
- [ ] Checked `ip -br addr`, interface/address states, and source candidates.
- [ ] Read `ip -4 rule show` / `ip -6 rule show` before settling on the `main` default.
- [ ] Read `ip route show table all` and all tables referenced by RPDB.
- [ ] Distinguished 0/0 default routes from the table named `default`.
- [ ] Noted rule priorities, selectors (`from`/`to`/`fwmark`/`iif`/`uidrange`/`l3mdev`), and actual match conditions.
- [ ] Compared `ip route get DEST` vs. `ip route get DEST from SRC` when suspecting source-based routing.
- [ ] Did not treat route `src` as app bind or post-SNAT public source.
- [ ] For forwarded packets, simulated `iif` with the actual input interface and original source.
- [ ] With ECMP, evaluated 5-tuples/nexthops rather than generalizing from a single lookup.
- [ ] With VPNs, recorded tunnel state, policy tables, MTU, DNS, and post-connect source/routes.
- [ ] With VRFs/containers, verified routes/rules in the app's exact context.
- [ ] With IPv6, evaluated IPv6 rules/routes/sources independently from IPv4.
- [ ] With special routes, recognized `unreachable`/`prohibit`/`blackhole`/`throw` without editing immediately.
- [ ] Correlated socket local addresses, egress captures, next-hop neighbors, and firewall counters.
- [ ] With NAT/proxies, separated pre/post-translation sources and independent connections.
- [ ] With asymmetric paths, inspected reply routes and `rp_filter`/marks on the right host.
- [ ] Did not treat a valid route lookup as DNS/TCP/TLS/HTTP success.
- [ ] Documented evidence, uncertainty, owner, approved plan, and post-fix verification.
- [ ] Used zero route/rule/`rp_filter`/firewall/conntrack modifying commands when tasked only with diagnosis.

**Conclusion:** To determine **which route and source IP Linux selects**, running `ip route show` and pointing at the default gateway is not enough. Inspect `ip rule` by priority to see which tables/actions apply, read entries and prefixes/metrics inside those tables, run `ip route get` with **exact destination, source, and flow attributes** to simulate, and then verify actual source/interface via sockets and packets in the right namespace/VRF. Always distinguish route-suggested `src` from app-bound sources and post-NAT/proxy public IPs, and never overlook IPv6, fwmarks, ECMP, or return paths. That is evidence-based routing isolation aligned with the `NETWORK_TROUBLESHOOTING` module.
