# North–south traffic and system boundaries

This lesson belongs to the **Network Models** chapter of the **network security** domain. Identifying boundaries unifies segmentation, firewalls, VPNs, connection authentication, DNS protection, intrusion monitoring, and cloud architecture into a consistent view of traffic paths and trust levels.

## 1. Learning objectives

In network security, a sound architecture not only answers "which devices does a packet pass through?" but also **who may connect where, using which protocol, based on what level of trust, and what evidence shows the policy is enforced**. After this lesson, you will be able to:

- Distinguish *north–south traffic* (traffic entering or leaving a system boundary) from *east–west traffic* (traffic between components inside a given scope).
- Identify **network boundaries** and **trust boundaries** across on-premises infrastructure, cloud, hybrid environments, and Kubernetes.
- Trace a connection from the Internet into an application and from the application out to external services; identify ingress, egress, and zone-crossing steps.
- Build a minimal connection-flow matrix, propose defense layers, and determine which logs to collect for monitoring and investigation.
- Avoid flawed assumptions such as "inside a private network means trusted," "having NAT means having a firewall," or "deploying a WAF protects the entire system."

## 2. What is north–south traffic?

**North–south traffic** is traffic crossing **the boundary of a protected system or network zone**, typically between external networks (Internet, partners, remote users) and internal services. There are two primary directions:

- **Ingress (inbound):** traffic **entering** the protected zone from outside, e.g., a customer accessing a public API over HTTPS.
- **Egress (outbound):** traffic **leaving** from inside to the outside zone, e.g., an application server calling a third-party payment API.

**East–west traffic** is traffic between components inside the scope under consideration, e.g., an API calling a business service or a database within the application network. East–west traffic can still cross **trust boundaries**; it must never be assumed safe by default.

| Connection flow | Classification when viewing the whole system | Primary security concern |
|---|---|---|
| Internet user → public API | North–south ingress | Public attack surface, authentication, DDoS, API abuse |
| Backend → external provider API | North–south egress | Data exfiltration, SSRF, allowed domains/destinations |
| API → internal database | East–west | Segmentation, service identity, data access permissions |
| Employee via VPN → internal app | North–south at remote-access boundary | Device/user identity, post-VPN authorization |
| Pod A → Pod B in a cluster | East–west relative to the cluster | Pod-to-pod policy, service identity, mTLS |
| Branch network → central network | Crosses boundary between two networks; often governed as north–south at entry point | Inter-zone policy, tunnels, and routing |

> **Note on frame of reference:** "North–south" and "east–west" describe *traffic direction relative to the chosen boundary*, not a fixed property of a packet. A connection between two VPCs may be viewed as east–west at enterprise scale while crossing the ingress/egress boundary of each individual VPC. Therefore, when classifying, always state **which system/zone is being evaluated**.

In some SDN literature, "northbound/southbound interface" instead describes interfaces between a controller and other layers. That terminology is not synonymous with north–south traffic in security flow analysis.

## 3. How does a network boundary differ from a trust boundary?

A **network boundary** is where connectivity scope or routing policy changes: Internet ↔ VPC, public subnet ↔ private subnet, user VLAN ↔ server VLAN, branch network ↔ data center, namespace/workload ↔ other components in a cluster. Devices or services at the boundary can include routers, firewalls, security groups, proxies, load balancers, API gateways, or VPN gateways.

A **trust boundary** is where assumptions about **identity, privileges, data sensitivity, or control** change. A packet may stay within the same subnet yet still cross a trust boundary — for instance, a general application accessing a storage system holding sensitive data. Conversely, an encrypted VPN tunnel may cross a public network yet **does not automatically** make the remote device or user trustworthy.

Example zone modeling:

| Zone | Characteristics | Typical rules applied |
|---|---|---|
| Internet / unmanaged networks | Source and device identities unverified | Expose only intentional public endpoints; mitigate attacks at the edge |
| Edge / DMZ | Receives external connections, sits in front of applications | Allow only specific flows into backend; restrict management access |
| Private application zone | Runs business services | Accept traffic only from permitted gateways/services; isolate privileges per workload |
| Restricted data zone | Databases, sensitive data stores | Disallow direct Internet access; restrict sources and accounts |
| Management zone | Bastion, management hosts, operational channels | SSO/MFA, authorization, session recording; restrict admin targets |
| Egress zone | Proxy/firewall/DNS resolver mediating outbound connections | Allowlists, domain control, logging, and anomaly alerting |

