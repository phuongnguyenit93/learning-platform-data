# Firewall Rule

> **Chapter:** Network access control  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Designing network defense layers using segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and cloud infrastructure; combining traffic analysis, threat modeling, and monitoring to operate networks securely.

## 1. What Is a Firewall Rule?

A **firewall rule** specifies the conditions under which a network flow or packet is **allowed (allow/accept)**, **denied (deny/drop/reject)**, logged, or handled with another action. Rules are the concrete unit used to enforce a **Network Access Control** policy.

For example: “Only machines in the application segment may establish TCP connections to the database's PostgreSQL port; other networks may not connect directly.” This policy may be expressed as one or more firewall rules depending on device type, connection direction, NAT, zones, and state-tracking capabilities.

Firewall rules answer **which traffic may cross this control point**, but they do not prove that the user is authenticated, that the application has no vulnerabilities, or that the communication channel is encrypted. Effective network defense requires coordinating **segmentation, identity, encryption, monitoring, and incident response**.

### Learning Objectives

After this lesson, learners will be able to:

1. Read and design rules by source, destination, protocol, port, traffic direction, zone, and action.
2. Distinguish **stateful/stateless** firewalls, ordered rules, and non-ordered rule sets.
3. Understand the relationship between firewall rules and routing, NAT, VPN, DNS, IPv6, and network segmentation.
4. Apply **least privilege**, **default deny**, scope limits, and rule lifecycle management.
5. Design an allow/deny test matrix, analyze logs, and remediate incorrect or shadowed rules.

## 2. What Information Does a Firewall Inspect?

A rule at the network and transport layers (L3/L4) is usually based on the following criteria:

| Component | Meaning | Example |
|---|---|---|
| **Source address / subnet** | Source address or network range of the packet | `10.30.10.0/24` |
| **Destination address / subnet** | Destination address, network, or object | `10.20.30.15/32` |
| **Protocol** | IP protocol: TCP, UDP, ICMPv4, ICMPv6... | TCP |
| **Source port** | Source port for TCP/UDP, typically chosen dynamically by the OS | `51432` |
| **Destination port** | Service port at the destination | `443`, `22`, `5432` |
| **Direction** | Ingress/inbound, egress/outbound, or cross-zone (forwarding) | From VPN to management zone |
| **Zone / interface** | Network zone and receiving/sending interface, if supported | Internet → DMZ |
| **Connection state** | Connection state tracked by the firewall | NEW, ESTABLISHED, RELATED |
| **Identity / application** | User, device, application, or L7 classification on supported products | Admin group, HTTPS app |
| **Action** | Allow, silently drop, reject with response, log, or pass to additional processing | ALLOW, DROP, REJECT |
| **Priority / order** | Position or priority if the engine evaluates rules sequentially | Rule 10 before Rule 20 |

A **5-tuple** is commonly used to identify a TCP/UDP flow: **source IP, destination IP, source port, destination port, protocol**. However, not every rule requires all five fields. ICMP does not have TCP/UDP ports; for ICMP, pay attention to **type/code**, such as Echo Request, Destination Unreachable, or ICMPv6 Packet Too Big.

**Important distinction:** L3/L4 firewalls typically make decisions using IP, protocol, port, and state. Application-aware firewalls can add URL, hostname, SNI, HTTP method, or application identification. The trustworthiness of L7 conditions depends on traffic visibility, TLS encryption, authenticated data sources, and device capabilities; domain names or SNI alone **do not authenticate server or user identity**.

## 3. How Do Rules Process Packets?

A firewall typically inspects packets passing through a **hook/chain or policy applied at an interface/zone**. Depending on the platform, the sequence may include state lookup, routing tables, NAT, chains, and security policies. Therefore, you must know **where along the packet path the device applies rules**.

~~~mermaid
flowchart TD
    A[Packet arrives at firewall] --> B[Identify ingress interface / zone]
    B --> C[Check state, NAT, and platform conditions]
    C --> D{Matching rule per device model?}
    D -- Yes --> E{Action?}
    E -- Allow --> F[Forward or continue processing]
    E -- Drop / Reject --> G[Block, log if configured]
    D -- No --> H[Apply default policy]
    H --> I[Allow or deny per policy]
