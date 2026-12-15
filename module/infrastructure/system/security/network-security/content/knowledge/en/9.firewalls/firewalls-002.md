# Stateful firewall: controlling connections based on session state

A **stateful firewall** is a firewall that tracks the context of connection flows passing through it to decide whether subsequent packets belong to a valid exchange. Instead of matching each packet independently only against IP addresses, protocols, and ports, the device maintains a **connection state table (state table / connection tracking table)**. As a result, it can permit return traffic for an accepted connection without opening an unconditional allow rule for all return ports.

In the **SECURITY_NETWORK_SECURITY** module, stateful firewalls are a vital defensive layer when building network segmentation, managing VPN connections, protecting DNS, controlling Wi-Fi and cloud networks, and providing logs for traffic analysis and IDS/IPS support. However, a stateful firewall does not by itself verify user identity, application safety, or the benign nature of encrypted content. This lesson focuses on how it operates, the policies you can design, and the assumptions that must be verified.

## 1. Learning objectives

After this lesson, you will be able to:

1. Compare **stateless packet filtering**, **stateful inspection**, and extended application analysis capabilities.
2. Explain how a firewall creates, looks up, updates, and removes entries in the **connection tracking table**.
3. Interpret bidirectional **TCP** traffic, handshake-less UDP tracking mechanisms, and related ICMP messages.
4. Design rules that **permit new connections from authorized sources and allow only corresponding responses back**.
5. Identify the impact of **NAT, IP fragmentation, IPv6, asymmetric routing, HA, and timeouts**.
6. Use logs and authorized tests to distinguish between routing errors, policy errors, and session-state errors.

## 2. How do stateless and stateful decisions differ?

A **stateless firewall** typically applies rules to individual packets based on fields such as source/destination addresses, protocol, source/destination ports, direction, and interface. It does not rely on a state record from an earlier exchange to determine whether a new packet is a valid response.

A **stateful firewall** also requires policies to permit or deny **initiating** flows, but once a flow is accepted, it can identify packets **belonging to the same exchange** via connection tracking and apply return-traffic policy.

| Criterion | Stateless packet filter | Stateful firewall |
|---|---|---|
| Data used for decisions | Current packet fields and ACL rules | Packet fields, rules, and recorded flow state |
| TCP return traffic | Usually requires separate return-direction rules or matching rules in each direction | Can automatically permit packets belonging to an authorized session |
| UDP | Matches each datagram independently | Can track a UDP exchange using addresses/ports and timeouts |
| Session state table | No state tracking table required | Requires state storage resources and expiration mechanisms |
| Typical errors/risks | Overly broad ACLs for ephemeral source ports; difficult to bind responses to requests | State table exhaustion, HA desynchronization, timeouts, asymmetric routing |
| Application content visibility | Not inherently available | Also **does not inherently** decrypt or understand the application layer |

**Example:** An employee host at **10.10.10.25** opens an HTTPS connection to **10.20.20.10:443**. The employee host uses an ephemeral source port, such as **51524**. If policy permits new TCP connections from the employee network to the application's TCP/443, a stateful firewall can allow responses from **10.20.20.10:443** back to **10.10.10.25:51524** because they belong to a permitted connection. There is no need to create a rule allowing any host in the server zone to initiate traffic to all high ports on the employee network.

**Important distinction:** "Permitting responses" does not mean the firewall allows **the server to initiate arbitrary new sessions back to the client by default**. That is a new connection direction and must go through its own policy.

## 3. What does the connection tracking table store?

Depending on the operating system and vendor, a state entry may store:

- Transport-layer protocol, such as TCP or UDP, along with source/destination IP addresses and source/destination ports.
- Information about both directions of the flow to identify request and response packets.
- Interface, zone, routing context, applied rule/policy, or session-bound attributes.
- TCP progression or abstract connection-tracking state, timeout, and last-activity timestamp.
- NAT information if the device performs address/port translation, including pre- and post-translation mappings.
- Packet/byte counters, logging flags, or other metadata if supported by the platform.

For TCP and UDP, a flow is typically initially identified by information equivalent to a **5-tuple**:

~~~text
(
  Source IP,
  Source port,
  Destination IP,
  Destination port,
  Transport protocol
)
~~~

**Example TCP entry (illustrative, not a standard vendor log format):**

~~~text
Original:
  10.10.10.25:51524  ->  10.20.20.10:443 / TCP
