# Private Endpoints and Private Service Access in Cloud Network Security

An enterprise migrates its order-management application to the cloud. The application runs inside a private network, while its database, object storage, and key-management service are cloud-provider-managed services. The deployment team wants workloads to access those services **without traversing the public Internet**, and without opening the database to anyone who simply knows its URL. They enable a feature labeled "private endpoint", observe the service domain resolving to a `10.x.x.x` address, and conclude the system is secure.

That conclusion is incomplete. A connection using a private IP can still use **compromised credentials**, originate from an **unauthorized subnet**, rely on **misconfigured DNS**, or reach a service whose **public endpoint** remains enabled. Conversely, a path to a cloud service's public IP does not always cross the open Internet the way many assume: several platforms support provider-backbone access mechanisms that **do not allocate a private endpoint IP**.

**Private endpoints and private service access** are models enabling connectivity from a service consumer network to a cloud-managed or producer-hosted service via private/provider-controlled networking. Security assessments must distinguish **routing, DNS, network permissions, IAM, encryption, and application authorization**.

This lesson belongs to the **Cloud Network Security** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects directly to VPC/VNet segmentation, firewalls, VPN/Interconnect, IDS/IPS, TLS/PKI, DNS protection, network threat modeling, and cloud monitoring.

**Core principle:** **private connectivity does not imply private authorization, end-to-end encryption, or disabled public access**. Those three properties must be verified and enforced independently.

## 1. Learning objectives

After this lesson, you should be able to:

1. Distinguish **private endpoint, private service access, service endpoint, gateway endpoint, private peering**, and **Private Google Access** in proper context.
2. Map the path consumer → private connectivity → managed service and identify its **trust boundaries**.
3. Compare the roles of **AWS PrivateLink, Azure Private Link / Private Endpoint, GCP Private Service Connect (PSC)**, and **GCP Private Services Access (PSA)**.
4. Design **private DNS**, routing, security group/NSG/firewall rules, service policies, IAM, and TLS for applications consuming cloud services.
5. Explain why **a private IP or a single DNS answer cannot prove** there is no public exposure.
6. Analyze risks from public fallback, split-horizon DNS, non-transitive peering, overly broad IAM, endpoint approvals, and multi-tenant isolation.
7. Build positive/negative test matrices, observability plans, troubleshooting workflows, and change procedures with rollback.

## 2. Consumer and producer model: who actually trusts whom?

The **consumer** is the VPC/VNet, workload, or enterprise network wanting to use a service. The **producer** is the target service: a managed database, cloud service API, storage, an internal platform team's service, or a partner-published service.

~~~mermaid
flowchart LR
    subgraph CON["Consumer: application network zone"]
        APP["Workload / app"]
        DNS["Private DNS / resolver"]
        POLICY["Subnet, firewall, identity"]
    end
    subgraph PROVIDER["Cloud network fabric"]
        PE["Private endpoint / service access mechanism"]
        FABRIC["Provider network / connection control"]
    end
    subgraph PROD["Producer: target service"]
        SERVICE["Managed service / published API"]
        AUTH["Service IAM / DB auth / application AuthZ"]
    end
    APP --> DNS
    APP --> POLICY
    POLICY --> PE
    PE --> FABRIC
    FABRIC --> SERVICE
    SERVICE --> AUTH
~~~

This diagram is a **logical model**, not a claim that every private connectivity option creates an identical network interface. Some mechanisms allocate a **private IP in a consumer subnet**, some use **routes to service prefixes**, and others bridge **network domains**. Always check specific documentation and resource types rather than relying on the keyword "private".

### 2.1. Five minimum trust boundaries

| Boundary | Security question | Example controls |
|---|---|---|
| **Workload → VPC/VNet** | Which Pod/VM may initiate connections? | Namespace/workload identity, host firewall, security group, network policy |
| **VPC/VNet → endpoint** | Which IPs/ports are reachable? Do alternate paths exist? | Subnets, routes, endpoint-level network policies, firewalls, egress controls |
| **Consumer → producer** | Who can create/approve connections? Which target service is actually published? | Endpoint connection approval, producer allowlists, service attachments, IAM |
| **Connection → service API** | Which identity can read/modify data? | IAM, DB logins, OAuth, mTLS, object-level authorization |
| **Operator → control plane** | Who can create endpoints, edit DNS, enable public access, or modify policies? | RBAC/IAM, change approvals, IaC reviews, cloud audit logs |

The label "private" mainly describes part of the **network path**. It never removes the need to verify **workload identity and resource permissions**.

## 3. Cross-platform terminology matrix

| Platform & technology | Core mechanism | Creates private IP on consumer side? | Common confusion |
|---|---|---|---|
| **AWS PrivateLink — interface VPC endpoint** | Endpoint network interfaces in VPC subnets connecting to supported services | **Yes**, private IP on endpoint ENI | Differs from VPC peering and gateway endpoints |
| **AWS gateway VPC endpoint** | Route-table target allowing a VPC to reach supported services like Amazon S3/DynamoDB | **Not** an interface endpoint ENI | Uses route tables and service prefix lists, not a private NIC per service |
| **AWS Gateway Load Balancer endpoint** | Endpoint steering flows through supported traffic-inspection appliances | Has endpoint ENI; different purpose from service interface endpoints | Not a general method to access managed APIs |
| **Azure Private Endpoint** | Private IP in a VNet subnet mapped to a resource or subresource via Azure Private Link | **Yes** | Azure service endpoints are a distinct mechanism |
| **Azure Private Link Service** | Producer publishes its own service via the Private Link Service model | Consumers can create Private Endpoints to the published service | Producer-side Private Link Service is not the consumer's Private Endpoint |
| **Azure Virtual Network service endpoint** | Integrates subnet/VNet identity into access rules of supported Azure services over Azure backbone | **Not** a Private Endpoint IP for the service | The service may still retain a public-address endpoint |
| **GCP Private Service Connect (PSC) endpoint** | Consumer uses a forwarding rule / internal address to reach a published service or supported Google APIs | **Yes**, internal address per endpoint config | Not general VPC Network Peering |
| **GCP Private Services Access (PSA)** | Private service networking via an allocated IP range and VPC Network Peering to Google-managed service networks | Not a per-service PSC endpoint | Commonly used for Cloud SQL private IP and select managed services |
| **GCP Private Google Access** | VMs without external IPs reach supported Google APIs via Google routing/network conditions | No per-API PSC endpoint required | Not synonymous with PSA or PSC |

**Cloud-specific identification is essential.** When a team says "we turned on private service access", immediately ask **which cloud, which service, which resource type, which DNS path, and which route**.

### 3.1. Three questions before picking a technology

1. **Which mechanisms does the target service support?** Not every managed service supports every endpoint type.
2. **Who manages the endpoint?** The cloud vendor, an internal team, another tenant, or a partner?
3. **What is the objective?** Eliminating public exposure, restricting egress, avoiding IP overlap, enabling hybrid access, sharing multi-tenant APIs, or shrinking routing surface?

