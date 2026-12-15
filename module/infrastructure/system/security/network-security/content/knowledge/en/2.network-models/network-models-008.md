# On-premises, cloud, and hybrid networks

In network security, choosing **on-premises**, **cloud**, or **hybrid** infrastructure is not just deciding where servers sit. Each model changes how trust boundaries are established, how traffic paths are provisioned, how systems are segmented, how connections are authenticated, how security controls are managed, and how incidents are resolved. A service may use the same HTTPS protocol in all three environments while having very different **packet paths, administrative privileges, and failure points**.

This lesson belongs to the **Network Models** chapter of the **SECURITY_NETWORK_SECURITY** module, focusing on identifying network structure, analyzing traffic flows, and threat modeling to build secure architectures. Concepts such as firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, intrusion monitoring, and cloud infrastructure security connect directly to each model.

## 1. Concepts and boundaries of the three models

### 1.1. On-premises network

An **on-premises** network serves systems deployed and managed by an organization within its own facilities, such as server rooms, internal data centers, or colocation cages. Not all gear has to sit inside an office building; what matters is that **the organization holds substantial responsibility for the network hardware and infrastructure operations**.

Common components:

- **LAN/VLAN/VRF:** organizes network domains and segments users, servers, management, and guests.
- **Switches, routers, firewalls:** switch, route, and enforce policy between segments or toward the Internet/WAN.
- **DMZ:** dedicated zone for externally facing services such as reverse proxies, VPN gateways, or public servers.
- **DNS, DHCP, NAC/802.1X:** resolve names, assign addresses, and control which devices may connect.
- **IDS/IPS, SIEM, packet capture:** detect anomalies and investigate traffic at observable vantage points.
- **Physical servers, VMs, storage systems:** run business applications and store data.

In this model, the organization generally has deeper control over topology, hardware, and packet capture. In return, operations teams must manage hardware lifecycles, power, circuits, firmware updates, redundancy, and physical access security.

### 1.2. Cloud network

A **cloud network** is defined using resources and services provided by a cloud platform. In public cloud, organizations commonly create **virtual networks** such as a VPC (Virtual Private Cloud) or VNet (Virtual Network), subnets, route tables, traffic-filtering policies, gateways, and load balancers via APIs or consoles.

Available controls depend on the provider and service tier:

- **IaaS:** the organization manages most OS, application, virtual network, and VM access configurations; the provider manages underlying physical infrastructure.
- **PaaS/managed services:** many operational layers are provider-managed; the organization must still configure identity, network access, data protections, and available security options.
- **SaaS:** the organization typically controls fewer internal network components, yet remains responsible for user identities, access policies, configurations, and data per the service agreement.

Feature names vary: **security groups** are typically resource-attached traffic filters; **network ACLs** are subnet-level filters on some platforms; **cloud firewalls** may inspect centrally or at the perimeter. Stateful/stateless behavior and exact evaluation rules **differ across providers**, so verify against platform documentation.

**Cloud is not public by default:** a cloud server may accept traffic only from internal networks or via a private endpoint. Conversely, a cloud misconfiguration can accidentally expose Internet access even when a server sits in a private VPC.

### 1.3. Hybrid network

A **hybrid network** connects on-premises infrastructure and cloud so applications, data, or users can communicate under defined policies. Both environments may connect via:

- **Site-to-site IPsec VPN:** encrypted tunnels over an intermediate network, typically the Internet.
- **Provider or partner private interconnect:** dedicated circuit into the cloud; link privacy does not mean traffic is automatically encrypted.
- **Enterprise-managed SD-WAN/WAN:** steers paths and policies across multiple offices and clouds.
- **Hub/transit networks, gateways, or intermediate networks:** centralize routing and controls across multiple virtual networks, offices, and data centers.

A system running solely in public cloud or solely in a data center is not hybrid. **Multi-cloud** means using multiple cloud providers; a multi-cloud environment may or may not connect to on-premises, so do not equate the two terms.

## 2. Comparison from a network security perspective

