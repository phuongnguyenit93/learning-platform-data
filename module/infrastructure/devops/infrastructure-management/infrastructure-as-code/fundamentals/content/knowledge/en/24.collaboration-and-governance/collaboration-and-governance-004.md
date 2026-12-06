# Managing Shared Resources Across Multiple Teams

In an infrastructure platform, multiple teams often share foundational resources such as networking, DNS, Kubernetes clusters, registries, encryption keys, artifact repositories, logging, monitoring, or identity services. These resources may be provisioned once yet serve many applications and groups. If every team modifies the same resource directly, configurations easily conflict, ownership becomes unclear, and a single deployment can impact numerous systems.

Managing shared resources with Infrastructure as Code (IaC) requires a coordination model that defines who owns, who consumes, who can modify, which interfaces publish changes, and how costs are allocated. A resource should have one authoritative management source. Other teams connect via published input/output contracts, APIs, or a service catalog.

This lesson explains how to organize ownership, state boundaries, access permissions, change workflows, and lifecycles for shared resources in a multi-team environment.

## 1. What Are Shared Resources?

A shared resource is an infrastructure component used by multiple applications, teams, or environments. It can be a physical resource, a managed cloud service, or an internal platform exposed via an API.

Common examples:

- **Network:** VPC/VNet, shared subnets, transit gateways, VPNs, firewalls, NAT, and private endpoints.
- **DNS and certificates:** private hosted zones, DNS resolvers, certificate authorities, or certificate issuance services.
- **Compute platform:** Kubernetes clusters, node pools, container registries, and image caches.
- **Identity:** identity providers, workload identities, shared roles, and foundational policies.
- **Security:** KMS keys, secret managers, security monitoring, and audit logging.
- **Observability:** log workspaces, metrics platforms, tracing collectors, and alert routing.
- **Data platform:** message brokers, cache clusters, object storage buckets, or database platforms.
- **Delivery platform:** artifact repositories, CI runner pools, and deployment services.

Not every resource with multiple users needs to be managed the same way. A platform cluster may be a shared resource, while namespaces or workloads inside the cluster may belong to individual teams. Management boundaries must be based on change authority, lifecycle, and blast radius.

## 2. Risks When Multiple Teams Modify the Same Resource

When ownership is not clearly defined, teams can inadvertently overwrite each other's configurations.

Typical scenarios:

- An application team modifies a security group rule to open connectivity while the network team manages the same rule via IaC.
- Two Terraform states declare the same VPC or DNS zone.
- One team renames or deletes a secret that multiple other workloads use.
- The platform team upgrades a cluster while application teams deploy incompatible versions.
- One team modifies shared quotas or policies, preventing another team's pipeline from creating resources.
- A team stops using a resource without notice, causing the owner to delete it while other consumers still depend on it.

Consequences can include:

1. **Configuration drift:** actual state diverges from the authoritative configuration.
2. **Race conditions:** two pipelines or operators modify the same attribute concurrently.
3. **Widespread outages:** failures in a shared resource impact multiple applications.
4. **Difficult investigations:** unclear who made a change and what purpose it served.
5. **Opaque costs:** unclear which team generates load or consumes capacity.
6. **Dangerous retirement:** resources are deleted while consumers still rely on them.

State locking protects a single state from certain concurrent write operations, but it does not automatically coordinate across all teams, all states, or direct cloud operations. Governance must address both ownership and workflows.

## 3. Defining the Ownership Model

Every shared resource needs an owner accountable for its lifecycle and service quality. The owner is typically a platform team, network team, security team, or dedicated operations group.

The model can be divided into two roles:

**Provider team:**

- Designs and operates the shared resource.
- Manages the resource using a single authoritative IaC state.
- Publishes interfaces, outputs, quotas, and usage limits.
- Handles platform changes, security, capacity, and upgrades.
- Monitors health, availability, cost, and auditing.
- Announces changes affecting consumers.
- Supports incident response and retirement.

**Consumer team:**

- Registers requirements and consumes according to the contract.
- Manages workloads, namespaces, records, or configurations within their own scope.
- Does not unilaterally modify foundational attributes owned by the provider.
- Provides load forecasts, dependencies, and change schedules.
- Tracks announcements, runs compatibility tests, and upgrades consumer configurations.
- Decommissions their specific usage when no longer needed.

