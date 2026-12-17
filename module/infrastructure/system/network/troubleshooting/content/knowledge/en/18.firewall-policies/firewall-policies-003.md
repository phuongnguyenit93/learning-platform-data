# Matching Rules by Source Address, Destination Address, Port, and Traffic Direction

## 1. Lesson Objectives and Opening Scenario

An employee on the office network accesses `https://api.example.com:8443/health` normally, while a colleague connecting via VPN times out. The application team confirms the API is listening on port 8443; the firewall team points to an "allow TCP 8443" rule. So why can some users still not connect?

A rule saying "open port 8443" is an **incomplete description**. Firewalls typically decide based on **source, destination, protocol, port, traffic direction, connection state, policy enforcement point, and rule evaluation order**. The addresses a firewall sees may also differ from the ones the client originally used due to NAT, load balancers, VPNs, or proxies. Finding a line containing `dport 8443 ACCEPT` does not prove the user's packets actually hit that line.

This lesson belongs to the **Firewall and Policies** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice troubleshooting network failures from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP; using measurements, logs, packet captures, and rule statistics to **isolate the cause instead of changing configurations on guesswork**.

After this lesson, you can:

- Write a network flow as a **5-tuple**: source IP, source port, destination IP, destination port, protocol; plus **direction, interface/zone, namespace, state**, and timestamp.
- Accurately read whether a rule applies **ingress/inbound** or **egress/outbound**, from which device's perspective; avoid confusing client→server with server→client.
- Distinguish **stateful**, **stateless**, default rules, priority, rule order, and zone/identity exceptions.
- Reconcile pre/post-NAT addresses when evaluating policies, including DNAT, SNAT, port forwarding, VIPs, proxies, and addresses observed at each hop.
- Check both IPv4 and IPv6, TCP/UDP/ICMP, dynamic client ports, return traffic, and host, cloud, and Kubernetes policy layers.
- Use read-only tools on Linux, Windows, and Kubernetes; distinguish **drop**, **reject**, missing listener, timeouts, and TLS/HTTP failures.
- Build a test matrix and report evidence-backed conclusions without opening firewalls too broadly or disabling policies just to "let it through."

> **Core principle:** A firewall permits or denies **a packet/flow type at a specific control point**. A plausible-looking rule does not guarantee packets reach that point, actually match that rule, are allowed at subsequent layers, or that the destination app can process the request.