## 4. AWS: PrivateLink, interface endpoints, and gateway endpoints

### 4.1. Interface VPC endpoints

**AWS PrivateLink** enables access to supported services through an **interface VPC endpoint**. The endpoint provisions **network interfaces with private IPs** inside configured subnets/AZs, backed by network, approval, and policy controls depending on the service type.

~~~mermaid
flowchart LR
    subgraph VPC["Consumer VPC"]
        VM["EC2 / workload"]
        ENI["Interface endpoint ENI: private IP"]
        RES["VPC DNS resolver"]
    end
    subgraph AWS["AWS provider network"]
        LINK["PrivateLink connection"]
        SVC["AWS service or endpoint service"]
    end
    VM --> RES
    VM -->|"HTTPS / service protocol"| ENI
    ENI --> LINK --> SVC
~~~

A typical benefit is allowing workloads to reach **supported services** without traditional Internet egress for that flow. However:

- Endpoints must reside in subnets/AZs, VPCs, and regions supported by the service; topology and reachability vary by service.
- **Security groups** attached to the interface endpoint ENI must permit necessary traffic; workload-side SGs, NACLs, and host firewalls still matter.
- If the endpoint supports **private DNS**, standard service names can resolve to the private endpoint IP from matching VPC/resolver scopes; verify private DNS and VPC DNS support flags.
- **Endpoint policies** (where supported by the endpoint/service) constrain resources/actions further, yet **do not replace** IAM identity policies, resource policies, or service authentication.
- When consuming a third-party **endpoint service**, verify service name/owner, connection acceptance, and which producer receives the data.
- Endpoints can incur **hourly and data-processing charges**; consult actual pricing by region and service type.

### 4.2. Gateway VPC endpoints differ from interface endpoints

For supported services such as S3 and DynamoDB, a **gateway endpoint** uses **route tables** inside the VPC to steer traffic to the service over AWS's routing mechanism.

~~~text
Workload in subnet attached to route table
  -> DNS resolves AWS service name
  -> Route table matches service prefix list -> gateway endpoint target
  -> AWS service evaluates applicable policies
~~~

Key differences:

| Attribute | Interface endpoint | Gateway endpoint |
|---|---|---|
| Private ENI in subnet | Yes | No (not an interface-endpoint model) |
| Primary path selection | Send to endpoint IP / private DNS, network controls | Route table entry for service prefix list / endpoint target |
| Security group on endpoint | Yes, on endpoint ENI | No SG attached to gateway endpoint |
| Private DNS override | Yes on supported interface services | Does not operate like interface private DNS |
| Hybrid access | Can be designed via VPN/Direct Connect and DNS/routing where supported | Gateway endpoint is not an on-prem VPN/peering endpoint target outside the VPC |
| Endpoint policy | Depends on supported service type | Uses endpoint policy where supported |

**Do not assume "to access S3 privately from on-prem, just add a gateway endpoint"**: gateway endpoints serve subnets inside that VPC with matching routes, and do not carry on-premises traffic across VPN/Direct Connect as a target NIC. Hybrid architectures require choosing an appropriate endpoint type, proxy, or service path.

### 4.3. IAM remains an independent requirement

For example, an EC2 instance having a route to S3 through an endpoint **does not mean** its instance role may read every bucket. Combine:

- **Identity-based IAM policies** on the calling principal.
- **Bucket/resource policies** where appropriate, optionally restricting caller sources using supported VPC/endpoint conditions.
- **Endpoint policies** as an extra constraint layer where supported.
- Other service controls: encryption, object ACL/ownership, and auditing per architecture.

Never add an `aws:SourceVpce` condition to a resource policy without evaluating impact on admins, console access, automation, replication, or other legitimate callers. A faulty resource policy can break production; canary test and keep recovery paths ready.

## 5. Azure: Private Endpoint, Private Link Service, and service endpoints

### 5.1. Azure Private Endpoint

An **Azure Private Endpoint** is a network interface holding a **private IP inside a VNet** for reaching an Azure Private Link-supported resource or subresource, such as a storage or database service.

~~~mermaid
flowchart LR
    subgraph VNET["Consumer Azure VNet"]
        APP["VM / AKS workload"]
        DNS["Private DNS Zone + resolver"]
        PE["Private Endpoint NIC"]
    end
    LINK["Azure Private Link"]
    PAAS["PaaS resource / subresource"]
    APP --> DNS
    APP --> PE --> LINK --> PAAS
~~~

Points to understand:

1. **Endpoint connections** may require approval depending on resource ownership and authorization flows. Creating the NIC does not mean the provider accepted the connection.
2. One resource may expose **multiple subresources/group IDs** (e.g., blob, file, dfs depending on service). An endpoint for one subresource does not automatically cover related service endpoints.
3. Properly linked **Private DNS zones** ensure service names resolve to private IPs. For Storage blob, the private-link DNS zone typically follows `privatelink.blob.core.windows.net`; verify exact service and DNS requirements against current docs.
4. **Public network access** on the target resource must be checked and restricted **separately**. Creating a Private Endpoint does not automatically disable the public endpoint.
5. **NSGs, UDRs, and private endpoint network policies** behave according to subnet settings and platform features; never assume default NSGs or routes automatically apply to a Private Endpoint NIC.
6. Azure RBAC, data-plane credentials, storage access keys/SAS, or database authentication must still be secured per service.

### 5.2. Service endpoints differ from Private Endpoints

**Azure Virtual Network service endpoints** support select Azure services and let resource firewalls restrict access by **configured subnet/VNet**, carrying traffic across Azure's backbone. However, a service endpoint **does not place a private IP for the PaaS resource inside the consumer subnet** like a Private Endpoint does.

| Criterion | Azure service endpoint | Azure Private Endpoint |
|---|---|---|
| Service endpoint has private IP in consumer subnet | No (not a Private Endpoint model) | Yes |
| Resource firewall can match subnet/VNet identity | Yes on supported services | Uses private connection and matching policies |
| Private-link DNS zone is central | Not the same model | Typically critical |
| Reachable from on-prem via private endpoint IP | Does not natively satisfy that need | Can be designed via VPN/ExpressRoute and proper DNS |
| Must evaluate public network access | Yes | **Yes**, independently of endpoint creation |

**Azure Private Link Service** is the **producer capability for publishing its own service** (typically behind supported load balancing) so consumers can attach Private Endpoints. Do not confuse Private Link Service with Private Endpoint.

### 5.3. Typical mistake: enabling private DNS insufficiently

Suppose `orders-db.example.test` is a custom app alias CNAMEd to a cloud-managed FQDN. When creating the Private Endpoint, an admin creates a manual private DNS record in one VNet, forgets to link the zone to a second VNet, and omits conditional forwarding from on-prem.

