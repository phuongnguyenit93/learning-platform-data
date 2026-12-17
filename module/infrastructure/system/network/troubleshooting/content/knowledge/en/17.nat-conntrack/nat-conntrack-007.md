# Correlating Post-NAT Source Addresses with Firewall Rules and Logs

An application host on the internal network connects to an API over HTTPS, yet the partner's API logs requests arriving from a public IP address **different** from the application host's IP. During a gateway migration, many requests begin getting rejected by an allowlist. The engineering team inspects firewall logs on the LAN, sees source `10.20.4.18` "was ACCEPTED," and concludes the firewall is unrelated. However, the partner's firewall logs source `198.51.100.10`, while its allowlist contains only `198.51.100.9`.

The two logs do not necessarily contradict each other: **the same connection can be logged under its pre-NAT source address at one point and its post-NAT source address at another**. To determine where and why traffic is blocked, you must reconstruct the path, where address translation happens, conntrack mappings, policy evaluation order, and when each log record was generated.

This lesson belongs to the **NAT and Conntrack** chapter of the `NETWORK_TROUBLESHOOTING` module. It trains a hypothesis-driven, test-and-evidence workflow: from symptoms and blast radius to DNS, IP, routing, TCP/UDP, TLS, and HTTP—using read-only configuration, counters, packet captures, and logs to isolate root cause rather than altering firewalls or NAT by guesswork.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **pre-SNAT** source addresses, **post-SNAT** source addresses, post-PAT source ports, and addresses observed at each capture point.
2. Explain the roles of SNAT, MASQUERADE, DNAT, connection tracking, and reverse translation on the return path.
3. Read a `conntrack` entry containing an **original tuple** and **reply tuple** without mistaking them for two independent sessions.
4. Correlate firewall policies at the exact evaluation stage: LAN/FORWARD, POSTROUTING/SNAT, WAN, external firewall/cloud ACLs, and server.
5. Match logs using protocol, pre/post-NAT source/port, destination/port, timestamps, NAT session mappings, and request IDs.
6. Recognize public-IP allowlist mismatches, missing mappings, asymmetric routing, state-table expiration/exhaustion, reverse NAT issues, and proxies.
7. Use `ip route get`, `nft`, `iptables`, `conntrack`, `ss`, `tcpdump`, and application logs within authorized scope.
8. State scoped conclusions, propose verification at the authoritative config owner, and protect log data.

> **Illustrative data:** IPs `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation blocks. Private networks `10.20.0.0/16` and `10.30.0.0/16` here are also examples. Do not run tests against illustrative addresses outside a lab. Run observation commands only on authorized devices; never delete conntrack entries, load firewall rules, disable state tracking, or generate heavy test load in production.

---

## 1. One Connection, Multiple Source Addresses

Consider a TCP/443 flow from an internal host to an external partner API:

```text
Client                             NAT Gateway                       Partner API
10.20.4.18:51514                   LAN: 10.20.0.1                     203.0.113.50:443
                                   WAN: 198.51.100.10
    |                                    |                                    |
    | SYN src=10.20.4.18:51514          |                                    |
    | dst=203.0.113.50:443 ------------>|                                    |
    |                                    | SNAT/PAT                           |
    |                                    | 10.20.4.18:51514                  |
    |                                    | -> 198.51.100.10:45001           |
    |                                    |                                    |
    |                                    | SYN src=198.51.100.10:45001       |
    |                                    | dst=203.0.113.50:443 ------------>|
    |                                    |                                    |
    |                                    |<--- SYN-ACK to 198.51.100.10:45001|
    |<---- SYN-ACK to 10.20.4.18:51514  | Reverse NAT                        |
    |                                    |                                    |
```

All ports and IPs in the diagram are for learning; SNAT is **not required to change the port** from `51514` to `45001`. When needed to avoid mapping collisions or by policy, the gateway may rewrite the source port (PAT/NAPT). In other cases, the port stays unchanged.

View from each location:

| Observation Point | Outbound Source IP:port | Destination IP:port | Why |
|---|---|---|---|
| Application host, local socket | `10.20.4.18:51514` | `203.0.113.50:443` | Before SNAT |
| Gateway LAN interface | `10.20.4.18:51514` | `203.0.113.50:443` | Packet arrives before POSTROUTING SNAT |
| WAN interface post-SNAT | `198.51.100.10:45001` | `203.0.113.50:443` | Packet has rewritten source IP and possibly port |
| Partner-side firewall | `198.51.100.10:45001` | `203.0.113.50:443` | Knows only post-NAT source unless extra logs exist |
| Partner-side API/access log | Usually `198.51.100.10` or proxy/LB IP | Virtual host/path | Depends on connection termination, proxy headers, and logging |

**Key point:** The same request can be logged as "ACCEPT source `10.20.4.18`" on the internal firewall and "DROP source `198.51.100.10`" on the partner firewall. Both can be accurate. To compare properly, know **whether each log was emitted before or after address translation**.

### 1.1. What Has Been Proven?

If the gateway LAN sees SYN from `10.20.4.18` and WAN sees SYN rewritten to source `198.51.100.10`, there is evidence SNAT ran on the measured path. If the partner API returns `HTTP 403` with logs stating that public source is missing from its allowlist, the cause may be destination policy rejecting the **post-NAT source**, not a client IP stack failure.

Conversely, if no packet appears on WAN, an `iptables ACCEPT` log line alone does not prove actual NAT/routing behavior. Check packets, rule counters, state, and the exact egress interface.

### 1.2. Questions That Must Be Kept Separate

- **Who is the logical client?** The application/user/workload making the request.
- **What is the pre-NAT source IP?** The client-side socket address on the measured path.
- **What is the post-NAT source IP and port?** The actual source observed past the translation boundary.
- **Who enforces the allowlist?** Gateway, remote firewall, load balancer, or application?
- **At which stage did the log record the address?** Pre-translation, post-translation, or forwarded by a proxy?
- **Why was the request rejected?** ACL, missing route, conntrack/NAT state, TLS/HTTP auth, or backend?

Never substitute one answer for all of them.

## 2. Distinguishing SNAT, MASQUERADE, DNAT, and PAT

### 2.1. Source NAT (SNAT)

**SNAT** rewrites the source IP (and sometimes source port) of packets crossing a gateway.

```text
Before: 10.20.4.18:51514 -> 203.0.113.50:443
After:  198.51.100.10:45001 -> 203.0.113.50:443
```

The destination normally sees `198.51.100.10`, not the private source `10.20.4.18`. That public IP may be shared by many clients, so a public source IP is **not a unique identifier for a single user or process**.

### 2.2. MASQUERADE

In Linux netfilter, `MASQUERADE` is an SNAT variant that typically uses the egress interface's address and helps when that address can change. Implementation details and address/network events can affect state; never assume every `MASQUERADE` rule uses the exact same IP at all times.

Inspect actual rules, routes, and WAN packets to confirm the specific source. If a gateway has multiple WAN IPs, the IP seen remotely can shift with the active path or effective source address.

### 2.3. Port Address Translation (PAT/NAPT)

Multiple internal clients sharing one public IP can connect to the same `server:443`:

```text
10.20.4.18:51514 -> 203.0.113.50:443
    SNAT -> 198.51.100.10:45001 -> 203.0.113.50:443

10.20.4.19:51514 -> 203.0.113.50:443
    SNAT -> 198.51.100.10:45002 -> 203.0.113.50:443