These zones are logical models. They can be implemented using VLANs, subnets, security groups, firewall policies, Kubernetes NetworkPolicies, and application authorization mechanisms. **A "private" subnet describes routing/addressing reachability by design; it does not replace authentication and authorization.**

## 4. Tracing traffic paths across boundaries

```mermaid
flowchart TB
    U["External users / partners on Internet"]
    X["External API / SaaS"]
    subgraph EDGE["Edge / DMZ zone"]
        D["DDoS protection / CDN (if used)"]
        W["WAF / reverse proxy"]
        G["Load balancer / API gateway"]
        E["Egress proxy / firewall"]
    end
    subgraph APP["Private application zone"]
        S["Application service"]
    end
    subgraph DATA["Restricted data zone"]
        DB[("Database")]
    end
    U -->|"Ingress: HTTPS 443"| D
    D -->|"HTTPS"| W
    W -->|"Forward request"| G
    G -->|"Permitted connection"| S
    S -->|"East–west: DB port"| DB
    S -->|"Policy-governed egress"| E
    E -->|"HTTPS to allowed target"| X
```

The diagram is an illustrative model, **not a mandatory requirement** to deploy every listed appliance separately. A WAF may be integrated into a CDN or gateway; a load balancer may terminate TLS or pass connections through; proxies and firewalls may be managed services. For every link, document:

1. **Source and destination:** workload, host group, subnet, user/service identity; avoid writing only "internal."
2. **Protocol and port:** TCP/443, UDP/53, database connection, VPN tunnel, etc.; at the application layer, specify allowed HTTP methods/paths or APIs.
3. **Authentication/authorization point:** where user, workload, certificate, or token is verified; who decides resource access permissions.
4. **Policy enforcement point:** firewall, security group, network policy, gateway, proxy, application.
5. **Observation point:** flow logs, access logs, DNS logs, WAF events, audit logs, and traces.
6. **Policy owner and business purpose:** to review whether a rule is still required.

## 5. Ingress journey: from the Internet into the application

Consider the request `GET https://api.example.com/orders` sent from a customer's phone:

1. **DNS resolution:** the device resolves the IP address of the public endpoint. DNS directs traffic to a CDN, load balancer, or edge IP; DNS records are not an authorization mechanism.
2. **Reaching the edge:** the DDoS/CDN layer (if deployed) handles volumetric traffic, bots, or rate limiting per product capabilities. Network-layer firewalls open only necessary ports, typically HTTPS/TCP 443.
3. **TLS establishment:** the certificate lets the client verify the server's identity for the domain; data is protected over that TLS leg. If TLS terminates at a proxy/WAF, the leg from the proxy to the application must be protected separately according to risk requirements, commonly with TLS or mTLS.
4. **Application-layer controls:** the WAF filters certain HTTP attack patterns; the API gateway or application checks tokens, quotas, schemas, and access policies. A WAF does not replace object-level authorization checks on `orders`.
5. **Entering the private zone:** the backend accepts connections only from the gateway/load balancer or identified sources on the service port. Never expose application host or database IPs/ports directly.
6. **Application accessing data:** the API-to-database flow is east–west in this model, yet still requires dedicated firewall/ACLs, least-privilege DB accounts, TLS if needed, and appropriate access logs.
7. **Returning the response:** with a *stateful* firewall, return packets for an allowed connection are typically tracked via the state table. There is no need to open a broad ingress rule for all return traffic.

**Easy-to-miss detail:** if the *origin* application still has a public address and accepts direct traffic, attackers can bypass the CDN/WAF. Restrict inbound sources to the origin using provider-supported mechanisms, validate host/TLS headers, and verify no bypass path exists over other IPs or ports.

**Client IP through a proxy:** the backend usually sees only the reverse proxy's IP. Headers such as `X-Forwarded-For` can be spoofed by clients if accepted blindly. Trust metadata only from authenticated/authorized proxies, configure the proxy to overwrite or normalize incoming headers, and accurately define the trusted proxy chain.

## 6. Egress journey: from the application out to the Internet

A backend needs to call a provider's payment API. Even though the backend exposes no public ports, outbound connections still create risk surface:

1. **Define the business requirement:** which service calls, which endpoint, which protocol, what data is sent, and expected frequency.
2. **Name resolution:** prefer a managed DNS resolver; capture DNS logs and monitor anomalous queries. Block out-of-policy DNS paths where appropriate, keeping in mind that DNS control alone cannot constrain all IP or domain connections.
3. **Outbound routing:** a private subnet may go through an egress gateway, firewall, proxy, and NAT. NAT translates source addresses for Internet connectivity; **NAT itself is not an allow/deny policy**. Controls must reside at firewalls, proxies, ACLs, and/or rule-enforcing mechanisms.
4. **Apply an allowlist:** allow the service to call only approved providers on the exact port/protocol. For SaaS using dynamic IPs or CDNs, a proxy supporting domain-based policies and TLS destination verification may be needed. IP-only allowlists have limitations and require maintenance.
5. **Protect data and identity:** verify the server's certificate, use least-privilege credentials, manage secrets, minimize outbound data, and configure appropriate timeouts/retries.
6. **Record outcomes:** log allowed/blocked connections, destinations, traffic volume, denial reasons, and workload identity; avoid logging tokens, sensitive payloads, or unnecessary personal data.

Egress matters greatly for defending against **SSRF**: if an application allows calling user-controlled URLs, it can be abused to reach internal services or cloud metadata endpoints. Validate URLs/destinations in the application, block privileged targets (loopback, link-local, unauthorized internal addresses, metadata services), re-check after DNS resolution/redirects, and enforce independent egress policies at the network layer.

Do not equate "opening TCP/443 to the Internet" with "only allowing calls to the payment API": many unrelated domains and services share HTTPS on the same port. Conversely, when TLS is active (especially modern TLS), a firewall sees only limited metadata; HTTP contents generally cannot be inspected without an authorized decryption point.

## 7. Building a traffic matrix and minimal policy

Suppose a retail system has a public API, a backend service, a private PostgreSQL instance, an egress gateway, and an admin channel via VPN. Reference design matrix:

| Source → Destination | Direction / boundary | Protocol | Decision | Notes |
|---|---|---|---|---|
| Internet → Edge/API gateway | Ingress into DMZ | TCP/443 | **Allow** | HTTPS, WAF/rate limiting as needed |
| API gateway → Backend | DMZ → application zone | TCP/8443 | **Allow** | Gateway source only; TLS/mTLS if deployed |
| Backend → PostgreSQL | East–west, crossing data boundary | TCP/5432 | **Allow** | Backend identity/subnet only, least-privilege DB |
| Backend → Egress proxy | Application zone → egress zone | TCP/8443 (example) | **Allow** | Authenticated proxy service with logging |
| Egress proxy → Provider API | Egress → external | TCP/443 | **Conditional allow** | Approved provider destinations only |
| Admin host via VPN → Bastion | Across admin boundary | Approved admin protocol | **Conditional allow** | MFA, device checks, authorization |
| Internet → Backend/PostgreSQL | Direct access to private zone | Any port | **Deny** | No direct inbound path |
| Backend → Internet directly, bypassing proxy | Uncontrolled egress | Any port | **Deny** | Prevent bypass paths |
| Undefined flows | Any boundary | Any port | **Default deny** | Grant time-bound exceptions with owners |

The ports above are **architectural examples**, not drop-in configurations for every product. A real policy must specify exact sources/destinations by workload, subnet, security group, or service identity, rule direction, priority, environment, exception expiration, and logging format. Check both IPv4 and IPv6 if enabled; forgetting IPv6 can create a bypass around IPv4-only policies.

**Implementation principles:** start from the list of business-required flows; use *default deny* at appropriate boundaries; open only under least privilege; measure reality before and after changes. Avoid `0.0.0.0/0` on management ports or opening all ports "just to make it work."

## 8. Choosing defense layers for each boundary

| Control | What it sees / checks | Role and limitations |
|---|---|---|
| Router, route table, subnet | IP paths | Determines *reachability*; does not authenticate users or APIs |
| L3/L4 firewall, security group, NACL | IP, port, protocol, state (tool-dependent) | Restricts connections; little context on HTTP or business permissions |
| VPN / ZTNA | Access channel, identity, posture depending on solution | Protects remote access; post-connection resource authorization is still required |
| TLS / mTLS | Encryption, verifying one or both connection endpoints | Protects the transport leg; does not define which data a user may read/modify |
| Reverse proxy, API gateway | HTTP routes, authentication, quotas, policies | Centralizes ingress; must protect backend from bypass |
| WAF | Portions of HTTP content/requests where inspectable | Reduces certain web attack classes; does not replace application auth checks |
| IDS / IPS, NDR | Metadata and traffic patterns; may inspect payload if unencrypted or lawfully decrypted | Detects/blocks attack indicators; requires tuning false positives and visibility coverage |
| Egress proxy / DNS security | Destinations, domains, outbound flows per system capability | Restricts outbound calls, aids investigation; does not replace anti-SSRF in app code |
| Logging, SIEM, flow telemetry | Events, trends, cross-source correlation | Provides evidence and alerts; requires accurate identity, time sync, retention |