Result:

- Workloads in VNet A receive the private IP.
- Workloads in VNet B still resolve the public endpoint or hit NXDOMAIN depending on DNS paths.
- On-prem hosts over VPN query public DNS and receive unintended answers.

**Verify DNS results from every source network**, rather than running `nslookup` from a single VM near the endpoint.

## 6. GCP: Private Service Connect vs. Private Services Access

### 6.1. Private Service Connect (PSC)

**GCP Private Service Connect** lets consumers connect privately to **published producer services** or **supported Google APIs**, commonly via a forwarding rule holding an internal IP inside the consumer VPC.

~~~mermaid
flowchart LR
    subgraph CVPC["Consumer VPC"]
        CLIENT["GCE / GKE / workload"]
        PSC["PSC endpoint: internal forwarding rule/IP"]
        CDNS["Private DNS mapping"]
    end
    subgraph PROD["Producer / Google APIs"]
        ATTACH["Service attachment or API bundle"]
        APP["Published service"]
    end
    CLIENT --> CDNS
    CLIENT --> PSC --> ATTACH --> APP
~~~

A PSC endpoint to a producer service targets a **service attachment** governed by accept/reject/consumer permissions per producer config. PSC for **Google APIs** uses different targets and DNS semantics; never treat every PSC endpoint as connecting to a partner-built service attachment.

Notes:

- PSC is **service-oriented connectivity**, not blanket L3 subnet routing like VPC Network Peering.
- Producers can enforce consumer approvals, connection/capacity limits, and product-supported policies.
- Consumers control private IPs/DNS, permitted source networks, and API IAM where required.
- Accessing from on-prem or peered networks requires evaluating **PSC endpoint reachability, routing, hybrid networking, and DNS**; never assume PSC automatically chains across all peerings.
- PSC endpoint variants and PSC backend/published-service architectures differ; avoid lumping features into one default setup.

### 6.2. Private Services Access (PSA)

**Private Services Access** refers to a model using a **private service networking connection**, involving **VPC Network Peering** to a Google-managed service network along with an **allocated IP range** for managed-service resources. It appears frequently when provisioning **private IPs for Cloud SQL** and certain managed services.

~~~mermaid
flowchart LR
    subgraph USER["Consumer VPC"]
        VM["Workload"]
        RANGE["Allocated private services IP range"]
    end
    PEER["Private service networking / VPC Peering"]
    subgraph SERV["Service producer VPC / managed services"]
        DB["Cloud SQL private IP / managed resource"]
    end
    VM --> PEER --> DB
    RANGE -.->|"Allocates range for service networking"| DB
~~~

Do not create a Private Services Access connection expecting it to behave like a **PSC forwarding rule for arbitrary APIs**. PSA brings allocated-prefix requirements, peering, service networking, and **VPC Peering routing / non-transitivity rules** that must be checked per managed service.

### 6.3. Private Google Access (PGA) is a third model

**Private Google Access** allows eligible workloads (e.g., VMs without external IPs) to reach **supported Google APIs/services** across Google's network when subnets, DNS, routes, and firewalls are properly configured.

- PGA **does not create a per-API PSC endpoint**.
- DNS/VIP options for Google APIs include `private.googleapis.com` or `restricted.googleapis.com` depending on policy and service requirements; configure appropriately and verify service support.
- The "private access" feature name does not mean every FQDN resolves to an **RFC 1918 address**.
- API IAM, service perimeters/organization policies (where used), and credentials remain independent controls.

### 6.4. Table to avoid confusing GCP services

| Requirement | Mechanism to evaluate | Do not assume |
|---|---|---|
| Private VM calling Google APIs | Private Google Access or PSC for Google APIs per design | "A private VM IP suffices; no DNS/route needed" |
| Managed DB with private IP via service networking | Private Services Access where the service uses it | "PSA is a PSC endpoint" |
| Consumer needs a producer's published service | Private Service Connect endpoint / service attachment | "It routes to the entire producer VPC" |
| Full L3 connectivity between two VPCs | Peering/VPN/Interconnect per need | "PSC replaces every peering topology" |
| On-prem to cloud managed service | Hybrid route + DNS + compatible service mechanism | "Toggling private settings lets on-prem connect automatically" |

## 7. Comparing AWS, Azure, and GCP across one scenario

**Scenario:** An order-processing API needs private access to a managed service (storage/database), and the app must not use that service's public endpoint.

| Concern | AWS | Azure | GCP |
|---|---|---|---|
| Choosing the mechanism | Interface endpoint/PrivateLink, gateway endpoint, or service-specific option | Private Endpoint via Azure Private Link if supported by PaaS | PSC endpoint or PSA/PGA depending on service and path |
| Consumer attachment | Private ENI for interface; route-table target for gateway | Private Endpoint NIC / private IP | PSC forwarding rule / private IP; PSA private service networking |
| DNS | Private DNS / VPC resolver / Resolver rules per type | Private DNS Zone, VNet links, conditional forwarders | Private Cloud DNS, PSC DNS, API DNS/PSA semantics |
| Networking & egress | Security groups, NACLs, routes, policies | NSGs/UDRs/subnet PE network policies where applicable, firewalls | VPC firewalls, routes, service attachment/peering policies |
| Restricting public access | IAM/resource policy and service public endpoint state | Public network access toggle + resource firewall rules | Public IP / authorized networks / service policy per managed service |
| Identity | IAM principals + service policies/credentials | Entra/RBAC or data-plane identity/credentials per service | IAM / service accounts and service auth |
| Hybrid | VPN / Direct Connect + proper endpoint/DNS routes | VPN / ExpressRoute + private DNS/routing | Cloud VPN / Interconnect + connectivity/DNS per PSC/PSA |

**There is no one-to-one formula** across columns. Similar goals **do not guarantee identical DNS, billing, approval, region, AZ, or security enforcement behavior**.

## 8. DNS is critical for private endpoints

### 8.1. Intended DNS path

Suppose the application calls `orders-db.example.test`, mapped via managed DNS to the official service name configured for private connectivity. Intended flow:

~~~mermaid
sequenceDiagram
    participant W as App in private subnet
    participant R as VPC/VNet resolver
    participant Z as Private DNS policy / zone
    participant E as Private endpoint / private service
    participant S as Managed service
    W->>R: Resolve service name
    R->>Z: Select view/zone by source and policy
    Z-->>R: Managed private address/record
    R-->>W: Appropriate DNS answer
    W->>E: Connect to permitted address
    E->>S: Traffic over private connectivity
    S-->>W: Result per identity/TLS/service policy
~~~

This illustrates an **endpoint with private-IP DNS mapping**. AWS gateway endpoints or GCP PSA/PGA differ in routing/DNS mechanics; not every private connection returns the IP of an **endpoint NIC**.

### 8.2. Common private DNS mistakes

