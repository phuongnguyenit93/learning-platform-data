# Asset Inventory: Inventorying Assets for Attack Surface Management

An **asset inventory** is a structured catalog that records the technology assets an organization owns, manages, uses, or depends on. In attack surface management, this catalog helps identify which components exist in the system, where they are located, who is responsible for them, how they can be reached, and which critical data or services they are associated with.

A useful asset inventory is not merely a list of servers or IP addresses. It must cover applications, APIs, domains, cloud resources, devices, identities, service accounts, networks, data stores, repositories, pipelines, artifacts, and third-party services. Assets must also be linked to one another to understand which components an entry point can lead to and through which relationships an incident could propagate.

The goal of inventorying is not to collect as many records as possible. The goal is to create a picture that is accurate, up-to-date, and has clear ownership to support security decisions: identifying exposure points, assessing criticality, prioritizing hardening, scoping testing, and tracking changes. An asset without an owner or with an unclear status is difficult to address in time, even when a tool has discovered it.

## Asset Inventory and Related Catalogs

Management systems typically have multiple different catalogs. They complement each other while serving distinct purposes.

| Catalog | Primary Question | Example Information |
|---|---|---|
| Asset inventory | What assets does the organization have and who is responsible for them? | Name, type, environment, owner, location, status |
| Attack surface inventory | Which assets can be reached and through which entry points? | Domains, endpoints, public IPs, ports, admin interfaces, third-party connections |
| Vulnerability inventory | What known weaknesses do the assets have? | CVEs, misconfigurations, vulnerable versions, severity |
| Configuration inventory | How are the assets currently configured? | Versions, IAM policies, network rules, encryption status |
| Data inventory | What data is processed, stored, or transmitted? | Data type, storage location, purpose, retention period, classification |
| Service catalog / CMDB | How do services and infrastructure components relate to one another? | Business services, supporting hosts, dependencies, operations teams |

For example, a virtual machine may appear in the asset inventory with an identifier, owner, and environment; in the attack surface inventory with a public IP address and published ports; in the vulnerability inventory with operating system vulnerabilities; and in the configuration inventory with patch status, encryption, and access policies. Sharing common identifiers or linking keys allows these catalogs to reference the same asset without losing their own context.

## Scope of Assets to Inventory

The scope depends on the organization's architecture and objectives. For a modern system, at least the following groups should be considered:

| Asset Group | Typical Components | Examples of Items to Identify |
|---|---|---|
| Applications and services | Web apps, mobile backends, business services, SaaS applications, internal applications | URL, environment, owner, function, data processed |
| APIs and interfaces | REST, GraphQL, gRPC, webhooks, API gateways, admin interfaces | Endpoint, method, authentication mechanism, user group, exposure level |
| Domains and DNS | Registered domains, subdomains, zones, records, nameservers, certificates | Destination, registrar/DNS provider, expiration, dependent services |
| Infrastructure and cloud | Accounts/subscriptions/projects, VMs, containers, Kubernetes, serverless, storage, databases, load balancers | Region, network, public resources, IAM policies, operational state |
| Devices and workstations | Laptops, desktops, mobile devices, physical servers, network appliances | User, operating system, management status, connectivity, and local permissions |
| Identities and permissions | User accounts, privileged accounts, service accounts, workload identities, OAuth applications, keys, and tokens | Owner, permissions, scope, expiration, MFA, relationships to other assets |
| Networks and connectivity | VPC/VNets, subnets, firewalls, VPNs, ingress/egress, DNS resolvers, bastions | Routing scope, source and destination, protocol, segmentation, partner connections |
| Data and storage | Databases, object storage, file shares, backups, data lakes, message queues | Data owner, classification, storage location, encryption, access permissions |
| Software supply chain | Repositories, CI runners, pipelines, package registries, container images, artifacts, dependencies | Write permissions, provenance, build process, signatures, deployment permissions |
| Third parties and integrations | Cloud/SaaS providers, API partners, payment gateways, support platforms | Data exchanged, integration permissions, contracts, contacts, and responsibilities |

