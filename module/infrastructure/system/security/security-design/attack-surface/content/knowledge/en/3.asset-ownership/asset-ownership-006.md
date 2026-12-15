# Cloud Resource: Inventorying Cloud Resources and Identifying Ownership

A **cloud resource** is a resource created, configured, or operated on a cloud computing platform. It can be a virtual machine, container, Kubernetes cluster, database, object storage, virtual network, load balancer, serverless function, encryption key, service account, IAM policy, or other management component. Each resource can store data, process requests, create connections, or grant permissions to other resources, and therefore can contribute to forming the attack surface.

Cloud resource inventorying is the process of discovering, identifying, classifying, and maintaining information about cloud resources within the scope managed by the organization. The goal is not merely counting virtual machines or listing running services. A useful catalog must tell you which resources exist, what purpose they serve, what data they hold or process, where they can be reached from, which components they depend on, and who is responsible for managing them.

In attack surface management, the **asset owner** is the team or individual accountable for the resource's usage purpose, configuration, risk, and remediation of issues. The resource creator is not necessarily the long-term owner. Without a clear owner, the organization may miss alerts, fail to evaluate necessity, or not know who holds authority to modify or decommission the resource.

## 1. Why inventory cloud resources?

The cloud enables rapid creation and destruction of resources via console, API, CLI, pipelines, or infrastructure as code. A team can deploy many resources in minutes; test resources may be forgotten after a project ends; a new service may automatically generate logs, snapshots, roles, or auxiliary endpoints. Consequently, a one-time manual list quickly ceases to reflect reality.

An inventory with clear ownership helps the organization:

- **Know the protected scope:** identify accounts, subscriptions, projects, regions, services, and resources under management.
- **Find exposure points:** detect public endpoints, management ports, open storage, broadly accessible databases, or unneeded services.
- **Understand permissions and data:** connect resources to identities, IAM policies, secrets, encryption keys, and the types of data they process.
- **Analyze dependencies:** know which database a workload connects to, which role it uses, where it pulls artifacts from, and which pipeline manages it.
- **Assign remediation accountability:** route findings to the right team, track deadlines, and verify outcomes.
- **Track changes:** spot new resources, configuration changes, forgotten resources, or changes introducing new attack paths.

An unidentified resource cannot be fully assessed. Conversely, having a resource listed in the catalog does not prove it is secure. The catalog is the foundation for linking evidence, controls, and accountability.

## 2. Scope of cloud resources to identify

Inventory scope should cover both running resources and resources capable of impacting the cloud environment. Do not limit scope to servers or services with IP addresses.

| Resource category | Examples | Points to note when inventorying |
|---|---|---|
| Compute | Virtual machine, autoscaling group, container, Kubernetes node, serverless function | Images, patches, open ports, workload identity, execution permissions |
| Storage and data | Object storage, block volume, file share, database, data warehouse, snapshot, backup | Data classification, access permissions, encryption, sharing, and retention |
| Networking | VPC/VNet, subnet, route table, security group, firewall, NAT, peering, load balancer | Ingress, egress, cross-region connectivity, and management paths |
| Identity and security | User, group, role, service principal, managed identity, policy, key, secret, certificate | Effective permissions, trust relationships, expiration, and revocability |
| Applications and integration | API gateway, queue, event bus, webhook, function trigger, SaaS connector | Invocation sources, authentication, exchanged data, and trust limits |
| Governance and observability | Logging workspace, monitoring, audit trail, backup vault, configuration service | Coverage, log modification permissions, retention, and recoverability |
| Deployment and supply chain | CI/CD runner, registry, artifact repository, deployment service, IaC state | Who can edit, deployment identities, artifact sources, and pipeline secrets |
| Management resources | Cloud account, subscription, project, organization, folder, policy boundary | High-level owners, environment separation, and inherited policies |

Depending on the platform, the same concept may have different names. For example, a high-level management boundary may be an account, subscription, or project. When building a multi-cloud catalog, standardize common concepts while retaining native provider resource types and identifiers to avoid losing fidelity.

### 2.1. Running resources and inactive resources

Resources not in a "running" state can still matter. Snapshots, images, backups, disks, DNS records, encryption keys, roles, policies, registries, and network configs can still contain data or permit access. Stopped resources can be restarted; forgotten resources may hold sensitive data or retain access privileges.

