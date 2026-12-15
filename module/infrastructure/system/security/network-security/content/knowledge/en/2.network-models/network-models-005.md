# DMZ and public-facing service zones

## 1. Learning objectives

After this lesson, you will be able to:

- Explain what a **DMZ (Demilitarized Zone)** is, why public-facing services need to be separated from internal networks, and the limits of what a DMZ can protect.
- Read and design network zone diagrams containing the Internet, edge, DMZ, application network, data network, and management network.
- Identify required access flows and apply **default deny** and **least privilege** principles to firewalls.
- Analyze risks such as web server compromise, lateral movement, administrative privilege abuse, data exfiltration, and outbound connections from the DMZ.
- Propose protective controls and verification methods for a DMZ across on-premises, cloud, or Kubernetes infrastructure.

This lesson belongs to `SECURITY_NETWORK_SECURITY`: building secure network architectures through network segmentation, firewalls, connection authentication, intrusion monitoring, and traffic flow analysis. **A DMZ is a control boundary**, not an inherently safe network.

## 2. What is a DMZ?

A **DMZ** is a segregated network zone designed to host components that must communicate with external parties, such as reverse proxies, web gateways, mail relays, public authoritative DNS servers, or API gateways. A DMZ sits between sources of differing trust levels, typically the Internet and the internal application network.

If an Internet-facing web server is placed on the same network as databases and HR systems, an attacker who exploits the web server can easily find paths to sensitive resources. Placing public entry points in a DMZ limits the blast radius of an incident: from the DMZ, only pre-approved connection paths extend deeper into the system.

Three core principles:

1. **Clear zoning:** DMZ hosts do not share a trust zone with internal applications and data; separation must be enforced through routing, firewalls, ACLs, or equivalent mechanisms.
2. **Control every boundary:** open only the exact sources, destinations, protocols, and ports needed; letting a port through does not mean the backend service is safe.
3. **Assume the DMZ can be compromised:** design so that a fully compromised host in the DMZ still cannot freely reach the application, data, or management networks.

A DMZ does **not** mean merely naming a VLAN `dmz`, enabling NAT port-forwarding, or installing a WAF. VLANs organize Layer 2 traffic; NAT translates addresses; a WAF filters certain application-layer attacks. For segmentation to be effective, paths between zones and access permissions must be controlled at both the network and application layers.

## 3. Zones in a typical architecture

| Zone | Common components | Exposure and policy |
|---|---|---|
| Internet / untrusted network | Users, bots, external partners | Disallow direct access to internal applications or databases. |
| Public edge | CDN, DDoS protection, WAF, public load balancer | Receives public connections; filters and forwards only intended services to the DMZ or specified private targets. |
| DMZ | Reverse proxy, web gateway, mail relay, dedicated bastion if any | Exposed to external traffic; restricted in paths into private zones and outbound to the Internet. |
| Internal application (application/private) | APIs, business-logic services, workers | Accepts requests only from designated DMZ components or authorized services; authenticates each request. |
| Data | Databases, sensitive caches, secret stores | Accepts no direct connections from Internet or DMZ; serves only approved application identities. |
| Management | VPN/ZTNA, bastion, monitoring, deployment tools | Isolated paths, strong authentication, logging, and role-based restrictions. |

Not every system has six separate physical subnets. A smaller architecture may combine certain components, yet **access boundaries** between public flows, applications, data, and administration must remain clear.

### Reference diagram

~~~mermaid
flowchart LR
    U["Internet users"] --> EDGE["CDN / DDoS / WAF"]
    EDGE --> F1["Perimeter firewall"]
    F1 --> RP["Reverse proxy / Gateway<br/>DMZ"]
    RP --> F2["Internal firewall"]
    F2 --> APP["API application<br/>Private network"]
    APP --> PDB["Segmentation control"]
    PDB --> DB[("Database<br/>Data zone")]
    ADMIN["Administrators"] --> ACCESS["VPN or ZTNA<br/>MFA"]
    ACCESS --> BASTION["Admin bastion"]
    BASTION -. "Restricted admin access" .-> RP
    BASTION -. "Per approval" .-> APP