The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` used in this lesson are documentation ranges. The name `api.example.com` and addresses in diagrams **are not real endpoints**. Only test on systems, addresses, and scopes authorized by your organization; never run bulk port scans or disable firewalls.

## 2. Start from an Exact Flow, Not from a Rule

A TCP session to an API typically begins with a SYN carrying:

~~~text
Client                              API backend
192.0.2.10:53124                    203.0.113.20:8443
        |                                   |
        | TCP SYN                           |
        | src=192.0.2.10:53124              |
        | dst=203.0.113.20:8443             |
        |---------------------------------->|
        |                                   |
        |                       TCP SYN-ACK |
        |<----------------------------------|
        | TCP ACK                           |
        |---------------------------------->|
        |                                   |
        |      TLS handshake → HTTP request |
~~~

From the **client**, the initial forward flow is:

~~~text
Protocol:    TCP
Source IP:   192.0.2.10
Source port: 53124          (example dynamic client port)
Destination: 203.0.113.20
Dest port:   8443
Direction:   outbound/egress from client
             inbound/ingress at server interface
~~~

The SYN-ACK reply reverses the roles:

~~~text
Protocol:    TCP
Source:      203.0.113.20:8443
Destination: 192.0.2.10:53124
Direction:   outbound from server
             inbound at client
~~~

This is **one logical connection**, yet it has two packet directions. Never write "open source port 8443 on the client" when the intent is allowing the client to connect to the server's **destination port 8443**.

### 2.1. Minimum Data Framework to Record

| Field | Example | Effect When Matching Rules |
| --- | --- | --- |
| Transport protocol | TCP or UDP | A TCP 8443 rule does not automatically permit UDP 8443 |
| Pre-NAT source IP | `192.0.2.10` | Identifies the actual client/VPN group |
| Pre-NAT source port | `53124` | Typically ephemeral; may change on each connection |
| Client-selected dest IP | `203.0.113.20` | May be an LB VIP, proxy, Service VIP, not the backend |
| Client-selected dest port | `8443` | Service port on the client→front-end hop |
| Direction at enforcement point | ingress/egress, interface/zone | Same packet has different directional meaning on client, firewall, and server |
| Post-NAT IP/port | e.g., `198.51.100.50:40001` | Rules at downstream hops may see the new tuple |
| Flow state | NEW, ESTABLISHED, RELATED, INVALID per engine | Determines whether connection tracking applies |
| Timestamp | 2026-12-08 10:00:00 +07:00 | Correlates counters, logs, captures, and policy changes |
| Identity/context | User, device, pod labels, security group | Some firewalls do not rely solely on IP/port |

Not every firewall supports all fields, and some L7 policies also classify HTTP method, URL, SNI, certificate, or user identity. In this lesson, the focus remains **matching source–destination–port–direction**, while recording influential secondary conditions.

### 2.2. A Domain Name Is Not Necessarily the IP the Firewall Sees

~~~text
Client calls https://api.example.com:8443
DNS → 198.51.100.20 (public LB VIP)
LB → 203.0.113.20:8080 (actual backend)
~~~

A firewall in front of the LB may inspect **198.51.100.20:8443**; a firewall in front of the backend may inspect **203.0.113.20:8080**; the backend may see the **LB's source IP** instead of the client's. Check each hop individually rather than looking for a single rule for `api.example.com:8443` across every device.

## 3. Ingress and Egress Are Relative to the Control Point

The terms "inbound" and "outbound" are defined **relative to where the rule is applied**, not just the direction the client sends data.

~~~text
Client C        Firewall F1         Load Balancer P       Firewall F2       Backend B
   |                |                       |                  |                |
   | --- egress --->|--- ingress to P ----->|                  |                |
   |                |                       |--- egress ------>|--- ingress ---->|
   |                |                       |                  |                |
   |<-- ingress ----|<-- egress from P -----|                  |                |
   |                |                       |<-- ingress ------|<-- egress ------|
~~~

A request can pass through multiple independent policies:

1. **Client/endpoint egress**: can the source host or subnet send TCP to VIP:8443?
2. **Frontend network/host ingress**: does it permit the client/VPN source to VIP:8443?
3. **Proxy/LB egress**: can the proxy open TCP to backend-IP:8080 or :8443?
4. **Backend ingress**: does the receiving policy permit the proxy's IP/identity to the actual backend port?
5. **Return path**: is the firewall stateful or stateless, and do the return route and NAT mapping work?

### Common Direction Reading Table

| Where Rule Is Placed | Request client→server Is Evaluated As | Return server→client Is Evaluated As |
| --- | --- | --- |
| Client host firewall | Outbound/egress | Inbound/ingress |
| Server host firewall | Inbound/ingress | Outbound/egress |
| Security group on frontend NIC | Ingress to frontend | Egress from frontend |
| Security group on backend NIC | Ingress from proxy to backend | Egress from backend to proxy |
| Source pod NetworkPolicy | Source pod egress | Source pod ingress if new reverse flow |
| Destination pod NetworkPolicy | Destination pod ingress | Destination pod egress if initiating new reverse flow |

**Stateful note:** On many stateful policy systems, return packets of a connection **already permitted to initiate** can be allowed by state without needing a separate reverse-direction rule. However, this is **not** a universal rule for stateless firewalls, certain ACLs, or devices with asymmetric state checks. Verify the **engine at the point under review**.

## 4. How Does Rule Matching Work?

A simple rule can be described as:

~~~text
Action:       ALLOW
Direction:    INGRESS
Protocol:     TCP
Source CIDR:  192.0.2.0/24
Source port:  ANY
Destination:  203.0.113.20/32
Dest port:    8443
Interface:    outside
State:        NEW
~~~

If client `192.0.2.10` targets `203.0.113.20:8443` over TCP, the rule **can match** when the packet traverses the exact interface/context and satisfies all other conditions. However:

- `192.0.3.10` **is not within** `192.0.2.0/24`; the rule does not permit this source.
- `192.0.2.10:53124 → 203.0.113.20:443` has a different destination port.
- `UDP 8443` is a different protocol from TCP 8443.
- A flow sent to `198.51.100.20` has a different destination IP, unless NAT/policy applies post-translation.
- If the flow belongs to another interface/zone, the rule may not be evaluated.
- A **higher-priority DENY rule** or a policy on another device can prevent the flow even if an ALLOW rule exists.

### 4.1. CIDR and Address Scopes

| CIDR | Meaning | Pitfall |
| --- | --- | --- |
| `192.0.2.10/32` | Single IPv4 address | A client behind NAT may no longer have this IP at the firewall |
| `192.0.2.0/24` | Range from `192.0.2.0` to `192.0.2.255` | Excludes `192.0.3.10` |
| `0.0.0.0/0` | All IPv4 addresses for address matching | **Does not** mean IPv6 is also permitted |
| `2001:db8:1::/64` | An IPv6 prefix | Does not apply to IPv4 addresses |
| `::/0` | All IPv6 prefixes | Does not substitute for a `0.0.0.0/0` rule |

Do not widen `/32` to `/0` just to test; first identify the real post-VPN/NAT source and the minimal range required by policy.

### 4.2. Source Ports Are Usually Dynamic

A new TCP client normally chooses an **ephemeral source port**; the server listens on a **service destination port**. An ingress rule for TCP 8443 on a server should generally not fix the client's source port to 8443.

~~~text
Request:
  192.0.2.10:53124   → 203.0.113.20:8443
Reply:
  203.0.113.20:8443  → 192.0.2.10:53124
~~~

If a firewall on a segment is **stateless**, the return direction must have a corresponding permit condition for the **client's dynamic destination port**; however, this must follow the real ephemeral range and ACL design, not opening all ports in all directions arbitrarily. Ephemeral ranges vary by OS and configuration:

~~~bash
# Linux: ephemeral range for kernel-selected TCP/UDP source ports
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

~~~powershell
# Windows: check dynamic TCP/IPv4 port range from current host
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
~~~

A range read from **one host** does not automatically represent all clients, NAT gateways, or load balancers. Source NAT can also **change the source port** when traffic leaves to the Internet.

## 5. Rule Order, Priority, Default Action, and Policy Chains

Finding an allow rule **does not prove an effective allow**. Evaluation depends on the firewall type:

- Some systems scan rules in order and apply the **first matching rule**.
- Some systems use **priority** and allow-only rules, with a default deny result when nothing matches.
- Some systems have multiple **chains/hooks/zones** or prefilter/postfilter stages and evaluate pre/post-NAT.
- Some policies rely on **additive or intersecting rule sets**: to pass, a flow must satisfy multiple scopes, such as client egress and backend ingress, rather than just one allow.
- L7 firewalls/WAFs, identity-aware policies, or proxies can reject requests **after TCP/TLS has succeeded**.

### First-Match Example (Simulated)

| Order | Source | Destination | Protocol/Port | Action |
| ---: | --- | --- | --- | --- |
| 10 | `192.0.2.0/25` | `203.0.113.20` | TCP 8443 | DENY |
| 20 | `192.0.2.0/24` | `203.0.113.20` | TCP 8443 | ALLOW |
| 999 | ANY | ANY | ANY | DENY |

Source `192.0.2.10` matches **rule 10** and is denied in a first-match model. Source `192.0.2.200` is outside `/25` but inside `/24`, so it can match rule 20. This conclusion **only applies** when the real device uses first-match and has no rules at another stage.

### 5.1. Default Deny, Implicit Rules, and Policy Zones

Different systems apply different default policies for ingress and egress; do not assume "egress is always allow" or "ingress is always deny" across every cloud, host, and Kubernetes setup. Before analyzing, record:

1. Which policy object contains the rule (ACL, security group, NetworkPolicy, nftables chain, Windows profile)?
2. What are the direction and attachment point (interface, zone, ENI/NIC, subnet, pod selector)?
3. What are the order/priority and the default rule when nothing matches?
4. Are there higher-precedence rules, system-generated rules, established/related fast paths, org policies, or other layers?
5. Do logs/counters prove packets matched that rule, or is it only static configuration?

Never change a default policy to ACCEPT without risk controls and a rollback plan.

## 6. Stateful Firewalls Differ from Stateless ACLs

A **stateful firewall** typically tracks flow state via connection tracking. Once it allows the session-initiating packet, it can automatically permit return packets belonging to the same session without requiring a symmetric ALLOW rule for source/destination ports.

~~~text
Stateful firewall:
  ALLOW NEW TCP C:53124 → S:8443
  Flow is recorded in connection tracking
  SYN-ACK S:8443 → C:53124 is recognized as a reply
  → can be ALLOWED via ESTABLISHED

Stateless firewall:
  Rule A ALLOWs request C:* → S:8443
  Rule B must be designed for reply S:8443 → C:ephemeral
  if the stateless policy requires both directions explicitly
~~~

**Caution with UDP:** UDP has no handshake like TCP, yet a stateful firewall can still track **flows by tuple and timeout**, recognizing return traffic based on seen mappings. Do not assume UDP is "always stateless," nor expect UDP state tracking to share TCP's states.

### 6.1. How Does Connection Tracking Help Diagnostics?

In Linux netfilter, common rule states include:

| State | General Meaning | Diagnostic Usage |
| --- | --- | --- |
| `NEW` | New flow not yet recognized as established by conntrack | Check rules allowing initiation |
| `ESTABLISHED` | Traffic belonging to an already tracked flow | Explains why the return direction needs no separate explicit rule |
| `RELATED` | Traffic associated with a known flow per engine helpers/detection | Do not assume all ICMP/protocols are accepted |
| `INVALID` | Packet cannot be validly classified by the state engine | May indicate anomalies, out-of-window, missing state, or asymmetry |
| `UNTRACKED` | Packet intentionally untracked in certain configs | Stateful rules may not apply as expected |

The existence of a conntrack entry does not guarantee the application received a response. **State timeouts**, a full conntrack table, asymmetric routing, return packets hitting a different firewall, inconsistent NAT mappings, or local policies can still cause requests to fail.

~~~bash
# Read entry count only if conntrack tools are installed:
sudo conntrack -C

# Read existing kernel statistics (if sysctl is supported by the system)
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# View kernel firewall summary without modifying state
sudo nft -a list ruleset
~~~

Never run `conntrack -F`, flush NAT, restart firewalls, or delete conntrack entries on a live system. Those actions can sever active sessions for large numbers of users.

### 6.2. Asymmetric Routing: Forward and Return Take Different Paths

~~~text
Client → Firewall F1 (has NEW state) → Server
Client ← Firewall F2 (no state) ← Server
~~~

If F2 enforces a stateful policy and has no record of the flow initiated through F1, return SYN-ACK/traffic can be rejected. This is why an ingress rule can look correct while the client still times out. Record **forward and return routes**, actual source IP, NAT, VRF/policy routing, ECMP, and logs on both firewalls. Do not conclude "port is not listening" when SYN reached the server and the server sent SYN-ACK.

## 7. NAT Changes the Tuple Each Rule Sees

NAT can alter the source address, destination address, or port. A firewall or proxy positioned **before NAT** and a device positioned **after NAT** can see two different tuples for the same session.

### 7.1. DNAT / Port Forwarding

~~~text
Client C
192.0.2.10:53124
    |
    | TCP dst=198.51.100.20:8443
    v
VIP / NAT gateway
    | DNAT
    | dst becomes 203.0.113.20:8080
    v
Backend B
203.0.113.20:8080
~~~

A rule **at pre-DNAT ingress** may match VIP:8443. A rule **on the post-DNAT backend host** may need to match backend:8080. Do not change the backend firewall for port 8443 just because that is the port users enter, when traffic actually arrives at the backend on 8080.

### 7.2. SNAT and Changing Source Addresses

~~~text
Client 192.0.2.10:53124
      |
      v
SNAT Gateway
      |
      +-- new source: 198.51.100.50:40001
      |
      v
Server 203.0.113.20:8443
~~~

At the server, the ingress firewall may see source `198.51.100.50` instead of `192.0.2.10`. A rule allowing only `192.0.2.0/24` on the server will not match if SNAT changed the source earlier. Record **pre- and post-SNAT** sources, inspect NAT/flow logs, and do not confuse HTTP `X-Forwarded-For` with the **IP-layer source IP**.

### 7.3. NAT and Filtering Order Depends on Architecture

In a common **Linux netfilter IPv4** path for forwarded packets:

~~~text
Receive on interface
    ↓
PREROUTING (possible DNAT)
    ↓
Routing decision
    ├── INPUT (if packet is for this host)
    └── FORWARD (if packet is forwarded)
             ↓
         POSTROUTING (possible SNAT)
             ↓
         Transmit on interface
~~~

**This is a conceptual model**, not a complete diagram of all nftables hooks, XDP/eBPF, cloud firewalls, container bridges, IPv6, policy routing, or traffic originating **from the host itself**. Host-generated packets traverse OUTPUT and other hooks; pipelines can have custom priorities. When analyzing, verify actual rules at the relevant chains/hooks and capture points. Do not apply "every firewall always sees post-NAT" to every device.

### 7.4. NAT64/IPv6 and Load Balancers

An IPv6 client can reach an IPv4 service via NAT64 or a dual-stack proxy, resulting in different IP/protocol families across hops. An IPv4 rule does not automatically allow IPv6; a VIP with both A and AAAA requires checking both paths. When DNS returns IPv6 while the firewall only has IPv4 rules, the client may time out over v6 while `curl -4` succeeds.

**Key conclusion:** "Which IP is in the rule?" must always include **where the rule is enforced and the NAT order**.

## 8. Three Dimensions of a Request: Forward, Return, and Application Path

To troubleshoot timeouts, checking only the server's ingress firewall is insufficient. Build a table covering at least both directions:

| Step | Packet/Connection | Checkpoint | What Needs Proof |
| --- | --- | --- | --- |
| 1 | Client SYN → VIP | Client egress, VPN, F1 | Client sends to right IP:port/protocol; dropped before VIP? |
| 2 | VIP → backend | LB/NAT, proxy egress, F2 | Is post-DNAT/route destination right backend:targetPort? |
| 3 | Backend ingress | Host firewall, pod NetworkPolicy | Did packet reach listener or get blocked by policy? |
| 4 | SYN-ACK/response → proxy/client | Backend egress, F2/F1, NAT state | Does return path have valid routes and state? |
| 5 | TLS/HTTP/gRPC | Proxy/WAF/app policies | TCP succeeded, but app may reject at higher layers |

### 8.1. Why TCP Connect Success Does Not Prove Firewall Allows Full Functionality

A successful TCP connect proves TCP establishment completed **under test conditions**. Afterward:

- The TLS handshake can fail due to SNI, CA, TLS version, or mTLS.
- Proxy/WAF can return HTTP `403` based on URL, method, or token.
- An API may call a DB/cache on a **different** port blocked by egress policy.
- gRPC streaming can drop after an idle timeout or L7 policy even if unary RPC works.
- HTTP/3 runs over QUIC/UDP 443, taking a different policy path than TCP 443.

Do not open more firewall ports once you have verified the request reaches the right proxy and returns **HTTP 403** from application policy; switch your investigation layer.

## 9. Diagnosing from Symptoms: Drop, Reject, Reset, and Timeout

| Client Observation | What Can Be Inferred | Branches to Distinguish |
| --- | --- | --- |
| `Connection refused`/`ECONNREFUSED` | Active refusal mechanism, usually TCP RST or equivalent | No listener, firewall REJECT, proxy/LB reset, or wrong IP/port |
| TCP connect timeout | Handshake did not finish within limit | Forward SYN lost, return SYN-ACK lost, drop/ACL, route, NAT, overload |
| `No route to host` / `Network unreachable` | Network stack lacks path or received related control error | Routing, interface, gateway, policy routing, ICMP unreachable |
| TCP succeeds, TLS alert | Reached TLS peer but handshake failed | SNI, certificate/CA/mTLS, TLS policy, TLS terminator |
| TCP/TLS good, HTTP `403` | HTTP response from a component | WAF, auth/authz, API gateway, or backend; not necessarily IP firewall |
| TCP/TLS good, HTTP `502`/`504` | Proxy/gateway upstream problem or timeout | Proxy egress, backend ingress, post-NAT port, backend health/TLS |
| Only UDP/QUIC fails, TCP on same port works | Protocol-specific path or endpoint | UDP rule/LB/NetworkPolicy, QUIC support, NAT timeout |

**RST is not the signature of a specific firewall.** A host without a TCP listener can emit RST; an intermediate device can generate RST on behalf of the destination. **Timeout does not prove firewall drop**; missing routes, lost return paths, server overload, or misplaced captures can also do it. Collect packets/logs at enough points to bound the failure location.

### 9.1. Client Measurements Must Specify Protocol and Family

~~~bash
# Linux/macOS; -z/-v/-w depend on netcat variant
nc -vz -w 4 203.0.113.20 8443

# HTTPS with real hostname, capturing TLS/HTTP rather than only TCP connect
curl -4 -v --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health

# If AAAA and IPv6 path exist, test family separately
curl -6 -v --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health
~~~

All commands are examples for **authorized test targets**; do not run repeated probes against out-of-scope ports. `curl -4` and `curl -6` can choose different IPs, so record DNS A/AAAA and remote address. Proxy environment variables can cause `curl` to connect to a **forward proxy** rather than the service directly.

~~~powershell
# Windows: Test-NetConnection checks TCP, does NOT verify TLS/HTTP
Test-NetConnection api.example.com -Port 8443 -InformationLevel Detailed
~~~

### 9.2. Pin IP While Preserving Hostname for SNI/Host

~~~bash
# When authorized to test a specific edge, keep the URL hostname.
curl -v --resolve 'api.example.com:8443:203.0.113.20' \
  --connect-timeout 4 --max-time 12 \
  https://api.example.com:8443/health
~~~

Do not change the URL to `https://203.0.113.20:8443/health` and treat it as the same test; TLS SNI, SAN certificate matching, and HTTP Host change. With a forward proxy, client-side `--resolve` does not necessarily force the IP the proxy uses; inspect the actual connection path.