~~~

### 3.1. Ordered Rules: First Match

Many ACL-based or security-policy firewalls evaluate rules **top-to-bottom**, stopping at the **first matching rule**. In this model, an earlier rule can **shadow** a later rule:

| Order | Condition | Action | Issue |
|---|---|---|---|
| 10 | Any source → `10.20.30.15`, TCP 5432 | ALLOW | Overly broad. |
| 20 | Only subnet `10.20.20.0/24` → `10.20.30.15`, TCP 5432 | ALLOW | Adds no security: traffic already matched Rule 10. |
| 30 | All other sources → DB | DENY | Fails to block DB connections already allowed by Rule 10. |

If the goal is that **only the application** can access the DB, delete or edit the overly broad rule, place the specific allow rule above the deny policy, and **verify via live testing**.

### 3.2. Not Every System Uses First Match

Some platforms use numeric **priority** rules, rule chains, or **collections of allow rules** independent of display order. For example, **AWS security groups** are **stateful**, contain **allow** rules, and have no explicit deny rules within a security group; rules are not evaluated like first-match ACLs. **AWS network ACLs** are **stateless**, evaluate numbered rules in ascending order, and support both allow and deny.

Therefore, you cannot blindly apply “Rule 1 always beats Rule 2” to every firewall. You must check your exact platform's evaluation mechanism and its **default action**.

### 3.3. Allow, Drop, Reject, and Log

- **ALLOW/ACCEPT:** permits matching packets or connections to proceed; they may still be inspected by other layers.
- **Silent DROP/DENY:** discards the packet without sending an explicit response to the sender; applications may wait until timeout.
- **REJECT:** actively returns an appropriate error response when supported by the platform and protocol; aids diagnostics but can also give signals to scanners.
- **LOG:** typically an additional action or a separate log rule; placement, rate, and detail level must be configured to avoid log flooding.

Action names and whether rule evaluation continues after logging vary by product. Do not assume logging automatically means blocking.

## 4. Stateful and Stateless Firewalls

This is a critical distinction when writing bidirectional rules.

### 4.1. Stateful

A **stateful** firewall stores flow/state information (connection tracking). When an internal client initiates an allowed connection, the firewall can recognize **valid return packets** and let them pass without requiring a symmetric rule for every dynamic source port.

~~~text
Client 10.10.10.25:51432
    -> Server 10.20.20.10:443    TCP SYN (new connection)
Firewall: evaluate allow policy -> record flow state
Server 10.20.20.10:443
    -> Client 10.10.10.25:51432  TCP SYN-ACK (response)
Firewall: recognize valid flow -> allow by state
~~~

Stateful does not mean authenticating users automatically or detecting every malicious behavior. For UDP, a firewall may build **pseudo-state** from address/port pairs and timeouts; there is no TCP handshake. For ICMP, the device may recognize error messages related to an existing flow, depending on the engine.

Rules may change while a flow is active; some devices keep already-accepted sessions alive until connection tracking expires or is cleared. **To test privilege revocation, distinguish between new connections and existing sessions.**

### 4.2. Stateless

A **stateless** firewall inspects each packet against header fields and the policy in that direction, without inherently knowing whether the packet is a reply to an allowed session. With stateless ACLs, enabling an application to work typically requires permitting **return traffic** for the required addresses and dynamic ports. Opening the entire port range indiscriminately to “fix errors” is dangerous.

| Aspect | Stateful | Stateless |
|---|---|---|
| Primary decision | Rules + connection state context | Rules applied per individual packet |
| Return traffic | Usually permitted via valid session | Requires matching return-direction rules |
| Advantages | Simplifies response rules; blocks certain out-of-flow packets | Predictable at packet level; well suited to high-speed network ACLs |
| Limitations | Consumes state memory; affected by timeouts, asymmetric routing, and flow-table exhaustion | Easy to under-configure or over-open on the return path |

**Asymmetric routing** can break traffic when the forward and return paths of a session traverse different stateful firewalls that do not share state. When troubleshooting, inspect both forward and return paths.

## 5. Default Deny and the Principle of Least Privilege