```

Both clients used the same private source port, yet NAT chose different external source ports to keep mappings distinct. Knowing only "public IP = `198.51.100.10`" is insufficient to match a request to a client; you need **port, protocol, destination IP, timestamp, and NAT mapping**.

### 2.4. Destination NAT (DNAT) and Observation-Point Confusion

**DNAT** rewrites the **destination** address/port; e.g., public VIP `203.0.113.80:443` forwarded to backend `10.30.8.12:8443`.

```text
Before DNAT: 198.51.100.25:45100 -> 203.0.113.80:443
After DNAT:  198.51.100.25:45100 -> 10.30.8.12:8443
```

The source may stay intact or **additionally be SNATed** depending on design (hairpin NAT, symmetric replies, proxies, or policies). Pure DNAT does not require modifying the source. When a firewall logs the private destination while the client called the public VIP, do not assume the two logs belong to different connections.

### 2.5. NAT Is Not the Same as a Forward Proxy

An **SNAT router** forwards the **same transport session** with rewritten addresses/ports. An **HTTP forward proxy** or L7 reverse proxy **terminates one connection and opens a second connection**. On the backend, the source IP is normally the **proxy's IP**—not simply a NATed client IP.

```text
Client 10.20.4.18:51514 -> Proxy 10.30.0.8:3128  [Session A]
Proxy 10.30.0.8:47212 -> Origin 203.0.113.50:443 [Session B]
```

If the proxy also traverses NAT, the backend may see the **proxy's public egress IP**. Always check how many **sessions** exist and trace request IDs before attributing a source.

## 3. What Does Connection Tracking Remember?

### 3.1. Conntrack Tracks Flows; NAT Attaches Mappings

In Linux netfilter, connection tracking (conntrack) tracks packets belonging to the same flow, relative TCP/UDP/ICMP state, and original/reply tuples. NAT usually relies on the established mapping to handle subsequent packets and return traffic consistently.

**NAT and conntrack are tightly linked but distinct**:

- **Conntrack:** tracks tuples, state, timeouts, counters (if enabled), and some NAT state.
- **NAT:** decides and applies IP/port rewrites per rules/policies and state.
- **Firewall filter:** decides ACCEPT/DROP/REJECT by hook, priority, tuple, conntrack state, and other criteria.
- **Routing:** selects egress/next hop, affecting which path packets take and which NAT rules match.

Having a conntrack entry does not prove the remote app received the request. It may reflect only one observed direction or an incomplete handshake.

### 3.2. Original Tuple and Reply Tuple of an SNAT Flow

A common `conntrack -L` entry layout:

```text
tcp 6 431999 ESTABLISHED
src=10.20.4.18 dst=203.0.113.50 sport=51514 dport=443
src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001
[ASSURED] mark=0 use=1
```

This is hypothetical data; real lines may print **on a single line**, include extra flags/counters, or vary by `conntrack` version.

Explanation:

- **First tuple (original direction):** internal source `10.20.4.18:51514` sending to `203.0.113.50:443`.
- **Second tuple (reply direction):** remote side replying from `203.0.113.50:443` toward `198.51.100.10:45001` on WAN. It shows the public IP/port tied to the SNAT mapping.
- When replies cross the gateway, reverse NAT rewrites destination `198.51.100.10:45001` back to `10.20.4.18:51514`.
- `ESTABLISHED` and `ASSURED` are tracker-observed states/flags; they **do not prove TLS/HTTP transactions succeeded**.

**Do not read these two tuples as two independent TCP connections.** They describe the two linked directions of **one conntrack entry**. By contrast, an L7 proxy creates separate entries with distinct handshakes, source ports, and timeouts.

### 3.3. NAT Can Change the Port or Keep It Unchanged

If the reply tuple reads `dst=198.51.100.10 dport=51514`, the post-NAT port stayed preserved. If it reads `dport=45001`, the gateway picked a different port mapping. Never fabricate tuples by assuming "SNAT always rewrites the port."

### 3.4. TCP and UDP Conntrack States

| State / Concept | Useful Interpretation | What It Does Not Mean |
|---|---|---|
| `NEW` | Packet seen starting a tracked flow/connection | Server app is ready |
| `ESTABLISHED` (ct state) | Tracker observed replied/established flow per protocol | HTTP/TLS/DB success |
| `RELATED` | Packet/flow tied to an existing flow, e.g., certain ICMP errors | All errors are automatically allowed |
| `INVALID` | Tracker cannot match a valid packet to expected state | Definitive proof of malicious packet |
| `UNTRACKED` | Traffic bypassed tracking by rule/config | Lacks conntrack so it definitely didn't traverse network |
| `UNREPLIED` (entry display) | Tracker has not seen a matching reply yet | Server definitely didn't reply; could be capture mismatch |
| `ASSURED` | Tracker marked flow per implementation rules | Business request succeeded |

For **UDP**, there is no TCP three-way handshake. Conntrack still tracks tuples and lifetimes and can tell if replies were seen, yet cannot verify the **UDP application processed it cleanly**. When QUIC/HTTP/3 fails after idle, UDP state/timeouts are a candidate—correlate with QUIC logs and real packets.

### 3.5. Conntrack Lifetimes Vary by Protocol and State

TCP state timers and UDP timeouts differ across kernels, appliances, and firewall policies. On Linux, conntrack entries can expire when idle or be evicted under table pressure. Do not confuse:

- **Connection reuse:** the application thinks the session is still usable.
- **NAT/conntrack timeout:** the gateway may already have forgotten the mapping.
- **TCP keepalive or QUIC keepalive:** may or may not keep state alive depending on conditions.
- **Firewall idle timer:** may be independent of app TCP timeouts or Kubernetes/service mesh proxy timeouts.

Diagnosing requires the **active timer values on the device**, real idle duration, and traces once state disappears—never grab a "Linux default" and assume every gateway matches.

## 4. Processing Order: Does the Firewall See Pre- or Post-NAT Addresses?

A frequent mistake is reading a `FORWARD` rule and comparing its source against WAN logs. On a **standard IPv4 transit path through Linux netfilter** (excluding special hooks/priorities, offload, bridges, or extra eBPF), the conceptual order is:

```text
Ingress NIC (LAN)
   |
   v
PREROUTING
   - connection tracking (per config/hooks)
   - DNAT can happen here
   |
   v
Routing decision: FORWARD or INPUT?
   |
   v
FORWARD filter
   - typically sees source BEFORE SNAT
   - if DNAT ran in PREROUTING, destination is usually already translated
   |
   v
POSTROUTING
   - SNAT/MASQUERADE typically happens here
   |
   v
Egress NIC (WAN)
   - packet usually carries source AFTER SNAT
