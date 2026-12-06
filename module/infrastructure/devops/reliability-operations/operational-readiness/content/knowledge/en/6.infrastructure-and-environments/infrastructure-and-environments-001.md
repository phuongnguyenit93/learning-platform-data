# Inventorying Compute, Storage, and Platform Services

Before putting a service into production, the team needs to know exactly which resources the service runs on, where data is stored, and which platform capabilities keep the service operating. Infrastructure and environment inventorying creates an auditable picture of virtual machines, containers, orchestration clusters, databases, storage, networking, identity, observability, and shared services. This picture is a critical input for the Operational Readiness Review (ORR), capacity planning, incident response, and operational handover.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, inventorying is not just a list of existing resources. Each resource must be linked to the service using it, its environment, owner, purpose, dependencies, critical configuration, limits, and authoritative data source. Operations teams need to be able to answer: which components are required for the service to operate; where those components reside; who is responsible; what happens if one fails; and what evidence shows it is properly configured, monitored, and recoverable.

A useful inventory must reflect actual state, be reconcilable against the platform, and be updated upon deployments or changes. Relying solely on manually entered spreadsheets causes records to quickly become inaccurate as resources are created, renamed, or deleted. Therefore, automated data sources such as cloud inventory, the Kubernetes API, configuration management systems, and Infrastructure as Code (IaC) must be combined with owner confirmation of purpose and responsibility.

## 1. Inventory Objectives and Scope

### 1.1. Why Inventory Before Production?

Inventorying helps the team:

- Identify all components required to deploy and operate the service.
- Detect unowned resources, shared resources, or undocumented dependencies.
- Verify that the production environment has sufficient capacity, quotas, availability zones, and scaling plans.
- Verify where data is stored and how it is protected, backed up, restored, and retained.
- Find the right dashboards, logs, configurations, runbooks, and support contacts when an incident occurs.
- Assess the impact of changes, maintenance, zone failures, or provider outages.
- Detect configuration drift between environments and unused resources.
- Provide evidence for ORR and help the receiving team understand the system being handed over.

It is impossible to evaluate a service's resilience or criticality without knowing the components it depends on. An API may look like just a few containers from an application perspective, yet depend on DNS, ingress, an identity system, a secrets manager, a database, a message broker, object storage, KMS, and a deployment pipeline.

### 1.2. Scope to Include

Inventory scope should start from the service and expand to resources that directly or indirectly affect its operation.

| Group | Examples of resources to identify |
|---|---|
| Compute | Virtual machines, bare metal, node pools, containers, pods, serverless functions, autoscaling groups |
| Storage and data | Block volumes, file shares, object buckets, databases, caches, snapshots, backup vaults, data warehouses |
| Network | VPC/VNets, subnets, routes, firewalls, security groups, load balancers, NAT, VPNs, private endpoints, DNS |
| Application runtime platform | Kubernetes clusters, ingress controllers, service meshes, container registries, runtimes, schedulers |
| Platform services | IAM, secrets managers, KMS, certificate managers, message brokers, event streaming, API gateways |
| Observability and operations | Metrics, logs, traces, alerting, synthetic monitoring, incident platforms, configuration management |
| Release and automation | Source repositories, CI/CD runners, artifact repositories, IaC state, deployment controllers |
| External | Payment providers, identity, email, CDN, DNS, data services, or partner APIs |

For each group, distinguish between resources directly managed by the service team, resources managed by the platform team, and external services operated by a vendor. This boundary determines who can make changes, who handles incidents, and what information is needed in support agreements.

### 1.3. Defining Service and Environment Boundaries

Before collecting resources, define the service ID, critical business flows, and the environments in scope: development, test, staging, pre-production, production, or disaster recovery. Do not dump all of an organization's resources into a single list and treat it as a single service's inventory.

A single resource may serve multiple services. In that case, document the shared relationship, the platform owner, and the services impacted if the resource goes down. For example, one Kubernetes cluster may run many workloads; a DNS cluster or identity provider may be a shared dependency across many applications.

