# Roadmap from Basic Packets to Zero Trust Architecture

> **Chapter:** Introduction  
> **Scope:** SECURITY_NETWORK_SECURITY — network security from segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and cloud infrastructure to traffic analysis, threat modeling, and secure network architecture design.

A Zero Trust architecture involves many components such as identity, device posture, access policy, segmentation, and monitoring. However, before designing or troubleshooting these components, you first need to understand **where a packet travels from and to, which control layers it crosses, and what evidence it leaves behind**. This lesson builds a roadmap in that order: starting with packets, developing flow-oriented thinking, and layering defenses step by step before assembling them into a Zero Trust architecture.

## 1. Goals After This Lesson

After completing this roadmap and its exercises, you will be able to:

1. Read a basic TCP/IP flow, distinguishing frames, packets, segments, service ports, DNS, and TLS; use tools to pinpoint faults or control points.
2. Draw a network segmentation diagram and express allow/deny policies by **source, destination, service, and business purpose**.
3. Explain the roles and limits of firewalls, VPNs, IDS/IPS, connection authentication, DNS security, Wi-Fi security, and cloud network filters.
4. Identify assets, trust boundaries, attack paths, and monitoring evidence when threat modeling.
5. Design a Zero Trust access flow with identity authentication, device evaluation, least-privilege access, policy enforcement, and audit logging.

**Overarching learning principle:** every defense control must answer three questions: *which asset is it protecting, which flow does it block or detect, and what data verifies it works?*

## 2. Roadmap of Learning Stages

| Stage | Core Question | Deliverable You Should Produce |
|---|---|---|
| 1. Packets and protocols | What flows does an HTTPS request actually generate? | Path diagram and an annotated packet capture analysis |
| 2. Addressing and segmentation | Where can hosts communicate with one another? | Subnet map, trust zones, and permitted flows |
| 3. Firewalls and policies | Who is permitted to connect across network boundaries? | Rule matrix, allow/deny verification tests |
| 4. VPN, TLS, and connection auth | How do users and services prove connectivity rights? | Encrypted channel design and appropriate auth mechanisms |
| 5. IDS/IPS and monitoring | Where is suspicious activity visible? | Minimal log set, detection hypothesis, and response workflow |
| 6. DNS, Wi-Fi, and cloud | How do specialized attack surfaces change defenses? | Controls for DNS, wireless networks, and cloud flows |
| 7. Threat modeling | From which points can an attacker reach critical assets? | Data flow diagram, threat table, and mitigations |
| 8. Zero Trust | Which signals drive and revoke access decisions? | Proposed architecture, policies, and verification scenarios |

This is a **knowledge dependency order**, not a promise that configuring eight stages automatically yields Zero Trust. Each stage must pair with observation, testing, and understanding the limitations of the mechanisms used.

## 3. Stage 1 — Reading Packets and Connection Sessions

### 3.1. From Frames to Application Data

Suppose an employee machine accesses an internal application over HTTPS. Application data is encapsulated across multiple layers:

| Observation Layer | Typical Unit / Information | Security Question |
|---|---|---|
| Link (Ethernet/Wi-Fi) | Frame, MAC address, VLAN | Which network is the device on; can it cross L2 boundaries? |
| Network (IP) | Packet, source/destination IP, TTL/Hop Limit | Which routers does the packet traverse; which subnet does it reach? |
| Transport (TCP/UDP) | Segment/datagram, port, TCP flags, session state | What service is this; was the session established or rejected? |
| Session encryption (TLS, when used) | TLS handshake, certificate, session keys | Is the right endpoint authenticated; is data encrypted? |
| Application | HTTPS, DNS, SSH, database protocol | Which actions may the user perform on resources? |

**Frames, packets, and segments are not synonyms.** Ethernet transports frames across a link; IP routes packets across networks; TCP manages connections using segments, sequence numbers, acknowledgments, and retransmissions. UDP sends datagrams without built-in handshakes or reliable delivery like TCP. In modern environments, HTTP/3 runs on QUIC over UDP; never equate all HTTPS traffic solely with TCP/443.

