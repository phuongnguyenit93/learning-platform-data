# Update inventory after change: maintaining an accurate attack surface map

## 1. Learning objectives

After this lesson, you can:

- Explain why asset and attack surface inventories must be updated after every impactful change.
- Distinguish planned asset state, deployed state, and actual observed state.
- Identify which change types must trigger an inventory update.
- Design workflows for delta capture, verification, approval, and data synchronization.
- Maintain links between assets, owners, environments, entry points, data flows, identities, dependencies, and controls.
- Detect new assets, replaced assets, configuration drift, and orphaned resources.
- Integrate inventory updates with CI/CD, Infrastructure as Code, cloud events, and change management workflows.
- Establish evidence, audit trails, quality metrics, and discrepancy-handling processes.
- Handle emergency changes while preserving traceability and timely inventory updates.

## 2. Why update inventory after changes?

### 2.1. Inventory is not a static list

An attack surface inventory is a structured record of assets, entry points, trust boundaries, data flows, identities, dependencies, and relationships affecting a system's susceptibility to attack.

A system can change daily:

- Adding new APIs or endpoints.
- Moving services to the cloud or switching deployment regions.
- Opening ingress, changing firewalls, or updating DNS.
- Creating service accounts or granting new roles.
- Changing databases, buckets, or queues.
- Adding vendors, SaaS, webhooks, or partner connections.
- Updating dependencies, container images, or CI/CD workflows.
- Changing domains, certificates, routes, or load balancers.
- Retiring a service without deleting dependent resources.
- Transferring owners or operational accountability.

If inventory fails to keep pace with changes, security teams may assess an attack surface that no longer exists while missing new surfaces.

### 2.2. Consequences of outdated inventory

| Discrepancy | Security consequence |
|---|---|
| New service unrecorded | Lacks an owner, classification, or appropriate controls |
| Old endpoint still marked active | Misjudges testing scope and exposure |
| New DNS or ingress not updated | Misses Internet entry points |
| IAM role changed while inventory unchanged | Fails to see new permissions and blast radius |
| New data flow unrecorded | Misses sensitive data flows |
| New vendor unlinked | Fails to evaluate dependencies and trust boundaries |
| Service deleted while secrets persist | Credentials or secondary resources remain abusable |
| Owner changed | Findings and incidents lack an accountable handler |

### 2.3. Core principle

Inventory must reflect actual state, with clear data provenance and verification timestamps. Never consider a change complete merely because deployment succeeded or the change ticket closed.

Distinguish three states:

1. **Planned state:** expected state per change request, design, or IaC.
2. **Deployed state:** state recorded by the deployment system.
3. **Observed state:** state observed from cloud APIs, network discovery, DNS, runtime, scanners, or other operational sources.

A reliable inventory must reconcile all three states, explain differences, and record evidence.

## 3. Example scenario

### 3.1. Hypothetical system

Northwind operates an order management platform on the cloud. The system consists of:

- Public API gateway.
- Order service and customer service.
- Kubernetes cluster.
- Database and object storage.
- Message queue.
- Identity provider and workload identities.
- DNS, certificates, and load balancers.
- CI/CD pipelines and Infrastructure as Code.
- Payment provider and email vendor.
- Centralized logging and monitoring.

The current inventory records one public API, two internal services, and one database. Over the past month, the team additionally deployed:

1. An order export endpoint.
2. An async export worker.
3. A bucket storing export files.
4. A service account for the worker.
5. A webhook connection to a new vendor.
6. A public route via the API gateway.

Change requests were approved and deployments succeeded, yet the inventory was never updated. The security team kept testing against the old diagram and missed the export endpoint, bucket read permissions, and new webhook.

### 3.2. Change management objectives

After every change, Northwind must answer:

- Which assets were created, modified, replaced, or retired?
- Which entry points and connections were added or removed?
- Who owns the assets and who handles operations?
- Which data is collected, processed, stored, or shared?
- Which identities were created and what permissions do they hold?
- Do existing controls still apply properly?
- Does the inventory reflect the actual state?
- Are there discrepancies requiring remediation or temporary acceptance?
- What evidence proves the update is complete?

