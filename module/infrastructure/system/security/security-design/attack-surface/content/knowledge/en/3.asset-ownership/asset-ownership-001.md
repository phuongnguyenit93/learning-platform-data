# Asset Inventory

An asset inventory is a structured catalog of the components that an organization owns, operates, uses, or is responsible for protecting. In attack surface management, the inventory tells you what exists in the environment, where assets are located, who is accountable for them, how they are exposed, what data they process, and what components they depend on. It is the foundation for defining security scope, finding entry points, analyzing attack paths, and assigning findings to the right people.

A list containing only server names and IP addresses is not a complete inventory. Modern environments also include APIs, domain names, accounts and roles, workload identities, cloud services, containers, data stores, repositories, packages, pipelines, SaaS, and vendor connections. Many assets are short-lived or created automatically; some assets are not directly managed by the infrastructure team yet can still open paths to the organization's data or systems.

An inventory is valuable when the data is accurate enough to answer operational questions: which assets are active, who is responsible, how critical an asset is, which users or systems can access it, what it connects to, and what needs to be done when a risk is discovered. The goal is not to collect as many fields as possible, but to maintain a verifiable picture that can be used to make decisions.

## 1. Asset inventory for attack surface management

An asset inventory serves four primary security purposes:

1. **Defining scope:** knowing which systems, environments, accounts, tenants, domains, applications, and vendors fall within the scope to protect or test.
2. **Understanding reachability:** knowing whether an asset can be accessed from the Internet, internal networks, VPNs, workloads, identities, or automated processes.
3. **Assessing impact:** understanding what data an asset processes, which business processes it supports, and what permissions it holds over other components.
4. **Assigning accountability:** identifying the business owner, operations team, and point of contact when an asset needs hardening, investigation, or decommissioning.

An inventory is an input to risk management, not a conclusion that an asset is safe. A server with complete metadata can still be misconfigured; an API missing from the catalog may still be publicly exposed. The inventory must be combined with configuration checks, monitoring, access reviews, and scoped testing.

### Distinguishing assets, components, and records

- **Asset:** an object that has value or can introduce risk to the organization, such as an application, database, cloud account, domain, or repository.
- **Component:** a part that constitutes or executes an asset, such as a container, pod, API route, library, or worker.
- **Inventory record:** information describing an asset at a point in time, along with data sources and observation evidence.

An application may consist of multiple services, APIs, workloads, and data stores. Depending on management goals, the inventory can store the application as a high-level asset and link it to technical components. Avoid creating multiple duplicate records for the same object simply because different tools call it by different names.

## 2. Defining inventory scope

Before collecting data, define the organizational and technical boundaries of the inventory. If the scope is vague, the team may miss assets created by other business units or mistakenly include third-party systems in the catalog.

The scope typically needs to clarify:

- **Organization:** company, business unit, product team, operations team, subsidiary, or authorized unit.
- **Environment:** production, staging, development, sandbox, disaster recovery, and temporary testing environments.
- **Platform:** cloud account, subscription, project, region, cluster, data center, network, and SaaS platforms.
- **Domains and applications:** domains, subdomains, websites, mobile backends, APIs, webhooks, and administrative endpoints.
- **Identities:** users, groups, privileged accounts, service accounts, workload identities, SSO applications, and related credentials.
- **Data:** databases, object storage, backups, queues, analytics stores, log data, and data-sharing locations.
- **Development and supply chain:** repositories, package registries, dependencies, build runners, artifacts, pipelines, and release systems.
- **Third parties:** vendors, SaaS, support services, partner connections, and outsourced components.

Explicitly state what is in scope, what is tracked as an external dependency, and what is excluded. For third-party assets, you still need to record the relationship, shared data, access permissions, and points of contact, even though the organization does not directly administer their infrastructure.

## 3. Asset categories to include in the inventory

