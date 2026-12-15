# Asset Lifecycle

Asset lifecycle is the process of managing an asset from proposal, creation, activation, modification, and deprecation through final revocation or disposal. In attack surface governance, this lifecycle tells an organization which assets exist, who is accountable, where assets can be accessed from, which systems they connect to, and when access points must be modified or removed.

Assets requiring management are not just servers or network devices. The scope also spans applications, APIs, cloud accounts, workloads, containers, databases, buckets, domains, certificates, service identities, CI/CD pipelines, SaaS integrations, and vendor resources affecting the system. Each asset type has its own lifecycle, yet all need clear identifiers, owners, statuses, evidence, and retirement workflows.

Recording assets only at deployment leaves organizations prone to missing operational changes or lingering components after a service shuts down. Lifecycle management sustains a trustworthy inventory, reduces orphaned assets, and ensures permissions, connections, data, and entry points are handled on time.

## 1. Why is the asset lifecycle critical to security?

The attack surface shifts across each stage of an asset. A new resource can create an entry point; a config change can expand reachability; a handover can drop ownership; and a retired service can leave behind endpoints, DNS records, secrets, or data copies.

Lifecycle management supports these goals:

- **Visibility into existing assets:** reconciling declared assets against live assets across cloud, networks, apps, and external services.
- **Binding accountability:** identifying who or which team owns purpose, configuration, data, and security finding remediation.
- **Pre-activation control:** evaluating exposure, identities, permissions, data, and dependencies before opening access points.
- **Tracking changes:** noticing when owners, locations, configurations, versions, or trust relationships change.
- **Verified revocation:** removing unneeded access points and permissions, handling data per policy, and retaining completion evidence.
- **Reducing orphaned asset risk:** uncovering resources lacking accountable owners yet still running or retaining access permissions.

An asset marked "retired" in a catalog has not necessarily vanished from the attack surface. Business status and technical state must be reconciled. For instance, an API may have been replaced while its old backend remains directly reachable; a VM may be powered off while its disks and snapshots still hold data; an employee may have left the team while a service account they created stays active.

## 2. Asset scope and identification

Before managing the lifecycle, an organization must agree on what constitutes an asset and the granularity needed for inventorying. Recording only one massive service can hide internal endpoints, identities, and data stores. Splitting every ephemeral instance into manual records makes the catalog hard to maintain.

Assets can be managed across linked levels:

| Asset level | Examples | What to track |
|---|---|---|
| Service or product | Order platform | Purpose, criticality, business owner, and operations team |
| Interface or component | API, web app, webhook, worker | Entry points, versions, exposure, auth, and dependencies |
| Deployment resource | VM, container, serverless function, cluster | Cloud account, region, config, image, status, and expiration |
| Data | Database, bucket, queue, snapshot | Data owner, classification, access flows, retention, and deletion |
| Identity and credential | User, service account, role, certificate | Principal, permissions, purpose, lifetime, and revocation method |
| Infrastructure and routing | DNS, IP, load balancer, firewall, ingress | Access scope, connection paths, rules, and dependencies |
| External assets | SaaS, partner APIs, managed services | Vendor, shared data, integration rights, and termination terms |

Each asset needs a stable identifier within management scope. Display names or IP addresses can change, so do not use them as unique identifiers. Combine platform IDs, accounts or tenants, resource types, and service links to reconcile across discovery runs.

Distinguish logical assets from physical instances or deployment resources. For example, an API service is a logical asset deployable as many constantly changing pods. The catalog can maintain a stable service record linked to platform-discovered instances. This preserves service-level accountability while retaining traceability to specific resources.

## 3. Stages of the asset lifecycle

A reference model has eight stages. Organizations can combine or split steps per their workflows, provided every state transition has an accountable owner and evidence.

| Stage | Key activities | Security questions |
|---|---|---|
| 1. Proposal | State need, purpose, users, and data | Is the asset needed? Who owns it? |
| 2. Design and approval | Choose architecture, classification, exposure, and controls | Are trust boundaries and risks evaluated? |
| 3. Creation and registration | Provision, configure, assign ID, and log in catalog | Does the resource match approved scope and baseline config? |
| 4. Verification and activation | Verify controls, owner, logging, and access points | Is it reachable only by intended parties and permissions? |
| 5. Operations | Monitor, patch, review permissions, and update records | Does live state remain appropriate? |
| 6. Change or handover | Alter config, upgrade, change owner or dependencies | Which attack paths does the change affect? |
| 7. Deprecation / retirement | Notify, migrate consumers, close entry points | Who still depends on it? What data requires retention? |
| 8. Revocation and end-of-life disposal | Delete or archive per policy, revoke rights, and verify | Are any endpoints, credentials, copies, or integrations left? |

