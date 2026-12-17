# Comparing IPv4 and IPv6 Connectivity to the Same Service

## Learning Objectives

In the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson guides investigating cases where **the same hostname and API yield different access results over IPv4 and IPv6**. Some systems work fine over IPv4 but time out over IPv6; some fail only on certain hosts due to address selection; and some appear "reachable" because the client silently falls back to IPv4 even though the IPv6 path is broken.

A reliable conclusion does not come from changing DNS, disabling IPv6, or opening firewalls based on guesswork. We need to compare the **same logical service**, pin the **IP family**, and record the **actual destination address, source IP, route, listener, firewall, TCP/QUIC, TLS, HTTP/gRPC, and backend** in each test.

After completing this lesson, you will be able to:

- Distinguish the meaning of **A/AAAA** records, IPv4/IPv6 addresses, **true dual-stack**, and translation mechanisms such as NAT64/DNS64.
- Explain why **a hostname having both A and AAAA records does not guarantee** every client connects successfully over both stacks.
- Understand address selection, source address selection, and the **Happy Eyeballs** strategy, without mistaking fallback for healthy IPv6.
- Separate IPv6 **default route, Router Advertisement (RA), Neighbor Discovery (NDP), firewall, ICMPv6 Packet Too Big, and PMTUD** errors from TCP/TLS/HTTP errors.
- Use `dig`, `getent`, `ip -4/-6 route`, `ip -6 neigh`, `curl -4/-6`, `--resolve`, `openssl s_client`, `ss`, `tcpdump`, and Wireshark to construct repeatable control tests.
- Clearly see how **TLS SNI/HTTP Host**, proxy/CDN, IPv4 VIP, and IPv6 VIP can route to **two different backend groups** despite having the same URL.
- Write reports with an IPv4/IPv6 comparison table, hop-by-hop evidence, hypotheses, and low-impact tests, without disabling a protocol as the first "fix."

**Principle:** "HTTPS to `api.example.com` succeeded" is not a sufficient conclusion. You must know **which IPv4 or IPv6 address** the request reached, whether fallback occurred, whether TCP/TLS/HTTP completed, and **which backend system** produced the response.

## 1. Initial Scenario: Same URL, Two Different Outcomes

Suppose a public API is `https://api.example.com/health`. DNS is configured to return two groups of addresses:

```text
api.example.com.  A     203.0.113.80
api.example.com.  AAAA  2001:db8:20::80
```

On a Linux machine that has both IPv4 and IPv6:

```bash
curl -4 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

Illustrative output:

```text
IPv4: TCP connected; TLS verified; HTTP 200; total 0.18s
IPv6: TCP connect timeout; no TLS ClientHello; no HTTP status
```

From this data, we can state that **IPv4 works and IPv6 failed to complete TCP connect in this test**, which is **not yet enough** to claim "IPv6 firewall is blocking," "the AAAA record is wrong," or "the IPv6 backend is down."

Causes to distinguish include: the source host lacks an IPv6 route, selects an unsuitable source IPv6 address, NDP fails, the IPv6 firewall/security group differs from IPv4, the IPv6 VIP has no listener, the return route is missing, or TCP SYN/SYN-ACK is dropped in transit. If IPv6 TCP succeeds but TLS fails, shift focus to SNI/certificates/TLS endpoint instead of checking routing alone.

### 1.1. First Questions

1. **Was the same URL tested over both families explicitly?** An automatic request may use IPv4 even though AAAA exists.
2. **Which IP did each family actually connect to?** A hostname may have multiple A/AAAA records or split-horizon DNS.
3. **Are the source host, namespace, and network path identical?** Laptops, Pods, VMs, and proxies have different routes.
4. **Does the error occur at DNS, TCP, TLS, or HTTP?** An IPv6 timeout after SYN differs from HTTP 503 over IPv6.
5. **Do both VIPs serve the same application?** The IPv6 VIP might point to the wrong pool, port, ingress, or certificate.

## 2. What Is True Dual-Stack?

A **dual-stack** environment is capable of using both **IPv4 and IPv6** across the required components. However, "dual-stack" can describe **a host**, **a service**, **a network**, **a proxy**, or the **entire end-to-end path**; do not use the term without specifying its scope.

| Scope | What does "has IPv4/IPv6" mean? | What does it NOT prove yet? |
|---|---|---|
| DNS hostname | Has A and AAAA or a mechanism returning addresses for both families | That the client host has routes, firewall allows traffic, or a listener is active |
| Client host | Has usable IPv4 and IPv6 interfaces/source addresses | That outbound IPv6 Internet connectivity to the destination works |
| Server host | Has IPv4/IPv6 on NIC/loopback | That the process bound the right address/port and ingress is open |
| Load balancer | Receives client traffic over IPv4 and IPv6 | That upstreams use the same IP family or the same backend pool |
| Proxy/API gateway | Has IPv4/IPv6 frontends | Backend might be IPv4-only, or another tunnel/translation may be used |
| Kubernetes cluster | Pods/Services or nodes have dual-stack by design | That egress, CNI, NetworkPolicy, LB, and external DNS all support it properly |
| End-to-end path | Has a working path per family to the logical endpoint | That TLS/HTTP/application semantics are identical across all VIPs |

### 2.1. IPv6 Address Types to Recognize

| Type | Range/Characteristics | Diagnostic Meaning |
|---|---|---|
| **Global Unicast** | Within the global unicast space, commonly `2000::/3` | Used for globally routed connections according to policy and actual advertisements |
| **Unique Local Address (ULA)** | `fc00::/7`, in practice commonly `fd00::/8` | Used internally; routes/peering/VPN must allow it, not Internet-routable by default |
| **Link-local** | `fe80::/10` | Valid only within a single link; requires a **zone/interface** when the destination cannot be identified by IP alone |
| **Loopback** | `::1/128` | Reaches local host only; does not prove the service is externally reachable |
| **Unspecified** | `::/128` | Not a valid destination address for ordinary clients; commonly appears in `[::]` bind notation |
| **IPv4-mapped IPv6** | `::ffff:192.0.2.10` | API/socket representation of an IPv4 address inside an IPv6 address structure, not synonymous with an end-to-end IPv6 network |
| **Documentation** | `2001:db8::/32` | Used only in examples/learning, not a real public endpoint |

An address containing `:` does not mean the machine has **IPv6 Internet connectivity**. An interface usually generates a link-local IPv6 address automatically, yet missing global IPv6, RA/default route, or firewall rules can still cause Internet connections to fail.

### 2.2. IPv4 and IPv6 Are Two Separate Datapaths

```text
                         SAME HOSTNAME
                        api.example.com
                              |
               +--------------+---------------+
               |                              |
          DNS A record                   DNS AAAA record
      203.0.113.80                    2001:db8:20::80
               |                              |
          IPv4 route                      IPv6 route
               |                              |
       FW/LB IPv4 policy                FW/LB IPv6 policy
               |                              |
      IPv4 listener/VIP                IPv6 listener/VIP
               +--------------+---------------+
                              |
                     Logical application
```

The two branches may converge onto the same backend, or they may enter **two load balancers, two pools, or two ingress clusters**. Therefore, sharing the same FQDN does not guarantee identical routes, timeouts, firewall policies, TLS termination, or HTTP deployments.

## 3. DNS A and AAAA: Name Resolution Is Not Connectivity

### 3.1. Verify Both A and AAAA

```bash
# Query DNS using dig via the selected resolver.
dig api.example.com. A
dig api.example.com. AAAA

# Print concise answers for repeated comparison.
dig +short api.example.com. A
dig +short api.example.com. AAAA