| Situation | Symptom | Risk |
|---|---|---|
| Private DNS zone unlinked from VPC/VNet | One network sees private IP; another gets public IP/NXDOMAIN | Public fallback or outage |
| On-prem resolver lacks zone forwarding | VPN/ExpressRoute is up, yet FQDN fails to resolve properly | Clients attempt public endpoint |
| Wrong CNAME/subresource | Storage blob works while file/dfs fails | Missing dedicated route/private endpoint for subresource |
| Overlapping private zone | Private zone shadows other service names | NXDOMAIN or misrouting within zone |
| Hardcoded private IP | Endpoint recreation, AZ shift, or DR breaks callers | Fragile failover and poor auditability |
| Client uses custom DoH / custom resolver | Bypasses corporate split DNS | Misses private records, leaks queries, skirts policy |
| Stale record TTL/cache | Post-migration clients retain old public/private answers | Misrouted traffic and hard-to-reproduce bugs |
| Correct DNS, broken firewall | Name resolves to private IP yet TCP times out | Misdiagnosed as DNS error when SG/NSG/route blocks it |

**Never treat "DNS returned `10.x`" as proof packets reach the right producer.** That IP could belong to a different endpoint, a private load balancer, an overlapping range, or an unapproved service. Correlate **resource IDs, endpoint connections, routes, and service audits**.

### 8.3. Split-horizon DNS for hybrid networks

Across on-premises and multiple VPCs/VNets:

~~~mermaid
flowchart TD
    ON["On-prem client"] --> FOR["On-prem resolver"]
    FOR -->|"Conditional forward approved zone"| CLOUD["Cloud inbound resolver / DNS forwarding"]
    CLOUD --> PZ["Private zone / service DNS"]
    PZ --> IP["Private IP / intended service path"]
    ON --> VPN["Site-to-site VPN / Direct Connect / ExpressRoute / Interconnect"]
    VPN --> IP
~~~

DNS forwarding and **network routing** are separate aspects:

- The resolver must be **authorized to return** private names to the source network.
- The client must have **routes and firewall permissions** to reach the endpoint IP or service network.
- On-prem and cloud CIDRs must not overlap outside designed NAT/VRF schemes.
- Outbound forwarding must prevent DNS recursion loops and **never expose private zones publicly**.
- Multi-region/multi-endpoint services require testing DR policies and TTL behavior upfront.

## 9. Routing, peering, and non-transitivity limits

A private endpoint is not a **general router** connecting a consumer VPC/VNet to all producer networks. Verify:

1. Is the endpoint reachable from **every intended source**: same VPC, peered VPCs, transit networks, on-prem, or VPN clients?
2. Are route lookups and return paths valid?
3. Are Transit Gateway, VNet peering, hub-and-spoke, Cloud Router, or NCC involved and supported?
4. Does the endpoint mechanism impose **region, AZ, subnet, or account/project/subscription** limits?
5. Do SGs/NSGs/firewalls apply directly to the **endpoint IP** or only workload interfaces?
6. With peering, does **non-transitivity** stop network A from reaching C via B?

### 9.1. Peering is bilateral, not automatic transit

Traditional VPC/VNet peering does not automatically allow transitive routing. For example:

~~~text
On-prem -- VPN --> Network A -- Peering --> Service network B

Do not automatically conclude:
  "Path exists to Network A" => "transits peering to all addresses in B".

Verify:
  - Does the service mechanism support hybrid access?
  - Route import/export, reserved ranges, and return paths?
  - Do service/network policies allow the source network?
~~~

Especially with **GCP Private Services Access**, VPC Network Peering constraints, route advertisements, and managed-service boundaries matter heavily. With **PSC**, the endpoint binds to a specific service, so it cannot carry arbitrary L3 traffic from consumers across all producer subnets.

### 9.2. IP overlap and multi-tenancy

In hybrid or multi-tenant environments, two networks may reuse `10.0.0.0/16`. A private endpoint inside one VPC/VNet does not resolve address overlap automatically:

- IPAM must track **project/account/subscription, VPC/VNet, VRF, and prefix**.
- DNS must return addresses **reachable from each caller's network**.
- Paths may require NAT, proxies/service endpoints, or renumbering depending on architecture.
- Audits must tie traffic to **tenant, workload identity, endpoint resource ID, and timestamp**, never IP alone.

## 10. Network controls and identity: defense in depth

### 10.1. Selecting authorized callers to the endpoint

| Layer | Question | Control direction |
|---|---|---|
| **Workload identity** | Is this the exact expected service account/role? | IAM, workload identity, runtime hardening |
| **Endpoint network reachability** | Which subnets/workloads can reach the private IP/port? | SG/NSG/VPC firewall, subnet policies, firewall appliances |
| **Producer acceptance** | Which consumers are permitted to connect? | Approval, service attachment / connection policy |
| **Service API authorization** | Which resources may the principal act upon? | IAM resource policies, DB roles, API authZ |
| **Encryption/authentication** | Does TLS verify the intended peer? | PKI, SAN/hostname validation, mTLS where fitting |
| **Egress restrictions** | Can the workload bypass the private path via Internet? | Disabled public access, egress firewalls/proxies, DNS policies |

**An IAM allow creates no network route**; **a route to a private IP grants no IAM allow**. Both are required for legitimate operation yet govern separate boundaries.

### 10.2. Public network access must be addressed separately

Several PaaS resources permit simultaneously:

- **Private endpoints/connections** for private network callers.
- **Public endpoints** or Internet-accessible firewall rules depending on config.

When **private-only** is required, disable or constrain public access **at the service itself** where supported, backed by firewalls and IAM. Switching DNS from a public IP to a private IP alone never blocks callers targeting the public FQDN/IP directly.

### 10.3. TLS over private connectivity still matters

A private path does not replace **TLS peer authentication**, in-transit encryption, or access authorization:

- Clients must verify the **expected FQDN/certificate SAN** under the managed service's PKI. Pointing DNS to a private IP is never a reason to skip hostname validation.
- Never "fix" TLS errors by setting `verify=false`, dropping SNI, or accepting arbitrary certificates.
- For managed databases, validate server certificates alongside database authentication and authorization.
- For partner-published private APIs, enforce mTLS or application authentication as appropriate.
- Proxies/edge appliances terminating TLS introduce a **new trust boundary**; inspect inter-hop security.

### 10.4. Deny-by-default policy with explicit exceptions

Illustrative logical access matrix:

| Source → destination | Intended access |
|---|---|
| App subnet → private database endpoint | Allow specific DB port for approved service identity |
| App subnet → object storage private service path | Allow needed APIs; IAM scopes buckets/containers |
| Guest/BYOD → private database endpoint | Deny |
| App subnet → public database endpoint | Deny when private-only is mandated |
| Admin role → endpoint management plane | Only via IAM/MFA/change approval |
| Cross-tenant workload → another tenant's endpoint | Deny absent approved sharing relationship |
| CI/CD → create endpoint/DNS policies | Scoped pipeline roles with auditing only |

