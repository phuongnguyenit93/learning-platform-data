# Combining DNS and Routing for Hybrid Environments on Alibaba Cloud

## 1. Context, Scope, and Learning Objectives

An organization deploys applications on **Alibaba Cloud** while retaining legacy databases, ERP systems, Active Directory, or internal APIs in its data center. **Elastic Compute Service (ECS)** instances, containers in **Container Service for Kubernetes (ACK)**, and services inside a **Virtual Private Cloud (VPC)** must resolve on-premises service domain names and reach the right IP addresses. Conversely, hosts in the data center must resolve and access private domain names of cloud systems.

A common symptom: domain resolution returns the right private IP, yet the application still times out; or connecting by IP succeeds while the domain name fails. The cause lies across two related yet independently configured systems:

- **DNS** answers: "Which IP address currently corresponds to this service name?"
- **Routing** answers: "Which next hop must packets to that IP traverse, and can replies return?"

This lesson belongs to the **Hybrid and Inter-Region Connectivity** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The goal is designing secure, scalable, observable, and cost-controlled connectivity when Alibaba Cloud applications use VPC, ECS, OSS, RDS, containers, serverless, and event services alongside on-premises infrastructure or multiple regions.

After this lesson, learners will be able to:

1. Distinguish DNS control from IP forwarding; explain why success at one layer does not prove the other layer works.
2. Plan CIDRs, domain namespaces, authoritative/recursive DNS, and paths between VPCs and data centers.
3. Configure **Alibaba Cloud DNS Private DNS (PrivateZone)** with private authoritative zones, **forwarding rules**, **outbound endpoints**, and **inbound endpoints**.
4. Describe connectivity across **Cloud Enterprise Network (CEN), Enterprise Edition Transit Router (TR), VPN Gateway, Express Connect/VBR**, or appropriate private connectivity options.
5. Verify forward/return routes, route propagation, CIDR conflicts, Security Groups, ACLs, and DNS ports UDP/TCP 53.
6. Propose split-horizon DNS designs, scope restrictions, and forwarding-loop prevention.
7. Troubleshoot layer by layer: DNS → IP reachability → TCP/TLS → application; evaluate latency, redundancy, security, and cost.

**Scope:** configurations below use illustrative diagrams and addresses. Feature names, quotas, permissions, and endpoint choices vary by region and Console/API version; always check Alibaba Cloud docs and your live network before production deployment.

## 2. Two Layers That Must Align

### 2.1. DNS Is the Service Discovery Layer

When an app calls **https://orders.idc.example.com**, the DNS resolver returns an A or AAAA record, such as **172.20.10.20**. That record may come from cache, a private authoritative zone, or an on-premises DNS server depending on query policy. DNS does not create a network path to the returned IP.

Components to distinguish:

| Component | Role | Hybrid Example |
|---|---|---|
| DNS client/stub resolver | Sends queries from ECS, containers, or on-prem hosts | Application running on ECS |
| Recursive resolver | Finds/forwards and caches answers for clients | VPC default DNS or corporate resolver |
| Authoritative DNS | Stores official records for a zone | On-prem DNS managing `idc.example.com` |
| Private authoritative zone | Returns private records scoped to linked VPCs | PrivateZone managing `cloud.example.com` |
| Forwarding rule | Selects target DNS server by domain suffix | `idc.example.com` → on-prem DNS |
| Outbound endpoint | Sends queries from Private DNS to external DNS outside VPC | Private source IPs seen by on-prem resolver |
| Inbound endpoint | Allows on-prem resolvers to query Private DNS | Private service IPs provisioned in VPC |

On ECS instances using Alibaba Cloud's default config, internal DNS typically uses **100.100.2.136** and **100.100.2.138**. When using PrivateZone, it is generally best to retain default DNS and configure rules/scopes in the DNS service rather than manually changing `/etc/resolv.conf` on every ECS. For containers and custom-DNS environments (such as CoreDNS in ACK), inspect the actual query path because workloads may not query those two default addresses directly.

### 2.2. Routing Is the Data Transport Layer

Once ECS obtains **172.20.10.20**, it sends TCP packets to that IP. VPC route tables, Transit Router, VPN/Express Connect, and on-premises routers must deliver packets **and return replies**. Security Groups, network ACLs, firewalls, host firewalls, and the target service must permit the connection.

~~~mermaid
flowchart TD
    A["App: orders.idc.example.com"] --> B["DNS resolver by suffix and scope"]
    B --> C["Returns A = 172.20.10.20"]
    C --> D["VPC route table: 172.20.0.0/16"]
    D --> E["CEN Transit Router / VPN / Express Connect"]
    E --> F["Data center router and firewall"]
    F --> G["API: 172.20.10.20:443"]
    G --> H["Return path back to 10.30.10.15"]
    H --> I["TCP/TLS and app receive response"]
~~~

**Two types of reachability** are required in the same access flow:

- DNS queries from clients or DNS outbound endpoints to authoritative DNS servers.
- Application packets from clients to the service IP returned by DNS.

A diagram showing only the API flow while omitting DNS paths may pass in a lab and break in production once caches expire.

### 2.3. Troubleshooting Identification Matrix

| Test Result | Initial Conclusion | Investigation Direction |
|---|---|---|
| DNS fails, direct IP connection succeeds | Likely resolution error | Zone, forward rule, endpoint, cache, DNS ports |
| DNS returns right IP, IP connection times out | Likely network path or firewall issue | Bidirectional routes, CEN/VPN, SGs/ACLs, ports |
| DNS and TCP succeed, TLS fails | Network path likely open | SNI, certificate, trust chain, clock skew |
| DNS returns unexpected public IP | Wrong view/scope or bypassing private resolver | Private zone association, split-horizon, resolver |
| DNS returns stale private IP | Cache/TTL, authoritative source, or record sync | Query each resolver directly, check TTL |
| Connectivity works in one direction only | Missing reverse route/forwarder or firewall | Check both source–destination pairs separately |

## 3. Example Architecture: Alibaba Cloud and Data Center

Suppose an enterprise has an on-premises data center and cloud applications in **Singapore**. CIDRs below are illustrative private ranges; substitute your real IP plan and avoid conflicts.

| Component | Sample Value | Meaning |
|---|---|---|
| Cloud VPC | 10.30.0.0/16 | Workload VPC |
| Application vSwitch | 10.30.10.0/24 | ECS/ACK workloads |
| Application ECS | 10.30.10.15 | Client calling on-prem ERP |
| vSwitch for DNS endpoints | 10.30.20.0/24 | Private endpoints, if required by design |
| On-prem network | 172.20.0.0/16 | Data center network |
| On-prem DNS 1 | 172.20.0.53 | Internal DNS server |
| On-prem DNS 2 | 172.20.0.54 | Backup resolver |
| On-prem API | 172.20.10.20:443 | `orders.idc.example.com` |
| Cloud Private DNS zone | `cloud.example.com` | Managed by PrivateZone |
| Cloud Private DNS record | `api.cloud.example.com` → 10.30.10.15 | Private service name |
| Private DNS inbound IPs | 10.30.20.53 and 10.30.20.54 | Example endpoint-assigned IPs, not live IPs |
| DNS outbound source IPs | 10.30.20.60 and 10.30.20.61 | Example endpoint source IPs, not live IPs |
| Hybrid connectivity | VPN/Express Connect + CEN/TR if hub-based | Bidirectional IP path |