# Host resolver/NSS uses getent, closer to some applications.
getent ahosts api.example.com
```

Record the IP, TTL, CNAME/chain, RCODE, answering DNS server, and timestamp. If A is correct but AAAA is wrong or stale, one group of clients may fail while other clients automatically fall back to A.

**Limitation:** `dig` sends DNS queries in its own way; `getent ahosts` uses NSS/getaddrinfo according to the environment. They **do not necessarily reflect** the cache, resolver, and address-selection algorithm of browsers, Java runtimes, Go applications, proxies, or DoH. On some systems, `getaddrinfo` with `AI_ADDRCONFIG` may omit IPv6 even when DNS has an AAAA record because the source lacks a suitable configured IPv6 address.

### 3.2. Having AAAA Does Not Guarantee Working Dual-Stack

DNS only distributes address information. Successful IPv6 client connectivity also depends on:

1. The client having a suitable source IPv6 address.
2. Having an IPv6 route/prefix and next hop toward the AAAA address.
3. Firewalls/NAT/proxies/LBs along the IPv6 branch allowing the flow.
4. TCP or QUIC to the IPv6 VIP/port working.
5. The TLS endpoint selecting the right certificate for SNI and negotiating the protocol.
6. The HTTP/gRPC backend properly handling the Host/path/method.

If AAAA returns a ULA such as `fd12:3456::80` to a client outside the VPN, lacking a route to the ULA can cause failure **due to split-DNS context**, not because the AAAA format itself is invalid.

### 3.3. A/AAAA Can Be a Set of Multiple IPs

```text
A:
  203.0.113.80
  203.0.113.81

AAAA:
  2001:db8:20::80
  2001:db8:20::81
```

A successful `curl -6` result might only hit `::80`; `::81` may still be broken. Reliable testing must record the **remote IP** and verify each endpoint individually if the goal is to validate the entire pool. Similarly, a CDN may rotate IPs by region, resolver, TTL, or time. Do not use a current lookup to infer with certainty the path taken by a request 20 minutes earlier.

### 3.4. DNS64/NAT64 Differs from Full Dual-Stack

In an **IPv6-only network with DNS64/NAT64**, a resolver may synthesize an AAAA record from an A record so an IPv6 client can reach an IPv4 service through NAT64. The client's connection is IPv6 to the translator, while the final backend may be IPv4-only.

```text
IPv6-only client -> DNS64 synthetic AAAA -> IPv6 NAT64 gateway
                                               |
                                               v
                                         IPv4 origin
```

Therefore, when seeing an "unusual" AAAA record, check the DNS64 prefix and network design; do not assume it is a native IPv6 backend VIP. Mechanisms like **464XLAT** can also let IPv4 applications work on IPv6-only access networks; do not interpret such a flow as two independent native paths solely from client-side results.

## 4. Which Address Does the Client Choose? Happy Eyeballs and Fallback

### 4.1. Address Ordering Is Not Simply "IPv6 Always First"

Operating systems and runtimes maintain destination/source address sorting policies (for example, RFC 6724 criteria and implementation variants). Some applications run **Happy Eyeballs**: attempting connections across families on a controlled schedule so users do not wait too long when IPv6 is broken.

Depending on the client, resolver, network state, and version:

- The client may try IPv6 first.
- The client may initiate IPv4 when IPv6 has not connected in time, with implementation-dependent delay/racing.
- The faster connection may win; the other attempt is canceled.
- DNS cache and telemetry may influence subsequent selections.
- A proxy may be the party choosing the origin IP, rather than the client.

**There is no single fixed fallback delay across all applications.** Never state "IPv6 works" just because a website opens successfully; the browser may have used IPv4.

### 4.2. Why Does Normal Browsing Feel Fast While One Specific App Is Slow?

A browser with Happy Eyeballs can switch quickly to IPv4; an older HTTP library or a strict IPv6-preferring configuration may **wait for the TCP timeout** before trying IPv4. On the same network you might see:

```text
Browser:
  AAAA -> IPv6 SYN timeout
  A    -> IPv4 connects quickly
  User: Page still loads, possibly with slight delay

Legacy service:
  AAAA -> IPv6 SYN timeout
  Fails to fall back within 3s deadline
  User: API connection timeout
```

**Verification step:** force the family with `curl -4`, `curl -6`, and record the TCP remote IP and application logs. Do not use "the browser works" to dismiss an IPv6 failure.

### 4.3. Do Not Use Priority Changes to Mask an Incident Immediately

Changing address selection policy, deleting AAAA, or disabling IPv6 may cause a client to use IPv4 and temporarily reduce errors, but it can **mask broken IPv6 routing/firewall/listeners** and break IPv6-only users. Rolling back an AAAA record should only be an operational decision with assessed impact, not the default diagnostic step.

## 5. IPv6 Starting Point at the Client: Source Address, RA, Gateway, and NDP

IPv4 is commonly checked via IP/subnet/default gateway/ARP. IPv6 has several components that must be measured separately:

- Are **global/ULA addresses** assigned and in a usable state?
- **Prefix length**, temporary/privacy addresses, and source selection.
- **IPv6 default route** via a link-local router or internal routing.
- **Router Advertisement (RA)** providing default router, prefix, and flag information per configuration.
- **SLAAC** and/or DHCPv6 providing address information per design.
- **Neighbor Discovery Protocol (NDP)** using ICMPv6 to resolve the next-hop MAC.
- Do firewalls/RA Guard/source validation allow essential RA/NDP/ICMPv6 messages through?

### 5.1. IPv6 Default Gateway Does Not Work Like Default DHCPv4

In IPv6, default routers are usually learned via **Router Advertisements** or static configuration; standard DHCPv6 does not provide a "default router option" like typical DHCPv4. A client that receives an IPv6 address from DHCPv6 can still **lack a default route** if RAs are blocked or ignored by policy.

An IPv6 gateway often appears in the routing table as **link-local**:

```text
default via fe80::1 dev eth0 proto ra metric 100
```

This is normal. A link-local address is meaningful only within a single link/interface; the interface must be specified to identify the next hop.

### 5.2. Diagnostic Commands on Linux

```bash
# Check both families from the same test source.
ip -br -4 address
ip -br -6 address

# Effective IPv6 routes and rules.
ip -6 route show table all
ip -6 rule show

# Look up the route to the IPv6 VIP in the application's exact network namespace.
ip -6 route get 2001:db8:20::80

# Inspect NDP neighbor state for next hops/peers on the link.
ip -6 neigh show

# Cross-check IPv4 route.
ip -4 route get 203.0.113.80
```

Example route output:

```text
2001:db8:20::80 via fe80::1 dev eth0 src 2001:db8:10::15 metric 1024
```

Meaning: the kernel **intends** to send to next hop `fe80::1` via `eth0` using source `2001:db8:10::15` in this lookup context. This **does not yet prove packets passed the gateway**, that NDP resolved, or that firewall/return paths work.

### 5.3. IPv6 Address States

Linux may show states such as `tentative` while performing **Duplicate Address Detection (DAD)**, or `deprecated` when an address is still valid but no longer preferred for new connections. Temporary addresses can rotate, causing the source address of two tests to differ.

When seeing "only one IPv6 host fails," record specifically:

- Selected source IPv6 address.
- Whether the address is tentative, deprecated, dadfailed, or subject to special policy.
- Whether a usable global source and default route exist.
- Whether the interface has link-local and proper RA router information.
- Whether the next-hop neighbor entry is `REACHABLE`, `STALE`, `INCOMPLETE`, or `FAILED`.

NDP `STALE` is not an error by itself; the kernel can re-probe when needed. Persistent `INCOMPLETE`/`FAILED` for the next hop warrants inspecting Neighbor Solicitation/Advertisement and L2/RA policy.

### 5.4. IPv6 Packets Failing on the First Link

If the gateway neighbor cannot be resolved, the client may **fail to send TCP SYN out onto the target link**, even though `ip -6 route get` shows the right next hop. Capture:

```bash
# Observe ICMPv6 and neighbor discovery on the right interface.
sudo tcpdump -ni eth0 -vv 'icmp6'
```

NDP uses ICMPv6 Neighbor Solicitation (type 135) and Neighbor Advertisement (type 136); RA is type 134, and Router Solicitation is type 133. These messages have special roles and commonly use link-local/multicast, so **a rigid "block all ICMPv6" policy cannot be applied blindly**.

## 6. Comparing TCP Connect on IPv4 and IPv6

### 6.1. Equivalent TCP Handshake Pattern, Different Addresses and Paths

```text
IPv4:
  10.10.1.15:51500 -> 203.0.113.80:443 SYN
  203.0.113.80:443 -> 10.10.1.15:51500 SYN,ACK
  10.10.1.15:51500 -> 203.0.113.80:443 ACK