Not every group needs to be managed at the same level of detail. A critical service requires clearer dependencies and access permissions than a temporary test resource. However, temporary or low-criticality assets still need a status, expiration, and revocation mechanism to prevent them from existing out of control.

## Designing an Asset Record

Before collecting data, the record structure must be standardized. If each team records data in its own way, the catalog will be difficult to reconcile, difficult to deduplicate, and difficult to automate.

### Core Information Fields

| Field | Content to Record | Rationale |
|---|---|---|
| Asset ID | Stable identifier in the catalog or native provider ID | Link records across multiple sources and multiple updates |
| Name and type | Human-readable name, asset type, and subtype | Help operators recognize the asset |
| Owner | Business team, technical team, and point of contact | Identify who verifies and remediates |
| Environment | Development, test, staging, production, or other environment | Distinguish trust level and impact |
| Location | Cloud account, project, region, network, office, or provider | Identify where the asset resides |
| Lifecycle status | Proposed, active, suspended, decommissioned, or pending deletion | Avoid confusing old assets with active serving assets |
| Exposure / reachability | Public, internal, partner, management, or isolated | Assess how easily the asset can be reached |
| Data and criticality | Data type, sensitivity, and business impact | Determine consequences if the asset is compromised |
| Identities and permissions | Accounts, roles, groups, and authentication mechanisms that can access | Understand who or which component has permissions |
| Dependencies | Calling services, dependent services, data sources, and data sinks | Build flow diagrams and attack paths |
| Data source | Discovery system or confirming person | Assess reliability and traceability |
| Timestamps | First seen, last seen, last verified, and last updated | Assess freshness of the record |
| Confidence | Verified, partial evidence, or unverified | Avoid treating inferred data as fact |
| Tags and classification | Application tag, system group, risk level, or testing scope | Filter and aggregate by objective |

Not every field applies to every asset type. For example, certificates have expiration dates, whereas user accounts have MFA status and last sign-in timestamps. Common fields should be used for searching and linking, and then extended per asset type.

### Distinguishing Identifiers from Display Names

Display names can change or collide. Stable identifiers issued by source systems—such as cloud resource IDs, device IDs, repository IDs, or internal identifiers—should be prioritized. For assets without a shared ID, create linking keys according to an agreed rule and preserve the evidence used for matching.

Assets should not be merged based solely on similar names. Two servers can share the same hostname across two environments; an IP can be reused; an endpoint can change its backend. Asset type, account, environment, provider, timestamp, and technical relationships must be combined to avoid incorrect merges.

## Data Sources for Building the Inventory

A good inventory is usually aggregated from multiple sources. Each source has its own perspective and limitations, so provenance and update timestamps must be recorded.

| Source | Typical Data Provided | Limitations to Note |
|---|---|---|
| CMDB and service catalog | Declared services, owners, and dependencies | May lag behind actual configuration or miss new assets |
| Cloud control plane | Resources, accounts, regions, configurations, and tags | Only sees accounts/permissions that are connected |
| IaC repositories | Planned resources, configurations, and change history | May differ from running state if out-of-band changes occurred |
| DNS and Certificate Transparency | Domains, subdomains, and certificate trails | Does not prove ownership or that the service is still active |
| EDR/MDM | Devices, management status, users, and operating systems | May miss unregistered devices or devices disconnected for a long time |
| IAM/IdP | Users, groups, service principals, roles, and applications | Does not necessarily show which assets are actively using those permissions |
| API gateways and service meshes | APIs, routes, service-to-service calls, and traffic | May miss APIs bypassing the gateway or out-of-scope traffic |
| CI/CD and artifact registries | Repositories, runners, workflows, images, packages, and deployments | Needs to be linked to actual environments and owners |
| Scanners and monitoring tools | Observed assets, ports, services, versions, or exposure signals | Results depend on scope, timing, and observability |
| Procurement and vendor records | Contracts, service accounts, contacts, and responsibilities | Often lacks detailed technical configuration descriptions |
| Product and operations teams | Purpose, criticality, history, and business dependencies | Needs verification with operational data or evidence where appropriate |

