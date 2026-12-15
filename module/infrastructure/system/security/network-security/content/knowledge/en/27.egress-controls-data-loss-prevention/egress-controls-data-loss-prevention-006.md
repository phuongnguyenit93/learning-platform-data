# Outbound Port and Protocol Controls: Designing Egress Filtering Tied to Data Loss Prevention

An application server only needs to call a payment service over HTTPS, query an internal DNS resolver, and send logs to a collector. If the firewall allows **all outbound TCP/UDP to all addresses**, a compromised process can communicate with many destinations unrelated to operations. Yet even when an organization opens only **TCP/443**, data can still be transferred outward over a **permitted HTTPS connection to an untrusted destination**. Therefore, controlling outbound ports and protocols is an important step to **reduce the attack surface and limit unnecessary communication channels**, but it cannot replace controlling **destinations, identities, behaviors, and data**.

**Egress traffic** is traffic leaving a defined boundary: process → host, Pod → namespace/network, subnet → VPC, VPC → Internet, or corporate network → partner. **Egress controls** set conditions for outbound flows: who initiates, to where, using which **transport protocol/port**, through which gateway, and whether it complies with policy. **Data Loss Prevention (DLP)** aims to detect/prevent unauthorized transmission of sensitive data; port control is only **one layer** in this strategy.

In the **SECURITY_NETWORK_SECURITY** module, this topic belongs to the **Egress Controls and Data Loss Prevention** chapter. It connects with firewalls, segmentation, VPNs, IDS/IPS, DNS, TLS/mTLS, wireless/container/Kubernetes/cloud security, and Zero Trust. Exercises focus on **defining allowed flows, designing least-privilege outbound policies, checking exception paths, and assessing impact before blocking**. Example IPs, domains, policies, and logs are hypothetical for learning; never alter production firewalls or send traffic to destinations outside your administrative authority.

> **Principle:** "Opening TCP/443" does not equal "allowing access only to trusted services," "blocking UDP/53" does not mean "no DNS resolution paths remain," and "traffic rejected by a firewall" does not prove data has not leaked through another channel. Secure egress decisions must bind **source → destination → protocol/port → purpose → identity → monitoring**.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **ingress/egress by observation boundary**, connection direction, and return packet paths.
2. Understand **TCP, UDP, ICMP/ICMPv6, IP protocol numbers, source/destination ports**, and application protocols running above them.
3. Analyze differences between **stateful firewalls/SGs** and **stateless NACLs**, including **ephemeral return ports**.
4. Design allowlists for **source, destination, transport protocol, destination port**, accounting for NAT, proxies, and IPv4/IPv6.
5. Identify **DNS UDP/TCP 53, DoT, DoH, QUIC/HTTP/3, SSH, SMTP, NTP, dynamic port mechanisms**, and risks of port-only policies.
6. Explain **why allowing TCP/443 to 0.0.0.0/0 is not a strong enough DLP control**.
7. Combine **egress gateways/proxies, authenticated access, FQDN/HTTP-aware controls, firewalls, DNS governance, and DLP** by trust boundary.
8. Apply designs across **host firewalls, cloud security groups/NACLs, Kubernetes NetworkPolicy/CNI, containers, hybrid/VPN, and service meshes**.
9. Design **telemetry, policy-as-code, exception lifecycles, rollout/rollback**, and avoid disrupting DNS, PKI, monitoring, or business connections.
10. Execute **authorized lab evaluations, case studies, and ALLOW/DENY matrices**, distinguishing intentional policy blocks from application or routing errors.

## 2. Defining the boundary before saying "outbound"

A packet can be **egress** at one boundary yet become **ingress** at the next boundary:

~~~text
Application / Pod A
       |
       | EGRESS from Pod A
       v
Node / Host
       |
       | EGRESS from host
       v
Subnet / VPC egress gateway
       |
       | EGRESS from VPC
       v
Internet / Partner network
       |
       | INGRESS to destination
       v
External service
~~~

Therefore, a phrase like **"open outbound 443"** is unclear without stating **which source, which firewall, which destination CIDR, and which return path**. You must also distinguish:

- **Network egress**: packets leaving a network namespace/subnet/zone per policy.
- **Application egress**: an application actively connecting to an API, DNS, message broker, or database.
- **Data egress**: data leaving a control domain/security boundary; may occur within a valid network flow.
- **Cross-zone/tenant egress**: data or traffic crossing a trust boundary even within the same cloud/cluster.

### Three examples

| Flow | Meaningful boundary | Control objective |
|---|---|---|
| API → DB in same VPC | App subnet → DB subnet | Only API can call DB on approved port |
| Pod → Internet via NAT | Pod/CNI → node/VPC → public egress | Only right workloads reach vetted destinations |
| Employee uploads file to SaaS | Endpoint → gateway → SaaS tenant | No confidential data leaks even over valid HTTPS |

**Do not assume traffic within the same subnet or cloud needs no policy.** A compromised workload can abuse east–west traffic to move laterally or move data to unauthorized services.

## 3. Flow inventory is the input to every egress policy

Before writing rules, know **what the application actually needs to call**.

| Inventory field | Question |
|---|---|
| **Source identity** | Which workload/process/Pod/ServiceAccount/user initiates? |
| **Source network** | Which host, subnet, namespace, VPC, VPN zone, IPv4/IPv6? |
| **Destination identity** | Which service owner, partner, SaaS tenant, gateway, or resolver? |
| **Destination address** | Specific IP/CIDR/FQDN/Service; does it change due to DNS/CDN/NAT? |
| **Transport protocol** | TCP, UDP, ICMP/ICMPv6, GRE, or another protocol? |
| **Destination port** | TCP/443, UDP/53, TCP/5432, multiple dynamic ports? |
| **Application protocol** | HTTPS, gRPC, DNS, SSH, SMTP, DB, NTP, QUIC? |
| **Direction/return path** | Who initiates, and which boundaries do return packets cross? |
| **Data classification** | Public, internal, confidential, or regulated data? |
| **Required authentication** | mTLS, API token, OAuth audience, service identity, DB auth? |
| **Business purpose** | Why must the flow run; who owns it? |
| **Telemetry/acceptance** | Logs, ALLOW/DENY tests, SLOs, expiry, and rollback? |

### Sample approved flow table

| ID | Source | Destination | Protocol/port | Decision |
|---|---|---|---|---|
| **F01** | app/catalog | payment API via egress gateway | HTTPS TCP/443 | ALLOW by destination and identity |
| **F02** | app/catalog | corporate resolver | DNS UDP/TCP 53 | ALLOW via approved resolver |
| **F03** | app/catalog | log collector | TCP/4317 or collector-configured port | ALLOW with mTLS/auth |
| **F04** | app/catalog | any public IP TCP/443 | Not in catalog | DENY by design |
| **F05** | app/catalog | public SMTP TCP/25 | No business need | DENY |
| **F06** | monitoring-agent | approved NTP server UDP/123 | Per architecture | ALLOW if genuinely needed |
| **F07** | test/sandbox | production DB TCP/5432 | No business need | DENY |

Names and port numbers here are **illustrative**; an OTLP collector may use another protocol/port depending on configuration. If the system uses host NTP rather than Pod-direct NTP, do not add a Pod→Internet UDP/123 rule.

## 4. TCP, UDP, and ICMP are not one shared port group

**TCP** and **UDP** have separate port namespaces. **ICMP/ICMPv6 do not use TCP/UDP source/destination ports**; they use type/code. Other protocols (such as ESP/AH or GRE in some infrastructures) have their own representations.

| L4/protocol | Has source/destination ports? | Examples |
|---|---|---|
| **TCP** | Yes: 16-bit port per side | HTTPS, SSH, SMTP, TCP DNS, databases |
| **UDP** | Yes: 16-bit port per side | UDP DNS, NTP, QUIC, many real-time protocols |
| **ICMPv4** | No | Echo, destination unreachable, fragmentation needed |
| **ICMPv6** | No | Packet Too Big, Neighbor Discovery, Router Advertisement per network |
| **ESP/AH, GRE** | Not under TCP/UDP port model | Tunnels/protocols per architecture |

**TCP/443 and UDP/443 are not the same firewall rule in terms of protocol.** Many modern applications can use HTTPS over **TCP/443** or HTTP/3 over **QUIC on UDP/443**, depending on client/server/network path.

### Port is an indicator, not proof of protocol

A server can serve **HTTP on TCP/8080**, **SSH on TCP/2222**, or a custom application on TCP/443. Therefore:

1. Allowing TCP/443 **does not prove the payload is definitely HTTPS**.
2. Observing a **TLS ClientHello/SNI** does not by itself prove the target API belongs to the right org/tenant.
3. Blocking TCP/25 does not reliably block all email sending if an app uses an **HTTPS API** to an email service.
4. Blocking DNS UDP/53 does not completely block **DoH over HTTPS** or allowed proxies without another control layer.

## 5. Source port and destination port of a connection

Suppose internal application `10.20.20.10:53124` connects to API `198.51.100.20:443`:

~~~text
Outbound TCP request:
  SRC 10.20.20.10:53124
  DST 198.51.100.20:443

Inbound TCP response:
  SRC 198.51.100.20:443
  DST 10.20.20.10:53124
~~~

**198.51.100.0/24 is a documentation IP range**, not a real payment endpoint. Port **53124** illustrates an ephemeral source port chosen by the OS/runtime.

### Why are rules easily misconfigured?

- Outbound rules must check **destination service port 443** on requests.
- Responses heading back to the source typically carry **destination ephemeral port 53124**, not destination 443.
- **Stateful firewalls** with connection tracking normally permit responses matching an allowed session.
- **Stateless ACLs** must explicitly account for the return direction at the specific boundary.
- NAT/proxies can alter **source IP/source port** at the exit point; investigating requires pre- and post-translation 5-tuples.

### Ephemeral ranges vary

There is no single global ephemeral port range fitting every OS/container/NAT. Ranges can be affected by kernel settings, app source-port binding, NAT gateways, load balancers, or firewalls. **Do not hardcode "49152–65535" as a universal rule for all environments**, nor open all inbound ports if a proper stateful mechanism exists.

## 6. Stateful egress firewalls and stateless ACLs

### Stateful

When a **stateful** firewall permits outbound TCP/443 to an approved destination, it automatically accepts **responses belonging to the tracked connection**. This does not mean an external server can initiate an arbitrary new connection back to the workload.

~~~text
Stateful:
  OUT: app:53124 -> payment:443 = ALLOW
  RETURN: payment:443 -> app:53124
          = allowed as established related flow

  NEW unsolicited inbound: payment:443 -> app:22
          = evaluated separately / DENY if not allowed
~~~

### Stateless

A **stateless** ACL evaluates packets per direction:

~~~text
OUTBOUND app subnet:
  ALLOW app CIDR -> payment CIDR TCP dst 443

INBOUND app subnet:
  ALLOW payment CIDR -> app CIDR TCP dst ephemeral range

The actual return route must match the policies
on every applicable boundary.
~~~

This bidirectional model is **purely explanatory**. Rule details include priority, CIDRs, source/destination matching, network interfaces, and provider-specific limits.

### Distinguishing common platforms