**Defense in depth** means that if one layer is bypassed, other layers still limit impact. For example, a WAF may miss an API access-control flaw; the application itself must verify the user is authorized to view an order; the database must further restrict credentials. Likewise, an IPS cannot inspect un-decrypted TLS contents solely from mirrored wire packets.

## 9. Cloud, Kubernetes, and hybrid specifics

### Cloud/VPC

- **Public subnets** normally have an appropriate route to an Internet gateway and public addresses for resources meant to be reachable; **private subnets** avoid direct inbound access from the Internet by design. However, a subnet's name does not guarantee resources are protected if security groups, load balancers, or routes are misconfigured.
- **Security groups** typically restrict traffic to/from resources (stateful on many platforms); subnet **network ACLs** may behave statelessly. Read provider-specific behavior before writing rules and return-port entries.
- A **NAT gateway** allows hosts in private subnets to initiate outbound connections per routing; blocking by domain/identity or deep monitoring still requires additional controls.
- **Private endpoints/service endpoints** can reduce the need to traverse the Internet for cloud services, yet still require service access policies, IAM permissions, and data controls.
- Do not overlook other entry paths such as secondary load balancers, public IPs on instances, peering/transit hubs, VPNs, private links, or cross-account/project connections.

### Kubernetes

- Kubernetes **Ingress/Gateway API** describes how traffic routes to a Service; the routing resource itself does not imply a WAF, authentication, or firewall is present.
- **NetworkPolicy** can restrict traffic between pods/namespaces and outbound flows if the CNI enforces it; check both ingress and egress policies, as well as how DNS works under default deny.
- **Service mesh/mTLS** can verify workload identity and encrypt service-to-service traffic; authorization and egress policies for traffic leaving the mesh are still required.
- A pod calling the Internet is still north–south at the cluster/VPC boundary even if traffic initially passes through a Service or internal node. Observing at the pod, node, and gateway can show different source addresses due to SNAT.

### Hybrid and remote access

Site-to-site VPN tunnels or dedicated links connect networks, yet both sides still have different ownership and trust levels. Specify advertised CIDRs/routes, accessible services, bidirectional policies, return paths, and centralized logging. Users entering via VPN/ZTNA should be granted access only to the exact applications they need rather than default full access to the corporate network.

### Wireless networks

Guest Wi-Fi and corporate Wi-Fi are two zones with different trust levels even when sharing the same access-point infrastructure. Guest networks should typically route only to the Internet and be blocked from internal/management networks; corporate networks can enforce 802.1X authentication, user/device authorization, and per-application access policies. When a guest accesses the Internet, that is **egress from the guest Wi-Fi zone**; when a device connects to an internal application, traffic crosses the access boundary from endpoint into the service network. Both Wi-Fi security and segmentation are necessary because a device that joined an SSID can still be compromised.

## 10. Threat modeling at intersection points

When diagramming an architecture, mark every point where traffic moves from one zone to another and ask: "What happens if **the source is compromised**, **the request is forged**, or **an intermediate service is misconfigured**?"

| Scenario | Attack path | Primary control | What to verify |
|---|---|---|---|
| Port scanning, exploiting public services | Internet → edge or origin | Publish only required ports, hardening, WAF if suitable | Backend/DB cannot be reached directly |
| DDoS and bots exhausting resources | Internet → public endpoint | DDoS protection, rate limiting, caching, bounded autoscaling | Load resilience and incident response plan |
| Accessing another user's order | Client → legitimate API | Authentication + object-level authorization | API enforces per-resource permissions |
| IP spoofing via forwarding headers | Client → reverse proxy → backend | Trust only designated proxies, normalize headers | Backend ignores client-supplied forwarding headers |
| SSRF calling metadata or management network | Backend → unintended target | Validate URL/redirects/DNS, deny egress, harden metadata | Privileged addresses cannot be called |
| Data sent to unknown domains | Workload → Internet | Egress allowlist, DLP as needed, logging | Alerts on new destinations/traffic spikes |
| Attacker pivots from web to DB | Compromised backend → data zone | East–west segmentation, least-privilege DB, audit | Only required ports/credentials work |
| Traffic bypassing control layers | Internet or backend → side path | Audit public IPs, routes, peering, IPv6, policies | No WAF/egress bypass path exists |

Risk assessment does not end at the "Internet → DMZ" boundary. **East–west** connections after an application is compromised often determine blast radius and data loss severity. Therefore, ingress, egress, and internal segmentation must be built as one unified policy system.