**Observation principle:** deny testing must never rely solely on "timeout". The target could simply be down; corroborate with firewall decisions, IAM denies, or control-plane state.

## 11. Private endpoints do not solve every egress problem

### 11.1. Is a NAT gateway still needed?

If workloads call a set of cloud services via private endpoints, **those specific flows** may avoid NAT/Internet egress. However, workloads might still require:

- Public software repositories and OS/package updates.
- Public SaaS or partner APIs lacking private connectivity.
- Identity endpoints, certificate revocation checks, telemetry, or bootstrap services designed outside private paths.
- Auxiliary services lacking endpoints or matching DNS/routes.

Never delete NAT/egress blindly just after deploying an endpoint. Build a **dependency inventory and positive/negative tests** first. Conversely, if an environment must have zero Internet egress, lock down all alternate paths including public subnets, IPv6 Internet gateways, proxies, transit routes, and DNS.

### 11.2. Private zone does not replace Zero Trust

A shared private endpoint across an entire VPC is reachable by many workloads. Relying solely on source IP or one broad service account lets any compromised workload access the service. Compensating layers:

1. Short-lived credentials and proper secret management.
2. Service-specific IAM/resource policies scoping actions and resources.
3. Network microsegmentation, security groups, or workload network policies.
4. Auditing data reads/writes and enforcing object-level authorization where needed.
5. Monitoring anomalous egress and unauthorized endpoint/connection creation.

## 12. Threat modeling: 18 risk scenarios

| ID | Risk | Scenario | Defensive controls |
|---|---|---|---|
| C01 | **Public endpoint stays enabled** | App uses private path while external attacker hits public resource | Disable/restrict public access; run public-path negative tests |
| C02 | **Public DNS fallback** | Private zone unlinked; workload resolves public IP | Private DNS/forwarding, endpoint tests, egress denies |
| C03 | **Wrong endpoint/service owner** | Consumer binds to spoofed or unapproved producer/attachment | Verify service ID, producer approval, and IaC review |
| C04 | **Overly broad IAM** | App role reads every bucket/DB despite private routing | Least privilege, resource policies, IAM Access analysis |
| C05 | **Endpoint policy ineffective** | Assumed policy replaces IAM or service lacks support | Check endpoint/service support and effective permissions |
| C06 | **Overly broad port reachability** | Every subnet can reach the private interface | Source-scoped SGs/NSGs/firewalls, workload identities |
| C07 | **Misunderstood peering/transit** | On-prem cannot reach private IP despite VPN link | Verify route support, peering limits, return paths |
| C08 | **RFC 1918 overlap** | One private IP exists in two routing domains | Per-VRF/VPC IPAM, NAT/renumber/proxy where needed |
| C09 | **Private DNS zone shadows valid names** | NXDOMAIN or misresolution from oversized zone | Review DNS scope and run per-source resolver tests |
| C10 | **TLS verification skipped** | Endpoint IP right yet peer cert goes unverified | Hostname/SAN/CA validation, mTLS where fitting |
| C11 | **Stolen credentials** | Attacker accesses data from a legitimate workload | IAM, secret rotation, auditing, anomaly detection |
| C12 | **Cross-tenant exposure** | Misbound endpoint/connection or policy across tenants | Producer approval, resource binding, app-level tenant AuthZ |
| C13 | **Control-plane privilege escalation** | User freely creates endpoints or toggles public access | Least-privilege IAM/RBAC, approvals, cloud audit |
| C14 | **Endpoint deleted/replaced** | Stale IP/DNS cache, single-region/AZ dependency | IaC drift detection, DNS lifecycle, HA/DR tests |
| C15 | **Blind to service data plane** | Monitoring only DNS/endpoint state, ignoring API access | Service audits, DB logs, network flow logs |
| C16 | **Misconfigured hybrid DNS** | On-prem query loops or leaks to public resolvers | Conditional forwarding, split DNS, resolver health |
| C17 | **Unexpected cost or quota limits** | Endpoints placed in too many subnets/AZs, traffic hairpins | Capacity/quotas, cost forecasting, topology review |
| C18 | **IPv6/secondary path bypass** | IPv4 hits private endpoint while client uses public IPv6/proxy | Dual-stack routing/DNS/egress tests, endpoint capability checks |

### 12.1. Hypothetical incident sequence

~~~mermaid
sequenceDiagram
    participant A as Workload in private subnet
    participant D as DNS resolver
    participant P as Public endpoint
    participant E as Private endpoint
    A->>D: Resolve DB FQDN
    D-->>A: Public address because zone was unlinked
    Note over A: Egress firewall/NAT still permits public access
    A->>P: Connects via public path
    P-->>A: Service accepts valid credentials
    Note over E: Private endpoint exists yet sits unused
~~~

**Lesson:** a cloud console displaying an endpoint as "Available/Approved" **does not prove application traffic uses it**. Inspect live DNS answers and actual network paths, and verify public paths are closed if required.

## 13. Designing from a source of truth and Infrastructure as Code

### 13.1. Attributes to track in inventory

| Attribute | Example | Purpose |
|---|---|---|
| Cloud/provider | AWS / Azure / GCP | Avoid applying the wrong endpoint model |
| Account/project/subscription | `prod-app` | Track ownership and boundaries |
| VPC/VNet, subnet, AZ/region | `app-vpc`, `app-subnet-a` | Routing and HA |
| Consumer workload | `orders-api` | Caller scope |
| Producer service ID | Service ARN/ID/resource link | Verify authentic destination |
| Endpoint mechanism | Interface endpoint / Azure PE / PSC / PSA... | Match controls to mechanism |
| Private IP / DNS name / zone | `10.90.12.40`, internal zone | Queries and troubleshooting |
| Routing/security | SG/NSG/firewall/route owner | Network permissions |
| AuthN/AuthZ | IAM role, DB principal, mTLS policy | Resource permissions |
| Public access policy | Disabled or approved exceptions | Prevent unintended exposure |
| Approval/audit | Owner, change ticket, connection state | Control-plane traceability |
| Cost/quota/DR | Endpoint count, traffic, backup region | Operations and recovery |

### 13.2. Reviewable pseudo-policy, not an executable cloud manifest