| Policy type | Key behavior |
|---|---|
| **AWS Security Group** | Stateful; allows return traffic for valid connections per connection-tracking semantics |
| **AWS VPC Network ACL** | Stateless, ordered rules; must account for inbound/outbound and ephemeral returns |
| **Azure NSG** | Has stateful flow tracking; do not interpret like AWS NACL |
| **Google Cloud VPC firewall rules** | Stateful within firewall connection-tracking model; ordering/targets differ from AWS |
| **Kubernetes NetworkPolicy** | CNI enforces L3/L4 policy, typically allowing responses of permitted connections per semantics |
| **Host firewall** | Depends on nftables/iptables/Windows Firewall/ruleset and actual connection tracking |

**Do not copy a stateless NACL ephemeral return list to every firewall type.** The key is evaluating **effective policy, direction, protocol, and connection state** accurately for the product in use.

## 7. Destination allowlists: right port to the wrong destination must still be denied

A broad rule like:

~~~text
ALLOW source app subnet
TO any IPv4 destination (0.0.0.0/0)
TCP destination port 443
~~~

allows an application to initiate arbitrary HTTPS or TCP on port 443 to countless destinations, including unlisted services. It **may be needed during a controlled transition phase**, yet is not the target DLP policy for sensitive workloads.

### Tighter model

~~~text
ALLOW catalog -> approved payment gateway/service
  protocol TCP
  port 443
  service identity / origin validation required

ALLOW catalog -> approved DNS resolver
  UDP/53 and TCP/53 where required

ALLOW catalog -> approved telemetry collector
  exact protocol/port according to deployment

DENY other destinations by default
  with logging and exception workflow
~~~

### How can "approved destination" be defined?

| Identification method | Strengths | Limitations |
|---|---|---|
| **Static IP/CIDR** | Simple at L3/L4 | IPs/CDNs/NATs change; shared hosting IPs host many tenants |
| **FQDN-aware egress policy** | Tied to service name per supported mechanism | DNS caching, CDNs, IP sharing, SNI/hostname trust |
| **HTTP-aware proxy** | Can check method, Host, URL/headers per policy | TLS termination, privacy, protocol coverage |
| **Service identity/mTLS** | Verifies cryptographic peer/service identity | Needs PKI, issuance, policy; does not know object data |
| **Private endpoint/service connect** | Can avoid public Internet and restrict routes | Does not authenticate user/workload permissions by itself |
| **SaaS tenant-aware controls** | Distinguishes corporate vs personal tenants when supported | Needs product integration, identity/session, data scope |

**Do not treat "destination has a valid certificate" as an authorized destination.** A certificate indicates identity under a trust policy; authorization must confirm the **exact service/tenant/path** approved by the organization.

## 8. Default deny and minimal exceptions

A common strategy is **default deny outbound** for thoroughly inventoried workloads/network zones, then allowing only necessary flows.

### Steps before enabling

1. Inventory **source workloads and owners**.
2. Identify where **DNS, PKI/CRL/OCSP (if used), NTP, metadata/identity, logging, monitoring, and update services** go.
3. Assess **impact on applications and HA/DR paths** when a destination is blocked.
4. Account for **stateful/stateless return paths** and policy enforcement scopes.
5. Stage-test with **positive + negative test cases**.
6. Time-bound **temporary exceptions** with owner, ticket, expiry, and rollback.
7. Measure **DENYs and SLOs** post-rollout; open more only when need is proven.

### Avoid two extremes

- **Network-wide allow-any** reduces initial breakage yet increases lateral movement/exfiltration risk.
- **Uninventoried deny-all** can break DNS, certificate validation, system updates, monitoring, auth/PKI, or business transactions.

**Least privilege means intentional, evidence-backed allows**, not "blocking everything as fast as possible."

## 9. Catalog of common outbound protocols

| Common protocol/port | Purpose | Design rules |
|---|---|---|
| **TCP/443** | HTTPS, many APIs, SaaS, gRPC over TLS | Restrict destination/identity; do not trust all 443 |
| **UDP/443** | HTTP/3/QUIC and other apps | Verify real need; proxy/inspection support |
| **TCP/80** | HTTP, redirects, some repositories/health | Avoid sending sensitive plaintext unless approved |
| **UDP/53, TCP/53** | Traditional DNS | Approved resolvers only; check NodeLocal/managed DNS |
| **TCP/853** | Common DNS over TLS | Resolver policy; do not trust all 853 |
| **UDP/853** | Common DNS over QUIC | Verify need and actual protocol classification |
| **UDP/123** | NTP | Approved time sources; may be host-managed |
| **TCP/22** | SSH/SFTP | JIT/approved hosts, keys, and session audit |
| **TCP/25/465/587** | SMTP/SMTPS/submission per config | Approved mail relays only; auth/mTLS when needed |
| **TCP/5432** | Common PostgreSQL default | Approved DBs only, database authentication |
| **TCP/6379** | Common Redis | Private brokers/caches only, proper TLS/auth |
| **TCP/3389** | Common RDP default | Controlled admin only, never arbitrary Internet |
| **TCP/4317, 4318** | OTLP gRPC/HTTP convention | Approved collectors only, TLS/mTLS |
| **ICMP/ICMPv6** | Network control/diagnostics/PMTUD | Filter by type/code; never block all mechanically |

Ports are **common conventions, not guarantees that every application uses that exact port**. Never allow a service **just because the port number looks reasonable**, nor block an essential protocol simply because it is not TCP/UDP.

## 10. TCP/443 does not mean "safe because of TLS"

TLS protects **a connection between identified endpoints**, yet does not state whether data is permitted to leave the organization.

~~~text
App with confidential data
     |
     | TLS to external.example.test:443
     v
Public HTTPS endpoint

Network firewall:
  TCP/443 permitted to 0.0.0.0/0

Result:
  Connection may be allowed even if external
  destination is NOT approved for that data.
~~~

### Three non-interchangeable layers

1. **Transport permission:** which addresses are permitted on TCP/443?
2. **Peer authentication:** does the destination match the expected certificate/SAN/service identity?
3. **Data authorization:** is the workload permitted to send that **specific data type** to that service/tenant/recipient?

With only layers 1 and 2, an external destination **with completely valid TLS** can still receive unauthorized data. DLP needs **classification, destination/tenant policies, authorized content/metadata inspection, endpoint/app controls, and auditing**.

### Do not rely solely on SNI

SNI does not always represent **HTTP Host, URL path, tenant, or user identity**; some protocols/deployments also encrypt handshake info. When using proxy/FQDN filters, account for **DNS resolution, SNI/Host consistency, CDN/shared IPs, TLS handshakes, and protocol detection**, rather than treating a domain string in a packet as sufficient authentication.

## 11. Decisions by port vs application protocol

~~~text
           Packet leaves workload
                    |
                    v
       L3/L4: Source/dest IP, TCP/UDP/port
                    |
              ALLOW by port?
               /          \
             No           Yes
             |             |
           DENY     Is destination approved?
                          /        \
                         No        Yes
                         |          |
                        DENY    Protocol identity /
                                app policy / DLP
                                      |
                              ALLOW / DENY / REVIEW
~~~

This model illustrates **separate decisions**, not a requirement for every firewall to perform every step. An L3/L4 ACL normally lacks **HTTP path, user, tenant, and payload classification**. An application proxy may control HTTP yet not understand **opaque TCP or unterminated end-to-end TLS**. Place the **right enforcement point**.

## 12. Detecting and governing protocol drift

**Protocol drift** occurs when an application shifts to a new protocol/port, for example:

- Browser/SDK switches from HTTP/2 on **TCP/443** to HTTP/3 on **UDP/443**.
- DNS client enables DoH/DoT, stopping UDP/53 resolver usage.
- Partner API changes ports, endpoints/CDNs, proxies, or transports.
- gRPC service moves from direct HTTP/2 to TLS through an ingress.
- Monitoring agent replaces OTLP/gRPC with OTLP/HTTP.

### Why is drift a security issue?

If policy allows only TCP/443 and a client switches to UDP/443, the service may fail or fall back depending on client behavior. If an operator immediately opens UDP/443 to **all Internet IPs** to fix it, they can inadvertently widen egress scope. Conversely, if DLP/proxies inspect only TCP/443, QUIC can create a **visibility gap** if unsupported by the product.

### Handling workflow

1. Confirm the **new protocol/port** is real and serves a business purpose.
2. Check whether **proxies, firewalls, and monitoring** support that protocol.
3. Update **destinations and scope** instead of opening ports globally.
4. Test scenarios where **clients use the new protocol, fall back, or fail when blocked**.
5. Record changes in flow inventories, IaC policies, and alert thresholds.

## 13. DNS egress: a small flow affecting the entire application

DNS is usually the **first dependency** before an application opens TCP/UDP to an API or database by hostname. If DNS is mis-blocked, the application symptom may be **failure to resolve names**, causing widespread timeouts even though the underlying TCP/443 path works.

### Traditional DNS query flow

~~~text
App/Pod:10.20.20.10:53000
      |
      | UDP/53 query
      v
Approved resolver:10.20.0.53:53
      |
      | UDP response to source ephemeral port
      v
App/Pod:10.20.20.10:53000
~~~

When DNS messages require TCP/53 or are configured for TCP, policies must account for the **exact TCP flow**. With **NodeLocal DNSCache, stub resolvers, systemd-resolved, CoreDNS, or cloud-managed DNS**, actual sources/destinations may differ from the diagram.

### Recommended DNS policies

- Define **organization-approved resolvers** and their internal/external serving capabilities.
- Allow workloads to send DNS only to required resolvers; block **unapproved resolvers** at controllable boundaries.
- Allow both **UDP/TCP** when DNS implementations/cases require it.
- Record telemetry and detect **new destinations, anomalous query rates, long hostnames, or unusual patterns** proportionately.
- Do not retain all user query strings indefinitely; they can contain **PII or internal hostnames**.
- Ensure control-plane/host DNS is not inadvertently blocked by Pod policies.

**Blocking UDP/53 to the Internet does not block all DNS paths.** Workloads can use resolvers over **HTTPS (DoH), TLS (DoT), or other channels**. Strict DNS control requires enforced resolver/proxy architectures, egress destinations, and endpoint policies.

## 14. DoH, DoT, DoQ, and the limits of port-based filtering

| Mechanism | Common transport/port | Key notes |
|---|---|---|
| **Traditional DNS** | UDP/53, TCP/53 | Queries observable at resolver per policy |
| **DNS over HTTPS (DoH)** | HTTPS usually on TCP/443; can use HTTP/3 over UDP/443 | Easily blends into other HTTPS at port level |
| **DNS over TLS (DoT)** | TCP/853 | TLS encrypts DNS payloads on the hop |
| **DNS over QUIC (DoQ)** | UDP/853 common standard | Requires protocol-aware enforcement |
| **Resolver via private API** | Provider-dependent | May use special endpoints or non-Internet paths |

A policy stating **"block UDP/53, allow TCP/443 to all IPs"** cannot claim "DNS is forced through the corporate resolver." Identify **which services/apps are permitted DoH/DoT** and deploy **FQDN/service-aware egress, endpoint/browser policies, and DNS governance** where appropriate.

### Challenges of SNI/domain-based detection

One IP/CDN can serve multiple hostnames; TLS metadata can be partially hidden, and DNS caching does not always align with HTTP traffic. A firewall seeing only **port 443** cannot reliably distinguish a **payment API** from **DoH to an out-of-policy resolver**. Do not try to solve a visibility gap by port-filtering DNS while leaving other app/proxy paths open.

## 15. QUIC and HTTP/3: why UDP/443 needs its own policy

**HTTP/3** runs over **QUIC**, typically using **UDP/443**, unlike HTTP/1.1 or HTTP/2 over conventional TCP/TLS. Clients may attempt QUIC and fall back to TCP depending on implementation, network state, and policy.