Reply:
  10.20.20.10:443     ->  10.10.10.25:51524 / TCP
Policy:
  employee-to-app-https = ALLOW
Tracking:
  Flow has received a reply; timer continues updating with activity
~~~

Protocols without TCP/UDP ports, such as ICMP, use additional protocol-appropriate fields (for example, message type and identifier where applicable). Therefore, **do not claim that every firewall state entry shares an identical TCP/UDP 5-tuple**. Two flows with identical fields within their respective contexts but in different VRFs, network namespaces, or zones may also be handled independently depending on the platform.

**The state table is not a permanent historical log.** When a session closes, is reset, remains idle past its timeout, expires, or is cleared by an administrator, the entry may disappear. Logs and the connection tracking table serve different purposes: the table tracks active state, whereas logs are recorded according to policy and retention settings.

## 4. How does a firewall track the TCP connection lifecycle?

TCP uses a three-way handshake **SYN → SYN-ACK → ACK**, followed by data exchange, and then closes via FIN or RST depending on the situation. A stateful firewall can use these TCP signals to validate packet legitimacy against observed state.

~~~text
Client host                          Firewall                         HTTPS Server
10.10.10.25                          stateful                        10.20.20.10:443
     |                                  |                                   |
     |  SYN (51524 -> 443)              |                                   |
     |--------------------------------->|  Check NEW rule                   |
     |                                  |  ALLOW, create state              |
     |                                  |---------------------------------->|
     |                                  |          SYN-ACK (443 -> 51524)   |
     |                                  |<----------------------------------|
     |<---------------------------------|  Match session reply              |
     |  ACK                             |                                   |
     |--------------------------------->|---------------------------------->|
     |        HTTPS exchange            |         Same-session packets      |
     |<================================>|<=================================>|
     |                                  |                                   |
     | FIN/RST, idle timeout, or administrative eviction -> remove state    |
~~~

A generalized workflow:

1. **Initiating packet arrives at the firewall:** identify source/destination, zone, protocol, port, and applicable policy.
2. **If permitted:** create or update an entry to recognize packets belonging to the same exchange; in some implementations, establish NAT mappings as well.
3. **Return-direction packet:** match flow keys/mappings and protocol progression, then apply return-traffic rules.
4. **Subsequent packets:** update state information, counters, and timers as configured.
5. **Termination:** after session closure, timeout, or administrative action, the state entry is released.

Not all firewalls enforce TCP checks with the same strictness. Some track handshake sequencing, TCP flags, and sequence windows; others offer looser modes to handle flows whose start occurred before the firewall saw packets. These differences affect both security and compatibility.

### Connection tracking "ESTABLISHED" differs from endpoint TCP state

In systems such as Linux conntrack, the flow-tracking **ESTABLISHED** state means **matching return traffic has been observed**, which is not always identical to the operating system's TCP socket state **ESTABLISHED**. It can also apply to tracked UDP or ICMP exchanges. When reading rules and logs, distinguish which type of state the tool is reporting.

For instance, a new TCP SYN is typically classified as **NEW**. Once the firewall observes a matching SYN-ACK reply, the tracking system may treat the flow as having received a reply even if the client has not yet completed every step of the TCP handshake. Therefore, do not infer exact socket states on either endpoint solely from a conntrack label.

## 5. Handshake-less UDP: how does a stateful firewall track it?

**UDP** has no SYN, FIN, or connection state like TCP. Even so, a firewall can create a **temporary UDP exchange record** when it permits an initiating packet. Replies are matched by address/port and valid timing.

~~~text
Client 10.10.10.25:53000                    DNS resolver 10.20.30.53:53
        |                                              |
        |  UDP query -> 53                             |
        |------ Firewall allows, creates UDP state --->|
        |                                              |
        |  UDP response:53 -> 53000                    |
        |<----- Matches active UDP state --------------|
        |                                              |
        |             Idle timeout -> delete state     |
~~~

This mechanism has limitations:

- The firewall cannot rely on a TCP handshake to confirm that a UDP peer has established a session.
- UDP **timeouts** are typically shorter than established TCP connections, though exact values depend on the platform and configuration.
- **DNS, VoIP, video, gaming, and QUIC** exhibit different UDP behaviors; a single timeout cannot be optimal for every application.
- Simply having a UDP state entry does not prove response content is business-valid or that the server is authenticated. For DNS, appropriate resolver/DNSSEC protections are still needed; for QUIC, protocol-level TLS authentication is needed.