| Category | Examples | Security information needed |
|---|---|---|
| Applications and services | Web app, mobile backend, microservice, worker | Owner, environment, function, interfaces, data, and dependencies |
| APIs and endpoints | API gateway, REST/GraphQL, webhook, admin route | Host, route, method, authentication, authorization, callers, and public status |
| Cloud and infrastructure | Account, VM, container, Kubernetes, serverless, load balancer | Location, network configuration, exposure, IAM, image, and operational status |
| Networks and domains | IP, subnet, DNS zone, domain, VPN, firewall, certificate | Network zone, allowed flows, owner, expiration, and connection points |
| Identities and permissions | User, group, role, service principal, workload identity | Principal, effective permissions, scope, credentials, MFA, and trust relationships |
| Data and storage | Database, bucket, file share, backup, queue, data lake | Data owner, classification, location, access permissions, encryption, and retention |
| Source code and supply chain | Repository, dependency, package, image, artifact | Maintainer, provenance, review process, version, and release permissions |
| Operational tools | CI/CD, monitoring, ticketing, remote support, secrets manager | Users, integration permissions, issued secrets, and ability to impact production |
| SaaS and vendors | CRM, support portal, analytics, payment gateway | Shared data, linked identities, vendor permissions, contracts, and points of contact |
| Devices and endpoints | Admin laptop, physical server, network device | Managing person or team, protection status, location, and access permissions |

Not every organization needs to manage all categories in the same system. What matters is being able to locate the authoritative inventory source for each category and link them well enough to understand relationships that affect security.

### Static assets and rapidly changing assets

Physical servers, domains, and some core systems have long lifecycles. Conversely, containers, pods, functions, build runners, preview environments, and autoscaling resources may appear and disappear within minutes. If you only inventory manually once a quarter, the team will miss short-lived assets.

For rapidly changing assets, collect creation, update, and deletion events from the control plane, orchestrator, or pipeline. You can store workload-level records and link them to a higher-level service or deployment to avoid manually managing every instance. Even after an asset is deleted, you may still need to retain minimal history to investigate changes or trace incidents in accordance with retention policies.

## 4. Designing useful inventory records

Each asset should have a stable identifier and enough fields to answer governance questions. A practical model can be divided into the following groups:

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Asset ID, canonical name, asset type, platform ID | Distinguish assets and reconcile across sources |
| Hierarchy | Parent application, service, product, business unit | Understand which system the asset belongs to |
| Accountability | Business owner, technical owner, operations team, support contact | Assign decisions and remediation |
| Location | Account/project, tenant, region, environment, network | Determine scope and deployment context |
| Status | Proposed, active, suspended, deprecated/retired, deleted | Track lifecycle |
| Exposure | Public, private, restricted, internal, or unknown; entry points | Understand reachability |
| Identity and permissions | Authentication mechanism, roles, effective permissions, trust relationships | Assess privilege abuse potential |
| Data | Data classification, data owner, storage and transit locations | Assess impact if accessed without authorization |
| Dependencies | Callers, callees, databases, storage, vendors, pipelines | Build relationship maps and attack paths |
| Data source | Discovery system, source record ID, observation timestamp | Assess reliability and freshness |
| Governance | Review date, exceptions, expiration, remediation status | Track accountability and changes |

Not every field applies to every asset type. For example, `route` fits an API but is unnecessary for a user account; `data_classification` matters for a database or bucket but can be inherited from the parent application if the asset does not process data directly. Use a common model with core fields and asset-type extensions.

Example record for a production API:

```yaml
asset_id: api-orders-prod
name: Orders API
asset_type: api_service
parent_service: commerce-platform
environment: production
location:
  cloud_account: commerce-prod
  region: ap-southeast-1
ownership:
  business_owner: commerce-product
  technical_owner: commerce-platform
  operations_team: platform-oncall
lifecycle_status: active
exposure:
  scope: internet
  entry_points:
    - https://api.example.com/v1/orders
identity:
  authentication: oauth2
  authorization: per-customer-resource
data:
  classification: confidential
dependencies:
  - orders-database-prod
  - orders-worker-prod
discovery:
  source: api-gateway-inventory
  observed_at: 2026-11-28T09:00:00Z
review:
  next_review: 2027-02-28
```

This is an illustrative example. In an actual system, standardize field names, time zones, status values, source identifiers, and how owners are referenced. Do not store passwords, private keys, access tokens, or secrets in the inventory; store only references to the secrets management system when needed.

## 5. Identifying owners and accountability