### 3.3. Inventory update flow

~~~mermaid
flowchart TD
    A[Change proposed] --> B[Identify affected assets]
    B --> C[Record planned inventory delta]
    C --> D[Review security impact]
    D --> E{Approved?}
    E -->|No| F[Revise or reject change]
    E -->|Yes| G[Deploy or execute change]
    G --> H[Collect deployed and observed state]
    H --> I[Reconcile with planned delta]
    I --> J{Inventory accurate?}
    J -->|No| K[Investigate drift and remediate]
    K --> H
    J -->|Yes| L[Commit inventory version and evidence]
    L --> M[Monitor and schedule next review]
~~~

An inventory update is not just editing a row of data. It is a control step in the change lifecycle linking design decisions to deployment state and operational evidence.

## 4. Step 1 — Identify which changes must trigger updates

### 4.1. Asset and architecture changes

Trigger an update when:

- Creating, deleting, renaming, or replacing a service.
- Adding or removing workloads, containers, VMs, or clusters.
- Changing cloud accounts, subscriptions, projects, or regions.
- Adding databases, schemas, buckets, queues, or caches.
- Changing segmentation architecture or trust boundaries.
- Moving an application to another platform or provider.
- Adding replicas, workers, or background processing components.

### 4.2. Network and entry point changes

The following changes directly expand or reduce the attack surface:

- Adding or removing public endpoints.
- Modifying ingress, egress, or firewall rules.
- Adding load balancers, API gateway routes, or reverse proxies.
- Changing DNS records, hostnames, or domains.
- Issuing, renewing, replacing, or revoking certificates.
- Adding private links, peering, VPNs, or service mesh routes.
- Opening new ports, protocols, or listeners.
- Modifying WAF, rate limits, or access gateways.

### 4.3. Identity and permission changes

Update inventory when:

- Creating or deleting users, service accounts, or workload identities.
- Modifying roles, permissions, trust policies, or group memberships.
- Adding federation or external identity providers.
- Changing token audiences, issuers, or lifetimes.
- Issuing credentials to vendors or integrations.
- Changing access permissions to secrets, keys, or certificates.
- Adding administrative or cross-account permissions.

### 4.4. Data and dependency changes

Changes to evaluate:

- Adding new data stores or data types.
- Changing data classification or retention.
- Adding data flows between services or tenants.
- Adding webhooks or integration APIs.
- Changing critical vendors or dependencies.
- Adding packages, container base images, or build tools.
- Changing data processing locations or storage regions.
- Adding exports, backups, replication, or analytics pipelines.

### 4.5. Configuration and operational changes

Examples:

- Enabling debug or management endpoints.
- Changing authentication, authorization, or session policies.
- Changing logging, monitoring, or alert routing.
- Changing CI/CD workflows, runners, or deployment identities.
- Changing backups, recovery, or administrative access.
- Changing TTLs, lifecycle rules, or auto-scaling.
- Changing feature flags that expose new functionality or routes.

### 4.6. Trigger matrix

| Change type | Inventory components to review | Initial priority |
|---|---|---|
| New public API | Endpoint, DNS, gateway, owner, auth, data flow | High |
| New internal service | Workload, identity, network, dependencies | High |
| New IAM permission | Principal, role, resource scope, trust relationship | High |
| New database or bucket | Data asset, classification, access, retention | High |
| New vendor integration | External dependency, data flow, credentials, webhook | High |
| Dependency patch | Software component, version, exposure, and findings | Risk-based |
| Owner change | Ownership, escalation, and access review | Medium or high |
| Service deletion | Routes, DNS, identities, secrets, storage, and sub-dependencies | High |
| Docs change without runtime impact | Metadata and doc links | Low |

Priority must adjust based on data sensitivity, exposure, privilege, criticality, and potential impact on other systems.

## 5. Step 2 — Establish the baseline inventory

### 5.1. Define record types

An inventory may include these entities:

- Asset: service, workload, database, storage, endpoint, or device.
- Entry point: URL, IP, port, route, protocol, or listener.
- Identity: user, service account, role, group, or workload identity.
- Data asset: dataset, record class, bucket, queue, or backup.
- Dependency: library, image, vendor, SaaS, or external API.
- Network path: ingress, egress, peering, VPN, or service-to-service.
- Control: authentication, authorization, encryption, WAF, logging, or network policy.
- Relationship: which asset calls another, processes which data, or depends on which identity.

Do not cram all information into a single service record if doing so loses relationships and change history.

### 5.2. Minimum data fields

| Field | Meaning |
|---|---|
| Asset ID | Stable, unique identifier |
| Name | Human-readable name |
| Asset type | Service, API, database, identity, storage, etc. |
| Environment | Development, test, staging, production |
| Owner | Accountable team or individual |
| Criticality | Business criticality level |
| Data classification | Classification of processed data |
| Exposure | Public, private, internal, or restricted |
| Location | Cloud account, region, cluster, or network zone |
| Entry points | URL, IP, port, route, or protocol |
| Dependencies | Related components |
| Identity | Principals and permissions used |
| Controls | Applied controls |
| Lifecycle state | Planned, active, retiring, retired |
| Source of truth | System supplying the data |
| Last verified | Most recent verification timestamp |
| Evidence reference | Link or ID of evidence |

Avoid storing secret values, private keys, or unnecessary sensitive data in the inventory. Use controlled references to secret managers or corresponding management systems.

### 5.3. Stable identifiers and duplicate management

- Use a stable Asset ID rather than relying solely on display names.
- Record aliases when an asset is renamed.
- Do not create a new asset solely because a tag or hostname changed if it remains the same asset.
- Do not merge two assets merely because they share a hostname or image.
- Use provider resource IDs or appropriate internal identifiers as reconciliation keys.
- Explicitly record replacement relationships when an asset is replaced.
- Define rules for handling duplicates and incomplete records.

### 5.4. Lifecycle states

| State | Meaning | Requirements |
|---|---|---|
| Proposed | Proposed | Has change ID and prospective owner |
| Approved | Approved | Has scope and deployment conditions |
| Provisioning | Being created | Track resources and deployment |
| Active | Operating | Has owner, controls, and verification |
| Changing | Undergoing change | Track delta and transition state |
| Retiring | Shutting down | Block entry points, handle dependencies |
| Retired | Retired | Verify no access paths remain |
| Exception | Controlled exception | Has approver, expiry, and compensating measures |
| Unknown | Unverified | Create finding and assign handler |

Do not delete asset history simply because an asset is no longer active. Retain the retired status and appropriate evidence for traceability.

## 6. Step 3 — Record the planned delta before change

### 6.1. What is a delta?

A delta is the difference between the pre-change state and the expected or actual post-change state.

A delta must show:

- Which assets are affected.
- Which attributes change.
- Before and after values.
- Which relationships are added or removed.
- Rationale for the change.
- Change ID and requester.
- Owner and approver.
- Expected timing.
- Related risks and controls.
- Verification and rollback methods.

### 6.2. Example delta

| Asset | Attribute | Before change | Expected after change |
|---|---|---|---|
| Order API | Endpoint | GET /orders | Add POST /orders/export |
| Export worker | Workload | Does not exist | Create dedicated worker |
| Export bucket | Storage | Does not exist | Private bucket |
| Worker identity | Permission | Does not exist | Write export bucket, read order scope |
| API gateway | Route | No export route | Add route requiring authentication |
| Vendor webhook | Integration | None | Add callback endpoint |
| Network egress | Destination | No vendor route | Allow only required vendor endpoint |

### 6.3. Pre-deployment impact assessment

Ask:

- Does the change create a public entry point?
- Does it change authentication or authorization?
- Does it open new permissions or increase privilege?
- Is there new data or a new data flow?
- Does it change trust boundaries or network paths?
- Does it add dependencies or vendors?
- Does it affect other assets?
- Do existing controls adequately cover the new state?
- Are additional security reviews, threat modeling, or tests required?

### 6.4. Change classification

Use categories such as:

- **Add:** create a new asset, entry point, identity, or relationship.
- **Modify:** alter attributes or controls of an existing asset.
- **Replace:** replace an old asset with a new asset.
- **Move:** relocate region, account, cluster, or provider.
- **Connect:** add or remove relationships between components.
- **Retire:** shut down and decommission resources.
- **Emergency:** urgent change under an exception workflow.

Classification determines which checks to run. A Replace change typically requires checking both the new asset and the retirement of the old asset.

## 7. Step 4 — Collect post-deployment state

### 7.1. Data sources

Do not rely solely on tickets or manual declarations. Combine appropriate sources:

| Source | Data collectible |
|---|---|
| Infrastructure as Code | Expected resources, modules, tags, networks, and IAM |
| CI/CD deployment | Commits, artifact digests, targets, rollout results |
| Cloud inventory/API | Resource IDs, locations, public exposure, tags |
| Kubernetes API | Namespaces, workloads, services, ingresses, service accounts |
| DNS provider | Records, hostnames, TTLs, targets |
| Network scanner | Hosts, ports, protocols, and observed services |
| API gateway | Routes, methods, authentication, and targets |
| IAM provider | Principals, groups, roles, and policies |
| Secret manager | Secret references, owners, and access policies |
| SBOM/scanner | Packages, versions, images, and dependencies |
| CMDB/asset platform | Ownership, lifecycle, and asset relationships |
| Runtime telemetry | Actual communicating services, endpoints, and dependencies |

Each source needs clear scope, reliability, latency, and limitations.

### 7.2. Reconciling the three states

Example:

| Component | Planned | Deployed | Observed | Result |
|---|---|---|---|---|
| Export route | Present | Present | Present | Match |
| Worker identity | Present | Present | Present | Match |
| Bucket public access | Disabled | Disabled | Disabled | Match |
| Vendor egress | Allowlist | Allowlist | Connections outside allowlist | Drift |
| Old DNS | Retire | Not deleted | Still resolving | Drift |
| Owner tag | Team A | Team A | Missing tag | Incomplete |

Never mark an inventory accurate while unexplained discrepancies remain. An unobserved state does not mean a safe or non-existent state.

### 7.3. Event-driven collection and periodic scans

- Event-driven updates: ingest deployment events, cloud events, IAM changes, or DNS changes.
- Scheduled discovery: run periodic scans to catch missed events.
- Reconciliation: compare source states against inventory.
- Manual verification: use for changes hard to observe automatically or requiring manual evidence.

Combining these mechanisms reduces drift detection time and limits reliance on a single source.

## 8. Step 5 — Update each inventory group

### 8.1. Assets and workloads

When adding or modifying a service:

- Create or update Asset ID.
- Record name, type, version, and environment.
- Record owner and operations team.
- Link repository, deployment, and artifact digest.
- Record cluster, namespace, account, or region.
- Record criticality and data classification.
- Update lifecycle state.
- Record service dependencies and calling relationships.

### 8.2. Endpoints and networks

When modifying routes or networks:

- Update hostname, path, method, IP, port, and protocol.
- Record public/private exposure.
- Link API gateway, ingress, and load balancer.
- Update DNS records and certificate references.
- Record ingress/egress sources and destinations.
- Update firewall, security group, or NetworkPolicy references.
- Verify whether old endpoints were removed.
- Verify no direct access paths bypass the gateway.

### 8.3. Identities and permissions

When adding service accounts or modifying roles:

- Record principal ID and identity type.
- Record owner and purpose.
- Link workloads using the identity.
- Record resource scope and permitted actions.
- Record trust relationships and federation.
- Record credential or secret references, never values.
- Record expiration, rotation, and status.
- Verify actual permissions against expected permissions.
- Remove permissions no longer needed.

### 8.4. Data assets and data flows

When adding data stores or data flows:

- Record data owner and classification.
- Identify sources, destinations, and processing purposes.
- Record protocols and protective mechanisms.
- Record encryption and access controls.
- Record retention, backup, and deletion policies.
- Record processing or storage regions where meaningful.
- Link participating APIs, workers, queues, and vendors.
- Check generated logs, exports, and copies.

### 8.5. Dependencies and vendors