~~~yaml
# Illustrative specification for design discussion, not an AWS/Azure/GCP schema.
connection:
  workload: orders-api
  environment: production
  cloud: provider-selected-after-service-support-review
  consumer:
    network: app-vpc
    subnetClass: application-private
    identity: orders-api-workload
  producer:
    service: managed-orders-database
    resourceOwner: database-platform-team
    privateConnectivityRequired: true
  endpoint:
    type: approved-service-specific-mechanism
    connectionApproval: required-when-supported
    dns:
      useCanonicalServiceFqdn: true
      privateResolutionRequiredFromApprovedSources: true
    allowedSourceWorkloads:
      - orders-api
    allowedServicePorts:
      - approved-database-port
  publicAccess:
    disabledWhereSupported: true
    fallbackToPublic: false
  security:
    requireTlsPeerVerification: true
    enforceLeastPrivilegeServiceIdentity: true
    denyCrossTenantByDefault: true
  operations:
    owner: network-security-team
    auditChanges: true
    testDnsAndNetworkPath: true
    testIamDeny: true
    testFailoverAndRollback: true
~~~

`approved-database-port`, `app-vpc`, and resource names are **placeholders**. This file cannot be fed directly to Terraform, AWS CloudFormation, Azure Bicep, or GCP Deployment Manager. It documents **decisions that must be translated into concrete resources and policies** with state verification.

### 13.3. Controlled change pipeline

~~~mermaid
flowchart LR
    REQ["Service/private access request"] --> REVIEW["Review service support, identity, cost, DNS, routing"]
    REVIEW --> APPROVE["Producer/owner approval"]
    APPROVE --> IAC["IaC provisions endpoint, DNS, network policies"]
    IAC --> TEST["Positive + negative tests"]
    TEST --> OBS["Audit/flow logs and service logs"]
    OBS --> DRIFT["Drift/rotation/DR review"]
~~~

Across clouds, **creating an endpoint** and **approving a connection** are often independent steps. An IaC pipeline must not declare deployment successful merely because a resource was created if the backend connection stays pending, DNS mismatches, or IAM blocks valid calls.

## 14. Operations: availability, cost, and quotas

### 14.1. High availability is not automatic on every endpoint

Depending on service and region, endpoints may need **multiple subnets/AZs**, private DNS, or dedicated load balancing/failover designs. Verify:

- In which region, AZ, and subnets do endpoint ENIs/NICs/forwarding rules live?
- If one AZ fails, can workloads in surviving AZs still reach the service along intended paths?
- Is the producer service healthy, and are connection/consumer quotas sufficient?
- Does private DNS return surviving endpoints without stale caches?
- During cross-region failover, do domain names, certificates, and IAM change?

"Endpoint available" reports link provisioning state—**not that the app, database, and IAM are all ready**.

### 14.2. Costs to measure

In metered models, costs depend on:

- Endpoint/connection uptime.
- Data volume processed per direction and service type.
- Cross-zone/cross-region transfers and remaining NAT/egress usage.
- DNS resolver endpoints/forwarding, hybrid VPN, or Interconnect.
- Total endpoints across subnets, regions, projects, and tenants.

Never budget from a fixed rule-of-thumb price; billing models, quotas, and free tiers **vary by cloud, service, and region**. Measure actual usage, forecast peaks, and tag owners/cost centers.

### 14.3. Multi-layer telemetry

| Source | Signals to collect | Why |
|---|---|---|
| Cloud audit/control plane | Endpoint create/delete/update, connection approvals, public-access edits | Spot permission shifts or endpoint swaps |
| DNS resolver logs | Query source/network, qname, response/rcode, resolver path | Catch public fallback or NXDOMAIN |
| VPC/VNet flow logs | Source/dest, port, action where available, bytes | Verify endpoint traffic and network denies |
| Firewall/NSG/SG data | Policy versions, allow/deny evidence | Pinpoint network boundaries |
| Service audit logs | API principal, resource, operation, outcome | Verify data permissions beyond network path |
| TLS/application telemetry | Peer identity, handshake errors, DB/API status, latency | Separate PKI issues from app faults |
| Inventory/IaC | Endpoint IDs, private DNS zones, owners, quotas | Catch drift, orphan resources, wrong tenants |

Flow logs may **omit individual packets or endpoint decisions** depending on service and sampling settings. Never expect one log source to prove everything; correlate **cloud audit + DNS + network + service logs**.

## 15. Safe testing with read-only commands

Run tests only on authorized workloads/environments. Names like `orders-db.example.test` and private IPs are illustrative; the commands below **never alter DNS, routes, firewalls, or cloud resources**.

### 15.1. Linux: DNS and route output

~~~bash
# Query DNS using the system resolver if utilities are installed.
getent ahostsv4 orders-db.example.test
getent ahostsv6 orders-db.example.test

# Inspect active addresses and routes.
ip -br address
ip -4 route show
ip -6 route show

# If the lab returns private IP 10.90.12.40, inspect route selection to that IP.
ip route get 10.90.12.40

# Inspect per-link resolver settings when using systemd-resolved.
resolvectl status
~~~

`getent` follows system name-service configuration and may consult multiple name sources besides DNS. `ip route get` describes the OS's routing decision in the current context, **not whether packets actually reach the managed service** or pass service IAM.

### 15.2. Windows: DNS and routes

~~~powershell
# View endpoint addresses, default gateways, and DNS servers.
Get-NetIPConfiguration
Get-DnsClientServerAddress

# Query A/AAAA answers from the configured resolver.
Resolve-DnsName -Name "orders-db.example.test" -Type A
Resolve-DnsName -Name "orders-db.example.test" -Type AAAA

# View active routes, read-only.
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
~~~

On hosts with multiple interfaces, VPNs, or proxies, verify the **actual application process path**. Running a DNS query on an admin laptop cannot substitute for testing from the consuming subnet/VM/Pod.

### 15.3. Inspecting endpoint state on the cloud control plane

Illustrative **read-only** observation commands once properly authorized:

~~~bash
# AWS CLI: list VPC endpoints in the selected account/region.
aws ec2 describe-vpc-endpoints

# Azure CLI: list Private Endpoints in an authorized resource group.
az network private-endpoint list --resource-group <RESOURCE_GROUP>

# GCP CLI: list forwarding rules in a region (may include PSC).
gcloud compute forwarding-rules list --regions=<REGION>
~~~

`<RESOURCE_GROUP>` and `<REGION>` are **placeholders** to replace with actual names. Output can expose sensitive **resource IDs, IPs, service names, and approval statuses**; restrict sharing and log access. `gcloud compute forwarding-rules list` **does not filter strictly to PSC**; inspect targets, forwarding-rule types, and service attachments in real output.

Control-plane endpoint listings **do not prove** DNS, network paths, or service authentication work. Combine them with application and permission checks.

### 15.4. TLS/peer validation

When a private service uses TLS, test handshakes with official clients or protocol-appropriate libraries, verifying **strict hostname/certificate matching**. Never connect straight to a private IP with hostname verification disabled to hide SAN mismatches.

To test against a dedicated lab TLS server:

~~~bash
# Run only against an authorized lab TLS server with a valid CA.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername private-api.example.test \
  -verify_hostname private-api.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -brief
~~~