```

**Important caveat:** this is the standard priority model. With `nftables`, base chains declare hooks and explicit **priorities**; custom chains may run before/after NAT, alongside tc/XDP/eBPF, flowtable offload, bridge filtering, or appliance/cloud models. Never claim "all firewall rules always see pre-NAT sources" without inspecting **hooks, chains, priorities, and log points**.

### 4.1. Outbound SNAT

Suppose a packet travels from LAN `10.20.4.18` to WAN:

- A standard `FORWARD` filter rule can match `ip saddr 10.20.4.18`.
- `POSTROUTING` SNAT rewrites source to `198.51.100.10`.
- ACLs on a firewall **downstream of the gateway** or at the destination match `198.51.100.10`.

Both policies can be valid while evaluating **two different versions of the packet**.

### 4.2. Inbound DNAT

Suppose a packet to VIP `203.0.113.80:443` is DNATed to `10.30.8.12:8443`:

- Rules/filters in a **pre-DNAT** hook can match the VIP destination.
- Standard Linux `FORWARD` rules typically see the **post-DNAT** private backend destination.
- To match the **original destination** post-DNAT, use conntrack original tuple metadata or place rules at the right hook instead of blindly matching the VIP everywhere.

### 4.3. Local Host (`INPUT`/`OUTPUT`) Differs from Transit

A process running on the gateway itself sends packets through `OUTPUT`, bypassing `FORWARD` used by LAN clients. A service hosted **on the gateway** receives via `INPUT`. Thus if `curl` works directly on the gateway while LAN clients fail, the two tests take **different hook and policy paths**; never treat one as a full proxy for the other.

### 4.4. Rule Priority, NAT, and Interface Scope

In `nftables`, base chains define properties like `type filter hook forward priority filter;` or `type nat hook postrouting priority srcnat;`. **Hook/priority** and the actual path dictate which addresses are visible. If multiple NAT rules filter by route, interface, source, or destination, mappings vary by flow.

Never inspect one SNAT rule and assume it matched: check **counters/hit logs, match criteria, and packets on both sides of the boundary**.

## 5. Building an "Address Seen by Each Device" Matrix

Before running commands, map out the real flow:

| Observation Point | Expected src:port | Expected dst:port | Log / Rule to Check |
|---|---|---|---|
| Client socket | `10.20.4.18:51514` | `203.0.113.50:443` | App logs, `ss`, client capture |
| Gateway LAN | `10.20.4.18:51514` | `203.0.113.50:443` | Ingress capture, `FORWARD` filter |
| Conntrack original tuple | `10.20.4.18:51514` | `203.0.113.50:443` | NAT state entry |
| Conntrack reply tuple | `203.0.113.50:443` | `198.51.100.10:45001` | Return mapping after SNAT |
| Gateway WAN | `198.51.100.10:45001` | `203.0.113.50:443` | Egress capture, NAT |
| Partner firewall | `198.51.100.10:45001` | `203.0.113.50:443` | Allowlist, DROP/ACCEPT counters |
| Server/API | `198.51.100.10` or proxy/LB | API virtual host | Access logs, WAF, upstream |
| WAN reply | `203.0.113.50:443` | `198.51.100.10:45001` | WAN capture |
| LAN reply | `203.0.113.50:443` | `10.20.4.18:51514` | LAN capture post-reverse NAT |

**Values represent one illustrative mapping.** If the gateway has dual WANs, policy routing, a NAT pool, or retries, build a separate table per flow. Never assume one public source IP from a gateway interface when a multi-IP NAT pool exists.

### 5.1. When Logs Show Only an IP

HTTP access logs usually print only the peer IP and omit source port. If hundreds of machines share SNAT, matching requests by public IP + coarse timestamp is insufficient. Ideally correlate via request ID and proxy/session ID; otherwise gather port, destination, protocol, precise timestamps, and NAT mappings, noting attribution limits.

### 5.2. When Logs Show `X-Forwarded-For`

`X-Forwarded-For` or `Forwarded` may carry a client IP added by a proxy. That is **HTTP metadata**, not the TCP packet's post-NAT source IP.

- Self-reported client headers can be spoofed unless sanitized by a proxy.
- Multi-hop proxies build an IP list; know the trust boundary and parsing rules.
- Never treat that header as definitive NAT-mapping evidence without verifying trusted proxies and logging pipelines.

If the stack uses PROXY protocol, original client addresses travel via a separate transport header—still requiring an explicit trust boundary between load balancer and backend.

## 6. Diagnostic Preflight: Lock Down the Flow Before Inspecting Firewalls

NAT/ACL failures can masquerade as DNS/TLS issues. Standard sequence:

1. Record the **real client** (VM, pod, host), source IP/interface, VPN/namespace.
2. Record URL/hostname, DNS A/AAAA, and actual remote IP of the request.
3. Identify protocol/port: TCP 443, UDP 443 (QUIC), or UDP 53 (DNS).
4. Record ISO 8601 timestamp with timezone, trial count, error, and request ID.
5. Determine default/policy route and expected SNAT device.
6. Confirm whether the client uses a forward proxy or mesh egress.
7. Run minimal bounded probes while **preserving hostname/SNI/certificate verification**.

Linux client example:

```bash
# Inspect addresses and interfaces, read-only
ip -br address
ip rule show
ip route get 203.0.113.50

# Check DNS as resolved by the client OS
getent ahostsv4 api.internal.example

# Bounded direct HTTPS test by hostname
curl -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

If `curl` goes through a proxy, `remote_ip` may be the proxy; do not compare it directly to the origin's NAT gateway. If DNS returns multiple IPs, confirm which IP was chosen before auditing rules.

### 6.1. Do Not Confuse `ip route get` with NAT Mapping

`ip route get 203.0.113.50` shows the route and source IP the **client kernel** selects locally (such as `10.20.4.18`). It **does not** tell you the post-NAT public address on another gateway. To know the post-NAT source, inspect captures/conntrack/logs at the egress boundary or remote peer.

## 7. Read-Only Inspection of NAT and Firewall Rules on Linux

These commands apply when authorized on the **actual gateway**. On setups using nftables, legacy iptables, firewalld, container NAT, or cloud firewalls, the authoritative policy source differs.

### 7.1. nftables

```bash
# View entire ruleset with handles/counters; read-only
sudo nft -a list ruleset

# If table/chain names are already known, query more narrowly
sudo nft list tables
```

Document:

- Base chain table/family (`ip`, `ip6`, `inet`), hook (`prerouting`, `forward`, `postrouting`), and priority.
- Source/destination, protocol, port, interface, mark, routing domain, and conntrack state conditions.
- SNAT vs. `masquerade`, and any NAT pools/maps.
- `drop`/`reject`/`accept` rules and log/counter placement; verify counters are enabled.
- Multiple chains with varying priorities, tracking/offload bypasses, or default policies.

**Note:** `nft -a list ruleset` may expose internal security rules, sets, addresses, and comments. Never post raw output publicly; extract only needed conditions and redact sensitive details.

### 7.2. iptables Legacy/Compatibility

```bash
# View NAT rules in rule syntax without modifying
sudo iptables -t nat -S

# View FORWARD filter and counters if system uses iptables
sudo iptables -vnL FORWARD

# IPv6 if needed, on systems using ip6tables
sudo ip6tables -S
```

Some distributions ship `iptables-nft`, so `iptables` output may be a compatibility view of nftables. Never infer "no policy exists" from an empty table: cloud security groups, eBPF, ipsets, firewalld, service meshes, NIC offload, or external firewalls can still enforce rules.

### 7.3. Reading Rules and Knowing the Source at Each Hook

Conceptual nftables example:

```nft
table ip nat {
  chain postrouting {
    type nat hook postrouting priority srcnat; policy accept;
    ip saddr 10.20.0.0/16 oifname "wan0" snat to 198.51.100.10
  }
}
```

**This is a reading example, not a command to apply.** This rule can SNAT traffic from the private prefix exiting `wan0`. It does not prove live flows took `wan0` or no higher-priority rule intervened; check routing, counters, and packet captures.

Illustrative forward filter rule:

```nft
table inet filter {
  chain forward {
    type filter hook forward priority filter; policy drop;
    ip saddr 10.20.0.0/16 ip daddr 203.0.113.50 tcp dport 443 accept
    ct state established,related accept
  }
}
```

On a standard outbound flow, the first rule matches the **pre-SNAT private source**. A remote firewall past the gateway evaluates the **post-NAT public source**. Never paste examples straight into production: default-drop policies, return paths, and other chains require owner approval.

### 7.4. `ACCEPT` in One Chain Does Not Mean Packets Reach WAN

A packet can hit `ACCEPT` at one point, yet:

- Another hook/chain drops it by priority/policy.
- Routing picks a different interface whose next hop is unreachable.
- The NAT rule fails to match due to a different `oifname`/source.
- An intermediate appliance or remote firewall rejects it.
- Stateful policy drops it on the return hop or via conntrack state.
- The `ACCEPT` log actually matched a **different packet** when lacking the 5-tuple.