## 10. Linux: Inspecting Rules, Counters, Routing, and Listeners

### 10.1. Confirm the Active Firewall Backend

Linux may use nftables, iptables legacy/nft compatibility, firewalld, UFW, eBPF/CNI, or multiple layers combined. Reading them all without identifying the environment can lead to wrong conclusions.

~~~bash
# Verify addresses, interfaces, and routes in current host/namespace
ip -br addr
ip -4 route
ip -4 rule show
ip -4 route get 203.0.113.20
ip -6 route

# TCP listener / UDP socket on target port
ss -lntp 'sport = :8443'
ss -u -a -n -p 'sport = :8443'

# Nftables: read ruleset, chains, hooks, priorities, counters, handles
sudo nft -a list ruleset

# If machine actually uses iptables, read filter and NAT
sudo iptables -L -n -v --line-numbers
sudo iptables -t nat -L -n -v --line-numbers

# For IPv6 iptables if used by the platform
sudo ip6tables -L -n -v --line-numbers
~~~

**Limitations:** `nft list ruleset`/iptables output can be very long and contain internal IPs/identities. Excerpt only the necessary rules/chains for reports; do not attach full confidential configs. Some distributions use the `iptables-nft` compatibility layer; **do not assume two outputs are independent policies** if they reference the same kernel backend.