**ICMP** can also be tracked by request/reply pairs, such as Echo Request/Echo Reply. Certain ICMP/ICMPv6 error messages are associated with another session, such as Destination Unreachable or **Packet Too Big** for Path MTU Discovery. Blocking all ICMP/ICMPv6 under the assumption that it is "not an established session" can break connectivity, especially in IPv6.

## 6. NEW, ESTABLISHED, RELATED, and INVALID states

Many guides on Linux connection tracking and conntrack-based firewalls use four common states:

| State | How to interpret in policy | Examples |
|---|---|---|
| **NEW** | Packet belongs to a new exchange or has not yet seen a matching reply per the tracker | TCP SYN from client to server; first UDP request |
| **ESTABLISHED** | Traffic belongs to an exchange that already has a matching reply in the tracking table | TCP/UDP reply packets of an accepted connection |
| **RELATED** | Traffic not part of the original exchange itself but identified by the tracker as associated | Certain ICMP/ICMPv6 error messages for a tracked session |
| **INVALID** | Packet cannot be validly mapped to a session under the active tracking mechanism | Malformed packets, missing context, or mismatch with observed state |

This is **terminology specific to a common tracking system**, not a uniform labeling scheme across all firewall products. In addition, an INVALID classification can result from **asymmetric routing, lost state, or timeouts**, rather than necessarily indicating an attack. Context must be examined during investigation.

A policy is commonly structured as:

~~~text
1. Drop INVALID packets according to appropriate policy and context.
2. Accept valid ESTABLISHED, RELATED packets.
3. For NEW flows: apply an allowlist by source, destination, service, and zone.
4. If no allow rule matches: deny/drop per default policy.
5. Log and monitor decisions needing investigation.
~~~

**Rule order and placement are critical.** A rule permitting all new connections before restrictive rules undermines segmentation. Conversely, an overly broad deny rule placed too early can block necessary traffic, depending on platform semantics.

## 7. Example stateful policy for three network zones

Suppose there are three security zones:

- **Employee:** subnet **10.10.10.0/24**, user workstations.
- **Application:** subnet **10.20.20.0/24**, internal API with host **10.20.20.10**.
- **Database:** subnet **10.30.30.0/24**, database **10.30.30.10**.

The application is designed to accept HTTPS from users and connect to the database on TCP/5432. Employee workstations must **not** open direct connections to the database.

~~~text
                    [Employee 10.10.10.0/24]
                                |
                     NEW TCP/443: Allow
                                |
                          [Stateful FW]
                         /             \
                        /               \
       [Application 10.20.20.10]    [Database 10.30.30.10]
                        |               ^
                        +-- TCP/5432 ---+
                          NEW: Allow from
                          application source

       Employee -> Database TCP/5432: DENY
       Return packets of valid flows: state table lookup
~~~

### Matrix of permitted session initiations

| Initiating source | Destination | Service | Decision for NEW | Return traffic |
|---|---|---|---|---|
| Employee | API **10.20.20.10** | TCP/443 | Allow | Accepted by state if valid |
| Application **10.20.20.10** | DB **10.30.30.10** | TCP/5432 | Allow | Accepted by state if valid |
| Employee | DB **10.30.30.10** | TCP/5432 | Deny | No permitted session created |
| Database | Employee | New TCP/51524 initiation | Deny | Not auto-permitted just because it matches a client ephemeral port |
| Other zones | API/DB | Any undeclared service | Default deny | No session created |

The example **TCP/51524** is an illustrative ephemeral port, not a fixed employee port. Once a flow is accepted, the device can manage replies by state instead of writing ACLs for every ephemeral source port.

### Policy pseudocode

~~~text
IF packet matches invalid tracking state:
    DROP (after accounting for platform-specific exceptions)
ELSE IF packet matches established or related state:
    ACCEPT
ELSE IF packet starts a new flow AND
        source_zone == employee AND
        destination_ip == 10.20.20.10 AND
        protocol == TCP AND destination_port == 443:
    ACCEPT and TRACK
ELSE IF packet starts a new flow AND
        source_ip == 10.20.20.10 AND
        destination_ip == 10.30.30.10 AND
        protocol == TCP AND destination_port == 5432:
    ACCEPT and TRACK
ELSE:
    DROP or REJECT according to policy
~~~

This pseudocode illustrates only **decision logic** and omits interfaces, zones, IPv6, NAT, IPsec, administration, DNS, NTP, health checks, or real-world exceptions. Do not use it directly to replace a running ruleset.