~~~text
Client
  |--- UDP/443 (QUIC/HTTP3) ---> Approved API/CDN
  |
  +--- TCP/443 (HTTPS) -------> Approved API/CDN

These are separate protocol/port flows.
Allowing one does not automatically allow the other.
~~~

### Two opposite mistakes

1. **Blocking UDP/443 and concluding "HTTPS is blocked"**: HTTPS over TCP/443 can still work.
2. **Opening UDP/443 to all IPs to fix app slowness**: can create an egress path unobserved by DLP/proxies.

### Choosing a path

- If the organization **disallows QUIC** across this boundary, block UDP/443 under approved policy and test client fallback/performance.
- If QUIC is needed, permit the **exact service/destination, protocol support, and telemetry**, never all Internet by default.
- Verify **actual protocol and TLS identity**, as UDP/443 is not a label guaranteeing payloads are valid HTTP/3.
- Note that service meshes/egress proxies/WAFs may have **different HTTP/3 support than HTTP/2**.
- Test **browsers, API SDKs, mobile clients, health checks, and fallback paths**.

**Restricting QUIC is a network architecture and experience decision**, not a default method for detecting sensitive content.

## 16. ICMP, ICMPv6, and Path MTU Discovery

A policy saying "allow only needed TCP/UDP ports, deny all ICMP" can cause hard-to-diagnose connectivity failures, especially over **VPNs, overlays, IPv6, and paths with differing MTUs**.

### Path MTU Discovery (PMTUD)

~~~text
Application sends TCP data over tunnel
               |
      Packet too large for path
               |
        Network reports problem
       ICMP Fragmentation Needed (v4)
       ICMPv6 Packet Too Big (v6)
               |
        Sender adjusts packet size
~~~

If required control feedback is wrongly blocked, applications may **connect with small packets** yet **time out on large transfers**. This is frequently mistaken for TLS, WAF, or DLP errors.

### Especially for IPv6

IPv6 uses **ICMPv6** for foundational operations: PMTUD and **Neighbor Discovery** on relevant networks. ICMPv6 cannot be treated as an optional service like an arbitrary TCP port that can be turned off at will. Firewall designs must distinguish **ICMPv6 type/code by direction and link scope**, neither opening everything globally nor blocking everything.

### Appropriate policy

1. Inventory **ICMP/ICMPv6 types required** for routing, MTU, and health checks.
2. Restrict by **type/code/source/destination/direction** where supported by products.
3. Test **small vs large payloads**, IPv4/IPv6, and approved tunnels/overlays.
4. Never use ping failure as sole proof that a TCP application is unreachable.

## 17. Protocols with dynamic ports, control, and data channels

Some applications use more than one fixed port, or have **separate control and data channels**. The classic example is FTP; RPC frameworks, some media/VoIP, database failovers, or service discovery may also involve dynamic port ranges per deployment.

### Why "opening only the control port" is sometimes not enough

~~~text
Client ---> Control connection to service
               |
               | Negotiates data endpoint
               v
Client <-----> Separate data flow / dynamic port
~~~

In **active/passive FTP**, required network paths and ports differ. A firewall with a helper/ALG or protocol-aware proxy can support some models, yet **you should not broadly open all high ports** just because application usage is unclear.

### Sound workflow

- Identify **protocol and client/server modes** per authorized deployment docs.
- Evaluate **replacing legacy protocols** with HTTPS APIs or proper SFTP/SSH.
- Define the **smallest fixed data port range** if the application allows configuration.
- Check **stateful inspection, NAT traversal, and protocol proxies** at boundaries.
- Test real operations, not merely TCP connects to the control port.
- Maintain authentication/encryption/DLP matching transferred data.

**Do not equate "dynamic ports" with "all ephemeral 1024–65535 must be open outbound to the Internet."** Evaluate each protocol and real boundary.

## 18. SMTP, SSH, remote admin, and protocols risking data leaving the network

### SMTP/email

A backend workload should not freely email arbitrary mail servers on the Internet if business logic only requires sending through a **managed mail relay**. Review:

- **SMTP submission/relay** and actual ports in use (25, 465, 587, or custom).
- Authentication, TLS, and mail provider rules.
- Data classification, recipient/domain restrictions, attachment scanning.
- Email APIs over **HTTPS TCP/443**; blocking TCP/25 is insufficient to prevent all email exfiltration.

### SSH/SFTP

SSH/SFTP can be a legitimate admin or file-transfer channel. Never allow outbound SSH to arbitrary addresses just because operations needs SFTP to one partner:

- Use **approved hosts + host key verification**, and JIT/change tickets when sensitive.
- Restrict **source identity, destination port, and data scope**.
- Monitor file transfers and access permissions by owner.
- Block **port forwarding/tunneling** if conflicting with policy, per product capability and lawful authority.

### Remote management

RDP, SSH, WinRM, or management agents can use various ports. Prefer **approved management brokers/jump hosts** and role-based policies rather than host-to-any outbound. Never grant broad network access just to reach one support host.

## 19. NAT, SNAT, proxies, and actual outbound packet paths

A workload may have a private address while behind a NAT gateway external destinations see only a shared egress IP. Firewalls at different points see **different source/destination details**.

~~~text
App Pod: 10.20.20.10:53124
       |
       | CNI/host policies
       v
Node or subnet routing
       |
       | SNAT / NAT Gateway
       v
Public source: 203.0.113.10:62010
       |
       v
External API: 198.51.100.20:443
~~~

**203.0.113.0/24 and 198.51.100.0/24 are documentation ranges.** Illustrative ports and IPs do not represent real records.

### Cases to watch

| Phenomenon | Consequence |
|---|---|
| **Source NAT** | Destination does not see Pod IP or user identity |
| **Destination NAT** | Policy may evaluate pre- or post-translation depending on dataplane |
| **Shared egress IP** | Partner allowlists for shared IPs do not distinguish internal workloads |
| **HTTP proxy** | App connects only to proxy; proxy opens connections to targets |
| **Service mesh egress gateway** | Client identity seen by backend may be the gateway identity |
| **Split-tunnel VPN** | Selected traffic bypasses the intended egress boundary |
| **Private endpoint/peering** | Data still crosses a trust zone without touching the public Internet |

**Do not use a shared public NAT IP as proof that all services behind it hold identical permissions.** Enforce permissions at **source workloads and egress gateways**, keeping audits tied to source identities.

## 20. Host, container, and namespace network egress

A process running inside a container/Pod does not mean it lacks an Internet path. Depending on container networking, node, CNI, or Docker bridge, a Pod can open outbound to hosts, nearby subnets, or public IPs **without publishing a host port**.

### Docker

- **Dockerfile `EXPOSE`** is metadata for inbound services, **not an egress firewall**.
- Omitting `docker run -p` does not mean a container cannot go outbound.
- Docker bridge, user-defined networks, **host network**, and rootless mode have differing network isolation.
- Containers attached to multiple Docker networks can bridge **multiple trust zones**.
- Outbound control may live at host firewalls, bridge filtering, proxies, or cloud boundaries; identify the **effective path**.

### Kubernetes

- **Namespaces do not automatically block egress** between Pods/namespaces.
- **Kubernetes NetworkPolicy Egress** can restrict Pod sources per CNI support.
- **Standard NetworkPolicy does not filter FQDNs/HTTP paths** without extensions.
- **HostNetwork/node traffic** and special traffic can have differing coverage by CNI.
- **Pod IPs** change across rollouts; use Pod/namespace selectors rather than hardcoding Pod IPs.
- For **dual-stack**, inspect v4/v6 policies and IP blocks separately.

### Who can alter policy?

Kubernetes RBAC/admission, Linux capabilities, container privileges, and permissions to edit cloud firewalls directly affect bypass risk. A Pod with `NET_ADMIN`/`hostNetwork` or an owner allowed to edit NetworkPolicies changes the trust model; **egress filtering is only reliable when configuration edit rights are protected**.

## 21. Kubernetes NetworkPolicy: allowing a Pod only to the right service

Suppose app `app=catalog` in namespace `catalog-prod` needs only to call payment service `app=payment` in namespace `payments-prod` on TCP/8443, plus the managed DNS resolver path.

### Egress policy by destination Pod/namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-payment
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments-prod
          podSelector:
            matchLabels:
              app: payment
      ports:
        - protocol: TCP
          port: 8443
~~~

**This is an illustrative manifest**, assuming the cluster CNI enforces Kubernetes NetworkPolicy and destination Pods carry the described labels. One `to` item containing both `namespaceSelector` and `podSelector` is **AND**; splitting them into two items becomes **OR**, potentially opening an entire namespace or unintended Pods.

### What is needed for the flow to work?

1. **Source Pod** is granted TCP/8443 egress by the policy above.
2. **Destination Pod** is not blocked by ingress isolation or has a matching ingress allow.
3. **Service/endpoints/routes/CNI** operate properly.
4. **DNS** is allowed if the client resolves the Service by name.
5. **TLS/mTLS/service authentication** and payment API authorization succeed.
6. No **cloud SG/network firewall or mesh policy** blocks the approved path.

### Policies selecting the same Pod combine additively

Standard NetworkPolicy has **additive allow semantics**; if another policy grants catalog **egress to all TCP/443 targets**, adding a tighter policy **does not revoke** that allow. Edit/delete the overly permissive policy and inspect the effective set.

## 22. Kubernetes DNS egress and default-deny

When workloads have default-deny egress, design the **DNS resolver path** explicitly.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-dns-example
  namespace: catalog-prod
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

**Usable only if the real resolver lives on Pods matched by the selector**, and the CNI evaluates destination/backend properly across Service translation steps. Many clusters use **NodeLocal DNSCache, cloud-managed DNS, or node DNS proxies**, so inspect the real DNS configuration before applying.

### Avoid fixing DNS errors by opening all egress

If DNS fails after applying policy:

1. Identify the resolver IP and serving entity (CoreDNS/NodeLocal/managed).
2. Check UDP/TCP DNS paths and namespaces/labels.
3. Find **other policies selecting the source Pod**.
4. Check CNI policy enforcement, Service NAT translation, and host-network exceptions.
5. Open only the exact designed resolver.
6. Re-test **resolution + application flow**; DNS PASS alone does not mean the payment API is reachable.

### ipBlock and Service IPs

Allowing `ipBlock` CIDRs can fit external endpoints, yet for Service ClusterIPs or NATed Pod IPs, **pre/post-translation evaluation stages can differ by CNI and cloud**. Never assume a CIDR targeting a Service VIP is always more durable than Pod/namespace selectors.

## 23. Cloud egress: routes, Security Groups, NACLs, and NAT gateways

In the cloud, a workload with only a private IP can still reach the Internet via a **NAT gateway, egress firewall, proxy, or private endpoint**. Having no public IP on an instance/Pod **does not mean outbound is blocked**.

~~~text
Private App Subnet
        |
   SG / Subnet NACL
        |
      Route table
        |
   NAT / Egress Firewall
        |
   Internet Gateway / Transit / Partner
        |
     Destination
~~~

Real paths may not traverse every component in the diagram; providers implement routes/SGs/NACLs/firewalls and gateways with differing semantics. Map the **exact path to the destination** rather than applying a blanket "private subnet is safe" rule.

### Evaluation matrix