Therefore, **counters and WAN packets** are what confirm real packets traversed the boundary.

## 8. Reading Conntrack Entries to Deduce SNAT Mappings

### 8.1. Observing Conntrack Without Altering State

On Linux with `conntrack-tools` and proper privileges:

```bash
# List TCP flows (can be large; run only inside approved diagnostic windows)
sudo conntrack -L -p tcp

# Example filtering by original tuple (depends on conntrack version)
sudo conntrack -L -p tcp \
  --orig-src 10.20.4.18 \
  --orig-dst 203.0.113.50
```

Filter flags and output formatting depend on tool version. On busy gateways, output can be massive, expose internal data, and add overhead. Use short windows and tight filters, avoiding continuous heavy polling.

**Never run** `conntrack -D` or `conntrack -F` to "clear errors" during investigation: those delete live state and can cut active sessions. Never reload modules or restart firewalls just to gather evidence.

### 8.2. Fields to Record from an Entry

- Protocol: TCP, UDP, ICMP…; UDP has no TCP handshake.
- Original `src/dst/sport/dport`.
- Reply `src/dst/sport/dport`.
- State/time-to-expire, `UNREPLIED`/`ASSURED` if displayed.
- ID/zone/mark/counters if used; zones matter in namespaces or complex NAT setups.
- Measurement timestamp and the tracker's interface/VRF/network namespace.

**Do not guess the public source** solely from original tuple `src=10.20.4.18`. For SNAT flows, the reply destination and WAN captures confirm the mapping. For DNAT, the **reply source** and original destination reveal destination translation—do not apply SNAT reading rules blindly to every NAT entry.

### 8.3. `UNREPLIED` State: Return Path Not Yet Seen, Not "Remote Is Dead"

TCP/UDP entries can show `UNREPLIED` after outbound packets pass. Possible reasons:

- The server has not responded yet.
- Outbound packets have not reached the server or dropped outside.
- The server responded, but replies took another path invisible to this tracker.
- NAT/ACLs blocked replies, or capture/conntrack checked the wrong namespace/zone.
- UDP protocol did not send a valid response to that request.

Capture **both directions** and inspect remote logs; never assume the remote host is down from a tracker flag.

### 8.4. Conntrack Table Full and Disruption Symptoms

On a Linux gateway, read kernel stats if permitted:

```bash
# Read-only current entry count and configured ceiling
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Conntrack stats if supported by the tool
sudo conntrack -S
```

**Do not infer cause solely from `count` near `max`.** Check insertion failures, drops, evictions, CPU/memory, protocol mix, state distribution, policies, and failure timestamps. `/proc` files may not exist in containers or kernels without that module; cloud/firewall appliances expose separate telemetry.

A system may log `nf_conntrack: table full, dropping packet`, yet you must prove those logs match the **same window and flow**—do not blame every timeout on conntrack table saturation.

## 9. Two-Sided NAT Packet Capture: Most Direct Evidence

### 9.1. Choosing Pre- and Post-NAT Capture Points

Suppose the gateway has `lan0` and `wan0`. Run only with authorization, substituting real interfaces/IPs:

```bash
# Point A: pre-SNAT, filter private client and target service
sudo tcpdump -ni lan0 -tttt -s 128 -c 80 \
  'host 10.20.4.18 and host 203.0.113.50 and tcp port 443'

# Point B: post-SNAT, filter public NAT and target
sudo tcpdump -ni wan0 -tttt -s 128 -c 80 \
  'host 198.51.100.10 and host 203.0.113.50 and tcp port 443'
```

`-c` and `-s` bounds illustrate limiting capture scope/size; when inspecting TCP options, encapsulation, or fragmentation, adjust deliberately. Avoid capturing payloads, tokens, or sensitive fields unnecessarily.

### 9.2. SYN Pairs Show Whether NAT Ran Properly

Example:

```text
LAN 10:05:01.100
10.20.4.18.51514 > 203.0.113.50.443: Flags [S], seq ...

WAN 10:05:01.101
198.51.100.10.45001 > 203.0.113.50.443: Flags [S], seq ...
```

Matching timestamps/sequences paired with conntrack mappings establish that packets traversed SNAT on the gateway. Remote logs showing SYN arriving from that public IP confirm the flow reached the partner network.

**Private and public ports do not need to match.** Even if the source port changed, it remains the same logical flow through NAT.

### 9.3. Tracking Replies the Same Way

```text
WAN 10:05:01.140
203.0.113.50.443 > 198.51.100.10.45001: Flags [S.], ack ...

LAN 10:05:01.141
203.0.113.50.443 > 10.20.4.18.51514: Flags [S.], ack ...
```

This evidences replies crossing the gateway and reverse NAT. If WAN sees SYN-ACK while LAN does not, inspect return-path state, reverse NAT, routing, and firewalls. If the server emitted SYN-ACK yet WAN missed it, check intermediate networks, return ACLs, and asymmetric paths rather than immediately blaming the gateway.

### 9.4. When Only One Direction Appears

| Observation | Priority Investigation Direction | Cannot Yet Assert |
|---|---|---|
| LAN sees SYN, WAN does not | `FORWARD` policy, route, SNAT, egress ACL, capture point | A specific rule DROPPED it |
| WAN sees post-NAT SYN, remote does not | Intermediate network, upstream ACL, routing, remote capture | SNAT gateway is broken |
| Remote sees SYN and sends SYN-ACK, WAN misses it | Return path, ACL/route, asymmetric path | Remote failed to reply |
| WAN sees SYN-ACK, LAN does not | Reverse NAT/conntrack, reply `FORWARD`, private route | Client OS is broken |
| LAN receives SYN-ACK, client still times out | Client firewall/socket mismatch, capture consistency, app | "WAN is unreachable" |
| TCP handshake finishes, TLS fails | SNI, CA, mTLS, proxy, application | NAT didn't work |
| HTTP 403 with public IP in remote log | Remote's allowlist/authorization layer | TCP/UDP is completely blocked |
| NAT mapping exists, no packet seen on WAN | Routing/offload, capture point, other chain | Mapping proves packet reached destination |

These are **investigation pointers**, not absolute conclusions. Flow offloading, interfaces/tunnels, and capturing on `any` can hide or duplicate packets; verify real capture points whenever discrepancies appear.

### 9.5. Offload, Checksums, and Capture Points

On NICs with offload enabled, host captures may show packet sizes or checksums differing from wire frames. With tunnels, bridges, veths, VXLAN, or VPNs, physical-interface packets may be encapsulated. Never call a packet corrupt just because `tcpdump` reports an "incorrect" outbound checksum when checksum offloading is on. Compare on an independent device or appropriate interface when verification is required.

## 10. Reading Firewall Logs and Counters with Exact Fields

A firewall log may look like:

```text
2026-12-08T10:05:01+07:00
action=DROP rule=partner-allowlist-21
src=198.51.100.10 spt=45001
dst=203.0.113.50 dpt=443
protocol=TCP ingress=outside
reason=source_not_allowed
```

Gateway LAN log:

```text
2026-12-08T10:05:01+07:00
action=ACCEPT chain=FORWARD
src=10.20.4.18 spt=51514
dst=203.0.113.50 dpt=443
protocol=TCP ingress=lan0
```

Both logs correlate via timestamp, ports/destination/protocol, and mapping:

```text
10.20.4.18:51514 -> 198.51.100.10:45001
dest=203.0.113.50:443, protocol=TCP
```