### 3.1. Asset proposal

Every new asset should start with a request stating purpose and owner. At minimum, the request should cover:

- Business need and rationale for creating the asset.
- Intended business owner and technical owner.
- Environment, user scope, and deployment location.
- Data types processed or stored.
- Systems, vendors, and identities needing connections.
- Expected usage duration; temporary resources require an expiration timestamp.
- Criticality and consequences if disrupted or accessed without authorization.

Proposals do not require heavy approval workflows for every resource. Control depth can be risk-based, yet assets with public exposure, sensitive data, special privileges, or links to vital systems need closer review.

### 3.2. Design and approval

During design, define how the asset interacts with users, networks, identities, and data. Clarify:

- Which access points will open and who is permitted to connect.
- Authentication, authorization, and credential management mechanisms.
- Network boundaries and inbound/outbound data flows.
- Dependencies on internal services, SaaS, or vendors.
- Data classification, encryption, backup, retention, and deletion.
- Logging, monitoring, alerting, and investigative capabilities.
- Patching, update, backup, and recovery requirements.
- Retirement conditions and how resources will be revoked.

For high-impact changes, update the threat model or attack path assessment. An asset cannot be evaluated in isolation; understand which downstream systems it could reach if compromised.

### 3.3. Creation and registration

Upon provisioning, systems should assign identifiers and attach metadata immediately. For cloud and containers, use mandatory tags or labels such as service, owner, environment, data classification, cost center, creation source, and expiration date.

Validate live configuration against standard templates: network exposure, encryption, identity binding, logging, backups, secret handling, and software versions. If created via IaC or pipelines, link deployment source and config version into the record.

Assets appearing in the catalog only after deployment is not enough. Reconcile running resources continuously to detect out-of-band provisioning or missing metadata.

### 3.4. Verification and activation

Before opening to users or connecting to production, verify security requirements are met. For example:

- Access points open only to necessary sources.
- Authentication and authorization function accurately for intended roles.
- Service identities hold only least-privilege permissions.
- Data flows and dependencies match design.
- Secrets are not embedded in source code, images, or logs.
- Logging and alerting can detect critical activities.
- Owner and contact channels are recorded.
- Temporary assets have expiration limits and automated cleanup mechanisms.

Verification results should retain evidence such as config check outputs, deployment versions, approvals, or links to test reports. When a control fails, record an exception, risk acceptor, and remediation deadline.

### 3.5. Operations and periodic review

During operations, assets change through software updates, autoscaling, permission adjustments, vendor shifts, or incidents. Records must update from both change workflows and live data sources.

Routine activities include:

- Monitoring new assets, disappearing assets, and configuration changes.
- Reviewing exposure, network rules, IAM permissions, and unused identities.
- Managing patches, software versions, images, and dependencies.
- Rotating or revoking credentials, certificates, and keys.
- Tracking related vulnerabilities, misconfigurations, and alerts.
- Checking backups, retention, logging, and recoverability.
- Confirming owners and dependencies remain accurate.
- Reviewing assets per criticality and defined cadence.

Critical or high-exposure assets need continuous monitoring and more frequent reviews. Lower-risk resources can use longer cycles, provided change signals and explicit revocation conditions exist.

## 4. Changes and ownership handovers

Change is a normal part of the lifecycle. An asset may change version, address, cloud region, configuration, data, owner, or dependencies. These shifts can alter the attack surface even when the service name stays identical.

Each major change should record:

1. Asset and altered attributes.
2. Before and after states.
3. Initiating user or system.
4. Rationale, related request, and approval.
5. Affected systems, identities, data, and trust boundaries.
6. Post-change verification results.
7. Party responsible for updating the record.

When transferring ownership, confirm the incoming party has taken over operational accountability, alerts, vulnerabilities, access rights, vendor contracts, and lifecycle plans. Changing a team name in the catalog without handing over admin permissions and operational knowledge leaves an accountability gap.

If an owner leaves the organization or a team dissolves, reassign the asset or place it into a time-bound pending state. Critical assets must not operate indefinitely without an accountable party.

## 5. Lifecycle states and transition conditions