## 2. Standard Information Required for Each Resource

### 2.1. Identification and Purpose

Each resource needs a unique identifier or platform-queryable key, a display name, resource type, provider or platform, region, and environment. Clearly document its intended purpose, associated service or workload, and criticality level.

Resource names should follow a consistent convention, though you should not rely solely on naming to determine ownership or environment. Structured tags or metadata enable better querying and automation.

### 2.2. Owner and Responsibility Boundaries

Record at least:

- The service owner holding overall responsibility for the service using the resource.
- The technical owner or platform team managing the resource's configuration and lifecycle.
- The team directly handling alerts and the escalation contact.
- The data owner if the resource stores or processes critical data.
- The vendor and support channel if the resource is outside direct management control.

Not every resource has an individual owner. A team or role may be used, provided there is an active contact channel and escalation path. If a resource is shared, distinguish the platform owner from the consuming service owners.

### 2.3. Location, Configuration, and Dependencies

Record the region, zone, cluster, namespace, account/subscription/project, subnet, storage class, or corresponding platform location attributes. For resources whose configuration affects operability, record runtime version, instance type, CPU/memory requests and limits, capacity, replication mode, retention, encryption, network policies, and known limits.

There is no need to copy every configuration parameter into the record if a reliable configuration management source exists. Link to the corresponding IaC, manifest, policy, or governance system while highlighting the critical parameters so operators understand how the resource behaves.

### 2.4. State, Lifecycle, and Data Sources

State must distinguish whether a resource is active, provisioning, under maintenance, isolated, retiring, or scheduled for deletion. Record creation date, last modified date, configuration version or revision, and the timestamp when inventory was verified.

Each field should have an authoritative source. For instance, instance state comes from the cloud API; desired replica count comes from deployment configuration; owner and purpose may be confirmed in the service catalog. When automated data sources do not provide business context, an owner confirmation process is required.

### 2.5. Metadata and Tags

Tags link resources to services and policies. A reference tag set:

| Tag | Meaning |
|---|---|
| `service-id` | Identifier of the service using the resource |
| `environment` | Environment such as dev, staging, production, or dr |
| `owner-team` | Team responsible for the resource |
| `business-criticality` | Criticality level per internal classification |
| `data-classification` | Classification of stored or processed data |
| `managed-by` | Terraform, CloudFormation, Helm, operator, or other process |
| `cost-center` | Cost-responsible unit if applicable |
| `lifecycle` | Lifecycle state or purpose of the resource |

Standard tag names and values must be defined by the organization. Avoid creating multiple variants like `prod`, `production`, `prd` for the same environment if reporting systems expect a single canonical value.

## 3. Inventorying Compute Resources

### 3.1. Virtual Machines and Physical Servers

For VMs or bare metal, record the identifier, machine type, CPU, RAM, operating system, version, region/zone, network interfaces, attached disks, state, security groups, and how configuration is managed. Identify the machine's role: running applications, workers, databases, proxies, bastions, or management components.

Check factors that affect operations:

- The operating system version is still supported and has a patching process.
- CPU, memory, disk, and network have clear metrics, alert thresholds, and limits.
- Appropriate restart, replacement, or autoscaling mechanisms are in place.
- Administrative access follows least privilege and has audit logging.
- Monitoring, backup, and configuration management agents are active.
- The resource sits in a fault domain or availability zone aligned with recovery objectives.

Do not record only provisioned specifications. Review actual utilization and trends to know whether a machine is under-provisioned or over-provisioned.

### 3.2. Containers and Kubernetes

For containers, inventory the image, registry, digest or tag, runtime, security context, resource requests/limits, health probes, service account, volume mounts, network policies, and rollout configuration. For Kubernetes, record the cluster, node pool, namespace, workload, replicas, storage class, ingress, and critical operators or add-ons.