Example application access flow using HTTPS over TCP:

1. The client resolves the domain name's IP address via DNS, unless cached or handled by another resolution mechanism.
2. The client checks whether the destination is on the same or a different subnet; if different, it forwards frames to the default gateway after resolving the link address via ARP (IPv4) or Neighbor Discovery (IPv6).
3. With TCP, both sides exchange SYN, SYN-ACK, and ACK to establish a session. Stateful firewalls can use session state to permit return packets.
4. TLS performs a handshake, authenticates the server via its certificate, and derives keys to protect data. A successful TCP handshake alone does **not** prove TLS or application access succeeded.
5. The application processes the HTTP request, authenticates the user, and enforces operation authorization; responses travel back down the corresponding network layers.

A **valid IP address does not prove user identity**; a successful TCP connection does not prove the user is authorized to read data. Network-layer and application-layer controls complement each other.

### 3.2. What Is Observable vs. Not Observable

In a capture, you can commonly observe IPs, ports, timestamps, sizes, packet counts, and connection states. With properly configured TLS traffic, sensitive HTTP payloads are encrypted; passive observers along the path cannot read contents by default. Certain metadata such as traditional DNS or handshake parameters may be visible depending on protocol and configuration; encrypted DNS or ECH can reduce that visibility.

When troubleshooting errors, distinguish:

- **Name resolution fails:** check DNS resolver, returned answers, and DNS policy.
- **Unreachable destination:** check routes, subnets, ACLs, and firewalls.
- **TCP session fails to establish:** check SYN/SYN-ACK, listening ports, rules, and return paths.
- **TLS fails:** check certificate chain, hostname, system clock, and protocol version configuration.
- **HTTP 401/403:** traffic reached the application, yet lacks authentication or authorization; the issue likely is not the firewall.

### 3.3. First Observation Lab

Perform this in a lab network you are authorized to administer. The `10.10.x.x` addresses and `*.lab.test` domains in this lesson are **hypothetical**—substitute your actual lab configuration.

~~~bash
# Observe addresses, routes, sockets, and name resolution on Linux
ip addr show
ip route
ss -tn
dig @10.10.40.53 app.lab.test

# Capture up to 30 packets to the test application host
sudo tcpdump -ni eth0 -c 30 'host 10.10.20.10 and (tcp port 443 or udp port 53)'

# View connection phases and certificate details from the client side
curl -v https://app.lab.test/
~~~

Save the capture and answer: what are the source/destination hosts, did the connection use TCP or UDP, did DNS occur, what were the handshake timings, TLS outcome, and application response code? If DNS does not appear in the capture, check caches, capture interfaces, or resolvers before concluding no resolution took place. PCAP files may contain internal information or sensitive data; collect, share, and store them strictly within authorized boundaries.

**Stage exit criterion:** explain one successful access and one failed access using packet, DNS, routing, or log evidence rather than guessing from browser error messages.

## 4. Stage 2 — Addressing, Routing, and Network Segmentation

### 4.1. Network Zones and Trust Boundaries

Subnets and VLANs organize systems, shrink Layer 2 broadcast domains, and create policy enforcement points. However, **merely creating VLANs does not automatically block all inter-VLAN traffic**: routers, Layer 3 switches, firewalls, ACLs, or equivalent mechanisms must enforce boundaries when traffic is routed.

A lab might use four zones:

| Zone | Sample IP Range | Assets | Expected Exposure |
|---|---|---|---|
| User | 10.10.10.0/24 | Admin/user machines | Reach only granted applications and services |
| App | 10.10.20.0/24 | Web/API, 10.10.20.10 | Accept only required connections from users/gateways |
| Data | 10.10.30.0/24 | Database, 10.10.30.10 | Accept connections only from authorized services |
| Management | 10.10.40.0/24 | Internal DNS, logs, management | Only defined operational roles and flows |