**Default deny** means allowing only explicitly validated traffic; everything else is denied by policy. **Least privilege** means granting only the exact source, destination, protocol, service, schedule, and conditions needed for the function.

In enterprise networks, deployment typically follows:

1. **Identify required flows** from application requirements and asset owners: who needs to connect where, and over which protocol.
2. **Segment trust zones**: Internet, DMZ, Application, Database, Management, User, Guest Wi-Fi, Partner/VPN, and cloud.
3. **Allow specific flows**; keep rules readable, tagged with owner and justification.
4. **Default-deny** unauthorized flows; consider logging high-value events.
5. **Verify both valid and invalid flows** before and after applying changes.

Do not conclude from “deny all” that the network will function out of the box. You must grant controlled access for essential protocols such as DNS, DHCP, NTP, health checks, ICMP messages needed for diagnostics / Path MTU Discovery, ICMPv6 required for IPv6, and zone-appropriate management services.

## 6. Designing a Rule Set for a Three-Tier Application

Suppose an illustrative system consists of:

- **Internet:** public source; the public HTTPS entry point is VIP **203.0.113.20** (a documentation-reserved range).
- **DMZ/WAF:** reverse proxy or WAF receiving HTTPS from the Internet.
- **Application subnet:** **10.20.20.0/24**, application at **10.20.20.10**.
- **Database subnet:** **10.20.30.0/24**, PostgreSQL at **10.20.30.15:5432**.
- **Management subnet:** jump host **10.20.40.10**.
- **VPN-admin subnet:** **10.30.10.0/24** after VPN authentication, containing only authorized personnel by design.
- **Internal DNS resolver:** **10.20.50.53**.

~~~mermaid
flowchart LR
    U[Internet] -->|TCP 443| V[VIP / WAF in DMZ]
    V -->|TCP 8443| A[App 10.20.20.10]
    A -->|TCP 5432| D[(DB 10.20.30.15)]
    A -->|DNS UDP/TCP 53| N[Resolver 10.20.50.53]
    P[VPN admins 10.30.10.0/24] -->|TCP 22| J[Jump host 10.20.40.10]
~~~

### 6.1. Permitted Flow Matrix

| Logical Rule | Source / Zone | Destination / Zone | Service | Action | Purpose |
|---|---|---|---|---|---|
| R-010 | Internet | HTTPS VIP/WAF in DMZ | TCP 443 | ALLOW | Users access app via public gateway |
| R-020 | WAF | App `10.20.20.10` | TCP 8443 | ALLOW | WAF forwards requests to backend |
| R-030 | App `10.20.20.10` | DB `10.20.30.15` | TCP 5432 | ALLOW | Application accesses database |
| R-040 | VPN-admin `10.30.10.0/24` | Jump host `10.20.40.10` | TCP 22 | ALLOW | Administration via intermediary chokepoint |
| R-050 | App `10.20.20.10` | Resolver `10.20.50.53` | UDP/TCP 53 | ALLOW | DNS queries via managed resolver |
| R-060 | Specific zones / targets | Required operational ICMP flows | Selective ICMPv4/ICMPv6 | Limited ALLOW | Error reporting, PMTU, discovery, and monitoring as needed |
| R-990 | Remaining flows | Remaining targets | Other protocols | DENY + LOG per policy | Enforce default deny |

**This is a logical policy table for study, not a rule set to copy directly onto a device.** Real environments also include health checks, authentication/SSO, monitoring, time sync, OS updates, backups, management interfaces, and infrastructure flows depending on the deployment.

### 6.2. Analyzing the Decisions

**Why can't the Internet access the DB directly?** The DB holds sensitive data; only the application service is permitted to connect to the required port. Segmentation reduces impact if another component is compromised.

**Why can only VPN-admin access the jump host?** A VPN builds a protected channel, not administrative rights for every VPN user. In practice, identity-based policies, MFA, posture checks, and least privilege on the jump host are also required.

**Why does the app only use internal DNS?** Egress rules stop the app from querying arbitrary external resolvers; however, **DNS over HTTPS/DoT** or other application channels may require additional L7/egress policies.

**Why not open any → any to avoid connectivity errors?** Overly broad rules defeat segmentation, allowing an attacker who compromises one machine to move laterally across subnets.