Operational questions to answer:

- Which regions/zones are the cluster and node pools located in? Is there enough node capacity if a zone fails?
- Do workloads have reasonable requests/limits and any risk of OOMKilled or CPU throttling?
- Do readiness/liveness/startup probes accurately reflect traffic readiness and startup behavior?
- Are PodDisruptionBudgets, topology spread, and anti-affinity aligned with availability targets?
- Does the autoscaler have sufficient quota and limits to scale out under load spikes?
- Do images have provenance, versioning, security scanning, and artifact traceability?
- Do cluster add-ons such as CNI, CSI, ingress, DNS, and metrics server have owners and upgrade processes?

A workload with three replicas can still be a single point of failure if all three pods sit on the same node or zone. The inventory must capture the topology needed to assess fault tolerance.

### 3.3. Serverless and Managed Compute Platforms

For functions or managed compute services, record runtime, memory/CPU allocation, timeout, concurrency limit, triggers, event sources, retry policies, dead-letter destinations, IAM roles, and quotas. Determine which responsibilities belong to the provider and which must be handled by the service team.

Check concurrency limits, execution duration, payload size, cold starts, and behavior when event sources replay events. If the service uses a queue or event stream, document retry policies, ordering, idempotency, and dead-letter handling.

## 4. Inventorying Storage and Data

### 4.1. Block, File, and Object Storage

Classify storage by access pattern and purpose:

- **Block storage:** volumes attached to VMs or workloads, typically used for filesystems or databases.
- **File storage:** shared file shares over file protocols, potentially serving multiple instances.
- **Object storage:** buckets/containers storing objects, document copies, media, backups, or static data.

For each resource, record provisioned and used capacity, performance or IOPS/throughput, storage class, redundancy, region, encryption, lifecycle policies, versioning, retention, access policies, and backups. Check capacity alerts and behavior when approaching quota.

For object storage, review public access permissions, sharing policies, versioning, object lock or retention where required, lifecycle tiering, and accidental deletion protection. For file shares, identify mount points, access permissions, connection limits, and handling when a mount is lost. For block volumes, check snapshots, encryption keys, and dependencies on an instance or zone.

### 4.2. Databases and Caches

Record database type, engine/version, instance or cluster, primary/replica topology, region, storage, connection limits, backup policy, replication mode, encryption, endpoints, and owner. Do not put passwords or connection strings containing secrets into the inventory list.

For databases, identify:

- Which data and business flows depend on the database.
- Backup mechanisms, point-in-time recovery, and measured restore duration.
- Replication lag, failover mode, consistency, and primary failback capability.
- Connection limits, storage growth, IOPS, and alert thresholds.
- Schema migration procedures, compatibility checks, and rollback handling.
- Access permissions, auditing, encryption, and key rotation.

Caches can be rebuilt from an authoritative source, yet can heavily impact database load if lost. Document TTL, eviction policy, topology, persistence if enabled, memory limits, cache warming approaches, and load-shedding plans when the cache is unavailable.

### 4.3. Backups and Recovery Copies

Backups must be inventoried as distinct resources with their own owner and lifecycle. Record protected data, backup schedule, retention, location, encryption keys, access permissions, latest status, and restore test results. Distinguish a successful backup job from a copy verified to be restorable.

Verify whether copies reside in an independent failure domain, whether production administrative accounts can delete the copies, whether encryption keys are available in a DR scenario, and whether recovery procedures can run when the primary control plane is disrupted. Link to RTO/RPO targets and recovery test results.

## 5. Inventorying Platform Services

### 5.1. Networking and Name Resolution

List VPC/VNets, subnets, route tables, NAT gateways, firewalls, security groups, load balancers, ingress, DNS zones, private endpoints, VPNs, or hybrid connections. Record regions, CIDRs, permitted flows, owners, dependencies, and redundancy mechanisms.