IPv6:
  [2001:db8:10::15]:51502 -> [2001:db8:20::80]:443 SYN
  [2001:db8:20::80]:443 -> [2001:db8:10::15]:51502 SYN,ACK
  [2001:db8:10::15]:51502 -> [2001:db8:20::80]:443 ACK
```

TCP SYN/SYN-ACK/ACK semantics are similar, but **IP stacks, routing tables, neighbor discovery, firewalls, and listeners** may be completely different. Differences in IPv6 can occur before TCP, during TCP, or after TCP.

### 6.2. TCP-Only Commands for Both Families

```bash
# Check TCP connect only; does not evaluate TLS/HTTP.
nc -4 -vz -w 3 203.0.113.80 443

nc -6 -vz -w 3 2001:db8:20::80 443

# Inspect sockets and listeners by family if permitted.
ss -4 -tan
ss -6 -tan
ss -4 -ltnp 'sport = :443'
ss -6 -ltnp 'sport = :443'
```

A successful `nc` connection proves **the TCP port accepted a connection at the time of measurement**, not that the TLS certificate, SNI, ALPN, HTTP status, or backend are healthy. If `nc -6` times out, prioritize route/NDP/firewall/IPv6 listener and return path rather than immediately replacing certificates.

### 6.3. IPv6 Connections to Link-Local Addresses Require Scope/Interface

For example, link-local `fe80::1234` is valid only on one link. When using tools, a zone ID such as `%eth0` may be required:

```bash
# Example test on the same LAN only, if the tool supports zone IDs.
ping -6 -c 2 'fe80::1234%eth0'
```

Do not use link-local as an Internet destination IP. Do not place another host's link-local address in a public URL; testing a service over global IPv6 must use an advertised/properly routed endpoint.

## 7. Listener and Load Balancer: Is a Service Listening on Both Stacks?

An application binding port `443` on IPv4 does not automatically listen on IPv6. You must verify at the **exact TCP/TLS endpoint** that DNS AAAA points to (server, LB, ingress, or reverse proxy).

### 7.1. IPv4-Only, IPv6-Only, and Dual-Stack Sockets

| Bind/listener | Possible Meaning | Notes |
|---|---|---|
| `0.0.0.0:443` | Listens on all suitable IPv4 addresses | **Does not imply** listening on IPv6 |
| `[::]:443` | IPv6 wildcard listener | Whether it accepts IPv4-mapped connections depends on `IPV6_V6ONLY`/OS/app |
| `203.0.113.80:443` | Specific IPv4 bind | Valid only when the IP exists on the corresponding host/virtual config |
| `[2001:db8:20::80]:443` | Specific IPv6 bind | Does not necessarily imply an IPv4 listener |
| Dual-stack LB frontend | Two listeners/frontends or equivalent mechanism | Upstream may still be IPv4-only or IPv6-only |

**Do not infer from seeing `[::]:443` that IPv4 is also listening**; different OSes and socket libraries have different defaults for `IPV6_V6ONLY`. Use `ss -4`/`ss -6`, test explicit connections, and read effective configuration.

### 7.2. Two VIPs Can Route to Two Different Backend Pools

```mermaid
flowchart LR
  DNS["api.example.com DNS"]
  DNS -->|"A 203.0.113.80"| V4["LB IPv4 frontend"]
  DNS -->|"AAAA 2001:db8:20::80"| V6["LB IPv6 frontend"]
  V4 -->|"pool A / TCP 8080"| BA["Backend group A"]
  V6 -->|"pool B / TCP 8443"| BB["Backend group B"]
```

If `curl -4` returns HTTP 200 while `curl -6` returns HTTP 503, IPv6 TCP/TLS may already be working, yet **pool B has no healthy endpoints**. The fault may then lie in LB health checks, backend port, network policy, deployment version, or upstream TLS. Do not label a 503 as "broken IPv6 routing" once an HTTP status has been received.

### 7.3. Reverse Proxies Can Translate Between Families

A reverse proxy with an IPv6 frontend and an IPv4 upstream:

```text
IPv6 client -- TCP/TLS IPv6 --> Reverse proxy
                                     |
                                     | HTTP/TCP IPv4 upstream
                                     v
                                IPv4 backend
```

The client tests IPv6 end-to-proxy, **not IPv6 end-to-backend**. If the gateway returns HTTP 502 when calling the IPv4 upstream, the error is on that hop even though the IPv6 frontend works. Record **two connection IDs/5-tuples**, because a proxy terminates and separates TCP/TLS sessions.

## 8. Firewall, Security Groups, and Return Path: IPv4/IPv6 Often Have Separate Policies

### 8.1. An IPv4 Allow Rule Does Not Open IPv6

Conceptual example:

```text
IPv4 policy:
  ALLOW src 10.10.0.0/16 -> 203.0.113.80 tcp/443

IPv6 policy:
  [missing] src 2001:db8:10::/48 -> 2001:db8:20::80 tcp/443
```

A system may only allow TCP/443 on IPv4 in its security group/NACL/firewall; IPv6 may have a different rule or **default deny**. Conversely, an `inet` nftables rule can apply to both IPv4 and IPv6 under appropriate conditions, so you must read the **match syntax** and effective hook. There is no universal rule that "both families are always completely independent" or "one rule automatically covers both."

### 8.2. Comparing Logs and Captures by Family

| Evidence | IPv4 | IPv6 |
|---|---|---|
| Source address | `10.10.1.15` | `2001:db8:10::15` |
| Destination VIP | `203.0.113.80` | `2001:db8:20::80` |
| L2 next hop | ARP to IPv4 gateway | NDP to link-local router or neighbor |
| Policy | IPv4/inet match | IPv6/inet match |
| Route | IPv4 table | IPv6 table |
| Return path | May traverse SNAT/NAT | May be global/ULA routed, or NAT66/NAT64 by design |
| ICMP to check | ICMPv4/PMTUD | ICMPv6/NDP/PTB are especially critical |

IPv6 is commonly deployed **without IPv4-style NAT**, but **it is not true that IPv6 never uses NAT**. NAT66, NPTv6, and NAT64 can exist by design; do not assume presence or absence without inspecting the topology.

### 8.3. IPv6 Return Paths Can Also Be Asymmetric

```text
Client v6 --> FW-A (holds connection state) --> IPv6 server
    ^                                          |
    +----------- FW-B <------------------------+
                    reply