An asset without a clear owner is often difficult to review, patch, or decommission properly. However, the term "owner" can carry several meanings. Business accountability should be distinguished from technical and operational responsibility.

- **Business owner:** accountable for the purpose, value, criticality, and business decisions related to the asset.
- **Technical owner:** understands the architecture and is technically responsible for configuration, integration, changes, and remediation.
- **Operations owner:** monitors operations, alerts, backups, recovery, and incident support.
- **Data owner or data steward:** determines data usage purpose, classification, access permissions, and retention requirements.
- **Security contact:** point of coordination when security findings arise or risk assessments are needed.

One person can hold multiple roles in a small team, but the roles must be clearly recorded. For shared assets, you can assign a service-level owner and responsible teams for individual components. Avoid using a generic mailbox or group name without a specific intake and assignment process.

### Tying accountability to the lifecycle

Owners should be identified as soon as an asset creation request is approved. When a team hands off a service, changes its purpose, or replaces it, the inventory must update the new owner. Before decommissioning an asset, the owner confirms that dependencies have been handled, data has been retained or deleted as required, and permissions and credentials have been revoked.

For assets whose owner cannot be identified, record the status `owner_unknown`, the discovery source, and the verification due date. The platform or asset management team may serve as a temporary coordinator, but there must be a deadline and a formal handover process. Do not assign an owner based solely on the machine name or the resource creator without verifying that person is still accountable.

## 6. Collecting data from multiple sources

Do not rely on a single tool. Each source sees a different slice of the environment and has different accuracy levels. Choose sources based on asset type, purpose, and reliability.

| Source | What it can discover | Points to note |
|---|---|---|
| Cloud control plane and inventory APIs | VM, network, storage, database, IAM, serverless, load balancer | May miss SaaS or assets outside connected accounts |
| Kubernetes and container registries | Cluster, namespace, workload, image, service, and ingress | Short-lived assets; need linking to deployments and service-level owners |
| DNS, registrar, and certificate inventories | Domain, subdomain, record, certificate, hostname | Stale records do not prove a service is still active; status must be verified |
| API gateway, ingress, WAF, and load balancer | API, route, listener, hostname, and exposure | May miss endpoints that bypass the standard gateway |
| IAM, SSO, and directory | User, group, application, role, service principal | Must distinguish active identities from effective permissions |
| CMDB and configuration management systems | Services, servers, owners, relationships, and status | May lag behind actual state if updated manually |
| EDR, MDM, and vulnerability management | Devices, hosts, agents, software, and findings | Only sees assets with agents or within managed scan scope |
| Repositories, CI/CD, and SBOM | Source repo, pipeline, dependency, package, artifact | Must link source code and artifacts to running services |
| SaaS admin consoles and procurement | External applications, accounts, contracts, integrations | Some SaaS apps are subscribed directly by business units outside IT processes |
| Logs, tickets, and support systems | Assets appearing in operations, changes, and incidents | Data may lack standardization or contain duplicate records |

### Evaluating source trust

Determine which source is authoritative for each field. For example, the cloud control plane may be the best source for current resource state; the IAM provider is the best source for role bindings; the CMDB may be the organization's authoritative source for business owners; the data classification system may be the standard source for data classification.

Being authoritative for a specific field does not mean every piece of data in that source is flawless. Record sync timestamps, access errors, unconnected accounts, and collection limitations. If two sources conflict, do not silently pick a convenient value; flag the conflict and verify according to agreed precedence rules.

## 7. Normalizing and reconciling records

When collecting from multiple systems, the same asset may appear under different names. For example, the cloud refers to a resource by ID, the CMDB uses a service name, a scanner uses a hostname, and the operations team uses an abbreviation. Without reconciliation, reports will double-count assets and make it hard to identify the owner.

Normalization steps typically include:

1. Standardize asset types, environments, regions, statuses, and organization names according to a common dictionary.
2. Prefer stable platform IDs or organization-assigned identifiers; do not use IP addresses as unique IDs because IPs can change or be reused.
3. Store alternate identifiers such as cloud resource ID, hostname, domain, repository URL, and CMDB ID for cross-referencing.
4. Apply explainable matching rules; combine multiple attributes when needed, such as account + region + resource ID.
5. Retain the source and timestamp of each value to trace back when discrepancies are found.
6. Route uncertain cases to a verification queue instead of auto-merging them.