Check DNS records, TTLs, health checks, certificate bindings, route failover, and connection limits. A service may have plenty of replicas yet still be unreachable if DNS, routing, a firewall, or a load balancer is a single point of failure.

### 5.2. IAM, Secrets, and Key Management

Inventory identity providers, roles, service accounts, workload identities, policies, secrets managers, KMS, and certificate managers. Record owners, scope of application, provisioning methods, lifetimes, rotation procedures, and revocation processes. For certificates, track issuer, subject/SAN, usage locations, expiration date, and renewal mechanisms.

Do not store secret values in the inventory. Record only the secret identifier or path to the protected vault, owner, purpose, consuming applications, and access process. Verify that the service can retrieve secrets in the DR environment or after a region failover.

### 5.3. Orchestration Platforms and Integration Services

Inventory API gateways, service meshes, ingress controllers, schedulers, message brokers, event streaming platforms, registries, config services, and critical operators. Record versions, topology, quotas, retention, retries, dead-letter queues, TLS, auth, owners, and dashboards.

For message brokers, in addition to node count, check replication factor, partitions, consumer lag, retention, and backlog handling capacity. For API gateways, document routes, rate limits, auth policies, timeouts, and traffic shifting mechanisms. For service meshes, identify control plane, data plane, certificate rotation, and behavior when the control plane is unavailable.

### 5.4. Observability and Operations Platforms

Record sources of metrics, logs, traces, alert routing, dashboards, synthetic checks, incident management, status pages, and ticketing systems. Determine whether the service remains observable if one monitoring platform fails, how long logs are retained, who has read access, and whether sensitive data is masked or redacted appropriately.

For alerting, check rules, thresholds, recipients, escalation paths, and runbook links. An alert that exists in the system without routing to an on-call responder is not a complete operational capability.

### 5.5. CI/CD, Artifacts, and IaC

Inventory repositories, build runners, deployment pipelines, artifact registries, IaC repositories, state backends, and deployment controllers. Record access permissions, branch protections or approvals, artifact sources, rollback procedures, and responsible owners.

During recovery situations, these tools can become critical dependencies. Know how to deploy when primary CI/CD is down, how to retrieve signed or verified artifacts, how to restore IaC state, and how to avoid unintentionally overwriting resources.

## 6. Inventory Data Model and Authoritative Sources

### 6.1. Combining Automated Discovery with Owner Confirmation

No single data source typically holds both technical state and business context. Combine multiple sources:

| Source | Data typically provided | Items needing additional confirmation |
|---|---|---|
| Cloud inventory/API | Resource ID, type, region, state, tags, and cloud configuration | Service mapping, actual owner, criticality, and purpose |
| Kubernetes API | Cluster, namespace, workload, pods, nodes, and volume claims | Service owner, business flows, platform quotas, and off-cluster dependencies |
| IaC repository | Desired configuration, modules, versions, and resource relationships | Drift from actual state, resources created outside IaC, and apply status |
| CMDB/service catalog | Service relationships, owners, lifecycle, and classification | Data freshness and discovery accuracy |
| Monitoring/observability | Resource utilization, errors, latency, state, and alerts | Relationship between metrics and service ID, data retention period |
| Cost/billing systems | Cost, consumption, and trends | Owner, purpose, criticality, and technical configuration |

The discovery process should periodically synchronize actual resource lists from APIs or platforms, then reconcile them against the service catalog and IaC to find untagged, unowned, unmanaged-by-IaC, or unexpected resources.

### 6.2. Service-to-Resource Relationship Model

A service profile can link to many resources; a platform resource can serve many services. The model should represent a many-to-many relationship rather than assuming each resource belongs to a single application.

Example relationship:

```text
Service: order-api
  -> Compute: order-api deployment
       -> Kubernetes cluster: prod-cluster-a
       -> Node pool: general-pool
  -> Storage: orders-db
       -> Backup policy: orders-db-daily-pitr
       -> KMS key: data-key-orders
  -> Platform services:
       -> DNS zone: internal.example
       -> Identity provider: workload-identity
       -> Message broker: order-events
       -> Observability: metrics/logs/traces
```