A clear state machine helps tools and operations teams understand where an asset stands in its lifecycle. For example:

| State | Meaning | Common transition conditions |
|---|---|---|
| Proposed | Being proposed | Purpose and proposed owner exist |
| Approved | Accepted | Required reviews and approvals completed |
| Provisioning | Being created | Identifier and metadata attached |
| Active | Serving operations | Pre-activation checks passed |
| Suspended | Paused | Reason, owner, and review deadline set |
| Deprecated | Discouraged for new use | Replacement plan exists and consumers notified |
| Retiring | Undergoing retirement | Dependencies, data, and permissions needing cleanup identified |
| Retired | Deprovisioned and entry points verified | Active routes, permissions, and connections revoked |
| Disposed | Resources and data handled per policy | Deletion, archival, or transfer evidence recorded |
| Unknown | Status or owner undetermined | Investigation and accountability assignment needed |

Do not transition an asset to Retired simply because recent logs show no requests. Confirm with the owner, consumers, and independent technical sources. Similarly, Disposed requires evidence suited to the asset type: cloud resources deleted, credentials revoked, data handled per retention, or hardware securely sanitized.

The Unknown state must be treated as an actionable finding, not a permanent holding bin. Assign an accountable person and verification deadline so unidentified assets do not linger forever.

## 6. Safe deprecation and revocation

End-of-life stages are often neglected because dev teams focus on replacement services. Yet many risks stem from leftover resources remaining after the primary function stops.

A decommissioning workflow should follow these steps:

1. **Confirm decision:** business and technical owners confirm rationale, timing, scope, and approver.
2. **Locate consumers and dependencies:** check logs, catalogs, integration agreements, webhooks, DNS, jobs, and calling services.
3. **Plan transition:** notify users, migrate data or traffic to replacements, and define exceptions and deadlines.
4. **Close access points:** disable routes, listeners, endpoints, ingress, or public access per plan.
5. **Revoke identities and credentials:** disable unneeded service accounts, tokens, keys, certificates, roles, and linked permissions.
6. **Handle data:** retain, transfer, anonymize, or delete per data classification, legal requirements, and retention policy.
7. **Decommission infrastructure and integrations:** delete or release compute, network rules, DNS records, load balancers, webhooks, SaaS links, and related resources.
8. **Handle copies:** review snapshots, images, artifacts, backups, and exports per policy; do not delete data required for archival obligations.
9. **Verify:** confirm endpoints are unreachable, credentials are invalid, and backends cannot be bypassed through old paths.
10. **Close record:** update status, save evidence, and record completion date and verifier.

Revocation must account for dependencies. Closing an API before migrating consumers can cause business outages. Deleting only a gateway route while the backend keeps a public IP or separate listener leaves the entry point open. Deleting a server while leaving credentials permitted to access a database leaves the attack path unclosed.

Backup data may need retention for legal or policy periods. During retention, enforce access controls, encryption, expiration dates, and recoverability. "Retired" does not automatically mean deleting every copy immediately.

## 7. Managing ephemeral and orphaned assets

Modern clouds, containers, and pipelines generate many short-lived assets. Examples include preview environments, ephemeral runners, containers, test databases, temporary access roles, and batch workloads. Monthly manual inventories miss them.

For ephemeral assets, attach expiration limits at creation. Use TTLs, expiration tags, leases, or automated cleanup policies. Prior to revocation, check whether the asset has a valid renewal or active dependencies. Renewals require an owner and reason.

An **orphaned asset** no longer has a clear owner or tie to a confirmed business purpose. Examples include:

- VMs, volumes, or snapshots no longer linked to an active service.
- Subdomains or certificates lingering after application deletion.
- Service accounts created by former staff that still hold permissions.
- Legacy API versions with no owner yet still receiving traffic.
- Buckets or databases holding data with no accountable team.
- SaaS integrations retaining tokens after contracts or projects ended.
- Legacy CI/CD runners or deploy keys still permitted to access code repos or cloud.

Upon finding an orphaned asset, verify criticality, data, exposure, and dependencies. Give high priority to assets that are public, hold sensitive data, carry special privileges, or reach vital systems. Unowned assets should not be auto-deleted if data loss or service disruption is possible; use a verification workflow with a resolution deadline.

## 8. Roles and responsibilities in the lifecycle

Lifecycle management requires coordination across business, engineering, security, data, and platform teams. Responsibilities can be assigned as follows:

| Role | Primary responsibility |
|---|---|
| Business owner | Confirms purpose, criticality, users, and keep-or-retire decisions |
| Technical owner | Maintains configuration, operations, record updates, and technical remediation |
| Data owner | Classifies data; sets usage rights, retention, and end-of-life handling requirements |
| Platform / cloud team | Provisions, standardizes, revokes infrastructure, and emits asset events |
| Security team | Defines control requirements, reviews risks, and verifies critical findings |
| Procurement / vendor manager | Manages contracts, integrations, vendor permissions, and termination terms |
| Asset registry owner | Maintains taxonomy, identifiers, data quality, and catalog reconciliation workflows |

One person or team can hold multiple roles. What matters is that every decision has an ultimately accountable person and every finding has an intake point. For critical assets, maintain both a primary owner and a backup channel to avoid single-person dependency.

## 9. Example: retiring an API while the backend stays reachable

A development team migrates client apps from API v1 to v2. Developer docs update and new clients call v2. The team marks v1 deprecated and deletes the old route from the API gateway. However, the v1 backend keeps running in the cluster with a separate ingress, and its old service account retains database read rights.

If workflows only checked gateway status, the team would conclude the API was retired. Full lifecycle management also checks:

- Logs and consumers to verify no apps or partners still call v1.
- Ingress and network policies to detect direct access paths to the backend.
- Service accounts, tokens, and roles attached to the v1 workload.
- Database permissions and data reachable by the backend.
- DNS, certificates, secrets, images, and legacy deployment pipelines.
- The accountable owner confirming revocation.

The team migrates remaining consumers to v2, closes the separate ingress, revokes the service account and database rights, handles secrets, and verifies the backend no longer receives requests via old paths. The asset record updates to `Retired` with test evidence saved.

This example shows that retiring an interface must handle all its dependencies and identities. Removing a URL from the catalog or gateway does not automatically end an asset's lifecycle.

## 10. Metrics for tracking lifecycle effectiveness

Metrics should reflect completeness, control strength, and asset handling speed:

- **Valid owner coverage:** active assets with confirmed owner and contact channel out of total active assets.
- **Inventory coverage:** percentage of assets discovered from technical sources reconciled against the catalog.
- **Metadata completeness rate:** assets holding identifier, environment, exposure, data classification, owner, and status.
- **Time from creation to registration:** lag between resource appearance and record creation or sync.
- **Orphaned asset resolution time:** from discovery to verification, owner assignment, or revocation.
- **On-time ephemeral expiration rate:** temporary assets revoked or validly renewed before or at expiration.
- **Verified revocation rate:** retired assets with evidence of closed entry points, revoked permissions, and handled data.
- **Residual asset count:** endpoints, credentials, DNS, snapshots, or integrations persisting after a service was declared retired.
- **Unrecorded change count:** discrepancies between actual state and the catalog or approved configs.

Break metrics down by asset type, environment, owner, and criticality. A high overall rate can mask critical production assets lacking an owner. Inspect sample records and real evidence rather than relying solely on aggregate numbers.

## 11. Asset lifecycle management checklist

When creating, operating, modifying, or retiring an asset, check:

- [ ] Does the asset have a stable identifier, type, purpose, and clear environment?
- [ ] Are business owner and technical owner confirmed?
- [ ] Are exposure, identities, permissions, data, and dependencies recorded?
- [ ] Was an appropriate risk assessment performed before activation?
- [ ] Does actual configuration match design and approved baselines?
- [ ] Does the asset include an evidence source and discovery/update timestamp?
- [ ] Are changes to owner, configuration, version, and data flows recorded?
- [ ] Do temporary assets have a TTL or expiration date and cleanup mechanism?
- [ ] Upon handover, has the new owner accepted accountability and necessary rights?
- [ ] Upon retirement, have consumers and dependencies been identified and handled?
- [ ] Have related endpoints, DNS, credentials, roles, secrets, and connections been revoked?
- [ ] Have data, snapshots, and backups been handled per retention and legal requirements?
- [ ] Has verification confirmed the asset no longer creates unexpected access paths?
- [ ] Has the catalog been updated and completion evidence stored?

Asset lifecycle management enables organizations to control assets throughout their existence, from initial need to complete revocation. When each stage has an explicit owner, status, controls, and evidence, organizations reduce orphaned assets, detect changes promptly, and close leftover access paths after services stop running.