**North–south traffic** usually refers to flows crossing an external boundary such as Internet ↔ data center. **East–west traffic** usually refers to internal communication among hosts or workloads. An intrusion often pivots from the initial entry point into east–west lateral movement, which is why defending only the Internet perimeter is insufficient.

### 4.2. Draw Diagrams Before Writing Rules

~~~mermaid
flowchart LR
    U["User 10.10.10.0/24"] -->|"HTTPS 443"| F["Firewall / ACL"]
    F --> A["App 10.10.20.10"]
    A -->|"DB 5432"| D["Data 10.10.30.10"]
    A -->|"DNS 53"| M["Resolver 10.10.40.53"]
    A -.->|"Telemetry"| L["Logs / monitoring"]
    U -.->|"Direct access forbidden"| D
~~~

Distinguish **network addressing** (CIDR, routes, subnets), **enforcement location** (gateway, host firewall, security group, network policy), and **allow decision**. A diagram showing lines without naming services and enforcement points is insufficient for auditing policy.

## 5. Stage 3 — Firewalls, ACLs, and Least-Privilege Access Policies

Firewalls filter traffic using criteria such as IP, protocol, port, and session state; advanced solutions also inspect application context, identity, or observable payloads. ACLs are typically rule lists applied at a network point. **Stateful firewalls** track connection state to permit return flows; **stateless filters** evaluate every packet individually against rules, often requiring bidirectional rules.

Before configuring, build a **flow matrix**: each row should specify subject, destination, port, business justification, enforcement point, and verification method.

| Source | Destination | Service | Decision | Rationale |
|---|---|---|---|---|
| Authorized users | App gateway | TCP/443 | Allow | Access application interface |
| App service | Database | TCP/5432 | Allow | Query application data |
| App service | Internal DNS | UDP/TCP 53 | Allow | Managed name resolution |
| User | Database | TCP/5432 | Deny | No direct data access |
| All other sources | Internal zones | All other ports | Deny by design | Reduce attack surface |

Example **pseudo-policy** expressing intent; not vendor-executable syntax:

~~~text
ALLOW src=user-authorized     dst=app-gateway      proto=tcp dst_port=443
ALLOW src=app-service         dst=db-10.10.30.10  proto=tcp dst_port=5432
ALLOW src=app-service         dst=dns-10.10.40.53 proto=udp,tcp dst_port=53
DENY  src=user-zone           dst=data-zone        proto=any
DENY  src=any                 dst=internal         proto=any   # default policy
~~~

In real systems, IP/port rules are only a **path-restriction layer**. Labels like `user-authorized` or `app-service` must be backed by access boundaries, workload identities, authentication mechanisms, or appropriate policy objects; naming a rule does not make the firewall verify identity.

Key distinctions:

- **NAT** translates addresses/ports in network flows; NAT itself does not replace access control or authentication.
- **WAF** inspects web request patterns at the application layer; a WAF does not replace segmentation policies or business authorization.
- **Inbound and egress filtering:** blocking external sources is not enough if a compromised machine can still exfiltrate data freely to the Internet.
- **Default deny** is a rule-design discipline; inventory essential flows—including DNS, time sync, certificates, health checks, and monitoring—to avoid breaking operations.

**Stage exit criterion:** test one permitted flow and one blocked flow, locate the exact enforcement point, and prove it from logs or packet captures. For deny rules, test both direct connection attempts and paths routed through intermediate zones.

## 6. Stage 4 — Secure Channels and Connection Authentication

### 6.1. TLS, VPNs, and Application Permissions Are Separate Concerns