Do not merge two assets solely because they share a name or IP. One IP address can serve multiple virtual hosts; a hostname can be reused after an old asset is deleted. Use platform identifiers, scope, and observation history to reduce misidentification.

## 8. Linking inventory with exposure, data, and dependencies

An inventory for attack surface management needs to describe more than an asset's existence. Three relationship groups are especially useful: reachability, data, and dependencies.

### Exposure and entry points

Record where an asset can be reached from and through which mechanism: Internet, internal network, VPN, private link, another workload, user identity, webhook, pipeline, or vendor. If there are multiple entry points, record each one separately or link to an endpoint catalog. Distinguish intended configuration from actual observed state.

Do not infer exposure solely from a subnet name or an `internal` label. Cross-check routes, firewalls/security groups, load balancers, DNS, listeners, policies, and actual reachable sources. An "unknown" status is valid when evidence is insufficient; do not default to private automatically.

### Data and criticality

Record the types of data an asset processes, stores, or transmits; classification level; data owner; location; retention requirements; and authorized access groups. An asset may not persist data long-term yet still handle sensitive data in memory or pass it through a queue.

Asset criticality should reflect impact on operations, customers, legal obligations, and resilience. Levels such as critical/high/medium/low can be used if criteria and approvers are clearly defined. Do not rely solely on resource size, cloud cost, or labels self-assigned by engineering teams.

### Dependencies and trust relationships

Record service-to-service calls, data reads/writes, artifact publishing, identity impersonation/assumption, network sharing, and vendor access. These relationships help answer: if asset A is compromised, what permissions can it use to impact B?

For example, an API may depend on a database, a queue, a workload identity, and a payment service. A pipeline may access repositories, package registries, secrets managers, and deployment environments. A SaaS app may hold OAuth permissions to read user data or receive webhooks from internal systems. These relationships should be modeled as typed links with permission scopes rather than free-text notes.

## 9. Managing the asset lifecycle

The inventory needs to track the lifecycle from proposal through decommissioning. Each stage should have triggering events or responsible parties to keep it updated.

| Stage | Actions required | Inventory outcome |
|---|---|---|
| Proposal and approval | Define purpose, owner, environment, data, dependencies, and security requirements | Planned record, scope, and initial owner |
| Creation and deployment | Collect platform ID, configuration, exposure, identities, and location | Active record, linked to components |
| Operations | Sync changes, permissions, data, owner, status, and findings | Updated record with observation history |
| Change or handover | Review impact, update owner, environment, dependencies, and permissions | Change history and new owner |
| Suspension | Verify whether the asset is still accessed or if data/credentials remain | Suspended status and review date |
| Decommissioning | Confirm dependencies, backups, data, DNS, permissions, keys, and routes are handled | Retired or deleted status, completion evidence |

Do not mark an asset as `retired` merely because no traffic was seen over a short period. Verify with the owner, and check dependencies, backups, scheduled jobs, integrations, and recovery requirements. Conversely, an asset deleted from the cloud whose DNS records, credentials, or linked permissions still exist can still pose risks that must be addressed.

## 10. Maintaining data freshness and quality

Inventories typically degrade over time without an update process. Owners change, assets are provisioned out-of-band, domains expire, temporary permissions go unrevoked, and resources are deleted without updating the catalog.

Combine three update methods:

- **Event-driven:** receive notifications when an asset is created, reconfigured, granted permissions, reassigned an owner, or deleted. This works well for cloud, IAM, Kubernetes, and CI/CD.
- **Scheduled synchronization:** scan or pull inventories from authoritative sources on a schedule to catch missed events and drift.
- **Owner attestation:** require owners to periodically confirm the asset's purpose, data, dependencies, exposure, and ongoing need.

Review frequency should be based on rate of change and criticality. Internet-facing, privileged, or sensitive-data assets require more frequent tracking than low-criticality, rarely changing assets. A process might use near-real-time events for exposure/IAM changes, daily sync for cloud inventory, and quarterly owner attestation; exact frequencies should match scale and operational capacity.