A resource may have many consumers, but should have only one team ultimately accountable for foundational configuration changes. If ownership is split by attribute, boundaries must be explicitly documented so tools do not manage the same fields simultaneously.

## 4. Dividing Ownership by Layer

A system typically spans multiple layers. Separating ownership by layer prevents a team from needing full platform administrative privileges just to deploy an application.

| Layer | Example Resources | Typical Owner | Consumers |
|---|---|---|---|
| Organization / account | Cloud accounts, projects, subscriptions, root policies | Cloud platform / security | Product teams |
| Network foundation | VPC, VNet, foundational subnets, transit gateways | Network team | Applications, data platform |
| Shared services | DNS, registries, logging, KMS, secret managers | Platform / security | Multiple workloads |
| Runtime platform | Kubernetes clusters, node pools, ingress controllers | Platform team | Application teams |
| Application boundary | Namespaces, service accounts, routes, deployments | Application team | Service users |
| Workload | Pods, dedicated VMs, database schemas, or jobs | Application owning team | Consumers of the application |

These boundaries are guidelines; organizations must adjust them based on architecture, scale, and operational responsibilities. For example, application teams may own namespaces and service accounts within a cluster, while the platform team owns the control plane, node pools, and cluster-level policies.

## 5. One Authoritative Management Source per Resource

A key principle is avoiding having multiple states or IaC tools manage the same physical resource.

If two states declare the same VPC, each state reads the same resource but may propose different desired configurations. An apply from the first state can cause the second state to detect drift or attempt to revert the change.

Recommended model:

- Shared resources are managed by the provider team's state.
- Consumer states only manage resources within the consumer's scope.
- Consumers reference needed information via outputs, data sources, APIs, or a service catalog.
- Changes to shared resources are submitted to the owner through a change request workflow.
- Do not import the same resource into multiple states to share management permissions.

States can be divided by account, environment, domain, or lifecycle. Boundaries should reflect blast radius and ownership. Do not split state solely by resource count if the resources share the same owner and always change together.

## 6. Designing State Boundaries for Multiple Teams

State boundaries define which resources a state is responsible for. For shared infrastructure, a centralized state can manage the foundational layer; consumer states manage workloads and team-specific configurations.

Example:

~~~mermaid
flowchart TB
    subgraph P["Platform team"]
      PS["network-foundation state"]
      V["VPC / Subnets / Routes"]
      DNS["Shared DNS"]
      PS --> V
      PS --> DNS
    end
    subgraph C1["Application team A"]
      S1["app-a state"]
      A1["Namespace / Workload A"]
      S1 --> A1
    end
    subgraph C2["Application team B"]
      S2["app-b state"]
      B1["Namespace / Workload B"]
      S2 --> B1
    end
    V --> S1
    V --> S2
    DNS --> S1
    DNS --> S2
~~~

Independent states allow each team to deploy its own components without needing write permissions to another team's state. However, they do not automatically establish cross-state deployment ordering. The provider team must announce when shared resources are ready, and consumers need to know which contracts are supported.

Do not use one massive state for the entire organization if it forces every change through one pipeline, one approval group, and one shared deployment window. Conversely, splitting into too many tiny states without clear interfaces and ownership increases coordination overhead.

## 7. Publishing Interfaces for Consumers

Consumers should not have to read all of the provider's internal configuration to use a shared resource. The provider must publish a stable contract.

A contract may include:

- Service name and owner.
- Resource identifiers or endpoints.
- Supported regions, zones, or locations.
- Allocated subnets, network ranges, or namespaces.
- DNS names and resolution behavior.
- Authentication and authorization mechanisms.
- Quotas, limits, and rate limits.
- SLOs, maintenance windows, and support channels.
- Versioning, deprecation policy, and change workflow.
- Onboarding and offboarding guides.

For example, the provider team publishes the VPC ID and subnet IDs for consumers. Consumers use these values to provision workloads in the right network, without managing the VPC itself.

Contracts need versioning or compatibility rules. When renaming outputs, changing endpoints, or altering permissions, provide a transition period for consumers to update.

## 8. Sharing Outputs: Remote State, Data Sources, and Service Catalogs

There are several ways consumers can receive information from a provider.

### Terraform Remote State