Therefore, inventory based on existence and potential impact, not solely current runtime state. Statuses such as `stopped`, `disabled`, `detached`, or `unused` must be recorded and verified with the owner before deciding to retain, modify, or remove.

### 2.2. Ephemeral and autoscaling resources

Autoscaling, container orchestration, serverless, and preview environments can create or delete resources continuously. Relying only on point-in-time snapshots risks missing short-lived workloads or failing to link instances back to parent services.

For dynamic resources, store relationships to the workload, deployment, autoscaling group, cluster, namespace, service, or template that created them. Aggregate by resource group while retaining traceability to specific instances during investigations. Resource creation, modification, and deletion events help fill gaps between scheduled scans.

## 3. Discovery sources and resource reconciliation

No single source always captures all resources completely. Combine sources serving different purposes and record the origin of each record.

### 3.1. Cloud inventory APIs and management services

Cloud providers typically offer APIs or inventory/configuration services to list resources by account, subscription, project, and region. This is a primary source for querying identifiers, resource types, statuses, configurations, and partial relationships. Confirm that the inventory account's read permissions cover the full scope, including less-used regions or services.

In multi-account organizations, use an approved centralized access mechanism for collection. Do not assume an admin account in one project can see all organizational resources. Exceptions for regions, partitions, tenants, or specialized services must be documented.

### 3.2. Infrastructure as Code and deployment configs

Terraform, CloudFormation, Bicep, Pulumi, or similar tools describe intended resources and help identify the team responsible for deployment. However, infrastructure code is not a complete catalog of live state: resources may be created manually, modified outside pipelines, generated by managed services, or predate IaC adoption.

Reconcile declarative configs against live inventory to detect drift, unmanaged resources, and declared resources that no longer exist. IaC state can also hold sensitive info or resource identifiers, so protect its access and storage.

### 3.3. Operational and security sources

Additional sources include CMDBs, application catalogs, ticketing systems, CI/CD pipelines, registries, DNS, certificate inventories, IAM systems, monitoring tools, audit logs, CSPMs, and workload detection tools. Each source views a different angle: DNS reveals domains, IAM reveals permission relationships, pipelines reveal deployment paths, and audit logs reveal who created or altered a resource.

Reconciling sources helps uncover unowned resources, out-of-band provisioning, domains pointing to stale endpoints, or roles no longer tied to any application. When data conflicts, preserve observation timestamps and sources for verification rather than silently overwriting a value.

### 3.4. Active observation and scoped verification

Network scanning, endpoint querying, and active configuration checks can supplement reachability information. These activities must adhere to approved scope and authorization. External observations do not replace control-plane inventories because they cannot fully observe internal resources, private resources, or effective permissions.

Prioritize APIs and config sources with appropriate read access; use active checks to verify specific hypotheses. Record methodology, timestamps, scope, and result limitations so readers do not mistake a single scan for proof of full cloud coverage.

## 4. Identifying and normalizing resource records

A multi-source catalog must avoid representing one resource as multiple records or mistakenly merging two distinct resources. Display names are usually insufficient as identifiers because names can collide or change.

Use the provider's stable identifier combined with the containing scope. A standard identifier can include:

- Cloud provider.
- Organization, account, subscription, or project.
- Region or location if the resource is regionally scoped.
- Resource type.
- Provider-native Resource ID.
- Display name and aliases to aid search.

For example, `orders-db` may be a display name across multiple environments. The identifier must distinguish the production database in the production account from the test database in the QA account. Do not use short names as unique keys in the catalog.

### 4.1. Core information fields

| Field | Purpose |
|---|---|
| Resource ID | Unique identifier within the provider scope |
| Provider and scope | Identifies cloud, organization, account/project, and region |
| Resource type | Categorizes compute, data, network, IAM, application, or governance |
| Display name | Human-readable name, not used as unique ID |
| Environment | Production, staging, test, development, sandbox, or shared |
| Owner team | Primary accountable team and operational contact channel |
| Business service | Business service or capability supported by the resource |
| Data classification | Type of data stored or processed by the resource |
| Exposure | Public, private, network-restricted, or identity-restricted |
| Effective access | Identities and permissions capable of acting on the resource |
| Dependencies | Related resources, services, and pipelines |
| Lifecycle state | Active, paused, experimental, deprecated, or pending deletion |
| Source and observed time | Discovery source and latest observation timestamp |
| Review date | When the owner last reconfirmed information |