**Defensible conclusion if all evidence aligns:** local `FORWARD` permitted outbound traffic and the gateway SNATed it, yet the partner firewall denied the public IP per its allowlist. Do not edit local `FORWARD` rules or client app code before coordinating with allowlist/egress policy owners.

### 10.1. Look Beyond the `action` Field

- `ACCEPT` in one chain does not guarantee packets clear every chain or hop.
- `DROP` requires knowing **which device**, interface, rule ID, priority, and pre/post-NAT view.
- `REJECT` can emit TCP RST or ICMP errors; the reset source may be a middlebox.
- An incrementing `COUNT` may reflect **other packets** if the rule is broad.
- A NAT rule counter or state entry does not prove the remote peer received the packet.
- An "established" log may come from a tracker, not proving TLS or HTTP succeeded.

### 10.2. Time Synchronization and NAT Mappings

Many requests can reuse the same 5-tuple at different times, and NAT mappings can recycle source ports after timeout. To correlate logs accurately:

1. Record timestamps to millisecond precision where supported, with timezone.
2. Check clock skew across client, gateway, firewall, and server.
3. Match protocol + private tuple + public tuple + destination tuple.
4. Cross-check mapping creation and expiration timestamps.
5. Use request IDs / connection IDs when traversing proxies/L7.
6. Avoid attributing requests solely by public IP under CGNAT or shared NAT pools.

**Rule:** "same IP and same minute" does not automatically mean the same connection.

### 10.3. Cloud Flow Logs May Record Different Perspectives

Security groups, network ACLs, virtual appliances, cloud NAT gateways, and cloud flow logs each log differently. A log might display pre-translation addresses, post-translation addresses, or a specific ENI/vNIC view. Never apply Linux `FORWARD before SNAT` blindly across cloud services. Check **telemetry placement** and vendor docs, then corroborate with an independent packet capture when possible.

## 11. Separating Post-NAT Source Errors from Application-Layer Responses

### 11.1. An HTTP 403 Is Not a TCP Connect Failure

If the client receives:

```text
TCP connected to 203.0.113.50:443
TLS certificate verified for api.internal.example
HTTP/1.1 403 Forbidden
X-Request-ID: req-938
```

then the client exchanged enough packets to get an HTTP response; do not say "TCP/443 is completely blocked by the firewall." A WAF, API gateway, or app may be rejecting the public IP, token, tenant, or policy. Look up `req-938` at the component issuing the 403 and inspect allowlist conditions.

### 11.2. When Only SYN Retransmissions Occur

If the client sends SYN and never gets SYN-ACK, no HTTP request completed. Prioritize routes, ACLs, state, TCP listeners, and return paths. If the remote firewall logs DROP for that public mapping, the evidence differs clearly from an API HTTP 403.

### 11.3. When TLS/mTLS Fails

A proxy can accept TCP post-NAT yet reject a client certificate, or a backend may distrust a gateway's identity. The public source IP is just one input and **does not replace TLS identity policies**. Keep URL/SNI/CA/certs intact during testing—never pass `curl -k` to "rule out NAT."

### 11.4. When HTTP/3/QUIC Fails While HTTP/2/TCP Is Healthy

QUIC typically uses UDP/443, where conntrack timeouts and UDP policies differ from TCP/443. Test **strict HTTP/3** with a supporting client and check UDP captures and NAT state; never infer UDP permission from TCP connect success. A working TCP mapping does not prove a valid QUIC NAT mapping.

## 12. Multi-Layer NAT Networks: Do Not Stop at the First Gateway

An enterprise flow may traverse:

```text
Pod: 10.244.2.17:53001
   |
   | CNI / node egress NAT
   v
Node: 10.20.4.18:48320
   |
   | Corporate firewall NAT
   v
Public: 198.51.100.10:45001
   |
   | ISP / CGNAT (if present)
   v
Another public: 203.0.113.9:61002
   |
   v
Remote API: 192.0.2.50:443
```

This is a **conceptual example**, not every cluster having four NAT hops. If the remote firewall logs `203.0.113.9` while you only checked your WAN gateway `198.51.100.10`, a **subsequent NAT layer** may exist. Coordinate with upstream/ISP/cloud owners and map translations at every hop.

### 12.1. Kubernetes and Containers

A pod can be SNATed to a node IP, egress gateway IP, or cloud NAT gateway depending on CNI/policy. Running `curl` on the node uses a different source than a pod and does not validate pod traffic. With a service mesh, an egress proxy can open a separate session.

Within authorized scope, verify:

- Pod IP, node IP, egress gateway, routes, and network namespaces.
- Egress policies and whether NAT rules match the right source selectors.
- Which node/gateway holds the conntrack table, and whether namespaces/conntrack zones differ.
- Whether cloud NAT/IGW/proxies past the node translate again.
- Which final public IP remote logs record.

Do not read secret contents or sidecar tokens when only source IP verification is needed.

### 12.2. VPN and Policy-Based Routing

Clients over VPN may exit via the VPN's NAT IP, while the same client going direct to the Internet uses another IP. Rules matching routing table, source prefix, interface, or mark can select different NAT pools.

**Do not rely solely on the default route.** Read `ip rule`, destination-specific routes, and gateway policies; compare VPN on vs. off under authorized conditions.

## 13. Case A — Partner Allowlist Still Holds Old IP After SNAT Pool Change

### 13.1. Context

Before maintenance, outbound SNAT used `198.51.100.9`. After switching egress gateways, new requests exit from `198.51.100.10`. The partner only permits the old source.

Hypothetical evidence:

```text
Client: 10.20.4.18:51514 -> 203.0.113.50:443
Conntrack: original src 10.20.4.18:51514
           reply dst 198.51.100.10:45001
Gateway WAN: SYN from 198.51.100.10:45001
Partner firewall: DROP src 198.51.100.10, rule source_not_allowed
Old allowlist: 198.51.100.9 only
```

### 13.2. Conclusion

Evidence shows the **post-SNAT** source changed and the remote allowlist omits the new source. The gateway is operating normally under its new NAT pool; the root cause is **misalignment between egress config and partner policy**.

### 13.3. Controlled Actions

- Confirm the approved egress IP with network/security owners.
- If the new IP is intentional, coordinate updating the partner allowlist through change control.
- If the new IP is unintended, correct it at the authoritative NAT/policy-routing config.
- After changes, test from the exact client and verify public source, TCP/TLS/HTTP responses, and partner logs.

Never open wide public CIDR ranges just to "make the error disappear."

## 14. Case B — LAN ACCEPT Logged Yet Packets Never Appear on WAN

### 14.1. Evidence

```text
LAN capture: SYN 10.20.4.18:51514 -> 203.0.113.50:443
Forward filter rule: ACCEPT counter incremented
WAN capture on wan0: no matching SYN
ip route: traffic to destination selects wan1
NAT rule: only matches oifname "wan0"
```

### 14.2. Analysis

An `ACCEPT` filter counter does not guarantee the flow used `wan0`. Actual routing chose `wan1`, so the NAT rule scoped to `wan0` never matched. Furthermore, capturing only on `wan0` meant **capturing on the wrong interface**, explaining the missing SYN.

Next steps:

1. Check `ip rule`/`ip route get` with the exact source/mark if applicable.
2. Capture on the **actual egress** interface and inspect its NAT rules.
3. Match conntrack mapping against the real WAN address.
4. Check downstream ACLs before concluding.

**Scoped conclusion:** egress routing and NAT rules must be reconciled; do not blame `FORWARD` when packets were already accepted there.

## 15. Case C — Server Sends SYN-ACK, Client Never Sees It

### 15.1. Context

Post-SNAT SYN reaches the server cleanly. Server logs and captures show SYN-ACK emitted; the client continues retransmitting SYN.