~~~

**Explanation:** users access the service through edge protections and a DMZ gateway. Only the gateway may forward requests to a specific API in the private network. The API requires separate privileges to read/write data. The administrative path goes through VPN or ZTNA and a bastion; administrative ports are never exposed to the entire Internet. The diagram is a logical model; in cloud deployments, a WAF and load balancer may be integrated.

## 4. Common DMZ deployment patterns

### 4.1. Three-legged firewall

A single firewall has at least three interfaces or logical zones: `outside`, `dmz`, and `inside`. The firewall decides which flows pass between zones. This pattern is simple and easy to control centrally, though the firewall becomes a critical choke point: a policy mistake or appliance failure can affect multiple zones.

### 4.2. Screened subnet with two firewall layers

An outer perimeter firewall controls Internet ↔ DMZ; an internal firewall controls DMZ ↔ application network. This separates responsibilities, can add defense in depth, and reduces impact from a single misconfiguration. However, two appliances are not automatically safer if policies are overly permissive, unmonitored, or managed through the same weak administration system.

### 4.3. Reverse proxy or gateway as entry point

A public load balancer / reverse proxy in the edge or DMZ receives HTTPS and forwards to private services. This is common for websites and APIs. The gateway can handle routing, request-size limits, rate limiting, and header checks. **Each API still requires its own authentication and authorization**; a reverse proxy does not replace business-permission checks.

### 4.4. Logical DMZ in the cloud and Kubernetes

In the cloud, the equivalent model typically uses a public load balancer, public subnets for entry points if needed, private subnets for applications, and separate data subnets. Security groups, firewalls, route tables, and identity controls together establish boundaries.

In Kubernetes, an ingress controller / gateway handles inbound external traffic; application pods and databases must be restricted with `NetworkPolicy` or suitable network mechanisms. **Namespaces alone do not provide traffic isolation.** Policies take effect only when the network plugin (CNI) supports and enforces them.

## 5. Designing traffic flows: who talks to whom?

Suppose a company exposes a public shopping site and an order-processing API. Illustrative address ranges:

- Public VIP: `203.0.113.10` (documentation address range, not a real production address).
- DMZ: `10.20.10.0/24`, reverse proxy `10.20.10.10`.
- Private application: `10.20.20.0/24`, API `10.20.20.20`.
- Data: `10.20.30.0/24`, PostgreSQL `10.20.30.30`.
- Management: `10.20.40.0/24`, bastion `10.20.40.10`.

When writing firewall requirements, always document **source → destination → protocol/port → justification → action**. Whenever possible, use workload identities or security groups instead of overly broad IP ranges.

| Flow | Protocol / port | Decision | Justification |
|---|---|---|---|
| Internet → public VIP HTTPS | TCP 443 | Allow through edge protection | Accept user requests. |
| Edge/WAF → DMZ reverse proxy | TCP 443 | Allow only from trusted edge addresses or identities | Prevent clients from bypassing the edge layer. |
| DMZ reverse proxy → private API | TCP 8443 | Only `10.20.10.10` → `10.20.20.20` | Forward routed requests to the API. |
| Private API → PostgreSQL | TCP 5432 | Only `10.20.20.20` → `10.20.30.30` | Application data access. |
| VPN/ZTNA → bastion | HTTPS or managed access protocol | Allow valid users, devices, and roles | Establish controlled admin sessions. |
| Bastion → DMZ host requiring admin | SSH TCP 22, only when genuinely needed | Allow per target and time window | Authenticated maintenance with logging. |
| DMZ host → DMZ-dedicated resolver | UDP/TCP 53 | Designated resolver only | Controlled domain resolution. |
| DMZ host → egress proxy | TCP 443 | Approved proxy and update targets only | System updates or required API calls. |
| Internet → database, private hosts, DMZ SSH/RDP | All unpublished ports | Deny | Do not expose internal or management services. |
| DMZ → all other private systems | All ports by default | Deny and log appropriately | Prevent network scanning and lateral movement. |