Prioritize authoritative sources for each type of data. For example, the cloud control plane is an appropriate source to confirm the state of a VM in a connected cloud account; the product team is an appropriate source to confirm business purpose; the IdP is an appropriate source to confirm identity groups and roles. A single source should not be used to answer every question.

## Process for Building and Maintaining an Asset Inventory

### 1. Define Inventory Scope

Specify the organization, products, environments, cloud accounts, networks, domains, devices, vendors, and time period in scope. Define what is out of scope along with the rationale. If external attack surface assessment is needed, clearly identify the domains, IPs, legal entities, and assets authorized for observation or testing.

The clearer the scope, the more defensible the results. An inventory covering only production cloud accounts cannot be treated as a complete catalog of the entire development pipeline if repositories, CI/CD, and deployment identities are out of scope.

### 2. Collect Data from Appropriate Sources

Connect to or export data from the selected sources. Record collection timestamps, permission scope, filters, and connection status. When using active discovery tools, execute them only within approved scope, with appropriate rate limits and operational conditions. Passive data or management APIs are generally a less intrusive starting point.

### 3. Normalize and Consolidate Records

Normalize asset types, environments, names, address formats, accounts, and tags. Use stable IDs to link records across multiple sources. Retain original values, sources, and timestamps so conflicts can be investigated.

When two sources disagree, do not overwrite silently. Determine which source is authoritative for that field, record a pending-verification status, and assign it to an owner to resolve. For example, a cloud resource might be tagged `staging` in the CMDB while residing in a production account; this is an inconsistency requiring verification, not a value to pick automatically.

### 4. Assign Ownership and Business Context

Every asset must have an accountable point of contact. If an owner has not yet been found, assign an "unidentified" status, record the discovering team, and set a resolution deadline. Add criticality, data type, environment, reachability, and associated business services.

### 5. Link Relationships Between Assets

Record relationships such as which cluster an application runs on, which service an API calls, which database a service account accesses, which load balancer a domain points to, which environment a pipeline deploys artifacts into, and which vendor processes data. Relationships can be directional and typed: "runs on", "calls", "authenticates via", "stores data in", "deploys to", or "managed by".

### 6. Verify and Assess Freshness

Cross-check a sample or all critical records against source systems and owners. Verify whether the asset is still active, actually in scope, and whether information is sufficiently fresh. Record verification timestamps and evidence. A record seen only in the past does not mean the asset still exists.

### 7. Detect New, Changed, and Orphaned Assets

Compare collection runs to find new assets, configuration changes, disappeared assets, and records no longer confirmed by any source. "No longer seen" can result from connection errors or revoked access permissions, so decommissioned assets must be distinguished from data sources losing observability.

### 8. Operationalize the Inventory

Use the inventory in change management, access reviews, vulnerability management, incident response, vendor assessments, and test planning. Every architectural change or new deployment should update the related assets and relationships. Periodically report records without owners, unverified records, or overdue reviews.

## Relationship Modeling and Asset Graphs

A tabular catalog is useful for searching, but relationships between assets are often more important when analyzing attack paths. An inventory can be represented as a graph: nodes are assets or identities, and edges are access, operational, or dependency relationships.

```mermaid
flowchart TD
    USER[User] --> IDP[Identity provider]
    IDP --> APP[Web application]
    APP --> API[API gateway]
    API --> SVC[Order service]
    SVC --> DB[(Database)]
    SA[Service account] --> SVC
    DOM[api.example.com] --> API
    PIPE[CI/CD pipeline] --> ART[Container image]
    ART --> CLUSTER[Kubernetes cluster]
    CLUSTER --> SVC
    VENDOR[Payment provider] <--> SVC
```