```text
WAN gateway outbound:
198.51.100.10:45001 -> 203.0.113.50:443 SYN

Server:
203.0.113.50:443 -> 198.51.100.10:45001 SYN-ACK

Gateway WAN:
SYN-ACK seen

Gateway LAN:
No matching SYN-ACK to 10.20.4.18:51514
```

### 15.2. Hypotheses

- Conntrack mapping vanished or the flow was evicted.
- Reply entered a different zone/namespace and missed the tracker.
- Return firewall dropped `INVALID` or another policy rule.
- Route back to the private client is wrong or altered by policy routing.
- LAN capture used the wrong interface/filter, or packets traversed offload/tunnels.

### 15.3. Distinguishing Tests

Inspect the original/reply entry right during failure, reply policy logs, counters, route to the private IP, NAT mappings, and captures on both sides. If the conntrack entry is valid, WAN sees SYN-ACK, and a reply DROP counter increments on matching tuple/time, you have grounds for a return-path policy drop. If state disappeared, investigate timeouts/eviction and why state was lost.

Never alter outbound SNAT IPs before knowing why **reverse NAT/return** failed.

## 16. Case D — Remote Firewall Logs Proxy IP Instead of Client SNAT

### 16.1. Scenario

Client `10.20.4.18` calls an API via HTTP CONNECT proxy `10.30.0.8`. The proxy opens a session to the Internet through a NAT gateway and appears remotely as public IP `198.51.100.20`. An engineer expected `198.51.100.10`, the SNAT egress used for direct clients.

**Two separate flows:**

```text
Client: 10.20.4.18:51514 -> Proxy: 10.30.0.8:3128
Proxy:  10.30.0.8:47001 -> Remote: 203.0.113.50:443
                SNAT -> 198.51.100.20:45001 -> Remote
```

### 16.2. How to Identify

- Check `HTTPS_PROXY`/app proxy settings.
- Client captures show TCP only to the proxy.
- Proxy CONNECT/access logs hold the hostname and transaction ID.
- Gateway conntrack records the **proxy source** in the outbound original tuple.
- Remote logs record the proxy egress IP, **not** the assumed client public IP.

If the allowlist needs to permit proxied calls, coordinate with proxy egress and security owners. Never recommend bypassing a corporate-mandated proxy.

## 17. Case E — Kubernetes Pod Exits with Unexpected Egress NAT

### 17.1. Context

Pod `10.244.2.17` calls `203.0.113.50:443`, and the remote peer sees `198.51.100.30`. Running `curl` on the node exits via `198.51.100.10`.

Possibilities:

- CNI SNATs pods to node IP or an egress gateway.
- Pod routes via a dedicated NAT gateway/policy.
- The node `curl` ran in a different network namespace than the pod.
- A service mesh egress proxy opened a new session.
- Cloud NAT pools map differently by subnet or route table.

### 17.2. Test

Record pod/source IP, node, namespace, egress policy, routes, and packets at node/gateway; correlate remote public tuples and timestamps. Never conclude "NAT is random" from commands run at **two different sources**.

### 17.3. Defensible Conclusion

If the pod path shows conntrack entries and WAN captures with `198.51.100.30` while direct node traffic uses `198.51.100.10`, you have evidence of two distinct egress policies. Coordinate with CNI/cloud NAT owners and service allowlist owners—do not alter API tokens.

## 18. Case F — UDP/QUIC Fails After Connection Sits Idle

### 18.1. Symptoms

HTTP/2/TCP is stable; HTTP/3/QUIC over UDP/443 works initially, yet requests after an idle period time out.

```text
12:00:00 QUIC UDP mapping created:
  10.20.4.18:53001 -> 198.51.100.10:45077 -> 203.0.113.50:443
12:00:45 NAT UDP mapping expired (hypothetical)
12:01:00 client sends QUIC data on perceived same connection
12:01:00 gateway creates new mapping or drops datagram
12:01:05 client reports timeout; new QUIC handshake may succeed
```

QUIC Connection IDs allow some sessions to survive NAT rebinding, provided server/client path validation and the network permit it.

### 18.2. Analysis

This is a **UDP conntrack/NAT idle** hypothesis that cannot be verified by TCP/443 tests. Gather pre/post-idle UDP mappings, public source ports, packets at client/gateway/server, QUIC logs/CIDs, and counters. A handful of timeouts does not prove the UDP table is full.

### 18.3. Verification

In an authorized environment, compare 10/30/60/90-second idle periods and fresh vs. reused connections against the same endpoint and load. If mappings expire right around policy limits and failures align with flow reuse, you have grounds to propose keepalive/timeout adjustments per design. Never lengthen all NAT timeouts arbitrarily, as that impacts state capacity and security.

## 19. Case G — DNAT to Backend Confuses Source/Destination Allowlists

### 19.1. Context

Public ingress `203.0.113.80:443` DNATs to backend `10.30.8.12:8443`. The backend firewall logs packets from `198.51.100.25` to the backend's private IP. Operators expected the firewall to see the public VIP destination, causing rule mismatches.

### 19.2. Analysis

In standard Linux transit, `PREROUTING` DNAT rewrites the **destination** before `FORWARD`. A `FORWARD` rule sees the private backend destination unless matching conntrack original tuple metadata or using another hook. The source stays intact unless extra SNAT applies.

**Do not confuse DNAT with SNAT.** Post-NAT source rules still apply: if hairpin/SNAT runs afterward, the backend sees the gateway's private source rather than the original client. Confirm exact NAT boundaries before editing backend allowlists.

## 20. Case H — Multi-IP NAT Pool Fails Only a Fraction of Attempts

### 20.1. Symptoms

30% of app requests time out or fail with 403. Private source and destination are fixed, yet the remote side sees three public egress IPs:

```text
198.51.100.10 -> allowlisted -> success
198.51.100.11 -> allowlisted -> success
198.51.100.12 -> not allowed -> denied
```

This is a hypothetical pattern.

### 20.2. Test

Log NAT pool/rule selection and public source per request; compare against remote firewall logs by tuple/timestamp. Never assume only one public IP is picked just because the first `curl` used it. With LB/ECMP, new connections can select different IPs by hash or route.

### 20.3. Conclusion

If denials match only `198.51.100.12` and it is a valid egress pool IP missing from the allowlist, the root cause is **desynchronized allowlist configuration**. Update via owner/policy, or restrict the NAT pool to approved IPs and re-test.

## 21. Case I — Remote Logs HTTP 403 While Firewall Does Not DROP TCP

### 21.1. Data

```text
Client: TCP connect success, TLS verified
HTTP response: 403, request ID req-411
Remote firewall: ACCEPT TCP/443 from 198.51.100.10
Remote API gateway: DENY source IP according to application allowlist
```

### 21.2. Interpretation

Two policy layers exist:

1. The network firewall passes TCP/443.
2. The API gateway/application denies requests per app-level IP allowlist or identity.

Do not call this "the network firewall blocked the connection" when packets reached HTTP. Collect the request ID, logs from the component **issuing the 403**, public source IP, and app rule. If the client lacks a token/scope, the 403 may be unrelated to NAT; explicit denial reasons separate them.

## 22. Case J — Conntrack Full: New Connections Fail While Old Ones Keep Running

### 22.1. Symptoms

During peak hours, new TCP/443 connects time out while existing pooled connections keep exchanging data. The gateway logs `nf_conntrack: table full, dropping packet` at the same time, and `insert_failed` counters climb.

### 22.2. Investigation