A consumer state can read outputs from a provider state using the `terraform_remote_state` data source:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "org-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_vpc_id     = data.terraform_remote_state.network.outputs.vpc_id
  application_subnet = data.terraform_remote_state.network.outputs.application_subnet_ids[0]
}
~~~

This approach is convenient when both sides use Terraform and have backend access. However, remote state read access may allow reading the entire state snapshot rather than just the referenced outputs. Because state can contain secrets, carefully evaluate access permissions and state contents.

Do not grant broad read permissions to production state for every consumer just to retrieve an ID. Non-sensitive values can be published via a parameter store, service catalog, API, or narrower-access artifacts.

### Provider Data Sources

If the platform offers suitable data sources, consumers can look up resources by ID or tags. This avoids direct dependency on the provider's state file, though it requires ensuring stable identifiers and properly scoped read permissions.

### Internal Service Catalog or API

A service catalog can publish endpoints, resource IDs, owners, statuses, versions, and usage instructions. An API allows the provider to change internal storage without forcing every consumer to access the state backend.

Regardless of the mechanism, consumers need data with clear provenance, update timestamps, and versioning rules.

## 9. Role-Based Access Management

Shared resources have a large blast radius, so access permissions should be separated by duty.

| Role | Appropriate Permissions |
|---|---|
| Platform owner | Manage resources and policies within assigned scope |
| Consumer developer | Read contracts and deploy workloads within own scope |
| Consumer operator | Operate workloads, view assigned logs and metrics |
| Security reviewer | Review policies, permissions, and sensitive changes |
| CI plan identity | Read state and necessary resources to generate plans |
| CI apply identity | Execute approved changes within scope |
| Auditor | Read logs, change records, and statuses per audit privileges |

Practices:

- Use dedicated identities per pipeline or workload.
- Scope permissions by resource ARN, project, namespace, or tag where supported by the platform.
- Separate read, modify, and delete permissions.
- Restrict access to the state backend.
- Do not share personal access keys across teams.
- Use short-lived credentials or workload identity.
- Record audit logs for administrative operations.
- Periodically review permissions and revoke unneeded access.

Permission to read outputs or contracts should not automatically confer permission to modify foundational resources.

## 10. Change Request Process for Shared Resources

Consumers may need additional subnets, increased quotas, new DNS records, opened connections, or raised limits. Requests should follow a trackable process.

A change request should state:

- Consumer and accountable owner.
- Resource or service requiring modification.
- Purpose and related workloads.
- Impact scope and dependencies.
- Required timeframe.
- Urgency level.
- Capacity and cost requirements.
- Security requirements and expiration if a temporary exception.
- Testing and rollback plan.

The provider team evaluates impacts on other consumers, capacity, quotas, policies, and SLOs. The change can be implemented in an IaC pull request, then its plan reviewed and applied under the owner's permissions.

### Change Flow

~~~mermaid
flowchart TD
    A["Consumer submits change request"] --> B["Provider confirms scope and owner"]
    B --> C["Evaluate dependencies, capacity, cost, security"]
    C --> D["Create IaC pull request"]
    D --> E["Plan and policy checks"]
    E --> F{"Review passes?"}
    F -- "No" --> D
    F -- "Yes" --> G["Notify affected consumers"]
    G --> H["Apply during change window"]
    H --> I["Check health and contract"]
    I --> J["Update service catalog / release notes"]
~~~

Do not let consumers directly modify shared resources simply for quick resolution. In emergencies, break-glass can be used per runbook, provided the change is recorded and reconciled afterward.

## 11. Managing Concurrent Changes and Avoiding Race Conditions

Two teams may submit change requests close together. A subnet or firewall change can affect the plan of a consumer currently deploying.

Controls are needed at multiple layers:

- **State locking:** prevents concurrent writes to the same state if supported by the backend.
- **Change ownership:** only the owner or authorized pipeline applies to shared state.
- **Change windows:** batch broad-impact changes into suitable time windows.
- **Dependency coordination:** notify consumers before modifying endpoints, subnets, or policies.
- **Plan freshness:** generate plans close to apply time and re-review if state or actual state has changed.
- **Concurrency limits:** restrict simultaneous foundational changes.
- **Release sequencing:** deploy the provider contract first, then migrate consumers.

A state lock does not lock the entire cloud resource. It does not prevent a console user, controller, or another state from modifying the same object. Therefore, combine locking with IAM/RBAC and change processes.