| Criterion | On-premises | Cloud | Hybrid |
| --- | --- | --- | --- |
| Network infrastructure | Physical gear and circuits operated by org or colocation partner | Virtual networks, gateways, and services supplied by platform | Combines two administrative domains and the links between them |
| Segmentation | VLANs, VRFs, ACLs, firewalls, microsegmentation | VPC/VNet, subnets, security policies, firewalls, microsegmentation | Consistent policy within each domain **and** at interconnection points |
| Perimeter connectivity | ISP, WAN, VPN, DMZ, reverse proxy | Internet gateway, load balancer, private endpoint, VPN | VPN/private circuits, transit gateways, edge routers |
| Identity & permissions | AD/LDAP, NAC, device accounts, internal IAM | Cloud IAM, service roles, workload identities, resource policies | Identity federation and cross-domain privilege limits |
| Observability | SPAN/TAP, NetFlow, firewall/IDS logs, packet capture | Flow logs, API audits, load balancer logs, cloud monitoring | Combined telemetry, time sync, and event correlation |
| Scalability | Constrained by hardware, circuits, and redundancy | Elastic within quotas and platform design | Bound by on-prem, cloud, and interconnecting links |
| Notable risks | Single physical points of failure, legacy configs, unpatched gear | IAM/route/firewall misconfigurations, exposed services and keys | Complex routing/DNS, overlapping CIDRs, policy drift, link outages |

Neither model is automatically "more secure." Actual security depends on **trust boundaries, assets, threats, admin privileges, redundancy design, and operational rigor**.

## 3. Packet paths and trust boundaries

### 3.1. On-premises network example

~~~mermaid
flowchart LR
    I["Internet"] --> F["Edge firewall / IPS"]
    F --> D["DMZ: reverse proxy"]
    D --> A["App VLAN"]
    A --> B["Database VLAN"]
    U["User LAN"] --> C["Internal firewall / ACL"]
    C --> A
    M["Management VLAN"] --> X["Bastion / admin"]
    X --> A
~~~

In this diagram, **the DMZ is not a fully trusted zone**. Servers accepting Internet requests must have tightly restricted privileges into the application tier; the application tier may connect only to exact required database ports. The management network is separated to block direct administrative access from ordinary user machines.

**North–south traffic** enters or leaves a network domain, e.g., Internet ↔ DMZ. **East–west traffic** flows among internal servers, subnets, or services. Blocking north–south well still leaves lateral-movement risk if east–west is overly permissive.

### 3.2. Cloud network example

~~~mermaid
flowchart LR
    U["Users"] --> DNS["DNS"]
    DNS --> LB["Public load balancer / WAF"]
    LB --> APP["Private app subnet"]
    APP --> DB["Private database subnet"]
    APP --> NAT["Egress NAT / proxy"]
    NAT --> EXT["Allowed external services"]
    ADM["Administrators"] --> ID["SSO / IAM + admin access"]
    ID --> APP
~~~

An example deployment uses:

- **VPC/VNet 10.20.0.0/16**; subnets spread across chosen availability zones where supported.
- **Public subnet 10.20.1.0/24:** holds Internet-facing components by design, such as load balancer network interfaces.
- **Private application subnet 10.20.10.0/24:** runs applications without public Internet IPs on instances.
- **Private data subnet 10.20.20.0/24:** runs databases, accepting traffic only from authorized applications.

These addresses are illustrative; real deployments must verify address space, routing, multi-zone subnets, and CIDR non-overlap with other networks.

**Note:** A "private" subnet usually means there is no direct inbound route from the Internet under a specific network design. The subnet name **is not proof** that resources inside are safe: check public IPs, routes, filter rules, managed-service public endpoints, and API permissions.

**Outbound NAT** generally lets private-IP resources open outbound connections without directly accepting inbound Internet connections through that NAT. NAT does not replace egress firewalls, DNS policies, destination filtering, or application authentication.

### 3.3. Hybrid network example

~~~mermaid
flowchart LR
    subgraph ON["On-premises / Data center"]
        ERP["ERP: 10.10.30.10"]
        OFW["On-prem firewall"]
        ERP --- OFW
    end
    subgraph LINK["Hybrid link"]
        VPN["IPsec VPN or protected private link"]
    end
    subgraph CLOUD["Cloud: 10.20.0.0/16"]
        CGW["Cloud VPN / transit gateway"]
        API["Private API: 10.20.10.20"]
        DB["Database: 10.20.20.10"]
        CGW --- API
        API --> DB
    end
    OFW <-->|"Routes and policies for allowed flows"| VPN
    VPN <--> CGW
~~~

