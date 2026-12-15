# Private DNS Zones: Designing Secure Internal Name Resolution

**A private DNS zone** is a DNS namespace served exclusively to **authorized networks or resolvers**, rather than publishing its records through DNS publicly queryable from the Internet. Private DNS zones allow applications, VMs, containers, and corporate networks to locate internal service addresses without hardcoding static IPs in source code.

For example, an application in a production network queries **orders.prod.corp.example** and receives the private IP **10.30.20.15** from internal DNS. External Internet users cannot query the same private zone via ordinary public DNS resolution. However, **not publishing a DNS record does not mean the endpoint is protected by firewalls or authentication**: if the service remains reachable via another network path, private DNS does not block access.

This lesson belongs to the **DNS security** chapter of **SECURITY_NETWORK_SECURITY**. Deploying private zones directly connects to network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networking, and cloud infrastructure. The goal is to model DNS flows, govern trust boundaries, diagnose name resolution failures, and build secure, available, and observable DNS architectures.

> **Lesson conventions:** names under the **example** domain (e.g., corp.example, app.corp.example) are illustrative; addresses in `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are TEST-NET documentation ranges. In real deployments, use organization-owned domains and approved network IPs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **DNS zones**, authoritative DNS servers, recursive resolvers, DNS caches, and private DNS zones.
2. Explain **split-horizon DNS** when the same name yields different answers depending on network/resolver.
3. Design private zone links with VPCs/VNets/corporate networks, including DNS forwarding over VPN, leased lines, or hybrid networks.
4. Interpret A, AAAA, CNAME, PTR, TXT, SRV, SOA, and NS records, along with TTL and negative caching.
5. Identify risks such as **DNS shadowing, overlapping zones, internal name exposure, DNS hijacking, unauthorized record edits, and DNS exfiltration**.
6. Distinguish query access controls, **DNSSEC**, DoT/DoH, network ACLs, and application authentication.
7. Test queries from the right network and resolver; pinpoint causes of NXDOMAIN, timeouts, wrong IPs, or stale DNS caches.
8. Establish logging, change permissions, testing, and recovery plans for private DNS zones in multi-network environments.

## 2. DNS Fundamentals You Need First

### 2.1. DNS Operates as a Chain of Components

When an application wants to reach **orders.prod.corp.example**, participating components may include:

1. **Application and OS:** initiate the name resolution request; the OS may consult a cache, hosts file, or multiple resolvers.
2. **Stub resolver:** client-side component forwarding the DNS request to a configured resolver, typically over UDP/TCP 53 for classic DNS.
3. **Recursive / caching resolver:** retrieves the answer from cache or via forwarding/recursion policies; typically an enterprise, cloud, or cluster DNS service.
4. **Authoritative DNS server:** authoritative data source for a specific DNS zone; answers from the records it manages.
5. **Client cache:** retains results for a window governed by TTL, resolver policies, and OS rules.

Not every query traverses all steps. Resolvers may hold cached answers; cloud DNS may provide authoritative/private zones and recursion as a managed service rather than a single standalone server. Likewise, a forwarder may hand queries off to another resolver instead of querying public DNS directly.

### 2.2. Resolver vs. Authoritative Server

| Component | Function | Example Decision |
| --- | --- | --- |
| **Authoritative server** | Owns answers for a zone | Which IP maps to orders.prod.corp.example in zone prod.corp.example? |
| **Recursive resolver** | Finds and caches answers for clients | On cache miss, forward to internal DNS or recurse externally? |
| **Forwarder** | Routes matching queries to another resolver | Queries for *.corp.example must go to corporate DNS |
| **Stub resolver** | Requests DNS on behalf of applications | Which DNS server does the OS use for this name? |
| **DNS cache** | Speeds lookups and reduces repetitive queries | Is an unexpired positive entry or negative (NXDOMAIN) entry cached? |

A **private zone is not a VPN** and does not create network routing to the returned IP. Once the client receives A/AAAA, TCP/UDP/ICMP packets to that IP still must pass routes, firewalls, ACLs, security groups, and application authentication.

### 2.3. Common Record Types

| Record | Illustrative Example | Meaning |
| --- | --- | --- |
| **A** | orders.prod.corp.example → 10.30.20.15 | Name to IPv4 address |
| **AAAA** | orders.prod.corp.example → fd12:3456:789a:20::15 | Name to IPv6 address |
| **CNAME** | api.prod.corp.example → gateway.prod.corp.example | Alias to another DNS name |
| **NS** | prod.corp.example → authoritative nameservers | Declares authoritative nameservers for zone/delegation per design |
| **SOA** | serial, refresh, retry, expire, minimum | Zone management metadata and DNS timing parameters |
| **TXT** | Text data serving a defined mechanism | Not a secret record by default; any authorized querying client can read it |
| **SRV** | Service name → target and port | Service discovery when supported by protocol/client |
| **PTR** | IP in reverse zone → hostname | Reverse lookup; does not replace identity authentication |

**Never store tokens, passwords, or private keys in TXT records.** Private zones only scope resolution to intended networks—they are not secret vaults. If an owner name has a CNAME, obey DNS rules prohibiting conflicting record types at the same owner name unless explicitly allowed by protocol exceptions. Vendor alias/ANAME features at zone apexes are platform-specific, not portable standard record types.

## 3. What Is a Private DNS Zone and How Private Is It?

A private zone typically has three properties:

1. **Internal record data** managed on private authoritative DNS or a query-scoped DNS service.
2. **Visibility scope** bound to approved networks, VPCs/VNets, DNS views, resolvers, or forwarder policies.
3. **Reachability to resolver/authoritative services** governed by routing, ACLs, firewalls, and IAM/identity controls for administration.

Example diagram:

~~~mermaid
flowchart LR
    U["Internal users\nVPN / office"] --> R["Corporate DNS resolver"]
    V["Workload in VPC/VNet"] --> C["Cloud recursive resolver"]
    R -->|"Conditional forwarding\ncorp.example"| I["Internal resolver endpoint"]
    I --> P[("Private zone\nprod.corp.example")]
    C -->|"Zone association"| P
    C -->|"Names outside private zone"| X["DNS recursion / public"]
    Z["Internet client"] --> PR["Public resolver"]
    PR --> PZ["Public DNS view\nwithout private records"]
~~~

Arrows represent **name resolution paths**, not application paths to servers. External Internet clients may still learn internal names through other channels (logs, leaked docs, certificate metadata, or disclosures), yet normally **cannot query private records over public DNS** when properly configured. Never rely on name secrecy as your sole defense.

### 3.1. Private Does Not Mean Private IPs Only

Private zones frequently return RFC1918 IPv4 or ULA IPv6 addresses, yet **a zone's privacy is defined by query visibility scope**, not by forcing A/AAAA values to be private IPs. Some architectures store internal names pointing to controlled public IPs or private-link endpoints. Conversely, publishing a public DNS A record pointing to `10.0.0.0/8` **does not make a public zone private** and merely leaks internal addressing layouts.

### 3.2. Split-Horizon DNS and Split-View

**Split-horizon DNS** returns different answers for the same DNS name based on **view/network scope/resolver**. For example:

| Query Vantage | Queried Name | Expected Result |
| --- | --- | --- |
| Employee host via VPN → internal resolver | portal.corp.example | A = 10.30.10.20 |
| Host in prod VPC → cloud private resolver | portal.corp.example | A = 10.30.10.20 or matching private endpoint |
| Internet client → public recursive resolver | portal.corp.example | Non-existent publicly, or a distinct public IP if designed |
| Staging workload → staging environment resolver | portal.corp.example | May not exist or returns staging endpoint per policy |

Split DNS allows using the **same HTTPS hostname** inside and outside the network when needed, yet makes testing more complex: a DNS query succeeding in VPC A does not prove VPC B or a VPN client sees the same answer.

When **public and private zones share the same name**, resolvers typically prefer the private zone for associated clients. In many platforms, a name **missing from the selected private zone** returns a negative answer rather than automatically falling back to look up the record in public DNS. Exact zone selection, overlap precedence, and forwarding rules are platform-dependent: **never assume automatic public DNS fallback**.

### 3.3. A Private DNS Zone Is Not Application Access Authorization

Suppose internal DNS resolves **db.prod.corp.example → 10.30.40.10**. Anyone who learns `10.30.40.10` can still attempt to connect directly without querying DNS. To block unauthorized connections, enforce:

- **Segmentation/microsegmentation, firewalls, network ACLs, or security groups** allowing only valid workloads to reach the DB.
- **DB authentication, TLS/mTLS, and least-privilege SQL permissions** controlling which identities access data.
- **VPN/ZTNA/NAC** authenticating devices and users entering the network without granting blanket reachability to all private IPs.
- **Monitoring/IDS/IPS and logs** to spot anomalies even when no DNS query preceded the connection.

Private DNS provides **scoped service discovery**; it never replaces the controls above.

## 4. Zone Association Scope and Resolution Paths

### 4.1. Zone Association / Virtual Network Links

In the cloud, private zones are normally **associated with one or more virtual networks** so those networks' resolvers can look up the zone's records. Naming varies by platform, such as private hosted zone association, virtual network link, or VPC network visibility.

For a workload in another network to use a zone, you typically need one of:

- Associating the zone with that network via cloud controls.
- Configuring resolver forwarding or DNS peering through supported integration points.
- Building hybrid DNS paths between on-prem and cloud via inbound/outbound resolver endpoints and policies.

**VPC/VNet peering does not automatically make private DNS zones visible across networks.** Many platforms require separate DNS links, resolver policies, or forwarding rules. Likewise, having network routes between two networks is insufficient if clients query the wrong resolver.

### 4.2. Resolution Flow Through a Private Zone

~~~mermaid
sequenceDiagram
    participant A as App in VPC
    participant R as VPC DNS resolver
    participant Z as Private zone prod.corp.example
    participant S as Service 10.30.20.15
    A->>R: A orders.prod.corp.example?
    alt Cache hit with valid TTL
      R-->>A: A 10.30.20.15 from cache
    else Cache miss and private zone active
      R->>Z: Look up private record
      Z-->>R: A 10.30.20.15 TTL 300
      R-->>A: A 10.30.20.15
    end
    A->>S: Application connection, e.g. TLS/TCP 443
    Note over A,S: Routing + firewall + auth are separate steps
~~~

**Never conclude solely from TTL=300 that all clients switch addresses after exactly 300 seconds.** OSes, resolvers, JVMs/runtimes, applications, or CDNs may enforce different caching limits; clients with existing open TCP connections also continue using the old IP after DNS changes.

### 4.3. When a Name Does Not Exist

Distinguish:

- **NXDOMAIN**: queried name does not exist in the authoritative scope answered by the resolver.
- **NOERROR/NODATA**: name exists yet **lacks the queried record type**, e.g., querying AAAA when only A exists.
- **SERVFAIL**: resolver failed to process the query successfully due to upstream errors, DNSSEC validation, misconfiguration, or other faults.
- **REFUSED**: server declined to answer due to policy or state.
- **Timeout**: no response within the wait window due to routing, UDP/TCP 53 firewalls, resolver outages, or other causes.

**Negative outcomes** can also be cached under DNS negative caching rules, typically driven by SOA metadata and resolver settings. After adding a missing record, users may keep seeing NXDOMAIN until the negative cache expires or is appropriately cleared.

Never alter a production zone merely because `nslookup` on a personal laptop returned NXDOMAIN without verifying **which resolver** that laptop queried and whether that resolver has visibility into the private zone.

## 5. Domain Naming Design and Zone Structure

### 5.1. Use a Namespace with Clear Ownership

A maintainable approach uses **subdomains of an organization-owned domain**—for example, an organization owning example.com can structure internal zones as **prod.internal.example.com** or **corp.example.com** with proper policies. This lesson uses **corp.example** for illustration, not as a production domain.

Avoid picking arbitrary unowned suffixes or creating overlapping public/private zones carelessly. **`.local`** is reserved for mDNS and can cause conflicts if used for enterprise unicast DNS.

Naming structures:

| Structure | Example | Benefits | Trade-offs |
| --- | --- | --- | --- |
| By environment | api.prod.corp.example, api.stg.corp.example | Separates production and staging | Requires managing endpoints and certs per environment |
| By service | orders.prod.corp.example | Clear app dependency mapping | Names may need updating if topology shifts |
| By region | api.apac.prod.corp.example | Simplifies regional routing policies | Avoid exposing unnecessary topology hints across other records |
| By admin boundary | db.data.prod.corp.example | Supports granular zone/record RBAC | Numerous zones can complicate forwarding rules |

**DNS names are contracts between clients and services.** Avoid tying apps to hostnames embedding VM IDs, node names, or dynamic IPs when a stable service name works.

### 5.2. Single Zone vs. Multiple Zones

With one unified private zone **corp.example**, all prod, staging, and management records share one admin boundary. This is simple yet risks overly broad permissions.

Splitting into **prod.corp.example**, **stg.corp.example**, and **mgmt.corp.example** gives each zone dedicated owners/IAM and network visibility. However, verify **longest suffix matching**, overlapping zones, forwarding rules, supported delegation mechanics, and negative answers. Never assume child zones work automatically via classic NS delegation in every cloud private DNS service.

Example matrix:

| Zone | Purpose | Suggested Edit Scope | Visibility Scope |
| --- | --- | --- | --- |
| prod.corp.example | Production applications | Approved deployment pipeline, prod DNS team | Prod VPC/VNet and authorized hybrid resolvers |
| stg.corp.example | Staging environment | Staging platform team via RBAC | Staging networks and approved labs |
| mgmt.corp.example | Management and monitoring | Infrastructure management team | Management networks or appropriate VPN/ZTNA |
| data.prod.corp.example | DBs and sensitive data services | Narrow data and platform teams | Only workload zones needing lookups |

Even so, **name resolution scope is not automatically per-workload** when associations operate at the VPC/VNet level. If DNS isolation between smaller groups is needed, use resolver policies, network controls, or architectures supporting finer granularity.

### 5.3. TTL and Endpoint Changes

TTL (Time To Live) indicates typical record caching duration. Lower TTLs help clients notice record updates sooner but increase query volume, resolver load, and DNS dependency; higher TTLs cut query volume but slow change propagation.

| Scenario | Consideration |
| --- | --- |
| Relatively stable service IP | Medium or high TTL matched to change frequency and load |
| Planned endpoint migration | Lower TTL ahead of time **before** the switch so old caches expire |
| Automated failover | Factor in DNS health-check/routing mechanics, TTL, and client reconnects |
| Negative caching after adding record | Inspect SOA/negative TTL and resolver caches |
| JVM/client connection pools | DNS TTL does not close open connections using the old address |

**DNS failover does not replace health checks, routing, and application resilience.** If clients cache an old IP, updating an A record will not shift all traffic instantaneously.

### 5.4. CNAME, Aliases, and Zone Apex Records

CNAMEs help when a stable name points to a backend hostname, though they add resolution steps and require proper zone visibility. A CNAME pointing into another zone **does not grant access to that zone**; the resolver still must resolve the target and the network must reach its IP.

The **zone apex** requires SOA and NS records; under standard DNS, placing a CNAME at the apex conflicts with those mandatory records. Cloud services often provide proprietary alias records to point at load balancers or endpoints without standard apex CNAMEs; syntax and supported targets vary by provider.

## 6. Private DNS in Hybrid and Multi-Network Systems

Organizations typically span offices, management networks, employee VPNs, on-prem data centers, cloud VPCs/VNets, container clusters, and partner links. **Private zones require explicit resolution routing**, rather than assuming every network sees every record once added.

### 6.1. Conditional Forwarding

**Conditional forwarding** is a resolver rule: if a queried name matches a suffix, forward the query to specified DNS servers/resolvers instead of handling it via general recursion.

Example:

~~~text
Office resolver:
  zone suffix: prod.corp.example
  forward to:  10.60.0.10 and 10.60.0.11 (authorized hybrid DNS inbound endpoints)

Office resolver:
  other names:
  handle per internal/public resolver policy
~~~

These two forwarder IPs are private-network examples. For this to work, routing and firewalls from the office resolver to the cloud DNS endpoints must permit the appropriate DNS protocols. **Forwarding rules do not create VPNs or replace network routes.**

~~~mermaid
flowchart LR
    O["Office client"] --> OR["On-prem DNS resolver"]
    OR -->|"prod.corp.example\nConditional forward"| V["VPN / private link"]
    V --> IN["Inbound DNS endpoint\nCloud"]
    IN --> CR["Cloud resolver"]
    CR --> Z[("Private zone\nprod.corp.example")]
    OR -->|"Public names"| PUB["Public recursion\nPer policy"]
    CW["Cloud workload"] --> CR
    CR -->|"onprem.corp.example\nConditional forward"| OUT["Outbound DNS endpoint"]
    OUT --> V
    V --> DR["On-prem DNS server"]
~~~

The two directions in the diagram serve **two distinct needs**:

- **On-prem → cloud:** on-prem clients need names inside cloud private zones. Depending on the platform, deploy an inbound resolver endpoint or intermediate DNS forwarder.
- **Cloud → on-prem:** cloud workloads need names served by on-prem DNS. Depending on the platform, deploy an outbound resolver endpoint and forwarding rules.

Both directions are unnecessary if business traffic only flows one way. However, **the return path for every query** must function, and firewalls must permit the DNS sessions. Never confuse the cloud's ability to resolve on-prem names with on-prem automatically resolving cloud private zones.

### 6.2. Checklist When Forwarding DNS

| Check Layer | Questions to Answer |
| --- | --- |
| Domain suffix | Which suffix is forwarded? Does it collide/overlap with private zones or public domains? |
| Source point | Which resolver receives client queries and applies the forwarding rule? |
| Target point | What are the IPs of inbound DNS endpoints or on-prem DNS servers? Is HA configured? |
| Protocols | Are UDP/TCP 53 permitted by routing and firewalls? Is custom DoT/DoH designed? |
| Security | Who can query resolvers, who edits forwarding rules, and are open resolvers prevented? |
| Return path | Are routes/ACLs/NAT correct for responses? Do overlapping partner/VPN IPs interfere? |
| Health | Do backup endpoints share identical private zone visibility and policies? |
| Logging | Do logs capture client, forwarder, response code, and timestamps? |
| Precedence | If suffixes or forwarding rules overlap, which rule wins in this platform? |

Classic DNS uses **UDP/53** for routine small queries; **TCP/53** is equally essential for oversized answers, retries after truncation, and other DNS functions. Never open UDP alone and assume DNS is fully functional.

### 6.3. Preventing Forwarding Loops

Suppose office resolver A forwards all of `corp.example` to cloud resolver B, while B also forwards `corp.example` back to A. Queries can bounce in circles until hitting timeouts or hop limits, causing **SERVFAIL**, congestion, and latency.

How to prevent this:

1. Define a clear **authoritative owner** per suffix and cleanly separate namespaces.
2. Avoid forwarding rules pointing mutually at each other for the same suffix without precise delegation splits.
3. Audit overlapping parent/child zones and platform precedence behaviors.
4. Query each resolver directly from authorized points to pinpoint the looping hop.
5. Monitor timeouts, SERVFAILs, and abnormal forwarded query spikes after every change.

### 6.4. Multi-Account and Multi-Region

Organizations often spread workloads across multiple project accounts and cloud regions. Choose between **centralized zone management** and **per-application delegation**:

- Centralized zones keep naming and auditing consistent, but require disciplined network linking and IAM governance.
- Application-owned child zones give teams autonomy, yet risk suffix collisions, conflicting forwarding, and drift.
- Across accounts/projects, verify link approval workflows and supported resolver/peering/forwarding mechanics.
- Multiple regions can have distinct DNS endpoints, network paths, and access policies; never assume a zone configured in Region A automatically gives full resolution/app reachability in Region B.

**DNS reachability and application reachability are separate tests.** A workload resolving a hostname to a private IP yet lacking routes/ACLs to that IP faces an application connectivity issue, not a DNS fault.

## 7. Private DNS Zones Across Cloud Platforms

Service names and default behaviors vary by vendor. The table below presents a **conceptual map** to verify against your organization's platform documentation; it is not copy-paste syntax for any specific version.

| Platform | Private Zone Unit | How Workloads See Zones | Typical Hybrid Integration |
| --- | --- | --- | --- |
| **AWS Route 53 Private Hosted Zone** | Private hosted zone associated with VPCs | Amazon-provided VPC resolver with proper VPC DNS settings | Route 53 Resolver inbound/outbound endpoints and forwarding rules |
| **Azure Private DNS** | Private DNS zone and virtual network links | Linked VNet DNS resolver; optional registration where supported | Azure DNS Private Resolver or designed DNS forwarders |
| **Google Cloud DNS Private Zone** | Private managed zone with authorized VPC visibility | Cloud DNS resolver per configured VPC visibility | DNS forwarding, DNS peering, inbound/outbound server policies |
| **On-prem DNS** | DNS views or internal zones managed by enterprise | Clients using internal resolvers or forwarders | Conditional forwarders over VPN/private links and firewalls |

### 7.1. AWS Route 53 Private Hosted Zone

Key concepts:

- **Private Hosted Zone (PHZ)** holds records visible only through the appropriate resolver mechanism to **associated VPCs**.
- VPCs must enable required DNS attributes per architecture, such as VPC DNS resolution and DNS hostnames where needed. Do not alter defaults inconsistently with infrastructure baselines.
- When a **PHZ matches the queried suffix** yet the specific record does not exist, the resolver can return **NXDOMAIN** without falling back to a matching public DNS record.
- **Route 53 Resolver inbound endpoints** let on-prem resolvers send queries into AWS resolution.
- **Route 53 Resolver outbound endpoints** with resolver rules forward specified suffixes from VPCs to external DNS servers such as on-prem DNS.
- Cross-account/VPC associations must follow approved workflows and IAM controls; VPC peering alone does not create zone association.

Business policy example: production VPC workloads should see **orders.prod.corp.example → private service IP**, whereas development VPCs must not be automatically associated with production zones. Separate **record editing permissions** from **association permissions**, and audit changes to both.

Precedence among private hosted zones, Resolver rules, and overlapping names includes service-specific nuances; **verify effective behavior from the target VPC and active rules** rather than relying solely on longest-match intuition.

### 7.2. Azure Private DNS

Azure uses **Private DNS zones** and **virtual network links** enabling linked VNets to resolve the zone. Zones can link to multiple VNets subject to platform capabilities and limits.

Some links enable **auto-registration**, creating/managing records for supported VMs within linked VNets per service policy. Do not assume auto-registration covers all PaaS, containers, or private endpoints automatically.

With **Private Endpoints / Private Link**, service names map to private IPs via service-specific **privatelink...** zones. DNS zone groups or platform automation update records; verify **the exact service zone, VNet links, and forwarding paths for on-prem clients**. Never assume creating a private endpoint automatically makes every client resolve and connect properly.

**Azure DNS Private Resolver** supports hybrid architectures via inbound/outbound endpoints and DNS forwarding rulesets. Rules apply per linked setup; check carefully to avoid forwarding loops with on-prem DNS.

### 7.3. Google Cloud DNS

**Cloud DNS private managed zones** scope visibility by authorized VPC networks. Alongside private zones, the platform offers forwarding zones, DNS peering zones, and server policies for hybrid networking; they **differ in resolution direction, authority, sharing model, and IAM governance**.

For instance, if workloads in VPC A need `internal.corp.example` hosted on-prem, configure forwarding via Cloud DNS rather than duplicating records manually in VPC A. If VPC B needs VPC A's private zone, configure DNS visibility/peering and routes rather than assuming VPC network peering suffices.

Peering, server policies, and forwarding rules follow distinct precedence rules; when overlapping namespaces exist, always test queries **from inside the client's actual VPC**.

### 7.4. Avoiding Over-Reliance on Vendor-Specific Quirks

When designing multi-cloud IaC, separate intent from implementation:

~~~yaml
# Pseudo-YAML expressing policy intent; NOT valid cloud deployment config.
private_dns_intent:
  zone: prod.corp.example
  owner: platform-production
  visibility:
    - production-network
    - approved-hybrid-resolver
  allowed_record_managers:
    - deployment-identity-prod
  records:
    - name: orders.prod.corp.example
      type: A
      value: 10.30.20.15
      ttl_seconds: 300
  hybrid_forwarding:
    from_onprem_suffix: prod.corp.example
    to: authorized-cloud-inbound-resolvers
  security:
    avoid_public_record_publication: true
    log_dns_changes: true
    audit_network_associations: true
~~~

Translate this policy intent into each cloud's **native Resources/Records/Links/Rules**, reviewing zone precedence and NXDOMAIN handling. Never treat this pseudo-YAML as valid API or Terraform code.

## 8. Kubernetes, Service Discovery, and Private DNS

Kubernetes typically runs **CoreDNS or a configured cluster DNS service** to resolve service names such as:

~~~text
orders-api.orders.svc.cluster.local
~~~

Here **cluster.local is simply a common default cluster domain that can be customized**. Service DNS names are managed inside the cluster using Kubernetes endpoint discovery and **are not cloud private zones** automatically resolvable by external VMs.

### 8.1. Distinguishing Three Naming Layers

| Layer | Example | Typical Consumer | Security Consideration |
| --- | --- | --- | --- |
| Kubernetes Service DNS | orders-api.orders.svc.cluster.local | Pods in cluster | NetworkPolicy/CNI, ServiceAccounts, and app AuthZ still required |
| Cloud private DNS zone | orders.prod.corp.example | VMs, pods, or hybrid systems with matching resolvers | Zone visibility, DNS associations, and firewalls |
| Public DNS | api.example.com | Internet clients | WAF, reverse proxy, TLS, edge firewalls |

Pods can resolve cloud private names through cluster DNS forwarding or dedicated DNS configs. However, **do not assume every pod should resolve every private name**. To isolate access by namespace/workload, combine NetworkPolicy, DNS policies/plugins, egress controls, and system authentication.

### 8.2. CoreDNS Forwarding and Search Suffixes

Kubernetes clients typically receive **search domains**. A short name like `orders-api` gets expanded across namespace and cluster suffixes before querying external names. While convenient, this multiplies queries, risks name ambiguity, or creates **DNS leakage** if internal queries accidentally spill to public resolvers.

Use **full FQDNs** where precision matters, compatible with your app libraries; in standard DNS tools, a trailing dot marks an absolute name suppressing search-suffix expansion in many resolvers. However, not all SDKs/tools handle trailing dots identically when matching TLS hostnames/SNI; test your application.

Changes to CoreDNS forwarders, network policies, or plugins must align with **actual cluster configuration**. Never hack CoreDNS merely to work around a hostname missing proper cloud private zone associations.

### 8.3. Private DNS Does Not Authorize Pod Backend Connections

A pod in the `web` namespace might resolve **db.prod.corp.example** because it shares the VPC resolver, yet network policies must still **block that pod from TCP/5432** if only the Orders API may reach the DB. DNS locates IPs; it is not a data-resource authorization engine.

Monitor both **DNS query paths** and **application connection paths**: a successful name lookup followed by connection failure calls for inspecting routes/ACLs/ports first, never widening zone visibility or shifting IPs to public.

## 9. Protecting Private DNS Zones with Defense in Depth

A private DNS system is not secure simply because its records sit off public DNS. Protect **zone management permissions, query permissions, resolvers/forwarders, response integrity, and application paths** together.

### 9.1. Controlling Record Edits and Zone Associations

An identity authorized to modify **login.prod.corp.example** could point it to an invalid host, causing an outage, or steer traffic to an attacker-controlled endpoint. Whenever users or workloads trust a hostname to initiate connections, modifying DNS becomes an **access-flow control**.

Governance principles:

- **Least privilege:** separate permissions to create/edit records, delete zones, manage DNS forwarding, associate/disassociate VPCs/VNets, and read query logs.
- **Protected identities:** enforce MFA for admins where appropriate; automation workloads must use least-privilege service identities without static credentials in code.
- **Sensitive change review:** records for login, secret managers, DBs, metadata endpoints, DNS management, and production zones require formal change approval.
- **Audit logging:** record who edited which name, before/after values, TTL, zone links, routing/forwarding rules, and timestamps.
- **Drift detection:** compare live state against IaC/desired state, especially for records dynamically managed by Kubernetes, private endpoint controllers, or autoscaling.
- **Accidental deletion protection:** authorized zone backups/exports, isolated delete permissions, and tested rollback steps.

Permission to **link a zone to a network** can be just as sensitive as editing records: accidentally linking a development VPC to a production zone expands query exposure without changing a single record.

### 9.2. Query Permissions and Open Resolver Risks

Private resolvers must never be exposed to the Internet as **open recursive resolvers**. If external clients can send queries through a public endpoint or an overly permissive forwarding interface, private zone data can leak and the resolver can be abused.

Controls:

1. Place inbound DNS endpoints inside controlled networks/access paths.
2. Restrict query sources by **network and identity where supported**, using firewalls, security groups, and ACLs.
3. Permit recursion/forwarding only toward approved upstreams so the resolver cannot serve as an unrestricted proxy for arbitrary names.
4. Monitor query anomalies, rates, oversized responses, SERVFAIL/NXDOMAIN spikes, and unauthorized source requests.
5. Never bridge DNS between management networks and the open Internet "to make debugging easier."

**IP allowlists are network controls, not per-user authentication.** When many hosts sit behind shared NAT/VPN IPs, IP alone cannot distinguish callers. High-assurance environments require endpoint protection, device identity, and platform-supported access policies.

### 9.3. DNSSEC, DoT, and DoH Solve Different Problems

| Mechanism | Primary Protection | Does Not Solve Alone |
| --- | --- | --- |
| **Private zone visibility** | Restricts which resolvers/networks see zone data | Does not encrypt classic DNS; does not stop clients connecting directly by IP |
| **DNSSEC** | Signatures let validating resolvers check DNS data authenticity/integrity along a valid trust chain | Does not encrypt queries/responses or hide queried names |
| **DNS over TLS (DoT)** | Protects client ↔ resolver or inter-component DNS channel via TLS | Does not verify authoritative zone correctness without data authentication |
| **DNS over HTTPS (DoH)** | Carries DNS over HTTPS to the selected resolver | Does not guarantee that resolver has access to internal private zones |
| **Firewall/DNS policy** | Restricts query sources, upstreams, or allowed endpoints | Does not replace TLS between app and target server |
| **Application TLS/mTLS** | Secures and authenticates endpoint connections | Does not fully fix DNS hijacking or missing authorization |

**DNSSEC does not equal DNS encryption.** For private zones, signing and validation depend on authoritative/private DNS services, trust anchor management, and vendor support. Some cloud private DNS services do not sign/validate private zones like public DNS; never turn on DNSSEC validation blindly assuming internal names carry public trust chains.

**DoT/DoH can bypass internal resolvers:** clients using public DoH resolvers cannot see private zones and get NXDOMAIN or conflicting public records. DoH/DoT encrypts transport to the chosen resolver—it does not grant public resolvers authority over private zones. If corporate policy requires internal resolvers, enforce endpoint/MDM and egress controls rather than blocking UDP/53 alone and assuming all DNS complies.

### 9.4. Preventing DNS Leakage and Wrong Upstreams

**DNS leakage** occurs when internal queries or metadata hostnames escape to unapproved resolvers. For instance, an employee laptop on split-tunnel VPN picks an external resolver, leaking queries for **db.prod.corp.example** onto public DNS.

Factors to inspect:

- **VPN-pushed resolvers** and search suffixes across OSes, network profiles, and VPN clients.
- Concurrent interfaces like Ethernet, Wi-Fi, hotspots, VPNs, containers, or browsers with independent DNS settings.
- Accurate conditional forwarding for private namespaces without needlessly forwarding out-of-scope names.
- DNS caching causing clients to keep querying old servers after config updates.
- Applications using embedded DoH instead of the OS resolver.
- DNS egress or resolver logs spotting **private-suffix queries leaving expected network boundaries**.

Never rely on one successful lookup as sole proof of **zero leaks**; verify actual query paths using authorized logs/captures, active resolver IPs, and egress policies.

### 9.5. DNS Tunneling and Exfiltration Risks

DNS can be abused as a **data transport channel** if workloads freely send queries to external resolvers or attacker-controlled domains. Long query names, high-entropy labels, bursts of unique subdomains, or unusual TXT traffic can warrant inspection, though telemetry or legitimate software can produce similar traits.

Defenses:

1. Restrict **authorized resolvers and DNS egress paths** to service requirements.
2. Collect necessary query metadata, RCODEs, and flows per privacy policies.
3. Detect anomalies against baselines rather than blocking all TXT/unusual records.
4. Correlate with host/EDR telemetry, workload identities, DNS policies, firewall traffic, and approved changes.
5. Govern unapproved DoH/DoT per policy without breaking legitimate traffic untested.

Private DNS zones only govern internal names; if a compromised host still reaches public resolvers or external HTTPS, private DNS alone will not stop data exfiltration.

### 9.6. DNS Rebinding and Host Headers

An attacker controlling an external domain can alter its DNS answers over time, tricking browsers or apps into hitting internal IPs via that external hostname (**DNS rebinding**). Private zones do not eliminate this risk.

Combine defenses:

- Validate **Host/authority headers** and allowed hostnames at reverse proxies/APIs instead of accepting arbitrary domains on sensitive services.
- Enforce authentication, CSRF defenses, and authorization inside applications.
- Restrict untrusted web clients from reaching internal admin ports per architecture.
- Enable DNS rebinding protection in resolvers/browsers where supported, with reviewed exceptions.

For TLS services, certificate/hostname validation verifies peer identity without replacing authorization; never trust a request merely because a name ends in `corp.example`.

## 10. Private DNS and Private Endpoints / Private Connectivity

A cloud **private endpoint** lets clients reach a managed service via a private IP inside a virtual network rather than over a public endpoint. DNS resolves the service's hostname to that **private endpoint IP** for authorized networks.

Conceptual steps:

1. Create/approve the private endpoint for a supported service.
2. Identify the **official FQDN** the app must use and the platform-required private zone.
3. Create/link zones and records via provider automation or vetted workflows.
4. Ensure VPC/VNet/on-prem clients use resolvers capable of resolving that private zone.
5. Ensure routes and firewalls allow valid clients to reach the endpoint's **private IP**.
6. Verify TLS hostnames/certificates and service auth as required; avoid replacing hostnames with IPs if it breaks TLS verification.
7. If public access must be blocked, configure **public network access restrictions** on the service itself; creating a private endpoint **does not guarantee** public access is disabled.

### 10.1. Resolving Correctly Yet Failing to Connect

Example:

~~~text
Client in VNet A:
  storage.service.example.net -> 10.80.2.15

Application:
  TCP/443 connection to 10.80.2.15 times out
~~~

If DNS is right, inspect **peering/routing, security groups/NSGs, firewalls, private endpoint state, return paths, TLS, and service permissions**. Never hastily change the record back to a public IP to clear a timeout, as that defeats private connectivity controls.

### 10.2. Split-View When a Hostname Has Both Public and Private Endpoints

A cloud service's public FQDN may sit behind CNAME/alias chains tied to private endpoints per provider design. Clients on private-DNS-linked networks receive the private IP, while public clients receive public records or fail if public access is blocked. Test **from each network vantage**, not via a single resolver.

### 10.3. Caution When Managing Records Manually

If a service or private endpoint is recreated, its private IP can change. Manually created static records easily become **stale DNS** when automation scales or fails over. Where the platform syncs records automatically with endpoint lifecycles, use proper zone groups/automation permissions and audit changes. Even with automation, test failover and rollback.

## 11. Threat Modeling for Private DNS Zones

Consider employees/VPN → corporate resolver → cloud private zone → API/DB. Assets to protect include **DNS records, resolution accuracy, confidentiality of internal names, zone/forwarding edit permissions, and actual service access paths**.

| ID | Threat / Flaw | Condition | Impact | Controls and Tests |
| --- | --- | --- | --- | --- |
| DNS-T01 | Wrong zone association | Unapproved VPC/VNet gets linked | Expands internal hostname query visibility | Separate IAM for associations, review network links, negative tests from unapproved nets |
| DNS-T02 | Unauthorized record edit | Over-broad write rights, leaked automation secrets | Steers clients to rogue servers, outages/theft depending on downstream layers | RBAC/IAM, MFA, audit diffs, TLS hostname checks, record verification |
| DNS-T03 | Private queries leak to public DNS | External resolver used, misconfigured VPN split DNS | Exposes naming/topology clues; fails service lookups | Resolver policy, forwarding, egress controls, log/query path tests |
| DNS-T04 | Shadowing / overlapping zones | Private zone collides with public or parent/child, missing records | NXDOMAIN/NODATA, app outages or wrong targets | Check zone precedence, inventory, negative tests, change control |
| DNS-T05 | Forwarding loop | Two resolvers mutually forward the same suffix | SERVFAIL, timeouts, resolver overload | Clear authority map, per-resolver testing, telemetry |
| DNS-T06 | Overexposed resolver | Inbound DNS endpoint reachable by unexpected sources | DNS info leak, query abuse | Firewalls/SGs/ACLs, private endpoints, recursion limits, logs |
| DNS-T07 | DNS exfiltration via public resolver | Workloads allowed unrestricted DNS egress | Data smuggling in queries, hard to spot vs. normal traffic | DNS egress policy, monitoring, EDR, threat hunting |
| DNS-T08 | Mismatched DNSSEC validation/config | Client expects public trust chain on private zone | SERVFAIL, resolution outage | Design proper trust anchors/validation per mechanism; pre-rollout tests |
| DNS-T09 | Stale records post-failover | TTL/cache or out-of-sync automation | Clients keep hitting unavailable backends | TTL planning, health checks, cache and app-retry verification |
| DNS-T10 | Correct hostname, unauthorized connection | DNS returns backend IP across wide segments | Unauthorized access if firewalls/APIs are overly permissive | Segmentation, network ACLs, TLS/mTLS, and authorization |
| DNS-T11 | Sensitive names/data in DNS logs | Uncontrolled query log access/retention | Leaks topology and user activity | Data minimization, RBAC, retention limits, export audits |
| DNS-T12 | Spoofed DNS proxy source/destination | Resolver or transit path inadequately protected | Altered queries or wrong answers | Network controls, supported secure channels, resolver hardening, DNSSEC where applicable |

### 11.1. Mapping to STRIDE

- **Spoofing:** impersonating resolvers/endpoints or privileged admin identities.
- **Tampering:** unauthorized edits to records, forwarding rules, caches, or DNS reply paths.
- **Repudiation:** missing audits of who changed zones/associations, preventing change attribution.
- **Information disclosure:** private queries leaking to public resolvers or exposed query logs.
- **Denial of Service:** deleting records, creating forwarding loops, broken TTLs/caches, or overloading resolvers.
- **Elevation of privilege:** workload identities gaining edit rights over production zones or linking unauthorized VPCs.

### 11.2. Sample Risk Register Entry

| Field | Illustrative Entry |
| --- | --- |
| Asset | DNS name `login.prod.corp.example` and auth endpoint |
| Trust boundary | Production VPC and employee VPN |
| Scenario | An automation identity holds write permission across the entire zone instead of only its owned records |
| Risk | Modifying A/CNAME of the login endpoint or deleting records to disrupt access |
| Network controls | Resolver restricted to approved networks; firewalls guard backends |
| Data controls | TLS certificate/hostname verification, API auth; never send credentials to wrong peers |
| IAM | Scope record edits by resource/condition where supported; separate zone-association permissions |
| Detection | DNS change audits, drift checks, synthetic probes from prod/VPN |
| Response | Restore valid record, revoke exposed identity, check caches and apps |
| Residual risk | Credentials/tokens sent prior to detection must be evaluated via evidence and IR policy |

**Never assert that DNS hijacking automatically steals passwords.** Actual impact depends on client TLS/certificate checks, session protections, application behavior, and the target service actually contacted.

## 12. Verifying Private DNS Zones from the Right Vantage Point

Most private DNS failures stem not from record syntax, but from **clients querying the wrong resolver, missing network-to-zone associations, unreachable forwarders, stale caches, or missing application routes**.

### 12.1. Questions to Answer Before Running Commands

For any hostname, establish at minimum:

1. Where does the client run: which VPC/VNet, VLAN, VPN machine, or pod/namespace?
2. Which **resolver** does it query: actual IP and network path, not just the DNS service name in docs?
3. What is the full FQDN and **record type**: A, AAAA, CNAME, or SRV?
4. Which private zone is authoritative, which networks is it linked to, and could any forwarding rule compete?
5. What IP is expected for **authorized** clients, and what should **unauthorized** clients receive?
6. After resolution, which IP/port does the app hit, and are routes, ACLs, certificates, and authentication in place?

Before editing anything, record **timestamp, VPC/VNet, resolver, FQDN, record type, response code, answer, remaining TTL**, and the latest change ID.

### 12.2. Testing with dig on Hosts with Tools

Suppose the internal lab resolver is **10.60.0.10** and we check a private record:

~~~bash
# Query the designated resolver rather than the host's default DNS.
dig @10.60.0.10 orders.prod.corp.example A
dig @10.60.0.10 orders.prod.corp.example AAAA

# Print concise answer lines.
dig @10.60.0.10 orders.prod.corp.example A +noall +answer

# Compare UDP and TCP along an authorized path.
dig @10.60.0.10 orders.prod.corp.example A +tcp

# Inspect zone SOA metadata where supported.
dig @10.60.0.10 prod.corp.example SOA
~~~

**Query only resolvers within authorized environments.** An empty A/AAAA response warrants reading **status** and authority sections—do not automatically call it SERVFAIL just because ANSWER is empty. A cached answer returned by a resolver does not make that server authoritative.

**Do not use `dig +trace` as the decisive test for private zones**: public-hierarchy tracing can bypass conditional forwarding or private resolvers used by applications. To verify split DNS, query the actual resolvers of **each network**.

### 12.3. Using nslookup and Windows PowerShell

~~~powershell
# Look up against the test environment's DNS resolver.
Resolve-DnsName -Name orders.prod.corp.example -Type A -Server 10.60.0.10
Resolve-DnsName -Name orders.prod.corp.example -Type AAAA -Server 10.60.0.10

# Equivalent check via nslookup.
nslookup -type=A orders.prod.corp.example 10.60.0.10

# After DNS, test the application's TCP path separately.
Test-NetConnection -ComputerName orders.prod.corp.example -Port 443
~~~

DNS commands query the specified resolver, whereas **Test-NetConnection** uses the OS's default resolver and routing path. If outputs diverge, check default DNS settings, search suffixes, VPN, or caches. Successful TCP connection also **does not verify** TLS hostnames or API permissions; run appropriate application checks.

On other OSes, use equivalent tools for **DNS configuration** and **application connectivity**, without assuming identical command names or caching behavior.

### 12.4. Pinning Hostname and IP When Testing TLS

If you already know the private IP and want to isolate DNS from HTTPS testing in a lab:

~~~bash
# Pin IP for this check while keeping hostname for TLS/SNI verification.
curl --resolve orders.prod.corp.example:443:10.30.20.15 \
  --connect-timeout 5 --head https://orders.prod.corp.example/health
~~~

Target only **authorized** endpoints and certificates. **`--resolve`** tests a specific backend while still sending the HTTPS hostname; it **does not disable certificate verification**. If lab certificates are untrusted, install a valid test CA/certificate rather than passing insecure skip flags just to force a "green" output.

### 12.5. Sample Per-Network Expected Results Matrix

| Test Point | Actual Resolver | Query | Expected DNS | Expected Connectivity |
| --- | --- | --- | --- | --- |
| Prod VPC App | Prod VPC resolver | orders.prod.corp.example A | 10.30.20.15 | TCP/443 permitted if client is in app group |
| Unlinked staging VPC VM | Staging VPC resolver | orders.prod.corp.example A | No private record unless separately authorized | Must not connect to production by default |
| Approved VPN client | Internal resolver with hybrid forwarding | orders.prod.corp.example A | 10.30.20.15 | Per VPN ACLs and app permissions |
| Internet client | Public resolver | orders.prod.corp.example A | No private record | No reachability to private IPs over public Internet |
| Management network admin | Mgmt resolver | db.prod.corp.example A | Returns record if needed by design | Only authorized admin/DB ports |
| Prod app Pod | Cluster/forwarder resolver | orders.prod.corp.example A | Resolves per integration path | Per CNI/NetworkPolicy, TLS, and authorization |

These are **design expectations** for this hypothetical scenario. Staging may receive NXDOMAIN, NODATA, a different public record, or a resolver error depending on namespace and forwarding setup; what matters is **confirming zero unauthorized query visibility or network reachability**.

## 13. Layered Troubleshooting

### 13.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["App cannot reach private hostname"] --> B{"Is client using the right resolver?"}
    B -- "No" --> B1["Check OS, VPN, DHCP, pod DNS, and DoH"]
    B -- "Yes" --> C{"Does resolver have visibility to zone?"}
    C -- "No" --> C1["Check VPC/VNet links, forwarding, and source ACLs"]
    C -- "Yes" --> D{"Does it return right record and status?"}
    D -- "No" --> D1["Check name, type, records, zone overlap, cache, DNSSEC"]
    D -- "Yes" --> E{"Do routes/firewalls allow returned IP?"}
    E -- "No" --> E1["Check VPN/peering/ACLs/SGs and endpoint health"]
    E -- "Yes" --> F{"Are TLS, listener, and app auth right?"}
    F -- "No" --> F1["Check certificate/SNI, ports, authn/authz"]
    F -- "Yes" --> G["Cross-check hop logs and retest from exact client"]
~~~

### 13.2. Common Failure Modes

| Symptom | Likely Causes | Checks / Remediation |
| --- | --- | --- |
| NXDOMAIN in VPC despite record visible in console | VPC unlinked from zone, wrong suffix, record in different zone, negative cache | Check zone associations, query VPC resolver directly, check status/SOA/TTL |
| NXDOMAIN for public name when private zone shares suffix | Private zone matched yet lacks record; no public fallback | Audit split-horizon/zone precedence, add needed record or adjust zone design |
| SERVFAIL when querying hybrid name | Forwarding loop, upstream failure, DNSSEC validation/trust misconfig, timeout | Query each resolver, inspect query logs and rules; verify upstream authoritative |
| DNS timeout over VPN | Missing routes, blocked DNS endpoint, broken tunnel, asymmetric return path | Check UDP/TCP 53, bidirectional routes, VPN DNS config, health |
| External Internet hosts still know internal names | Public record published or logs/certificates/docs leaked names | Separate name exposure from record exposure; audit public zones, log exports, endpoints |
| DNS works yet TCP/443 times out | Routes/SGs/firewalls or backend not listening | Check IP/route/ACLs, private endpoint state, listeners |
| DNS works yet TLS hostname fails | App calls IP directly, bad CNAME/Host/SNI, mismatched certificate | Keep hostname, verify cert and TLS termination point |
| Only some pods fail name resolution | Egress NetworkPolicy, pod DNS config, namespace search suffixes, or CNI | Check pod resolver, CoreDNS, UDP/TCP 53, identity/network policies |
| Still receiving old IP after IP change | Resolver/client caches, unexpired TTL, JVM/connection pooling | Check TTL at each hop, inspect open sockets and cutover plan |
| IPv4 works while IPv6 fails | Different AAAA/IPv6 routes/firewalls; app prefers IPv6 | Compare A/AAAA, audit dual-stack network policies |
| Queries hit public DNS while on VPN | Bad split DNS, embedded resolvers, DoH/DoT, wrong DNS routes | Verify active resolver, VPN/client policies, and egress logs |
| One VPC resolves cleanly, another fails | Differing zone links/associations, resolver rules, or hybrid paths | Inspect per-VPC config rather than assuming parity from the first VPC |
| Cloud alias record returns unexpected IP | Wrong private zone or endpoint type; changed endpoint lifecycle | Inspect private endpoint/FQDN/record chain and automation |
| NXDOMAIN surge after rollout | App generating bad names/search suffixes, broken forwarding, suspected DNS exfil | Sample queries (redacting sensitive parts), check client/version, correlate EDR |

### 13.3. Separating DNS Faults from Application Faults

Suppose a client observes:

~~~text
DNS: orders.prod.corp.example -> 10.30.20.15
TCP: connection to 10.30.20.15:443 succeeded
HTTPS: HTTP 403 Forbidden
~~~

This shows name lookup and network connectivity **likely succeeded**, while HTTP 403 is a proxy or application access decision. Do not modify the private zone merely because HTTP returned a permission error; check authentication, authorization, or gateway policies.

Conversely, if DNS returns the right IP and TLS reports a certificate name mismatch, that is a **TLS/connection authentication issue**, not necessarily a missing zone association.

### 13.4. Inspecting Multi-Layer Caches

Caches along a resolution path may include:

- OS/stub resolver cache.
- Client/VPC/VPN recursive resolver cache.
- DNS forwarding resolvers and intermediate caches.
- Application runtime (JVM, SDK DNS caches) or connection pools.
- Custom service discovery layers.

If you must flush a cache to verify, **do so only in a lab or under formal change procedures**. Flushing shared resolver caches can spike upstream load and impact other applications; reliable zone changes should be verified under normal TTL/negative-caching dynamics.

## 14. Operations, Observability, and Change Management

### 14.1. Metrics to Track

| Metric | Meaning | Signals to Investigate |
| --- | --- | --- |
| Query volume by zone, resolver, authorized source | Resolution demand baseline | Unexpected spikes from workloads, public DNS leaks, or broken scripts |
| Response codes NXDOMAIN/NODATA/SERVFAIL/REFUSED | Error classification | SERVFAIL spikes or post-change NXDOMAIN surges |
| DNS response latency p50/p95/p99 | Availability and performance | Rising timeouts/latency on hybrid forwarding paths |
| Forwarding failures, upstream health | Hybrid path quality | Down endpoints, loops, or packet drops |
| Record/zone/link changes | Integrity protection | Unplanned edits to A/CNAME/associations |
| Queries at approved external resolvers | Detect private suffix leakage | Prod/mgmt names appearing on public paths |
| Cache hit ratio, TTL behavior if measurable | DNS load and query spread | Resolver overload after lowering TTLs |
| IPv4/IPv6 resolution coverage | Dual-stack parity | Clients receiving unreachable AAAA or missing IPv6 policy |
| End-to-end synthetic lookups | Actual results per VPC/VNet/VPN | Zone still exists yet became invisible to one network |

**Query logs contain user and infrastructure metadata.** Log only fields needed for operations/security, sanitize sensitive data, enforce RBAC, retention, and export audits; never turn DNS logs into an unrestricted personal browsing archive without proper purpose and authorization.

### 14.2. Synthetic Monitoring for Private Zones

Effective health checks do not query only a central resolver. Probe **from every critical vantage point**:

~~~text
Check-1: VM in production VPC queries orders.prod.corp.example A.
Check-2: VPN client queries same name, expecting approved private endpoint or answer.
Check-3: Unlinked staging VM must NOT receive production private records.
Check-4: Management VM queries db.prod.corp.example within authorized scope.
Check-5: Production Pod queries cluster DNS and verifies application endpoint.
Check-6: Public client must NOT receive private records over public DNS.
Check-7: VPC query to on-prem zone if two-way hybrid is configured.
Check-8: A/AAAA and DNS TCP fallback succeed over authorized paths.
~~~

Record **hostname, record type, rcode, answer, resolver, test origin, latency, and timestamp**. An NXDOMAIN outside a VPC does not guarantee a private IP is unreachable over another VPN route; verify network reachability separately against your security architecture.

### 14.3. DNS Change Lifecycle

Recommended workflow:

1. **Request:** describe service, FQDN, record type, IP/target, zone, visibility networks, owner, and rationale.
2. **Threat review:** could the record/zone link leak data, steer traffic elsewhere, expand admin rights, or break split DNS?
3. **Conflict check:** existing records, CNAME/SOA/NS rules, overlapping zones, forwarders, DNSSEC policies, and automations.
4. **Cutover plan:** TTLs and negative caching, long-lived sockets, new routes/backends, and rollback triggers.
5. **Review/approval:** follow organizational change control.
6. **Deploy:** apply via IaC/API/console using least-privilege identity; log the edit.
7. **Readback:** query from actual source networks, verify A/AAAA/CNAME/SOA, forwarding, and app connectivity.
8. **Negative testing:** confirm unauthorized clients/networks gain neither DNS visibility nor app reachability.
9. **Monitor:** DNS errors, app telemetry, audit logs, and clients still hitting old addresses.
10. **Review:** retire unused records and zone links, update owners, run periodic audits.

### 14.4. Sample Change Record

| Field | Illustrative Value |
| --- | --- |
| Change ID | DNS-PRIV-007 |
| Zone | prod.corp.example |
| FQDN | orders.prod.corp.example |
| Type / target | A → 10.30.20.15 |
| TTL | 300 seconds |
| Visibility | Production VPC and approved hybrid inbound resolvers |
| Record owner | Orders application team |
| Zone owner | Network/platform team |
| Execution identity | Automation identity scoped to the target record where supported |
| Related policy | Firewall/microsegmentation to TCP/443 |
| Allow test | Prod VPC apps and approved VPN resolve cleanly |
| Deny test | Dev VPC / public clients do not receive out-of-scope private records |
| Evidence | Query logs/redacted output, change audit, successful app connection |
| Rollback | Restore prior record/association and monitor TTL/caches |
| Review | Periodic zone audit and service change reviews |

Store zone configs in **configuration management / IaC** where appropriate. Never put passwords, resolver secrets, or private keys inside change records, commits, or documentation examples.

## 15. Lab: Building and Verifying a Simulated Private DNS Zone

This lab illustrates records, query scope, forwarding, negative caching, and the relationship between DNS and firewalls. Build it in an **isolated virtual network or cloud private DNS under authorized accounts** without publishing records to the public Internet.

### 15.1. Hypothetical Model

| Component | Lab Value |
| --- | --- |
| Zone | prod.corp.example |
| Lab authoritative DNS/resolver | 10.60.0.10 |
| Secondary/backup DNS if deployed | 10.60.0.11 |
| Orders API | orders.prod.corp.example → 10.30.20.15 |
| Orders DB | db.prod.corp.example → 10.30.40.10 |
| Alias API | api.prod.corp.example → orders.prod.corp.example |
| Authorized network client | 10.30.10.25 |
| Unauthorized network client | Lab VM unlinked from zone or lacking route to resolver |
| Connectivity policy | Client reaches Orders API only on TCP/443; only Orders API reaches DB on designed port |

**These IPs belong to a private lab network.** Never configure resolvers to allow open Internet recursion; never modify production DNS without formal change approval and authorization.

### 15.2. Illustrative Zone File Structure

If using an authoritative DNS server supporting traditional zone files, sample data looks like:

~~~dns
$ORIGIN prod.corp.example.
$TTL 300
@  IN SOA ns1.prod.corp.example. hostmaster.corp.example. (
          2026112801 ; serial
          3600       ; refresh
          900        ; retry
          604800     ; expire
          300        ; negative caching parameter
)
@      IN NS    ns1.prod.corp.example.
ns1    IN A     10.60.0.10
orders IN A     10.30.20.15
db     IN A     10.30.40.10
api    IN CNAME orders.prod.corp.example.
~~~

This is **illustrative zone data**, omitting daemon config, views, ACLs, and server hardening. On cloud private DNS, you typically create records and scopes/links via API/IaC/console rather than uploading a raw zone file. If running secondary DNS with zone transfers, secure transfer channels and permissions; never let arbitrary clients pull full zones.

Key elements to note:

- **SOA** holds zone management metadata and timers; `hostmaster.corp.example.` is the admin mailbox encoded in DNS format.
- **NS** declares authoritative nameservers for the zone; cloud private DNS may manage NS/SOA automatically.
- **A** points to a private IP; does not create routing.
- **CNAME** aliases to another name; resolvers still evaluate target resolution under DNS policy.
- **TTL 300** hints at ~5-minute normal caching per record data, without forcing runtimes to drop open connections after 5 minutes.
- **Serial** tracks traditional zone sync versions, not equivalent to managed cloud DNS resource versions.

### 15.3. Step-by-Step Test Scenario

1. **Create the private zone and records** in the lab scoped to the simulated production network.
2. **Scope query visibility:** link the zone or permit resolvers only for the prod network; leave dev clients unauthorized.
3. **Test A lookup:** from prod client, query `orders.prod.corp.example` and record the IP.
4. **Test CNAME lookup:** query `api.prod.corp.example`, inspect the alias and final IP.
5. **Test missing record:** query `missing.prod.corp.example`; note NXDOMAIN/NODATA, SOA, and observe negative caching.
6. **Test from unauthorized network:** confirm dev/public clients cannot obtain private records via unapproved resolvers/paths.
7. **Simulate hybrid forwarding:** office client queries on-prem resolver, forwarding `prod.corp.example` to an authorized inbound DNS endpoint.
8. **Test app connectivity:** DNS returns `10.30.20.15`; authorized client connects on TCP/443 if the API is up.
9. **Test unauthorized connection:** from a non-DB-tier client, attempt connecting to the lab DB port and verify firewall/ACL denial.
10. **Controlled record update:** move Orders API to a new lab endpoint, observing TTL, caches, and existing connections; maintain rollback.
11. **Verify audits:** edits to records, zone associations, or forwarding rules leave platform audit trails.
12. **Restore:** roll back records/associations and retest all involved networks.

### 15.4. Expected Results Matrix

| Test ID | Query Source / Action | Expected Result | Evidence |
| --- | --- | --- | --- |
| DNS-L01 | Prod client queries orders.prod.corp.example A | Returns 10.30.20.15 | Resolver, answer/TTL, timestamp |
| DNS-L02 | Prod client queries api.prod.corp.example | Shows alias resolving to Orders API | CNAME chain and final A |
| DNS-L03 | Prod client queries missing.prod.corp.example A | NXDOMAIN per zone config | Rcode, SOA/negative cache |
| DNS-L04 | Unlinked dev client queries same record | Does not receive out-of-scope private record | Resolver ID, query output, zone visibility |
| DNS-L05 | Authorized office client queries via forwarder | Returns private record cleanly | On-prem and cloud inbound endpoint query logs |
| DNS-L06 | Office client queries public hostname | Not mis-forwarded into private zone | Query path/logs and proper answer |
| DNS-L07 | Hybrid resolver down or TCP/53 blocked | Clear error detected and health alert fires | SERVFAIL/timeout, flow logs per test setup |
| DNS-L08 | Prod client calls Orders API post-DNS | Succeeds across TCP/TLS/authorization | DNS answer, route, TLS, and API logs |
| DNS-L09 | Unauthorized client calls DB directly | Rejected by firewall/SG/ACL | Hit counter and verified non-reachability |
| DNS-L10 | Orders API record updates IP | Client refreshes after cache conditions expire | TTL, fresh query, app retry, connection state |
| DNS-L11 | IPv6 client if present | AAAA/routing/policy align with design | Dig/Resolve-DnsName AAAA, IPv6 firewall |
| DNS-L12 | Unauthorized principal attempts private zone edit | Cannot alter records or associations | IAM deny and audit event (test only within lab permissions) |

**Test objective:** demonstrate the distinction among *DNS visibility*, *network reachability*, and *application authorization*. A dev client failing to resolve a private name does not prove it cannot connect to that private IP over another VPN route; verify firewalls independently.

## 16. Real-World Scenarios and Analysis

### Scenario A — Adding a Private Zone Unexpectedly Causes NXDOMAIN for Public Website

An enterprise operates public zone **example.com** with `portal.example.com`. Infrastructure creates a private zone **example.com** for internal hosts without copying public records that VPC clients still need.

**Symptom:** Internet users resolve `portal.example.com` normally, yet VPC workloads linked to the private zone get NXDOMAIN for it.

**Analysis:** the private zone is selected for the overlapping suffix, lacks `portal.example.com` in the private view, and the resolver does not fall back to public DNS. Solutions include **isolating private zones into a dedicated subdomain** or explicitly maintaining required split-view records depending on platform. Never "fix" this by opening all DNS egress to public resolvers and abandoning private DNS.

### Scenario B — VPN Client Cannot Resolve Cloud Names

VPC workloads resolve **orders.prod.corp.example**, while VPN laptops receive SERVFAIL or timeouts.

**Analysis:** check the laptop's active resolver, VPN DNS suffix policy, on-prem conditional forwarding, cloud inbound resolver endpoint, VPN routing, and UDP/TCP 53. Identify which rule catches the query and whether a forwarding loop exists. Once DNS succeeds, separately verify ACLs/TLS to Orders API.

### Scenario C — Pod Resolves DB Yet Cannot Connect

A pod in the `web` namespace resolves **db.prod.corp.example → 10.30.40.10**, yet TCP/5432 times out. An engineer proposes making the DB public to fix it.

**Analysis:** DNS returning an IP is an independent step; policy may be blocking Web→DB **intentionally under least privilege**. Check the connectivity matrix: if only Orders API may reach the DB, keep Web denied and route requests through Orders API as designed. Never expose the DB publicly or widen zones to bypass intended controls.

### Scenario D — Public DoH Client Fails to Resolve Internal Names

A desktop application is configured with direct DoH to a public resolver. While VPN DNS and private zones work fine, that specific app reports private hostnames cannot be found.

**Analysis:** the public resolver is not linked to internal zones. Configure an internal DoH/DoT-capable resolver if policy and tooling support it, or direct the app through the corporate resolution path per design. Avoid disabling all DNS protections just to let one app work.

### Scenario E — Private Endpoint Replacement Breaks Post-Rollout DNS

A storage private endpoint is replaced, yet the A/CNAME record in the private zone still points to the old IP.

**Analysis:** check endpoint lifecycle automation, record-update permissions, zone associations, and caches. Restore the valid record and test both DNS and TLS/authorization. To prevent recurrence, tie records to endpoint lifecycle automation and add synthetic lookups from critical VNets/VPCs.

### Scenario F — Query Logs Show Internal Names Sent to Public DNS

Egress DNS logs show numerous queries with suffix **mgmt.corp.example** heading to unapproved resolvers.

**Analysis:** investigate VPN split-DNS config, browser/app resolvers, DoH policies, DHCP, and forwarding. Also assess sensitivity of the exposed names. Blindly blocking all HTTPS will cause outages; pinpoint the exact endpoints, apps, workload identities, and policy-compliant egress controls.

### Scenario G — Administrative DNS Record Altered Without Authorization

An automation account holding edit permissions across the entire production zone accidentally or maliciously alters **auth.prod.corp.example**.

**Analysis:** inspect audit logs for who modified it, IAM permissions, IaC state, cache timing, and client behavior. Restore the approved record, narrow automation privileges, and verify certificates/TLS. If evidence shows connections hit an untrusted endpoint, engage incident response to assess impact—without claiming credentials were stolen solely because the record changed.

## 17. Review Questions

**Q1.** How does a private DNS zone differ from a public DNS zone?

*Hint:* Which resolvers/networks can see the data, association/forwarding mechanics, and access policies; records do not necessarily have to contain private IPs.

**Q2.** Does DNS returning a DB IP to a pod prove the pod is authorized to read the database?

*Hint:* No. DNS only locates IPs; firewalls, NetworkPolicies, TLS, and DB authorization govern connections and operations.

**Q3.** Why can VPC B fail to resolve a private zone even after peering with VPC A?

*Hint:* Network peering does not automatically grant private-zone association or DNS forwarding/peering per platform; inspect the resolver path.

**Q4.** Why can a public name return NXDOMAIN inside a VPC linked to an overlapping private zone?

*Hint:* The resolver may select the private zone first, find no matching record there, and return a negative answer without falling back publicly.

**Q5.** A VPN client using DoH to a public resolver cannot find a private name. Is the DNS zone definitely broken?

*Hint:* No. The client may be querying the wrong resolver; public resolvers lack visibility into private zones.

**Q6.** How do DNSSEC and DoT differ?

*Hint:* DNSSEC authenticates DNS data integrity/origin via signatures and trust chains, whereas DoT secures the transport channel to a resolver with TLS; neither replaces the other.

**Q7.** After switching an A record to a new IP, why do some clients keep using the old IP?

*Hint:* OS/recursive/runtime caches, negative caching, or connection pools; TTL never forces open sessions to close.

**Q8.** In hybrid DNS, when is an inbound resolver endpoint needed vs. an outbound resolver endpoint?

*Hint:* Inbound serves on-prem resolvers querying cloud private names; outbound lets cloud workloads query zones managed by on-prem DNS, per platform capability.

**Q9.** Can you store a password in a private zone TXT record because "nobody on the Internet sees it"?

*Hint:* No. Any client/resolver permitted to query, logs, and zone admins can read it; use a properly scoped secret manager.

**Q10.** Why does `dig +trace` fail to prove a private DNS zone works properly?

*Hint:* It can follow the public delegation hierarchy and bypass forwarding or zone associations used by apps; query the right resolver inside the right network.

**Q11.** What is the difference between NXDOMAIN and SERVFAIL?

*Hint:* NXDOMAIN means the name does not exist in an appropriate authoritative answer; SERVFAIL means the resolver failed to complete processing, with causes like upstream errors or validation failures.

**Q12.** If you create a private endpoint, is the public endpoint disabled automatically?

*Hint:* Never assume so. Verify the service's own network access properties, firewalls, zones, and routing per product.

## 18. Summary

- **Private DNS zones limit name resolution visibility** to authorized resolvers and networks; they are neither encryption nor application authorization.
- **Split-horizon DNS** can return different answers for the same name; overlapping private zones can produce NXDOMAIN for missing records if platforms do not fall back publicly.
- **Zone associations, resolver paths, forwarding, and network routes** must be designed explicitly; existing VPC/VNet peering or VPN tunnels do not automatically grant DNS visibility.
- **Cloud private DNS** spans distinct models: AWS Private Hosted Zones/Resolver, Azure Private DNS/VNet links/Private Resolver, Google Cloud DNS private zones/forwarding/peering; always verify platform-specific semantics.
- **Kubernetes Service DNS and cloud private zones** are separate naming scopes; pods may use CoreDNS and forwarding while still bound by network policies and application permissions.
- **DNSSEC, DoT/DoH, firewalls, IAM, and app TLS** solve distinct risks. DNSSEC does not encrypt, public DoH cannot resolve internal zones automatically, and private DNS does not replace service authentication.
- **Private zone security depends on record edit permissions, network links, query permissions, DNS egress, logs, and audits.** Never place secrets in TXT records or expose resolvers publicly.
- **TTLs/negative caching, forwarding loops, zone shadowing, and DNS leakage** are frequent failure sources; always test from the right client/resolver and separate DNS responses from app connections.
- **A complete rollout verifies both allow and deny cases**, covering IPv4/IPv6, VPN/hybrid, private endpoints, TLS/authorization, record-change workflows, telemetry, ownership, and rollback plans.