With independent states, each state can have its own lock. Two different states can still modify the same shared resource concurrently if ownership is poorly designed. This is why each resource should have only one responsible state.

## 12. Managing Dependencies Between Provider and Consumer

Consumers depend on certain attributes of shared resources, but should not depend on internal implementation details.

Examples:

- Applications need VPC IDs and subnet IDs, without needing to know how the provider constructs route tables.
- Workloads need stable DNS names, and should not depend on an instance's ephemeral IP.
- Consumers need a registry endpoint, without needing permissions to edit the registry's storage backend.
- Applications need an issued identity role or audience, without needing permissions to alter root trust policies.

Contracts should publish sufficient attributes while avoiding exposing internal details subject to change. If a dependency undergoes a breaking change, the provider must announce it, provide a new version, and allow transition time for consumers.

Do not create dependency cycles between provider and consumer. For example, the network foundation should not require outputs from an application state to build a VPC while the application requires the VPC ID from the network state. Establish independent foundational layers and unidirectional information flow.

## 13. Versioning and Backward Compatibility

Shared modules or service contracts require a versioning policy.

A change is generally considered compatible if existing consumers continue operating without needing configuration edits. For example, adding a new output or expanding a quota may not break the contract, though cost and policy impacts still need review.

Changes that can break compatibility:

- Renaming or removing outputs.
- Changing endpoints or DNS names.
- Changing subnets or network ranges.
- Revoking roles or permissions currently used by consumers.
- Changing schemas, authentication methods, or certificate trust.
- Upgrading a cluster in a way that breaks older workloads.
- Reducing quotas or limits.

A sound deprecation workflow includes:

1. Announce the change and rationale.
2. Provide the new contract/version.
3. Maintain the old contract during a transition period if possible.
4. Notify consumers and owners.
5. Track usage of the old contract.
6. Support migration and testing.
7. Remove the old contract only after confirming no consumers depend on it.

## 14. Managing Capacity, Quotas, and Utilization

Shared resources have limits. Without capacity management, one consumer can exhaust resources and impact other teams.

Limits to monitor:

- Number of subnets, IP addresses, and routes.
- Bandwidth, connections, and throughput.
- Node, pod, CPU, and memory counts in clusters.
- API rate limits and request quotas.
- Storage capacity, IOPS, and retention.
- KMS request quotas or key counts.
- Registry storage and artifact retention.
- Log ingestion and metrics cardinality.

The provider team should publish default quotas, how to request increases, hard limits, and near-threshold alerts. Consumers should forecast load, communicate needs, and avoid treating shared resources as unlimited.

If a consumer needs large capacity or high isolation, dedicated resources may be provisioned instead of continually expanding the shared pool. Decisions should weigh total cost, blast radius, and SLO requirements.

## 15. Cost Allocation and Chargeback/Showback

Shared resources generate costs across multiple consumers. Distinguish:

- **Direct cost:** directly attributable to one consumer, such as a dedicated volume or namespace.
- **Shared platform cost:** foundational costs utilized collectively by multiple consumers.
- **Reserved capacity:** committed capacity costs, even when not fully utilized.
- **Operational overhead:** costs of operations, backups, logging, support, and security.

Showback provides cost visibility to each team; chargeback allocates costs to that team's budget or cost center.

Allocation can be based on:

- Request count or traffic volume.
- CPU/memory usage.
- Storage or log volume.
- Number of workloads or tenants.
- Proportion of reserved capacity.
- Service tier or SLO.
- Published fixed allocation rules.

Tags/labels such as `owner`, `application`, `cost_center`, `environment`, and `service` link resources to cost reports. For foundational costs difficult to measure directly, publish the allocation formula so teams understand and forecast expenses.

Avoid allocating solely by team count if consumption varies significantly. At the same time, avoid building an overly complex metering system whose operational cost exceeds the benefits of chargeback.

## 16. Security and Policy for Shared Resources

Shared resources are often concentration points for access and data. A misconfiguration can affect numerous workloads.

Principles:

- Encrypt data at rest and in transit.
- Isolate tenants, namespaces, networks, and identities.
- Apply least privilege for consumers.
- Use secret managers and workload identities.
- Enable audit logging and retain logs per retention policy.
- Enforce policy checks on configurations before apply.
- Manage certificates and keys across their lifecycle.
- Restrict permissions to modify root policies.
- Place guards on destructive or high-risk operations.
- Test isolation between consumers.