This is a structural relationship example, not a live inventory. When a shared platform experiences an incident, this relationship helps identify affected services and determine notification order.

### 6.3. Distinguishing Desired State and Actual State

Desired state is the intended configuration described in IaC, manifests, or configuration management systems. Actual state is the resources currently existing and running on the platform. The two states can diverge due to manual operations, drift, unconverged controllers, emergency changes, or deployment failures.

The inventory should enable detecting discrepancies and recording how they are handled. Do not automatically delete a resource just because it is absent from IaC without verifying that it was not created by another process or actively used by a service.

### 6.4. Sample Inventory Record

The YAML example below illustrates fields that a resource record should contain. Field names can be adapted to the CMDB or service catalog in use.

```yaml
resource:
  id: <provider-resource-id>
  name: <resource-name>
  type: <compute|storage|network|platform-service>
  provider: <provider-or-platform>
  account_project: <account-or-project>
  region: <region>
  zone: <zone-or-not-applicable>
  environment: <dev|test|staging|production|dr>
  service_ids:
    - <service-id>

ownership:
  service_owner: <service-owner>
  technical_owner: <platform-or-resource-owner>
  support_path: <support-link>

configuration:
  managed_by: <terraform|helm|operator|manual>
  source_of_truth: <configuration-link>
  version: <version-or-revision>
  capacity: <capacity-description>
  dependencies:
    - <resource-or-service-id>

operations:
  lifecycle_state: <active|maintenance|retiring|retired>
  criticality: <organization-defined-tier>
  monitoring: <dashboard-link>
  alerts: <alert-catalog-link>
  runbook: <runbook-link>
  backup_or_recovery: <procedure-link-or-not-applicable>

governance:
  data_classification: <classification-or-not-applicable>
  last_discovered_at: <timestamp>
  last_owner_verified_at: <timestamp>
  change_reference: <change-or-commit-id>
```

Do not populate real records with assumed values. Unverified fields must be clearly flagged and assigned to the owner for resolution. Never store passwords, tokens, private keys, or credentialed connection strings in the inventory.

## 7. Environment Checks and Consistency

### 7.1. Purpose of Each Environment

Each environment must have a clear purpose and appropriate access boundaries. Development supports development work; test supports testing; staging or pre-production simulates production for pre-release verification; production serves real users; DR is the recovery environment or region under the business continuity strategy.

Not every organization needs all of the environments above. What matters is documenting which environments exist, who uses them, what data is permitted in them, and what differences may affect test results.

### 7.2. Comparing Staging and Production

Staging should match production in characteristics that affect behavior and risk: runtime version, application configuration, topology, network policies, identity mechanisms, storage classes, deployment methods, observability, and critical dependencies. It does not need identical resource scale, but all differences must be documented and assessed for impact.

For example, staging with a single replica while production runs across multiple zones may fail to catch load distribution or failover issues. Staging with a smaller database may not expose connection pool limits or migration duration. Test results must explicitly state extrapolation limits.

### 7.3. Isolation and Data Protection Across Environments

Verify that accounts, networks, secrets, keys, databases, and access permissions are properly separated. Production data used for testing must comply with data protection, masking, or de-identification policies. Staging accounts must not have write access to production databases except in approved, strictly controlled circumstances.

Endpoints, webhooks, queues, and scheduled jobs must be checked so test environments do not accidentally send real transactions or notifications. Records must indicate which integrations are simulated and which are live.

### 7.4. Configuration and Drift Management

Define how configuration is managed per environment, how secrets are injected, configuration precedence rules, and controlled change procedures. Use IaC or configuration management to reduce manual discrepancies. Periodically compare desired state against actual state and investigate drift.

Drift does not always require immediate automatic remediation. An emergency change may have been made to restore service; record the change reference, assess risk, and reconcile configuration back to the managed source once the incident stabilizes.