When adding dependencies:

- Record vendor or package.
- Record version or artifact digest.
- Record supply source and repository.
- Record function, exchanged data, and integration permissions.
- Record endpoints, webhooks, and credential references.
- Record owner and update process.
- Record relevant security assessment results or contractual obligations.
- Link findings and remediation plans if any.

### 8.6. Controls and evidence

When modifying controls:

- Record which controls were added, modified, or removed.
- Record the scope of protected assets.
- Record policy/version or reference configurations.
- Record check status and verification timestamp.
- Record exceptions and compensating measures.
- Link evidence references.
- Identify controls no longer suited to the new architecture.

## 9. Step 6 — Manage replacement, retirement, and cleanup

### 9.1. Do not only add new assets

A change can create new assets while rendering old assets redundant. Adding new records without updating old ones bloats the inventory and misrepresents the attack surface.

Example of replacing an API gateway:

1. Create the new gateway.
2. Migrate routes and traffic.
3. Verify authentication, WAF, and logging.
4. Decommission routes on the old gateway.
5. Revoke old credentials and administrative permissions.
6. Delete old DNS or load balancers once no dependencies remain.
7. Mark the old gateway as retired.
8. Retain replacement links and evidence.

### 9.2. Retirement checklist

Before marking an asset retired, verify:

- Workloads are stopped or no longer serving traffic.
- DNS and routes are revoked.
- Firewall rules and public IPs are no longer needed.
- Identities, roles, and credentials are revoked.
- Secrets, certificates, and keys are handled per policy.
- Databases, volumes, buckets, and backups are handled per retention.
- Queues, webhooks, and scheduled jobs no longer send to the asset.
- Monitoring alerts and ownership mappings are updated.
- Other assets' dependencies are migrated.
- Evidence of final state is retained.

### 9.3. Handling orphaned resources

Orphaned resources may include:

- Public IPs or load balancers without owners.
- DNS records pointing to deleted services.
- Service accounts no longer used by workloads.
- Secrets lacking valid consumers.
- Storage buckets without owners.
- Legacy firewall rules.
- Unrevoked certificates or API keys.
- Still-active webhook subscriptions.
- Forgotten CI runners or deployment tokens.

Do not automatically delete resources based solely on absence in a single discovery run. Verify ownership, dependencies, retention, and impact before teardown.

## 10. Step 7 — Design reconciliation and drift management

### 10.1. What is drift?

Drift is any difference between the approved or managed state in the inventory and the deployed or actually observed state.

Types of drift:

- Resource drift: new or missing assets.
- Configuration drift: changed attributes or policies.
- Relationship drift: changed connections or dependencies.
- Ownership drift: inaccurate owner or accountability.
- Exposure drift: changed public/private status.
- Permission drift: actual permissions differing from baseline.
- Lifecycle drift: retired asset remaining reachable.

### 10.2. Classifying drift

| Type | Example | Action |
|---|---|---|
| Expected | Approved change currently deploying | Link change ID and track completion |
| Unapproved | Public endpoint opened outside change | Investigate and remediate by risk level |
| Stale inventory | New cloud resource missing a record | Identify owner, add to inventory |
| Stale deployment | Inventory shows active yet workload gone | Verify and update lifecycle |
| Unknown | Unclear source or owner | Create finding, keep unknown status |
| Temporary exception | Temporary diagnostics | Track expiry and rollback evidence |

### 10.3. Reconciliation workflow

1. Collect snapshots from approved sources.
2. Normalize identifiers, tags, accounts, and environments.
3. Match records using Asset ID or provider resource ID.
4. Compare attributes and relationships.
5. Classify delta and confidence.
6. Identify change ID or source of change.
7. Assign an owner to resolve drift.
8. Fix inventory or actual state per approved decision.
9. Re-verify after remediation.
10. Record results and evidence.

### 10.4. Never auto-legitimize all drift

Discovery can observe a new state, which does not mean that state is permitted. Never automatically record an unauthorized public endpoint as valid simply because a scanner detected it.

Separate two actions:

- **Record observation:** log the observed fact, even when unapproved.
- **Approve baseline:** establish the permitted state after review.