## 8. Hands-on policy reading with Linux nftables

Linux provides **netfilter/conntrack**, typically managed with **nftables**. The snippet below illustrates the syntax of a simple ruleset for learning how to combine state with addresses and ports. This is an **illustrative example**, not a complete configuration for a production gateway.

~~~nft
table inet learning_filter {
    chain forward {
        type filter hook forward priority filter; policy drop;

        ct state invalid drop
        ct state established,related accept

        ip saddr 10.10.10.0/24 ip daddr 10.20.20.10 \
            tcp dport 443 ct state new accept

        ip saddr 10.20.20.10 ip daddr 10.30.30.10 \
            tcp dport 5432 ct state new accept
    }
}
~~~

Meaning:

- **table inet:** in nftables, the `inet` table family can serve both IPv4 and IPv6 rules; the **`ip saddr`/`ip daddr`** conditions in the example match **IPv4 only** and do not create IPv6 equivalents.
- **hook forward:** processes packets forwarded between interfaces through a Linux host acting as a router/firewall; **it does not automatically apply to traffic destined for processes on the firewall host itself** (`input`) or traffic generated by the firewall host (`output`).
- **policy drop:** forwarded packets not permitted by a rule are blocked.
- **ct state established,related accept:** permits packets matching recorded tracked states; the full system policy must be reviewed to understand which sources can create sessions.
- **ct state new** combined with source/destination/port: restricts initiating new sessions.

In a real environment, you must also evaluate **base chain ordering**, NAT, anti-spoofing, actual addresses/interfaces, logging, ICMP/ICMPv6, supporting services, and corresponding IPv6 policies. With the snippet above alone, required DNS or software updates may be blocked; therefore, do not copy and apply it directly to a production gateway.

**Read-only observation commands on an authorized Linux system:**

~~~bash
sudo nft list ruleset
sudo conntrack -L
ss -nt
~~~

Depending on the system, the **conntrack** utility must be installed and appropriate privileges are required to view the table; on machines not using nftables/netfilter or inside containers with separate namespaces, output may be incomplete or fail to reflect the real perimeter firewall. Never run commands that alter the state table on a live system without assessing the impact.

## 9. How do stateful firewalls and NAT relate?

**Network Address Translation (NAT)** modifies IP addresses or ports according to rules. In many systems, NAT and connection tracking coordinate to recognize replies and apply reverse translation.

For example, an employee host uses private address **10.10.10.25:51524** to access Internet service **198.51.100.20:443** through a NAT device with an illustrative public IP **203.0.113.5**:

~~~text
Before NAT:
  10.10.10.25:51524  ->  198.51.100.20:443  TCP

After SNAT/PAT:
  203.0.113.5:62001 ->  198.51.100.20:443  TCP

Return response:
  198.51.100.20:443 -> 203.0.113.5:62001

NAT state matches -> translates back to 10.10.10.25:51524
Firewall state -> verifies reply belongs to an allowed session
~~~

The **198.51.100.0/24** and **203.0.113.0/24** ranges here are reserved for documentation, **not public Internet addresses for live connection exercises**. The NAT port value is an example; real devices may preserve or remap ports based on configuration and port collisions.

**NAT and stateful firewalling are two distinct functions.** A NAT device can use tracking without enforcing sufficiently restrictive access policies; likewise, a stateful firewall can operate **without NAT**, such as between VLANs or with IPv6. **NAT is not an encryption, authentication, or application authorization mechanism.** Firewall policy must be verified independently of whether addresses are translated.

When analyzing logs on a NAT-enabled device, determine whether logs record **pre- or post-translation** addresses and whether session IDs or mappings are available for correlation. Confusing addresses in logs can lead to misidentifying connection sources or rule enforcement points.

## 10. Asymmetric routing and high availability

A stateful firewall must see **enough of a session's packets** to maintain accurate state. When outbound and return packets traverse different devices, a firewall seeing only the response may have no record of the initial request.

~~~text
                         [Client]
                         /      \
                        v        ^
                       FW-A     FW-B
                         \      /
                          v    ^
                         [Server]

    FW-A sees the forward path; FW-B sees the return path.
    Without proper state sharing and matching policy,
    FW-B may classify the return packet as not belonging to a known session.
~~~

**Asymmetric routing** can result from multi-path routing, load balancing, policy-based routing, backup links, SD-WAN, or certain cloud/VPN topologies. Distinguish among:

- **Single firewall observing both directions:** state tracking is generally simpler.
- **HA cluster with state synchronization:** devices can share session information depending on product and configuration; synchronization is not guaranteed for every state or protocol in all scenarios.
- **Two independent firewalls without state sharing:** return-direction packets may be treated as NEW/INVALID or denied by policy.

During failover, existing connections **may** be disrupted if state has not yet synchronized, NAT mappings change, or paths shift. Do not assume "having HA" equals "all sessions remain uninterrupted" without testing failure scenarios.

### When state expires before the application

Applications may keep TCP/UDP connections open for long periods while sending little data. If the firewall's idle timeout is shorter than the quiet interval, the state entry is deleted; the next packet may fail to match policy for a new session, causing a dropped connection.

When investigating, compare **application timeouts, TCP keepalive/heartbeats, conntrack timeouts, NAT timeouts, and actual inter-packet intervals**. Setting timeouts too high can also keep unnecessary entries in the state table, increasing resource pressure; select values based on application type and device capacity.

## 11. Finite state tables: performance and risks

Because firewalls must remember sessions, **CPU, memory, and conntrack entry limits** constrain traffic handling capacity. Notable risks include:

| Risk | Symptom | Mitigation approach |
|---|---|---|
| **State table exhaustion** | Cannot add new sessions; connections fail despite allow rules | Monitor active session count and limits, analyze spikes, adjust capacity/policy |
| **SYN flood / many half-open TCP sessions** | Numerous initiated sessions not completing as expected | Appropriate rate limiting, SYN proxy/flood protection if supported, architectural DDoS defense |
| **UDP flow churn** | Bursts of short UDP exchanges continuously creating/deleting state | Monitor traffic types, timeouts, source limits, and processing capacity |
| **Misaligned timeouts** | Idle applications disconnect or NAT mappings vanish; or stale state lingers too long | Tune per application, verify heartbeats/keepalives, and check HA settings |
| **Overly broad stateful rules** | Unnecessary sessions get initiated and then receive permitted replies | Narrow source/destination/service on **NEW**, rather than looking only at ESTABLISHED rules |
| **Insufficient traffic visibility** | Replies blocked due to route asymmetry or flows taking alternate paths | Verify bidirectional routing, state sync, or enforcement architecture |
| **IP fragmentation/extension headers** | Difficulty classifying L4 or losing context prior to reassembly | Verify fragment handling, IPv6 extension header support, PMTUD, and policy |
| **Missing or throttled logs** | Hard to determine which rule allowed/blocked traffic; excessive logging degrades performance | Selective logging, session logging, health and capacity monitoring |

**Never treat permitting ESTABLISHED state as absolute proof of safety.** If a compromised host initiates a connection to a destination permitted by policy, the firewall may continue passing reply packets. Detecting malicious activity inside permitted flows requires additional layers such as IDS/IPS, EDR, DNS controls, proxies, identity-verifying TLS, and application logs.

## 12. Role in defense-in-depth design

| Component | Coordinating role with stateful firewall | Firewall limitation |
|---|---|---|
| **VLAN/VRF/zone segmentation** | Defines which assets can initiate sessions across domains | If traffic bypasses the firewall placement point, rules cannot control that flow |
| **Network Access Control / 802.1X** | Authenticates and assigns devices/users to initial roles/VLANs | IP alone does not reliably verify who is using a device |
| **VPN/IPsec** | Protects transport channel and authenticates peers per configuration | An encrypted tunnel does not automatically restrict every service inside the tunnel |
| **IDS/IPS** | Monitors or blocks intrusion signatures in observed traffic | L3/L4 stateful inspection does not inherently detect malicious application behavior |
| **DNS security** | Reduces risk of spoofed resolution or queries to unauthorized resolvers | Allowing DNS statefully does not prove DNS records are authentic |
| **Wi-Fi/guest isolation** | Combines SSIDs/roles with outbound or internal access policies | Sharing an SSID or VLAN does not guarantee all devices are safe |
| **Cloud security groups** | Many platforms enforce stateful rules at interfaces/workloads | Specific models, log sources, timeouts, and rules vary by provider |
| **TLS/mTLS/identity-aware gateway** | Authenticates applications or workloads and protects data | Observing a valid TCP/UDP session does not mean TLS content or app identity is verified |