In this table, the first flow describes the public entry point and the second describes forwarding after the edge. If an architecture does not use a separate CDN/WAF, components and rules are adjusted accordingly.

### Sample rules in pseudocode

~~~text
DEFAULT_POLICY = DENY

ALLOW Internet      -> Public_VIP        TCP/443   # Public HTTPS
ALLOW Trusted_Edge  -> DMZ_Reverse_Proxy TCP/443   # Via WAF/edge only
ALLOW DMZ_Proxy     -> Private_API       TCP/8443  # Exact service
ALLOW Private_API   -> Database          TCP/5432  # API workload only
ALLOW Bastion       -> Approved_DMZ_Host TCP/22    # Scoped and time-bound
ALLOW DMZ_Hosts     -> DMZ_DNS_Resolver  UDP,TCP/53
ALLOW DMZ_Hosts     -> Egress_Proxy      TCP/443

DENY  DMZ           -> Other_Private_Networks      LOG
DENY  Internet      -> Management_Or_Data          LOG
DENY  Any           -> Any                         LOG_RATE_LIMITED
~~~

This is **policy pseudocode**, not verbatim configuration syntax for any specific firewall. In practice, account for rule ordering, return traffic, NAT, routing, system rules, and logging capacity. With **stateful** firewalls, return packets belonging to permitted connections are normally recognized by state; with **stateless** ACLs/firewalls, return directions must be configured explicitly.

## 6. Six design decisions often overlooked

### 6.1. Inbound flows (ingress)

Expose only the exact hostnames and services needed externally. Prefer HTTPS with current TLS configurations, certificate lifecycle management, and legacy protocol deprecation. If a CDN/WAF sits in front, prevent clients from hitting the origin IP directly when the architecture requires all traffic to traverse the edge.

A WAF helps detect or block certain HTTP attack patterns, but cannot replace fixing application flaws such as SQL injection, broken access control, or flawed business logic.

### 6.2. Flows from DMZ into private zones (east–west)

This is the most critical boundary for limiting impact if the DMZ is compromised. Only an identified gateway should be allowed to call the target API; do not open the entire DMZ subnet to the entire private subnet.

Every request moving deeper into the system should be authenticated and authorized by role, session, or machine identity. Mutual TLS (mTLS) can be used between services, though mTLS **authenticates both endpoints and protects the channel** — it does not decide which orders a user may view.

### 6.3. Flows from DMZ outward (egress)

DMZ hosts can also initiate outbound Internet connections: fetching updates, calling partner services, or exfiltrating data to an attacker after compromise. Therefore, do not leave outbound traffic open by default.

Allow specific targets through an egress proxy, approved DNS resolvers, and time services if needed. Alert on anomalous traffic such as bursts of strange DNS queries, sudden upload spikes, or connections to previously unseen destinations.

### 6.4. DNS and routing

Public DNS maps service hostnames to the public address of the edge or load balancer; private DNS resolves internal service names according to access needs and permissions. Do not publish internal names, internal addresses, or administrative records to public DNS.

Verify **bidirectional paths** through firewalls and routers. Asymmetric routing can cause traffic to be dropped by stateful firewalls. NAT/port-forwarding merely transforms addresses and is **not** an independent security boundary.

### 6.5. Administrative access

Never expose SSH, RDP, database consoles, or management interfaces to the Internet just because a host sits in the DMZ. Prefer ZTNA/VPN, MFA, device identity checks, bastions, role-based permissions, and ephemeral privileges. DMZ service accounts must never hold administrative privileges over the internal network.

Admin audit logs should capture who accessed what, when, which target host, and with what privileges; forward logs outside the potentially compromised zone to limit tampering.

### 6.6. Availability and updates

Gateways and firewalls are critical paths, so design health checks, appropriate redundancy, configuration backups, change management, and recovery procedures. Roll out patches in a controlled manner, re-verify rules when services are added or removed, and purge expired temporary rules.