For the cloud API to communicate with the on-premises ERP, **at least two traffic directions** must be evaluated: request and response. Stateful firewalls normally allow replies for permitted sessions, yet routing tables in both domains must still have valid return paths. A protected link does not automatically create routes or access permissions.

## 4. Common principles for protecting all three models

### 4.1. Segment by function and trust level

Do not group all resources into one network domain merely because they belong to the same company. Separate at least groups with distinct risk profiles:

- **Edge/DMZ:** externally communicating services.
- **Application:** business-logic tier accepting connections only from defined layers.
- **Data:** databases, storage systems, and services holding sensitive data.
- **Management:** bastions, configuration tools, control gear, and security tooling.
- **Users/guests/specialized devices:** zones with differing trust levels or monitoring requirements.

Enforce **default deny** at appropriate policy points: open only flows with real business need. In cloud, segmentation can use security groups, workload policies, or firewall services; on-premises, VLANs/VRFs, ACLs, and firewalls. Distinguish **separating routing domains** from **controlling access**: different VLANs or subnets do not guarantee traffic between them is filtered.

### 4.2. Authenticate connection identity and protect data

**IP addresses alone do not prove caller identity.** Applications should authenticate users or workloads appropriately; service-to-service connections can use mTLS, workload identity, or protected tokens with authorization checks.

- Use **TLS/HTTPS** on legs needing confidentiality and endpoint verification; validate certificates and hostnames.
- Use **IPsec** or appropriate tunnel protections between domains when the threat model demands network-layer encryption.
- Apply **IAM, RBAC, and least privilege** to both human administrators and service identities.
- Separate admin accounts from standard user accounts; enforce **MFA** and privileged access controls.
- Manage **keys, secrets, and certificates** with clear lifecycles, permissions, and revocation.

A private circuit reduces exposure to the public Internet in certain respects, yet **does not automatically encrypt payloads**. Conversely, a VPN that encrypts traffic still requires routing controls, authorization, and endpoint protection at both ends.

### 4.3. Observe traffic and detect intrusions

Sensor placement matters as much as the tool itself:

| Data type | On-premises | Cloud/hybrid | Purpose |
| --- | --- | --- | --- |
| Network flow/connection logs | NetFlow/IPFIX, firewall logs, router logs | VPC/VNet flow logs, gateway/firewall logs | Identify source, dest, port, direction, allow/deny, and time anomalies |
| DNS logs | Internal DNS resolvers | Resolvers, private DNS, DNS forwarding | Spot anomalous queries, wrong domains, or resolution failures |
| IDS/IPS | TAP/SPAN or inline sensors | Available network sensors, service IDS, NDR/host sensors | Detect attack signatures within observable traffic |
| Application/TLS logs | Reverse proxies, API gateways, apps | Load balancers, ingress, gateways, service mesh | Correlate network events with requests and app identities |
| Control-plane audit | Firewall, VPN, switch change logs | Cloud audit logs, IAM events, policy changes | Track who modified routes, rules, or permissions |

Packet captures and IDS/IPS cannot always inspect contents inside TLS or IPsec. Payload analysis requires appropriate observation points and compliance with data-handling policies; in many cases, **metadata plus application logs** provide more practical investigative value. Synchronize clocks, enforce retention policies, and restrict access to logs holding sensitive data.

### 4.4. Ensure availability and resilience

Outages can originate from **hardware**, **links**, **certificates**, **DNS**, **routes**, **overload**, **providers**, or **misconfiguration**. Architectures must:

- Identify single points of failure: firewalls, VPN gateways, ISP circuits, private interconnects, deployment zones, DNS resolvers.
- Design **appropriate redundancy** and test failover under realistic scenarios.
- Bound load using rate limits, timeouts, quotas, circuit breakers, and DDoS mitigations.
- Measure operational health **end-to-end**, not just single-server status.
- Test **partial failures**: one side receives no replies, one link fails while another stays up, or DNS returns stale records.

## 5. How do security responsibilities shift?

**On-premises:** the organization must secure server rooms, ports, physical gear, firmware, OSes, firewall configs, routing, permissions, and monitoring, except duties contracted out. A single misconfiguration on a core switch can impact multiple services at once.