On hosts with a firewall manager:

~~~bash
# firewalld: read effective zones/config without changing rules
sudo firewall-cmd --state
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --list-all-zones

# UFW: read-only status when system uses UFW
sudo ufw status numbered
~~~

`firewall-cmd --list-all-zones` can show runtime or effective config depending on invocation, yet rich rules, direct rules, nft priorities, and other policies still need cross-checking. `ufw status` is a summary interface and does not always show every kernel chain/NAT rule. Do not assume an inactive `firewalld` service means no other rules exist.

### 10.2. How to Trace a Rule in nftables

**Simulated** example:

~~~nft
table inet filter {
    chain input {
        type filter hook input priority filter; policy drop;
        ct state established,related accept
        iifname "eth0" ip saddr 192.0.2.0/24 \
            ip daddr 203.0.113.20 tcp dport 8443 \
            counter accept
    }
}
~~~

Check sequentially:

1. Does the packet actually arrive at **this host** or get **forwarded** to a container/backend via another chain?
2. Does it enter `eth0` or another interface, e.g. `wg0`/`tun0` over VPN?
3. Is the source IP at the `input` hook still `192.0.2.10` or has it been SNATed?
4. Is the destination IP really `203.0.113.20` at this hook, or was it DNATed to another backend?
5. Are protocol TCP and **destination port** 8443 exact?
6. Which NEW/ESTABLISHED state is the packet in; did it match an earlier rule?
7. Did the rule's counter increase **during the reproduction itself**, or is it an old cumulative total?

Nftables supports **multiple base chains on the same hook at different priorities**; an `accept` verdict in one chain **does not rule out** packets being processed/dropped by another chain in the same pipeline. Read the entire relevant context and actual engine behavior, rather than using a single ACCEPT rule to declare the path completely open.

### 10.3. What Does a Zero-Increment Counter Mean?

If a test is reproduced and the counter of an "expected-match" rule does not increase:

- Packets did not reach that host/interface/hook.
- Source/destination IP differs from expected due to DNS/NAT/LB/VPN.
- Protocol/port/IP family differs.
- An earlier rule matched, or packets took another pipeline (FORWARD instead of INPUT, eBPF/fast path).
- Counters or sampling are not configured on that rule, were reset by a reload, or belong to another network namespace.

**Do not** claim an unchanged counter proves the firewall is unrelated. To pinpoint the issue, collect counters/drop logs at relevant layers and captures at exact locations. Even if the counter increases with ACCEPT, remaining layers and the application must still be checked.

### 10.4. Kernel Logs and Packet Captures

~~~bash
# Read firewall/kernel logs in an authorized window, if logging is enabled.
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:10:00'

# Capture only a bounded packet count on verified interface and endpoints.
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 192.0.2.10 and host 203.0.113.20 and tcp port 8443'
~~~

Logs help only if **rules are configured to log** and timestamps, interfaces, and IPs/ports match. Missing logs do not prove no drop occurred. Packet captures pre/post-netfilter, on the host, VPN interface, or veth/container may see different tuples; state the exact capture point. Seeing SYN on the server without SYN-ACK does not yet distinguish app vs. firewall; inspect listeners and drop counters.

## 11. Windows Defender Firewall: Inspecting Profiles and Effective Filters

Windows Firewall with Advanced Security applies rules by direction, protocol, address, port, profile, and program/service/interface conditions. A rule named "Allow API" may not be active on the current profile or may apply only to a specific program.

~~~powershell
# Current profile status; read-only
Get-NetFirewallProfile |
    Format-Table Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Enabled inbound rules related to query; display name is only a search step
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True -Direction Inbound |
    Select-Object -First 30 DisplayName, Action, Profile

# Example once exact rule is known:
$rule = Get-NetFirewallRule -PolicyStore ActiveStore -Name 'Example-Api-Inbound'
$rule | Format-List Name, DisplayName, Enabled, Direction, Action, Profile
$rule | Get-NetFirewallAddressFilter |
    Format-List LocalAddress, RemoteAddress
$rule | Get-NetFirewallPortFilter |
    Format-List Protocol, LocalPort, RemotePort
$rule | Get-NetFirewallApplicationFilter |
    Format-List Program

# Identify server-side IP/routes and TCP listeners
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Listen -LocalPort 8443
~~~

The name `Example-Api-Inbound` is a placeholder; if the rule does not exist, select a real rule within authorized scope. On Windows, in an inbound rule, `LocalPort` is typically the service port **on this host** and `RemotePort` is the peer's port; do not invert their meanings because clients normally use ephemeral ports.

### Pitfalls with Windows Rules

- `RemoteAddress` may restrict the source; `LocalAddress` restricts the local destination IP.
- An `Allow` rule can be overridden by a `Block` rule or other effective policy mechanisms; do not assume rules combine by display order.
- Domain/Private/Public network profiles, interface types, apps/services, and Group Policy can alter active rules.
- `Get-NetFirewallRule` returns only rule metadata; to know exact matching, inspect address, port, application, and interface/service filters.
- Windows containers and Hyper-V/WSL2 have separate network compartments/VMs and policy layers from the Windows host.