Inventory must keep both separate to avoid turning unauthorized changes into the new baseline.

## 11. Step 8 — Integrate inventory updates into CI/CD and change management

### 11.1. Integration points

- IaC pull requests.
- Resource creation or destruction pipelines.
- Deployment events.
- Cloud audit events.
- IAM policy changes.
- API gateway configuration changes.
- DNS and certificate updates.
- Dependency/SBOM updates.
- Change ticket approvals and closures.
- Scheduled discovery.

### 11.2. Sample pipeline

~~~mermaid
flowchart TD
    A[Pull request or change request] --> B[Parse planned resource delta]
    B --> C[Validate owner and metadata]
    C --> D[Security policy checks]
    D --> E{Approved and compliant?}
    E -->|No| F[Block or request exception]
    E -->|Yes| G[Deploy]
    G --> H[Collect resource and runtime evidence]
    H --> I[Reconcile inventory]
    I --> J{No unresolved high-risk drift?}
    J -->|No| K[Open finding and remediation]
    K --> I
    J -->|Yes| L[Publish inventory revision]
    L --> M[Close change with evidence]
~~~

### 11.3. Example metadata in IaC

~~~yaml
metadata:
  asset_id: svc-order-export-worker
  asset_type: workload
  owner_team: order-platform
  environment: production
  data_classification: confidential
  change_id: CHG-2026-041
  lifecycle_state: active
  source_repository: order-platform-infra
~~~

This is a conceptual metadata example. Field names and tagging conventions must be standardized per actual platform. Never place secret values in tags or manifests.

### 11.4. Quality gates

Pipelines may pause or route to approval when:

- Owner or Asset ID is missing.
- Public resource lacks justification.
- New identity has permissions broader than policy.
- Data store lacks classification.
- New endpoint lacks authentication or appropriate controls.
- Vendor integration has not been assessed.
- Inventory delta mismatches deployed resources.
- Legacy asset lacks a retirement plan.
- High-severity drift remains unresolved.

Do not turn every minor discrepancy into an identical blocker. Quality gates must reflect risk, criticality, and policy.

### 11.5. Emergency changes

For emergency changes:

- Record the implementer and rationale.
- Record affected assets and scope.
- Retain evidence from actual operations.
- Apply appropriate compensating controls.
- Update inventory immediately after stabilization per internal SLA.
- Conduct post-implementation review and supplemental approval.
- Set expiry for temporary exceptions.
- Do not skip revoking temporary permissions or endpoints.

Emergencies are not a reason to skip audit trails.

## 12. Step 9 — Manage inventory versioning and provenance

### 12.1. Change history

Each update should record:

- Inventory revision ID.
- Change ID or event ID.
- Actor or automation identity.
- Timestamp.
- Asset ID and change type.
- Before and after attributes.
- Data source.
- Confidence level.
- Approver or reviewer.
- Evidence reference.
- Verification status.

### 12.2. Snapshots and event history

Combine:

- **Current snapshot:** current state for search and operations.
- **Change event history:** add, modify, delete, or retire events.
- **Evidence store:** proving data from deployments, cloud APIs, scans, or approvals.
- **Baseline version:** approved state at a point in time.

Do not store only the latest snapshot, as you will lose the ability to explain why assets appeared or disappeared.

### 12.3. Provenance and confidence

Tag data sources:

- Reviewed IaC or repositories.
- Deployment controllers.
- Cloud provider APIs.
- Discovery scanners.
- Manual verification.
- Vendor-provided evidence.

Record retrieval timestamps and confidence. Manual data may require re-verification; automated discovery can also err due to NAT, proxies, ephemeral resources, or incomplete API permissions.

### 12.4. Protecting the inventory

Inventories may contain topology, hostnames, accounts, owners, dependencies, and weakness details. Therefore:

- Classify inventory by sensitivity.
- Restrict read, write, and export permissions.
- Audit critical changes.
- Protect integration APIs and credentials.
- Encrypt at rest and in transit per policy.
- Maintain backups and recovery capability.
- Never expose the full inventory to the Internet.
- Control sharing of diagrams and reports.