```

If the server sends SYN-ACK through FW-B instead of FW-A and FW-B requires stateful matching, the reply may be dropped. You need to:

- Check the route from the server back to the **actual source IPv6** seen by the server.
- Identify policy/VRF, ECMP, and firewall state ownership.
- Inspect rule/session logs and bidirectional captures.
- Verify whether HA firewalls synchronize state.

Asymmetric paths are not automatically a fault if the architecture is stateless or properly shares state; you must obtain evidence at the drop point.

## 9. ICMPv6, Neighbor Discovery, and PMTUD Are Not "Optional Ping"

### 9.1. Essential ICMPv6 Types for Network Operation

| Function | ICMPv6 type | Why inspect |
|---|---:|---|
| Destination Unreachable | 1 | Reports unreachable destination or contextual rejection |
| **Packet Too Big** | **2** | Essential to adjust Path MTU for IPv6 |
| Time Exceeded | 3 | Traceroute and Hop Limit exceeded errors |
| Parameter Problem | 4 | IPv6 header/field error |
| Echo Request/Reply | 128/129 | Tests ICMP reachability; does not fully represent TCP |
| Router Solicitation/Advertisement | 133/134 | Router discovery and network configuration info |
| Neighbor Solicitation/Advertisement | 135/136 | NDP neighbor resolution, DAD, and reachability |
| Redirect | 137 | May be present depending on policy and network design |

Do not recommend **blocking all ICMPv6** as a "security hardening" measure; doing so can break NDP, RA, PMTUD, and diagnostics. However, this does not mean all ICMPv6 from all sources should be permitted unchecked; apply policies with appropriate types, directions, rate limits, trust boundaries, and rogue-RA protection.

### 9.2. Why Can IPv6 TCP Connect Succeed While TLS/HTTP Hangs?

In IPv6, routers **do not fragment packets in transit**. When a packet exceeds the next hop's MTU, the router sends **ICMPv6 Packet Too Big** so the sender can adjust packet size. If this message is blocked, a PMTUD black hole can occur: small packets pass, while large packets retransmit or the connection hangs.

```text
IPv6 Client                  Low-MTU tunnel / router         TLS Server
    |-- small TCP SYN ----------------------------->|
    |<----------------------------- SYN,ACK --------|
    |-- small TLS ClientHello --------------------->|
    |<------ large TLS handshake data ---X          |
    |        Packet Too Big needs to return         |
    |        if blocked -> retransmissions/timeout  |
```

This is an **illustrative example**, not a rule that large TLS certificates always cause MTU issues: TCP uses segmentation/MSS and endpoints may adjust properly. Attributing an issue to PMTUD requires packet captures on **both sides**, analyzing packet sizes, TCP seq/ACK, and ICMPv6 PTB, while ruling out server slowness or firewall inspection.

IPv6 requires support for a **minimum link MTU of 1280 bytes** in protocol rules; actual path MTU may be larger and tunnel overhead reduces payload capacity. Do not arbitrarily lower MTU in production before measuring.

### 9.3. Traceroute and Ping Do Not Prove HTTPS

```bash
# ICMP Echo may be blocked by policy, so treat it only as a secondary signal.
ping -4 -c 2 203.0.113.80
ping -6 -c 2 2001:db8:20::80

# TCP probe to the exact service, if the traceroute build supports it.
traceroute -4 -n -T -p 443 203.0.113.80
traceroute -6 -n -T -p 443 2001:db8:20::80
```

Do not conclude "IPv6 is down because ping6 failed" if TCP/TLS 443 succeeds. Routers may rate-limit or omit ICMP Time Exceeded even while forwarding traffic; traceroute only reveals **hops that respond to probes**, which may differ from the application's TCP path due to ECMP.

## 10. Creating Fair IPv4/IPv6 Control Tests with curl

### 10.1. Start with the Same URL, Pinning the IP Family

```bash
# Same URL, method, path, timeout; differs only by IP family.
curl -4 --http1.1 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health

curl -6 --http1.1 -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

`--http1.1` helps control the application protocol during standard HTTP/TCP comparison, avoiding unintended ALPN differences between runs. If a product operates exclusively over HTTP/2, test HTTP/2 on both families with a supporting client rather than forcing HTTP/1.1 and skewing results.

When logging, read `Trying ...` and `Connected to ...` to see the address. If an explicit HTTP proxy is used, `curl -4/-6` may affect the **proxy address** chosen, while origin lookup/connection is handled by the proxy. Record the **proxy mode** before treating this as a direct test to the IPv4/IPv6 origin.

### 10.2. Pin Individual IPs While Preserving Hostname/SNI

```bash
# IPv4: host and TLS SNI remain api.example.com, IP is pinned.
curl -4 --http1.1 -v \
  --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/health

# IPv6: use [IPv6] syntax in --resolve.
curl -6 --http1.1 -v \
  --connect-timeout 3 --max-time 15 \
  --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health
```

This is a useful test because the URL still carries the `api.example.com` hostname; the client validates TLS SNI, certificate hostname, and HTTP Host/`:authority` for the service, while the investigator chooses the destination IP. No need to modify `/etc/hosts` or alter production DNS.

**Keep in mind:**

- `--resolve` sets a host:port mapping inside the curl client; it does not guarantee identical backends behind the LB.
- When using an HTTP proxy, requests may still go through the proxy; inspect verbose output and proxy policy. Only bypass the proxy in a lab or when permitted by policy.
- Do not use `-k`/`--insecure` as a "fix" to bypass certificate errors. If used solely to isolate an issue in an approved test, clearly report **TLS verification was disabled**, and do not treat HTTPS as valid.
- Measure IPv4 and IPv6 multiple times, recording timestamp, address, source, and status. One success does not prove all AAAA/backend IPs are healthy.

### 10.3. Test Each IPv6 Endpoint in the Pool

If there are two AAAA records:

```bash
curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health

curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::81]' \
  https://api.example.com/health
```

If `::80` works while `::81` fails, this is an **endpoint/pool-specific** issue rather than "all IPv6 is broken." Inspect the LB listener, route, SG/firewall, backend health, and TLS on `::81`.

### 10.4. Measure Timings and Error Codes Separately

```bash
# Timing checkpoints to distinguish DNS, connect, TLS, and HTTP.
curl -6 -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

curl -4 -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
```

The `time_*` values are **cumulative timestamps** from transfer start, not additive durations. On a fresh unproxied connection, `time_connect - time_namelookup` approximates the connect phase, and `time_appconnect - time_connect` approximates TLS. However, HTTP proxies, connection reuse, multi-IP DNS, and differing TLS backends complicate interpretation.

**HTTP code `000` in many curl examples is not a standard HTTP status code**; it usually indicates no HTTP response was received to report a status. Read stderr and exit code to distinguish `Could not resolve host`, TCP connect error, TLS error, and truncated response transfer. By default curl may exit 0 even on HTTP 404/500; measure both exit code and HTTP code.

## 11. Testing TLS and HTTP for the Same Hostname Across Both IP Families

### 11.1. Why Connecting Directly to a Literal IP Can Cause False Positives

If you test:

```bash
curl -6 https://[2001:db8:20::80]/health
```

The URL uses an **IP literal**, removing the `api.example.com` hostname used for virtual-host routing and certificate DNS-name verification. Many TLS endpoints rely on SNI to pick the site/cert; a client connecting to an IP literal may omit the expected SNI, or the certificate may lack an IP SAN and report a mismatch. That **does not automatically prove** the `api.example.com` service on IPv6 is broken.

Prefer `curl -6 --resolve 'api.example.com:443:[IPv6]' https://api.example.com/...` or `openssl s_client -servername`.

### 11.2. OpenSSL with IPv4 and IPv6, Preserving SNI and Hostname Verification

```bash
# IPv4 to selected IP, SNI and hostname unchanged.
openssl s_client \
  -connect 203.0.113.80:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null

# IPv6 uses [address]:port; support depends on OpenSSL version.
openssl s_client \
  -connect '[2001:db8:20::80]:443' \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null
```

The flags `-verify_hostname`, `-verify_return_error`, and `-brief` depend on the OpenSSL version; check `openssl version`/help when needed. OpenSSL's trust store may differ from the failing Java/browser/OS client; interpret results in context.