### 6.3. Readable Pseudocode Rule Format

~~~text
# ILLUSTRATIVE - NOT SYNTAX FOR ANY SPECIFIC FIREWALL
allow from Internet  to WAF_VIP        service tcp/443     reason HTTPS_PUBLIC
allow from WAF       to APP           service tcp/8443    reason WAF_TO_APP
allow from APP       to DB            service tcp/5432    reason APP_TO_DB
allow from VPN_ADMIN to JUMP_HOST     service tcp/22      reason ADMIN_SSH
allow from APP       to DNS_RESOLVER  service udp,tcp/53  reason INTERNAL_DNS
allow required ICMP errors and on-link IPv6 control traffic per zone/interface
deny all other cross-zone traffic; log selected denies with rate limits
~~~

On a **stateful** firewall, valid responses may be accepted by state; on a **stateless** device, appropriate return rules must be designed. If the VIP uses **DNAT** from `203.0.113.20` to the WAF's IP, the rule's address conditions must match the platform's **NAT and firewall processing order**. Never assume rules always see pre-NAT or post-NAT addresses.

## 7. NAT, Routing, and Rule Placement

Firewall rules only affect **traffic that actually traverses the enforcement point**. You cannot block a direct path with a rule placed on a different route.

### 7.1. Routing and Policy Are Not the Same

- **Route table** decides which next hop a packet is sent to when a matching route exists.
- **Firewall policy** decides whether traffic is allowed past a control point.
- **NAT** translates addresses/ports per configuration; it does not replace access control and does not guarantee safe access.
- **Application/IAM policy** decides what a user/service can do once connected to the system.

A packet may be blocked due to a missing route, a deny rule, misconfigured NAT, missing connection state, host firewall blocking, or a non-listening service. When troubleshooting, isolate each cause.

### 7.2. Inbound, Outbound, and Transit

| Traffic Path | Where Rules Are Typically Needed | Example |
|---|---|---|
| **Host ingress** | Host firewall INPUT or inbound security group | Admin SSH to jump host |
| **Host egress** | Host firewall OUTPUT or outbound security group | App querying DNS resolver |
| **Cross-zone transit** | Firewall/router FORWARD, zone-based policy, or NACL | App subnet accessing DB subnet |
| **Internet ingress via NAT** | Perimeter firewall + NAT + backend policy | Client connecting to HTTPS VIP |

Chain/hook names vary by product. Linux's `INPUT` rule protects the host itself; traffic **routed through** the device belongs to forwarding and follows a different processing path.

## 8. IPv4, IPv6, and Control Protocols

Copying IPv4 rules does not mean your IPv6 policy is equivalent. A dual-stack network might publicly expose a service over IPv6 even though IPv4 only allows VPN access. Inventory **both address families** and test them separately.

### 8.1. ICMP Is an Operational Component, Not Just Ping

In IPv4, **Destination Unreachable / Fragmentation Needed** (ICMPv4 type 3/code 4) supports Path MTU Discovery. In IPv6, **Packet Too Big** (ICMPv6 type 2) is critical because IPv6 routers do not fragment packets in flight. ICMPv6 also handles **Neighbor Discovery** (Router Solicitation, Router Advertisement, Neighbor Solicitation, Neighbor Advertisement), essential on IPv6 links.

**Blocking all ICMP/ICMPv6 can break large data transfers, VPN connections, or IPv6 operations.** Allow necessary messages by **type/code, source, destination, direction, and network location**, with rate limiting where appropriate. Do not unconditionally forward link-local NDP messages across zones.

### 8.2. Notes for Non-TCP Protocols

| Protocol | Characteristics | Rule Design |
|---|---|---|
| **UDP** | No TCP handshake; responses depend on stateful engine timeouts | Permit exact resolvers/services and account for state tables and return paths |
| **ICMPv4/ICMPv6** | Uses **type/code**, not TCP/UDP ports | Avoid unnecessary “ICMP any any” rules; retain valid operational errors |
| **ESP/AH or IPsec** | Distinct IP protocols; IKE commonly uses UDP 500/4500 depending on model | Verify actually used components and VPN termination point |
| **GRE and other tunnels** | May not use TCP/UDP ports | Rules by IP protocol/destination; consider traffic inside the tunnel |