| Component | Question |
|---|---|
| **Route table** | Which next hop serves the destination CIDR? Is there a default Internet route? |
| **Workload/ENI Security Group** | Which outbound ports/protocols/destinations are permitted? |
| **Subnet Network ACL** | Are stateless outbound and inbound return rules properly matched? |
| **NAT gateway** | Which source public/private IP does traffic exit with? Who shares the egress IP? |
| **Cloud network firewall** | Are policies enforced by address, state, and app/FQDN if supported? |
| **Private endpoint/peering/transit** | Does data traverse a private path yet cross a trust zone? |
| **DNS resolver** | Can apps use external resolvers or DoH/DoT directly? |
| **Telemetry** | Are VPC flow logs, firewall decision logs, and proxy logs present? |

### AWS semantics example

- **Security Group** can restrict outbound TCP/443 to an appropriate CIDR/target and accept return traffic via **stateful connection tracking**.
- **Network ACL** requires checking **outbound to the destination service port and inbound return to ephemeral destination ports** if the ACL restricts the return path.
- **NAT Gateway** primarily provides translation/egress paths and **is not by itself a user/object/HTTP-payload DLP engine**.
- When FQDN/HTTP/SaaS tenant control or egress inspection is required, use an appropriate **egress filtering/proxy/cloud network firewall** and verify no bypass paths exist.

Do not copy stateless AWS NACL patterns to conclude **Azure NSGs or Google Cloud firewalls must open identical ephemeral return rules**; those platforms have stateful flow handling and their own rule ordering/semantics.

## 24. IPv6 egress and IPv4 policy bypass paths

When organizations inspect only **IPv4 0.0.0.0/0** outbound, dual-stack workloads may still have an **IPv6** path via separate addresses/routes/firewalls.

~~~text
Application dual-stack
       |
       +-- IPv4 -> NAT v4 -> Egress firewall v4
       |
       +-- IPv6 -> IPv6 route/gateway -> v6 firewall
                      (must be independently assessed)
~~~

### Key points

1. `::/0` represents the entire IPv6 space, separate from IPv4 `0.0.0.0/0`.
2. Hosts, Pods, gateways, and Services may pick **AAAA/IPv6** when supported by DNS/OS.
3. Stateful IPv4 firewall rules do not automatically cover IPv6 flows; when using `ipBlock`, appropriate IPv6 CIDRs are needed.
4. In IPv6, **ICMPv6** plays mandatory roles for PMTUD/neighbor/routing within relevant scopes.
5. An IPv6 path may not traverse the same IPv4 NAT/egress gateway; verify actual **routes and enforcement points**.
6. **NAT64/DNS64** or dual-stack proxies can alter addresses/protocols observed at boundaries.

### Minimum tests

| Case | Expected |
|---|---|
| Approved service over IPv4 | ALLOW |
| Approved service over IPv6 when deployed | ALLOW |
| Unauthorized destination over IPv4 | DENY |
| Unauthorized destination over IPv6 | DENY |
| Large payload transfer over v6/VPN path | PMTUD works |

**IPv4 policy PASS is insufficient to claim zero IPv6 egress bypasses**; record `NOT_APPLICABLE` if the architecture does not run IPv6 and verify that assumption.

## 25. Egress proxies/gateways: controlling destinations and applications

An egress proxy/gateway helps **centralize policy** compared to opening direct Internet for every workload.

~~~text
Workload A ─┐
Workload B ─┼──> Authenticated Egress Gateway
Workload C ─┘       |
                   +-- policy: identity, destination, port
                   +-- optional TLS/HTTP inspection
                   +-- DLP / rate / audit where supported
                   |
                   v
              Approved services
~~~

### Two legs to protect simultaneously

1. **Source → Gateway**: who may use the proxy, who may request which routes; prevent one workload from spoofing another's identity.
2. **Gateway → Destination**: the proxy connects only to **approved origins/ports/protocols**, checks trust, and applies content policy where lawful/appropriate.

If every Pod can freely skip the gateway and open direct TCP/443 to the Internet, the proxy is only a **recommended path**, not an enforcement point. **Egress routing/firewalls/NetworkPolicy** are needed to force sensitive traffic through defined control points.

### HTTP CONNECT and visibility scope

In an **HTTP CONNECT tunnel**, the proxy can see the client-proposed target hostname/port, yet **does not necessarily see the HTTPS payload** if TLS passes through the tunnel to the server. If the proxy **terminates/re-encrypts TLS**, design **trust, certificate validation, privacy, and inspection scope**. Never equate **proxy authenticated client** with **DLP inspected file/JSON payload**.

### An egress gateway is not an open forward proxy

An open proxy letting any authenticated user reach any IP/port enlarges the blast radius of a compromised credential. Secure design requires:

- Destination allowlists by **service owner/identity**, not just TCP/443.
- Permissions by **source workload/user and action**, with concurrency limits.
- Protecting **link-local/metadata/private management destinations** from proxy misuse.
- Blocking or gating **dynamic upstream addresses**, DNS resolution, and redirects.
- **Cloud private endpoint** paths also governed if crossing trust boundaries.
- Audits separating **source principal, destination, protocol, and policy decision**.

## 26. FQDN-aware egress and limitations of DNS/SNI allowlists

A policy allowing `api.partner.example.test` looks more specific than opening the whole Internet, yet name-to-IP mapping is not immutable:

~~~text
api.partner.example.test
     |
     | DNS answers may vary
     v
  IP A / IP B / CDN shared address
     |
     v
TLS handshake + HTTP Host/path
~~~

### Issues to solve

| Issue | Impact |
|---|---|
| **DNS TTL and IP rotation** | Permitted IPs can expire or change continuously |
| **CDN shared IPs** | One IP can host multiple tenants/hostnames |
| **SNI/HTTP Host mismatch** | Domain policy may not match the real origin |
| **Encrypted ClientHello or other protocols** | SNI metadata may not be observable as expected |
| **DNS caching in apps/proxies** | Firewalls and clients may use different IP sets at different times |
| **HTTP redirects** | Clients can be redirected to unapproved hostnames/ports |
| **DNS rebinding/poisoning in threat model** | Bind resolvers, targets, and policies at resolution time |
| **IP literals/alternate DNS** | Clients can skip FQDN paths if direct routes stay open |

**Not all FQDN policies offer the same assurance**: some products resolve DNS to build IP sets, some proxies check CONNECT targets, and some verify server certificates and HTTP Hosts. Verify **matching time, DNS source, resolver trust, and CDN/multi-tenant handling**.

### Do not confuse domain names with DLP data

Even when permitting only one SaaS domain, an organization may still need to separate **corporate tenants** from **personal accounts on the same SaaS provider**. L3/L4 and FQDN allowlists do not necessarily possess the details to do so. Where needed, use supported **tenant-aware access controls/SSE/CASB/API integrations or endpoint DLP**.

## 27. Combining DLP with egress: blocking channels vs blocking data

DLP concerns **what data, where, who sends, to whom, via what action, and whether it is permitted**. Port/protocol controls limit network channels, yet cannot automatically tell if a file holds trade secrets, personal data, or API keys.

~~~text
Source workload / user
       |
       | Data classification + policy
       v
Network egress allowlist
       |
       v
Authenticated proxy / SaaS controls
       |
       v
Optional content-aware DLP enforcement
       |
       v
Approved destination and tenant
~~~

### Comparing control layers

| Layer | Can control | Cannot control by itself |
|---|---|---|
| **L3/L4 egress firewall** | IP/CIDR, protocol/port, some session state | File contents, user tenant, HTTP body |
| **DNS resolver policy** | Domains/queries via managed resolvers | HTTPS data to already permitted endpoints |
| **Secure web gateway / HTTP proxy** | Domains, URLs, user/app context, HTTP actions per capability | Opaque TCP or TLS passthrough |
| **CASB/SSE tenant-aware** | SaaS app/tenant/action when integrated | Data over uncovered protocols |
| **Endpoint DLP** | File/process/user actions on machines via agent | Agentless devices/paths |
| **Data classification / rights management** | Data labels and usage policies | Blocking network routes on its own |
| **Application DLP** | Export/share/upload policies on backend | Traffic sent outside managed apps |

### Practical example

A financial report is exported **over HTTPS TCP/443 to an allowlisted SaaS**, yet the recipient belongs to an **unapproved personal tenant**. The network firewall sees a valid port/destination; only DLP or SaaS tenant policy can decide **that export/share action is unauthorized** when sufficient context exists.

**Blocking all 443 traffic to stop exfiltration is impractical for systems needing HTTPS.** Designs must combine **right services, identities, data classifications, and enforcement points**.

## 28. TLS inspection: technical limits, privacy, and risks

TLS encryption reduces payload readability at a **network middlebox** that does not terminate traffic. Some solutions can **inspect TLS/HTTPS** using a managed proxy, yet this is an impactful decision.

### What must be established

1. Does the organization have **authority/consent/lawful scope** to inspect this traffic?
2. Which connections are **decrypted, passed through, or excluded**, and why?
3. How are proxy certificates/trust, origin validation, CA key storage, and log retention protected?
4. Do **certificate pinning, mTLS, or end-to-end application encryption** prevent or preclude proxy termination?
5. Does the system properly handle **HTTP/2, HTTP/3/QUIC, gRPC, WebSockets, and streaming**?
6. Is decrypted data sent to DLP or other analytics? How are **sensitive data copies** minimized?
7. When inspection fails, is the policy **fail-closed** or an approved bypass by data type?
8. Are users and owners informed of **monitoring procedures and limits** per policy?

**Never install unauthorized root CAs, disable certificate verification, or use TLS interception to read personal data outside approved scope.** Egress security must achieve protection without creating a decrypted data store less secure than the original system.

### Visibility scope

| Path | L3/L4 network firewall | Non-terminating L7 proxy | Authorized terminating L7 proxy |
|---|---|---|---|
| HTTPS TCP/443 | IP/port/flow | May see hostname/CONNECT metadata | May inspect HTTP metadata/payload per config |
| HTTP/3 QUIC UDP/443 | IP/port/flow | Product-dependent, many limits | Only if proxy genuinely supports QUIC/HTTP3 |
| Application mTLS | IP/port/flow | Limited TLS metadata | Requires approved mutual-auth termination design |
| Proprietary encrypted TCP | IP/port/flow | Blind to content if protocol unknown | Only with protocol support and lawful decryption rights |

Never advertise "100% egress content inspection" if **opaque protocols, app-encrypted payloads, agentless devices, or non-proxied paths** remain.

## 29. Monitoring C2 and exfiltration over permitted channels

An attacker or compromised software can use **network-permitted protocols/ports** to communicate with unauthorized systems. Therefore, network egress controls both **block selected paths** and supply **investigative signals** when anomalous behavior appears.

### Defensive signals to watch

| Signal | Analytical question |
|---|---|
| **First-seen destination** | Does the workload have a business reason to call that target? |
| **New port/protocol** | Was there an approved deployment/SDK update or protocol drift? |
| **Traffic volume off baseline** | Is there a valid batch job or unusual export? |
| **Consecutive DENYs** | App misconfig, internal scan, or suspicious behavior? |
| **Anomalous DNS queries** | Changed resolver/client, new domain, or retry errors? |
| **Long-lived encrypted connection** | Legitimate streaming or channel needing closer review? |
| **Unapproved SaaS destination tenant** | Upload/share to external non-org account? |
| **Late-night high-volume outbound** | Scheduled backup/job or exfiltration risk? |
| **Source identity mismatches app owner** | Credential/workload misconfig or compromise? |