- Check `nf_conntrack_count`/`max`, `conntrack -S`, and device monitoring.
- Correlate failure timestamps with new connection rates, UDP sessions, and retransmissions.
- Capture on LAN/WAN to verify whether new flows get state.
- Inspect flow cleanup, timeout policies, resource constraints, and DDoS/protocol mix if relevant.
- Trace gateway drop reasons rather than blindly editing allowlists.

**Never flush the conntrack table** as a "quick release": it breaks active sessions. Obtain owner approval for state-capacity mitigations and verify SLOs afterward.

## 23. Ten-Step Diagnostic Workflow

### Step 1 — Define the Actual Failing Transaction

State: "From client `10.20.4.18`, URL `https://api.internal.example/health`, 12/20 requests between 10:05–10:10 ICT timed out; protocol TCP/443; NAT gateway A; remote IP `203.0.113.50`."

Include source host/namespace, destination, and trial counts; never say vaguely "Internet is broken."

### Step 2 — Lock Down Pre-NAT Source IP and Origin

Use sockets, client captures, and routing data. If running in a pod, record pod IP/node/egress proxy. If proxied, separate proxy→origin sessions.

### Step 3 — Verify DNS, Destination, and Route

Record hostname, A/AAAA, actual IP used by the app, routing table, source policies, and egress interface. If DNS chooses another IP, different firewall rules may match; never assume NAT is broken before fixing the destination.

### Step 4 — Inspect Rules at the Right Hook

On the gateway, read nftables/iptables/cloud policies along with hook, priority, interface, and state. Record **which address the rule sees** there. On standard outbound `FORWARD`, sources are usually private pre-`POSTROUTING` SNAT.

### Step 5 — Find the Matching Conntrack Entry

Compare original/reply tuples, private↔public mapping, port translation, and state/timeout; do not grab a similar-looking entry from another flow.

### Step 6 — Capture on Both LAN and WAN

Confirm SYN/requests pre- and post-SNAT; if missing, isolate the boundary. On the return path, compare SYN-ACK/UDP replies pre- and post-reverse NAT.

### Step 7 — Correlate Remote Firewall/Logs

Inspect actual public source, source port, destination, protocol, action/rule, request ID, and timestamp. If the remote side only has `X-Forwarded-For`, distinguish it from transport IP.

### Step 8 — Pick Hypotheses with Falsifying Tests

Example H1: allowlist lacks the new public IP. Predicts remote DROPs/403s the new public source while accepting the old one. H2: NAT mapping is not created. Predicts LAN packets exist while WAN packets or reply tuples are missing. H3: reply lost. Predicts WAN receives replies while LAN does not. Never change routing, NAT, and firewall simultaneously.

### Step 9 — Propose Remediation at the Authoritative Owner

Could be gateway SNAT pool, remote allowlist, proxy routing, conntrack capacity, CNI/cloud NAT, or the app. Evaluate blast radius, security, rollback plan, and approvals.

### Step 10 — Verify Recovery Across All Layers

Post-change, verify from the exact client: private source, public source, mapping, TCP/UDP replies, TLS verification, HTTP/gRPC status, and request IDs. Repeat across edges/pools, monitoring error rates and logs. Never stop at a single `ACCEPT` packet.

## 24. Common Mistakes

| Hasty Claim | Why Wrong | Correct Action |
|---|---|---|
| "Client IP is `10.20.4.18` so remote must allowlist it" | Remote sees post-SNAT public IP | Measure WAN/remote source and mapping |
| "`FORWARD ACCEPT` means packet definitely reached remote" | Routing, NAT, egress, and remote ACLs still follow | Two-sided gateway captures and remote logs |
| "Conntrack shows `ESTABLISHED` so HTTP is healthy" | Tracker is unaware of app HTTP/TLS | Verify TLS/HTTP/gRPC and app logs |
| "Public IP in HTTP log identifies the exact client host" | Multi-client NAT or proxies share public IPs | Correlate NAT tuple/port/time/request ID |
| "Two conntrack tuples are two connections" | They are original/reply of one entry | Read direction and mapping correctly |
| "SNAT always changes source port" | Ports may be preserved | Inspect actual tuples and captures |
| "Checking `wan0` alone is enough" | Policy routing may pick `wan1` | Verify actual egress interface and capture there |
| "Missing packet means firewall DROPPED it" | Could be wrong interface, offload, or capture loss | Combine counters and two-sided logs |
| "Remote 403 means TCP is blocked" | An HTTP response arrived from some component | Find the 403 issuer and auth/allowlist rules |
| "`X-Forwarded-For` is always the real client IP" | Can be spoofed or traverse untrusted hops | Verify trust boundaries |
| "Changed NAT pool without telling partners" | Partner allowlists may pin public IPs | Sync egress and allowlists under change control |
| "Conntrack full so just flush the table" | Cuts active sessions | Gather evidence and manage capacity safely |
| "TCP/443 works so QUIC UDP/443 must work" | Protocols/states/timeouts differ | Test HTTP/3/QUIC directly |
| "NAT and forward proxy are the same thing" | Proxies open new transport sessions | Separate sessions, proxy logs, and egress SNAT |
| "Linux `FORWARD` always sees post-NAT IP" | SNAT usually runs in `POSTROUTING` | Check hook/priority and log point |
| "Rule counter incremented proves our flow matched" | Broad rules match other traffic | Correlate tuple/time/pcap with logs |

## 25. NAT, Firewall, and Log Correlation Report Template

```text
Incident: partner API rejects traffic after egress gateway change
Window: 2026-12-08T10:05:00+07:00 - 10:10:00+07:00
Source app: client-17, private IP 10.20.4.18
Target: api.internal.example -> 203.0.113.50:443
Transport: TCP/443, direct connection (proxy checked)
Client original tuple:
  10.20.4.18:51514 -> 203.0.113.50:443
Gateway:
  LAN=lan0; WAN=wan0; conntrack enabled
Conntrack original tuple:
  10.20.4.18:51514 -> 203.0.113.50:443
Conntrack reply tuple:
  203.0.113.50:443 -> 198.51.100.10:45001
WAN packet:
  198.51.100.10:45001 -> 203.0.113.50:443 SYN
Local FORWARD:
  ACCEPT, matched private source, timestamp correlated
Remote firewall:
  DROP, src=198.51.100.10:45001, reason=source_not_allowed
Remote allowlist:
  198.51.100.9 only
Assessment:
  Source translated as expected by current egress NAT;
  remote allowlist denies the translated public source.
Not yet established:
  Whether other NAT pool addresses or all services are affected.
Next owner:
  Network security / partner firewall owner to reconcile approved egress IP.
Validation:
  Confirm remote allowlist and gateway SNAT design, retest TCP/TLS/HTTP,
  private/public tuple, both paths, multiple requests and failure rate.
Sensitive data:
  No credentials/PII; access controlled to NAT mapping and client identifiers.
```

This is hypothetical data. In live incidents, record tool/version, device, interface, timezone/clock skew, counters, log locations, conntrack mapping lifetimes, and proxies if present. NAT logs can tie public IPs to users; restrict access, limit retention, and avoid sharing raw logs unnecessarily.

## 26. Exercises with Answers

### Exercise 1 — Which Source IP Does the Remote Firewall See?

Client `10.20.4.18:51514` sends to server `203.0.113.50:443`. The gateway SNATs it to `198.51.100.10:45001`.

**Answer:** On a direct path through the gateway, the remote firewall normally sees `198.51.100.10:45001`. Standard local `FORWARD` rules may see `10.20.4.18:51514` before SNAT. Verify exact hooks and observation points.

### Exercise 2 — Reading the Reply Tuple

`conntrack` prints original `src=10.20.4.18 dst=203.0.113.50 sport=51514 dport=443` and reply `src=203.0.113.50 dst=198.51.100.10 sport=443 dport=45001`.