| Mechanism | Primary Protection | What It Does Not Guarantee Alone |
|---|---|---|
| TLS (e.g., HTTPS) | Channel confidentiality and integrity client ↔ server; server auth via cert | Which privileges the user holds inside the app |
| mTLS | Mutual endpoint authentication via certificates | Exact business permissions for each request |
| VPN (e.g., IPsec or WireGuard) | Encrypted tunnel between participating endpoints/devices | That every app on the VPN network is secure or authorized |
| 802.1X/EAP with identity system | Controls device/user admission onto wired or Wi-Fi networks | That every subsequent connection is least-privileged |
| MFA and app authentication | Raises assurance of who is logging in | That the device and network are completely secure |

A traditional VPN can drop remote devices into a fairly broad network scope. Secure design must weigh **split tunnel vs. full tunnel**, DNS routing, device policies, MFA, allowed subnets, and session logging. Depending on requirements, per-application access via ZTNA can shrink the network footprint visible to users.

When using TLS, verify hostname matching, trust chains, expiration, modern protocol/cipher settings, and key management. **Transport encryption does not replace user authentication, permission checks, or endpoint protection.**

### 6.2. Design Exercise

Two groups—employees and contractors—must use the same HTTPS portal, yet only admin staff may enter the operations interface. Explicitly describe:

1. Where identity authentication and MFA occur.
2. How traffic channels are protected (TLS; VPN/ZTNA if applicable).
3. Where role-based application authorization is enforced.
4. How sessions are revoked when contracts end, permissions change, or devices fall out of compliance.

A valid answer shows that **network reachability** and **permission to perform actions** are two separate decisions.

## 7. Stage 5 — IDS/IPS, Telemetry, and Incident Response

**IDS** generates detection signals and alerts; **IPS** can intervene to block traffic based on policy and placement. IDS/IPS can recognize known signatures, anomalous patterns, or policy violations, yet cannot guarantee catching every attack—especially when payloads are encrypted or sensors lack visibility into the flow.

| Observation Source | Example Data | Used to Answer |
|---|---|---|
| Firewall / ACL | Allow/deny, addresses, ports, rules, timestamps | Where was a flow blocked? |
| Flow logs / NetFlow equivalents | Source/destination, ports, bytes, duration | Is there lateral movement or unusual data transfer? |
| DNS resolver | Queried domain, answer, client host, time | Which host contacted unfamiliar domains or failed repeatedly? |
| IDS / IPS | Signatures, severity, traffic direction | Are there exploitation or network scanning indicators? |
| Identity / IdP / ZTNA | Logins, MFA, posture, policy decisions | Who was granted access, and in what context? |
| Endpoints and apps | Process events, auth failures, requests | Does host activity match network events? |

Define a testable detection hypothesis, such as: *"A host in the User zone attempts to open direct TCP connections to multiple IPs in the Data zone within a short interval."* Signals include distinct destination count, deny events, device identity, and endpoint events. Establish triage criteria before declaring an incident: legitimate inventory scans can trigger **false positives**, while missing sensors or encrypted traffic can produce **false negatives**.

Basic response sequence: **detect → verify context → scope → contain appropriately → remediate → recover → lessons learned**. Synchronize clocks and retain logs under data protection policies so events can be correlated. Avoid automatically isolating hosts solely on a single unassessed alert.

**Stage exit criterion:** construct a timeline from at least two log sources for a simulated event, highlighting supporting evidence and remaining uncertainties.

## 8. Stage 6 — Securing DNS, Wireless Networks, and Cloud Infrastructure

### 8.1. DNS: A Routing Layer That Needs Protection

DNS binds service names to connection targets and typically precedes application requests. Risks to understand include misconfigured resolvers, spoofed answers, malicious domains, query leakage, and uncontrolled DNS channels.

- **DNSSEC** validates authenticity and integrity of signed DNS data along a trust chain; it does not encrypt queries.
- **DoT/DoH** encrypts DNS exchanges between client and compatible resolver; encryption itself does not prove a domain is safe.
- **Organization-managed resolvers** can apply domain filtering, controlled logging, internal split-horizon zoning, and alerting; policies must handle devices using custom resolvers or unauthorized encrypted DNS.