**Never treat one signal as proof of attack.** Backup programs, CI/CD, metrics, and data sync jobs also produce traffic spikes. Inspect **change history, request IDs, application owners, DLP policies, and permitted content** before deciding on containment.

### Detection limits

An HTTPS connection to an approved service may expose no payload at the network firewall. You cannot claim "zero data loss" from **ACCEPT/DENY** flow logs. You need data from **app audits, proxies, endpoint DLP, SaaS APIs, identity logs, and data classification** within lawful authority.

## 30. Cloud, hybrid, and VPN: private traffic can still lose data

Exfiltration does not happen solely over an Internet gateway:

- Cloud workloads send data to **another VPC/VNet** via peering.
- APIs call **managed SaaS or object storage** via private endpoints targeting the wrong account/tenant.
- Branch offices use **VPN tunnels** to data centers/partners; overly broad routes cross intended segments.
- Services cross a **multi-cluster mesh/egress gateway** into another trust domain.
- Apps call **metadata/management services** on private/link-local networks unnecessarily.

### Controls must reflect real destinations

| Path | Key rule |
|---|---|
| **Public Internet** | Destination allowlists, proxies, firewalls, DLP/tenant controls |
| **Private peering** | Routes/CIDRs and workload identities, boundary authorization |
| **VPN/transit** | Tunnel encryption does not replace per-service authorization |
| **Cloud object storage endpoint** | Account/bucket/project/tenant identity and IAM controls |
| **Multi-cluster** | Cluster/trust-domain identity, network policies on both sides |
| **Service mesh egress gateway** | Caller policy, destination identity, and blocking direct bypasses |

**An endpoint reached via a private IP does not prove data stays inside the organization.** Cloud storage/services require verifying **account, bucket, tenant, role, and API operation**.

## 31. Egress threat model for a sensitive workload

Consider a **billing** app permitted to read transaction data and needing to call a payment provider, logging collector, and identity service. If billing is compromised, an attacker can leverage its network permissions; even if the firewall blocks most ports, an **HTTPS channel to a valid destination** can still be abused if the app/credentials are compromised.

~~~text
                    Billing workload
                  (sensitive records)
                    /      |       \
                   /       |        \
              Payment    Logging     Identity
             TCP/443    TCP/4317    TCP/443
              ALLOW       ALLOW       ALLOW
                  |
              Unauthorized paths:
                 X arbitrary SaaS HTTP/HTTPS
                 X direct external SMTP/SSH
                 X unapproved DNS/DoH service
                 X management/metadata endpoint
~~~

### Threat scenarios

| Threat | Do port-only rules help? | Additional layers needed |
|---|---|---|
| **Lateral movement to other DBs** | Yes if blocking right IP/port | Workload identity/DB auth/microsegmentation |
| **Data upload over public HTTPS** | Minimal if all TCP/443 is allowed | Destination allowlists, proxies, app/endpoint DLP |
| **DNS-based unauthorized comms** | Blocks some direct UDP/TCP 53 | Resolver policies, DoH/DoT controls, analytics |
| **Direct email to external servers** | Blocks TCP/25/465/587 to outside relays | Email API/HTTPS controls, recipient DLP |
| **Abuse of allowed payment API** | No if traffic stays on valid 443/target | API auth, scopes, data validation, anomaly detection |
| **Cross-account object storage leak** | Insufficient with IP/443 | Cloud IAM, endpoint/tenant/bucket policies |
| **Bypassing egress proxy** | Only if direct paths are blocked | Route/firewall/CNI enforcement, negative tests |
| **Resource exhaustion attack** | Can limit by rate/connections | Quotas, WAF/gateways, resource controls |

### Defining assets and trust boundaries

1. Which **data** needs protection, what is its value, and who are the owners?
2. Which workloads may **read data before sending outward**?
3. In which **accounts/tenants/regions** do legitimate destinations live?
4. If network credentials leak, which **other paths** can an attacker use?
5. Which layer can **prove destination identity** and **inspect upload/share actions**?
6. Which events require alerts, who holds authority to **isolate sources**, and what are recovery stop criteria?

**Do not threat-model only "Internet" destinations**: internal services or other cloud tenants can also be unauthorized destinations for protected data.

## 32. Policy as Code: recording intent and linting rules

To prevent rules from scattering across firewall consoles, SGs, CNIs, and proxies, store **security intent** in reviewable, testable configurations.

### Example logical policy declaration, not directly runnable syntax

~~~yaml
policy_id: billing-egress-v1
environment: staging
owner: billing-platform
source_workload: billing-api
default_action: deny
allowed_flows:
  - id: payment-api
    destination_service: approved-payment-provider
    transport: tcp
    destination_port: 443
    identity_requirement: validate-server-and-client-policy
    data_class: restricted-transaction-data
  - id: company-dns
    destination_service: approved-dns-resolver
    transports:
      - udp
      - tcp
    destination_port: 53
  - id: telemetry
    destination_service: approved-otel-collector
    transport: tcp
    destination_port: 4317
exceptions:
  - id: legacy-integration
    enabled: false
    owner: integration-team
    expiry: "2026-12-31"
verification:
  positive_flow_tests_required: true
  negative_flow_tests_required: true
  ipv4_ipv6_review_required: true
~~~

This is an **educational descriptive schema**, not Terraform, Kubernetes NetworkPolicy, or a file importable into a cloud firewall. Fields must translate into **effective provider policies** and be tested on real systems; never assume nice YAML already blocks traffic.

### Checks a linter should detect

| Check | Detects |
|---|---|
| **Unknown source/owner** | Rule with unclear accountability |
| **Wildcard destination** | All Internet/any tenant outside policy |
| **Protocol missing/ANY** | Unintentionally opening TCP/UDP/ICMP |
| **Port range too broad** | Permissions exceeding app needs |
| **Rule precedence/overlap** | Shadowed allows/denies or broad allows |
| **Stateful/stateless mismatch** | Missing return paths, wrong ephemeral rules |
| **IPv4/IPv6 asymmetry** | v6 paths lacking equivalent filtering |
| **NAT/proxy bypass** | Workloads having direct routes around gateways |
| **Policy/secret owner drift** | Stale rules, overly broad cloud admin rights |
| **Expired exceptions** | Temporary exceptions never revoked |
| **Missing negative tests** | Unproven blocking of unauthorized targets |
| **Unapproved protocol upgrades** | Apps adopting unreviewed QUIC/DoH |

**Rule linters do not fully understand data classification/tenant identity** without trusted inputs. Policy-as-code assists governance yet cannot replace security reviews and runtime validation.

## 33. Configuration drift, temporary exceptions, and change management

**Configuration drift** occurs when running policies diverge from approved desired state. A common case: operations opens outbound TCP/443 to `0.0.0.0/0` to troubleshoot a dependency and forgets to narrow it afterward.

~~~text
Approved flow inventory
         |
      Desired IaC
         |
      Deployment
         |
     Runtime policy
         |
   Read-only comparison
         |
       Drift?
      /      \
    No        Yes
    |          |
 Monitor    Owner review
             + rollback plan
~~~

### Governance principles

- Every new allow has a **ticket, business owner, source/destination, protocol, duration, and evidence**.
- **Emergency allows** must have TTLs, revocation conditions, approvers, and postmortems.
- Any change to **NAT/routes, LBs, DNS, cloud regions, IPv6, ServiceAccounts, proxies, and provider endpoints** triggers review.
- Edit rights on firewalls/NetworkPolicies/proxies follow **least privilege**; opening "allow any" is a sensitive privilege.
- Retain **cloud/API audit logs** of rule changes and actors.
- Never auto-roll back a drifting rule without verifying whether it is an **active incident response measure** under a valid ticket.
- Rehearse **policy reverts** with the right owners before changing large subnets/namespaces.

### Mitigating bursts and races during deployment

Some firewall rule changes execute across multiple steps or experience control-plane-to-dataplane lag. Never assume batched API changes are **atomic transactions**. On egress gateways, roll out new allows and old denies in a controlled sequence and run negative flow tests after each wave.

## 34. Telemetry: reading flow logs, proxy logs, and DLP events in scope

A denied flow may appear in **firewall/CNI/SG/NACL logs**, while a DLP-blocked upload may appear at the **proxy/app/CASB/endpoint**. Those are two distinct types of evidence.

### Simulated flow log

~~~text
timestamp=2026-11-28T15:00:00+07:00
environment=staging
source_workload=billing-api
source_ip=10.20.20.10
source_port=53124
destination_ip=198.51.100.20
destination_port=443
transport=tcp
network_boundary=egress-firewall
policy_id=billing-egress-v1
decision=DENY
reason=destination_not_in_approved_set
bytes=0
data_classification=NOT_OBSERVED_AT_L4
~~~

This **is not a fixed standard log format** of AWS/Azure/GCP/CNI, and `bytes=0` in the mock log does not represent all real flow log semantics. Flow logs can aggregate/sample, record per interface, omit payloads, or omit exact rule names.

### Simulated proxy/DLP log

~~~text
timestamp=2026-11-28T15:01:00+07:00
source_principal=billing-api-service
application=corporate-file-sharing
destination_tenant=personal-tenant-example
transport=https
destination_port=443
policy_id=restricted-data-sharing
decision=DENY
reason=unapproved_destination_tenant
content_sample=[NOT_LOGGED]
credential=[NOT_LOGGED]
trace_id=example-trace-001
~~~

**Never copy sensitive data payloads into SIEM just to prove DLP DENY.** Store minimal metadata, policy-compliant hashes/classification IDs, masking, retention, access controls, and chain-of-custody during incident handling.

### Layer-by-layer correlation

| Source | Questions answered well | Cannot prove by itself |
|---|---|---|
| **Host/CNI socket events** | Which process/workload opened which connection | Policy compliance of data contents |
| **Cloud VPC flow logs** | Packets/flows at observed interfaces/collection points | HTTP method, tokens, sent documents |
| **Egress firewall logs** | Flow rule decisions when logged | Whether the backend actually processed the request |
| **Proxy HTTP/SSE logs** | URL/Host/tenant/action per capability | That non-proxy traffic is also visible |
| **DNS resolver logs** | Queries via managed resolvers | All DoH or direct-IP connections |
| **App audit logs** | User/workload, objects, export/share actions | Network path if the app is bypassed |
| **Endpoint DLP** | File/process actions on agent-equipped endpoints | Agentless servers/cloud workloads |
| **IdP/IAM audits** | Principals/sessions/roles and permission changes | Payloads transmitted over connections |

**A firewall ACCEPT does not prove DLP ALLOW, just as a DLP DENY does not automatically prove every packet to the destination was dropped.** Know the exact enforcement point and outcome.

## 35. Runbook when outbound is blocked or anomalous egress is detected

### Phase 1 — Incident triage

1. Source **workload/process/user, namespace/host/subnet, IP, and owner**.
2. Destination **IP/CIDR/FQDN/service identity/tenant**, protocol, and port.
3. Timestamp, environment, recent changes, and business impact.
4. Is the failure **DNS resolution, TCP connect timeout/refused, UDP application timeout, TLS handshake, proxy 403, DLP denial, or backend 5xx**?
5. Are **NAT, VPN, egress gateways, load balancers, or IPv6** on the path?

### Phase 2 — Pinpoint the exact layer

~~~text
Egress request fails
        |
    DNS resolves?
      /      \
     No      Yes
     |        |
  DNS path   Can packet reach destination?
             /                   \
            No                   Yes
            |                     |
  Route / SG / NACL / CNI      TLS or proxy policy?
                              /           \
                            Fail          Pass
                             |             |
                         PKI/SAN/        App/DLP/tenant
                         CONNECT         authorization