**Never use** `Set-NetFirewallProfile -Enabled False` or "disable all firewalls" to test on user/production machines. If a rule change is needed, restrict source/destination/port/protocol and request approval through change control.

## 12. Cloud: Security Groups, Network ACLs, Routes, and Multi-Layer Policies

In cloud infrastructure, "opening a security group" is only part of the path. There may also be:

- Route tables, VPC/VNet peering, VPN, transit gateways, NAT gateways, and LBs.
- Security groups/NSGs attached to NICs/instances/subnets per product.
- Independent subnet Network ACLs or policies, sometimes **stateless**.
- Centralized firewalls, WAF/API gateways, and identity-based policies.
- Host firewalls inside VMs and application listeners.
- Egress rules at the source and ingress rules at the destination.

### 12.1. AWS Example: Security Groups vs. Network ACLs

**Example following the common AWS model:**

| Component | Key Property | When Checking a TCP Connection |
| --- | --- | --- |
| Security group (SG) | Stateful, allow rules; evaluated by attachment and SG conditions | Source SG egress, dest SG ingress; return traffic of allowed flows is usually tracked by state |
| Network ACL (NACL) | Stateless, numbered allow/deny per inbound/outbound at subnet | Must check both forward request and return to ephemeral ports in respective ACLs |
| Route table | Determines packet path | Security group allow does not create a missing route |
| Load balancer | Has frontend listener, target group/health, and NAT/proxy layers | LB and target SGs may use different sources/destinations/ports |
| OS firewall | Rules inside EC2/VM | Cloud allow does not mean the host accepts the packet |

**Do not extrapolate** from the AWS example that every cloud uses these exact rule types and semantics. Azure NSG and Google Cloud VPC firewalls have product-specific priorities/directions and state tracking; what you must inspect are **effective security rules and effective routes** on the exact NIC/subnet/resource, not just intended configs.

### 12.2. Direction Matrix for Stateless ACLs (Illustrative)

~~~text
Client source 192.0.2.10:53124 → Server 203.0.113.20:8443

Server subnet side:
  Inbound NACL:  TCP from 192.0.2.10 to dest port 8443
  Outbound NACL: TCP from server source port 8443
                 to client dest ephemeral port 53124

Client subnet side (if also enforcing stateless NACL):
  Outbound: request to server 8443
  Inbound:  response to client ephemeral port 53124
~~~

This reflects **packet symmetry logic**, not a mandate to open all ephemeral ports from all sources on every ACL. Design rules around actual subnets, real dynamic/NAT port ranges, and least privilege; ensure return traffic has proper routes and policies.

### 12.3. How Do Flow Logs Help?

Cloud VPC/NSG flow logs can report source/destination/protocol/port, ALLOW/DENY action, and interface/zone from the **logging vantage point**. However:

- They may sample or aggregate over intervals rather than logging every packet.
- An ACCEPT action at one point does not prove all firewalls and applications permit the flow.
- Certain packet/traffic types may not be logged or are classified under platform-specific semantics.
- When NAT/LB exists, verify whether logs record **pre- or post-NAT tuples**.
- Log arrival time in storage can lag behind when the flow occurred.

To reach a conclusion, combine flow logs with route tables, security policies, selected targets, host listeners, and captures/backend logs. Never paste logs containing private IPs, identities, or tenant metadata into unauthorized channels.

## 13. Kubernetes: NetworkPolicy Is Pod-Selection Rules, Not Just CIDR/Port

A Kubernetes `NetworkPolicy` is an API describing ingress/egress restrictions for selected pods. When using a CNI that enforces NetworkPolicies, inspect:

1. Does a policy's `podSelector` select the **failing destination or source pod**?
2. Does `policyTypes` include `Ingress`, `Egress`, or both?
3. Which namespace/pod labels or `ipBlock` do `from`/`to` select?
4. Which **protocol** (TCP/UDP/SCTP depending on platform) and port do `ports` specify?
5. How do multiple policies selecting the same pod combine under additive allows? Is there a default deny once isolated in a direction?
6. Does the CNI/service mesh enforce additional policies outside NetworkPolicy?

### 13.1. Independent Ingress/Egress and Additive Allow Policies

In the standard NetworkPolicy model:

- A pod **not selected by any NetworkPolicy** isolating ingress has no API NetworkPolicy restrictions on ingress by default.
- When a policy selects a pod and isolates ingress, ingress traffic must be permitted by at least one matching ingress rule in the **effective policy set**.
- Egress is evaluated similarly but **independently**.
- When both the source pod is egress-isolated and the destination pod is ingress-isolated, the flow must be allowed at **both ends** under applicable policies.
- Allow rules from multiple NetworkPolicies selecting the same pod combine additively; the standard NetworkPolicy API does not define a first-match order of deny rules like ACLs. A CNI may offer **extended policies** with their own deny/priority rules.

**Do not assume** "no NetworkPolicy" means traffic definitely passes: cloud SGs, node firewalls, service mesh policies, routes, kube-proxy, and app listeners still apply.

### 13.2. Example Restricted Ingress NetworkPolicy (Illustrative)

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-from-client
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: client
      ports:
        - protocol: TCP
          port: 8443
~~~

This rule illustrates permitting pods labeled `app=client` **within the same `demo` namespace** to reach `app=api` pods on TCP 8443 when the CNI enforces the policy. It **does not** automatically permit pods in other namespaces carrying the same label. To select another namespace, inspect `namespaceSelector` and the corresponding selector structure rather than guessing from namespace names.

The client side may also have restrictive egress policies; if egress does not allow the destination, an ingress rule on the API side is insufficient.

### 13.3. Pod IP, Service VIP, DNAT, and ipBlock Policies

A client pod request to `api.demo.svc.cluster.local:443` may be translated by the Service to `PodIP:8443`. NetworkPolicies are typically written using pod selectors or IP blocks, and policy evaluation order relative to Service NAT can vary by CNI/dataplane. Do not assume `ipBlock` always matches **pre-DNAT ClusterIP** or **post-DNAT PodIP** across every cluster. When precision matters, inspect CNI documentation and telemetry, EndpointSlices, and real sources/destinations.

~~~bash
# Read-only; replace namespace/service/pod names with your real environment
kubectl get networkpolicy -n demo
kubectl get networkpolicy -n demo -o yaml
kubectl get pods -n demo -o wide --show-labels
kubectl get svc -n demo api -o wide
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api
~~~

A `Ready` pod and a Service with endpoints do not prove NetworkPolicy permits real TCP/UDP flows. Conversely, an application image lacking `curl`/`ss` **does not** prove a policy blocked traffic; use authorized debugging tools.

### 13.4. Sidecars, Service Mesh, and L7 Policies

Sidecars/gateways can enforce identity, mTLS, HTTP method/path, and egress policies. TCP to a sidecar may be allowed while the sidecar returns `403` or resets due to L7 authorization. If a debug pod lacks the real pod's sidecar/identity, a test from the debug pod **is not equivalent** to an application request.

Never disable CNI, NetworkPolicy, or sidecar injection to "see if it connects" without an approved plan. Compare effective policies, pod labels, service accounts, and routes/logs of the exact workload.