Experiment: query an internal name and a nonexistent name, then compare DNS logs with application traffic. Distinguish **the resolver returning an answer** from **whether connecting to the destination IP is permitted**.

### 8.2. Wi-Fi: Boundaries Start Before IP

Wireless networks carry risks such as rogue access points, weak authentication configs, overly shared passphrases, and guest networks seeing internal systems. Prefer security matched to device capabilities, such as WPA3-Enterprise and 802.1X where supported; transition environments may need managed compatibility modes. Isolate guest/IoT networks from employee networks, restrict access by role, and monitor for unauthorized APs. **Hiding SSIDs or filtering solely by MAC address is not a reliable authentication layer.**

Required output: a mapping table of device/user type → authentication mechanism → assigned VLAN/segment → reachable targets → event logging approach.

### 8.3. Cloud and Dynamic Workloads

In the cloud, subnets, route tables, security groups, network ACLs, private endpoints, load balancers, and flow logs replace or supplement physical appliances; **stateful/stateless semantics differ by provider**. For instance, in AWS, security groups are typically stateful whereas network ACLs are stateless; do not generalize that rule blindly to every cloud product.

Designs must address public exposure, private connectivity, admin rights, egress, keys/secrets, and service permissions. In Kubernetes, NetworkPolicy takes effect only when supported by the enforcing network plugin; NetworkPolicy itself does not replace service-to-service authentication, RBAC, or secret management.

**Conversion exercise:** take the User → App → Data architecture from Section 4 and map a logical cloud virtual network diagram; place App behind an appropriate ingress layer, Data in a private zone, restrict sources reaching Data, enable flow logs, and identify which component enforces each rule.

## 9. Stage 7 — Threat Modeling Along Data Flows

Rather than starting with a list of security products, start from **assets needing protection**: customer data, credentials, service secrets, operational availability, or management hosts. Draw a data flow diagram, mark trust zones, and note where subjects change. For each path, ask who can spoof sources, tamper with messages, view data, or pivot after compromising one machine.

Using STRIDE as a prompting framework:

| Threat | Lab Scenario | Related Controls | Evidence to Verify |
|---|---|---|---|
| Spoofing | Login using stolen identity | MFA, app authentication, mTLS for services | IdP logs, certificates, policy decisions |
| Tampering | Interfering with data in transit | TLS, key protection, integrity checks | Handshake outcomes, certificate error logs |
| Repudiation | Admin actions lacking audit trail | Audit logs bound to identity and timestamp | Operation trace logs |
| Information disclosure | User directly reaches Data zone | Segmentation, authorization, encryption | Deny rules, DB and app logs |
| Denial of service | Traffic floods gateway | Rate limiting, redundant design, investigation | Load metrics, edge logs |
| Elevation of privilege | Compromised App reaches admin resources | Least privilege, east–west controls, workload identity | Denied flows, identity events |

STRIDE prompts questions, yet **is not an automated rule generator**. Determine realistic attack paths, impact, likelihood, existing controls, residual risk, and owners. In particular, analyze an **assumed-breach scenario**: which machines can a compromised host scan and connect to, using what privileges, and leaving what trail?

**Stage exit criterion:** describe at least one complete attack chain showing entry point → privileges gained → lateral movement or data access → how each segment is detected or blocked.

## 10. Stage 8 — From Zone-Based Defense to Zero Trust Architecture

### 10.1. Core Ideas

Zero Trust is a design approach where **no implicit trust is granted merely because a subject sits on the internal network or has passed through a VPN**. Before granting resource access, the system evaluates identity, device posture, context, policy, and resource sensitivity; it grants only required privileges and keeps collecting signals to adjust or revoke access. These core ideas align with the Zero Trust Architecture model in NIST SP 800-207.

Three operational goals:

1. **Verify explicitly:** authenticate subjects and relevant signals rather than relying solely on IP location.
2. **Least-privilege access:** grant minimal access scoped by resource, action, and required duration.
3. **Assume breach:** design so a compromised host or identity does not open a ready path to the entire system.