~~~

### Phase 3 — When signs of data loss exist

- Determine **data class, source identity, destination account/tenant, volume/action type** from authorized audit sources.
- Cross-check flows against **approved business transfers**; avoid misattributing backup/sync jobs.
- If risk is severe, activate **incident response** and isolate the right source/destination under authority and emergency change processes.
- Preserve logs/evidence without spreading sensitive data further.
- Check **equivalent egress paths**: proxies, private endpoints, IPv6, multi-cluster, SaaS APIs.
- Revoke/rotate **credentials/tokens** when evidence warrants; avoid blocking one port and calling the incident resolved.

### Phase 4 — Controlled remediation

1. Inspect **actual effective rules**, priority/state, source identity, and post-NAT destinations.
2. If a legitimate flow was blocked, add the **narrowest allow** for the approved service/port/protocol/source.
3. If a new protocol appeared, confirm it belongs to an approved change before opening.
4. If data went to the wrong tenant, fix **tenant-aware DLP/app authorization**, not just IPs/ports.
5. Never "temporarily open 0.0.0.0/0 ANY" without owner, TTL, blast radius, and audit.
6. Test **business ALLOW + unauthorized DENY**, including DNS/IPv6/proxy fallbacks.

### Phase 5 — Post-incident review

Document **policy diffs, owners, exception expiries, actual paths, flow/DLP telemetry, business SLOs, rollback readiness**, and root causes. Do not close an incident simply because an API timeout stopped: prove **unauthorized traffic stays blocked** and DLP retains coverage on new protocols.

## 36. Case study 1: opening only TCP/443 still fails to stop wrong-tenant uploads

**Hypothetical context:** Finance uses a SaaS storage service to exchange documents. The company blocks all outbound ports except DNS and **TCP/443**; the firewall does not restrict HTTPS destinations or tenants.

### Events

~~~text
Employee workstation
        |
        | HTTPS TCP/443
        v
SaaS provider shared hostname
        |
        +-- Corporate tenant (approved)
        |
        +-- Personal tenant (not approved)

L3/L4 firewall:
  ALLOW TCP/443 to provider IP

Missing control:
  SaaS account/tenant + data classification
~~~

An employee accidentally uploads a **restricted** document to a **personal tenant** at the same provider. TLS is valid, IP and TCP/443 are allowed, and there are no port/protocol anomalies.

### Root-cause analysis

1. Network policy controls the **HTTPS channel**, yet cannot distinguish **tenants or upload actions**.
2. One destination domain/IP can serve **many accounts/tenants**.
3. Flow-log-based DLP cannot see file types or recipients.
4. Equating "valid TLS means safe" confuses **encrypted transfer** with **authorized transfer**.

### Remediation design

- Add **SaaS tenant-aware policies/identity-aware proxies/CASB/SSE** or approved application integrations.
- Classify data and restrict uploads/shares by **data label, owner, tenant, and action**.
- Constrain outbound to **required SaaS endpoints** rather than the entire Internet.
- Protect credentials, verify user/session/tenant, and alert on anomalous uploads.
- Test **corporate tenant ALLOW** and **personal tenant DENY** using **non-sensitive synthetic data**.

**Lesson:** Restricting ports is necessary yet **insufficient for DLP when allowed destinations host multiple tenants and sensitive data**.

## 37. Case study 2: default-deny breaks DNS and health checks

**Hypothetical context:** A team deploys default-deny egress for Kubernetes namespace `catalog-prod`, allowing only TCP/443 to a partner API. Post-rollout, the service throws name-resolution timeouts and readiness/health probes on some Pods become unstable.

### Before rollout

~~~text
App -> NodeLocal DNSCache (per cluster)
App -> Partner API HTTPS TCP/443
App -> Internal logging collector TCP/4317
~~~

### New policy

~~~text
ALLOW catalog -> partner CIDR TCP/443
DENY all other outbound by default

No verified DNS resolver path.
No telemetry flow allowed.
~~~

### Reasoning errors

- The team wrote rules for the **final business endpoint** while forgetting **DNS dependencies** and the log collector.
- They copied a CoreDNS Pod label allow template while the **real cluster used NodeLocal DNSCache**.
- DNS timeouts prevented the app from opening TCP to the partner even though firewall 443 was open.
- Missing telemetry hindered post-rollout troubleshooting.

### Resolution approach

1. Inspect Pods' real DNS configs and identify the **resolver path**, without opening all UDP/53 to the Internet.
2. Check CNI NetworkPolicy enforcement/Service NAT/host-network handling.
3. Add exact DNS UDP/TCP allows for verified sources/destinations plus the logging collector as needed.
4. Run **resolution tests, HTTPS calls, telemetry delivery**, and negative egress tests.
5. Roll out cleanly per workload group or namespace.

**Lesson:** A secure egress policy must protect the **availability of approved dependencies**, not merely block "the Internet."

## 38. Case study 3: AWS NACL drops return packets due to wrong ephemeral ports

**Hypothetical context:** An app at `10.20.20.10` initiates a TCP connection to partner `198.51.100.20:443`. The AWS Security Group permits outbound appropriately, yet a custom subnet NACL allows only outbound and omits inbound responses to ephemeral destination ports.

### Packet model

~~~text
Request from application subnet:
  src 10.20.20.10:53124
  dst 198.51.100.20:443
  subnet NACL OUTBOUND: ALLOW

Response to application subnet:
  src 198.51.100.20:443
  dst 10.20.20.10:53124
  subnet NACL INBOUND: DENY (no applicable allow)
~~~

**Assuming routes and NAT paths are properly configured**; this example is simplified to isolate the NACL effect.

### Why might an operator misdiagnose?

Seeing only "outbound 443 is open," an operator might widen egress to `0.0.0.0/0` or add random ports without fixing the **inbound return path**. Stateless AWS NACLs **do not automatically track sessions** like stateful Security Groups.

### How to fix

1. Record request/response 5-tuples **at the right pre/post-NAT points**.
2. Inspect the **actual NACL attached to the subnet** and first-match rule priorities.
3. Verify the client/source **ephemeral destination range at the ACL enforcement point**.
4. Add only the required inbound return-path rule with matching CIDR/protocol per approved policy.
5. Test valid HTTPS and verify unauthorized paths remain DENIED.

**Lesson:** You cannot design egress using only the request's destination port when **boundaries use stateless ACLs**.

## 39. Case study 4: HTTP/3/QUIC changes proxy coverage

**Hypothetical context:** An organization allows HTTPS through a secure web gateway supporting **HTTP/1.1 and HTTP/2 over TCP/443**. After a client update, some connections use **HTTP/3 over UDP/443**; the monitoring team sees only a drop in proxy TCP volume.

### Symptoms

~~~text
Before:
  Client -> HTTPS proxy -> Approved API TCP/443

After:
  Client -> UDP/443 to external endpoint

Observed:
  Proxy TCP request count decreases
  App still functions via an alternate path
~~~

This is a simulated scenario: **not every client/OS opens direct QUIC automatically**. Confirming a bypass requires checking **network routes, proxy/PAC settings, firewall logs, and application protocols**.

### Risks

- **TCP proxy** policies do not fully inspect UDP-path traffic.
- Opening UDP/443 to all targets can inadvertently grant broader permissions than designed.
- If firewalls block UDP/443, clients may fall back to TCP/443 or error; behavior depends on client/protocol.

### How to handle

1. Measure **actual UDP/443 flows and endpoint owners**.
2. Determine whether HTTP/3 is needed or a controlled TCP path can be required.
3. If allowing QUIC, choose a **gateway/firewall supporting HTTP/3/QUIC** and test destination/content policies where feasible.
4. Test **UDP path ALLOW/DENY, TCP fallback, latency, and security coverage**.
5. Update flow inventories and DLP visibility for the protocol change.

**Lesson:** Do not equate "same port number 443" with **same transport, same proxy path, or same DLP capability**.

## 40. Case study 5: Narrow NetworkPolicy allow overridden by another policy widening egress

**Hypothetical context:** App `catalog` in Kubernetes has a NetworkPolicy allowing only to payment service TCP/8443. Reviewers believe the namespace is egress-isolated. However, an old Helm chart also deployed an **allow-all egress** policy selecting the same Pod.

~~~text
Policy A: app=catalog
  egress ALLOW payment Pod TCP/8443

Policy B: app=catalog
  egress ALLOW any destination

Effective NetworkPolicy:
  Union of allowed flows
  => includes any destination from Policy B
~~~

### Cause

Standard Kubernetes NetworkPolicy has **additive allow semantics**. Adding a narrow policy or another default-deny **does not override permissions granted by Policy B**. There are no **high-priority DENY rules** like AWS NACLs in standard NetworkPolicy resources.

### Remediation

1. List all NetworkPolicies **selecting the same source Pod** and any CNI extension policies.
2. Compute the **effective egress allow set** before claiming isolation.
3. Edit/delete **Policy B** with owner/approval, rather than merely adding Policy C.
4. Use RBAC/admission controls to restrict creating broad allow policies, especially in multi-tenant namespaces.
5. Verify from an approved lab Pod that **payment ALLOW** and **unapproved destination DENY** both hold.

**Lesson:** One valid manifest does not prove the **actual effective permission set** is right when multiple policies apply.

## 41. Case study 6: IPv6 creates an outbound path bypassing IPv4 NAT/inspection

**Hypothetical context:** A workload runs dual-stack. Policy controls IPv4 egress through NAT and a proxy, yet security reviews never checked IPv6 routes/SGs. A partner domain has an AAAA record, causing the app to choose the IPv6 path where supported.

~~~text
IPv4:
  App -> NAT v4 -> Inspected egress

IPv6:
  App -> IPv6 gateway -> Destination
         (policy/telemetry not yet verified)
~~~

### What to verify

1. Does the host/Pod actually have an **IPv6 address** and route outside the trust zone?
2. Does the target have an AAAA record, and does the app use IPv6?
3. Do firewalls/SGs/CNIs on the IPv6 path enforce proper **outbound deny/allow**?
4. Do proxies/DLP observe the same path, or apply only to v4?
5. When tested from a lab source, is unauthorized egress blocked equally across both address families?

**Do not assume IPv6 presence automatically equals a bypass.** Verify with routes/policies/telemetry, then fix the exact v6 boundary. If a deployment does not use IPv6, document evidence and `NOT_APPLICABLE`, yet re-review if dual-stack is enabled later.

**Lesson:** A "100% IPv4 policy coverage" metric does not represent **IPv6 egress paths or translation paths**.

## 42. Safe hands-on: verifying outbound paths and policies in a lab

Labs must use only **staging hosts/clusters or machines under your administrative authority**, read-authorized accounts, and **test endpoints approved by service owners**. Never alter production firewalls, scan out-of-scope IPs, or send real files to prove DLP. If no environment is available, perform **packet and policy analysis on paper**.

### 42.1. Simulated context

~~~text
Source workload: catalog-api
Source subnet:   10.20.20.0/24
Source IP:       10.20.20.10

Approved DNS:    10.20.0.53 UDP/TCP 53
Approved API:    api.partner.example.test TCP/443
Approved logs:   telemetry.example.test TCP/4317

Unauthorized destination:
                 198.51.100.90 TCP/443

Expected:
  approved DNS:     ALLOW
  approved API:     ALLOW
  telemetry:        ALLOW
  unapproved HTTPS: DENY
  direct SMTP:      DENY