## 13. Step 10 — Verify quality after updates

### 13.1. Completeness checks

- Do new assets have an Asset ID and owner?
- Do endpoints have method, port, protocol, and exposure?
- Do identities have principal and permission scope?
- Do data stores have classification and retention?
- Do dependencies have versions or resource references?
- Do relationships have sources and destinations?
- Do controls have scope and evidence?
- Do replaced assets have retired status?

### 13.2. Accuracy checks

- Do resource IDs match actual sources?
- Are environments and locations accurate?
- Have owners confirmed accountability?
- Is public/private status verified?
- Do roles reflect actual permissions?
- Are DNS and endpoints still active?
- Do dependencies match exact versions or digests?
- Is the last verified timestamp valid?

### 13.3. Consistency checks

- Is one asset duplicated into multiple records?
- Are service-to-service relationships bidirectionally sensible?
- Are parent and child records accurate?
- Are tenants and environments consistent?
- Do retired assets still have active dependencies?
- Do linked controls actually protect those endpoints?
- Do change events and snapshots share the same revision?

### 13.4. Completion criteria

A change is considered inventory-synchronized only when:

1. Planned delta is recorded.
2. Deployed and observed states are collected.
3. Discrepancies are explained or converted into findings.
4. Related assets, endpoints, identities, data flows, and dependencies are updated.
5. Ownership and lifecycle states are accurate.
6. Evidence and revision history are stored.
7. No policy blockers remain, or valid exceptions exist.

## 14. Case study: Northwind updates inventory for Export service

### 14.1. Proposed change

Northwind needs to add an order export feature. The new architecture includes:

- POST /orders/export.
- Export worker.
- Message queue.
- Private export bucket.
- Workload identity for the worker.
- Vendor webhook notifying completion.

### 14.2. Planned delta

| Component | Change | Risks to assess |
|---|---|---|
| Order API | Add export endpoint | Authentication, authorization, abuse |
| Export worker | Create workload | Runtime identity, image, network |
| Queue | Create new queue | Producer/consumer permissions |
| Bucket | Create private storage | Public access, retention, signed URLs |
| Worker identity | Grant read and write permissions | Least privilege, scope |
| Vendor webhook | Add integration | Signature, replay, egress |
| API gateway | Add route | Public exposure, rate limits |

### 14.3. Post-deploy observations

Discovery records:

- Export endpoint appeared.
- Worker and queue exist.
- Bucket has public access disabled.
- Worker identity holds read permissions to an unexpected second bucket.
- Egress to the vendor matches the allowlist.
- Old DNS of a test endpoint still persists.

Two discrepancies require resolution:

1. Worker permissions are broader than the planned delta.
2. Old DNS record was not revoked.

### 14.4. Remediation and inventory update

- Narrow worker permissions to the exact bucket and actions needed.
- Verify the worker still processes exports after narrowing permissions.
- Delete the old DNS record after confirming zero dependencies.
- Update inventory for endpoint, worker, queue, bucket, identity, and vendor.
- Link data flows from Order API through queue to worker and bucket.
- Record owner, classification, retention, and controls.
- Record drift event, remediation evidence, and new revision.

### 14.5. Acceptance criteria

| Check | Expected outcome |
|---|---|
| Export endpoint | Has inventory record and owner |
| Worker identity | Holds only required permissions |
| Bucket | Private, with retention and access policy |
| Queue | Has producer/consumer relationships |
| Vendor webhook | Has signature verification and replay controls |
| Old DNS | No longer resolves to the retired endpoint |
| Data flow | Source, processing, and destination linked |
| Inventory revision | Has change ID, evidence, and timestamp |
| Drift | No unresolved high-severity discrepancies remain |

## 15. Evaluation metrics