**Cloud:** the provider secures the infrastructure layers it operates, while the customer configures and operates everything within its control. The **shared responsibility** line differs across IaaS, PaaS, and SaaS. For instance, the provider manages hypervisor hardware, but does not decide whether a customer application opens TCP/5432 to the Internet.

**Hybrid:** responsibility spans multiple teams and domains. If communication between on-premises ERP and a cloud API fails, network, cloud, application teams, and circuit providers may all need to coordinate. Document **owners for routes, DNS, firewall policies, VPNs, certificates, logging, and incident response**.

Every trust model obeys one rule: **every connection and action must be authenticated, authorized, and monitored according to risk**. Being "on the LAN" or "inside the VPC" is merely context, never grounds for unconditional trust.

## 6. Designing secure hybrid connectivity

Hybrid unlocks existing systems alongside cloud services, yet typically introduces the highest integration risk. Address these areas systematically.

### 6.1. Addressing, routes, and routing domains

Suppose:

| Domain | Example CIDR | Role |
| --- | --- | --- |
| Data center | 10.10.0.0/16 | On-premises infrastructure |
| ERP subnet | 10.10.30.0/24 | ERP accessed from cloud |
| Cloud VPC | 10.20.0.0/16 | Cloud application virtual network |
| Cloud API subnet | 10.20.10.0/24 | Services calling ERP |
| Cloud DB subnet | 10.20.20.0/24 | Cloud private database |

These are **non-overlapping** private IPv4 ranges in this example. In production, use IPAM or address registries to avoid overlaps across offices, user VPNs, VPCs, and partner networks. When two domains overlap CIDRs, direct routing cannot unambiguously identify targets; NAT or renumbering are design workarounds requiring careful evaluation.

If API `10.20.10.20` needs to call ERP `10.10.30.10`, verify at minimum:

1. Cloud route tables have a path to **10.10.30.0/24** via the right hybrid gateway.
2. On-premises has a return route to **10.20.10.0/24** over the matching link.
3. Firewalls and policies on both sides permit **exact source, destination, protocol, and port**; never open all of 10.0.0.0/8 out of convenience.
4. Whether NAT occurs along any hop, and whether firewalls see the expected source identity.
5. With multiple links or gateways, whether path selection and failover avoid **asymmetric routing** that breaks stateful firewalls.

**BGP** is commonly used to exchange dynamic routes across supported hybrid links. However, successful route advertisement does not prove the target service authorizes access or is healthy. Filter advertised/received prefixes, control path selection, and guard against route leaks.

### 6.2. DNS and service discovery

An organization may use internal names such as **erp.corp.example** on-premises and **api.internal.example** in the cloud. Decide:

- Which resolver is authoritative for each namespace; whether **conditional forwarding** or private DNS zones are used?
- Where DNS queries between domains travel and whether firewalls permit them?
- When services change IPs or fail over across regions, could DNS caches/TTLs keep clients hitting old IPs?
- Is there risk of misconfigured **split-horizon DNS** resolving the same name to unintended addresses?
- Are logs available to separate DNS failures from routing failures?

DNSSEC authenticates signed DNS data within deployed scope; **it does not encrypt queries**. Encrypting DNS requires mechanisms such as DoT/DoH where appropriate, balanced against internal visibility and resolver policies.

### 6.3. Performance, MTU, and failure handling

On-premises ↔ cloud links add latency and WAN dependencies. IPsec tunnels add header overhead, reducing **effective MTU**. Small pings succeeding does not prove TLS handshakes, file uploads, or long transactions will run reliably.

Evaluate:

- Round-trip time, packet loss, jitter, throughput, and concurrent connection counts.
- MTU/PMTUD, fragmentation risks, or blocked ICMP needed for path discovery.
- Timeouts across applications, proxies, firewalls, VPNs, and services; timeout hierarchies must align.
- Retries, idempotency, queuing, caching, and behavior when on-premises temporarily disconnects.
- Capacity and availability of **both primary and backup links**.

Never "fix" connection errors by disabling TLS verification, opening the firewall wide, or turning off logging. Those shortcuts mask root causes and expand attack surface.

### 6.4. Do not turn a hybrid link into a flat LAN

A site-to-site VPN builds an IP path between two sides, not blanket mutual trust among all hosts. Enforce policies at the **interconnect** and **inside each domain**:

- Specify which cloud source groups may reach which on-premises targets.
- Open only approved business ports; prohibit unnecessary admin flows.
- Log route/policy changes and anomalous connections.
- Separate admin access paths from application data paths.
- Where needed, enforce workload authentication and TLS/mTLS **inside the tunnel**.

This reflects core **Zero Trust** thinking: authorize per request identity and context and continuously verify within system capabilities, rather than trusting an entire domain because a VPN connects it.

## 7. Threat modeling across environments

A practical approach answers: **what are the assets, who might attack, where are the entry points, where does data travel, and what controls prevent, detect, or recover?**

| Environment | Attack / failure scenario | CIA impact | Controls to evaluate |
| --- | --- | --- | --- |
| On-premises | Malware-infected user host scans and pivots laterally to DB | Confidentiality, integrity, availability | User/server segmentation, east–west firewalls, EDR, monitoring |
| On-premises | Perimeter firewall fails or ISP circuit drops | Availability | HA, redundant ISP, failover monitoring, outage drills |
| Cloud | Security policy/route exposes admin ports or DB to Internet | Confidentiality, integrity | Least privilege, config checks, asset inventory, change alerts |
| Cloud | Over-privileged cloud identity has keys leaked | All three | Least-privilege IAM, secret rotation, human MFA, API audits, anomaly detection |
| Hybrid | Mis-advertised routes send traffic off-path or drop return paths | Availability; potential confidentiality impact | Prefix filtering, route reviews, flow monitoring, path analysis |
| Hybrid | Firewall opened wide across both networks during VPN setup | Confidentiality, integrity, availability | Scope only required flows, app auth, rule reviews |
| Hybrid | VPN is up but ERP DNS fails to resolve | Availability | DNS forwarding, resolver monitoring, bidirectional resolution checks |

**Preventive controls** (such as segmentation) must pair with **detective** (logs, IDS/IPS, anomaly monitoring) and **corrective/recovery** controls (config backups, runbooks, redundancy). No single measure stops every attack or outage.

## 8. Case study: moving an ordering app to the cloud while keeping ERP in the data center

### 8.1. Context

A company runs its ERP in a data center and wants to move its frontend and ordering API to the cloud to scale with traffic. The ERP database and several internal workflows remain on-premises.

Requirements:

1. Internet customers access only the public frontend/API over HTTPS.
2. The cloud API may call **only specific ERP endpoints** for inventory checks and order recording.
3. Internet users must never directly reach the ERP, databases, or management networks.
4. During hybrid link outages, the system must fail gracefully or queue work per business rules without recording duplicate orders.
5. Operations staff can pinpoint whether an error sits in DNS, routing, VPN, firewalls, the application, or the ERP.

### 8.2. Flow diagram

~~~mermaid
flowchart LR
    C["Customers"] -->|"HTTPS 443"| W["Cloud WAF + Load Balancer"]
    W -->|"TLS 8443"| A["Cloud Order API"]
    A -->|"TLS 5432"| D[("Cloud Order DB")]
    A -->|"TLS 443 / VPN or private link"| H["Hybrid Gateway"]
    H --> F["On-prem Firewall"]
    F -->|"TLS 443"| E["ERP API"]
    O["Operations team"] --> MON["Logs + Metrics + Traces"]
    MON -.-> A
    MON -.-> H
    MON -.-> F
~~~

Ports above are **illustrative assumptions for this lesson**, not defaults for every product. In production, take ports and protocols from the actual system design.

### 8.3. Building a flow matrix before configuring

| Source | Destination | Example protocol/port | Policy | Justification |
| --- | --- | --- | --- | --- |
| Internet | Public load balancer | TCP/443 | Restricted allow with WAF/DDoS protection | Customer app access |
| Load balancer | Private Order API | TCP/8443 (TLS) | Allow from LB identity/source set | Forward requests to app |
| Order API | Cloud Order DB | TCP/5432 (TLS) | Allow from authorized app | Query order data |
| Order API 10.20.10.20 | ERP API 10.10.30.10 | TCP/443 (TLS) | Allow via hybrid gateway | Business sync |
| Internet | ERP API | Any port | Deny | Never expose ERP |
| Regular user LAN | Databases/admin gear | Default deny | Deny except approved exceptions | Prevent lateral access |

Scope access by resource groups, workload identities, and application policies where supported. IP/port tables are the minimum layer and do not replace API authentication and authorization.