Not every resource type populates every field. You can mark `unknown`, `not-applicable`, or `pending-review`, but distinguish these states clearly. Leaving a field blank fails to tell whether information does not apply or has not been collected yet.

### 4.2. Tags and labels

Tags or labels attach metadata to resources for search, cost allocation, automation, and lifecycle management. A common tag set might include:

```yaml
environment: production
owner_team: payments
service: order-processing
cost_center: CC-042
data_classification: confidential
managed_by: terraform
criticality: high
```

Field names and values need shared conventions, such as lowercase, allowed value lists, and inheritance rules for auto-created resources. Avoid putting sensitive info like personal emails, customer data, or secrets into tags because metadata can be exposed more broadly than expected.

Tags are management signals, not authorization mechanisms. A resource tagged `environment=development` can still hold production permissions; a bucket tagged `confidential` can still be configured as public. Cross-check tags against actual permissions, configs, and behavior.

## 5. Identifying owners and accountability

An owner must be a contact capable of deciding purpose, accepting or remediating risk, maintaining configuration, and coordinating during incidents. Creator names or deployment accounts help trace origin but are insufficient for long-term accountability.

A simple accountability model can include:

- **Owner team:** accountable for business purpose, criticality, data, and remediation of findings.
- **Platform / cloud operations:** manages platform, config standards, connectivity, operational capacity, and technical support.
- **Security:** defines security requirements, advises on controls, evaluates findings, and verifies mitigations.
- **Data owner:** decides classification, usage purpose, access rights, and data retention requirements.
- **Service manager:** coordinates service levels, changes, dependencies, and retirement plans.

One team can hold multiple roles, but the catalog must show who is ultimately accountable for each decision. For shared resources, specify the primary owner and dependent teams; avoid assigning generic accountability to "IT" or "Cloud Team."

### 5.1. When no owner is found yet

A resource without an owner is an actionable finding. Trace creator, tags, repositories, pipelines, DNS, access logs, network connections, service names, or related tickets to locate the using team. These signals only suggest a candidate owner; confirmation by an authorized party is required.

While verifying, mark the resource as `owner-pending`, assign a coordinator to track ownership lookup, and set a deadline. If the resource has high exposure or holds critical data, prioritize reviewing controls and reducing risk while identifying the owner. Do not delete a resource solely because no one has claimed responsibility yet.

### 5.2. Ownership confirmation workflow

A practical workflow can include:

1. Create a record when the resource is first discovered.
2. Derive candidate owner from metadata, IaC, pipelines, related services, and creation history.
3. Send a confirmation request to the proposed team per internal workflows.
4. Owner confirms purpose, environment, data, criticality, and support contacts.
5. Record confirmation date and next review cycle.
6. When owners change, update the accountable party and check related permissions, tickets, alerts, and operational workflows.

Ownership should be reconfirmed during service handovers, team reorganizations, purpose changes, or when a resource stops behaving as expected.

## 6. Connecting resources to dependencies and attack paths

A catalog listing isolated resources is insufficient to understand the attack surface. A cloud resource usually has many relationships: a workload assumes a role, the role reads a bucket, an app calls a database, a public load balancer forwards requests to a service, a pipeline deploys an image to a cluster, or backups replicate to another account.

Model meaningful relationships:

- **Runs on:** which VM, container, cluster, or serverless function an application runs on.
- **Connects to:** which database, queue, API, or network a resource communicates with.
- **Reads / writes:** which data stores a resource reads or writes.
- **Assumes / grants:** which role a workload uses; what permissions the role can grant or pass.
- **Exposed through:** via which DNS, CDN, gateway, or load balancer a resource is exposed.
- **Managed by:** through which repository, pipeline, or tool a resource is created and modified.
- **Backed up to:** where backups reside and who can access them.
- **Owned by / supports:** which team owns it and which business service depends on it.

Relationship graphs prompt questions about lateral blast radius. If a VM has permission to read storage holding customer exports, evaluating the VM must also examine the role and storage. If a pipeline can deploy many workloads, the pipeline can be a critical asset even without serving end users directly.