## 8. Evaluating Capacity, Quotas, and Scalability

### 8.1. Checking Capacity at Every Layer

Overall capacity is constrained by the weakest layer in the path. Review CPU, memory, disk, IOPS, throughput, networking, connection pools, database limits, queue partitions, API rate limits, cloud quotas, and platform concurrency.

The inventory should link actual utilization figures to provisioned configurations. A node may have 16 vCPUs while the workload has a much lower CPU limit; a database may have ample storage capacity but insufficient IOPS; a function may have high concurrency while an external dependency limits requests per second.

### 8.2. Checking Autoscaling and Limits

Clearly document scaling triggers based on CPU, memory, queue depth, request rate, or business metrics. Check min/max replicas, cooldown periods, scale-up/scale-down behavior, quotas, and resource provisioning time. Autoscaling will not help if quotas are exhausted or provisioning takes longer than the service can absorb load.

For stateful workloads, evaluate how scaling affects partitions, replicas, volumes, quorum, and data. Horizontal scaling should not be applied mechanically to stateful components.

### 8.3. Availability Zones and Fault Domains

Record the region, zone, rack, or failure domain of compute, storage, and networking. Check whether critical components are sufficiently distributed independently or still share a single gateway, DNS, KMS, or control plane. Assess remaining capacity upon losing a zone, not just capacity when all zones are healthy.

If the DR strategy uses another region, the inventory must reflect standby resources, allocated or confirmed quotas, synchronized data, and dependencies outside the primary region.

## 9. Security and Resource Lifecycle Governance

### 9.1. Access Control

Each resource needs a clear permission model: who can read, modify, delete, and perform privileged actions. Prefer roles or workload identities over long-lived credentials; separate production and non-production permissions; require approvals and audit logs for sensitive operations.

Check for unused accounts, overly broad roles, unrotated secrets, expiring certificates, and unintended public exposure. Track findings in a tracking system with an owner and due date.

### 9.2. Patching and Versions

The inventory should help identify resources running end-of-support operating systems, runtimes, Kubernetes versions, database engines, or add-ons. Record current version, target version, owner, priority, and upgrade procedure. For stateful components, evaluate compatibility, backups, and rollback plans.

### 9.3. Retiring and Deleting Resources

Unused resources still incur cost and security risk. The retirement process must verify the owner, consumers, data to retain, dependencies, retention, backups, access permissions, and deletion impact. After decommissioning, revoke credentials, delete or archive data per policy, release DNS/network resources, and update the inventory.

Do not delete a resource merely because no traffic appears over a short period. It might be a DR resource, a periodic job, or a component active only during peak seasons. Confirm with the owner and verify purpose before executing destructive actions.

## 10. Process for Inventorying and Maintaining the Inventory

### Step 1: Identify the Service and Data Sources

Select the service ID, environment, account/project, and resource scope. Identify which data each API or discovery tool, IaC repository, CMDB, Kubernetes API, and observability system will provide.

### Step 2: Collect Actual Resources

Query platform sources to retrieve resource lists, identifiers, states, regions, configurations, and tags. Record the discovery timestamp and query source. For resources that cannot be automatically discovered, require owners to declare and verify them.

### Step 3: Map Resources to Services

Use service IDs, tags, namespaces, accounts, repositories, deployment metadata, or dependency relationships to link resources to services. Flag resources with unknown owners or unknown purposes for investigation.

### Step 4: Reconcile Desired State and Actual State

Compare the inventory against IaC, manifests, and the service catalog. Detect unmanaged resources, drifted configurations, missing tags, non-existent resources, or stale catalog data. Verify before remediating or deleting.

### Step 5: Verify Operational Readiness

For each critical resource, confirm owner, dashboards, alerts, runbook, access permissions, backup/restore, and limits. Validate environment, topology, and capacity against service requirements.