~~~

Names in `.example.test`, `198.51.100.0/24`, and private IPs are illustrative for analysis. They **are not real endpoints to call**. The model requires workload policies, routes/gateways, and partner-side setups to align during E2E tests.

### 42.2. Identifying the 5-tuple of HTTPS

~~~text
Request:
  src=10.20.20.10:53124
  dst=198.51.100.20:443
  transport=tcp

Response:
  src=198.51.100.20:443
  dst=10.20.20.10:53124
  transport=tcp
~~~

Answer:

1. Which packet must a stateful firewall permit to open the connection?
2. If a stateless AWS NACL sits on the app subnet, which return-direction rule may be needed?
3. If the request traverses NAT and source IP/port change, what different fields will external firewall logs and CNI logs see?
4. If traffic uses **UDP/443**, does the TCP/443 rule above permit it?

### 42.3. Reading sockets and routes on Linux (when permitted)

~~~bash
# Read-only; does not alter configuration.
ss -tuna
ip route show
ip -6 route show

# Query only how the kernel expects to route to a documentation IP;
# output depends on the lab host's routing table.
ip route get 198.51.100.20
~~~

These commands observe **expected sockets/routes**, not proof that firewalls let traffic pass or DLP inspected payloads. `ss` may be absent in minimal container images; do not install tools into production containers just to run exercises.

### 42.4. Reading Kubernetes network policies (when using a lab cluster)

~~~bash
kubectl config current-context
kubectl -n catalog-prod get pods -o wide --show-labels
kubectl -n catalog-prod get networkpolicy
kubectl -n catalog-prod get networkpolicy -o yaml
kubectl -n payments-prod get pods -o wide --show-labels
kubectl get namespaces --show-labels
~~~

These are **Kubernetes API read** commands; they do not prove the CNI actually enforces policies. Kubernetes API output can contain internal configs/names, so limit storage and sharing scope.

### 42.5. Reading cloud firewalls/ACLs when authorized

~~~bash
# Read-only AWS CLI example. ID is a placeholder; use only
# in an authorized lab account after substituting a real ID.
aws ec2 describe-network-acls \
  --network-acl-ids acl-0123456789abcdef0 \
  --region ap-southeast-1
~~~

When analyzing, inspect **NACL associations, inbound/outbound, protocols, CIDRs, rule numbers, rule actions, and port ranges**. Do not look merely for the existence of an ALLOW; identify **which rule matches first in order** and the return path.

### 42.6. Testing the app after the owner provides a staging endpoint

~~~bash
# Use only after replacing the domain with an authorized staging endpoint.
# Do not use -k/--insecure and do not send sensitive data.
curl --connect-timeout 3 --max-time 8 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  https://api.partner.example.test/health
~~~

**An HTTP response PASS does not prove egress allowlist/DLP correctness**: the connection might traverse an uncontrolled path. Cross-check **routes, proxies, firewall decision logs, and destination identity**. For negative tests, use **approved lab synthetic destinations**; never probe random public IPs.

### 42.7. Using synthetic data to test DLP/tenant controls

Instead of uploading customer data, create **synthetic files** with test classification labels or marker strings approved by the DLP owner. Expected outcomes:

| Destination | Synthetic data | Expected |
|---|---|---|
| Approved corporate tenant | Non-sensitive test dataset | ALLOW |
| Unapproved personal tenant | Test DLP marker | DENY per tenant/data policy |
| Unapproved domain | No payload needed, test connection only | DENY at egress boundary |
| Valid destination, unauthorized API action | Non-mutating request | App authorization DENY |

**Never place real medical, financial, or personal data in hands-on exercises.** Record policy IDs and results without copying synthetic contents that could be mistaken for real secrets into shared logs.

### 42.8. Acceptance sheet

~~~text
Lab ID:                  EGRESS-PORT-PROTO-001
Timestamp/timezone:      [time]
Environment:             [approved lab/staging]
Source owner/workload:   [service identity]
Source namespace/subnet: [namespace + CIDR]
Destination owner:       [service/tenant]
Destination IP/FQDN:     [approved]
Protocol:                [TCP/UDP/ICMPv6...]
Destination port/type:   [port or ICMP type/code]
Source ephemeral port:   [if applicable]
Policy boundary:         [host/SG/NACL/CNI/proxy]
NAT/proxy path:          [pre/post translation]
IPv4/IPv6:              [coverage]
Expected network result: [ALLOW/DENY]
Observed network result: [source + evidence]
TLS/service identity:    [verified/not tested]
DLP/data decision:       [approved/denied/not observed]
Business/API result:     [success/denied/not tested]
Negative tests:          [approved test identifiers]
Verdict:                 [PASS/FAIL/INCONCLUSIVE]
Change/owner:            [ticket and responder]
~~~

**A flow DENY caused by a non-existent destination or broken DNS does not prove the firewall blocked properly.** Establish **policy decision evidence at the enforcement point** while simultaneously proving the source can use its allowed path.

## 43. Egress port/protocol and DLP test matrix

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **EG-01** | Source app calls approved API TCP/443 | ALLOW matching destination and TLS identity |
| **EG-02** | App calls unapproved IP TCP/443 | DENY despite using port 443 |
| **EG-03** | App calls approved IP on out-of-contract TCP/22 | DENY by protocol/port |
| **EG-04** | App calls approved endpoint via unpermitted UDP/443 | DENY specifically for UDP/443 |
| **EG-05** | App needs approved QUIC/HTTP3 | Controlled ALLOW with real telemetry |
| **EG-06** | QUIC blocked yet client falls back to TCP | App and policy outcomes remain valid |
| **EG-07** | App uses DNS UDP/53 to approved resolver | Query/response ALLOW |
| **EG-08** | DNS TCP/53 when needed | ALLOW to right resolver |
| **EG-09** | Direct DNS to unapproved resolver | DENY per policy |
| **EG-10** | Out-of-contract DoT TCP/853 | DENY if unapproved |
| **EG-11** | Out-of-contract DoQ UDP/853 | DENY if unapproved |
| **EG-12** | Out-of-contract DoH over HTTPS | Does not bypass resolver policy via 443 |
| **EG-13** | Corporate SaaS tenant over HTTPS | ALLOW per tenant/data policy |
| **EG-14** | Personal SaaS tenant on same hostname | DENY unauthorized share/upload |
| **EG-15** | SMTP TCP/25 to Internet | DENY if workload is not a mail relay |
| **EG-16** | Approved SMTP/HTTPS email API | ALLOW with auth and recipient controls |
| **EG-17** | SSH/SFTP to permitted partner host | ALLOW matching destination/host identity |
| **EG-18** | SSH to unlisted arbitrary IP | DENY |
| **EG-19** | App connects to approved DB TCP/5432 | ALLOW plus separate DB auth |
| **EG-20** | Sandbox calls production DB | DENY via workload/network policy |
| **EG-21** | Telemetry collector TCP/4317 | Logging works without coverage loss |
| **EG-22** | NTP UDP/123 if workload genuinely needs it | ALLOW right time source |
| **EG-23** | App does not need direct NTP | Do not open outbound UDP/123 to entire Internet |
| **EG-24** | PMTUD over VPN/IPv4 | Needed ICMP feedback handled properly |
| **EG-25** | PMTUD/ICMPv6 on dual-stack | Does not blackhole large packets |
| **EG-26** | TCP/443 request and ephemeral response | Stateful/stateless paths configured properly |
| **EG-27** | AWS NACL missing inbound ephemeral return | Root cause accurately identified |
| **EG-28** | Stateful AWS SG with response flow | Do not open inbound `any` just for response ports |
| **EG-29** | NAT translates source IP/port | Logs and rules match right evaluation points |
| **EG-30** | App tries bypassing authenticated egress gateway | Direct path DENY |
| **EG-31** | Gateway receives unauthorized proxy client | DENY by workload/user identity |
| **EG-32** | Gateway targets out-of-scope cloud metadata/management | DENY per destination boundary |
| **EG-33** | Intentional DNS/FQDN/CDN IP rotation | Policy updates without granting `any` Internet |
| **EG-34** | Shared CDN IP hosts multiple tenants/hosts | Do not treat IP allow as tenant allow |
| **EG-35** | HTTP redirect to unlisted hostname | Proxy/DLP does not silently widen permissions |
| **EG-36** | TLS certificate hostname mismatch on approved API | Client/proxy rejects identity mismatch |
| **EG-37** | TLS inspection incompatible with pinned/mTLS app | Valid exception/protection path designed |
| **EG-38** | Source app has default-deny egress NetworkPolicy | Only approved rules work |
| **EG-39** | Narrow NetworkPolicy plus allow-all policy | Additive union and excess privileges detected |
| **EG-40** | Source/destination AND Pod selectors split into OR | Lint/test detects widened source/dest set |
| **EG-41** | NodeLocal DNSCache differs from CoreDNS Pod | Policy reflects actual DNS path |
| **EG-42** | CNI does not enforce NetworkPolicy | Do not mark PASS solely because YAML exists |
| **EG-43** | hostNetwork/privileged container takes alternate path | Audits/host controls block bypass |
| **EG-44** | Unauthorized IPv4 traffic | DENY |
| **EG-45** | Unauthorized IPv6 traffic | DENY at v6 boundary |
| **EG-46** | Private endpoint to wrong cloud account/bucket | Cloud IAM/tenant policy DENY |
| **EG-47** | VPN/peering sends traffic to wrong trust zone | DENY per segmented egress |
| **EG-48** | Flow logs report ACCEPT while DLP DENYs upload | Dashboard separates layers accurately |
| **EG-49** | No flow logs from a monitored path | Coverage UNKNOWN, never conclude safe |
| **EG-50** | Approved policy change | Complete IaC diff, owner, TTL, canary, rollback |
| **EG-51** | Expired emergency allow | Revoked and re-tested with evidence |
| **EG-52** | Post-rollout app still meets SLOs | Dependencies ALLOW + unwanted DENY |
| **EG-53** | DLP detects export using synthetic data | Decision matches right data class and tenant |
| **EG-54** | Uninspected TLS payload | Never claim content was inspected |
| **EG-55** | Long-lived connection after permission revoked | Connection/session expiry per policy |
| **EG-56** | Log system contains sensitive tokens/payloads | Redacted and access-restricted |

### Interpreting outcomes

- **PASS:** policy is observed accurately across **source, destination, protocol/port, network path, and data/action**, with both ALLOW and DENY evidence where applicable.
- **FAIL:** a legitimate flow is unintentionally blocked, unauthorized data passes through an allowed channel, or a direct egress bypass exists.
- **INCONCLUSIVE:** route/NAT/proxy unknown, CNI/firewall telemetry missing, tenant/identity undetermined, or probe targeted the wrong destination.
- **NOT_APPLICABLE:** feature absent in the architecture (e.g., IPv4-only and no QUIC) after verification.

**Do not equate HTTP status 200 with network policy PASS or "DLP safe."** When an app works, verify **it used the right egress path and destination identity**.

## 44. Common misconceptions and errors