| Metric | How to measure | Meaning |
|---|---|---|
| Inventory coverage | Recorded assets / discovered assets | Coverage |
| Change synchronization rate | Changes with timely inventory updates / changes requiring updates | Compliance |
| Mean inventory update time | Time from deploy to inventory verified | Latency |
| Unowned asset count | Active assets lacking an owner | Unclear accountability |
| Unknown asset count | Discovered yet unidentified assets | Uncontrolled surface |
| Drift backlog | Unresolved drift items | Discrepancy volume |
| High-risk drift age | Age of high-risk drift | Remediation slowness |
| Retired asset residue | Secondary resources persisting after retirement | Cleanup quality |
| Evidence completeness | Changes with sufficient evidence / completed changes | Auditability |
| Duplicate asset rate | Duplicate records / total records | Data quality |

Every metric must clearly define denominator, scope, and measurement timing. For example, inventory coverage should not count only named records; define which actual assets fall in discovery scope and source confidence levels.

## 16. Post-change inventory update checklist

### Before change

- [ ] Change ID, purpose, and owner are clear.
- [ ] Affected assets and relationships are identified.
- [ ] Planned delta explicitly lists add, modify, replace, connect, or retire.
- [ ] Security impact is assessed.
- [ ] Public exposure, identity, data flows, and dependencies are reviewed.
- [ ] Owner, approver, and verification criteria are defined.
- [ ] Rollback and emergency paths are prepared.

### After change

- [ ] Deployed state is collected.
- [ ] Observed state is reconciled.
- [ ] Asset IDs and metadata are updated.
- [ ] Endpoints, DNS, ports, and network paths are updated.
- [ ] Identities, roles, and permissions are verified.
- [ ] Data assets, classification, and data flows are updated.
- [ ] Dependencies and vendor integrations are updated.
- [ ] Controls and evidence references are linked.
- [ ] Old assets and secondary resources are retired or handled.
- [ ] Drift is classified and assigned an owner.
- [ ] Revision history and audit trail are saved.
- [ ] Inventory quality checks pass or valid exceptions exist.

### Post-update monitoring

- [ ] Scheduled discovery continues reconciling state.
- [ ] Alerts for new assets, public exposure, and permission drift are active.
- [ ] Unresolved findings have SLAs and owners.
- [ ] Exceptions have expiry and review dates.
- [ ] Inventory is protected according to sensitivity.

## 17. Self-check exercises

**Exercise 1 — New API missing from inventory**

A team deploys a new public endpoint via the API gateway yet updates only the API documentation. Identify the delta to record and evidence to collect.

Hint: endpoint, method, hostname, gateway route, authentication, authorization, rate limits, owner, data flows, dependencies, and deployment evidence.

**Exercise 2 — Service replaced yet old DNS remains**

A service is replaced by a new workload. The old deployment stopped, yet DNS and the service account persist. Create a retirement and reconciliation plan.

Hint: verify traffic and dependencies, revoke routes, DNS, identity, and secrets, check storage and queues, record retired status and evidence.

**Exercise 3 — Drift outside a change request**

Cloud discovery finds a public bucket with no change ID. Distinguish recording an observation from approving a baseline and propose handling.

Hint: record observed state, create a finding, identify owner and actor, assess data, restrict exposure per workflow, collect audits, and never auto-legitimize drift.

**Exercise 4 — Emergency change**

During an incident, an operator temporarily opens a management endpoint to restore service. Specify what information to record and how to prove the endpoint was closed.

Hint: emergency change ID, owner, approver, scope, timeframe, compensating controls, evidence, expiry, rollback, and runtime verification after closure.

**Exercise 5 — Mismatched three states**

IaC declares a read-only role, deployment reports success, yet the cloud API shows the role has additional write permissions. Determine how to update inventory and resolve it.

Hint: keep planned state and observed state separate, record drift, locate change source, assess blast radius, narrow permissions, re-verify, and store evidence.

## 18. Conclusion

An inventory is valuable only when it accurately reflects the operating system. Every change to services, endpoints, networks, identities, data, dependencies, or controls can alter the attack surface and must be systematically recorded. Effective workflows start with a planned delta, collect deployed and observed states, reconcile, resolve drift, update relationships, and store history with evidence. Never automatically legitimize unapproved changes or erase traces of retired assets. Combining CI/CD, discovery, reconciliation, ownership, and auditing turns the inventory into a trustworthy source for prioritizing protection, testing, and responding to system change.