Policies should be checked at both the provider and consumer boundaries. The provider ensures the platform meets baseline standards; consumers ensure workloads comply with policies when using the platform. Do not assume one check layer substitutes for the other.

## 17. Observability and SLOs for Shared Services

The provider team must supply visibility so consumers know how shared resources are performing.

Signals that can be published:

- Availability and latency.
- Error rates and request volume.
- Capacity utilization.
- Saturation and quota headroom.
- Backup status and recovery tests.
- Certificate expiry and key rotation status.
- Maintenance events and incident history.
- Planned changes and deprecation notices.

SLOs should reflect the service consumers actually experience. For example, a DNS resolver SLO can measure query success rate and latency; a registry SLO can measure image pull duration and request error rate.

A shared service needs dashboards, alerts, runbooks, and clear support channels. When an SLO is breached, the provider team must notify affected consumers and provide recovery status updates.

## 18. Incidents and Emergency Changes on Shared Resources

A shared resource incident can affect multiple teams simultaneously. Incident response needs a single coordination lead to prevent teams from applying conflicting fixes.

Workflow:

1. Identify the shared service and affected consumers.
2. Designate an incident owner or incident commander.
3. Communicate status and impact scope.
4. Pause routine changes that risk complicating the situation.
5. Execute recovery steps per runbook and break-glass permissions.
6. Record all direct out-of-band IaC changes.
7. Verify health, dependencies, and SLOs of each consumer.
8. Update IaC code, state, or contracts after stabilization.
9. Conduct a post-incident review and track action items.

If a consumer directly modifies a shared resource during an incident, they must notify the provider owner as soon as possible. Once stabilized, teams must decide which changes to keep, which to revert, and which state is the primary management source.

## 19. Consumer Onboarding and Offboarding

### Onboarding

When a team begins using a shared resource:

1. Register owner, application, environment, and purpose.
2. Determine quotas, SLOs, and security requirements.
3. Issue identity and least-privilege permissions.
4. Provide endpoints, IDs, and contract version.
5. Configure networking, DNS, or namespaces per workflow.
6. Test connectivity and permissions.
7. Register cost center and alerts.
8. Document dependencies and support channels.

### Offboarding

When a consumer stops using a resource:

1. Confirm workloads have stopped accessing the resource.
2. Revoke consumer-specific identities, tokens, roles, and certificates.
3. Remove consumer-owned records, namespaces, or bindings.
4. Verify no remaining dependencies.
5. Release quotas and capacity.
6. Handle data, logs, and artifacts per retention rules.
7. Update inventory, cost allocation, and the service catalog.

Do not delete a shared resource when one consumer leaves. Revoke only the resources or permissions belonging to that consumer; the provider team determines the lifecycle of the shared platform after evaluating all remaining consumers.

## 20. Retiring a Shared Resource

A shared service may need to be replaced or decommissioned. This change has a larger scope than deleting an individual resource.

Before retirement:

- Inventory every active consumer.
- Inspect requests, connections, DNS queries, or workload activity.
- Identify contracts and versions still in use.
- Announce end-of-support dates.
- Provide a migration path.
- Support migrating consumers to the replacement service.
- Confirm backups, retention, and data requirements.
- Revoke old credentials and permissions.
- Plan destruction only after confirming zero remaining dependencies.
- Archive audit records and update the service catalog.

Deprecation periods, read-only modes, or traffic draining can be used prior to deletion. For shared databases, registries, or DNS zones, retirement requires much stricter data and dependency verification than a stateless compute instance.

## 21. Example: Managing a Shared VPC Across Multiple Teams

A platform team manages a shared VPC. Two application teams need subnets and DNS to deploy workloads.

**The platform team** owns the VPC, foundational subnets, route tables, gateways, DNS resolvers, and network policies. These resources reside in the `network-foundation` state.

**Application teams A and B** own their workloads, security rules, or assigned namespaces within their own scopes. Each team maintains its own state and does not import the VPC into its state.

The provider publishes necessary outputs:

~~~hcl
output "vpc_id" {
  description = "ID of the shared network"
  value       = aws_vpc.shared.id
}