### 8.4. Failure scenarios to drill

**Scenario A — VPN disconnects:** Cloud API cannot reach ERP. The app needs timeouts, circuit breakers, and bounded retries; queue asynchronously only if business logic permits. Use idempotency keys or equivalents to avoid duplicate orders once connectivity returns.

**Scenario B — Forward route works, return route broken:** VPN reports "up," yet TCP handshakes never complete. Check routes at both ends, firewall state, NAT, and asymmetric routing; do not blame the app from a timeout symptom alone.

**Scenario C — ERP changes IP:** Cloud still resolves the old hostname due to forwarding/caches or stale DNS records. Check resolvers in cloud and on-prem, TTLs, private zone resolution, and matching firewall rules.

**Scenario D — A cloud instance is compromised:** If network policy is overly broad, an attacker could reach the ERP over the hybrid link. Restrict sources, destinations, and ports; authenticate the API calling ERP; monitor anomalous flows and maintain a rapid link-isolation plan.

## 9. Verification workflow when connectivity fails or compromise is suspected

Run the checks below **within systems you are authorized to administer**, from the actual vantage point of the client, API, or gateway. Commands are examples; equivalent tools exist on other OSes and cloud platforms.

### 9.1. Check domain names and the application layer

~~~bash
# Check whether the host resolves the domain name
nslookup api.internal.example

# Check TLS handshake and HTTP response of the API
curl -Iv https://api.internal.example/
~~~

If DNS does not return the expected IP, investigate resolvers, private zones, and forwarding first. If the IP is right but TLS fails, check paths, firewalls, endpoints, and certificates. HTTP 401/403 indicates an application-layer response with an auth/authz issue, not "the network is down."

### 9.2. Check connectivity, routing, and logs

~~~bash
# On Linux: inspect expected route to target
ip route get 10.10.30.10

# On Linux: test TCP port from an authorized source host
nc -vz -w 5 10.10.30.10 443

# On Windows PowerShell: test TCP port
Test-NetConnection 10.10.30.10 -Port 443
~~~

These tests **do not prove** live application traffic follows policy or stays encrypted. To confirm, reconcile paths against route tables, security policies, firewall/VPN logs, flow logs, and actual TLS validation. A failed ping does not prove TCP/443 is broken because ICMP may be blocked.

### 9.3. Suggested diagnostic order

1. **Source and destination identity:** what is the true source host, what IP did the target resolve to, is NAT involved?
2. **Domain names:** does DNS answer accurately from each network domain?
3. **Routing:** do forward and return routes exist? Are there CIDR overlaps or mismatched route advertisements?
4. **Access controls:** do firewalls, security groups, ACLs, network policies, and gateways allow the exact flow?
5. **Encryption and authentication:** is the tunnel up with the right peer? Are TLS cert/hostname valid? Are workload auth and app permissions right?
6. **Responsiveness:** is the service listening on the port, are dependencies up, and are latency/timeouts/capacity healthy?
7. **Evidence:** correlate timestamped logs across both domains, update diagrams, and record changes made.

This order distinguishes **network reachability**, **security policy**, **TLS**, **application authorization**, and **availability** issues.

## 10. Choosing a model for your system

The choice reflects concrete business and risk requirements:

| Design question | When worth considering | Security details to clarify |
| --- | --- | --- |
| Specialized systems, industrial gear, or hard-to-move local dependencies? | On-premises or hybrid | OT/IT segmentation, admin access, outbound link controls |
| Need rapid web scaling and multi-region deployment? | Cloud or hybrid | IAM, virtual networking, WAF/DDoS, IaC, configuration governance |
| Data/dependencies must stay in data center while new apps run in cloud? | Hybrid | Secure interconnects, DNS, routing, authz, latency, WAN-outage behavior |
| High resilience requirements? | Any model with proper redundancy | Define SLOs, test failover, DR plan, eliminate single points of failure |
| Want simpler network operations? | Consider managed services and current team capacity | Provider/customer split, monitoring, visibility/control limits |
| Regulatory data-residency and access requirements? | Evaluate by regulation and risk, never by deployment location alone | Data location, contracts, encryption, IAM, audits, backups, compliance evidence |

Do not pick on-premises thinking "inside our building is safe," or cloud thinking "the provider secures everything." **How well controls, operations, and recovery are executed** determines actual security.