An overly restrictive policy can disrupt production; an overly permissive policy weakens segmentation. Lifecycle rule management balances both needs.

## 7. Defense in depth around a DMZ

| Control layer | Role | Limitations to understand |
|---|---|---|
| Firewall/ACL/segmentation | Restricts source, destination, port, and traffic direction | Does not inspect full application content or business permissions. |
| WAF/API gateway | Filters, routes, rate-limits, and authenticates certain HTTP flows | Does not guarantee the application is vulnerability-free. |
| IDS/IPS | IDS observes and alerts; IPS can actively block based on detection policies | Requires tuning to avoid false negatives or false positives. |
| DDoS protection/CDN | Absorbs or filters volumetric traffic at the edge | Does not fix authorization or backend data flaws. |
| TLS/mTLS and certificate management | Protects data in transit; mTLS authenticates both endpoints | Does not replace data access controls. |
| EDR/hardening on DMZ hosts | Reduces host attack surface, detects malware and anomalous behavior | Does not replace network segmentation. |
| Centralized logging/SIEM | Correlates firewall, proxy, application, and identity events for incident detection | Effective only with complete logs, synced clocks, and response workflows. |

During traffic analysis, watch for signs such as: DMZ hosts scanning private IP ranges, unusual DNS query spikes, gateways sending data to new destinations, surging auth failures, or backends receiving connections from unlisted sources. Propagate a **request ID / trace ID** across tiers and synchronize clocks to trace a single session accurately.

## 8. Threat modeling: suppose the web gateway is compromised

Start with the assets to protect (customer data, API keys, databases), entry points (public HTTPS, admin interfaces, partner APIs), trust boundaries, and privileges assigned to each component.

| Scenario | What could happen? | Mitigating controls |
|---|---|---|
| Exploiting a web or reverse-proxy vulnerability | Attacker runs code on a DMZ host and probes private networks | Patching, hardening, EDR; firewall allows only gateway → exact API; app authorization. |
| Lateral movement after DMZ compromise | Scanning SMB, SSH, databases, service discovery | Tight segmentation, default deny, no shared administrative credentials. |
| SSRF from application/gateway | Server tricked into calling internal endpoints or cloud metadata service | Egress controls, block sensitive targets, harden metadata service, validate input URLs. |
| Stolen API keys or service accounts | Legitimate identity abused to call over-privileged backend APIs | Store secrets in a secrets manager, rotate, least privilege, monitor behavior anomalies. |
| DDoS or bots saturating public tier | Gateway outage impacting downstream services | DDoS protection, rate limits, connection limits, bounded autoscaling, failover. |
| DNS abuse or outbound C2 | C2 callbacks, malware staging, or data exfiltration | Dedicated resolver, DNS/HTTP filtering, egress proxy, alerts on upload anomalies. |
| Compromised admin session | Modifying firewall rules or deploying malware deeper inside | MFA, separated privileges, temporary approvals, session logging, device posture checks. |

A practical design check is to ask: **"If the reverse proxy in the DMZ is completely compromised, can the attacker connect directly to the database?"** The example architecture must answer **no** at the network level: only the API may connect to the database. Even then, if the API has an authorization bug, the attacker can still abuse the API; application-layer controls remain essential.

## 9. Tracing a legitimate HTTPS request

Suppose a customer calls `https://shop.example.com/api/orders`:

1. Public DNS returns the published edge entry point or public load balancer.
2. The client completes a TLS handshake with the designated TLS termination endpoint. If CDN/WAF is used, it applies traffic policies and forwards to the permitted origin.
3. Firewalls/routing carry the HTTPS connection from the edge to the DMZ reverse proxy; rules block clients from bypassing the edge directly.
4. The reverse proxy selects the API route and forwards the request to `10.20.20.20:8443` over an authenticated private connection where appropriate.
5. The API validates the token, the user's authorization for the order, and input validity.
6. Only the API service may reach PostgreSQL `10.20.30.30:5432` using a database identity scoped to the required permissions.
7. Data returns along the permitted connections; the gateway logs request ID, status, and latency without leaking tokens or sensitive data in logs.
8. Operations engineers correlate proxy, application, and firewall logs when investigating.