**Distinguishing errors:**

- IPv6 `connect: Network is unreachable` or timeout before TCP: no TLS handshake took place.
- IPv6 TCP succeeds but TLS alert or certificate mismatch occurs: investigate certificate/chain/SNI/TLS policy on the IPv6 endpoint.
- IPv6 TLS succeeds, HTTP 404/503: check HTTP Host, ingress route, backend pool, and app; do not call this a TCP error.
- TLS succeeds but gRPC `grpc-status` is non-OK: inspect trailers and RPC semantics, not just HTTP/2 `:status=200`.

### 11.3. ALPN, HTTP/2, and HTTP/3

IPv4 and IPv6 VIPs may negotiate differently: one chooses `h2`, the other `http/1.1`; or a CDN prefers HTTP/3 on certain paths. Record the actual TLS version, ALPN, and HTTP version.

```bash
# Compare HTTP/1.1 vs HTTP/2 when curl is built with support.
curl -4 --http1.1 -v https://api.example.com/health
curl -6 --http1.1 -v https://api.example.com/health

curl -4 --http2 -v https://api.example.com/health
curl -6 --http2 -v https://api.example.com/health
```

If users encounter failures on HTTP/3, traffic is **QUIC/UDP**, not part of a TCP handshake. You must still compare IPv4/IPv6, but use UDP/QUIC observability tools and do not cite an empty TCP 443 capture as proof that requests are absent.

## 12. Capturing IPv4/IPv6 and ICMPv6 at the Right Point

### 12.1. Capture Before Running the Test

Linux example with interface `eth0`, IPv4 endpoint `203.0.113.80`, and IPv6 endpoint `2001:db8:20::80`:

```bash
# IPv4 TCP/443 to specified endpoint.
sudo tcpdump -ni eth0 -s 0 -w api-v4.pcap \
  'ip and host 203.0.113.80 and tcp port 443'

# IPv6 TCP/443 to specified endpoint.
sudo tcpdump -ni eth0 -s 0 -w api-v6.pcap \
  'ip6 and host 2001:db8:20::80 and tcp port 443'

# ICMPv6 including NDP, RA, and Packet Too Big.
sudo tcpdump -ni eth0 -s 0 -w icmpv6-path.pcap \
  'icmp6'
```

Run two concurrent capture sessions if comparing the exact same time window. If a Pod/VM/VPN actually sends over another interface, capturing on `eth0` may miss it. If traffic goes through a proxy, the first TCP destination IP may be the proxy IP. If there is a tunnel, determine whether packets are observed **before or after encapsulation**.

### 12.2. Wireshark and tshark Filters

```text
# Display filters in Wireshark:
ip.addr == 203.0.113.80 && tcp.port == 443
ipv6.addr == 2001:db8:20::80 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmpv6.type == 2
icmpv6.type == 135 || icmpv6.type == 136
tls.handshake.type == 1
```

```bash
# Extract timestamp, IPv4/IPv6 IPs, TCP ports, stream, and flags.
tshark -r api-v6.pcap -Y 'tcp' -T fields \
  -e frame.time_epoch -e ipv6.src -e tcp.srcport \
  -e ipv6.dst -e tcp.dstport -e tcp.stream -e tcp.flags

# Find ICMPv6 Packet Too Big.
tshark -r icmpv6-path.pcap -Y 'icmpv6.type == 2' \
  -T fields -e frame.time_epoch -e ipv6.src -e ipv6.dst \
  -e icmpv6.type
```

Understand that:

- `tcp.stream` is merely an **internal ID of a single PCAP/dissector**; do not assume it matches between v4 and v6 files or two capture points.
- TCP analysis filters rely on heuristics and captured data; capture loss or offload can mislabel retransmissions.
- TLS encrypts HTTP; not seeing HTTP status in an undecrypted TLS PCAP **does not prove the server sent no response**.
- With TLS 1.3, many handshake messages after ServerHello are encrypted; you need client/proxy TLS logs to conclude certificate/alert details.
- With IPv6, some essential ICMPv6 messages come from routers/neighbors with addresses different from the destination; filtering strictly by `host endpoint` will miss them.

### 12.3. Packet Comparison Table by Family

| Checkpoint | IPv4 PCAP | IPv6 PCAP | Inference Direction |
|---|---|---|---|
| Did client send SYN? | Yes/no | Yes/no | If IPv6 did not send, check address/route/NDP/proxy |
| Did SYN-ACK return? | Yes/no | Yes/no | If IPv6 SYN leaves with no reply, check path/firewall/return |
| Any RST/ICMP reject? | Type, source, time | Type, source, time | Identify the actual device sending the reject |
| TCP established? | SYN/SYN-ACK/ACK | SYN/SYN-ACK/ACK | Does not by itself prove TLS OK |
| TLS ClientHello/ServerHello? | Yes/no | Yes/no | Distinguish TLS errors from TCP errors |
| HTTP/gRPC response? | Read client/logs | Read client/logs | May hit a different backend pool/Host/TLS |
| Packet loss/PMTUD? | ICMPv4/retransmit | ICMPv6 PTB/retransmit | Check MTU/tunnel/firewall path |

## 13. Fair Test Matrix: Family, Source, Destination, and Layer

### 13.1. Choosing Minimal Control Tests

A simple matrix:

| Test | Source | Destination | Protocol | Results to Record |
|---|---|---|---|---|
| 1 | Host A | IPv4 VIP `203.0.113.80` | TCP/TLS/HTTP | Source IP, connect, TLS verify, HTTP status/latency |
| 2 | Host A | IPv6 VIP `2001:db8:20::80` | TCP/TLS/HTTP | Source IP, route, SYN/ACK, TLS, HTTP |
| 3 | Host B | IPv4 VIP | Same request | Whether source subnet/VPN/zone differs |
| 4 | Host B | IPv6 VIP | Same request | Whether only host/subnet B fails or all IPv6 |
| 5 | Host A | Second AAAA if any | Same request | Whether one IPv6 endpoint is broken |
| 6 | App Pod | A/AAAA | Same request | Whether Pod namespace/egress differs from host |

**Hold constant:** URL/method/path, hostname/SNI, permitted headers, application version, payload, timeout, and close timestamps. Change **only one hypothesis-discriminating dimension** per run. If intentionally switching HTTP/1.1 vs HTTP/2, mark it as a separate matrix axis, not conflated with IP family.

### 13.2. Hypothetical Result Sample

```text
date/time (ICT)   family  remote_ip             TCP    TLS     HTTP  total
09:00:01          v4      203.0.113.80          OK     OK      200   0.18s
09:00:02          v6      2001:db8:20::80       FAIL   N/A     none  3.00s
09:00:05          v4      203.0.113.81          OK     OK      200   0.17s
09:00:06          v6      2001:db8:20::81       OK     OK      200   0.20s
```

From this matrix, the hypothesis "all IPv6 lacks routes" **weakens**, because `::81` works; inspect the specific config/port/route/policy for `::80`. Testing the hostname only once with a fallback-enabled client would easily miss the `::80` failure.

### 13.3. Measure Multiple Runs, Separate Attempts from Logical Requests

A service mesh/proxy/client can retry across another IP. One logical API call may consist of:

```text
Logical request req-demo-42
  attempt #1 -> IPv6 2001:db8:20::80 -> timeout
  attempt #2 -> IPv4 203.0.113.80    -> HTTP 200
Final user result: HTTP 200
```

If a dashboard logs only the final 200, it hides the broken IPv6 path and latency/retry overhead. Observe **attempt family, IP, failure reason, retry count, and elapsed time**, avoiding conflating a logical request with a single connection.

## 14. Step-by-Step Diagnostic Procedure

### Step 1 — Record Symptom and Scope