A common misconception is equating a stateful firewall with a **Next-Generation Firewall (NGFW)**. NGFW is a commercial capability group that may include application identification, content analysis, threat intelligence, intrusion prevention, and advanced policy controls. **Stateful inspection is one capability**, not the entirety of NGFW features.

### Encrypted traffic

For HTTPS or VPN traffic, a firewall may observe partial network metadata such as IP, port, protocol, packet size, and timing, depending on placement, tunnels, and technology. A firewall **cannot inherently read HTTP content inside TLS or IPsec payloads**. Deeper inspection requires designing decryption or analysis points at the appropriate layer, accounting for key protection, privacy, performance, and organizational policy.

## 13. Testing stateful policies in a lab

The goal of the lab exercise is to **observe both the initiating and return directions** of an allowed connection, and then verify whether an unauthorized new connection is blocked. Use an authorized lab and avoid testing on production infrastructure without a change plan.

### 13.1. Define topology and expectations

Suppose the lab has a firewall between two test zones:

~~~text
Client: 10.10.10.25
App:    10.20.20.10:443
DB:     10.30.30.10:5432

Expected:
  Client -> App  TCP/443  ALLOW
  App -> Client  response to allowed session ALLOW
  Client -> DB   TCP/5432 DENY
  DB -> Client   new TCP session DENY
~~~

These are **illustrative** internal lab addresses and should be replaced with an approved topology. First ensure the target service is actually listening and bidirectional routing exists; if the application is not running, a failed connection does not prove the firewall is blocking via the intended rule.

### 13.2. Observing packets and state

On a Linux host authorized for packet capture, observe traffic related to the app:

~~~bash
sudo tcpdump -nni any 'host 10.20.20.10 and tcp port 443'
~~~

On a Linux firewall host using conntrack where viewing the table is authorized:

~~~bash
sudo conntrack -L -p tcp
sudo nft list ruleset
~~~

**Read only—do not flush state or modify rules** during observation. When the system carries many flows, filter output to authorized IPs/ports and avoid recording sensitive information in reports.

Useful **Wireshark** display filters for valid PCAP files:

~~~text
ip.addr == 10.20.20.10
tcp.port == 443
tcp.flags.syn == 1
tcp.flags.reset == 1
icmp || icmpv6
~~~

Capturing **SYN and SYN-ACK** proves traffic was seen at the **capture point**, not that every hop along the path received it. If the application sits behind a proxy, determine where the capture point sits relative to the proxy/NAT.

### 13.3. Systematic verification

| Test ID | Flow to test | Expected | What to correlate |
|---|---|---|---|
| FW-01 | Client → API TCP/443 | Allow | TCP handshake, TLS/app success, allow rule, and created state |
| FW-02 | API → Client, reply to FW-01 | Allow by state | Conntrack entry, return direction, matching rule/metrics |
| FW-03 | Client → DB TCP/5432 | Deny | Firewall deny log and verified service/routing |
| FW-04 | DB → Client, new initiated session | Deny | Not confused with old reply; rule for NEW |
| FW-05 | Disconnect/restore backup link in lab | Matches HA design | State sync, bidirectional routing, session impact |

**A "timeout" result does not by itself prove FW-03 was blocked by the intended policy.** Read logs at the enforcement point, routing tables, and server status. If the host has no service running or routing is broken, mark the test **INCONCLUSIVE** rather than PASS.

### Test record template

~~~text
Test ID:             [FW-01..FW-05]
Time / timezone:     [actual timestamp]
Source zone / IP:    [verified value]
Destination / port:  [verified value]
Protocol:            [TCP / UDP / ICMP]
Expected:            [ALLOW / DENY]
Observed:            [observed outcome]
Connection state:    [state entry if available]
Policy / rule ID:    [enforcing ID]
NAT mapping:         [pre / post NAT if applicable]
Evidence:            [PCAP/log/route/app check]
Result:              [PASS / FAIL / INCONCLUSIVE]
~~~

## 14. Troubleshooting scenario: HTTPS works briefly then hangs

**Hypothetical scenario:** An employee connects over VPN to an internal application. The firewall allows TCP/443. The initial HTTPS connection succeeds, but if the user leaves the browser tab idle for a long time, the next request hangs or has to reconnect.

**Hypotheses to test:**