~~~mermaid
flowchart TB
    subgraph CLOUD["Alibaba Cloud, Singapore"]
        APP["ECS 10.30.10.15"]
        RES["VPC private resolver / PrivateZone"]
        OUT["Outbound endpoint\n10.30.20.60/.61"]
        IN["Inbound endpoint\n10.30.20.53/.54"]
        TR["CEN Enterprise Transit Router"]
        DNSZONE["Zone cloud.example.com\napi → 10.30.10.15"]
        APP -->|DNS query| RES
        RES -->|forward idc.example.com| OUT
        IN --> RES
        DNSZONE --> RES
        APP -->|TCP to 172.20.10.20| TR
    end

    subgraph IDC["Data Center"]
        DNS["Corporate DNS\n172.20.0.53/.54"]
        ERP["ERP API\n172.20.10.20:443"]
        CLIENT["On-prem client"]
        CLIENT --> DNS
    end

    OUT -->|UDP/TCP 53| LINK["VPN / Express Connect / VBR"]
    DNS -->|conditional forward cloud.example.com| LINK
    LINK --> IN
    LINK --> DNS
    TR <--> LINK
    LINK <--> ERP
    CLIENT -->|TCP to cloud app| LINK
~~~

Traffic from the on-prem client to the cloud API must traverse the hybrid link and **routes between `172.20.0.0/16` and `10.30.0.0/16`**. DNS arrows depict queries and do not mean PrivateZone automatically builds IP routes. Actual connectivity may use a central router, a CEN Transit Router in a hub account, or a VPN bound directly to the VPC. Choose one suitable architecture and clearly document link ownership.

## 4. Designing Namespaces and Zone Ownership

### 4.1. Separating Namespaces by Authoritative System

A manageable approach:

- **`idc.example.com`**: records managed by on-premises DNS; cloud forwards this suffix to on-prem DNS.
- **`cloud.example.com`**: records managed by PrivateZone; on-prem forwards this suffix to inbound endpoints.
- **`example.com` (public)**: public records managed by public authoritative DNS. Avoid creating a private zone matching the root public domain without analyzing split-horizon impacts.

| Service Name | Sample A Record | Authoritative Source | Who Queries? |
|---|---|---|---|
| `orders.idc.example.com` | 172.20.10.20 | On-prem DNS | Cloud ECS and on-prem |
| `ldap.idc.example.com` | 172.20.10.30 | On-prem DNS | Authorized workloads |
| `api.cloud.example.com` | 10.30.10.15 | PrivateZone | Cloud and on-prem workloads |
| `portal.example.com` | Public IP per DNS | Public DNS | Internet clients |

**Each suffix should have one authoritative system of record and one update owner.** Multiple resolvers and caches may exist, yet two teams should never independently edit zones with the same name and expect consistent answers.

### 4.2. Split-Horizon DNS and Effective Scope

**Split-horizon DNS** answers the same domain differently depending on query source or view. For example, **`api.example.com`** has a public A record for Internet customers and a private A record **10.30.10.15** for the application VPC.

In Alibaba Cloud **Private DNS (PrivateZone)**, a private zone must be linked to the **exact VPCs in its effective scope** for private records to take effect for those VPCs' resolvers. Creating the zone and record alone is insufficient. If a private zone shares a public domain's name, private records can **override public answers within linked VPCs**, shadowing hosts absent from the private zone.

When you need to return declared private records while still resolving unconfigured public subdomains, check the **subdomain recursive resolution proxy** option. Test cases with records present, records absent, CNAMEs, NXDOMAIN, and overlapping forwarding rules. Never assume unrecorded hosts automatically fall back to public DNS in all PrivateZone configurations.

### 4.3. CNAMEs and TTLs Do Not Replace Routing

TTL (Time To Live) controls how long clients/resolvers cache DNS records; it **does not** modify IP routes, update firewalls, or open access. A CNAME pointing to another domain triggers additional queries, so ensure the target domain is also resolvable and routable.

When migrating a service from the data center to the cloud, lower TTLs ahead of planned cutover, watch out for negative caching, and check application-level caches. Never assume changing a DNS record immediately moves all existing TCP connections to the new IP; open sessions and connection pools may keep using the old target.

## 5. Private Connectivity via CEN, VPN Gateway, and Express Connect

### 5.1. Choosing the Connectivity Method

| Option | Primary Role | Scenario |
|---|---|---|
| VPN Gateway / IPsec-VPN | Encrypted connectivity over eligible transport | Flexible rollout, backup, or medium scale |
| Express Connect + VBR | Dedicated link from data center to Alibaba Cloud | Steady bandwidth, strict latency/reliability needs |
| CEN + Enterprise Edition Transit Router | Centralizes connections across multiple VPCs, VBRs, or VPNs across regions | Multi-account, multi-VPC, hybrid enterprise |
| CEN inter-region connection | Connects transit routers across different regions | Private cross-region applications |
| VPC peering connection | Direct link between eligible VPCs | Small VPC count, simple design |

**CEN does not replace VPN or Express Connect to a data center.** CEN provides connectivity and routing governance among attached network instances. To reach beyond the cloud, you need VPN/VBR or a suitable on-prem link, subject to regional and product constraints.

### 5.2. Route Tables at Every Forwarding Hop

For the example in Section 3, at minimum you need:

| Location | Destination | Next Hop / Target | Purpose |
|---|---|---|---|
| VPC route table bound to app vSwitch | 172.20.0.0/16 | VPC attachment to Transit Router or VPN gateway per architecture | ECS reaches data center |
| CEN Transit Router route table | 172.20.0.0/16 | Data center VBR/VPN connection | Forwards to on-prem |
| CEN Transit Router route table | 10.30.0.0/16 | Workload VPC attachment | Forwards to cloud |
| On-prem router | 10.30.0.0/16 | VPN tunnel / Express Connect | On-prem reaches ECS / inbound endpoints |
| Cloud route for DNS outbound IPs | 172.20.0.53/32 and .54/32 or DNS subnet | Appropriate hybrid connection | Forwards queries to on-prem |
| Both-side firewalls | UDP/TCP 53 and required app ports | Allow exact sources/destinations | Enables DNS and apps |