Instead of "IPv6 is broken," write: "From Pod orders on node A, `curl -6` to `api.example.com:443` hits TCP timeout after 3s; `curl -4` from the same Pod receives HTTP 200. Errors from 09:00 to 09:15, affecting 8/10 attempts." Record source, timestamp, and results of the same request.

### Step 2 — Check DNS Without Inferring Connectivity from DNS

`dig` A/AAAA, TTL, CNAME, split DNS, and source resolver. Check whether the hostname has multiple IPs and whether endpoints/regions differ. If the client uses a proxy, determine **who resolves the origin** and whom the first TCP connection targets.

### Step 3 — Identify Actual IP, Family, and Source

On the client, use `curl -4/-6 -v` and `--resolve` if an IP needs pinning; record `remote_ip/local_ip`. Check usable IPv6 addresses and source selection in the exact namespace/process. Do not substitute a laptop's source for a Pod's.

### Step 4 — Compare Route, NDP, and Gateway

`ip -4/-6 route get`, `ip -6 neigh`, RA/default router, VPN/VRF. If IPv6 lacks a default route or the next-hop neighbor is `FAILED`, investigate before TCP/TLS. Check the **return route** from the server/LB back to the actual source IPv6, not just the forward path.

### Step 5 — Measure TCP Connect Independently

`nc -4/-6` or capture SYN/SYN-ACK/ACK. If v6 has SYN without SYN-ACK, bisect the path with captures at client, firewall, VIP/server, and reply. If v6 receives a fast RST, inspect the listener, LB policy, and which device emitted the RST.

### Step 6 — Only Compare TLS Once TCP Is Healthy

Keep **SNI and hostname verification** identical; compare certificate chain, TLS version/ALPN, and mTLS policy across IPv4/IPv6 endpoints. Do not use an IP literal and conclude a hostname mismatch.

### Step 7 — Inspect HTTP/gRPC and Backend per VIP

If v6 TLS succeeds but returns HTTP 503 or gRPC UNAVAILABLE, check ingress routes, pool health, upstream TLS/HTTP, and logs sharing the same request ID. Do not blame SYN drops when the client already received a response.

### Step 8 — Look for ICMPv6/MTU Differences When Only Large Packets Fail

If TCP connect and small requests pass while TLS handshakes or large responses hang, capture ICMPv6 Packet Too Big, TCP retransmissions, path MTU, and tunnel overhead at two points. Do not blindly disable ICMPv6 or change network-wide MTU without evidence.

### Step 9 — Keep Falsifiable Hypotheses

For example: "IPv6 security group does not allow ingress TCP/443 to VIP `2001:db8:20::80`." Prediction: client sends IPv6 SYN, firewall logs DROP for that tuple, VIP/server sees no SYN; IPv4 through the same LB works. If the server sees the IPv6 SYN and sends SYN-ACK, the ingress DROP hypothesis no longer holds for that flow; pivot to the return path.

### Step 10 — Verify After Remediation

Re-test both A/AAAA and all relevant IPs from multiple sources; verify TCP/TLS/HTTP/gRPC, latency, error rates by family, fallback, and rollback path. If removing AAAA merely masks the issue, clearly document it as a mitigation with IPv6-only impact, not as having fixed IPv6.

## 15. Six Real-World Scenarios

### Scenario A — AAAA Exists, Client Lacks an IPv6 Default Route

**Symptom:** DNS has A/AAAA. `curl -4` succeeds; `curl -6` reports `Network is unreachable` or fails to establish a connection.

**Evidence to collect:**

```bash
ip -br -6 address
ip -6 route get 2001:db8:20::80
ip -6 route show
ip -6 neigh show
```

If the client only has `fe80::` link-local and no suitable global source/default route, there is no evidence of a server-side firewall block. Check RA, SLAAC/DHCPv6, gateway/VPN, policy routes, and namespace. If a route exists but next-hop NDP is unresolved, capture ICMPv6 NDP on the first link.

**Sample conclusion:** "v6 test has no usable IPv6 route/source on the source host; never reached TCP SYN/TLS stage." Do not alter certificates/VIPs when the client cannot route to them.

### Scenario B — IPv4 Listener Exists, IPv6 VIP Not Listening on Port 443

**Symptom:** `curl -4` returns 200. IPv6 SYN reaches the VIP and receives TCP RST, or the IPv6 connection is rejected by the firewall/LB.

**Check:** `ss -4/-6 -ltnp` on the TLS endpoint if authorized; inspect the IPv6 LB frontend, SG/firewall rules, RST logs, and captures on both client/LB. If IPv6 SYN reaches the endpoint and the endpoint sends RST because there is no listener, the owner must configure the frontend/listener properly. If RST comes from a firewall reject, that is a different root cause.

**Pitfall:** A process binding `0.0.0.0:443` does not automatically listen on `[::]:443`. Conversely, `[::]:443` may accept IPv4-mapped connections depending on `IPV6_V6ONLY`; measure rather than guessing from socket names.

### Scenario C — IPv6 TCP/TLS Succeeds, HTTP 503

**Symptom:** `curl -6` reports Connected, certificate verification OK, then HTTP 503. `curl -4` returns HTTP 200. IPv6 gateway/ingress logs "no healthy upstream."

**Analysis:** Client→gateway IPv6 connectivity **is functioning sufficiently**; the error lies at the HTTP/gateway layer or in the backend pool behind the IPv6 frontend. Check whether the two VIPs share the same routing rules, health checks, backend clusters, upstream ports/mTLS, and deployed versions.

**Conclusion:** Do not alter IPv6 routes/firewalls because of a 503 if packets and TLS client→gateway succeed. Investigate proxy/LB health and upstream-specific errors.

### Scenario D — Dual-Stack Fallback Masks IPv6 Timeout

**Symptom:** Browsers open the page normally, while a legacy app sees connection timeouts. `curl -4` returns 200, `curl -6` times out on connect.

**Analysis:** Browsers can fall back/race to IPv4; legacy clients may fail to fall back within their deadline. Capture/trace to prove the actual family and attempts of each client. Do not assume every client follows IPv6-first ordering or the same Happy Eyeballs mechanism.

**Action:** Fix the broken IPv6 source/path (route/VIP/listener/firewall/NDP) and re-measure latency/fallback; if temporary mitigation is needed first, DNS/selection changes must evaluate impact on IPv6-only clients.

### Scenario E — IPv6 Connect OK, TLS Handshake Hangs Over VPN

**Symptom:** `nc -6` succeeds, TCP SYN/SYN-ACK/ACK are normal; TLS handshake or large downloads time out over VPN. IPv4 to the same service is stable.

**Hypothesis:** An IPv6 hop over the tunnel has unsuitable MTU/MSS or ICMPv6 Packet Too Big handling; packet loss, TLS inspection, or firewall policy are also possible.

**Test:** Capture v6 TCP and ICMPv6 at both ends of the tunnel/LB; check whether large server packets reach the client, ACK/retransmissions, and whether PTB returns to the source. Keep hostname/SNI/TLS version and response size identical across families. Do not assume "broken IPv6 certificate" without verifying the client received the full handshake.

**Sample conclusion:** "IPv6 TCP succeeded, but large data over the tunnel is unacknowledged; PMTUD cause is under verification." Do not lower MTU arbitrarily or open all ICMPv6 in production.

### Scenario F — One AAAA Endpoint Points to the Wrong Backend Pool

**Symptom:** A records all return 200. Two AAAA records are `2001:db8:20::80` and `2001:db8:20::81`; `::80` returns HTTP 200, `::81` returns HTTP 404 or 502.

**Check:**

```bash
curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health

curl -6 -v --resolve 'api.example.com:443:[2001:db8:20::81]' \
  https://api.example.com/health
```