## 11. Common misconceptions

1. **"Private networks are completely trustworthy."** Private IPs/VLANs/VPCs do not prove user or workload identity; authentication, authorization, and east–west controls remain necessary.
2. **"A VPN creates a completely secure network."** A VPN protects the configured tunnel scope; endpoint flaws, bad routes, and over-broad access still create risk.
3. **"Private links are always encrypted."** Private connectivity is a path property; confidentiality and integrity require specific cryptographic protocols.
4. **"Cloud firewalls replace application controls."** IP/port filtering cannot stop malformed business inputs or valid identities lacking object permissions.
5. **"Having a VPC/VNet isolates every service."** Inspect subnets, routes, public endpoints, policies, and links to external networks.
6. **"Hybrid just means setting up a VPN."** You must design non-overlapping CIDRs, bidirectional routes, DNS, allowed flows, monitoring, performance, and failover.
7. **"VPN up means the app works."** The tunnel can be up while routing, firewalls, DNS, TLS, or the application itself still fails.
8. **"Multi-region deployment gives automatic redundancy."** Redundancy works only if data replication, DNS, traffic steering, and failover drills actually work.

## 12. Self-check questions

**Question 1.** A cloud database has no public IP, yet the security policy allows every host in the VPC to connect. Is the database segmented under least privilege?

**Suggested answer:** Not necessarily. It avoids some direct Internet paths, yet VPC-wide access is far too broad if only a specific application needs access. Restrict sources by workload group/identity and required port.

**Question 2.** A company's cloud VPC uses 10.10.0.0/16, overlapping its data center network. What must be resolved before connecting a VPN?

**Suggested answer:** Resolve the CIDR overlap via re-IP planning or controlled address translation/routing design. Otherwise overlapping targets will misroute; verify both forward and return paths.

**Question 3.** A private circuit connects data center and cloud. Can TLS be dropped when transmitting customer data?

**Suggested answer:** You cannot infer that from the circuit type. Evaluate confidentiality, integrity, endpoint identity, intermediary visibility, and actual cryptographic mechanisms. TLS or equivalent channel protection is usually still needed.

**Question 4.** The VPN is connected and DNS returns the right IP, yet the Order API times out calling the ERP. What three cause groups should be checked next?

**Suggested answer:** (1) Bidirectional routes/NAT/asymmetric routing; (2) firewalls, security policies, destination ports; (3) ERP service health, TLS, timeouts, and latency. Check logs at intersection points to locate the failing leg.

**Question 5.** A cloud admin has permission to edit routes and open security groups. Is that a data-plane or control-plane risk?

**Suggested answer:** Modifying resources is a **control-plane** privilege. Changes affect the **data plane** by allowing or blocking traffic, requiring least-privilege IAM, MFA, auditing, and change controls.

## 13. Secure network architecture checklist

Before placing an on-premises, cloud, or hybrid system into production, verify:

- [ ] Accurate **diagrams of network domains, trust boundaries, and real data flows** exist.
- [ ] An **inventory** of sources/destinations, CIDR blocks, services, and owners exists.
- [ ] Every required flow has a **source–destination–protocol–port matrix** and default-deny rules.
- [ ] User, application, data, and management networks are **appropriately segmented and filtered**.
- [ ] Sensitive transport channels use **encryption, endpoint authentication, and key/certificate management** as required.
- [ ] Human identities, service identities, and privileges follow **least privilege** with audit logging.
- [ ] Hybrid setups verify **non-overlapping CIDRs, bidirectional routes, DNS, NAT, MTU, tunnels, and failover**.
- [ ] Sufficient **flow logs, firewall/VPN logs, DNS logs, and application traces** exist for cross-domain debugging.
- [ ] Intrusion detection, rate limiting, edge protection, and **incident response runbooks** are established.
- [ ] Tested from user/application perspectives with real fault drills, not just a "healthy" dashboard.

**Core takeaway:** On-premises, cloud, and hybrid are three ways of organizing and connecting infrastructure with different operational boundaries. To secure networks, understand **packet paths**, **policy enforcement points**, **encryption termination points**, **authorized identities**, and **monitoring evidence**. Whenever moving workloads or bridging two environments, re-evaluate those factors at every hop rather than carrying old trust assumptions into a new environment.