## 14. Docker, Containers, and Network Namespaces

Each container may have its own network namespace; `127.0.0.1` inside a container is not the host's localhost. Docker/Podman can use bridge NAT, host mode, rootless forwarding, or VM networking. When checking firewall rules:

~~~bash
# Read-only inspection of authorized metadata/network mode/port mappings
docker inspect --format '{{.HostConfig.NetworkMode}} {{.State.Pid}}' api
docker port api

# On the host, inspect rules if authorized
sudo nft -a list ruleset

# Inside the container if ip/ss are available
docker exec api sh -c 'ip -br addr; ss -lntp'
~~~

**Common mismatches:**

- Host publishes `8443:8080/tcp`, yet the app inside the container only listens on `127.0.0.1:8080`. Port mapping **does not override the app's bind** on the container IP.
- The host firewall sees DNAT or bridge traffic in the FORWARD chain, while an engineer inspects only INPUT.
- Host rules allow TCP 8443, while the runtime actually published **UDP 8443** or vice versa.
- Container source IP across bridge/SNAT may differ from the original app IP when reaching another backend.
- Rootless/Desktop modes add proxy/VM layers, so the packet path differs from standard Docker Engine Linux bridges.

Never run `iptables -F` or delete runtime-created chains to test; doing so can break routing and security for other containers.

## 15. Packet Capture: Separating Emitter, Drop Point, and Return Path

Packet captures determine **whether a packet reached a point**, but cannot identify which rule dropped it without correlating firewall telemetry.

### 15.1. Three Priority Measurement Points

~~~text
Point C: client/VPN interface
  Is SYN sent with the right src/dst IP/port?
          |
          v
Point F: pre/post-firewall or gateway/NAT
  Does packet enter F? Exit F? Does tuple change?
          |
          v
Point S: server/backend interface
  Does SYN arrive? Does server reply SYN-ACK/RST?
          |
          v
Return path: does SYN-ACK return to client with valid flow state?
~~~

~~~bash
# Short capture on authorized client or server
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 192.0.2.10 and host 203.0.113.20 and tcp port 8443'

# When NAT exists, use another filter for the post-NAT tuple if applicable
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 198.51.100.50 and host 203.0.113.20 and tcp port 8443'
~~~

### 15.2. Interpreting Captures by Branch

| Client Sees | Server Sees | Investigation Direction |
| --- | --- | --- |
| SYN sent | No SYN arrives | Route, forward firewall drop, DNAT/LB, verify capture/interface |
| SYN sent, times out | SYN arrives, server sent SYN-ACK | Return path, asymmetric routing, SNAT/conntrack, stateless ACL |
| SYN sent, receives TCP RST | SYN reaches server, server RSTs | Listener not open or host policy reject; check logs/`ss` |
| SYN sent, receives TCP RST | Server sees no packet | Middlebox/proxy may generate RST; do not blame server |
| TCP completes | TCP completes | Check TLS/HTTP/app policy if business logic still fails |
| UDP sent by client | UDP not seen on server | UDP-specific ACL/NAT/LB/NetworkPolicy; TCP success is insufficient |

A host capture can catch packets **before a policy hook drops them**; seeing a packet on an interface does not mean the application received it. Packets traversing tunnels, eBPF/XDP, veths, or loopback might not appear on the physical interface being captured. Use logs/counters and organization-approved observation points; there is no need to decrypt TLS or capture user payloads just to observe TCP tuples.

### 15.3. Do Not Confuse tcpdump Drops with Service Drops

When `tcpdump` reports "dropped by kernel," packets may have been dropped **in the tool's capture path** because the capture buffer could not keep up; it does not prove the firewall or application socket dropped the same count. If a pcap misses packets, inspect capture loss rates and NIC/firewall/application telemetry before concluding.

## 16. Process for Computing Effective Policy: One Condition at a Time

When a flow fails, build a **match table** at each enforcement point:

| Condition | Packet Value at F2 | Expected Rule | What Needs Verification |
| --- | --- | --- | --- |
| Time | 10:03:12 +07:00 | Which rule revision is active? | Actual policy version, not desired config |
| Direction | Ingress to backend | Inbound rule? | Attached to right interface/zone/NIC |
| Protocol | TCP | TCP 8443 or TCP 8080? | Was the port DNATed? |
| Source IP | `198.51.100.50` post-SNAT | `192.0.2.0/24`? | **No match** if rule still requires pre-SNAT IP |
| Destination IP | `203.0.113.20` | `203.0.113.20/32` | Address matches |
| Destination port | `8080` post-port-forward | `8443`? | **No match** if rule checks post-DNAT 8080 |
| Source port | `40001` | ANY or specific range | Is it overly restricted on source port? |
| State | NEW | ESTABLISHED-only rule? | NEW is not allowed without another rule |
| Priority | Higher deny rule | Lower allow rule | Decided earlier? |
| Next layer | Host INPUT/FORWARD and app | Other policies? | Allow at F2 is insufficient |

**Example conclusion:** At point F2 after SNAT/DNAT, the packet fails to match the supposedly "open" rule because **the source IP and destination port changed**. This is a testable hypothesis via logs/NAT state/captures. Do not alter rules until you prove F2 is where packets drop and determine the minimum allowed scope.

### 16.1. Comparison Matrix: Same Destination, One Variable Changed

Suppose the service is verified listening on TCP 8443 on a VIP:

| Test | Source | Destination | Protocol/Port | Hypothetical Result | Comparison Meaning |
| --- | --- | --- | --- | --- | --- |
| T1 | Office A: `192.0.2.10` | VIP X | TCP 8443 | Success | Baseline from authorized group |
| T2 | VPN B: `192.0.2.130` | VIP X | TCP 8443 | Timeout | Suspect source/subnet policy, VPN route/NAT |
| T3 | VPN B | VIP X | TCP 443 | Success | Same source, different port; does not prove 8443 is open |
| T4 | VPN B | VIP Y | TCP 8443 | Success | Same source/port, different destination |
| T5 | Office A | VIP X | UDP 8443 | Timeout | Different protocol; do not extrapolate from TCP |
| T6 | VPN B | VIP X | IPv6 (if AAAA exists) | Timeout | IPv6 path/policy differs from IPv4 |

Changing only one variable **is not always possible** because a VPN brings its own proxy/NAT/route; record co-varying factors and gather supplementary evidence. A TCP success does not replace real HTTP/TLS checks if users report higher-layer errors.

## 17. Six Illustrative Scenarios with Solutions

### Scenario A — Rule Permits Office, but VPN Uses a Different Source IP

**Context:** API `203.0.113.20:8443` is permitted from `192.0.2.0/25`. Office source `192.0.2.10` connects; VPN client behind tunnel with source `192.0.2.130` fails.

**Evidence:** Server firewall logs deny ingress packets from `192.0.2.130`; the allow rule covers only `192.0.2.0/25` (`.0` to `.127`); TCP listener exists, return route is valid.

**Conclusion:** The VPN source is outside the allowed subnet. The policy team should verify the standard VPN range and business access authorization, then update to the **minimum approved scope** if warranted. Never open `0.0.0.0/0` or disable the firewall just because one source is missing.