output "application_subnet_ids" {
  description = "Subnets authorized for application deployment"
  value       = aws_subnet.application[*].id
}
~~~

Consumers can read published values through a service catalog or appropriate data sources. If using remote state, backend read permissions must be restricted because state may contain sensitive data beyond these outputs.

When Team A needs a new subnet, they submit a change request specifying CIDR, capacity, deployment zone, and purpose. The platform team evaluates IP capacity, routing, policies, and impact on Team B, then updates the module in a pull request. After apply, outputs and the catalog are updated; Team A receives the subnet ID to deploy.

When Team B stops using it, they decommission their workloads and specific bindings. The platform team releases the subnet or alters foundational components only after confirming no consumers still depend on them.

## 22. Reference Responsibility Matrix

| Activity | Provider Owner | Consumer Owner | Security / Governance |
|---|---|---|---|
| Design shared service | Accountable | Consulted | Review baseline |
| Manage foundational state | Accountable | No write | Audit permissions |
| Consume contract | Publish | Accountable | Define guardrails |
| Change request | Evaluate and execute | Propose | Review if sensitive |
| Apply shared resource | Approve and execute | Do not self-apply | Control via policy |
| Specific workloads | Support interface | Accountable | Verify compliance |
| Incidents | Coordinate shared service | Assess workloads | Assist investigation |
| Cost allocation | Publish model | Provide usage | Monitor transparency |
| Retirement | Coordinate | Confirm offboarding | Review risks |

The matrix must be adapted to the organization. What matters is that every activity has a single ultimate owner, avoiding dropped responsibilities or teams assuming another group is handling it.

## 23. Common Pitfalls

**Multiple teams declaring the same resource in separate states.** This creates multiple control sources for one object and easily causes drift or conflicting changes.

**Sharing apply permissions for universal self-service.** Reading contracts and deploying team-specific workloads is usually sufficient for consumers. Permissions to modify shared resources should remain with the owner or authorized pipelines.

**Using remote state as a public API.** Remote state can expose more data than the outputs consumers need. Consider a service catalog or narrowly scoped API.

**Treating state locking as a complete coordination mechanism.** Locks only protect state operations at the backend; they do not coordinate console users, controllers, or other states.

**No contract versioning.** Unexpectedly changing outputs or endpoints can break multiple pipelines and applications.

**Changing shared services without notifying consumers.** A minor upgrade for the provider can cause outages if consumers rely on previous behavior.

**Not allocating costs.** Consumers have no visibility into the costs they generate, making capacity and budget forecasting difficult for providers.

**Deleting resources when one team offboards.** A shared resource may still have other consumers; revoke only the departing team's ownership share.

**No break-glass workflow.** During incidents, multiple teams may make direct edits concurrently and lose traceability.

## 24. Shared Resource Governance Checklist

### Ownership and State

- Does every shared resource have a clear owner?
- Is there exactly one state or tool responsible for modifying the resource?
- Do state boundaries reflect blast radius and lifecycle?
- Do consumers avoid importing or re-declaring provider-owned resources?
- Are ownership transfer and state backup workflows defined?

### Interfaces and Consumers

- Do contracts include endpoints, IDs, quotas, SLOs, and owners?
- Do outputs have versioning and compatibility rules?
- Do consumers receive appropriate least-privilege permissions?
- Are onboarding/offboarding and deprecation processes in place?
- Do dependencies avoid cycles and reliance on internal details?

### Changes and Incidents

- Do change requests evaluate impacts on other consumers?
- Are plans, policy checks, and approvals enforced?
- Are change windows and advance notices used for major changes?
- Are procedures in place for handling concurrency and stale plans?
- Does break-glass include auditing and post-incident reconciliation?

### Cost, Security, and Lifecycle

- Do tags and cost centers support cost allocation?
- Are capacity, quotas, and utilization monitored?
- Are audit logs, encryption, and identity policies complete?
- Are SLOs, dashboards, alerts, and runbooks in place?
- Does retirement include consumer inventory, migration, and dependency verification?

Effective shared resource management requires clear ownership, state boundaries, and contracts. Provider teams are accountable for the platform and broad-impact changes; consumer teams deploy within their allocated scope and coordinate through published interfaces. When permissions, change workflows, costs, observability, and lifecycles are aligned, multiple teams can share infrastructure while maintaining consistency and control.