With IPsec over NAT, **NAT-T uses UDP 4500** where applicable. Opening TCP 443 does not automatically allow all VPN types, and opening UDP 500/4500 does not prove VPN authentication is secure.

## 9. Avoiding Overly Broad, Redundant, and Shadowed Rules

### 9.1. Rule Patterns to Watch For

| Pattern | Why It Is Risky | How to Adjust |
|---|---|---|
| Any source → Any destination, Any service, ALLOW | Loses segmentation and intent traceability | Split by zone, asset, service, and owner |
| Internet → entire management network, TCP 22 | Exposes management plane | Restrict to authorized VPN/bastion; add MFA, logging |
| User subnet → DB subnet, all ports | Enables lateral movement and non-app access | Only application tier to DB IP/port |
| Every host → any DNS resolver | Hard to control egress and monitor queries | Only managed resolvers; account for DoH/DoT |
| Broad allow rule before specific deny | Deny is shadowed on first-match firewalls | Remove/narrow broad allow, verify actual order |
| Temporary rule without expiration | Becomes permanent unintended access | Attach ticket, owner, expiration, and review |
| IPv4-only rule in dual-stack system | Leaves an unaligned IPv6 path | Add matching IPv6 scope and verify separately |

### 9.2. Shadowing, Redundancy, and Conflict

- **Shadowed:** a rule is never evaluated because matching traffic already hit an earlier rule in a first-match engine.
- **Redundant:** two rules have the same effect across most or all packets; removing redundant rules requires checking logs, object groups, and dependencies.
- **Conflicting:** two rules or policy layers express opposing intents; check the platform's actual **merge/precedence mechanism**.

Use **hit counters** to help determine whether a rule is still used, but a counter of 0 is **not sufficient** to delete it: the rule might only trigger during failover, disaster recovery, or rare scheduled tasks.

## 10. Firewall Rules in Cloud and Modern Environments

Cloud platforms enforce multiple policy layers simultaneously:

~~~text
Internet / user / on-premises
  -> Cloud edge / Internet gateway / load balancer
  -> VPC/VNet route + network ACL / subnet policy
  -> Security group / workload NIC policy
  -> Host firewall / container network policy
  -> Service authentication and authorization
~~~

These layers can independently block a flow; for traffic to pass, **every mandatory layer along the path** must be configured appropriately.

**AWS example:** resource-level security groups are **stateful allow rules**. Subnet Network ACLs are **stateless**, have ordered allow/deny rules, and require inspecting both inbound and outbound. Do not assume every cloud provider shares those exact traits; consult the documentation for your deployed platform.

In **Kubernetes**, network policies depend on **CNI** support and how policies combine. A default NetworkPolicy does not replace node firewalls, security groups, load balancers, or RBAC/IAM permissions. For egress, verify DNS and system services so you do not break cluster operations.

In **Zero Trust**, IP/port checks are only one piece. Access decisions also depend on **user identity, device posture, access context, and service-level policy**. Firewall rules do not replace mTLS, authentication, application authorization, or monitoring.

## 11. Integration with Threat Modeling and Intrusion Monitoring

A good rule ties back to **assets, attack paths, and security objectives**. Consider a scenario: an attacker compromises a device on guest Wi-Fi and tries to pivot to the management network.

~~~mermaid
flowchart TD
    A[Compromised device on Guest Wi-Fi] --> B{Path to Management?}
    B -- No per ACL --> C[Reduces lateral movement risk]
    B -- Yes --> D[Attempt SSH / admin API access]
    D --> E{Authentication / authorization?}
    E -- Fails --> F[Application denies and logs]
    E -- Bypassed --> G[Risk of admin system compromise]
    C --> H[Monitor hits/drops and anomalies]
    F --> H
~~~

**Layered controls:** isolate Guest Wi-Fi into its own zone; permit only DNS/DHCP and valid Internet egress; deny access to the management subnet; require administrative access via VPN/bastion with MFA and least privilege; monitor firewalls, IDS/IPS, and application logs.