1. **Firewall/NAT idle timeout:** the state entry is removed while the application assumes the connection is still open.
2. **Return path changed:** reply packets from the server traverse a different firewall lacking state for the request.
3. **VPN reconnect / source IP change:** the tunnel re-establishes and the client IP or NAT port changes, invalidating old flow matches.
4. **Application/proxy/server timeout:** an API gateway, load balancer, or server actively closes idle sessions; not necessarily the firewall.
5. **MTU/PMTUD or packet loss:** tunnel overhead or blocked essential ICMP prevents certain packets from passing, producing similar symptoms.

**Investigation steps:**

- Record timestamps, pre- and post-NAT IPs/ports, VPN session details, and firewall/application logs.
- Observe both sides of the firewall to see which packets are sent, which are dropped, and whether session state remains or vanished.
- Check protocol-specific conntrack timeouts, HA/failover logs, and bidirectional routes.
- Cross-check application/proxy settings before modifying the firewall; if timeout is confirmed, tune based on application requirements and state-table capacity.
- Retest a long-lived session across the exact idle duration that previously failed while monitoring state counts and system impact.

**What not to do:** widen a rule to allow-any-any simply because an application timed out. This can mask the root cause and expand the attack surface without fixing the state issue.

## 15. Common misconceptions

| Misconception | Why it is inaccurate | Correct approach |
|---|---|---|
| Having a stateful firewall removes the need for app auth | Flow tracking does not authenticate users/peers at the application layer | Combine TLS/mTLS, IAM, authorization, and network policy |
| Permitting ESTABLISHED means permitting all directions | Replies must correspond to a tracked session | Permit NEW only by source/destination/service and verify state |
| UDP is connectionless so firewalls cannot track state | Firewalls can remember UDP exchanges via flow keys and timeouts | Understand UDP pseudo-state and its limitations |
| Linux conntrack ESTABLISHED always equals TCP socket ESTABLISHED | They represent two different tracking concepts | Interpret states according to platform semantics |
| NAT automatically blocks unauthorized connections | NAT translates addresses/ports and does not replace policy | Configure explicit allow/deny rules and test |
| Higher timeouts are always better | Retaining state too long consumes resources and hurts under heavy load | Set timeouts per application type and observe behavior |
| HA firewalls always preserve every session | State sync and NAT/routing may be incomplete | Test failover, verify sync, and observe session handling |
| IPv4 rules automatically protect IPv6 | IPv6 has separate addresses, routes, and ICMPv6 requirements | Create and verify dual-stack policies |
| Connection failure means the firewall blocked properly | Could be missing routes or no listening service | Use logs, packet captures, and server checks to verify |
| IDS/IPS only needs to sit at the Internet edge | East–west traffic may never cross the edge | Place observation points along actual traffic flows |

## 16. Self-check questions

1. A new TCP SYN from the employee network to the API is usually classified as **NEW**. Why can the firewall allow SYN-ACK back without allowing the API to initiate arbitrary connections to clients?
2. What information does a stateful firewall store to match TCP/UDP packets to the right flow?
3. Why is a UDP response insufficient to prove a DNS resolver returned trustworthy data?
4. In Linux conntrack, how does **ESTABLISHED** differ from the TCP socket state ESTABLISHED?
5. If traffic goes outbound through FW-A and returns through FW-B, what risk arises when they do not synchronize state?
6. Is NAT a form of authentication or encryption? Why or why not?
7. Why should you avoid blocking all ICMPv6 when building an IPv6 ruleset?
8. When an HTTPS application drops after prolonged idle time, what at least three evidence sources should be checked before increasing timeouts?
9. Does a connection passed by a stateful firewall prove the application and data are safe?
10. How can you verify that a DENY flow was blocked by the intended rule rather than failing due to routing or server state?

## 17. Key takeaways

A **stateful firewall** controls flows by combining **policies for initiating new connections** with **connection tracking** for packets belonging to accepted exchanges. For TCP, it can observe handshake and teardown progression; for UDP/ICMP, it uses contextual tracking with appropriate lifetimes. Thus, permitting return traffic does not mean opening all reverse-direction connections.

Effective design requires **least-privilege NEW rules**, platform-appropriate handling of ESTABLISHED/RELATED/INVALID states, and verification of bidirectional routes, NAT, timeouts, IPv6, fragmentation, and HA behavior. **A network-valid session is not necessarily application-valid**; stateful firewalls must work alongside segmentation, NAC, VPN, DNS security, IDS/IPS, TLS, and application authentication. Policy correctness should be concluded only after gathering **evidence from rules, state tables, routes, and live traffic**.