### Step 6: Record Findings and Actions

Each finding needs a description, impact, priority, evidence, owner, due date, and mitigation. For example: a production database lacks a restore test; a bucket containing sensitive data lacks the proper policy; a standby node pool lacks enough quota to survive a zone failure.

### Step 7: Publish and Maintain

Publish the inventory to a shared, access-controlled source. Synchronize automatically on a schedule and trigger updates upon deployments, scaling, region moves, or retirements. Service owners are responsible for confirming service relationships; platform owners are responsible for the accuracy of technical information within their management scope.

## 11. Using the Inventory in Operational Readiness Reviews

The inventory is an input to ORR. Reviewers use it to establish scope, dependencies, and the evidence that must be inspected. A complete list of resources does not by itself prove readiness; each capability must be verified with appropriate configurations, metrics, tests, or exercises.

| ORR Category | Questions to verify | Reference evidence |
|---|---|---|
| Compute | Are there enough resources and fault tolerance if a node/zone is lost? | Instance/node inventory, utilization, autoscaling config, load tests |
| Storage | Where does data reside, is capacity sufficient, and can it be restored? | Volume/bucket/database inventory, backup policy, restore tests |
| Network | Are required flows properly opened and are redundant paths present? | Network diagram, firewall/route config, DNS/LB health checks |
| Platform | Do shared services have owners, quotas, and runbooks? | Platform service catalog, versions, quotas, alerts, and runbooks |
| Environment | Does staging represent production risk behaviors? | Environment comparison, configuration diff, test reports |
| Security | Are permissions, secrets, keys, and data protected? | IAM review, secret inventory, encryption policy, audit evidence |
| Operations | Can on-call responders observe and operate the resources? | Dashboards, alert routing tests, access checks, exercise records |
| Lifecycle | Are there unowned or end-of-support resources? | Discovery reports, ownership reviews, patch/lifecycle reports |

Reviewers should pick a critical business flow and trace every resource from entry point through data and integrations, then select several components for failure drills such as node loss, database failover, DNS failure, or queue backlog. This tests both the completeness of the inventory and its usability in real scenarios.

## 12. Illustrative Example: Infrastructure Inventory for Order API

Suppose Order API runs on Kubernetes, stores orders in a managed relational database, and emits events to a message broker. The service also uses object storage for invoices, an identity provider for workload identity, KMS for encryption, and a metrics/logs platform for observability.

**Compute:** the inventory records the production cluster, node pool, namespace, deployment, image digest, replica count, resource requests/limits, topology spread, and autoscaling bounds. The workload owner is the Order team; the cluster and node pool owner is the Platform team. ORR checks capacity upon losing a zone and verifies alerts for CPU throttling, memory pressure, and pod restarts.

**Storage:** the database inventory records engine/version, primary/replica, storage, connection limit, backup policy, replication lag, and dashboard. Object storage records bucket, region, encryption, retention, and access policy. Backups are treated as separate resources with an owner, storage location, and restore test results. ORR requires checking data restoration and reconciling order state with emitted events.

**Platform services:** the inventory links DNS, load balancer, ingress, identity provider, KMS, message broker, registry, secrets manager, and observability. Each component has an owner, support channel, limits, and runbook. When the broker has an incident, operations knows how to check consumer lag, inspect the dead-letter queue, and escalate to the platform-owning team.

**Environment:** staging uses the same database engine type, ingress, identity flow, and broker policy as production, but with smaller capacity. Differences are documented; load tests and restore tests are not interpreted as production-scale evidence without a basis for extrapolation.

**ORR findings:** the inventory uncovered that a production node pool lacked sufficient quota to replace nodes in the event of a zone loss. The Platform team was assigned ownership and a due date to confirm quota. A bucket near-capacity alert lacked routing to an on-call responder; this is an operational finding even though the bucket was already listed. These two examples show that inventorying creates value only when used to find and close gaps.

## 13. Common Mistakes