### Quality criteria

| Criterion | Check question | Signs of poor data |
|---|---|---|
| Completeness | Which accounts, domains, environments, or asset groups have not been collected? | Critical sources disconnected, many assets lacking records |
| Accuracy | Do values match actual state and authoritative sources? | Wrong owner, exposure, or status |
| Uniqueness | Is a single asset represented by multiple records? | Duplicate records, unstable IDs |
| Timeliness | When was the data last observed? | Production assets with stale data |
| Accountability | Who verifies and acts on the record? | Blank owner, inactive team |
| Traceability | Which source and timestamp did each value come from? | Unclear why data was written or changed |
| Connectivity | Which services, data, and identities does the asset connect to? | Isolated records, unable to map relationships |

A record missing an optional field is not necessarily an error. Quality should be evaluated by asset type and intended use. For example, lacking a certificate expiry field is normal for a repository; lacking an owner or status for a production API requires action.

## 11. Automating discovery and reconciliation

Automation helps close the gap between actual state and the catalog. A general processing flow can be built as follows:

```mermaid
flowchart TD
    S[Cloud, DNS, IAM, CMDB, CI/CD, SaaS] --> C[Scheduled and event-driven collection]
    C --> N[Normalize identifiers and data fields]
    N --> M[Match and reconcile records]
    M --> Q{Sufficient confidence?}
    Q -->|Yes| I[Updated asset inventory]
    Q -->|No| R[Verification queue]
    I --> G[Link owner, exposure, data, dependencies]
    G --> P[Assess risk and assign remediation]
    R --> O[Owner or governance team confirms]
    O --> I
```

A discovery pipeline should perform these steps:

1. Connect to sources using minimum required read-only permissions; record account, project, tenant scope, and sync timestamp.
2. Fetch data via official APIs or events, handling pagination, rate limits, and access errors.
3. Normalize fields, identifiers, timestamps, and statuses.
4. Reconcile against existing records; distinguish new assets, modified assets, missing/unseen assets, and deleted assets.
5. Apply quality rules; route conflicts or low-confidence cases to a verification queue.
6. Update the inventory and preserve a traceable change history.
7. Alert on critical changes such as newly exposed public endpoints, new privileged permissions, or critical assets losing their owner.

Automation should not silently delete records simply because a single sync failed or a source API was temporarily unreachable. Distinguish "not found in this scan" from "confirmed deleted." Multiple confirmations, an authoritative deletion event, or owner verification may be needed before changing status.

## 12. Prioritizing inventory gaps

When an inventory discovers thousands of assets, not every gap can be fixed at once. Prioritize by risk potential and asset criticality.

Cases that warrant early attention include:

- Publicly exposed assets without an owner or approval.
- Production assets handling sensitive data that lack classification or access details.
- Privileged identities, credentials, or workload identities without a clear owner.
- Assets with broad access across multiple accounts, tenants, buckets, or systems.
- Repositories, runners, packages, or artifacts capable of deploying to production without clear accountability.
- Third-party assets receiving data or holding access permissions without a managing point of contact.
- Assets not observed for a long time that still have associated DNS, routes, permissions, or credentials.

A simple prioritization matrix can combine exposure, data sensitivity, effective permissions, criticality, and data confidence. For example, a public API with a clear owner still needs security checks; a public storage bucket holding sensitive data with no owner requires more urgent handling. Do not let an overall completeness score obscure a single high-impact asset.

## 13. Metrics for tracking inventory effectiveness

Metrics should help teams understand whether the inventory is trustworthy and supports risk remediation.

| Metric | Interpretation |
|---|---|
| Percentage of in-scope accounts/projects/tenants connected | Measures discovery source coverage |
| Percentage of critical assets with a valid owner | Measures accountability clarity |
| Percentage of assets with verified exposure and status | Measures visibility into reachability |
| Percentage of assets with recent source and observation timestamps | Measures data freshness |
| Rate of duplicate or conflicting records | Measures normalization and reconciliation quality |
| Number of assets with unknown owner or purpose | Indicates backlog needing verification |
| Time from discovery to owner assignment | Measures accountability assignment speed |
| Time to update inventory after critical changes | Measures synchronization latency |
| Number of retired assets with remaining permissions or endpoints | Detects residual risk after decommissioning |