Zero Trust **is not a single product, a new VPN, a stronger firewall, or deleting all network layers**. It requires connected identity, enforcement, policy, monitoring, and operational mechanisms.

### 10.2. Components in an Access Decision

| Component | Role in Architecture |
|---|---|
| Identity Provider (IdP), MFA | Authenticates users/services and provides session signals |
| Device posture / endpoint security | Evaluates whether a device is managed, patched, protected, or showing risk signals |
| Policy Engine / Policy Decision Point (PDP) | Decides allow, deny, or step-up conditions according to policy |
| Policy Enforcement Point (PEP) | Enforces decisions at access gateways, proxies, hosts, service meshes, or control points |
| Application authorization / workload identity | Verifies action permissions and service identities at the resource level |
| Telemetry, SIEM, audit | Supplies evidence for monitoring, investigation, and adjusting decisions |

~~~mermaid
flowchart LR
    U["User / service"] -->|"Requests resource"| PEP["PEP: enforcement point"]
    PEP -->|"Requests decision"| PDP["PDP: policy"]
    ID["IdP / MFA"] --> PDP
    DEV["Device signals"] --> PDP
    RISK["Risk and resource sensitivity"] --> PDP
    PDP -->|"Conditional allow"| PEP
    PDP -->|"Deny"| STOP["Access denied"]
    PEP -->|"Authorized flow"| APP["Application / API"]
    PEP -.-> LOG["Monitoring / audit"]
    APP -.-> LOG
~~~

This is a **logical diagram**. In real systems, multiple functions may be bundled in one product or distributed across layers. Re-evaluating access conditions can occur per session, event, risk shift, or policy; it does not imply every packet calls the PDP.

### 10.3. Applying to the User → App → Data Architecture

Suppose employees use managed devices to view reports, while contractors may only view a support portal. The App processes data through a database in a private zone.

| Subject / Request | Conditions | Desired Decision | Enforcement Point |
|---|---|---|---|
| Employee views report | Valid identity, MFA, compliant device posture, matching role | Permit HTTPS session to reporting app | ZTNA/gateway and application |
| Contractor opens support page | Valid identity, MFA, and active contract scope | Permit support resources only | Gateway and application |
| Any User toward Database | No business reason for direct DB access | Deny TCP/5432 from User zone | Segmentation firewall / cloud policy |
| App service toward Database | Valid workload identity, approved service flow, DB permissions | Permit specific connection and operations | Network policy, mTLS where appropriate, DB authorization |
| Device flagged high risk | Failed posture or verified critical alert | Require remediation, restrict, or revoke session per policy | PDP/PEP and session management |

A valid access follows this decision chain:

1. The user requests a resource; the PEP forces traffic through the control point.
2. The IdP and device mechanisms supply signals to the PDP; the PDP evaluates policy by resource and context.
3. If valid, the PEP opens a path to **that specific application**; the application still verifies feature and data permissions.
4. The App calls the DB using a limited service identity; the network path opens solely from App to DB.
5. Systems log decisions, accesses, and anomalies. When user privileges are revoked or risk shifts, session management and enforcement must reflect the change.

**Test denial cases too:** missing MFA, non-compliant device, mismatched app role, User attempting direct DB access, or App connecting on wrong ports. Without negative testing, there is no proof least privilege is enforced.

### 10.4. Phased Migration

A system currently running VPNs, subnets, and firewalls need not replace everything at once. A realistic sequence is: **inventory existing assets and flows → standardize identity and MFA → tighten network/app permissions → place PEPs in front of critical resources → authenticate workloads → add posture signals and monitoring → measure, tune, and expand scope**. Each step needs policy owners, failure handling for access decisions, and rollback plans to protect critical systems.

## 11. Capstone Project: Protecting a Three-Tier Application

Build an isolated test lab containing User, App, Data, and Management zones. Use VMs, containers, and appropriate network controls; exercise sequence matters more than product choice.