Firewalls often cannot observe all behavior **inside permitted flows**, such as a web app logic flaw or data exfiltrated over valid HTTPS. IDS/IPS, WAF, endpoint protection, and application analytics provide complementary signals. Encryption can reduce a sensor's payload visibility.

### Events Worth Monitoring

- Repeated denies from a single source across multiple IPs or ports (**scanning**).
- Access attempts from unauthorized zones to management or database subnets.
- Rule changes outside change windows, opening any-any, or altering egress policies.
- A previously unused rule suddenly receiving heavy traffic, or abnormal changes in hit counters on critical rules.
- DNS queries, outbound data transfers, or VPN access deviating from baseline behavior.
- Log loss, firewall state-table exhaustion, or route changes causing sensors to miss traffic.

Do not automatically assume every deny is an attack. DNS errors, PMTU issues, unopened services, or authorized inventory scans can generate similar logs. Correlate with other data sources and operational context.

## 12. Testing Firewall Rules Properly

Do not test only **permitted** paths. A thorough test suite also verifies **denied** paths, both forward and return directions, protocols, existing sessions, and unintended side effects.

### 12.1. Test Matrix

| Test | Source | Destination | Expected | What to Observe |
|---|---|---|---|---|
| T-01 | Internet | WAF VIP TCP 443 | ALLOW | TLS/HTTPS connection served properly |
| T-02 | Internet | DB TCP 5432 | DENY | No direct path to DB |
| T-03 | App `10.20.20.10` | DB `10.20.30.15` TCP 5432 | ALLOW | Application can connect to DB |
| T-04 | Guest Wi-Fi | DB TCP 5432 | DENY | Firewall/ACL blocks unauthorized access |
| T-05 | Valid VPN-admin | Jump host TCP 22 | ALLOW | SSH reaches host; authentication still enforced |
| T-06 | Regular user VPN | Jump host TCP 22 | DENY | Zone/role segmentation works properly |
| T-07 | App | Internal resolver UDP/TCP 53 | ALLOW | DNS responds through permitted resolver |
| T-08 | App | Unauthorized external resolver | DENY per egress policy | No DNS policy bypass |
| T-09 | IPv6 target / VPN path | Related ICMPv6 Packet Too Big | ALLOW per policy | PMTUD / large flows are not blackholed |

### 12.2. Illustrative Diagnostic Commands

Run only against authorized systems and test targets; the addresses below are illustrative. **Do not rely on a single timeout result to claim the firewall blocked traffic.**

**Linux/macOS, from a host inside the proper test zone:**

~~~bash
# Test HTTPS from an authorized zone
curl -I --connect-timeout 5 https://example.com

# Test a specific TCP port; replace with an authorized internal target
nc -vz -w 3 10.20.30.15 5432

# Test resolution via an authorized DNS resolver (if dig is available)
dig @10.20.50.53 example.com

# Check local route to destination
ip route get 10.20.30.15
~~~

**Windows PowerShell:**

~~~powershell
Test-NetConnection -ComputerName 10.20.30.15 -Port 5432
Test-NetConnection -ComputerName 10.20.40.10 -Port 22
Resolve-DnsName example.com -Server 10.20.50.53
~~~

To verify a **deny**, combine client output with rule logs and destination-side observations. A TCP timeout may stem from a missing route, firewall, packet drop, or unresponsive host; TCP connection refused usually indicates a response from the destination or an intermediary, though packets/logs are still needed to confirm.

With operational privileges, use **packet captures** on both sides of the firewall to inspect SYN, SYN-ACK, ICMP errors, and NAT paths. Never conclude a rule works based solely on traffic observed on one side.

### 12.3. Post-Change Verification

1. Capture a **baseline** of critical connections, logs, and active rules.
2. Modify rules within an approved change window with **rollback** prepared.
3. Test allow/deny cases along with dependent services, including DNS, health checks, VPN, and return traffic.
4. Check IPv4/IPv6, **new and existing** sessions, NAT state, and routing if relevant.
5. Review logs, hit counters, error metrics, and confirmation from the application owner.
6. Document evidence, accepted residual risks, and review schedules.