Compare TLS SNI/ALPN, ingress Host/path routes, backend pools, release/version, and request IDs. If `::81` routes to a different ingress lacking the `/health` route, the fault is service configuration on that endpoint, **not unroutable IPv6 overall**.

**Action:** The system owner synchronizes VIP/listener/routing/backend configuration and validates each AAAA per region/resolver while keeping TLS verification enabled.

## 16. Windows, Containers, and Easily Misinterpreted Measurement Sources

### 16.1. Windows PowerShell

```powershell
# Check DNS by family.
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA

# IPv6 addresses/gateway and routes.
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6

# Check TCP connectivity to each IP (not TLS).
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
Test-NetConnection -ComputerName "2001:db8:20::80" -Port 443
```

`Test-NetConnection` is a TCP/connectivity check and **does not prove TLS certificate validity**. Options/states vary by Windows/PowerShell version. To compare TLS/HTTP, use `curl.exe -4/-6` (if `curl.exe` is available and supports it), avoiding confusing the legacy Windows PowerShell `curl` alias with the actual curl binary.

### 16.2. Containers and Kubernetes

A dual-stack node does not guarantee every Pod is dual-stack. Check:

- Does the Pod have one or two IP families per CNI/cluster policy?
- What do DNS `ndots`, search domains, and cluster DNS return for A/AAAA inside the Pod?
- Source IP/route inside the Pod's network namespace.
- Egress gateway, NAT64/DNS64, node SNAT, IPv6 NetworkPolicy, or eBPF datapath.
- Service `ipFamilies`/`ipFamilyPolicy` and ingress/LB frontends per owner-verified configuration.
- Node-specific issues: Pods on node A fail, node B works; compare RA/NDP/route/egress/firewall state on each node.

`ip -6 route get` on the **node** may not represent the **Pod's** network namespace, especially when traffic traverses sidecars, overlays, or egress gateways. Run tests from inside the same container/namespace when authorized.

### 16.3. Corporate Proxies and IPv6

If an application uses an explicit HTTP proxy, the client may connect over IPv4 to the proxy while the proxy connects over IPv6 to the origin, or vice versa. An origin IPv6 failure may **appear only in proxy logs**, while client captures show no IPv6 packets toward the origin.

```text
Client (IPv4) -> Proxy (TCP A, IPv4)
                       |
                       | Proxy DNS A/AAAA + address selection
                       v
                 Origin (TCP B, possibly IPv6)
```

Diagram TCP A and TCP B separately, along with the DNS resolution owner, SNI, and TLS termination. Do not interpret `curl -6` from the client as having forced IPv6 on **proxy→origin** if the proxy resolves the origin independently.

## 17. Measurement, Statistical Pitfalls, and Reporting

### 17.1. Measure Error Rates by Family and by Endpoint

A dashboard showing only "HTTP 200 rate 99.9%" can hide:

- IPv6 timeouts that successfully fall back to IPv4.
- IPv6 TCP/TLS OK but HTTP 503 on one VIP.
- Only one IPv6 backend pool failing.
- Browsers switching to HTTP/3/QUIC over one family while HTTP/2 TCP apps use another.
- DNS64/NAT64 providing an IPv6 path to an IPv4 backend.

At minimum, collect:

| Group | Useful Fields |
|---|---|
| DNS | Hostname, A/AAAA answers, resolver, TTL/cache where available |
| Network | IP family, local/remote IP, interface/namespace, source route |
| Transport | TCP/QUIC connect success, reset/timeout, SYN retries, connection reused |
| TLS | Handshake complete, SNI, certificate verify, ALPN, TLS version |
| HTTP/gRPC | HTTP status, final gRPC status, stream completion |
| Backend | LB VIP/cluster/selected upstream, request/trace ID |
| Timings | DNS/connect/TLS/TTFB/total, deadline, and retries |
| Outcome | Business success, error code, attempt count |

Keep **attempt IDs separate** from logical request IDs. If a browser fails an IPv6 attempt and succeeds on IPv4, log both attempts to maintain trustworthy IPv6 health metrics.

### 17.2. Control Comparison Report Template

All data below is a training example:

```text
Incident ID         : IPV6-DEMO-001
Time                : 2026-12-08 09:10–09:25 ICT (UTC+07:00)
Test source         : Pod orders 2001:db8:10::15 / 10.10.1.15
Hostname/method     : api.example.com, GET /health, HTTPS HTTP/1.1
DNS A               : 203.0.113.80
DNS AAAA            : 2001:db8:20::80, 2001:db8:20::81
Resolver/DNS source : Same Pod namespace; TTL and timestamp recorded
IPv4 test           : 203.0.113.80:443 TCP OK, TLS verify OK, HTTP 200
IPv6 test ::80      : TCP timeout; no HTTP status
IPv6 test ::81      : TCP OK, TLS verify OK, HTTP 200
Fallback behavior   : Browser fell back to IPv4; CLI client -6 did not fall back
Source route v6     : via fe80::1 dev eth0 (kernel lookup)
Client packet ::80  : IPv6 SYN retransmissions, no SYN-ACK at client
Server capture ::80 : Not yet collected — unknown whether SYN reached server
IPv6 firewall log   : Not yet obtained — cannot determine where drop occurred
Hypothesis          : Path/listener/return-path issue to IPv6 VIP ::80
Not concluded       : Cannot claim firewall drop or certificate error
Next test           : Capture ::80 frontend, return route to source, SG/firewall logs
Post-remediation    : Test every A/AAAA, both source networks,
                      TCP/TLS/HTTP, fallback latency, error rate, and retries
```

### 17.3. Handover Checklist

- [ ] Recorded timestamp, timezone, and source host/namespace.
- [ ] Collected A and AAAA **at the time of failure**; distinguished DNS64/split DNS if present.
- [ ] Tested explicit IPv4/IPv6 and **pinned IPs** when multiple records exist.
- [ ] Recorded source/destination IPs, route/gateway, and IPv6 NDP/RA if relevant.
- [ ] Verified TCP handshake separately for each family.
- [ ] Compared TLS SNI, certificate verify, ALPN, and HTTP/gRPC status.
- [ ] Distinguished LB/proxy frontend from upstream backend.
- [ ] Checked for ICMPv6 PTB/NDP when MTU or neighbor issues are suspected.
- [ ] Correlated logs/captures from at least two points before attributing path drops.
- [ ] Made no DNS, firewall, or IPv6-disabling changes before identifying the root cause.
- [ ] Re-measured both families after remediation and checked impact on IPv6-only clients.

## 18. Common Mistakes