**Answer:** This is one entry with a private→public SNAT mapping. Server replies return to the public IP/port; the gateway reverse-NATs them to the client. Not two separate connections.

### Exercise 3 — Conntrack `ESTABLISHED` Yet HTTP 403

**Answer:** Conntrack state does not prove HTTP is authorized. A 403 can come from WAF/API allowlists, auth, tenants, or gateways. Check the request ID and denial reason at the layer emitting the response.

### Exercise 4 — Public IP Shifted After Deploy

Remote allowlist permits only `198.51.100.9`; post-deploy WAN capture shows `198.51.100.10`, and the remote firewall DROPs with `source_not_allowed`.

**Answer:** Verify whether the post-NAT source changed by design, then coordinate with egress/allowlist owners; do not touch the internal `FORWARD` rule that already logged `ACCEPT`, nor add broad uncontrolled CIDRs.

### Exercise 5 — Two Clients Sharing One Public IP

Two private clients use identical source port 51514 to the same TCP/443 target; the remote side sees only public `198.51.100.10`.

**Answer:** You cannot distinguish clients by public IP alone. Collect post-NAT source ports, destinations/protocols, timestamps, and NAT mappings; if behind a proxy, also correlate proxy logs/request IDs.

### Exercise 6 — LAN Sees SYN While WAN0 Sees Nothing

Actual routing selects `wan1`.

**Answer:** Inspect `wan1` and NAT rules for the actual egress interface; missing packets on `wan0` do not prove a firewall DROP. Use routes/policies, counters, conntrack, and captures at the right interface.

### Exercise 7 — WAN Sees SYN-ACK While LAN Sees Nothing

**Answer:** Check reverse NAT/conntrack state, reply filters, return routing to the client, conntrack zones, or capture points. Do not blame the server once WAN already observed the reply.

### Exercise 8 — Proxy Alters the Source

An app routes through proxy `10.30.0.8`, which opens a new session to the origin.

**Answer:** The origin sees the proxy's egress IP (possibly post-SNAT), not the app's private IP. Separate client→proxy and proxy→server sessions; never treat `X-Forwarded-For` as transport IP without a verified trust boundary.

### Exercise 9 — High Connection Tracking Entries

`nf_conntrack_count` is near `nf_conntrack_max` and one request timed out.

**Answer:** Insufficient alone to prove table full caused the timeout. Check `insert_failed`/drop counters, logs, timestamps/flows, resources, and captures. Never flush state arbitrarily.

### Exercise 10 — UDP/443 Fails After Idle While TCP/443 Is Healthy

**Answer:** Candidates include UDP NAT timeouts, path migration, firewall state, or QUIC server behavior. Run strict HTTP/3 tests, capture UDP/CIDs, check pre/post-idle mappings, and inspect logs; TCP success does not test QUIC.

### Exercise 11 — What Destination Does `FORWARD` See Under DNAT?

A public VIP is DNATed to a private backend before `FORWARD` in standard netfilter transit.

**Answer:** `FORWARD` normally sees the post-DNAT private backend destination; matching the original VIP requires the conntrack original tuple or an earlier hook. Do not confuse with post-SNAT sources.

### Exercise 12 — Only a Firewall `ACCEPT` Log Exists

**Answer:** `ACCEPT` in one chain does not prove packets exited WAN, reached the server, or passed HTTP. Check routing, NAT, captures, remote ACLs, and app statuses.

### Exercise 13 — Hairpin NAT

An internal client calls a service's public IP, gets DNATed to an internal server, and the server logs the gateway's private IP as source instead of the client IP.

**Answer:** Added hairpin SNAT enables symmetric replies; inspect DNAT/SNAT rules and pre/post captures. Never assume DNAT preserves client source in every design.

### Exercise 14 — Logs Show `X-Forwarded-For`

API logs show `X-Forwarded-For: 10.20.4.18`, while the TCP peer is `198.51.100.10`.

**Answer:** XFF is HTTP metadata, likely inserted by a proxy and spoofable if unsanitized. The TCP peer is the public source in network logs; attributing the client requires proxy trust-chain verification and NAT/proxy mappings.

### Exercise 15 — Double NAT

WAN gateway logs source `198.51.100.10`, whereas the remote peer logs `203.0.113.9`.

**Answer:** An ISP/cloud NAT tier or alternate proxy/egress path may exist downstream. Prove it via captures/mappings at the next boundary rather than declaring either log wrong.

### Exercise 16 — Why Not Retry POSTs Blindly?

A client POST times out behind NAT with no HTTP response.

**Answer:** Timeout does not prove the server never processed the request. Before retrying non-idempotent operations, verify idempotency keys, request IDs, and transaction/server logs. NAT debugging must not cause duplicate transactions.

### Exercise 17 — `ACCEPT` Private Source and `DROP` Public Source

Local `FORWARD` ACCEPTs `10.20.4.18`; remote firewall DROPs `198.51.100.10`.

**Answer:** Both logs can be true for the same flow when SNAT sits in between. Correlate tuples, ports, destinations, timestamps, and rule stages; then align the allowlist or egress policy.

### Exercise 18 — Why Isn't `TIME_WAIT` Immediately a NAT Root Cause?

A client shows many `TIME_WAIT` TCP sockets while the remote API fails.

**Answer:** `TIME_WAIT` is normal post-close TCP state; it does not prove NAT table saturation or port exhaustion. Gather ephemeral port metrics, connection rates, conntrack count/failure counters, and matching packets/logs.

## 27. Pre-Report Checklist

- [ ] Identified the **exact flow**, client source IP/port, destination IP/port, protocol, and timestamp.
- [ ] Verified whether the app uses a proxy, service mesh, egress gateway, CNI, or VPN.
- [ ] Recorded **pre-NAT** and **post-NAT** source IPs, including whether source port changed or stayed fixed.
- [ ] Read conntrack **original/reply tuples** and separated one NAT flow from two proxied sessions.
- [ ] Identified where logs are generated and whether rules match **pre- or post-NAT** addresses.
- [ ] On Linux, checked `PREROUTING`/DNAT, `FORWARD`, `POSTROUTING`/SNAT, and actual hooks/priorities.
- [ ] Checked actual routes, policy routing/egress interfaces, and NAT pools.
- [ ] Obtained packet captures or equivalent evidence on both sides of the suspected boundary.
- [ ] For lost replies, checked reverse NAT, state expiry, conntrack zones, return firewalls, and asymmetric routes.
- [ ] For remote denials, matched the allowlist against the **actual public source IP** along with rule logs/request IDs.
- [ ] Separated HTTP 403/WAF/auth from TCP timeouts, TLS errors, and UDP/QUIC state.
- [ ] With multi-tier NAT or cloud, accounted for each layer potentially creating a new source IP and logging view.
- [ ] Refrained from flushing conntrack, widening allowlists, changing SNAT pools, or restarting gateways before evidence and approval.
- [ ] Distinguished **what is proven**, remaining hypotheses, owners, and verification plans in the report.
- [ ] Post-fix, re-measured private/public mappings, rule counters, TCP/UDP replies, TLS/HTTP, and live app error rates.

**Conclusion:** Client source addresses are **not invariant** across NAT, proxies, or multi-tier egress. An internal firewall rule may match the pre-SNAT private source while a partner log sees only the post-SNAT public source; differing addresses do not indicate contradiction. Accurate diagnostics require correlating **conntrack original/reply tuples, post-translation source ports, rule hooks/priorities, pre/post-NAT packets, timestamped logs, and TCP/TLS/HTTP outcomes**. Once you pinpoint the translation boundary and exact denial point, you can resolve the issue at the authoritative owner without changing configuration by guesswork.
