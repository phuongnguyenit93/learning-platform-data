# What is a network boundary and how is it defined?

A system can run across many different networks and environments: the Internet, office networks, cloud networks, Kubernetes clusters, data centers, VPN connections, and partner networks. These components should not be treated as a single zone. Each zone has its own assets, users, exposure levels, and connectivity rules. A **network boundary** is the dividing point between network zones or connectivity domains where policy determines which traffic is allowed to pass, in which direction, and under what conditions.

In attack surface management, network boundaries help answer practical questions: which assets are reachable from the Internet; which servers can connect to databases; which workloads can call cloud management services; which zone partner connections enter; and how far a compromised account or workstation can reach. Mapping these boundaries helps inventory exposure points, define testing scope, detect redundant connections, and prioritize narrowing an actor's paths.

## 1. Network boundary, network zone, and network perimeter

These concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| **Network zone** | A group of assets sharing similar connectivity characteristics or access policies | Public zone, application zone, data zone, administration zone |
| **Network boundary** | A point or control layer separating zones and enforcing traffic policies | Firewall between the application zone and data zone; security group restricting connections to a server |
| **Network perimeter** | A boundary used to describe the network scope of an organization or system relative to the outside | Connections from the Internet into the corporate network |
| **Network segmentation** | The practice of dividing a network into smaller zones and restricting connectivity between them | Separating user, server, administrative, and database networks |
| **Trust boundary** | Point where data, identities, or permissions cross between domains of differing trust levels | A service receiving data from a partner or a workload using a cloud identity |

Network boundaries often support enforcing a trust boundary, though the two concepts do not overlap completely. Two workloads may reside in the same subnet yet still belong to different trust domains because they use different identities, data, or owners. Conversely, a trust boundary may be enforced across multiple layers: network, identity, application-layer authentication, and data policies.

A network boundary also does not have to be a physical wall. It can be a firewall, router, route table, security group, network policy, gateway, private endpoint, or a combination of cloud mechanisms. In modern architectures, an application may not have a single perimeter; services are distributed across multiple cloud accounts, network zones, and providers.

## 2. Types of network boundaries to include in the map

When surveying the attack surface, classify boundaries by traffic direction and connection purpose. A system typically has several types coexisting.

### 2.1. Internet ingress boundaries (north-south ingress)

This is where traffic from the Internet or external networks enters the system. Common components include DNS, CDN, WAF, load balancers, API gateways, reverse proxies, perimeter firewalls, and VPN gateways.

For each entry point, record the published domain name or address, protocol and port, target service, environment, filtering mechanisms, authentication requirements at relevant layers, and owner. Distinguish a public IP address from an actually reachable service: firewalls, routing, listeners, and gateway configurations all affect reachability.

### 2.2. Boundaries between internal zones (east-west)

East-west traffic is traffic between servers, services, or workloads inside the environment. Examples: frontend calling backend, backend querying a database, order service sending messages to a message broker, or workloads calling a secrets management service.

A flat internal network allowing many components to connect freely can increase the blast radius when one machine is compromised. Therefore, determine which asset groups genuinely need to communicate, which protocols are used, and whether connections are restricted by source, destination, or workload identity.

### 2.3. Outbound boundaries (egress)

Egress is traffic leaving the system to the Internet, partners, or external services. These connections may serve software updates, sending emails, calling payment APIs, downloading packages, or sending data to analytics platforms.

If every server is allowed to connect arbitrarily to the Internet, a compromised workload can easily contact external infrastructure or exfiltrate data. The map must clearly state allowed outbound sources, destinations or destination groups, protocols, business purposes, DNS/proxy controls, and where logs are stored. The list of permitted destinations should have an owner and be reviewed periodically.

### 2.4. Administrative and control boundaries

Administrative channels typically carry higher impact privileges than normal application traffic. Examples include SSH, RDP, bastion hosts, administrative VPNs, cloud consoles, control plane APIs, Kubernetes API servers, and network device interfaces.

Separate administrative paths from user-serving paths, restrict access sources, require strong authentication, and log activities. Do not leave management interfaces broadly reachable simply because they sit on the internal network. Inventory emergency access paths and privileged accounts as well.

### 2.5. Boundaries across cloud, data centers, and partners

In hybrid or multi-cloud environments, boundaries may lie at site-to-site VPNs, dedicated connections, transit gateways, VPC/VNet peering, private links, or partner integration gateways. Identify both parties owning the connection, address ranges, routing, filtering policies, authentication mechanisms, and operational responsibilities.

A private connection does not equate to absolute trust. A private connection can bring traffic from a partner's network close to internal assets; advertised ranges and access permissions must be limited to the intended purpose.

### 2.6. Boundaries in containers and Kubernetes

In container platforms, boundaries can appear between nodes, namespaces, pods, services, and the control plane. Examine network policies, ingress controllers, service exposure, API server access permissions, connections to metadata services, and pod egress paths.