### Scenario B — TCP 443 Open, Service Uses QUIC/UDP 443

**Context:** HTTPS HTTP/2 over TCP 443 works; an app requiring HTTP/3/QUIC over UDP 443 times out.

**Evidence:** Ingress security policy allows only TCP 443; client captures show UDP datagrams, yet frontend sees none while TCP handshakes succeed.

**Conclusion:** TCP rules do not include UDP. Verify **whether QUIC is an authorized requirement**, whether the LB listener supports UDP/QUIC, and inspect UDP path policies; do not conclude "443 is open so the firewall is unrelated."

### Scenario C — DNAT Changes Destination from VIP:8443 to Backend:8080

**Context:** Clients hit VIP `198.51.100.20:8443` via LB DNAT to `203.0.113.20:8080`; the backend firewall only allows dport 8443.

**Evidence:** On the backend interface, SYN has destination port 8080; host firewall logs drops or lacks an allow rule for dport 8080; `ss` shows the app listening on 8080.

**Conclusion:** The backend firewall must be evaluated against **the port it actually sees post-forwarding**, not the public port. Propose a narrow rule only for the proxy/LB source and backend 8080 after verifying policy ownership.

### Scenario D — Stateful Ingress Is Correct, Return Path Crosses Another Firewall

**Context:** SYN reaches the backend and the backend replies SYN-ACK, yet the client times out. Requests cross F1; replies return via F2 with separate stateful inspection.

**Evidence:** Server capture sees SYN/SYN-ACK, client capture sees only repeated SYNs; F2 logs drops as INVALID/no flow state. Return routing points through F2.

**Conclusion:** Strong suspicion of **asymmetric routing / unsynchronized firewall state**, not a missing server listener. Coordinate topology, routing, and state-sharing checks; do not add a blanket allow rule when routing design is the root cause.

### Scenario E — Kubernetes NetworkPolicy Ingress Is Good, Client Egress Is Isolated

**Context:** API pods allow TCP 8443 ingress from pods labeled `app=client`; the client pod also has an Egress NetworkPolicy permitting only DNS UDP/TCP 53.

**Evidence:** CNI policy evaluation shows the client pod is denied egress to API PodIP:8443; the API ingress policy already permits the right label. Service DNS resolves, yet TCP to API times out.

**Conclusion:** Looking only at the API's ingress rule is incomplete. **Both client egress and API ingress** must permit the flow under NetworkPolicy semantics; add an approved egress allow for the exact pod/namespace/port rather than modifying DNS when names already resolve.

### Scenario F — Firewall Allows, WAF Returns HTTP 403

**Context:** Client completes TCP/TLS to frontend, receives HTTP `403 Forbidden` on POST `/admin/update`; GET `/health` returns 200. The firewall team confirms TCP 443 ingress is allowed.

**Evidence:** WAF/API gateway logs deny based on authorization/method/path rules; backend never receives POST. Both TCP and TLS succeeded.

**Conclusion:** The failure lies in **L7/WAF policy or access permissions**, not an IP firewall blocking TCP port 443. Inspect permissions, WAF rules, and sanitized requests; do not disable WAF or open more ports.

### Scenario G — Stateless ACL Blocks Return Ephemeral Port

**Context:** A stateless subnet ACL permits client outbound TCP to server `:8443` and server inbound `8443`; the return direction lacks an allow to the client's ephemeral port.

**Evidence:** Client SYN reaches server; server sends SYN-ACK with source port 8443 to destination port 53124; client-side subnet ACL blocks this inbound reply.

**Conclusion:** Inspect **return rules with the real ephemeral range** and NAT/routing paths across stateless subnets. Do not open inbound TCP 8443 on the client side because the reply's **destination** is 53124, not 8443.

### Scenario H — IPv4 Allowed, IPv6 Blocked

**Context:** `api.example.com` returns A and AAAA. IPv4 clients succeed; devices preferring IPv6 time out.

**Evidence:** `curl -4` to IPv4 succeeds; `curl -6` fails; host listeners and ingress policies are IPv4-only, or IPv6 routes/ACLs do not match.

**Conclusion:** Suspect the **IPv6 path or IPv6 endpoint**, though you cannot blame only an IPv6 rule without checking routes/listeners/captures. Compare IPv6 source/destination prefixes, destination port, v6 listeners, and policies at every layer; do not arbitrarily delete AAAA records.

## 18. Step-by-Step Isolation Workflow

~~~text
Client reports timeout/refused/service error
                     |
                     v
       Identify hostname, protocol, port, client IP
                     |
                     v
       Real DNS/IP, is there proxy/LB/VPN/NAT?
                     |
                     v
       Write tuple C:srcport → VIP:destport
       and post-NAT/proxy → backend tuple if present
                     |
                     v
       Does SYN/UDP datagram leave client interface?
          | No → app/proxy/client egress/route
          | Yes
          v
       Does packet reach and exit firewall/front-end?
          | No → route/NAT/ACL/drop before that point
          | Yes
          v
       Does server receive packet at right IP:port and listener?
          | No → host/CNI ingress, post-NAT tuple
          | Yes
          v
       Does reply return to client with valid state/route?
          | No → egress/stateless ACL/asymmetric NAT
          | Yes
          v
       Do TCP/TLS/HTTP/gRPC complete per business logic?
          | No → TLS policy, WAF/proxy, app/DB egress
          | Yes → verify timing, client type, and real failing attempt
~~~

### Eight Operational Steps on a Real Incident

1. **Lock down symptoms and scope:** source machine, VLAN/VPN, URL, TCP/UDP/ICMP protocol, IP:port, timestamp, timeout/refused/HTTP status, and client runtime. Record which layer responded.
2. **Verify DNS, proxy, and routes:** did the client pick A or AAAA; is the target a VIP/LB or backend, external vs. upstream port; is there a forward proxy or NAT?
3. **Map enforcement points:** source egress, subnet ACL, centralized firewall, LB/ingress, cloud SG, host firewall, NetworkPolicy, WAF.
4. **Write tuples per hop:** source/destination IP:port, protocol, and direction at each device **pre/post-NAT**; never use one tuple for every hop.
5. **Read effective policies:** direction/zone/interface, source/dest CIDR, source/dest port, protocol, state, priority/default, and identity; record revision at failure time.
6. **Collect packet/counter/log evidence:** did SYN leave, how far did it get, was there SYN-ACK/RST, which counter incremented, which rule dropped/rejected; align return paths and clock times.
7. **Inspect app layers after TCP:** TLS/SNI, HTTP status, gRPC/WAF/proxy/backend logs; stop investigating IP firewalls once L7 failure is proven.
8. **Report bounded findings and propose a safe test:** recommend only a minimal rule change after identifying the exact enforcement point and approver; re-measure from the **actual failing source** afterward, not just from server localhost.

## 19. Handoff Notes Template