This command **does not test real cloud endpoints** or evaluate IAM. For managed databases, use official drivers and check service-specific TLS settings rather than assuming every service behaves like HTTPS on port 443.

## 16. Positive/negative test matrix for private connectivity

| ID | Source/context | Test action | Expected result |
|---|---|---|---|
| P01 | Authorized app subnet | Resolve canonical service name | DNS returns expected record on designed private path |
| P02 | Authorized app subnet | Connect on right port to private service | Connection and app call succeed with valid principal |
| N01 | Workload without service IAM | Call API over same network/path | **IAM/DB authorization DENY** |
| N02 | Guest/untrusted subnet | Connect to private endpoint | **Network policy DENY** per architecture |
| N03 | Public Internet source | Call public endpoint of private-only service | **Public network access DENY** when required |
| P03 | Second approved DNS resolver | Resolve FQDN from second VNet/VPC/site | Right private answer and path if permitted |
| N04 | Unauthorized site | Resolve or access private endpoint | No unauthorized access; DNS matches isolation policy |
| P04 | On-prem via supported VPN/Interconnect | Private service access | Routes, DNS, permissions, and return paths work |
| N05 | On-prem lacking route or permission | Attempt access to private service | Blocked per policy, no public fallback |
| N06 | Endpoint/connection pending approval | Attempt use before approval | Connection unusable/unapproved |
| P05 | Endpoint service across AZs when supported | Failover per design | Service stays reachable within target SLO |
| N07 | Alter DNS zone/link in lab | Observe public fallback | Alerted or blocked, never fails over silently to public |
| N08 | Endpoint deleted | App holds stale DNS cache | Fails safely without sending data to wrong destination |
| N09 | Tenant A IAM principal | Call Tenant B resource | Denied at IAM/application layer |
| P06 | Cloud audit | Provision/approve endpoint via valid flow | Owner, ticket, resource ID, and logs recorded |
| N10 | User lacking IAM endpoint permissions | Attempt IaC deployment in lab | Control-plane permission DENY |
| P07 | Valid TLS client | Connect to managed service with right hostname | Certificate/peer validation PASS |
| N11 | Endpoint presents wrong TLS certificate | Application connects | Client rejects; hostname verify stays enabled |
| P08 | Storage/DB private path | Capture flow + API logs | Correlated network/identity/service events |
| N12 | IPv6 / secondary public path | Attempt access to unauthorized public service | Private-only policy not bypassed |
| N13 | Cross-tenant / cross-project | Target wrong PSC attachment / Private Link resource | Connection/resource access denied |
| P09 | DR or region migration | Test new endpoint and DNS | AuthN/AuthZ preserved and no public path exposed |
| N14 | Direct endpoint IP mismatching hostname | Call bypassing service name | TLS validation never disabled to force success |

### 16.1. Interpreting results accurately

- **Private DNS PASS** does not mean **service authorization PASS**.
- **TCP port reachable** does not prove **TLS/DB identity** is valid.
- **TCP timeout** does not prove firewall deny if the target service is down.
- **Absence of public IP in DNS** does not prove the public endpoint is disabled.
- **Private Endpoint approved** does not prove the client actually uses it.
- **Cloud control-plane RBAC DENY** does not replace data-plane IAM/DB authorization.

Record **network source, timestamp, endpoint resource ID, DNS answer, route/flow evidence, principal, service result, and policy version** per test without leaking secrets/tokens.

## 17. Troubleshooting by boundary

| Symptom | Common cause | Useful evidence |
|---|---|---|
| DNS returns unintended public IP | Missing private zone link/forwarder, different resolver | QNAME, resolver path, private DNS zone, TTL |
| NXDOMAIN for private name | Private zone masks domain yet lacks record | Zone scope, record sets, conditional forwarding |
| Private DNS works, TCP times out | SG/NSG/firewall, route, pending approval, listener state | Flow logs, routes, endpoint state, listener health |
| TCP connects, TLS validation fails | SNI/SAN/cert chain mismatch, raw IP connection | TLS library logs, certificate metadata |
| TLS OK yet 403 / permission denied | IAM/resource policy/DB role or service identity | Service audit and principal context |
| One subnet/AZ works, another fails | Endpoint AZ placement, SG, subnet policy, DNS/routes | Source-specific traces, endpoint ENIs/NICs |
| On-prem fails, cloud VM works | DNS conditional forwarding, hybrid routes, peering limits | On-prem DNS answers, VPN/ExpressRoute path |
| One cloud project/tenant fails | Differing approvals, IAM, or endpoint bindings | Resource IDs, connection status, audits |
| Service still publicly reachable | Public network access left on, firewall exceptions | Resource public access settings and negative tests |
| Workload breaks after rotation | Endpoint replaced, stale IP cache, new service cert | IaC diff, DNS TTL, SLO, PKI logs |
| Sudden cost spike | Endpoint count, data processing, cross-zone traffic | Billing + per-endpoint usage |
| Private access enabled yet traffic uses NAT | Routes/DNS not steered privately or unsupported service | NAT flows, resolver logs, API target |

### 17.1. Rapid isolation workflow

~~~mermaid
flowchart TD
    A["App cannot reach managed service"] --> B{"Is endpoint/connection right type & approved?"}
    B -->|"No"| P["Check service type, producer ID, IAM/approval"]
    B -->|"Yes"| D{"Does DNS answer match source?"}
    D -->|"No"| Z["Private zones/links/forwarders/cache"]
    D -->|"Yes"| N{"Are network routes/flows reaching destination?"}
    N -->|"No"| R["Routes, subnet SGs/NSGs/firewalls, hybrid reachability"]
    N -->|"Yes"| T{"Does TLS/peer validation PASS?"}
    T -->|"No"| C["Certificate/SAN/SNI/trust store"]
    T -->|"Yes"| I["Check service IAM/DB AuthZ, quotas, app health"]
    P --> END["Fix with approval, regression test, and monitor"]
    Z --> END
    R --> END
    C --> END
    I --> END
~~~

**Never troubleshoot connectivity by enabling public access, opening `0.0.0.0/0`, or setting `verify=false`** without risk assessment and root-cause analysis. Such shortcuts turn an availability outage into a security incident.

## 18. Auditable private service access deployment workflow

### Step 1 — Identify service and supported mechanisms

Document the service, tier/region, supported private connectivity types on that cloud, availability/approval limits, and producer owner. Never pick "PrivateLink" reflexively just for the name.

### Step 2 — Build data flows and threat model

Diagram workloads, VPCs/VNets, private endpoints or peering, DNS, hybrid connectivity, firewalls, IAM, and backends. Highlight the **public endpoint** and any alternate egress paths.

### Step 3 — Plan IPs, DNS, and routing

Verify IPAM, prefix overlaps, reserved ranges (especially PSA where applicable), VPC/VNet links, DNS forwarding, IPv4/IPv6, on-prem sources, and return routes. Define DR handling before setting static DNS records.