**Inventorying only compute resources.** Services also depend on networking, storage, IAM, DNS, queues, KMS, monitoring, and deployment tools. Trace business flows to find non-application dependencies.

**Relying solely on IaC.** IaC represents desired configuration, but may miss manually created resources or resources managed by other platforms. Reconcile against actual state.

**Relying solely on cloud discovery.** Platform APIs know resource types and states, but not business purpose, actual owner, or critical flows. Map against the service catalog and get owner confirmation.

**Omitting shared relationships.** A shared database, cluster, or DNS can affect multiple services. Document consumption relationships and platform owners to assess blast radius.

**Inconsistent tags.** Multiple values for the same environment or team break reporting and automation. Establish a tag schema, canonical values, and compliance checks.

**Not distinguishing staging from production.** Differences in topology, quotas, data, or policies can make tests non-representative. Document gaps and impacts.

**Treating resource existence as sufficient capacity.** Having standby nodes does not mean having the quota, networking, storage, and data to recover. Test scenarios involving zone or critical component loss.

**Skipping lifecycle and owner checks.** Unowned resources can miss patches, alerts, or certificate renewals. Detect orphan resources and assign remediation.

**Deleting resources based on a single signal.** Low-activity resources may serve DR or periodic tasks. Confirm owner, dependencies, data, and retention before retiring.

## 14. Pre-ORR Inventory Checklist

### Scope and Ownership

- [ ] Clear service ID, environment, and service boundaries exist.
- [ ] Critical compute, storage, network, and platform services are identified.
- [ ] Each resource has an identifier, purpose, environment, and owner.
- [ ] Shared resources document consumption relationships and platform owners.
- [ ] Tags and metadata follow standard conventions.

### Configuration and Capacity

- [ ] Region/zone, topology, and fault domain information is recorded.
- [ ] CPU, memory, disk, IOPS, network, and quota configurations are appropriate.
- [ ] Autoscaling and limits are defined, with alerts when approaching ceilings.
- [ ] Databases, queues, object storage, and backups have required operational details.
- [ ] Version, patching, runtime, and support lifecycle checks are performed.

### Environment and Security

- [ ] Differences between staging and production are documented and evaluated.
- [ ] Access permissions, secrets, certificates, and encryption keys have owners.
- [ ] Data is classified, protected, and retained as required.
- [ ] Desired state and actual state are reconciled; drift has a handling process.
- [ ] Unused resources are verified before retirement.

### Operational Evidence

- [ ] The inventory includes data sources, discovery timestamps, and owner verification timestamps.
- [ ] Dashboards, alerts, and runbooks link to the right resources.
- [ ] Backup/restore and recovery topology have appropriate evidence.
- [ ] Scenario-based capacity, quota, and fault-tolerance reports exist.
- [ ] Open findings have owners, priorities, due dates, and mitigations.
- [ ] Service owners and receiving teams can use the inventory to trace business flows.

## 15. Sustaining Inventory as an Operational Capability

The inventory must be updated on events and checked periodically. Key events include resource creation or deletion, ownership changes, region expansions, database engine changes, quota changes, added dependencies, cluster upgrades, security policy changes, and service handovers.

Automate discovery, tag normalization, required-field validation, unowned resource detection, link verification, and desired-vs-actual state comparison. Automation must include exception handling and verification before actions that could affect production. Do not automatically delete or modify resources based solely on an unconfirmed discovery result.

The service owner is responsible for the completeness of service relationships and criticality. The platform owner is responsible for the configuration, state, and lifecycle of platform-owned resources. Operations uses the inventory to prepare on-call shifts, monitor alerts, and handle incidents. ORR reviewers inspect evidence and record gaps.

When the inventory accurately reflects actual resources, identifies owners and dependencies, and links to configurations, monitoring, and runbooks, teams can assess blast radius and prepare response plans before release. This is the foundation for safe service handover and maintaining operability as systems continue to evolve.