| Milestone | Implementation Task | Submission Evidence / Pass Criteria |
|---|---|---|
| A. Observation | Generate an HTTPS request; inspect DNS, routes, TCP/QUIC, and TLS | Annotated packet capture or flow log identifying an injected fault |
| B. Segmentation | Separate User/App/Data/Management; draw flow diagram | Prove User has no open route to Data |
| C. Rules | Allow only needed User → App and App → DB; set explicit egress | Rule matrix, logged allow and deny tests |
| D. Channel & identity | Protect HTTPS, add user auth and appropriate remote access | Test invalid certificate, low privilege, and valid session |
| E. Detection | Enable firewall/DNS/identity logs, trigger scan or unauthorized probe in lab | Event timeline distinguishing alerts from incidents |
| F. Extended surfaces | Separate guest Wi-Fi or simulate cloud controls | Segment/identity/target matrix and verification logs |
| G. Threat model | Pick a critical asset, trace attack from compromised User machine | Trust boundary diagram, threat table, and residual risk |
| H. Zero Trust | Place PEP, identity/posture checks, app authorization, and App → DB limits | Test grant, deny, revocation, and lateral movement |

A concise yet evidence-complete submission includes: **architecture diagram, permitted flow table, access policies, test screenshots/outputs, monitoring timeline, threat model, and revocation workflow**. Commercial products are unnecessary to grasp the logic, yet clearly mark which parts are *simulated* versus *genuinely enforced*.

## 12. Mistakes to Catch Early

| Misconception | Right Way to Verify |
|---|---|
| "Same VPN or VLAN means trusted." | Check identity, device posture, resource scope, and deny policies. |
| "TLS means everything afterward is safe." | Verify certificates, user permissions, API controls, and endpoints. |
| "IDS is enabled so we see every attack." | Check sensor placement, encrypted traffic, complementary logs, and false negatives. |
| "NAT or private IPs replace firewalls." | Inspect enforced rules and internal east–west connectivity. |
| "Zero Trust just means buying ZTNA." | Verify every resource has policies, enforcement points, revocation, and logs. |
| "Allow rule on port 443 grants sufficient access." | Test whether the user holds app permissions and whether services need extra auth. |
| "Only testing that connections succeed." | Include **unauthorized** test cases and deny evidence. |

## 13. Pre-Specialization Self-Check

Explain the following scenarios yourself, backed by diagrams or test traces:

1. DNS returns the right IP, yet the client still times out accessing HTTPS. State the diagnostic order across routing, firewalls, TCP/QUIC, TLS, and application.
2. Users cannot connect directly to the DB, yet the App is exploited. Which controls restrict the App from over-reaching into the DB or Management network?
3. Why can an MFA-authenticated VPN still expose excessive resources without segmentation and application policies?
4. A firewall logs continuous denies toward the DB. What data distinguishes a misconfigured app, a valid inventory check, and suspicious scanning?
5. When an employee identity is disabled mid-session, which components must coordinate to restrict or revoke already-issued access?

If you can answer these via **packet flow → control boundary → identity and policy → observable evidence**, you have the foundation to dive deep into firewall configuration, VPNs, IDS/IPS, DNS security, Wi-Fi, cloud network security, and real-world Zero Trust design.

## 14. Reference Standards for Deeper Study

- **NIST SP 800-207 — Zero Trust Architecture:** architectural concepts, policy decision/enforcement, and Zero Trust approaches.
- **RFC 8200 — IPv6 Specification:** IPv6 packet structure and processing.
- **RFC 8446 — TLS 1.3:** handshake mechanics and transport channel protection.
- **RFC 4301 — Security Architecture for the Internet Protocol:** architectural basis of IPsec.
- **Wireshark and tcpdump documentation:** protocol identification and packet trace analysis.

Standards serve as anchors for underlying principles; when deploying on a specific OS, cloud, or appliance, always cross-check documentation for the exact version in use.