For remote administration, a bad rule can sever your management connection. Therefore, prepare an out-of-band management channel or an automated rollback mechanism before applying policies to live systems.

## 13. Rule Lifecycle Management Process

Long-lived rule sets often accumulate **stale rules, duplicates, temporary exceptions, and retired accounts/services**. Lifecycle management is just as important as initial rule creation.

~~~mermaid
flowchart LR
    A[Access request] --> B[Verify need, owner, and risk]
    B --> C[Design minimal rule]
    C --> D[Review and approve]
    D --> E[Controlled deployment]
    E --> F[Test and monitor]
    F --> G[Periodic review / on change]
    G --> H{Rule still needed?}
    H -- Yes --> F
    H -- No --> I[Revoke and verify]
~~~

Every critical rule should at least record:

| Governance Field | Contents |
|---|---|
| **ID / name** | Unique, traceable identifier |
| **Owner / requester** | Requester and accountable service owner |
| **Business reason** | Which function requires this flow |
| **Source/destination/service** | Exact scope and object addresses |
| **Direction / zone / platform** | Enforcement point and application mechanism |
| **Security justification** | Segmentation alignment, risk assessment, and compensating controls |
| **Change reference** | Ticket, approver, deployment timestamp |
| **Expiration / review date** | Exception expiry and review schedule |
| **Validation evidence** | Allow/deny tests, logs, post-deployment verification |

**Infrastructure as Code / policy as code** provides version control, peer review, and comparison of intended vs. live state. However, storing configs in Git **does not guarantee** they were deployed accurately or that no out-of-band changes occurred; drift detection and live-state checks are still required.

### Sample Rule Request Template

~~~yaml
# Form example, not a device configuration file
rule_id: FW-APP-DB-001
owner: application-team
change_id: CHG-EXAMPLE-001
source_zone: application
source_ip: 10.20.20.10/32
destination_zone: database
destination_ip: 10.20.30.15/32
protocol: tcp
destination_port: 5432
action: allow
direction: application-to-database
reason: "Application service querying PostgreSQL"
review_on: "When application or DB segmentation changes"
validation:
  allowed: "App -> DB TCP 5432"
  denied: "Guest/User -> DB TCP 5432"
~~~

The template uses a **specific source IP** instead of an entire subnet when stable and appropriate; if workloads have dynamic addresses, object groups, identities/tags, or matching policy mechanisms are better. Avoid creating rules for ephemeral addresses without an update workflow.

## 14. Troubleshooting Common Incidents

### Scenario A — Application Cannot Connect to Database After Tightening ACLs

**Observation:** the application returns DB connection errors while the DB is running. A new firewall only allows TCP 5432 from the application's old IP address.

**Investigation approach:** check the **actual** source IP after NAT, new subnet/zone, routes, deny logs, TCP state, and exact DB port. In autoscaling environments, groups/tags or an egress proxy may be needed instead of static IPs. Open only the verified necessary source; do not solve it by unconditionally allowing the entire subnet.

### Scenario B — HTTPS Permitted, Yet Users Still Experience Errors

**Observation:** the Internet → WAF TCP 443 rule is allowed, but the site only partially works.

**Hypotheses:** WAF → app TCP 8443 or app → DNS/DB is blocked, health checks are failing, TLS certificate is wrong, WAF is rejecting requests, or the backend is down. Check sequentially **hop by hop, layer by layer**; a perimeter rule on 443 does not prove the entire chain works.

### Scenario C — VPN Connects, but Management Network Is Unreachable

**Observation:** user logs into the VPN, gets an IP from the VPN pool, yet SSH to the jump host times out.

**Hypotheses:** user is in the wrong VPN group, incorrect pushed routes / split tunneling, firewall has not permitted the VPN-admin zone, asymmetric return path, host firewall blocking, or SSH is not listening. Verify identity mapping, bidirectional routes, and effective rules; **VPN connected does not mean access to every subnet**.

### Scenario D — Small Packets Work, Large Data Transfers Over Tunnel Hang

**Observation:** connection opens and small pings succeed, but large file transfers time out.

**Hypotheses:** the tunnel lowered Path MTU, and the firewall blocked ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big so the sender cannot reduce packet size appropriately. Verify via packet captures, PMTU, tunnel MTU, and ICMP rules. Do not fix by opening all ICMP unconditionally.