| Misconception | Why wrong or incomplete | Right approach |
|---|---|---|
| "Outbound means all traffic to the Internet" | Traffic crossing subnets/VPCs/namespaces is also egress by boundary | Define the boundary first |
| "Blocking all ports except 443 stops data loss" | HTTPS to the wrong target/tenant can still send data | Destination/identity/data-aware DLP |
| "TCP/443 is always valid HTTPS" | Ports do not prove protocol or identity | TLS/app inspection where supported |
| "UDP/443 is allowed because TCP/443 is allowed" | Two different transports | Separate TCP and UDP rules |
| "Blocking UDP/443 means HTTPS is blocked" | TCP HTTPS can still work | Check HTTP/2 and HTTP/3 paths |
| "Blocking UDP/53 stops all external DNS" | TCP DNS, DoH/DoT/DoQ, and proxies have other paths | Resolver governance, egress identity |
| "DNS always needs only UDP/53" | DNS includes TCP/53 and other resolver modes | Inventory actual DNS paths |
| "DoT and DoH use the same port" | DoT usually TCP/853, DoH usually HTTPS/443 | Distinguish transport/app layers |
| "All UDP/443 is QUIC" | Ports are conventions, not payload proof | Protocol-aware telemetry |
| "NTP is mandatory for every Pod" | Many workloads use the node/host clock | Open only when genuinely needed |
| "ICMP is unrelated to HTTPS apps" | Blocked PMTUD can cause upload timeouts | Check required ICMP/ICMPv6 |
| "All ICMPv6 can be blocked for safety" | IPv6 relies on ICMPv6 for core operations | Filter by type/code and scope |
| "Egress needs only destination port, not return path" | Stateless ACLs require ephemeral response rules | Map bidirectional 5-tuples |
| "TCP responses use destination port 443" | Client response destination is an ephemeral port | Read request/response accurately |
| "Ephemeral range is always fixed across all OSes" | OS/NAT/applications differ | Verify at source/enforcement point |
| "AWS SG and AWS NACL are both stateful" | NACLs are stateless; SGs are stateful | Design rules by boundary type |
| "Azure NSG is like AWS NACL" | State/priority/semantics differ | Follow provider specs |
| "NAT gateway is a DLP firewall by itself" | NAT translates addresses, unaware of files/tenants | Add firewalls/proxies/DLP |
| "Private IP means no Internet access" | NAT/routes/connectors can provide outbound | Inspect actual routes/gateways |
| "No published Docker port means no egress" | Docker publish handles inbound host mapping | Control outbound independently |
| "Docker EXPOSE is an egress allowlist" | EXPOSE is only image metadata | Real host/CNI/cloud policies |
| "Kubernetes namespaces block egress automatically" | Namespaces are not firewalls | NetworkPolicy if CNI enforces |
| "A narrow NetworkPolicy narrows an allow-all policy" | NetworkPolicy uses additive union | Fix the overly permissive policy |
| "NetworkPolicy YAML guarantees packets are blocked" | CNI/host paths may not enforce | Runtime/CNI validation |
| "Using ipBlock for ClusterIP always works" | NAT/service translation differs | Check CNI dataplane |
| "An IPv4 deny rule also covers IPv6" | Address families, routes, and ACLs may be separate | Test dual-stack |
| "FQDN allowlist guarantees right SaaS tenant" | Domains/CDNs/shared hosting serve many tenants | Tenant-aware controls |
| "Allowing a DNS name keeps IPs fixed forever" | DNS TTL/CDN/IP rotation | Track resolution/policy refreshes |
| "SNI is absolute user and destination identity" | SNI does not authenticate users/tenants and can be hidden | TLS identity + app policy |
| "Proxy CONNECT always sees HTTP bodies" | CONNECT can be an opaque TLS tunnel | Know TLS termination status |
| "Having an egress gateway means no direct bypass" | Alternate routes can skip the gateway | Firewall/CNI egress enforcement |
| "Cloud object storage private endpoint is always same-account" | Endpoint/network does not imply tenant ownership | IAM/bucket/account policies |
| "TLS encryption proves data transfer is permitted" | TLS does not authorize content | DLP/classification/recipient policy |
| "TLS inspection must always be enabled" | Privacy/legal, pinning, mTLS, availability limits | Risk-based, authorized inspection |
| "Logging real payloads is needed to prove DLP" | Creates copies of sensitive data | Redacted metadata/test markers |
| "Flow ACCEPT means data reached the app" | ACCEPT at one point does not guarantee E2E outcome | App/proxy logs and traces |
| "Flow REJECT is definitely caused by NACL" | Could be SG, host, CNI, or other component | Correlate rules/packet path |
| "No flow logs means no egress" | Logging has coverage/sampling limits | Check collectors/paths |
| "DNS timeout means app server is broken" | Egress resolver policy may be blocking | Separate DNS/TCP/TLS layers |
| "Open all egress on error to protect SLA" | Creates broad access that lingers | Narrow rules, TTLs, rollback |
| "Policy as Code PASS means runtime blocks properly" | Drift, NAT, CNI, policy overlap remain | Positive/negative runtime tests |
| "No alerts means no exfiltration" | Data can traverse allowed channels; TLS hides payloads | Data/app/endpoint telemetry |
| "One test from one node represents the whole cluster" | AZs, subnets, nodes, and HA paths differ | Test active/standby paths |
| "Blocking one destination resolves a compromise" | Credentials and other channels may remain | Comprehensive incident response |
| "Egress deny and DLP deny are the same result" | Network actions differ from content/data actions | Log the exact enforcement layer |

## 45. Self-check questions

1. Across which boundaries is **egress** defined? Why can the same packet be egress at a node yet ingress at a VPC gateway?
2. What role does egress port/protocol filtering play in DLP, and what are its limits?
3. Why can blocking everything except TCP/443 still allow sensitive data to leave the organization?
4. Distinguish **source port** and **destination port** in TCP requests/responses to an HTTPS API.
5. Why do **stateful SGs** differ from **stateless AWS NACLs** when handling return packets?
6. Can you assume the ephemeral port range is always 49152–65535? What must you verify?
7. Why must **source identity, destination identity, protocol, port, and business owner** all be defined?
8. Are TCP/443 and UDP/443 the same protocol/port rule?
9. Which transport does HTTP/3/QUIC typically use? Why must proxy/DLP coverage be assessed separately?
10. What do DNS UDP/53 and TCP/53 mean? When might TCP DNS be required?
11. How do DoH, DoT, and DoQ differ in common ports/transports?
12. Why does blocking external UDP/53 not guarantee no direct DoH exists?
13. How does Kubernetes DNS resolver policy differ when a cluster runs NodeLocal DNSCache?
14. Why can ICMPv6 and PMTUD affect HTTPS uploads even when TCP/443 is permitted?
15. In firewalls, by which attributes are ICMP/ICMPv6 filtered instead of TCP/UDP ports?
16. How should rules be designed for apps using FTP or dynamic RPC ports without opening all high ports?
17. How does SFTP differ from FTP in protocol/connection model and security constraints?
18. Why does blocking SMTP TCP/25 not reliably stop unauthorized emailing via HTTPS APIs?
19. What is a NAT Gateway's role, and what types of DLP does it not perform on its own?
20. Which fields can differ in flow logs pre- vs post-SNAT?
21. If workloads share a public NAT IP, how do you attribute egress traffic to the source workload?
22. Does Dockerfile `EXPOSE` restrict outbound traffic? Why or why not?
23. How does Kubernetes NetworkPolicy use `egress` and `podSelector`/`namespaceSelector`?
24. Why do two selectors inside one list item differ from placing them in two separate list items?
25. If a Pod has a narrow egress policy and another allow-all policy, what are its effective permissions?
26. Why does a NetworkPolicy present in the Kubernetes API not prove the CNI enforces it?
27. How can an allowed Service FQDN resolve to multiple IPs via a CDN?
28. Does an IP allowlist on a shared CDN distinguish corporate tenants automatically?
29. Can an HTTP CONNECT proxy read HTTPS payloads in every scenario?
30. What requirements must TLS inspection satisfy regarding privacy, certificate trust, and authorization?
31. Why does a private endpoint to object storage still require cloud IAM/bucket/tenant policies?
32. If the same data is sent to another VPC via peering, can that be data egress?
33. How can IPv6 create a policy gap when an organization inspects only IPv4?
34. With TLS/mTLS, what is the difference between **authenticating the server** and **permission to send a data type**?
35. Which data fields should exist in policy-as-code to govern outbound permissions?
36. What owner, TTL, change record, and rollback should a temporary allow rule have?
37. When an app times out, how do you distinguish DNS, TCP, NACL, proxy, TLS, DLP, and API response errors?
38. How do flow log ACCEPT/REJECT differ from proxy decisions/DLP decisions?
39. Why should secret payloads not be stored in logs merely to investigate a DLP alert?
40. Name monitoring signals that may indicate anomalous egress, and why one signal should not be treated as proof of attack.
41. In case study 1, why did the TCP/443 allowlist fail to stop uploads to the wrong SaaS tenant?
42. In case study 2, why is fixing DNS by opening the whole Internet a poor choice?
43. In case study 3, where were return packets blocked, and which attributes must the fix target?
44. In case study 4, how do you verify QUIC is truly bypassing the proxy rather than just seeing TCP volume drop?
45. In case study 5, why did adding another default-deny fail to block the allow-all policy?
46. In case study 6, what evidence is needed to prove the IPv6 path is controlled equivalently?
47. Build a matrix for **catalog → payment ALLOW**, **catalog → DNS ALLOW**, **catalog → arbitrary HTTPS DENY**.
48. Add **source identity, destination owner, data class, and negative tests** to that matrix.
49. When rolling out egress controls, why must **application SLOs and security** be verified together?
50. What evidence is required to conclude an egress policy is effective **across all active/HA/IPv6/proxy paths**?

## 46. Key takeaways

**Outbound port and protocol control** is an **egress filtering** layer restricting unnecessary connections from workloads, hosts, Pods, subnets, or corporate networks. Designs must describe **source, destination, direction, transport protocol, destination port, route/NAT/proxy, identity, and business purpose**. **TCP and UDP** have separate ports; **ICMP/ICMPv6** use type/code and serve vital functions like PMTUD. **Stateful firewalls** track connections; **stateless ACLs** require return-direction and ephemeral-port rules. Never copy AWS NACL semantics blindly to every platform.

**Port control is not complete DLP.** A TCP/443 flow to a valid destination can still transmit unauthorized data, especially with **multi-tenant SaaS, cross-account object storage, or abused allowed APIs**. Combine **destination allowlists, service authentication, FQDN/HTTP-aware egress proxies, identity/tenant-aware policies, data classification, application/endpoint DLP, and auditing**. Where TLS inspection exists, govern **privacy, legality, certificate trust, protocol scope, and decrypted data**.

**Never overlook DNS UDP/TCP/53, DoH/DoT/DoQ, HTTP/3/QUIC UDP/443, SMTP/SSH, dynamic ports, IPv6, ICMPv6/PMTUD, and private/VPN/peering paths.** Docker `EXPOSE` does not restrict outbound; Kubernetes namespaces do not isolate egress; NetworkPolicy requires **CNI enforcement** and has **additive allow semantics**. NAT gateways translate addresses without verifying tenants or content. Egress gateways are trustworthy only when **no unapproved direct bypass routes** exist.

Effective operations rely on **flow inventories, least-privilege policy-as-code, rule owners, exception expiries, read-only verification, observability, runbooks, and SLO-aligned rollout/rollback**. Acceptance must simultaneously prove **legitimate flows work properly** and **unauthorized flows are denied at the right enforcement points**, testing active/HA, IPv4/IPv6, and protocol drift. Never claim "data loss is prevented" merely because a port is closed or flow logs show no anomalies; connect **network, identity, application, and data evidence** under approved policy.