## 11. Observing and troubleshooting

An ideal flow record for investigation contains: timestamp, source/destination zone, source and destination IPs and ports, protocol, action (allow/deny), rule ID, bytes/packets, workload identity when available, status/outcome, and collection point. For HTTP, add host/path (consistent with data-protection policy), request ID, status code, processing time, and user/service identity. For DNS, record queried name and result; for TLS, version/certificate/SNI may be logged **if observable**.

Example when a public API returns connection errors:

1. Verify DNS points to the right edge, then check TLS and certificates at each leg.
2. Correlate CDN/WAF/gateway access logs by request ID; look for blocking rules, HTTP status codes, and upstream timeouts.
3. Check route tables, firewalls/security groups/network policies between gateway and backend; verify the destination port is actually listening.
4. If the backend fails to reach a third party, check DNS resolvers, egress proxies, NAT, allowlists, and outbound TLS connectivity.
5. Compare logs **before and after the boundary**; remember SNAT/DNAT changes observed IP/ports. Synchronize clocks across components to reconstruct the event timeline.

On a Linux host in an **authorized lab environment**, paths and connection metadata can be observed:

```bash
# Check expected route to an example destination IP
ip route get 1.1.1.1

# Observe ordinary DNS and TCP/443 on the host
# (requires appropriate privileges; HTTPS does not reveal encrypted HTTP content)
sudo tcpdump -ni any 'udp port 53 or tcp port 443'
```

These tools see traffic only at the capture point. In cloud/Kubernetes environments, packets may undergo address translation or off-host network processing; correlate with platform flow logs. When saving PCAPs, restrict scope, duration, access rights, and protect sensitive data.

**Metrics to monitor:** denied connection counts by rule/zone, ingress request volume and error codes, latency across gateways, new egress destinations, anomalous outbound volume, WAF/IPS false-positive rates, and connections deviating from the approved matrix. A firewall log showing "allow" does not prove the application authenticated the user; correlate application logs as well.

## 12. Design exercise: ordering service

A system has four components: a public web application, an API in a private subnet, PostgreSQL in a data zone, and a third-party payment service. Operations staff connect remotely.

**Requirements:** users access only over HTTPS; the database must not accept direct Internet connections; the API calls only the approved payment API; administrators connect through a strongly authenticated channel. Complete the following:

1. Draw a diagram with Internet, edge, application, data, egress, and management zones; mark all trust boundaries.
2. Build a matrix with source/destination, port, identity, allow/deny decision, rule owner, and required logs.
3. Specify where TLS terminates, where tokens are verified, how database privileges are restricted, and how direct-to-origin access bypassing the WAF is prevented.
4. List positive and negative tests: HTTPS to edge succeeds; Internet cannot reach DB; API cannot call domains outside the allowlist; user A cannot read user B's order; non-compliant devices cannot enter the management channel.
5. Identify which logs prove each test; explain why NAT, a VPN, or a single security group rule alone is insufficient to satisfy all requirements.

**Suggested answer:** Internet → HTTPS edge/gateway → private API → private PostgreSQL; API → egress proxy/firewall → provider; operators → VPN/ZTNA → bastion/authorized management app. Rules open by specific source and destination; block direct-origin, direct-to-DB, and direct egress; authentication/authorization still occur at the application and DB. Verify with access logs, authentication/audit logs, flow logs, DNS logs, and egress logs accordingly.

## 13. Common thinking traps and takeaways

- **"A perimeter firewall is enough":** ingress is only one part; egress, east–west connections, and application permissions also require control.
- **"All traffic inside a VPC is trusted":** a private network does not guarantee workload identity or intent; lateral movement risk still exists.
- **"NAT or VPN equals a security policy":** NAT handles addressing; VPN handles connectivity/tunnels; access rules, authentication, and authorization are separate concerns.
- **"443 means secure HTTPS":** a port does not prove a valid application or destination; verify TLS, identity, destination policy, and business permissions.
- **"The WAF sees every request":** depends on TLS termination placement, actual traffic paths, and configuration; prevent bypass and enforce controls in the application.
- **"Firewall logs alone are enough":** investigations often require correlating routes, NAT, proxies, DNS, WAF, identity, and application audits.

When evaluating any north–south flow, always be able to answer **five questions**: *Where does it start? Which boundary does it cross? Who is permitted to perform it? Where is the control enforced? Which logs prove the outcome?* This is the foundation for traffic analysis, threat modeling, intrusion monitoring, and designing secure network architectures from firewalls, VPNs, and IDS/IPS to cloud and modern application infrastructure.