A namespace is a resource organization mechanism; merely placing two workloads in different namespaces does not automatically prove traffic between them is blocked. Network policies and the actual behavior of the network plugin in use must be verified.

## 3. Defining network boundaries from architecture and actual configuration

Architecture diagrams are a starting point, but insufficient on their own to conclude access scope. Boundaries can change due to route tables, firewall rules, security groups, peering, listeners, or automated configurations deployed after the diagram was created. Combine multiple evidence sources and record the verification timestamp.

### Step 1: Lock down survey scope

Specify the systems, cloud accounts, environments, geographic regions, networks, clusters, and organizations involved. Distinguish production from development, staging, sandbox, and management networks. Identify vendor or partner networks connected to the surveyed scope.

The scope must also describe assets outside direct ownership that connect to or can affect the system. Document assumptions and visibility limits to avoid treating an uninventoried portion as nonexistent.

### Step 2: Collect the catalog of zones and connectivity components

Reconcile network diagrams, CMDB, or asset catalogs with data from cloud accounts, VPCs/VNets, subnets, route tables, firewalls, security groups, load balancers, DNS, VPNs, proxies, gateways, and container platforms. Add relevant partner, vendor, and SaaS connections.

For each zone, record name, purpose, environment, address range or network identifier, owner, criticality, key assets, and how it connects to other zones. Not every IP address needs to be listed in the overview document if managed in a dedicated inventory system; include clear enough references for lookup.

### Step 3: Record flows crossing each boundary

For each flow, identify source, destination, direction, protocol, port, purpose, associated identity, transmitted data, and control mechanisms. Distinguish business-required flows from flows existing only due to default configurations or deployment history.

A rule allowing `0.0.0.0/0` to a listener does not fully describe reachability on its own. Cross-check listeners, routing, rules across network layers, gateway policies, and target service configurations. Similarly, an overly broad internal rule can create unintended connections across multiple zones.

### Step 4: Identify control points and owners

Mark where policies are enforced: physical or virtual firewalls, ACLs, security groups, network ACLs, cloud firewalls, network policies, proxies, WAFs, or gateways. Record the team responsible for changing rules, the team owning destination assets, and the connection approval process.

If a flow traverses multiple control layers, document each meaningful layer. Do not assume a single firewall protects the entire path.

### Step 5: Reconcile against running state

Compare documentation with deployed configurations and authorized observational data such as flow logs, firewall logs, DNS logs, or platform telemetry. Verify that connections documented as necessary are active and prohibited connections do not appear unexpectedly.

Active scanning or connection testing may only be performed on authorized address ranges, time windows, and systems. For partner or vendor assets, obtain corresponding scope and approval.

## 4. Information template for a network boundary

A useful map must show not only where the boundary lies, but also which policies apply and who is accountable. The following structure can be used in a CMDB, configuration management system, or architecture documentation:

| Field | Content to record |
|---|---|
| Boundary ID and name | Unique identifier, recognizable name |
| Source zone and destination zone | Two separated network domains |
| Related assets | Gateways, firewalls, workloads, or services crossing the boundary |
| Traffic direction | Ingress, egress, or east-west; one-way or two-way |
| Protocol and port | Specify protocols, ports, and relevant listeners |
| Purpose | Business or operational need for the connection |
| Policy | Allow/deny rules, source, destination, and identity conditions |
| Data and sensitivity level | Types of data allowed to cross the boundary |
| Owners | Network management team and service owners |
| Evidence | Configuration source, logs, or approval tickets |
| Last verified | Timestamp, verifier, and outcome |

For example, instead of writing "backend can connect to database," describe "the production backend workload group is permitted to open TCP connections to the production database listener on the approved port; user networks and development workloads have no corresponding connection path; rules are managed by the platform team and verified via configuration and flow logs." Concrete descriptions allow readers to evaluate access scope and inspect evidence.

## 5. Example: network zoning for an online store

Suppose an online store has a public website, API, order service, database, administrative system, and deployment pipeline. The primary zones and flows can be modeled as follows:

~~~mermaid
flowchart LR
    Internet["Internet / customers"] --> Edge["Edge zone: CDN, WAF, Load Balancer"]
    Edge --> App["Application zone: Web and API"]
    App --> Data["Data zone: Database"]
    App --> Queue["Integration zone: Message Broker"]
    Queue --> Worker["Processing zone: Worker"]
    Worker --> Data
    Admin["Admin network / Bastion"] --> Control["Control Plane / admin servers"]
    Control --> App
    Partner["Payment partner network"] --> PartnerGW["Integration gateway"]
    PartnerGW --> App
    CI["CI/CD"] --> Registry["Artifact Registry"]
    Registry --> App
~~~

The diagram above is a conceptual model. When deployed, one zone may span multiple subnets or cloud accounts, and a component may have multiple network interfaces. Actual routing and policy details must be added before using the diagram as the basis for configuration changes.

Questions to answer for this model:

- Can the Internet connect directly to the database or workers, or only to listeners in the edge zone?
- Can the API access every port on the database or only the required listener?
- Are workers allowed arbitrary Internet access, or only to approved services?
- Are partner connections restricted to the integration gateway and required APIs?
- Is the administrative network separated from customer access paths? Who is allowed into the bastion?
- Under what privileges can the pipeline access the control plane or production servers?

### An attack path that can arise from overly broad boundaries

Suppose an application server is compromised. If network rules allow every machine in the application subnet to connect to all ports on the database, an actor can probe more data services than the application requires. If the same subnet also hosts highly privileged workers, lateral movement can expand further.

In that scenario, the issue is not solely that the application server had a vulnerability. Boundary configuration enabled a single compromised point to reach many other assets. Paths can be reduced by separating workload groups, restricting sources and destinations, allowing only necessary protocols, using appropriate service identities, and monitoring anomalous connections. Network controls complement application-layer authentication and authorization; they do not replace checking permissions on every request and every piece of data.

## 6. Principles for secure network boundary design

When designing or reviewing boundaries, apply the following principles:

1. **Only open connections with a clear purpose.** Every flow must have a business justification, owner, and defined destination.
2. **Deny by default, permit by need.** Broad or temporary rules need an expiration, an accountable person, and a revocation plan.
3. **Restrict both ingress and egress.** Controlling inbound traffic reduces exposure; controlling outbound traffic limits unintended communications and data exfiltration paths.
4. **Segment by function and criticality.** Separate user, application, data, administrative, build, and test zones when privileges or risks differ.
5. **Reduce lateral movement.** A workload should reach only the services it needs, even when components share a private network.
6. **Protect administrative paths separately.** Use restricted access sources, strong authentication, logging, and proper access provisioning processes.
7. **Combine networking with identity.** Verify workload or user identity where appropriate; network location is not sole proof of trust.
8. **Monitor changes and configuration drift.** New rules, peering, routes, or services becoming public must be detected, approved, and updated in the map.

Not every system needs to be split into a huge number of subnets or use the exact same control product. Design must balance isolation level, operational complexity, latency, availability, and observability. What matters is that every significant connection path has a clear purpose, scope, and accountable owner.

## 7. Verifying and tracking boundaries over time

Network boundaries can change when deploying new services, adding subnets, opening listeners, updating routes, connecting cloud accounts, or granting partner access. Therefore, mapping must be tied to the change lifecycle.

A practical review process can include:

- **Before change:** identify source zone, destination zone, protocol, purpose, owner, and impact on existing boundaries.
- **Upon approval:** verify rules constrain the proper source/destination, have an expiration if temporary, and have a rollback plan.
- **After deployment:** reconcile actual configuration, test required connectivity, and confirm unauthorized paths remain blocked.
- **Periodically:** review unused rules, unowned egress destinations, expired partner connections, and overly broad administrative access.
- **During incidents:** use the map and logs to identify zones potentially reached, then narrow the investigation scope based on evidence.

Helpful management metrics include the number of approved flows without an owner, rules permitting overly broad sources or destinations, unverified public connections, overdue temporary connections, and the percentage of boundaries with recent verification evidence. These metrics must be evaluated alongside asset criticality and data quality; fewer rules alone do not prove a system is more secure.

## 8. Common mistakes

- **Assuming the internal network is trusted:** internal machines, VPN accounts, or workloads can still be compromised.
- **Examining only inbound traffic:** ignoring egress and east-west connections can leave significant attack paths open.
- **Treating a subnet as a complete security boundary:** a subnet is only part of the architecture; routes, rules, and enforcement policies must be verified.
- **Confusing a private connection with a secure connection:** private peering or VPNs still require restricting network ranges, services, and identities.
- **Overlooking the control plane:** cloud, Kubernetes, and CI/CD management paths can impact many assets without serving user traffic.
- **Failing to check running configurations:** outdated diagrams may not reflect current rules or connections.
- **Omitting owners and review dates:** rules persist long after the original need ends.
- **Relying entirely on firewalls:** network controls do not replace authentication, authorization, encryption, and application-layer controls.

## 9. Self-check

1. For an API published only behind a load balancer, which network boundaries must be documented from the Internet to the target service?
2. Why must both east-west and egress traffic be controlled if an application server is compromised?
3. Is a VPN connection from a partner into the cloud sufficient grounds to allow access to an entire internal subnet? What additional information is needed?
4. Are two pods in different namespaces guaranteed to be network-isolated? Which configuration sources and evidence would you use to verify?
5. When a temporary firewall rule is opened for incident response, what information must be recorded to ensure the rule is reviewed and revoked?

Once you can answer these questions, you can describe network boundaries as policy-enforced dividing points between connectivity zones, identify permitted flows, and evaluate each asset's reachability scope. This provides the foundation for inventorying network attack surfaces, limiting actor movement paths, and maintaining proper testing scope as architectures evolve.