### Step 4 — Provision via IaC and approvals

Create endpoints/connections under least privilege; complete producer acceptance when required. Verify resource IDs, target service attachments, and endpoint policies to avoid approving the wrong producer.

### Step 5 — Apply network restrictions, identity, and TLS

Allow only necessary sources and ports, restrict public network access separately, verify IAM/DB/app roles, and enforce TLS peer verification. Configure audit logging while protecting sensitive fields.

### Step 6 — Run bidirectional tests

Positive: authorized workloads and principals succeed. Negative: unauthorized subnets/tenants/principals are denied; public endpoints are unreachable if required; no DNS/NAT fallback occurs; hybrid networks and IPv6 match expectations.

### Step 7 — Canary rollout and rollback

Test one workload or subnet first. Capture baseline latency, error rates, API denial rates, DNS, flow logs, and billing; define rollback triggers. If reverting DNS/endpoints, avoid accidentally falling back to an unauthorized public path.

### Step 8 — Monitor drift and resource lifecycle

Monitor endpoint approvals, private DNS changes, route/SG/NSG/IAM edits, service public-access states, costs/quotas, certificate rotations, and regional DR. Decommission unused endpoints through owner/retention processes.

## 19. Case study: Database has a private endpoint yet remains publicly accessible

**Hypothetical scenario:** An enterprise runs `orders-api` in private subnet `10.90.10.0/24` connecting to a managed database. They created a private endpoint at `10.90.12.40`. Workloads in the app subnet connect to the DB cleanly, yet monitoring discovers the database's public endpoint is still active. Meanwhile, a VPN-connected branch cannot reach the DB.

| Observation | Questions to ask |
|---|---|
| Workload in app subnet resolves DB to `10.90.12.40` | Which private path/service and identity are actually verified? |
| Branch DNS query returns public IP | Are conditional forwarding and private DNS scopes configured properly? |
| DB public firewall still allows a broad IP range | Does this violate the private-only requirement? |
| Another workload in the same VPC lacks DB role permissions | Does network reachability mean it can log in to the DB? |
| Private endpoint was just approved | Does approval prove the right producer and live app usage? |
| Adding a new cloud service later | Does it use the same private endpoint type or a different mechanism? |

### 19.1. Design requirements

1. Map at least **five trust boundaries** from `orders-api` to the DB, labeling DNS, network routes, and service auth.
2. Distinguish **DNS returning a private IP**, **TCP reachability**, **TLS peer identity**, and **DB authorization**.
3. Propose how to clarify and remove unauthorized public endpoints **without breaking legitimate automation**.
4. Explain why a branch has VPN access into the VPC/VNet yet lacks private DNS/routes to the managed service.
5. Design at least three positive and three negative tests, including a public-path test and an IAM/DB deny test.
6. If targeting AWS, Azure, or GCP, specify the **exact service mechanism** instead of using generic "private access".

### 19.2. Reference solution hints

- **DNS/private IP** only suggests the intended path. Cross-check **endpoint ID/target service, routes/flows, and service logs** to confirm real traffic.
- An approved endpoint **does not disable public network access** automatically; update service firewall/public access via change control while verifying impacts on legitimate CI/CD, admin, backup, or DR principals.
- Branches need **hybrid reachability, return paths, and private DNS forwarding**. With GCP PSA or peering-based setups, account for non-transitive routing limits; with AWS gateway endpoints, do not expect on-prem to target them directly.
- Identity remains independent: principals lacking DB grants should fail login even when TCP ports are reachable and TLS passes.
- Positive: authorized workload connects to DB, internal DNS resolves accurately, authorized hybrid site connects. Negative: unauthorized principal denied by DB, public Internet blocked from DB, unauthorized tenant/guest subnet blocked from private endpoint.
- Mechanism selection: AWS interface vs. gateway endpoints **depend on the service**; Azure Private Endpoint differs from service endpoint; GCP PSC differs from PSA and PGA. Always verify service support and producer ownership.

## 20. Private endpoint and private service access checklist

- [ ] **Cloud, service, and exact mechanism** identified: AWS interface/gateway endpoint, Azure Private Endpoint/service endpoint, GCP PSC/PSA/PGA.
- [ ] Consumer/producer, network permissions, service IAM, and application authorization clearly separated.
- [ ] TLS endpoints, DNS FQDNs, hostname validation, and connection approvals explicitly defined.
- [ ] Accounts/projects/subscriptions, VPCs/VNets, subnets, regions/AZs, tenants, and resource owners inventoried.
- [ ] Known whether the endpoint is an IP NIC/forwarding rule, route-table target, or private service networking peering.
- [ ] IPAM checked for prefix overlaps, allocated PSA ranges, and VPN/on-prem/cloud routes.
- [ ] Private DNS/links/forwarding tested from **every authorized source**, not just one VM.
- [ ] Endpoint IPs not hardcoded where DNS/lifecycle can rotate and canonical FQDNs are supported.
- [ ] Private DNS never equated with valid network paths or service identities.
- [ ] Endpoint connections approved with the verified producer; service attachments/resource bindings checked.
- [ ] SGs/NSGs/VPC firewalls/subnet policies match the endpoint mechanism and actual data path.
- [ ] Azure Private Endpoint NSG/UDR behavior verified against subnet policies rather than assumed.
- [ ] Managed service public network access disabled/restricted independently when private-only is mandated.
- [ ] No unauthorized fallback via public DNS/NAT/Internet egress if the private endpoint fails.
- [ ] IAM/resource policies/DB roles/service accounts follow least privilege, never trusting source IP alone.
- [ ] TLS hostname/certificate validation retained when switching from public IPs to private IPs.
- [ ] Hybrid connectivity, peering non-transitivity, return paths, and consumer reachability verified.
- [ ] IPv4/IPv6, dual-stack, and secondary public paths tested where supported.
- [ ] Positive tests cover authorized workloads; negative tests verify blocks on unauthorized principals, subnets, tenants, and Internet.
- [ ] Control-plane audits, DNS/flow logs, and service API/DB logs correlated by resource IDs.
- [ ] HA/DR, region/AZ placement, quotas, time/volume costs, and recovery tested.
- [ ] All endpoint, DNS, IAM, route, and public-access edits flow through IaC, reviews, and change tickets.
- [ ] Rollback plans avoid re-opening forbidden public paths and are validated post-failover.
- [ ] Security is never declared solely because an endpoint reads "Available", DNS returns RFC 1918, or TCP connects.

**Key takeaway:** **Private endpoints and private service access narrow or steer network paths to cloud services; they do not grant permission to use those services.** Secure architecture verifies **each cloud's exact mechanism, the true producer, DNS and routing from every source, network policies, IAM/DB authorization, TLS peer identity, actual public exposure, and observability/recovery**. Only when all of those layers align with policy does "private" become a verifiable security property rather than just a resource name.