In the diagram, an application is not only connected to the host running it. It also depends on identities, an API gateway, a database, a deployment pipeline, artifacts, and a vendor. When one asset changes, affected nodes and relationships must be assessed.

A relationship should have attributes such as source, target, relationship type, permissions or protocol, evidence source, observation timestamp, and verification status. For example, the edge "service account accesses database" must specify read/write permissions, database scope, and authentication method; simply recording "has connection" is insufficient to evaluate risk.

## Example: Inventory for an E-Commerce Service

Suppose an e-commerce service has a website, mobile API, cloud Kubernetes, order database, login system, CI/CD pipeline, and payment provider.

| Asset ID | Asset | Type | Environment / Reachability | Owner | Key Relationships |
|---|---|---|---|---|---|
| APP-01 | Retail website | Application | Production / public | Web Team | Calls API-01, authenticates via ID-01 |
| API-01 | Order API | API | Production / public via gateway | API Team | Calls DB-01, uses SA-01 |
| DB-01 | Order database | Database | Production / internal | Data Platform Team | Receives access from API-01 |
| ID-01 | Identity service | IdP | Shared service | Identity Team | Authenticates users and issues tokens |
| SA-01 | Order processing service account | Workload identity | Production / machine permissions | API Team | Accesses DB-01 per granted permissions |
| CL-01 | Kubernetes cluster | Cloud infrastructure | Production / restricted control plane | Platform Team | Runs API-01 and related workloads |
| CI-01 | Release pipeline | Supply chain | Controlled deployment permissions | DevOps Team | Builds artifacts and deploys CL-01 |
| VND-01 | Payment gateway | Third party | Integrated via API | Payments Team | Exchanges transaction status with API-01 |

From this inventory, the team can ask: is API-01 properly exposed only through the gateway; does SA-01 have permissions exceeding its need; can CI-01 deploy directly to production; is DB-01 accessed by unrelated workloads; and what data does VND-01 receive? These questions connect inventorying with attack surface assessment and control prioritization.

## Prioritizing Assets in the Inventory

Assets should not be prioritized solely by counts or an isolated technical value. An asset should be evaluated across multiple factors:

- **Business criticality:** does the service support essential operations or critical transactions?
- **Data sensitivity:** does the asset process personal data, financial data, trade secrets, or authentication credentials?
- **Reachability:** is it exposed publicly on the Internet, accessible to partners, or internal only?
- **Permissions and impact:** does the asset have administrative permissions, deployment permissions, cross-system access, or the ability to alter critical data?
- **Dependency level:** how many critical services depend on this asset?
- **Control posture:** are MFA, network segmentation, patching, monitoring, and backups applied?
- **Inventory data confidence:** have ownership, configuration, and status been verified recently?

A test server with a public IP containing real data may require higher priority than a well-isolated production server. A service account without a public IP but with broad administrative permissions can also be a high-risk asset. Assessment must consider context and impact paths rather than relying solely on environment labels.

Operational priority levels can be used as follows:

| Level | Suggested Criteria | Action |
|---|---|---|
| Urgent | Critical asset currently exposed or showing signs of unauthorized control; permissions capable of major impact | Verify immediately, restrict access, or isolate per response procedure |
| High | Publicly exposed, processes sensitive data, broad permissions, or critical dependencies; incomplete controls | Assign owner and short-deadline remediation plan |
| Medium | Asset with limited scope, basic controls present but with gaps | Add to improvement plan and periodic review |
| Low | Low-criticality asset, restricted reachability, and appropriate controls | Maintain monitoring and lifecycle updates |

This is a reference grouping. Organizations need to define criteria, timelines, and response processes aligned with their risk appetite and internal requirements.