```mermaid
flowchart LR
    DNS[DNS / Public endpoint] --> LB[Load balancer]
    LB --> APP[Application workload]
    APP --> ROLE[Workload identity / IAM role]
    ROLE --> DB[(Database)]
    ROLE --> STORE[(Object storage)]
    PIPE[CI/CD pipeline] --> REG[Container registry]
    REG --> APP
    OWNER[Owner team] -. accountable for .-> APP
    OWNER -. accountable for .-> PIPE
    LOG[Audit and monitoring] -. observes .-> APP
    LOG -. observes .-> ROLE
```

This diagram is a general example. When mapping real environments, distinguish verified relationships from inferred ones, and record evidence sources and observation timestamps. Do not assume two resources sharing a tag necessarily have a dependency relationship.

### 6.1. From relationships to risk evaluation

An attack path often combines multiple conditions. For example:

1. A workload endpoint is exposed publicly unexpectedly.
2. The workload uses a role permitted to read multiple storage areas.
3. One storage area holds sensitive data exports.
4. Access logs are insufficient to detect anomalous reads.

Each resource along the path may have a different owner. Relationship maps identify which teams must coordinate and which controls can break or constrain the path. When reporting, state conditions and evidence clearly; do not claim exploitability based solely on a single listed connection or permission.

## 7. Prioritizing resources for review

Not all resources can be reviewed simultaneously. Prioritize by criticality and potential impact based on:

- **Exposure:** does the resource have public endpoints, admin ports, cross-account sharing, or broad network access?
- **Data:** does the resource store or process sensitive, confidential, or business-critical data?
- **Permissions:** does the attached identity hold administrative privileges, broad access, or privilege escalation potential?
- **Blast radius:** does the resource connect across many services, accounts, environments, or trust boundaries?
- **Criticality:** could an incident disrupt services, cause financial loss, or trigger regulatory obligations?
- **Control status:** is the resource missing an owner, missing logs, drifting from baseline, or unpatched/outdated?

Low, Medium, and High tiers can be used for triage. Public storage holding sensitive data or a role with multi-account admin privileges typically warrants earlier review than an isolated test resource with no critical data and no outbound connectivity. However, conclusions must consider context, compensating controls, and actual evidence.

A prioritization table should include resource ID, owner, prioritization rationale, evidence, recommended action, assignee, and deadline. If the owner is unknown, assign a coordinator so findings are not dropped.

## 8. Resource lifecycle and drift detection

The inventory must track resources from request through retirement. A typical lifecycle includes:

1. **Request and approval:** define purpose, owner, environment, data, region, and connectivity needs.
2. **Creation:** use managed templates or IaC; apply tags and security baselines.
3. **Operations:** monitor configuration, permissions, exposure, patches, cost, logs, and changes.
4. **Review:** periodically confirm owner, purpose, dependencies, and ongoing need.
5. **Decommissioning:** verify dependencies, data retention, revoke permissions and secrets, and handle DNS, backups, and copies.
6. **Record closure:** store decommissioning evidence and update the catalog to avoid treating deleted resources as still active.

### 8.1. Detecting out-of-band changes

Drift is the difference between approved or declared state and actual state. For example, a security group opens an extra port, a bucket alters its sharing policy, a role receives a new permission, or a VM is created manually outside IaC. Drift may stem from legitimate undocumented changes, emergency actions, or misconfiguration.

When drift is detected, determine:

- What were the before and after values?
- When did the change occur, and via which identity or tool?
- Is there a corresponding ticket, pull request, or approval?
- Has the owner confirmed the purpose and impact?
- Should configuration be restored, declarative code updated, or a time-bound exception accepted?

Do not automatically overwrite every drift item without understanding its impact. A change may be an emergency fix or operational dependency; reconcile with the owner and change process before acting.

### 8.2. Orphaned and unneeded resources

An **orphaned resource** no longer has an owner or clear link to an active service. Examples include unattached VM disks, old snapshots, unused static IPs, load balancers with no backends, roles unused by any workload, or DNS records pointing to retired endpoints.

Orphaned resources can continue incurring costs, holding data, or creating access paths. Before removal, check consumers, dependencies, retention policies, recovery needs, and approval evidence. Deleting cloud resources can be irreversible, so follow organizational change management and data retention procedures.