Each metric needs a clearly defined denominator, scope, and definition. For instance, owner coverage should exclude confirmed deleted records; "valid owner" must specify whether an individual, team, or accountable intake system qualifies. Tracking trends over time is more useful than a single point-in-time number.

## 14. Practical example: finding an unowned cloud asset

A security team receives an alert that a storage bucket in production allows access from a broader network than expected. The bucket name does not appear in the CMDB. The team uses the cloud inventory to retrieve the resource ID, account, region, policy, creation timestamp, and identities with access. They then cross-reference tags, IaC repositories, deployment logs, and service lists to find the owner.

The investigation shows the bucket was created by an old pipeline serving a discontinued internal report. The bucket still contains a copy of the data, and an old service account still holds read access. The team confirms with the business unit that the report is no longer needed, checks data retention requirements, and coordinates with the data owner and operations to remediate.

| Finding | How the inventory helps | Outcome to record |
|---|---|---|
| Bucket missing from CMDB | Cross-reference cloud resource ID with other sources and record discovery source | New record with owner-unknown status |
| Tags and IaC point to old pipeline | Link bucket with repository, pipeline, and deployment history | Dependencies and asset creation source |
| Data still exists | Attach data owner, classification, and retention requirements | Decision to archive, migrate, or delete |
| Service account still has read access | Link identity to bucket and verify effective permissions | Permissions to revoke or restrict |
| Service discontinued | Confirm with business owner and check dependencies | Lifecycle status and decommission evidence |

After remediation, the inventory must update the status of the bucket, service account, pipeline, and related links. Alerts on new bucket creation or public permission grants should connect to the approval workflow to catch similar cases earlier.

## 15. Common mistakes

- **Inventorying only servers:** overlooking APIs, identities, data, SaaS, pipelines, and dependencies.
- **Treating the CMDB as the sole source:** manual data can lag behind the cloud or live running systems.
- **Using IP or hostname as the sole identifier:** addresses can change, be reused, or represent multiple services.
- **Not storing source and observation timestamp:** makes it impossible to judge data staleness or explain why a record changed.
- **Assigning owner by resource creator:** the creator may have changed teams or no longer be accountable.
- **Assuming inactive assets are retired:** scheduled jobs, backups, DNS, credentials, or dependencies may still exist.
- **Deleting records after a failed sync:** API errors or missing access permissions are not proof that an asset has disappeared.
- **Storing secrets in the inventory:** increases leakage risk; store only references to the secrets manager when needed.
- **Measuring completeness without considering risk:** a few missed critical assets can be far more severe than many missing low-value records.

## 16. Asset inventory implementation checklist

- [ ] Define organizations, accounts, projects, tenants, regions, and environments in scope.
- [ ] List asset categories to manage: applications, APIs, cloud, networks, identities, data, CI/CD, SaaS, and third parties.
- [ ] Select appropriate data sources and designate the authoritative source for each field.
- [ ] Standardize asset IDs, asset types, statuses, environments, timestamps, and owner names.
- [ ] Distinguish business owner, technical owner, operations owner, and data owner when needed.
- [ ] Record exposure, entry points, data, criticality, and effective permissions for appropriate assets.
- [ ] Link assets to dependent services, identities, data, pipelines, and vendors.
- [ ] Establish processes for creating, modifying, handing over, suspending, and retiring assets.
- [ ] Reconcile data via events and schedules; do not treat sync errors as proof of deletion.
- [ ] Maintain a verification queue for duplicate, conflicting, unowned, or unclear-purpose assets.
- [ ] Track coverage, freshness, accuracy, ownership, and time to remediate.
- [ ] Use the inventory to prioritize reviews of exposure, permissions, and attack paths.

Asset inventory is the operational foundation for attack surface management. When assets have stable identifiers, clear data sources, accountable owners, and up-to-date lifecycle statuses and dependency relationships, security teams can define true scope, uncover forgotten assets, and focus hardening where the potential impact is greatest.