There may be multiple independent TLS legs: client ↔ edge, edge ↔ DMZ, and DMZ ↔ API. **Terminating TLS at a proxy does not mean the next hop is automatically encrypted**; each leg must be configured and verified.

## 10. DMZ on cloud infrastructure: reference example

For a system running in a VPC/VNet, you can structure:

- **Public entry:** WAF attached to a CDN or public application load balancer; components needing public reachability reside in the corresponding network configuration.
- **Private application subnet:** VMs/containers running APIs accept backend ports only from the load balancer/gateway security group or endpoint.
- **Private data subnet:** databases accept connections only from the valid application group; avoid assigning public endpoints unless an approved requirement exists.
- **Management plane:** prefer remote identity/session management services, VPN, or ZTNA; monitor audit logs.
- **Controlled outbound:** applications or DMZ use a NAT gateway/egress proxy when outbound connections are needed, paired with destination restrictions.

In AWS, **security groups are typically stateful**, while **network ACLs (NACLs) are stateless**. Having a route to an Internet Gateway in a subnet does not automatically expose every host in it to the Internet: public addresses, endpoints, security groups, NACLs, and actual routes all determine reachability. A NAT gateway primarily supports outbound connectivity for private subnets; it does not turn a database into a public inbound service.

With Kubernetes, also check ingress/gateway objects, `NetworkPolicy` (both ingress *and* egress), service accounts, secrets, ingress controller privileges, and whether the CNI actually enforces policies. Do not treat "pods in different namespaces" as equivalent to having a DMZ.

## 11. Implementation, testing, and operations

### Step 1 — Inventory services and flows

Record each asset, owner, sensitivity level, listening port, permitted sources, accessed data, and business justification. Map **user**, **service-to-service**, **administrative**, and **outbound** flows separately; these four groups usually carry very different privileges.

### Step 2 — Enforce segmentation

Create zones/subnets and routing per design, applying firewalls/ACLs or segmentation policies with version-controlled configuration. Start from default deny and add narrow rules scoped by source, destination, port, and environment. For dynamic services, prefer security groups or workload identities.

### Step 3 — Protect applications and identities

Enable TLS, API authentication/authorization, service account policies, proper secrets storage, process least privilege, and patch management. Add WAF, IDS/IPS, EDR, and DDoS protection as risk dictates.

### Step 4 — Test both permitted and blocked paths

On systems you are authorized to test, execute the following checklist:

| Test | Expected result |
|---|---|
| External user accesses valid HTTPS hostname | Succeeds via official entry point with valid certificate. |
| External client tries DB port or SSH/RDP | Fails to connect; logs/policies reflect the reason. |
| DMZ reverse proxy calls designated API/port | Succeeds and produces a request ID trace. |
| Another DMZ host tries to access database | Blocked. |
| DMZ host calls unapproved Internet address | Blocked or forced through controlled egress proxy. |
| Authorized admin via VPN/ZTNA and bastion | Succeeds with MFA and scoped privileges. |
| Unauthorized account or expired session | Rejected with audit log entry. |
| One gateway node fails | Failover/recovery operates within agreed availability targets. |

Example HTTPS check against an authorized resource:

~~~bash
curl -I https://shop.example.com
~~~

To validate firewall rules, inspect **both connection outcomes from the actual source zone** and the corresponding logs; a successful `curl` from a personal laptop does not prove the DMZ ↔ private boundary is locked down properly. Re-test regularly after route, WAF, gateway, autoscaling, or network configuration changes.

### Step 5 — Observe and respond to incidents

Centralize firewall, proxy, DNS, VPN/ZTNA, EDR, and application logs with synchronized clocks; limit sensitive fields logged. Build alerts for patterns such as repeated DMZ → database denials, outbound connections to unfamiliar targets, unscheduled firewall changes, or spikes in MFA failures.