Actual next hops and how routes enter VPCs depend on attachment type and auto-route options. With Enterprise Transit Router, distinguish **association** (which route table evaluates forwarding for an attachment's inbound traffic) from **propagation** (which routes are learned/advertised into a table). Having a CEN connection active does not prove prefixes have been learned into route tables and are usable from every vSwitch.

**Longest-prefix match** governs route selection when multiple CIDRs match. If a VPC has `0.0.0.0/0` pointing to a NAT Gateway and `172.20.0.0/16` pointing to CEN, traffic to `172.20.10.20` picks `172.20.0.0/16`. If a `/24` route within that prefix points elsewhere, the `/24` takes precedence.

Certain auto-add route options when attaching a VPC to CEN can insert three broad routes—**10.0.0.0/8**, **172.16.0.0/12**, **192.168.0.0/16**—toward the Transit Router. Do not assume these are always safe for enterprise networks: overly broad routes can pull internal traffic unexpectedly. Inspect the VPC route table afterward and use specific prefixes where conflicts exist.

### 5.3. Return Paths and Overlapping CIDRs

Verify **ECS 10.30.10.15 → on-prem API 172.20.10.20**, then test the reverse **on-prem API → 10.30.10.15**. With stateful firewalls, session replies are normally tracked, yet routers on both ends must still know the return direction and policies must allow it.

If the data center and VPC share an overlapping CIDR—for example, both using **10.30.0.0/16**—standard routing cannot disambiguate the two networks reliably. Use non-overlapping ranges or private address NAT solutions such as **VPC NAT Gateway**, coordinating NAT IPs, rules, routes, and DNS together. NAT does not automatically fix all IP overlap: DNS may need to return **translated** IPs rather than original IPs on each side.

## 6. Private DNS (PrivateZone) for Cloud-to-On-Prem

Goal: from ECS **10.30.10.15**, query **orders.idc.example.com** and receive **172.20.10.20** via data center DNS.

### 6.1. Components

1. On-prem DNS **172.20.0.53/.54** is authoritative for **`idc.example.com`** or can query the corresponding authoritative DNS.
2. PrivateZone **Forwarding Management** creates an **outbound endpoint** in the VPC with available allocated private source IPs.
3. Create a **forwarding rule** for suffix **`idc.example.com`**, pointing to the two on-prem DNS servers.
4. Bind the rule to the exact VPC (effective scope) used by the ECS.
5. Ensure VPC → on-prem DNS has routes, firewalls allow **UDP/TCP 53** from the outbound endpoint source IPs, and a return path exists.

~~~mermaid
sequenceDiagram
    participant ECS as ECS/APP
    participant RES as Private DNS resolver
    participant OUT as Outbound endpoint
    participant IDC as On-prem DNS
    ECS->>RES: A orders.idc.example.com
    RES->>OUT: Match forward rule idc.example.com
    OUT->>IDC: DNS query UDP/TCP 53
    IDC-->>OUT: A 172.20.10.20
    OUT-->>RES: DNS answer
    RES-->>ECS: A 172.20.10.20
    Note over ECS,IDC: DNS complete; app needs separate route to 172.20.10.20
~~~

Outbound endpoint addresses are the **source IPs of outgoing queries**, not the ECS's IP. Therefore, if the data center firewall whitelists only **10.30.10.15** and omits **10.30.20.60/.61**, forwarding can time out even while the ECS reaches the API directly by IP.

### 6.2. Console Configuration Steps

1. Open **Alibaba Cloud DNS → Private DNS (PrivateZone)** and activate paid features as needed.
2. Under **Forwarding Management**, create an outbound endpoint in a supported region/VPC/vSwitch, configuring source IPs or letting the system assign them per guide.
3. Wait for the endpoint to become active; record all source IPs.
4. Add a forwarding rule for **`idc.example.com`**, entering upstream DNS **172.20.0.53** and **172.20.0.54** (DNS port as configurable).
5. Select **Effective Scope** binding the rule to the VPC hosting the app ECS; verify cross-account/cross-region VPCs if they also need resolution.
6. On the data center firewall, permit only the endpoint source IPs to reach the DNS servers on UDP/TCP 53; verify IP return routes.
7. From the ECS, query the domain and inspect the reply, then test TCP connectivity to the target IP.

Never create an empty private authoritative zone **`idc.example.com`** at the same time assuming the forwarding rule always takes priority. **A private authoritative zone may be evaluated before forwarding rules**; if the zone shadows the suffix, queries can return NXDOMAIN or stale records. Verify exact lookup precedence and recursive proxy settings in your version's docs.

## 7. Inbound Endpoints for On-Prem-to-Cloud DNS

Reverse direction: an on-prem machine needs to resolve **`api.cloud.example.com`** to **10.30.10.15**. The on-prem machine queries internal DNS **172.20.0.53/.54**, which forwards suffix **`cloud.example.com`** to a **Private DNS inbound endpoint** in the cloud.

### 7.1. Why Do We Need an Inbound Endpoint?

PrivateZone's default internal DNS **100.100.2.136/100.100.2.138** serves clients inside Alibaba Cloud. For clients outside the VPC, create a **custom inbound endpoint** assigned private service IPs inside a chosen vSwitch routable over VPN/Express Connect. Do not assume on-prem routers/data centers can reach the two system-assigned DNS addresses like an ordinary private endpoint.

Per product documentation, an inbound endpoint serving **external-to-VPC** clients is scoped to its **inbound VPC**. Zones and forwarding rules must align with the **inbound VPC's effective scope**. When another VPC hosts zones/records, design zone associations or DNS architecture intentionally rather than assuming queries arriving at VPC-A's inbound IP always inherit configurations attached only to VPC-B.

### 7.2. Resolution Flow

~~~mermaid
sequenceDiagram
    participant APP as On-prem client
    participant DNS as Data center DNS
    participant IN as Private DNS inbound
    participant ZONE as PrivateZone cloud.example.com
    APP->>DNS: A api.cloud.example.com
    DNS->>IN: Conditional forward cloud.example.com
    IN->>ZONE: Check zone in effective scope
    ZONE-->>IN: A 10.30.10.15
    IN-->>DNS: DNS response
    DNS-->>APP: A 10.30.10.15
    Note over APP,ZONE: Subsequent HTTPS traffic follows on-prem to VPC route
~~~

DNS queries fail if the on-prem router lacks a route to the inbound endpoint service IPs or the endpoint's Security Group blocks source **172.20.0.53/.54** on **UDP/TCP 53**.

### 7.3. Step-by-Step Configuration

1. Create private authoritative zone **`cloud.example.com`** in Private DNS and add record **`api A 10.30.10.15`** with an appropriate TTL.
2. Set **Effective Scope** linking the zone to the VPC hosting the inbound endpoint and any VPCs consuming it directly, per feature prerequisites.
3. Go to **Inbound Endpoint → Add Inbound Endpoint**, specify the inbound VPC, Security Group, vSwitches/zones, and at least two available service IPs per availability recommendations.
4. Record the actual assigned IPs, wait for active state, and confirm no IP collision with ECS instances.
5. Configure the inbound endpoint Security Group to allow **UDP/TCP 53** strictly from the right on-prem DNS servers or resolver CIDRs; restrict unnecessary sources.
6. Verify routes from data center **172.20.0.53/.54 → 10.30.20.53/.54** and return paths.
7. On data center DNS, create a **conditional forwarder** for suffix **`cloud.example.com`** pointing to both inbound service IPs.
8. Test queries from an on-prem host using its default resolver, then query each inbound IP directly to isolate issues if needed.

Example on **BIND** at the data center (configuration framework only, for environments with DNS admin authority):

~~~conf
zone "cloud.example.com" {
    type forward;
    forward only;
    forwarders {
        10.30.20.53;
        10.30.20.54;
    };
};
~~~

Note: the two IPs above are illustrative; use the real IPs assigned to your inbound endpoint. BIND ACLs, DNS views, recursion policies, and reload permissions must be governed separately. Using **`forward only`** prevents internal DNS from falling back to public recursion for that suffix if forwarders fail to answer—useful to prevent leaking private names, though requiring redundant endpoints and alerts.

On Windows Server DNS, configure **Conditional Forwarders** for the corresponding suffix, enter the inbound IPs, and select replication scope if integrated with Active Directory. Never set the inbound endpoint as the default resolver for all data center domains when only forwarding one suffix is needed.

### 7.4. Preventing Forwarding Loops

A classic loop:

- Alibaba Private DNS forwards **`cloud.example.com`** to on-prem DNS.
- On-prem DNS forwards **`cloud.example.com`** back to the inbound endpoint.

If neither side holds an authoritative record, queries bounce until timeout/SERVFAIL. Keep **`idc.example.com`** owned by on-prem, **`cloud.example.com`** owned by PrivateZone, and forward **strictly toward the authoritative owner**. With overlapping suffixes, verify lookup/forwarding order and zone hierarchy policies before deploying.

## 8. Combining DNS with Inter-Region, Multi-VPC, and Multi-Account Connectivity

### 8.1. CEN Connects Networks; PrivateZone Governs Resolution Scope

Suppose the enterprise adds VPC-B in **Japan (Tokyo)** with private CIDR **10.40.0.0/16**, while VPC-A in Singapore uses **10.30.0.0/16**.

~~~mermaid
flowchart LR
    IDC["Data Center 172.20.0.0/16"]
    TRS["Transit Router Singapore"]
    TRA["Transit Router Tokyo"]
    VPCA["VPC-A Singapore\n10.30.0.0/16"]
    VPCB["VPC-B Tokyo\n10.40.0.0/16"]
    DNS["Private DNS zones\ncloud.example.com, idc.example.com"]
    IDC <-->|VPN / Express Connect| TRS
    TRS <--> VPCA
    TRS <-->|CEN inter-region connection| TRA
    TRA <--> VPCB
    VPCA -. "scope / forwarding" .-> DNS
    VPCB -. "scope / forwarding" .-> DNS
~~~

CEN provides **one Transit Router per region within each CEN instance** and **inter-region connections** linking TRs across regions. Configuring CEN routes/propagation so VPC-B can reach on-prem does not mean VPC-B apps will automatically resolve **`idc.example.com`**. You must verify:

- **DNS client path:** Which resolver does VPC-B use? Is the forwarding rule bound to VPC-B, or is an intermediate resolver endpoint reachable?
- **Zone effective scope:** Is private zone **`cloud.example.com`** associated with VPC-B?
- **Network path:** Do bidirectional routes exist from VPC-B to on-prem DNS, inbound/outbound endpoints, and APIs?
- **Region constraints:** Are PrivateZone, endpoints, cross-region VPC associations, and forwarding supported in the selected regions?
- **Cost and latency:** Cross-region DNS resolution increases latency, regional dependency, and cost. Monitor and place caches/forwarders close to workloads when sensible.

### 8.2. Centralizing Zones Across Multiple Accounts

If applications span multiple Alibaba Cloud accounts, you can use PrivateZone **cross-account VPC association** within supported scopes and rules. This lets a centrally managed zone take effect in another account's VPCs without duplicating zones per account.

Items to verify when applying: accounts must belong to the same China/International site per service rules, confirm linked accounts, account for VPC list sync delays, zone edit permissions, billing on the zone-owning account, and operational ownership. Avoid maintaining separate copies of identically named zones per account with drifting records.

When using CEN to link many networks, maintain **a DNS scope map** alongside **a route map**. Seeing peering/TR connections in Connected state is never enough.

### 8.3. Two-Region Architecture Template

| Aspect | Singapore | Tokyo |
|---|---|---|
| VPC | 10.30.0.0/16 | 10.40.0.0/16 |
| Application | `api-sg.cloud.example.com` | `api-jp.cloud.example.com` |
| Zone scope | Includes VPC-A | Includes VPC-B if association succeeds |
| Path to IDC | TR Singapore → VPN/VBR | TR Tokyo → inter-region → TR Singapore → VPN/VBR |
| Private DNS for IDC | Appropriate forward rule or hub resolver | Forward rule / endpoint usable by VPC-B |
| Availability requirements | DNS routes + data + return path | Inter-region routes + DNS + return path |
| Cost | DNS endpoints + local connectivity | DNS and inter-region transfer/bandwidth |

If **shifting traffic when Singapore fails**, updating DNS from Singapore's IP to Tokyo's IP is only one piece. The Tokyo service must be ready, routes and firewalls to databases or data sources must work, data must be replicated per RPO, and failover must handle caches/TTLs and persistent connections. Never assume a round-robin record or low TTL equals disaster recovery.

## 9. Resolution Order, Overlapping Zones, and Design Pitfalls

### 9.1. Understanding Lookup Order

Private DNS involves **private authoritative zones, caches, forward zones, and public recursion**. Official documentation explains that lookup order depends on zones, cache, and the **recursive resolution proxy for subdomains** option. When a host has a record in an active private authoritative zone, the private answer returns first for clients in scope. When no record exists, queries may return NXDOMAIN or proceed via cache/forward/public recursion depending on configuration.

Example:

| Name | Scenario | Expectation to Verify |
|---|---|---|
| `api.cloud.example.com` | Record exists in PrivateZone and VPC is associated | Returns 10.30.10.15 |
| `other.cloud.example.com` | No private record | Check proxy/forward rules; do not assume auto-fallback |
| `orders.idc.example.com` | Forward rule to on-prem | Returns 172.20.10.20 when upstream is reachable |
| `www.example.com` | Public DNS | Returns public record if no private zone shadows it |
| `cname.cloud.example.com` | CNAME to `orders.idc.example.com` | Client/resolver further resolves via forward rule |

A private zone matching a public domain name can cause **shadowing**. Before associating **`example.com`** instead of just **`cloud.example.com`**, inventory every active public and private host. Prefer clean subdomain separation over wildcarding or shadowing an entire apex domain.

### 9.2. DNS Forwarding Loops and Misconfigured Recursive Proxies

| Misconfiguration | Possible Symptom | Prevention |
|---|---|---|
| Cloud forwards `cloud.example.com` to on-prem, on-prem forwards back | SERVFAIL/timeout and query storm | Define authoritative owner; forward one way only |
| Forward rule suffix too broad | Other services' queries sent to on-prem | Use specific suffixes and test first |
| Empty private zone shadows public domain | NXDOMAIN or unexpected answers | Populate records before setting effective scope; test recursive proxy |
| Outbound forwards invalidly to inbound in same VPC | Loop or rejected config | Check endpoint IPs and ensure rules do not self-reference |
| Two separate zones maintain records for the same name | Inconsistent answers | Define system of record and update workflow |
| TTL too long before cutover | Clients hold stale IP longer than expected | Lower TTL ahead of change; monitor caches |

### 9.3. IPv4/IPv6 and Returned Addresses

If DNS holds both **A** and **AAAA** records while hybrid connectivity only routes IPv4, applications may prefer IPv6 and time out. Evaluate IPv6 connectivity, DNS behavior, and client config. Do not add AAAA records just for completeness if IPv6 lacks routes and security controls.

For hybrid workloads behind private NAT, returned records in each network may need to reflect **post-NAT IPs**; raw remote IPs might not be routable. Document name → IP mappings per view clearly and update them whenever NAT rules change.

## 10. Dependency-Ordered Deployment Workflow

A rollout can follow these stages:

~~~mermaid
flowchart TD
    A["1. Audit IP plan, domains, ownership"] --> B["2. Provision VPN/Express Connect/CEN"]
    B --> C["3. Configure bidirectional routes"]
    C --> D["4. Verify IP and DNS port 53 firewalls"]
    D --> E["5. Create private zone, inbound/outbound endpoints"]
    E --> F["6. Bind effective scope and conditional forward rules"]
    F --> G["7. Test bidirectional DNS"]
    G --> H["8. Test TCP/TLS/app by hostname"]
    H --> I["9. Enable monitoring, audit, config backups"]
    I --> J["10. Cut over traffic per plan"]
~~~

**Step 1 — Survey:** document VPC CIDRs, on-prem CIDRs, DNS server IPs, authoritative zones, links, and accounts/regions. Check for zero IP overlap and compile allowed firewall sources/destinations.

**Step 2 — Connectivity:** provision VPN/Express Connect, VBR, and CEN/TR as needed; wait for live operational status and confirm links/tunnels. Across multiple regions, create inter-region connections and verify bandwidth/routes.

**Step 3 — Routing:** configure vSwitch-associated VPC route tables, TR associations/propagations, on-prem router routes, and firewalls; test forward and return paths. Do not route `0.0.0.0/0` to the data center if only private traffic is intended.

**Step 4 — DNS path:** open **UDP/TCP 53** between outbound endpoint source IPs and on-prem DNS, and between on-prem DNS and inbound service IPs. Check real source IPs after any NAT/firewalls. Do not block TCP 53 if large responses or TC (truncated) flags occur.

**Step 5 — Private DNS:** create private zones/records, forward rules, endpoints with at least two IPs across zones where supported, apply effective scopes, and verify RAM admin permissions.

**Step 6 — Validate changes:** never flip default resolvers/DNS across all hosts at once. Test from one ECS and one on-prem DNS client before rolling out broadly.

**Step 7 — Finalize:** update runbooks and domain/route/owner maps; archive query evidence, query metrics, and costs.

## 11. Hands-On End-to-End Testing

### 11.1. Cloud-to-On-Prem Testing from ECS

From an ECS inside the VPC attached to the forwarding rule:

~~~bash
# Check the machine's default resolver (Linux):
cat /etc/resolv.conf

# Query Alibaba Cloud's default Private DNS:
dig @100.100.2.136 orders.idc.example.com A +time=2 +tries=1

# Query the secondary resolver:
dig @100.100.2.138 orders.idc.example.com A +time=2 +tries=1

# Test upstream DNS directly if network and ACLs allow:
dig @172.20.0.53 orders.idc.example.com A +time=2 +tries=1

# Test TCP DNS if UDP fails or responses are large:
dig +tcp @100.100.2.136 orders.idc.example.com A +time=2 +tries=1
~~~

Expected: returns **172.20.10.20** via Private DNS when the forward rule, effective scope, and upstream are healthy. Direct queries to on-prem DNS isolate DNS issues; if direct queries also time out, inspect the network path to the DNS server before tweaking PrivateZone.

Verify HTTPS by hostname:

~~~bash
# Normal application path:
curl -v --connect-timeout 5 --max-time 15 https://orders.idc.example.com/health

# Bypass DNS lookup for this name while preserving Host/SNI to isolate DNS errors:
curl -v --connect-timeout 5 --max-time 15 \
  --resolve orders.idc.example.com:443:172.20.10.20 \
  https://orders.idc.example.com/health
~~~

If the second command succeeds while the first fails, focus on DNS. If both time out, check routes/firewalls or the service. If TCP connects yet TLS complains about certificate mismatch, fix the hostname/certificate/trust—never tweak routes to "fix" a TLS error.

**Note on `ip route`:** On a Linux ECS, **`ip route get 172.20.10.20`** shows OS routing to the VPC gateway; it does not replace checking **Alibaba Cloud–managed route tables**. VPC/TR routes must still be checked in the Console/API, especially when a VPC uses multiple custom route tables.

### 11.2. On-Prem-to-Cloud Testing

On an on-prem test host with `dig`:

~~~bash
# Query corporate DNS; forwarder should reach Private DNS:
dig @172.20.0.53 api.cloud.example.com A +time=2 +tries=1

# Query the real provisioned inbound endpoint directly:
dig @10.30.20.53 api.cloud.example.com A +time=2 +tries=1

# Test DNS over TCP:
dig +tcp @10.30.20.54 api.cloud.example.com A +time=2 +tries=1
~~~

On Windows PowerShell:

~~~powershell
Resolve-DnsName api.cloud.example.com -Type A -Server 172.20.0.53
Resolve-DnsName api.cloud.example.com -Type A -Server 10.30.20.53
Test-NetConnection 10.30.10.15 -Port 443
~~~

Expect record **10.30.10.15** from both lookups and TCP/HTTPS service reachability once routes, firewalls, and the app are up. Inbound IPs above are illustrative only.

### 11.3. Building an Evidence Table

| Test | Tool / Source | Expected Result |
|---|---|---|
| Forward cloud → on-prem | `dig` from ECS | A record `172.20.10.20` |
| Direct upstream DNS | `dig` to `172.20.0.53` | A record matches authoritative source |
| Forward on-prem → cloud | `dig` from data center | A record `10.30.10.15` |
| Direct inbound endpoint | `dig` to service IP | Returns PrivateZone record |
| VPC routing | VPC Route Tables | IDC prefix points to right connection |
| CEN/TR routing | CEN Transit Router | Contains IDC & VPC prefixes, right association |
| IDC routing | Router/VPN/VBR | VPC prefix returns toward cloud |
| Application | `curl` or business client | TLS and health check succeed |
| Audit / cost | Private DNS/CEN/billing | Metrics, owners, estimates recorded |

Log **test timestamp, source, DNS server queried, query type, record TTL, returned IP, route ID, and application status**. Run tests from the actual VPC/vSwitch and on-prem network; running `dig` from an Internet laptop does not prove a private zone works.

## 12. Layer-by-Layer Troubleshooting

| Symptom | Causes to Check | Resolution |
|---|---|---|
| ECS gets NXDOMAIN for `orders.idc.example.com` | Private authoritative zone shadows suffix, wrong forward rule/scope | Check lookup order, zone association, recursive proxy, and rules |
| ECS `dig` times out only for IDC suffix | Outbound endpoint down, DNS server or port 53 blocked | Check endpoint status, routes/ACLs, on-prem DNS |
| ECS `dig` returns right IP yet `curl` times out | Missing route to `172.20.0.0/16` or broken return path/firewall | Check VPC routes, TR, VPN, IDC router, SGs |
| On-prem fails to resolve `cloud.example.com` | Conditional forwarder wrong IP, inbound endpoint not ready | Inspect on-prem DNS config, inbound status/SG |
| On-prem `dig` directly to inbound works, corporate DNS fails | Corporate DNS forwarder/view/cache config | Check `named.conf`, Windows DNS Conditional Forwarder |
| On-prem gets public IP instead of private | Query hit public resolver or mismatched zone scope | Ensure queries hit corporate DNS forwarding to inbound |
| VPC-B Tokyo fails resolution while VPC-A Singapore works | Zone effective scope or forward rule missing VPC-B | Verify associations per region/account |
| CEN routes exist and tunnel is up yet app fails | Prefix overlap, route conflict, TR association/propagation | Inspect live routes per table, fix by ownership |
| Intermittent resolution failures | Inconsistent upstream DNS or one unhealthy endpoint | Test each upstream/inbound/outbound IP, HA, and firewalls |
| DNS returns stale A record | Cache, long TTL, negative caching, or unsynced records | Query authoritative and resolvers separately, check TTL |
| DNS returns AAAA yet IPv6 fails | Missing IPv6 routes or firewalls | Fix IPv6 path or review records/client behavior |
| Repeated SERVFAIL responses | DNS forwarding loop or broken upstream | Trace suffix/forwarder graph, break cycle |

Diagnostic sequence:

1. **Isolate DNS:** domain name, A/AAAA/CNAME type, responding server, NXDOMAIN/SERVFAIL/timeout status.
2. **Isolate DNS endpoint networking:** upstream IP, endpoint source IP, UDP/TCP 53, return path.
3. **Isolate application networking:** service IP, target CIDR, VPC route table, TR association/propagation, VPN/VBR, Security Groups, and firewalls.
4. **Isolate application:** TCP handshake, TLS hostname/SNI, authentication, logs, and health.
5. **Check reverse direction:** query from on-prem and trace on-prem → cloud routes rather than testing one way only.
6. **Change one variable at a time**, capture before/after, monitor alerts, and keep rollback plans ready for production DNS and routes.

## 13. High Availability, Latency, and Recovery

### 13.1. Separate DNS Redundancy from Network Redundancy

A hybrid service depends on at least three paths:

1. **DNS resolution**: private resolvers, inbound/outbound endpoints, and authoritative DNS stay reachable.
2. **IP transport**: VPN/Express Connect, Transit Router, routes, and firewalls work bidirectionally.
3. **Applications and data**: target services, databases, authentication, and dependencies remain healthy.

Having two on-prem DNS servers over a single Express Connect circuit will not survive a circuit cut. Conversely, two VPN tunnels pointing to one DNS server will not protect apps when that DNS server fails.

| Component | Redundancy Measure | What to Test |
|---|---|---|
| On-prem DNS | At least two resolvers/authoritative servers where feasible | Shut down one DNS server at a time, verify queries |
| Private DNS outbound | Multiple endpoint source IPs/zones per feature support | Lose one endpoint and verify resolution continues |
| Private DNS inbound | At least two service IPs across zones where supported | Corporate conditional forwarder still gets answers |
| VPN | Dual tunnels or two connections per product | Test failover and BGP/static routes |
| Express Connect | Independent circuits, diverse devices/locations as needed | Cut one physical circuit under control |
| CEN/TR routes | Clear association/propagation and policies | No route conflicts during failover |
| Application | Multi-zone/region backends, health checks | Verify TLS, login, and transactions after cutover |
| Data | Backups/replication per RPO | Verify read/write and data recovery |

Some newer IPsec VPNs default to **dual-tunnel**; even so, confirm gateways, regions, BGP/static routes, and on-prem hardware support the intended redundancy mode.

### 13.2. DNS TTL and Route Convergence Are Two Different Clocks

When endpoint A fails, recovery may involve:

- Health check detection and DNS record update time.
- Cached TTL remaining in resolvers/applications.
- VPN/BGP/CEN route change or convergence time.
- TCP/TLS reconnect and application session recovery time.
- Database readiness for reads/writes.

**A low TTL does not force BGP to converge faster**; a recovered route does not purge stale cached DNS records. Failover designs must measure end-to-end against target RTO/RPO.

Raising/lowering TTLs also affects DNS traffic volume, query QPS, and forward/inbound costs. Do not drop TTLs to ultra-low values without knowing QPS limits, client caching behavior, and upstream DNS capacity.

### 13.3. Avoid Overly Distant Regional Dependencies

If Tokyo applications query Singapore DNS over an inter-region connection for every name, DNS breaks whenever Singapore or the inter-region link degrades. Evaluate regional forwarding, local scopes, and caches/resolvers near workloads within feature capabilities. Do not make one centralized DNS endpoint a single point of failure when SLAs demand multi-region resilience.

## 14. Security and Compliance for Hybrid DNS

### 14.1. Identity and Permission Controls

Operations to segregate:

| Role | Granted Permissions | Avoid Granting |
|---|---|---|
| DNS administrator | Manage private zones, records, forwarding, endpoints in scope | Broad management over unrelated VPCs/accounts |
| Network administrator | VPN/VBR/CEN, route tables, firewalls | Editing app DNS records outside scope |
| Application owner | Propose names/IPs, confirm health and cutover timing | Editing entire shared zones |
| Security auditor | Read logs/status and inspect changes | Deleting audits or editing routes/DNS |
| FinOps | View Private DNS, CEN, VPN, Express Connect bills | Accessing application secrets |

Apply **RAM least privilege**, separate DNS/route administration, and enforce tickets/reviews for production edits. Services like CEN, VPC, and Private DNS may operate across accounts; in multi-account setups, clarify zone, connection, and billing owners.

### 14.2. Restricting DNS Flows

Allow **UDP and TCP 53** strictly between:

- Alibaba Cloud outbound endpoint source IPs and authorized on-prem DNS servers.
- Corporate DNS resolvers and private inbound service IPs.
- Clients within each network to organization-designated resolvers.

Never expose private inbound DNS endpoints to the public Internet; they are **private** endpoints scoped to enterprise links and policies. Never run an **open recursive resolver** accessible to arbitrary sources, which risks abuse and internal name leakage.

Beyond network firewalls, check recursion ACLs and DNS views on-prem. A DNS server might return internal records to data center subnets while returning **REFUSED** or a public view to the outbound endpoint's IP—explaining why queries from data center servers work while cloud forwarding fails.

### 14.3. Protecting Information in DNS and Cross-Region Data

Hostnames can leak system architecture, environments, or sensitive business details if named carelessly. Query logs record source IPs, queried hostnames, and timestamps; restrict log access, set retention policies, and handle data per compliance rules.

VPN/IPsec secures transport as configured; Express Connect provides dedicated links, yet **you must not assume all packets on it are encrypted end-to-end**. Use TLS/mTLS and application encryption where needed, particularly across organizations or jurisdictions.

If CEN inter-region or VPN paths cross national borders or data-residency boundaries, verify compliance obligations and connectivity prerequisites before designing. DNS returning another region's IP can silently route data outside approved boundaries under a familiar hostname.

## 15. Observability, Auditing, and Cost Control

### 15.1. Metrics to Collect

| Source | Signals to Watch | Meaning |
|---|---|---|
| Private DNS Traffic Analysis | QPS, query latency, cache hits, response statuses, source VPC/domain | Detects DNS failures and anomalous queries |
| Private DNS forwarding | Queries forwarded via outbound endpoint, forward errors | Detects unreachable on-prem upstreams |
| Inbound endpoint | Endpoint health, queries from on-prem, query sources | Detects cloud-resolver failures |
| CEN/TR/VPN/VBR | Routes, tunnel/link status, throughput, latency | Pinpoints transport-layer issues |
| Firewall/SG | Denied UDP/TCP 53 and app TCP logs | Identifies misconfigured source/dest rules |
| ECS/ACK | DNS lookup latency, TCP connect, TLS handshake, 5xx, timeouts | Measures real client impact |
| ActionTrail and ops logs | Who changed zones, forwarders, routes, and when | Investigates unexpected changes |
| Billing/Cost Analysis | DNS endpoints/queries, inter-region, network charges | Reconciles charges by owner |

Private DNS **Traffic Analysis** must be explicitly enabled/configured to retain full query logs as required. Never assume query logs are stored indefinitely by default without enablement and retention settings. Alerts matter only when paired with owners and runbooks.

### 15.2. Potentially Billable Items

Private DNS (PrivateZone) includes pay-as-you-go items such as **Authoritative Zones, Caches, Forward Zones, Inbound Endpoints, and Traffic Analysis** depending on active features. Some charges scale by **allocated endpoint IPs per hour**, **forwarded/received query volume**, and **analyzed log volume**—not merely DNS record count.

CEN, inter-region connections, VPN Gateway, Express Connect, VBR, cross-region traffic, and logging/monitoring each have distinct pricing models. Estimating costs requires **regions, traffic direction, committed bandwidth, query count, endpoint IP count, VPC count, failover frequency, and log retention**.

Qualitative formula:

\[
C_{\text{hybrid}} =
C_{\text{Private DNS zone}} +
C_{\text{forward/inbound endpoint}} +
C_{\text{DNS queries/logs}} +
C_{\text{VPN/Express/CEN}} +
C_{\text{traffic/observability}}
\]

This formula classifies cost categories and is **not a price table**. Avoid double-counting items bundled by a product, and verify Billing at deployment time. Even a lab test with a few queries can incur hourly endpoint IP charges while endpoints remain provisioned.

### 15.3. Resource Lifecycle

When retiring an application:

1. Verify domains and IPs are no longer used by other apps or partners.
2. Drain traffic gradually, shift clients, and wait out TTLs/connection pools.
3. Delete obsolete records/forward rules; never delete a shared private zone if other workloads still depend on it.
4. Release unused inbound/outbound endpoint IPs to stop recurring hourly fees.
5. Remove routes/CEN attachments or VPN/VBR links only after confirming no other links depend on them.
6. Reconcile Billing and archive audit/troubleshooting evidence per policy.

**Never delete an outbound endpoint before checking which forwarding rules still reference it.** In multi-account setups, obtain sign-off from zone, network, and application owners.

## 16. Governance Config Template for Automation

An infrastructure repo can describe DNS and routing intent using **internal declarative metadata**. The sample below is an **illustrative schema**, not direct Alibaba Cloud API JSON/YAML:

~~~yaml
apiVersion: platform.example/v1
kind: HybridNameAndRoutePlan
metadata:
  environment: staging
  owner: team-platform
  changeTicket: CHG-2026-091
spec:
  cloud:
    region: ap-southeast-1
    vpcCidr: 10.30.0.0/16
    workloadVswitch: 10.30.10.0/24
    dnsEndpointVswitch: 10.30.20.0/24
    dnsClient: 10.30.10.15
  onPremises:
    network: 172.20.0.0/16
    dnsServers:
      - 172.20.0.53
      - 172.20.0.54
  connectivity:
    type: cen-with-vpn-or-vbr
    vpcRoutes:
      - destination: 172.20.0.0/16
        nextHop: approved-transit-router-attachment
    returnRoutes:
      - destination: 10.30.0.0/16
        nextHop: approved-hybrid-link
  dns:
    cloudOwnedZone:
      name: cloud.example.com
      effectiveVpc: workload-vpc
      records:
        - name: api.cloud.example.com
          type: A
          value: 10.30.10.15
          ttl: 300
    forwardingToIdc:
      suffix: idc.example.com
      upstreamDns:
        - 172.20.0.53
        - 172.20.0.54
      outboundSourceIps:
        - 10.30.20.60
        - 10.30.20.61
    forwardingToCloud:
      suffix: cloud.example.com
      inboundServiceIps:
        - 10.30.20.53
        - 10.30.20.54
  security:
    allowedDnsProtocol:
      - udp/53
      - tcp/53
    allowedDnsSources: corporate-and-endpoint-ip-only
  checks:
    - dns-cloud-to-idc
    - dns-idc-to-cloud
    - route-and-return-path
    - app-tls-health
~~~

In real deployments, endpoint addresses must be allocated/read back from Alibaba Cloud or picked as valid IPs from the vSwitch; never copy illustrative IPs assuming they auto-exist. Validate metadata before translating to Terraform/API calls.

An automated verification pipeline can run:

~~~text
validate_unique_cidrs_and_authoritative_zone_owners()
verify_vpc_accounts_regions_and_endpoint_supported_regions()
verify_cen_vpn_vbr_attachments_and_both_direction_routes()
verify_dns_zone_scope_and_forwarder_suffixes()
reject_dns_forwarding_loops()
verify_udp_tcp_53_firewall_rules_for_real_endpoint_ips()
plan_and_review_infrastructure_changes()
apply_through_approved_role()
wait_until_endpoints_and_connections_are_ready()
query_dns_from_both_networks()
test_application_by_hostname_and_ip()
record_resource_ids_cost_owner_and_validation_evidence()
~~~

With CEN/TR, re-read route tables after `apply` because **route learning** and **propagation** follow specific rules; never declare success simply because attachments were created. Every production DNS/route change should carry a **rollback plan** preserving prior records/routes, cutover windows, and recovery steps.

## 17. Hands-On Exercise: Connecting a Data Center Service to a VPC

**Context:** application **shop-api** runs on an ECS at **10.30.10.15** and needs to reach on-prem ordering API **`orders.idc.example.com` → 172.20.10.20:443**. On-premises needs to call **`api.cloud.example.com` → 10.30.10.15:443**. Networks connect via VPN or Express Connect and an appropriate CEN.

This exercise can be completed on simulated diagrams or an authorized sandbox. If creating live resources, check quotas, regions, and fees first.

### Task A — Design Both Paths

1. Diagram DNS query/response steps from ECS to on-prem DNS and from on-prem client to PrivateZone.
2. Build route tables for VPC, Transit Router, and on-prem so **10.30.0.0/16** and **172.20.0.0/16** communicate bidirectionally.
3. Identify DNS outbound endpoint source IPs and DNS inbound endpoint target IPs; write two **UDP/TCP 53** firewall rules.
4. Specify which records are owned on-prem and which by PrivateZone, avoiding dual authoritative sources for the same name.

### Task B — Configure and Verify

1. Verify VPN/VBR/CEN/TR are healthy and prefixes forward/learn properly.
2. Create private zone **`cloud.example.com`**, record **`api`**, and bind effective scope to the right VPC.
3. Configure the outbound endpoint and forwarding rule for **`idc.example.com`**.
4. Configure the inbound endpoint and on-prem DNS conditional forwarder for **`cloud.example.com`**.
5. Run the `dig`/`curl` checks from Section 11 from the **actual source networks**; record DNS answers, TCP/TLS statuses, and query times.

### Task C — Controlled Fault Injection and Repair

In a sandbox or simulation, test **one** fault at a time:

- Detach the private zone's effective scope from the test VPC.
- Remove the **172.20.0.0/16** route from the test VPC.
- Block UDP/TCP 53 strictly from the test outbound endpoint to on-prem DNS.
- Replace one inbound endpoint IP in the conditional forwarder with a non-existent IP.
- Configure two suffix forwarders pointing at each other on paper to analyze a loop (never do this in production).

For each scenario, document **DNS symptom, TCP symptom, where to inspect, remediation, and verification test**. Then restore the original config and re-verify both directions.

### Task D — Inter-Region Expansion

Add a VPC in Tokyo with CIDR **10.40.0.0/16** and an ECS. Describe:

1. CEN inter-region connection and routes for Tokyo to reach data center DNS/APIs.
2. PrivateZone/forwarding rule scope for the Tokyo VPC.
3. Failures that happen if you add CEN yet forget DNS effective scope.
4. Latency, cost, and risk impacts when DNS queries transit through Singapore.

**Completion criteria:** learners can clearly separate DNS from routing, specify complete forward/return paths, test bidirectionally by hostname and IP, spot zone shadowing and forwarding loops, and describe security controls and cost measurement.

## 18. Self-Assessment Questions

1. Why can `dig` return the right private IP while `curl` still times out?
2. What is the difference between authoritative DNS, recursive DNS, and conditional forwarding?
3. Why is an outbound endpoint needed for Private DNS to send queries to on-prem DNS?
4. When a data center wants to query PrivateZone, why is a custom inbound endpoint better than hardcoding system-assigned DNS `100.100.2.136/138`?
5. How does the effective scope of a private zone/forwarding rule affect an ECS in VPC-B?
6. On-prem DNS can reach the inbound IP yet returns a public record. Which two DNS causes should you check?
7. What problem arises if a cloud rule forwards `cloud.example.com` to the IDC and an IDC rule forwards that suffix back to the cloud?
8. In CEN/TR, how does association differ from propagation?
9. Why does route `172.20.0.0/16` take precedence over `0.0.0.0/0`?
10. Why is a return route from the data center back to the VPC required even when ECS initiates the API call?
11. If two VPCs and on-prem have overlapping CIDRs, is editing a private zone record enough to connect them?
12. Does a 60-second TTL guarantee service failover completes within 60 seconds?
13. When DNS queries time out, how do you distinguish a blocked outbound endpoint from a dead on-prem API service?
14. Which charges can accrue when enabling PrivateZone forwarding and inbound endpoints?
15. Why must DNS Security Groups inspect the **endpoint source IPs** rather than only ECS IPs?
16. When deploying the application to Tokyo, which DNS and routing elements must be checked?

**Short answer guide:** (1) DNS does not build routes or open firewalls; (2) authoritative owns records, recursive queries/caches answers, forwarding routes queries by suffix; (3) endpoints provide query source IPs to reach on-prem upstreams; (4) custom IPs are routable and explicitly controllable over hybrid links; (5) only VPCs in scope receive rules/records per settings; (6) queries bypassed forwarder or mismatched zone/scope; (7) loop and SERVFAIL/timeout; (8) association selects lookup table for traffic, propagation learns/advertises routes; (9) longest-prefix match; (10) replies must return to the source network; (11) consistent IP plan/NAT and routing are required; (12) cache, health detection, route convergence, and app state also matter; (13) query DNS directly, check endpoint logs/status, and test direct IP access to the API; (14) zones, hourly endpoint IPs, queries, traffic analysis, and network links; (15) the endpoint sends the DNS requests; (16) zone scope, forwarding, inbound/outbound reachability, inter-region routes, firewalls, latency, and data rules.

## 19. Official Alibaba Cloud References

The pages below serve as references to verify current features, APIs, quotas, regions, pricing, and configuration steps:

- [Private DNS — Enable cross-environment DNS resolution for hybrid clouds](https://www.alibabacloud.com/help/en/dns/pvtz-implementation-of-on-cloud-off-cloud-domain-name-resolution-exchange-based-on-intranet-dns-resolution): guide for bidirectional DNS between cloud and data center.
- [Private DNS — Forwarding Management](https://www.alibabacloud.com/help/en/dns/pvtz-forwarding-management): outbound endpoints, forwarding rules, and effective scope.
- [Private DNS — Inbound endpoints](https://www.alibabacloud.com/help/en/dns/pvtz-inbound-endpoint): inbound service IPs, scoped VPCs, UDP/TCP 53 firewalls, and endpoint status.
- [Private DNS — Set domain name scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings): binding zones/records/forwarding to VPCs.
- [Private DNS — Recursive resolution proxy for subdomains](https://www.alibabacloud.com/help/en/dns/pvtz-subdomain-name-recursive-resolution-proxy): resolution order, absent records, and public recursion.
- [Private DNS — Associate VPCs across accounts](https://www.alibabacloud.com/help/en/dns/pvtz-cross-account-vpc-association): extending zone scope across accounts and constraints.
- [Private DNS — Billing](https://www.alibabacloud.com/help/en/dns/pvtz-product-billing): fees for authoritative zones, forwarding, inbound IPs, queries, and traffic analysis.
- [Private DNS — Manage traffic analysis](https://www.alibabacloud.com/help/en/dns/yw-turn-on-off-flow-analysis): monitoring DNS queries.
- [CEN — What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen): CEN model, per-region TRs, and inter-region connections.
- [CEN — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work): route tables, longest-prefix match, and route conflicts.
- [CEN — Route learning](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning): propagation, route table association, and conflict cases.
- [VPC — Route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/): system routes, custom routes, and CEN links.
- [CEN — Create a VPN connection](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router): VPN attachments with Enterprise Transit Router and redundancy.
- [Private DNS — Cross-account/private zone resolution FAQ](https://www.alibabacloud.com/help/en/dns/pvtz-faq/): service scope, default DNS, and limitations.

A sound hybrid DNS design requires **the right domain names, right records, and right resolver scopes**, paired with **bidirectional IP paths and security policies**. When both layers are managed and tested together, Alibaba Cloud applications can access on-premises or inter-region services via stable domain names with observability, redundancy, and predictable costs.