## Data Quality and Inventory Governance

A large but outdated inventory can be misleading. Quality must be managed as part of the security process.

### Record Statuses

Clear statuses with consistent definitions should be used:

- **Verified:** confirmed by an authoritative source or owner within the defined timeframe.
- **Observed:** discovered by a tool, but ownership or purpose has not yet been verified.
- **Pending verification:** conflicting or missing information; assigned to a handler with a completion deadline.
- **Inactive / Decommissioned:** confirmed decommissioned with dependencies handled.
- **Not observed:** data source no longer returns the record; insufficient evidence to conclude the asset was deleted.

Distinguishing "inactive / decommissioned" from "not observed" prevents accidentally deleting assets when a connector or scanner fails.

### Freshness and Update Frequency

Update frequency should match the rate of change and criticality. Cloud resources, public endpoints, privileged identities, and DNS changes may require frequent or event-driven updates. Slower-changing assets can be confirmed on a longer cycle. Each asset type should have a maximum age for its last verification; records past that threshold are flagged for review.

### Change Control and Data Modification Permissions

Record who added, modified, merged, or retired a record; which data source triggered the change; timestamp; rationale; and approval evidence if required. Restrict edit permissions on critical fields such as owner, status, criticality, and reachability scope. Where possible, automatically synchronize technical fields from authoritative sources and reserve human confirmation for business context.

### Quality Metrics

Useful metrics include:

- Percentage of assets with a verified owner.
- Percentage of assets with clear environment, reachability, and criticality.
- Percentage of records verified within the required timeframe.
- Count of duplicate, conflicting, or unknown-status records.
- Count of observed assets not yet in the managed catalog.
- Count of decommissioned assets that still retain permissions, DNS records, or dependent resources.
- Time from discovering a new asset to assigning an owner.
- Percentage of significant changes updated in the inventory within target SLAs.

Metrics should not be gamed by removing hard-to-verify records. Records with unknown owners are precisely the signal that needs handling; both the count and age of these cases should be measured.

## Common Mistakes

- **Inventorying only hosts and IPs.** This misses APIs, identities, SaaS applications, data, repositories, pipelines, and vendor permissions.
- **Using the CMDB as the sole source.** A CMDB may hold good business information but does not always reflect running resources or actual exposure points.
- **Treating all automated discoveries as verified assets.** Scanners may see third-party assets, stale records, or reassigned addresses; ownership and status must be verified.
- **Storing only asset names without relationships.** Not knowing which identities, databases, or pipelines an application depends on makes attack path analysis difficult.
- **Failing to assign owners.** Having no point of contact means no one is accountable for confirming, hardening, or decommissioning the asset.
- **Deleting assets as soon as they disappear from a data source.** Lost connectivity or missing permissions can make data disappear temporarily; verify before changing status.
- **Failing to distinguish environment from reachability.** A `development` label does not make a public endpoint or real data low risk.
- **Building the catalog once.** Systems change through deployments, staffing changes, vendors, and configurations; the inventory must be maintained continuously.

## Self-Check

1. How does an asset inventory differ from an attack surface inventory and a vulnerability inventory?
2. Why are stable identifiers needed instead of relying only on display names or hostnames?
3. Which sources are appropriate for verifying cloud resources, identities, business purpose, and exposure points?
4. Why cannot a "not observed" status be automatically converted into "decommissioned"?
5. Which relationships among applications, service accounts, databases, and pipelines should be stored to support attack path analysis?
6. Which factors should be used to prioritize which assets to harden first?

## Conclusion

An asset inventory is the data foundation for understanding what assets an organization owns, operates, and depends on. A valuable catalog must span multiple layers, use stable identifiers, record owners and context, link relationships between assets, preserve evidence sources, and update throughout the lifecycle. When maintained with good data quality, the inventory helps identify the exposure surface, prioritize controls, scope testing, and respond more accurately when systems change or incidents occur.