When a DMZ host compromise is suspected, have a runbook to isolate the workload/host, preserve evidence, revoke tokens, inspect flows that crossed boundaries, rebuild from trusted images, and tighten policies before restoring service.

## 12. Common design mistakes

| Mistake | Why is it dangerous? | How to fix |
|---|---|---|
| Putting web, API, and database in one subnet "for convenience" | Web compromise gets an open network path to data | Separate zones and block direct DMZ → database access. |
| Naming a VLAN "DMZ" while leaving inter-VLAN routing wide open | A VLAN label provides zero access control | Enforce and test ACLs/firewalls between VLANs. |
| Opening `DMZ → LAN: ANY` to make the app "work" | A compromised DMZ host can scan the internal network | Open only exact required sources, destinations, and ports. |
| Filtering ingress only while leaving DMZ outbound wide open | Enables malware download or data exfiltration | Apply egress filtering, dedicated resolvers, and connection monitoring. |
| Leaving direct origin access open for debugging | Bypasses WAF/rate limits and exposes origin | Use a dedicated admin channel; restrict origin to accept only edge traffic. |
| Exposing public SSH/RDP with password auth | High exposure to scanning and credential theft | Use VPN/ZTNA, MFA, bastion, and least privilege. |
| Trusting all traffic arriving from the DMZ | The DMZ is directly exposed to attack traffic | Authenticate backends, authorize APIs, use mTLS where appropriate. |
| Relying on NAT as the sole security control | NAT does not govern authorization or application traffic | Pair with firewalls, segmentation, and authentication. |
| Failing to revoke temporary rules and old secrets | Privileges accumulate over time | Assign owners, expiration dates, reviews, and rotation. |

## 13. Scenario exercise

**Scenario:** a company publishes its website through a reverse proxy in a DMZ. The firewall currently allows `10.20.10.0/24 → 10.20.0.0/16 : ANY`. The website needs to read orders from an API, and the API needs to query PostgreSQL.

**Question 1:** What is wrong with the current rule?

**Suggested answer:** the entire DMZ subnet can reach a large private range on every port. If a DMZ host is compromised, an attacker can connect to many internal hosts, including unpublished services. The rule is overly broad and violates least privilege.

**Question 2:** Which flows should replace that rule?

**Suggested answer:** only reverse proxy `10.20.10.10 → API 10.20.20.20:8443`; only API `10.20.20.20 → PostgreSQL 10.20.30.30:5432`. All other DMZ-to-private access is denied; separate management and DNS/egress flows as needed. The API must still check per-user permissions.

**Question 3:** What minimum tests are needed after changing the rule?

**Suggested answer:** verify public HTTPS and order-processing API still work; verify the DMZ cannot directly reach the database or other private hosts; verify admin access enforces MFA and logging; check outbound connectivity and firewall logs; test failover when a gateway fails.

## 14. Pre-launch checklist for publishing a DMZ service

- [ ] Public hostname, TLS termination point, edge path, and backend path are accurately defined.
- [ ] Trust boundaries between Internet, DMZ, application, data, and management zones are mapped.
- [ ] Every rule specifies source/destination/port/justification/owner; default deny is enforced.
- [ ] No Internet → database or broad uncontrolled DMZ → private access exists.
- [ ] Outbound access, DNS resolvers, routes, NAT, and allowed origin sources are restricted.
- [ ] Backends authenticate and authorize requests; secrets and service accounts are least-privilege.
- [ ] Management interfaces are reachable only through an admin channel with strong auth and audit logs.
- [ ] Firewall, gateway, and application monitoring, alerting, and incident runbooks are in place.
- [ ] Tests exist for allowed flows, blocked flows, and resiliency.
- [ ] Schedules exist for rule reviews, patching, and revoking temporary exceptions.

### Key takeaway

A DMZ lets you expose services publicly while **maintaining a control boundary with the internal network**. Proper design does not stop at placing a reverse proxy in a separate subnet: you must define required flows, enforce segmentation, protect identities, control ingress/egress, and prove that unauthorized paths are genuinely blocked.