## 9. Example cloud resource record

Suppose the payments team operates an order-processing workload in the cloud. The record below illustrates binding identifier, owner, data, reachability, and relationships. Values are hypothetical and do not represent a specific provider's configuration.

```yaml
resource:
  provider: example-cloud
  scope: account-prod-payments
  region: ap-southeast-1
  type: managed-database
  id: db-7f31a9
  display_name: orders-db-prod
  environment: production
ownership:
  owner_team: payments-platform
  business_service: order-processing
  contact_channel: payments-oncall
  last_confirmed: "2026-11-28"
data:
  classification: confidential
  contains: order-and-payment-reference
exposure:
  network: private-subnet
  public_endpoint: false
access:
  workload_identity: orders-service-role
  administrative_access: privileged-access-workflow
dependencies:
  - orders-api
  - backup-vault-prod
controls:
  encryption_at_rest: enabled
  audit_logging: enabled
  backup_policy: daily
lifecycle:
  state: active
  managed_by: infrastructure-as-code
inventory:
  source: cloud-resource-inventory-api
  observed_at: "2026-11-28T09:30:00Z"
  review_status: confirmed
```

From this record, an assessor knows which account and region the database belongs to, which team is accountable, how the data is classified, which workloads access it, and where backups reside. Fields such as `public_endpoint: false` or `encryption_at_rest: enabled` must be verified against actual configurations and platform evidence rather than blindly trusting creator-supplied values.

## 10. Automating inventory and data quality

In large cloud environments, automate collection from inventory APIs, audit events, IaC, and service management systems. Automation discovers new resources faster and reduces manual data entry, though owners must still confirm business purpose, data classification, and criticality.

A data processing workflow may include:

1. Collect records from each account, subscription, project, and region with approved read permissions.
2. Normalize provider, scope, resource type, ID, status, and timestamps.
3. Merge records based on stable identifiers; retain sources and observation history.
4. Enrich owner, service, environment, and data classification from tags, IaC, or CMDB.
5. Flag missing fields, conflicting data, new resources, and resources no longer appearing.
6. Send confirmation requests to owners or coordinators.
7. Route findings on exposure, broad permissions, and drift into remediation workflows with accountable assignees.

Catalog quality should be measured with concrete criteria:

- Percentage of critical resources with confirmed owners.
- Percentage of resources with environment and data classification.
- Percentage of in-scope accounts/projects/regions successfully collected.
- Time from resource creation to appearance in the catalog.
- Number of resources lacking owners or having conflicting metadata.
- Number of drift findings and time to resolution.
- Percentage of retired resources with fully closed records.

Metrics need clear denominators and scopes. "95% of resources have owners" lacks full meaning without defining which resources count as critical or if some accounts remain uninventoried.

## 11. Cloud resource inventory checklist

- [ ] Organizations, accounts, subscriptions, projects, and regions in scope are defined.
- [ ] The catalog covers compute, storage, network, IAM, applications, governance, and deployment components.
- [ ] Ephemeral resources, snapshots, backups, roles, and stopped resources are included.
- [ ] Records have stable identifiers, resource types, scopes, and discovery sources.
- [ ] Owner team, business service, environment, and criticality are recorded.
- [ ] Stored or processed data is classified.
- [ ] Reachability, identities, permissions, and dependencies are linked.
- [ ] Tags/labels follow conventions and are not treated as standalone security controls.
- [ ] Unowned resources have a coordinator and verification deadline.
- [ ] Inventory is reconciled with IaC, CMDB, IAM, pipelines, and audit logs.
- [ ] Drift, orphaned resources, and out-of-band changes are reviewed.
- [ ] Retired resources are checked for dependencies, data, permissions, and formal record closure.
- [ ] The catalog tracks observation timestamps and owner attestation cycles.
- [ ] Critical findings have evidence, assignees, and deadlines.

## Conclusion

Cloud resources encompass every cloud component that can store data, process requests, establish connections, or grant permissions. Effective inventorying requires combining multiple sources, assigning stable resource identifiers, recording ownership, and linking resources to data, identities, networks, and pipelines. When the catalog stays updated across the lifecycle, reconciles drift, and undergoes periodic confirmation, security teams can pinpoint exposure, trace attack paths through dependencies, and assign risks to the right teams.