~~~text
Incident and impact: ...
Timestamp, timezone, affected user/site/VPN scope: ...
Client runtime, hostname/URL, and actual DNS A/AAAA: ...
Protocol and target service (TCP/UDP/ICMP; HTTP/3 if any): ...
Original tuple: source IP:port → dest IP:port: ...
Addresses and ports after each DNAT/SNAT/proxy: ...
Enforcement points F1/F2/host/SG/NACL/NetworkPolicy/WAF: ...
At each point: direction, interface/zone, identity, rule ID: ...
Source/dest CIDR, src/dest port, protocol, state: ...
Priority/order, implicit/default policy, revision: ...
Rule match counter/log action (delta and window): ...
Forward/return routes, NAT state, asymmetric path: ...
Server/container/pod listener and app status: ...
Client/firewall/server captures: SYN/SYN-ACK/RST/UDP/ICMP: ...
TCP, TLS, HTTP/gRPC, proxy/ingress status results: ...
Controls across source/dest/port/protocol/IPv4/IPv6: ...
Proven cause: ...
Remaining hypotheses and data gaps: ...
Approved minimal test or rule change: ...
Owner, rollback, and post-fix verification measurements: ...
~~~

**Security limits during investigation:** Firewall/cloud flow logs, pcaps, network policies, and ruleset dumps may contain private IPs, tenant configs, identities, and sensitive data. Export only what is needed, redact tokens/cookies/credentials, and restrict retention. Never run `iptables -F`, `nft flush ruleset`, disable Windows Firewall, disable NetworkPolicy, delete conntrack, or open `0.0.0.0/0` just to confirm a hunch. If a real rule change is needed, follow change-control, least privilege, and rollback capability.

## 20. Self-Check Questions

**Q1.** A server ingress rule allows `TCP dport 8443` from `192.0.2.0/24`. Does client `192.0.2.10:53124` need **source port 8443** to match?

**Answer:** No. Port 8443 is the server's **destination port**. Clients normally use an ephemeral source port like 53124; rules must evaluate source and destination ports properly.

**Q2.** Does an IPv4 allow rule `0.0.0.0/0` permit IPv6 `2001:db8::10`?

**Answer:** Not automatically. IPv4 and IPv6 are distinct address families; IPv6 policies must be evaluated separately.

**Q3.** Stateful firewall F1 allows client TCP SYN to the backend. Must you add a reverse rule so SYN-ACK can exit?

**Answer:** Not necessarily with a stateful firewall holding valid state. However, with **stateless** ACLs, or if return traffic crosses a different firewall without shared state, bidirectional policies must be reviewed.

**Q4.** The server sees SYN and sends SYN-ACK, yet the client still times out. What should be checked first?

**Answer:** The return path: routes, NAT state, asymmetric routing, stateless ACLs, and stateful firewalls on alternate paths. Do not claim the server isn't listening.

**Q5.** The VIP is `:8443` and the backend receives `:8080` post-DNAT. Which port should the backend's host firewall rule match?

**Answer:** The port the host firewall actually **sees at its hook**, typically 8080 in this post-DNAT example—do not assume the VIP port.

**Q6.** The server firewall sees source `198.51.100.50` due to SNAT, while the allow rule specifies `192.0.2.0/24`. Does that rule match?

**Answer:** No, if the rule evaluates **post-SNAT** and the source is already `198.51.100.50`. Verify the tuple at the enforcement point.

**Q7.** An allow rule exists, but a higher-priority DENY precedes it in a first-match engine. What is the outcome?

**Answer:** The DENY rule can block first; read order/priority/defaults per the specific engine rather than just locating an allow line.

**Q8.** `curl` returns HTTP 403 from an API gateway. Does this prove the IP-layer firewall is blocking TCP 443?

**Answer:** No. TCP/TLS and HTTP already reached the gateway; inspect WAF/authz/gateway logs to locate the source of the 403.

**Q9.** Why might `nft list ruleset` contain an `accept` rule while packets are still dropped?

**Answer:** Packets might not match that rule, or another chain/hook/policy processes them afterward; a verdict in one chain does not prove the entire path permits traffic.

**Q10.** A Kubernetes NetworkPolicy permits API ingress from a client pod, yet the client pod has an egress deny. Will the flow succeed?

**Answer:** Generally no. When both directions are isolated by active policies, both **client egress** and **API ingress** must allow the traffic appropriately.

**Q11.** `UdpNoPorts` increments in kernel logs—can you conclude the firewall dropped UDP?

**Answer:** Not yet. UDP packets may have reached the host with no matching socket on that IP:port, or namespace/bind configuration is wrong. Check `ss -u`, captures, NAT, and rule logs.

**Q12.** TCP 443 works, while HTTP/3 over UDP 443 fails. Is the TCP 443 rule sufficient?

**Answer:** No. UDP 443 is a separate protocol; inspect listeners, policies, and the UDP/QUIC path.

**Q13.** Why can't "no firewall logs" be equated to "no firewall drops"?

**Answer:** Logging may be disabled, rate-limited, sampled, or packets may be blocked elsewhere. Verify counters/captures/rule evaluation at the exact enforcement point.

**Q14.** Which port must a client-side stateless NACL permit for a TCP SYN-ACK reply if the client uses source port 53124?

**Answer:** The reply goes **to client destination port 53124**, while the server's source port is 8443. The rule must reflect the direction and valid ephemeral range.

**Q15.** A Pod is `Ready` and its Service has an EndpointSlice, yet clients still time out. Does that rule out NetworkPolicy?

**Answer:** No. Readiness and Service discovery do not mean CNI egress/ingress policies or cloud SGs permit traffic. Check source/destination pod labels, protocols/ports, and NAT paths.

**Q16.** Why can running `curl` from a laptop vs. an app pod give different results for the same URL?

**Answer:** Source IP, routes, VPN, forward proxy, DNS, NetworkPolicy, namespace, identity, or TLS trust may differ. Record the context and never treat the two sources as equivalent.

**Q17.** The firewall allows TCP to the backend, TCP handshake succeeds, and TLS fails on certificate verification. Should more ports be opened?

**Answer:** No basis for doing so. The failure is at the TLS layer; check SNI, CA/trust, certificates, and mTLS rather than changing IP firewalls.

**Q18.** What makes an "allow any source TCP 8443" rule dangerous when used for debugging?

**Answer:** It expands the access surface beyond business requirements, can bypass network segmentation/trusted sources, and hides the cause. Propose only a minimal rule after proving the exact block point and securing approval/rollback.

## 21. Capstone Exercise

In an **authorized lab or test environment**, set up a client C, a NAT/LB point P, and a backend B listening on TCP 8080; the client calls VIP TCP 8443. Add a stateful firewall at the backend and a simulated stateless ACL on a subnet. Never send destructive traffic or test out-of-scope services.

Prepare at least four scenarios: (A) client source changes across VPN/SNAT; (B) post-DNAT backend port differs from VIP port; (C) return direction is blocked by a stateless ACL due to ephemeral ports; (D) IPv6 or UDP 8443 has a different policy than TCP/IPv4.

For each scenario, write out the **pre- and post-NAT 5-tuples**, mark **ingress/egress at each enforcement point**, read effective rule order/defaults, capture SYN/SYN-ACK/RST or UDP packets, and note corresponding allow/drop stats. Compare at least two competing hypotheses and select a test capable of falsifying a hypothesis **without disabling firewalls or broadly relaxing policies**.

Your conclusion is satisfactory when you prove **which layer and direction blocked the packets**, why a rule matched or failed to match, whether the **return path** is valid, and what remains unverified. Then describe a **least-privilege** change plan, expected impact, verification method, and rollback following organizational process.