### Scenario E — Deny Rule Added, Yet Traffic Still Passes

**Observation:** an administrator adds a deny to the DB subnet, yet tests still succeed.

**Hypotheses:** a broader allow matched earlier, an allow-only security group does not support deny as expected, the flow traverses a different firewall, an old stateful session has not expired, or the rule is attached to the wrong zone/direction. Compare the actual path, order/priority, connection state, and logs on the right device; do not conclude a rule is being “ignored” before checking the evaluation model.

## 15. Firewall Rule Design and Review Checklist

- [ ] Know **which asset needs protection**, who owns it, and the flow's business purpose.
- [ ] Accurately identify source, destination, IP/CIDR, zone/interface, direction, protocol, port, or ICMP type/code.
- [ ] Check **pre-/post-NAT** addresses, routes, and where the firewall actually inspects packets.
- [ ] Know whether the platform is stateful or stateless, how order/priority is evaluated, and its default policy.
- [ ] Allow specifically, apply **default deny** appropriately, and avoid any-any.
- [ ] Review shadowed, redundant, and conflicting rules, object groups, and exceptions.
- [ ] Verify admin access paths, VPN, authentication/MFA, and endpoint privileges.
- [ ] Retain essential operational flows: DNS, DHCP, NTP, PMTUD, and scoped ICMPv6 NDP.
- [ ] Account for both IPv4/IPv6, forward/return traffic, and existing stateful sessions.
- [ ] Enable appropriate logging/hit counters; avoid log flooding and exposing sensitive data.
- [ ] Test **allow and deny**, confirming with logs/captures from the right observation points.
- [ ] Attach owner, change ticket, justification, review/expiry date, and verification evidence to each rule.
- [ ] Prepare rollback, out-of-band recovery access, and post-deployment monitoring.

## 16. Self-Check Questions

**1. Does a firewall rule “allow TCP 443” prove an HTTPS application is secure?**  
No. The rule only permits connections under firewall conditions. Application security still requires authentication, authorization, TLS, patching, and monitoring.

**2. Why might a deny rule fail to work on a first-match firewall?**  
Because an earlier, broader allow rule already matched the traffic. On other platforms, deny may not be supported in that policy type or traffic may bypass the enforcement point.

**3. Does a stateful firewall need separate rules opening all return ephemeral ports?**  
Usually not, if the response belongs to a valid flow recognized by the engine. Stateless ACLs require appropriate return-direction rules; never assume stateful behavior by default.

**4. Why must NAT rules and firewall rules be evaluated together?**  
NAT can change the IP/port seen by rules; processing order differs by device. Rules matching addresses from the wrong stage can fail to match or open the wrong scope.

**5. Why shouldn't all ICMP/ICMPv6 be blocked?**  
Some ICMP error messages are needed for operations, especially PMTUD; ICMPv6 also handles Neighbor Discovery. Over-blocking can break IPv6 or large-packet flows.

**6. Is a rule with a hit counter of 0 enough basis to delete it?**  
No. It may be a backup rule, scheduled task rule, or failover rule. Verify owner, purpose, observation window, logs, dependencies, and safe testing before revoking.

## 17. References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): principles for designing, operating, and managing firewall policies.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): access control based on identity, context, and least privilege.
- [RFC 4443 — ICMPv6](https://www.rfc-editor.org/rfc/rfc4443): IPv6 control and error messages.
- [RFC 4890 — Recommendations for Filtering ICMPv6 Messages in Firewalls](https://www.rfc-editor.org/rfc/rfc4890): ICMPv6 filtering guidance so networks operate correctly.
- [RFC 8201 — Path MTU Discovery for IPv6](https://www.rfc-editor.org/rfc/rfc8201): role of Packet Too Big messages.
- [AWS VPC Security Groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html): an example of stateful security groups and allow rules.

**Key takeaway:** Firewall rules are effective when they have the **right flow, right enforcement point, right scope, right state handling, and test evidence**. A strong rule set reflects real needs, reduces lateral movement, preserves essential network protocols, and is reviewed whenever infrastructure changes.