- **"Having AAAA means IPv6 already works."** A DNS record does not verify routing, listeners, or firewalls.
- **"The website opens, so IPv6 is healthy."** Happy Eyeballs may have fallen back to IPv4.
- **"IPv6 is always tried before IPv4."** Depends on resolver/address selection/client implementation.
- **"An IPv4 firewall rule automatically opens IPv6."** Read the rule and its effective policy family.
- **"Having `fe80::` means the host has IPv6 Internet access."** Link-local works only on the local link.
- **"DHCPv6 gave an IP, so a default gateway must exist."** Check RA/default route or static configuration.
- **"`ip -6 route get` shows a next hop, so SYN will reach the server."** Neighbor discovery, firewalls, and forward/return paths can still fail.
- **"Cannot ping6 means TCP/443 is blocked."** ICMP Echo and TCP are different tests; verify TCP results.
- **"Block all ICMPv6 to improve security."** Can break NDP/RA/PMTUD, especially Packet Too Big.
- **"IPv6 TCP connect OK means HTTPS OK."** TLS SNI/certificate/ALPN and HTTP backend remain.
- **"`curl https://[IPv6]/` reports a cert error, so the API hostname cert is wrong."** An IP literal may omit hostname SNI and lack an IP SAN.
- **"One successful `curl -6` means every AAAA is healthy."** Multiple VIPs may point to different pools.
- **"Change DNS and firewall together to move faster."** Destroys the ability to tell which variable made the difference.
- **"Removing AAAA fixes IPv6."** It may only mask the fault, breaking IPv6-only clients.
- **"HTTP 503 over IPv6 means IPv6 routing is broken."** May be backend health or L7 routing.
- **"IPv6 has no NAT, so there are no return-path issues."** Stateful firewalls, asymmetric routing, translation, and proxies can still exist.
- **"IPv6 proxy frontend means IPv6 backend."** A proxy can connect to an IPv4 upstream.
- **"IPv6 TCP/443 capture shows no traffic, so the app is not running."** HTTP/3 may use QUIC/UDP 443, or the app may go through a proxy.
- **"A gRPC UNAVAILABLE error equals an IPv6 TCP timeout."** Inspect HTTP/2/QUIC transport and gRPC status.
- **"IPv4 and IPv6 for the same hostname hit the same instance."** LBs/CDNs/ingresses/backend pools may differ.
- **"Traceroute `*` means the router does not forward."** ICMP Time Exceeded may be filtered or rate-limited.
- **"A single-point capture proves a firewall drop."** Compare ingress/egress, routes, NAT, and replies.
- **"Measure only HTTP status without recording family/IP."** Leaves unknown whether the client used IPv4, IPv6, or fallback.

## 19. Self-Check Exercises

### Exercise 1 — A and AAAA Present, One Client Fails

DNS returns A `203.0.113.80` and AAAA `2001:db8:20::80`. `curl -4` returns HTTP 200; `curl -6` reports `Network is unreachable`. What should be investigated first?

**Answer:** On the client, inspect source/global IPv6 addresses, default route, interface, VRF/VPN, RA, and namespace. A no-route error happens before TCP/TLS; there is no basis yet to blame the destination firewall or certificate.

### Exercise 2 — Browser Succeeds While Script Times Out

A browser calls the API successfully, whereas an IPv6-first script waits 5 seconds and fails. `curl -4` succeeds; `curl -6` times out. Is there a contradiction?

**Answer:** No. The browser may use Happy Eyeballs and switch to IPv4, while the script does not fall back before its deadline. Record the actual family per client and evaluate the IPv6 path and retry/fallback behavior; do not treat browser success as proof of healthy IPv6.

### Exercise 3 — IPv6 Listener

A server has a `0.0.0.0:443` listener, while `ss -6 -ltnp 'sport = :443'` shows no matching listener. Can the IPv4 listener be used to assert IPv6 reception?

**Answer:** No. A standalone IPv4 bind does not listen on IPv6 by default. Check IPv6 listeners/VIPs, `IPV6_V6ONLY`, proxy/LB frontends, and run a real IPv6 TCP test. An IPv6 wildcard socket may accept IPv4-mapped connections depending on the OS, but do not infer bidirectionally from socket names.

### Exercise 4 — IPv6 HTTP 503

`curl -6` connects via TCP, passes TLS certificate verification, and receives HTTP 503. `curl -4` returns 200. Should this be treated as a missing IPv6 route?

**Answer:** No. The IPv6 frontend works well enough to return HTTP 503. Prioritize gateway/ingress backend health, upstream routes, deployments, and error logs with the request ID. The fault is likely at L7/upstream of the IPv6 VIP.

### Exercise 5 — Essential ICMPv6

A firewall permits TCP/443 but blocks all ICMPv6; TCP connect works, yet large TLS responses over a tunnel hang. What hypothesis is reasonable?

**Answer:** Path MTU Discovery may be impaired because ICMPv6 Packet Too Big is blocked. Capture TCP retransmissions, packet sizes, ICMPv6 type 2, and path MTU on both sides before concluding. Also verify NDP/RA for neighbors/routers.

### Exercise 6 — Same Hostname, Different Backends

The A VIP returns 200; the AAAA VIP returns 404. TCP/TLS both succeed. What must you check?

**Answer:** HTTP Host/`:authority`, ingress virtual-host/path routing, proxy frontend, backend pool, deployed version, health checks, and logs. Do not blame DNS or IPv6 TCP once a complete HTTP response has arrived.

### Exercise 7 — Pin IPv6 While Preserving TLS Hostname

You need to test IPv6 `2001:db8:20::80` for hostname `api.example.com` without turning SNI/Host into a literal address. Write the command.

**Answer:**

```bash
curl -6 -v \
  --resolve 'api.example.com:443:[2001:db8:20::80]' \
  https://api.example.com/health
```

Watch the proxy environment if applicable, and keep TLS verification enabled. This is preferable to a literal-IP URL when testing hostname-based HTTPS.

### Exercise 8 — One AAAA Fails, Another AAAA Works

`::80` hits TCP timeout; `::81` returns HTTP 200. Can you claim the entire IPv6 subnet lacks a route?

**Answer:** Not yet. A per-VIP difference points to a listener, firewall, route, LB, or backend specific to `::80`. Compare routes and captures per IP, preferably from the same source and timestamp; avoid claiming all IPv6 is broken.

### Exercise 9 — Router Advertisement Does Not Reach the Client

A client has a link-local IPv6 address but no default IPv6 route. Packet capture shows no RAs during the capture window. DHCPv6 assigns an IPv6 address. Is that enough to reach the IPv6 Internet?

**Answer:** Not yet. Default routers normally come from RAs or static configuration; a DHCPv6 address does not automatically provide a DHCPv4-style default gateway. Check RA/route policy, gateway, SLAAC/DHCPv6, and default-route design, without opening all RAs from untrusted sources.

### Exercise 10 — Proxy Performs Origin DNS

A client uses IPv4 proxy `10.20.0.10:3128`; the proxy selects the origin's AAAA record and opens IPv6 TCP. The client runs `curl -6` from a laptop and fails due to having no IPv6 route to the proxy. Has the proxy→origin IPv6 path been tested?

**Answer:** No. The client is only testing connectivity to its own proxy. Testing proxy→origin IPv6 requires logs/captures and tools from the proxy/upstream datapath, or tests executed by the proxy owner correlated by request ID. Do not conflate frontend and upstream.

### Exercise 11 — No IPv6 SYN-ACK Seen at Client

A client capture shows IPv6 SYN retransmissions to the VIP; the server capture sees the SYN and sent SYN-ACK. IPv4 works. Where should you check next?

**Answer:** IPv6 return path: the source IPv6 seen by the server, route from server/LB back to source, stateful firewall/SG/ACL, asymmetric routing, policy/VRF/ECMP, and captures on both sides of the firewall. Do not go back to suspecting DNS when the client already sent SYN to the right IP.

### Exercise 12 — HTTP/3 Causes a TCP Test Mismatch

A browser reports HTTP/3 errors over IPv6, while `curl -6 --http1.1` succeeds. Can you conclude the browser is broken?

**Answer:** No. The two tests use different transports/protocols: HTTP/3 over QUIC/UDP vs HTTP/1.1 over TCP/TLS. Compare matching IP family, QUIC/UDP/443, TLS-in-QUIC, firewall policy, and fallback; use an HTTP/3-capable tool in an approved environment if needed.

---

**Key takeaway:** When comparing **IPv4 and IPv6 to the same service**, do not compare only "reachable or not." Compare sequentially **A/AAAA and selected IP → source and default route/neighbor → TCP or QUIC connectivity → TLS SNI/certificate/ALPN → HTTP/gRPC response → proxy/backend and business outcome**, while observing **fallback, source IP, return path, and ICMPv6**. Only change DNS, firewalls, routes, listeners, or application configuration after obtaining evidence pinpointing the exact layer and address branch.
