# Managing Operational Readiness During Service Retirement or Migration

Retiring a production service or migrating its capabilities to a replacement system is a high-risk lifecycle change. The legacy service may still serve traffic from an obscure consumer, run infrequent scheduled jobs, hold data retained under contract or regulation, own credentials used by other systems, or form a link in recovery workflows. Shutting down compute or deleting a repository does not prove a service was retired safely.

Operational readiness for service retirement and service transition verifies that the organization understands the full blast radius, has transferred necessary responsibilities and data, protects users through the transition, revokes access at the right time, maintains required auditability and recoverability, and holds evidence supporting decommissioning decisions. When capabilities move to another system, both legacy and target systems must be governed across coexistence, cutover, and acceptance.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, preparing for retirement or transition is part of lifecycle-wide readiness. Service owners, business owners, technical owners, data owners, security, operations, and stakeholders must align on shutdown conditions, migration milestones, lingering obligations, receiving owners, and final verification criteria. The goal is to ensure closing one service never triggers outages, data loss, orphaned privileges, or support gaps across active systems.

## 1. Distinguish Service Retirement, Decommission, and Service Transition

Terminology varies across organizations, yet states and expected outcomes must be clear.

| Concept | Meaning | Outcome to verify |
|---|---|---|
| Service retirement | Decision to end a service or capability lifecycle | Business owner approves discontinuing provision |
| Decommission | Removing technical components, accounts, resources, or environments | Resources no longer run or are repurposed under control |
| Service transition | Moving capabilities, data, or responsibilities to another service | Target service accepts and operates transferred scope |
| Migration | Moving data, workloads, endpoints, or consumers | Data/workloads on target are accurate and reconciled |
| Cutover | Switching primary operational flow from source to target | Traffic/write path/ownership switches per plan |
| Shutdown | Stopping processes, workers, endpoints, or services | No unauthorized activity remains |
| Archive | Retaining data or artifacts per retention requirements | Data stays protected and retrievable when authorized |
| Data deletion | Deleting data per policy and applicable obligations | Deleted within exact scope with approval and evidence |
| Contract termination | Ending contracts, subscriptions, or entitlements | Obligations, billing, data handling, and support close |
| Handover | Transferring ownership or operational responsibility | Recipient accepts scope, permissions, docs, and support |

A service may be retired while some data remains archived. An application can decommission while domains, DNS records, or legal holds stay managed. A capability may move to a new platform while legacy endpoints remain read-only during reconciliation.

Do not use "retired" as a single catch-all label across every workstream. Track service, component, data, account, contract, and support lifecycles separately to see what finished and what obligations remain.

## 2. Readiness Objectives When Retiring or Migrating a Service

A sound retirement/transition plan must prove:

- Business purpose, scope, and retirement/transition decisions are approved.
- Consumers, dependencies, integrations, and related owners are identified.
- Users know the change, timing, impact, and support paths.
- Replacement services satisfy capability, capacity, security, and support requirements where migration applies.
- Data is classified, migrated, archived, or deleted under authorized decisions.
- Traffic, scheduled jobs, queues, webhooks, and integrations migrate or stop in proper sequence.
- Monitoring, alerting, incident routing, and recovery coverage hold across the transition.
- Credentials, certificates, access, network paths, and vendor accounts are revoked on schedule.
- Contracts, licenses, subscriptions, and costs are closed out.
- Receiving owners hold adequate permissions, knowledge, tooling, and support capacity.
- Rollbacks, contingencies, and data reconciliations are defined per boundary.
- Evidence for every gate, sign-off, and decommission step is preserved.

### Two types of readiness to separate

**Target system readiness:** the new service can handle incoming traffic, data, workloads, support, and incident accountability.

**Readiness to shut down the source system:** verified that no needed consumers remain, no unaddressed obligations linger, and resources can be safely powered down/revoked.

These two states relate yet are not identical. A healthy new service does not prove all consumers left the old one; zero traffic on the old service for one hour does not prove no monthly batch job still relies on it.

## 3. Define Rationale and Decision Scope

Before technical planning, document why the service is retiring or migrating:

- Capability replaced by a new product/service.
- Platform consolidation or reducing system sprawl.
- Vendor ending a product, API, or support.
- Service lacking a business owner or active users.
- Unacceptable security, compliance, or cost risks.
- Architecture shift moving workloads to managed services.
- Contract/subscription expiration.
- Underlying technology end-of-life.
- Organizational shift in operating model or ownership.

### Scope statement

A scope statement should cover:

- Services/components being retired or transitioned.
- Related capabilities and business processes.
- Environments, regions, tenants, and customer scopes.
- Endpoints, APIs, queues, jobs, databases, and integrations.
- Data to migrate, retain, archive, or delete.
- Affected resources/accounts/licenses/contracts.
- Replacement service and receiving owner.
- Explicit exclusions from scope.
- Effective dates and coexistence duration.
- Exit conditions and sign-off authorities.

Never use generic service names when multiple instances or tenants follow separate lifecycles. Use exact asset/service IDs and environments to avoid shutting down the wrong target.

## 4. Establish Governance and Decision Rights

Retirement can affect revenue, contracts, data, customers, security, and peer services. Clarify who decides and who verifies each obligation.

| Role | Responsibility |
|---|---|
| Executive/business sponsor | Approves objectives, scope, and business impact |
| Business owner | Confirms capability is no longer needed or replaced |
| Service owner | Accountable for overall readiness and operational decisions within scope |
| Transition/retirement lead | Coordinates timelines, dependencies, tasks, and gates |
| Technical owner | Verifies components, runtimes, endpoints, and decommission |
| Data owner | Decides data migration, retention, archival, and deletion |
| Security/IAM | Reviews access, credentials, data protection, and revocation |
| Privacy/legal/compliance | Confirms obligations, legal holds, retention, and contracts |
| Operations/SRE | Handles monitoring, incident coverage, runbooks, and handovers |
| Receiving service owner | Accepts capabilities, data, dependencies, and support |
| Procurement/vendor manager | Handles contracts, subscriptions, licenses, and provider coordination |
| Finance | Confirms cost termination, asset disposal, and billing |
| Support/customer success | Handles customer communication and ticket routing |
| Scribe/auditor | Records decisions, evidence, and sign-offs |

### Decision rights

Clarify who holds authority to:
- Approve service retirement.
- Approve data deletion or archival.
- Approve migration and cutover.
- Disable endpoints or write paths.
- Revoke credentials and vendor access.
- Terminate contracts/licenses.
- Accept residual risk.
- Authorize final resource decommission.

The coordinator does not automatically hold authority to accept every risk type. If data owners, legal, or security authorities have not confirmed obligations in their scope, the relevant gate must hold.

## 5. Inventory Consumers and Dependencies Before Shutdown

A frequent cause of post-retirement outages is an obscure consumer still calling the old endpoint. Inventories must combine service catalogs, telemetry, code/config discovery, and owner confirmation.

### Consumers to locate

- Web/mobile applications and frontends.
- Internal API clients and service-to-service calls.
- Batch jobs, scheduled jobs, and crons.
- Message producers/consumers, topics, and queues.
- Webhook senders/receivers.
- ETL, analytics, BI, and reporting.
- Data exports/imports and reconciliations.
- Identity providers, SSO, federation, and provisioning.
- Vendor/partner integrations.
- Support, finance, audit, and compliance workflows.
- Disaster recovery, backup, and monitoring agents.
- Legacy clients, scripts, admin tools, and manual operator processes.

### Dependencies to locate

- Databases, caches, brokers, object storage.
- DNS, certificates, load balancers, gateways, and network routes.
- KMS/HSM, secret managers, and identity platforms.
- Shared libraries, runtimes, container images, and base images.
- Monitoring, logging, tracing, and paging integrations.
- License servers, subscriptions, and vendor support.
- Backup catalogs, restore tooling, and archive repositories.
- CI/CD, artifact registries, IaC state, and deployment automation.

### Discovery methods

1. Query service catalogs/CMDBs and dependency maps.
2. Analyze logs/traces/network flows over a representative timeframe.
3. Inspect API gateways, DNS, firewalls, and identity audits.
4. Search references across repositories, configs, IaC, and deployment manifests.
5. Inspect scheduled jobs, consumer groups, webhook registries, and integration portals.
6. Confirm directly with each consumer/dependency owner.
7. Cross-check against business processes, support tickets, and incident histories.
8. Run a controlled disable/monitoring window where appropriate.
9. Record discovery confidence and limitations.

Never treat "no visible traffic" as sole proof. Quarterly jobs, annual reporting, emergency recovery, or manual procedures may never appear in short telemetry windows.

## 6. Classify Dependencies and Impact Levels

Classify each consumer/dependency by what happens when the source service stops.

| Type | Behavior | Decision |
|---|---|---|
| Critical consumer | Cannot function if source stops | Must migrate, replace, or obtain business stop decision |
| Active but replaceable | In use with a designated target service | Schedule migration/cutover and acceptance |
| Dormant/periodic | Calls infrequently or on special cycles | Confirm owner, schedule, and observation window |
| Optional | Auxiliary function that can turn off | Notify and confirm impact |
| Unknown | Owner or purpose unidentified | Investigate; never shut down unassessed |
| Retained for recovery | Used solely for backup/DR/audit | Migrate recovery dependency or retain under control |
| External/vendor | Consumer or provider outside the org | Confirm contracts, contacts, and cutover |

### Dependency graph

Record dependency direction and many-to-many links. One service can feed many consumers; one consumer can call many endpoints. For each edge, track:
- Source and target service/asset IDs.
- Protocol/API/topic/database.
- Purpose and data classification.
- Frequency/volume or schedule.
- Owners on both sides.
- Criticality and failure impact.
- Cutover action and target endpoint.
- Last observed/verified timestamp.
- Evidence and confidence.

An ownerless dependency is a blocker to resolve before decommission.

## 7. Verify the Replacement Service Is Ready

When moving functionality elsewhere, do not check only that the target is deployed. Prove it meets capability and operational requirements for the transferred scope.

### Capability equivalence

- Business workflows and feature parity.
- API contracts, schemas, and protocols.
- Data models, identity mappings, and authorization.
- Error handling, retries, and idempotency.
- Performance, capacity, and quotas.
- Availability, SLIs/SLOs, and support hours.
- Security/privacy and data residency.
- Audits, reporting, and compliance.
- Backup/restore, RTO/RPO, and incident response.
- Accessibility and user experience where relevant.

The new service need not mirror the old one identically if business approves changes. Yet every dropped or altered capability must be documented, owned, and accepted by business.

### Target system operational acceptance

- Designated service owner, on-call, and backup.
- Active monitoring/alerting and dashboards.
- Verified runbooks and escalations.
- Tested capacity and dependencies.
- Valid vendor support and entitlements.
- Passing access/security reviews.
- Passing backup/restore and recovery evidence.
- Decisions for open risks and exceptions.
- Support desk trained to handle tickets.

The receiving service owner must sign off on accepting capability and accountability before the source service shuts down permanently.

## 8. Plan Transition and Coexistence Strategies

Choose a transition model based on compatibility, data consistency, and allowed timeframes.

| Strategy | Description | Risks to control |
|---|---|---|
| Big-bang cutover | Switch all consumers simultaneously | Large blast radius, tight rollback window |
| Phased migration | Switch by tenant, region, or consumer | Prolonged mixed state |
| Parallel run | Both systems process and reconcile | Duplicate side effects, conflicts |
| Read-only source | Keep source for lookup while target takes writes | Consumers may linger on source |
| Strangler migration | Shift capabilities/routes incrementally to target | Requires crisp routing and ownership |
| Data-first migration | Move and verify data before shifting traffic | Replication lag and reconciliation |
| Consumer-by-consumer | Migrate and confirm each client individually | Hard to track if inventory is incomplete |

### Coexistence plan

While two systems run concurrently, define:
- Authoritative source of truth per data type.
- Write paths at each phase.
- Read paths and fallbacks.
- Schema/API compatibility.
- Event ordering and duplicate handling.
- Identity/authorization mappings.
- Sync frequency and acceptable lag.
- Conflict resolution rules.
- Maximum duration of mixed state.
- Exit criteria to shut down the source system.

Never let both systems accept writes for the same entity without designed, tested conflict resolution and idempotency.

## 9. Data Plan: Migrate, Archive, Retain, or Delete

Data disposition sits at the heart of retirement. Each dataset requires its own decision based on purpose, classification, retention, legal obligations, and business requirements.

### Options

- **Migrate:** move active data to the target service.
- **Archive:** store infrequently accessed data required for retention.
- **Retain in place:** keep data in the source system in restricted mode for a bounded period.
- **Export:** produce structured exports for analytics/audits or external systems.
- **Delete:** purge data once purpose ends and deletion is authorized.
- **Anonymize/pseudonymize:** reduce identifiability per policy and permitted purposes.
- **Legal hold:** preserve data tied to legal/investigative obligations.
- **Destroy cryptographic keys:** only when policy and obligations allow, after impact review.

### Data inventory

For each dataset:
- Dataset/table/bucket/topic ID.
- Owner and business purpose.
- Data classification and personal/sensitive data status.
- Source, target, and consumers.
- Volume, format, schema, and encoding.
- Retention period and trigger start event.
- Legal hold/contract/regulatory constraints.
- Encryption keys and access policies.
- Backup/archive locations.
- Migration/export/deletion method.
- Validation/reconciliation criteria.
- Approvals and evidence.
- Planned/actual completion dates.

Never apply a blanket "drop database" decision across all data when datasets have different retention rules or legal holds.

## 10. Migration Controls and Data Reconciliation

Migrations must prove target data is accurate, complete, and usable.

### Pre-migration

- Confirm source of truth and snapshot/checkpoint.
- Lock down schema mappings and transformations.
- Check encoding, timezones, precision, and null semantics.
- Identify records excluded, transformed, or unmigrated.
- Define incremental changes/CDC and write freezes.
- Verify encryption and access.
- Rehearse migration at representative volume.
- Define RPO, downtime, and recovery strategies.

### Post-migration

- Compare row/object/event counts.
- Verify batch checksums or hashes where suitable.
- Reconcile totals and business invariants.
- Check foreign keys/references and orphans.
- Check for duplicates, missing records, and invalid entries.
- Verify permissions and audits.
- Run business workflows against migrated data.
- Log exceptions, owners, and resolutions.
- Obtain Data Owner sign-off.

Never compare total record counts alone. Matching order counts with mismatched amounts or statuses still represents an integrity failure.

### Data rollback and source preservation

Before switching writes, the source stays authoritative. Once the target takes writes, reverting to source risks data loss. Plans must define reverse sync, replay, compensation, or forward fixes. Keep backups/checkpoints and source environments for an approved period before decommission.

## 11. Retention, Legal Holds, and Data Obligations

Data owners alongside privacy/legal/compliance define:
- Retention periods by purpose, contract, and applicable regulations.
- When retention clocks start.
- Which datasets must stay versus be deleted.
- Active legal or investigative holds.
- Archive access permissions.
- Retrieval capability and response SLAs.
- Encryption/key retention.
- Backup retention and deletion propagation.
- Data residency and subprocessors.
- Evidence of deletion/retention.

Never guess legal retention windows. Confirm with policies and authorized counsel. Legal holds can block deleting parts of data even after a service shuts down.

### Archive readiness

Archives need:
- Owner and purpose.
- Storage location/region.
- Encryption and key lifecycle.
- Access approvals/audits.
- Format/schema documentation.
- Integrity checks.
- Tested retrieval procedures.
- Retention expiry.
- Deletion workflow.
- Cost and support accountability.

An export file lacking schemas, catalogs, keys, or an owner quickly becomes unusable or impossible to purge on schedule.

## 12. Sequencing Shutdown and Decommission

Shutting down components out of order can destroy data, blind telemetry, or lock out recovery paths.

A general sequence:

1. Confirm business decision and retirement scope.
2. Confirm replacement service and consumers migrated.
3. Finalize data, source of truth, and checkpoints.
4. Halt onboarding new consumers to the legacy service.
5. Shift traffic, jobs, webhooks, and integrations.
6. Shift write paths or set legacy source to read-only.
7. Confirm no in-flight transactions/queues remain.
8. Stop scheduled jobs/workers/producers in order.
9. Drain requests, queues, and background work.
10. Close listeners/endpoints and routes after confirming consumers left.
11. Archive or retain data per policy.
12. Revoke obsolete credentials, certificates, and access.
13. Tear down compute/network/storage resources past gates.
14. Close contracts/licenses and vendor access on schedule.
15. Update catalogs, dependency maps, monitoring, and runbooks.
16. Verify no unexpected traffic, costs, or orphaned resources remain.
17. Sign off decommission and run post-checks.

Actual sequencing depends on architecture. For example, never drop a database before export/restore validation finishes; never disable monitoring before observation and audit windows expire; never revoke credentials before the final consumer migrates.

## 13. Stopping Traffic, Endpoints, and Scheduled Workloads

A service with zero web traffic can still run workloads through side paths.

Check:
- DNS records and TTLs.
- API gateways/ingress/load balancers.
- Public/private endpoints.
- Webhook callbacks and retry queues.
- Crons, schedulers, and batches.
- Message producers/consumers.
- Event subscriptions.
- Mobile/desktop/legacy clients.
- Vendor callbacks and allowlists.
- Admin/maintenance endpoints.
- Synthetic monitors and DR processes.

### Controlled shutdown

- Announce deprecation well ahead.
- Return migration-guiding responses or sunset headers where suitable.
- Track usage by client/tenant.
- Migrate consumers in cohorts.
- Disable writes or routes behind gates.
- Keep telemetry live to catch straggling callers.
- Return deliberate errors or route to replacements per policy.
- Remove DNS/firewall/resources only after verification.

Never let an old endpoint quietly serve lingering callers after declaring a service retired; that creates unsupported shadow operations and security blind spots.

## 14. Managing APIs, Contracts, and Deprecations

If the retiring service exposes APIs or event contracts:
- Inventory versions and consumers.
- Set deprecation/sunset dates.
- Communicate breaking changes and migration guides.
- Track usage by client ID/version.
- Provide contract tests on the replacement service.
- Define compatibility windows.
- Handle webhook retries and event replays.
- Update schema registries/documentation.
- Revoke client registrations after cutover.
- Confirm zero traffic before tearing down endpoints.

For external consumers, notify per contract and support agreements. Never cut endpoints before notice periods or contractual obligations expire.

## 15. Security, Identity, and Credential Retirement

When a service retires, associated principals and credentials can turn into orphaned access paths.

### Inventory security assets

- Service accounts and workload identities.
- API keys, OAuth clients, secrets, and refresh tokens.
- SSH keys, deploy keys, and certificates.
- KMS/HSM keys, encryption keys, and signing keys.
- IAM roles, policies, groups, and federation trusts.
- Firewall rules, security groups, and private endpoints.
- Vendor accounts, support users, and remote access.
- CI/CD credentials, runners, and artifact permissions.

### Revocation order

1. Identify final consumers and dependencies.
2. Migrate workloads to target identities/credentials.
3. Verify requests and audits under new principals.
4. Disable or revoke old credentials on schedule.
5. Watch authentication failures and remaining callers.
6. Remove unused roles/policies/network rules.
7. Rotate shared secrets if exposure risks exist.
8. Retain audit evidence per policy.
9. Confirm zero privileged access or orphaned identities remain.

Never revoke shared credentials before checking whether peer services depend on them. Conversely, never leave old credentials active indefinitely just because inventories feel incomplete.

### Keys and encrypted data

If archives must remain decryptable later, retain keys under key management policy and retention schedules. Destroying keys can make data unrecoverable; keeping keys unguarded creates risk. Data owners, security, and legal must agree before key destruction.

## 16. Vendor, Contract, License, and Subscription Exit

Retirements trigger billing rules, notice windows, data exports, deletion certificates, or support transitions.

Verify:
- Contract owners and termination clauses.
- Notice periods and renewal dates.
- Data export formats and deadlines.
- Subprocessors and data deletion confirmations.
- Support entitlements and case retention.
- License seat/node/usage reconciliation.
- Auto-renewals and billing.
- Vendor accounts, API credentials, and remote access.
- Equipment return/disposal.
- Exit assistance and transition services.
- Outstanding invoices, credits, and liabilities.

Never cancel subscriptions before exports, archives, or migrations finish. Never assume a vendor purged data just because an account closed; require contractual and legal confirmation.

### Vendor exit evidence

- Termination notices and acknowledgements.
- Data export manifests/checksums.
- Deletion/retention confirmations.
- Access revocation records.
- Final invoice/entitlement statuses.
- Support handovers/case closures.
- Residual obligations and owners.

## 17. Monitoring and Incident Coverage During Transition

During coexistence, monitor both legacy and target systems. Never silence source alerts simply because traffic dipped.

Monitor:
- Traffic by endpoint, client, tenant, and version.
- Calls still hitting old endpoints.
- Queues, retries, webhooks, and scheduled jobs.
- Migration lag and reconciliation mismatches.
- Error rates, latency, and business success on the target.
- Authentication attempts using old credentials.
- DNS lookups and TLS handshakes.
- Resources, costs, and orphaned assets.
- Support tickets and user impact.
- Archive access and restore/retrieval.

### Transition alerts

- Consumers calling the old service post-cutoff.
- Data sync lag or mismatches.
- Usage of old credentials.
- Legacy jobs still running.
- Target service SLI/SLO degradation.
- Failed vendor support or exports.
- Archive access or retention breaches.
- Resources deleted prematurely before gates.

Incident routing must name who handles the old service during transition and who handles the target. If both teams assume the other owns it, incidents drop between cracks.

## 18. Shutdown and Decommission Runbook

Runbooks must specify preconditions, expected results, and stop conditions for each action.

### Pre-checks

- Exact service ID, environment, region, and scope.
- Retirement approval and change record.
- Confirmed consumer/dependency inventory.
- Receiving service acceptance if applicable.
- Approved data disposition and legal holds.
- Passing backup/archive and recovery evidence.
- On-call, business, and vendor contacts ready.
- Credential/access inventory built.
- Monitoring and telemetry active.
- Rollback/contingency and authority confirmed.

### Shutdown

- Block onboarding new consumers.
- Shift traffic and workloads in phases.
- Drain in-flight requests/jobs.
- Stop schedulers/workers in sequence.
- Inspect queues and transactions.
- Switch source read-only or disable writes per gate.
- Watch for straggling callers.
- Keep telemetry live across the observation window.

### Decommission

- Export/archive/delete per disposition.
- Revoke credentials/roles/network access.
- Delete resources per inventory and approvals.
- Close licenses/contracts/vendor accounts on schedule.
- Update DNS, catalogs, CMDB, architecture, and runbooks.
- Verify backup/DR references.
- Reconcile costs and resource inventories.
- Store evidence and sign-offs.

### Stop conditions

Halt if:
- Critical unmigrated consumers exist.
- Unidentified owners or data purposes surface.
- Data reconciliation fails.
- Legal holds/retention remain unconfirmed.
- Target service fails readiness.
- Unanalyzed shared credentials are found.
- Monitoring/incident coverage drops.
- Valid permissions or approvals are missing.
- Rollback/recovery breaks with no contingency.

## 19. Rollback, Contingency, and Rollback Boundaries

During transitions, rollback can mean routing traffic back to the old service, restoring data, reverse syncing, or extending coexistence. Once the source decommissions, rollback may become impossible.

Specify per phase:
- Authoritative source of truth.
- Write paths and read paths.
- Data checkpoints and replication positions.
- Migrated consumers.
- Emitted external side effects.
- Revoked credentials/endpoints.
- Deleted resources.
- Recovery duration and conditions.
- Decision authority.

### Rollback before vs. after decommission

**Before decommission:** can re-route to source if schemas, data, and credentials remain compatible.

**After source turns read-only:** requires reverse sync or replay if the target already took writes.

**After resources/credentials delete:** requires restore/reprovisioning and re-issuing identities; duration may exceed maintenance windows.

**After contracts/vendor access end:** data or support may be unretrievable in time.

Never mark rollback available based solely on having backups without verified restore paths, keys, licenses, and supporting dependencies.

### Contingency when migration fails

- Hold decommission.
- Keep the source safe and monitored.
- Isolate unmigrated consumers.
- Reconcile data and resolve unknown transactions.
- Fix target or reschedule.
- Notify stakeholders.
- Update risks and timelines.
- Proceed only after re-verifying gates.

## 20. Handover and Ownership Post-Transition

After transition, assign clear ownership for:
- Target service and new capabilities.
- Data archives and retrieval requests.
- Remaining contract/retention obligations.
- Legacy endpoints during sunset windows.
- Residual risks and known issues.
- Audit/log retention.
- Vendor exit cases.
- Resources blocked from immediate decommission.
- Cost and license reconciliation.

### Receiving owner acceptance

Receiving owner confirms:
- Accepted capabilities and scope.
- Architecture/dependency and data mappings.
- SLIs/SLOs, monitoring, and alerts.
- Runbooks, incidents, on-call, and escalations.
- Required access and permissions.
- Capacity, backup/restore, and recovery.
- Vendor support and contracts.
- Open risks/actions and deadlines.
- Hypercare/transition support.
- Exit criteria for coexistence.

Do not treat a "handover accepted" email as sufficient if recipients still lack permissions, dashboards, or runbooks to execute duties.

## 21. Managing Legacy Services in Read-Only or Archive Mode

Old services may need temporary retention for lookups, audits, or recovery.

### Read-only mode

- Block writes and side effects.
- Restrict read principals.
- Stop unnecessary schedulers/consumers.
- Keep logs/audits.
- Monitor access and queries.
- Set a sunset date.
- Assign an owner and support model.
- Define how lookup requests route.

### Archive mode

- Export data in documented formats.
- Maintain indexes/catalogs and schemas.
- Manage encryption/keys.
- Gate access via approvals.
- Test retrieval/restore.
- Clarify retention/deletion dates.
- Monitor storage integrity and availability.
- Assign cost owners and service contacts.

Read-only does not mean risk-free. Old endpoints can still expose sensitive data, credentials, or vulnerabilities. Maintain patching/security posture and access reviews throughout retention.

## 22. Managing Backups, Recovery, and DR Post-Retirement

Backups from a retired service can remain inside retention windows after runtime stops. Plan how backups and recoverability are handled.

Specify:
- Which backups stay under policy.
- Which backups hold legal-hold data.
- Which encryption keys must stay.
- Whether restore tools/runtime dependencies remain supported.
- Whether licenses or images are needed to read backups.
- Archive retrieval tests and owners.
- RTO/RPO for retrieving historical data.
- Retention expiry dates and deletion workflows.
- How post-decommission audit/legal requests are served.

Never purge backups on shutdown day before retention expires. Nor should you keep backups forever without owners, key lifecycles, and deletion plans.

## 23. Managing Resources, Costs, and Asset Disposal

Decommissioning must account for cloud/on-premise resources and associated spend.

Inspect:
- Compute, VMs, containers, clusters, and autoscaling groups.
- Databases, storage, snapshots, and backups.
- IPs, DNS, load balancers, firewalls, and certificates.
- Queues, topics, caches, and object buckets.
- Monitoring/logging/tracing subscriptions.
- CI/CD runners, repositories, artifacts, and deploy keys.
- Licenses, SaaS seats, support plans, and reserved capacity.
- Hardware, HSMs, network gear, and physical media.
- Cost allocation tags, budgets, billing, and chargebacks.

### Disposal

For hardware/media:
- Data sanitization per policy.
- Chain of custody.
- Approved disposal/reuse.
- Asset inventory updates.
- Certificates of destruction if required.

For cloud resources:
- Confirm resource IDs and dependencies.
- Snapshot/export per retention.
- Remove routing/access.
- Delete resources post-approval.
- Verify no unexpected billable resources linger.
- Update IaC/state and inventories to prevent auto-recreation.

Never delete resources by name or tag alone. Verify exact IDs, accounts, regions, and owners to avoid breaking other services.

## 24. Communicating Deprecations and Service Retirements

Notifications must go out early enough to the right audiences.

### Audiences

- Internal consumer owners.
- Business units and end users.
- Customer success/service desks.
- Vendors/partners.
- Data/privacy/legal/compliance.
- Security/IAM.
- Operations/on-call.
- Finance/procurement.
- Executive stakeholders.

### Content

- Services/capabilities retiring or migrating.
- Rationale and scope.
- Timeline: announcement, deprecation, read-only, cutoff, deletion.
- Replacement service and migration guide.
- API/endpoint/credential changes.
- Actions required from consumers.
- Data export/retention/deletion details.
- Downtime/degraded windows.
- Support contacts and escalations.
- Next update date.

For APIs, follow contractual and version-policy deprecation/sunset notices. Track acknowledgements or migration progress for major consumers. Avoid exposing security-sensitive details or unneeded internal info.

## 25. Monitoring Residual Consumers and Verifying Zero Usage

Before permanent shutdown, run an observation window matching usage frequency.

Methods:
- Metrics by client ID/endpoint/version.
- Gateway/access logs.
- DNS queries and network flows.
- IAM audits and credential usage.
- Queue/topic subscriptions.
- Scheduler/job executions.
- Vendor callbacks/webhooks.
- Support/business process confirmations.
- Controlled synthetic probes.
- Controlled disables or deprecation responses.

### Choosing the observation window

Base on:
- Daily/weekly/monthly/quarterly/annual job schedules.
- Business seasonality.
- Billing/settlement cycles.
- DR/failover exercise frequency.
- Audit/reporting cycles.
- Partner schedules.
- Retention/export processes.

Never pick a 24-hour window if a service runs monthly jobs. When observing a full cycle is impractical, combine owner attestations, code/config discovery, and proper risk acceptance.

### Consumer shutdown verification

- Zero successful requests in the window.
- Zero active job/consumer subscriptions.
- Zero unhandled vendor/partner callers.
- Business owner confirms processes migrated or stopped.
- Alerts for legacy usage verified.
- Handling plan ready if a caller surfaces post-cutoff.

## 26. Timeline Planning and Decision Gates

A timeline can be structured into phases:

| Phase | Activities | Gate |
|---|---|---|
| P0 – Decision | Business case, scope, owners, and authority | Retirement/transition approved |
| P1 – Discovery | Consumer, dependency, data, contract, and asset inventory | Inventory reviewed |
| P2 – Target readiness | Replacement service, support, security, data, and capacity | Receiving service accepted |
| P3 – Preparation | Migration rehearsals, communications, access, and runbooks | Pre-cutover checks passed |
| P4 – Transition | Phased data/capability/traffic migration | Cutover validation passed |
| P5 – Coexistence | Monitor legacy usage, reconcile, and support | No critical consumer remaining |
| P6 – Shutdown | Stop writes/jobs/endpoints and archive data | Shutdown verification passed |
| P7 – Decommission | Revoke access, delete resources, terminate contracts | Decommission approval |
| P8 – Closure | Final evidence, ownership, and residual obligations | Retirement sign-off |

Every task needs an ID, owner, backup, start/end, predecessors, preconditions, expected results, evidence, and status. Maintain a single timeline and timezone.

### Decision gates require authority

Gates need:
- Evidence provider.
- Reviewer.
- Decision-maker.
- Pass/fail criteria.
- Hold/abort conditions.
- Decision timestamp.
- Open risks and actions.
- Communication requirements.

Never let irreversible decommission steps run simply because prior tasks are marked Done.

## 27. RTO/RPO and Continuity During Transition

During coexistence or migration, both old and new services may sit inside the business continuity plan. Clarify which service handles recovery if transition aborts.

Document:
- Current and target RTO/RPO.
- Permitted downtime.
- Data lag and write freezes.
- Recovery ordering.
- Dependencies needed to restart the old service.
- Backups/checkpoints and restore paths.
- Vendor support windows.
- Rollback duration and validation duration.
- Authority to invoke continuity plans.

If the legacy service acts as fallback during transition, preserve licenses, capacity, credentials, monitoring, and operator coverage. Never decommission fallback dependencies until the receiving service is accepted.

## 28. Incident Handling During Retirement

Retirement does not lift incident response duties while traffic, data, or endpoints stay live.

Define:
- Transition incident severities and routing.
- Legacy service and receiving service owners.
- Coordinator when faults span both systems.
- Handling for data integrity/unknown transactions.
- Security incidents and credential-compromise paths.
- Vendor escalations.
- Customer/business communications.
- Incident records linked to cutover/retirement plans.
- Recovery and stop authorities.

If a legacy service turns read-only yet stays live for audits, archive-access or data-corruption incidents still require an owner. Never disable paging before support obligations and transition acceptance conclude.

## 29. Decommission Evidence and Sign-Off

Decommissioning can be hard to reverse; evidence must prove every condition passed.

### Evidence package

- Retirement/transition approvals and scope.
- Consumer/dependency inventories and owner confirmations.
- Receiving service readiness/acceptance.
- Migration plans, run results, and reconciliations.
- Data disposition matrix and legal/privacy approvals.
- Archive retrieval/integrity tests.
- Consumer usage observation reports.
- Endpoint/DNS/job/queue shutdown verification.
- Credential/access/network revocation evidence.
- Vendor/contract/license closures.
- Resource deletion/disposal records.
- Transition monitoring/incident coverage.
- Runbook, service catalog, and architecture updates.
- Residual risks, exceptions, and obligation owners.
- Final decision log and sign-offs.

### Sign-off by domain

| Sign-off | Confirms |
|---|---|
| Business owner | Capability stopped or replaced as decided |
| Service owner | Operational scope and responsibilities handled |
| Receiving owner | Capabilities/data/ownership accepted |
| Data owner | Migration, archival, retention, and deletion passed |
| Security/IAM | Credentials, access, and network controls handled |
| Legal/privacy/compliance | Obligations and legal holds confirmed |
| Operations/SRE | Monitoring, incident, and runbook coverage valid |
| Vendor/procurement | Contracts, entitlements, and support exits complete |
| Finance/asset owner | Cost/resource/asset disposition complete |
| Retirement authority | Authorizes final decommission |

One generic signature cannot substitute for specialist confirmation where distinct obligations exist. If a group cannot sign off yet, log the blocker and hold/risk authority decision.

## 30. Managing Residual Risks and Remaining Obligations

Post-decommission, obligations can remain:
- Archives needing future retrieval.
- Backups within retention periods.
- Contractual/legal obligations.
- Retained DNS/domains.
- Shared credentials awaiting safe revocation.
- Unmigrated legacy consumers.
- Open vendor support cases.
- Audit log and evidence retention.
- Resources blocked from deletion by dependencies.
- Security patches or vulnerabilities in read-only systems.

Each obligation needs:
- ID and description.
- Owner and backup.
- Reason and scope.
- Controls/guardrails.
- Due date/expiry/review date.
- Approval/risk acceptance.
- Monitoring/alerts.
- Exit criteria.

Never leave assets "held temporarily" indefinitely. If a read-only environment stays live, run it like a service with an owner, security posture, support model, and budget.

## 31. Runbook for Consumers Surfacing After Cutoff

A consumer can surface after the legacy service is declared retired.

Procedure:
1. Identify caller, principal, source IP/client ID, and endpoint.
2. Check business purpose and owner.
3. Do not immediately reopen the service broadly.
4. Assess data/security impact and request semantics.
5. Check whether the consumer already has a replacement service.
6. If legitimate, guide migration or use a controlled temporary route.
7. If unauthorized, block per policy and notify owner/security.
8. Log findings, exceptions if granted, and deadlines.
9. Update consumer inventories and communications.
10. Assess whether retirement gates must reopen.

Never re-enable revoked credentials or resources without approvals and security review. Legacy calls may signal misconfiguration or anomalous activity needing investigation.

## 32. Sample Retirement Readiness Record

Records can be managed in YAML or equivalent ticketing tools.

~~~yaml
retirement:
  id: RET-ORDER-001
  service: legacy-order-api
  decision:
    status: approved
    authority: business-technology-board
    approved_at: "2026-11-20T10:00:00+07:00"
  scope:
    environments:
      - production
    regions:
      - ap-southeast-1
    capability: "Legacy order query API"
  target:
    service: order-platform-v2
    owner: order-platform-owner
    acceptance_reference: "ORR-ORDER-V2"
  timeline:
    deprecation_at: "2026-12-01"
    read_only_at: "2026-12-15"
    cutoff_at: "2026-12-22"
    decommission_after: "2027-01-15"
  dependencies:
    - id: billing-export
      owner: finance-platform-owner
      status: migrated
      evidence: "evidence://migration/billing-export"
    - id: monthly-reconciliation
      owner: finance-operations
      status: pending-validation
  data:
    disposition: archive
    owner: order-data-owner
    retention_reference: "DATA-RETENTION-POLICY"
    legal_hold: false
    archive_test: pending
  security:
    credential_revocation: pending
    access_review: complete
  operations:
    legacy_usage_window_days: 45
    incident_owner_until_cutoff: legacy-service-owner
    runbook: "runbook://legacy-order-retirement"
  gates:
    receiving_service_accepted: true
    data_reconciled: false
    no_consumer_remaining: false
    final_decommission_approved: false
  residual_risks:
    - id: RISK-RET-003
      owner: finance-operations
      review_date: "2027-01-10"
  status: transition-in-progress
~~~

Illustrative example; dates, regions, retention references, and statuses must reflect real decisions. Never store secrets or personal data in records.

## 33. Example: Migrating a Legacy Order System to a New Platform

An organization replaces a legacy order API and database with Order Platform v2. Consumers include storefront, finance reconciliation, warehouse integration, and reporting batches.

### Discovery

- API gateway shows frequent storefront calls.
- Finance batch runs only on the first of the month.
- Warehouse consumer relies on webhook retries.
- An old dashboard queries the database directly.
- DR runbooks still reference the old database.

### Plan

1. Assign owners per consumer and confirm business purposes.
2. Receiving owner confirms APIs, data models, SLIs/SLOs, support, and recovery.
3. Migrate storefront via canary.
4. Switch warehouse webhooks and verify deduplication/idempotency.
5. Run finance reconciliation across a full cycle.
6. Switch dashboards to the new data mart.
7. Update DR runbooks and archive access.
8. Set the old database to read-only.
9. Monitor traffic, queries, scheduled jobs, and credential usage.
10. Data owner confirms archives and retention.
11. Revoke credentials, endpoints, and resources past each gate.
12. Final sign-off once zero consumers remain and obligations have owners.

### Conditions blocking decommission

If the finance batch has not completed a full cycle or DR runbooks remain un-updated, evidence is insufficient to delete the old database. Keep it read-only for a bounded duration with an owner, access controls, monitoring, and expiry date.

## 34. Example: Retiring a SaaS Integration

An internal service retires an old SaaS ticketing tool and transitions to a new platform. The old SaaS holds ticket history, attachments, API tokens, webhooks, and a support contract.

Requirements:
- Export tickets and attachments with schemas/metadata.
- Verify checksums, counts, and searchability.
- Identify records held for retention/legal holds.
- Transfer users/groups/roles and audit history.
- Migrate webhooks, notifications, and integrations.
- Confirm the support desk runs on the new platform.
- Revoke old API tokens and webhook secrets once consumers shift.
- Close user/vendor access.
- Require vendor confirmation of data deletion/retention per contract.
- Cancel subscriptions after exports and approvals.
- Store archive evidence and owner.

Never close the tenant before data exports are verified and contract owners confirm obligations.

## 35. Common Mistakes

- **Shutting down compute only:** DNS, jobs, queues, credentials, or consumers keep running.
- **Skipping discovery for infrequent consumers:** monthly/quarterly jobs or DR processes are missed.
- **Treating a healthy target as enough:** capabilities, data, and support go unaccepted.
- **Deleting source immediately post-cutover:** kills rollback or reconciliation paths.
- **Not classifying data disposition:** retention/legal holds get violated.
- **Revoking shared credentials too early:** breaks peer services.
- **Leaving old credentials active forever:** creates orphaned access paths.
- **Turning off monitoring alongside the service:** blinds lingering callers or archive errors.
- **Closing contracts before data export:** locks out data retrieval.
- **Skipping DR runbook updates:** recovery still points to a retired service.
- **No owner for archives:** data remains with nobody managing it.
- **Relying on short zero-traffic windows:** misses scheduled consumers.
- **Ignoring webhooks/retries:** events keep hitting dead endpoints.
- **Undefined rollback boundaries:** routing back after target takes writes causes split-brain.
- **Skipping domain sign-offs:** data, security, or legal obligations get dropped.
- **Treating resource deletion as complete:** billing, DNS, backups, and licenses linger.
- **Ignoring residual obligations:** temporary assets survive indefinitely.

## 36. Evidence Required in Operational Readiness Reviews

ORR must confirm the source service can stop or transition without creating operational, data, security, or support gaps.

| Evidence group | Contents | Review question |
|---|---|---|
| Retirement decision | Business rationale, authority, scope, and dates | Is the retirement/transition decision properly authorized? |
| Consumer inventory | Clients, jobs, webhooks, vendors, reports, and owners | Do we know everyone still using the service? |
| Dependency map | Upstream/downstream, data flows, failure domains | Were any dependencies missed? |
| Receiving service readiness | Capabilities, SLIs/SLOs, capacity, support, and recovery | Can the target accept accountability? |
| Migration/reconciliation | Plans, run results, counts/checksums, and business invariants | Is data complete and accurate? |
| Data disposition | Migrate/archive/retain/delete, retention, and legal holds | Are data obligations satisfied? |
| Cutover/coexistence | Write paths, sources of truth, phases, and rollback boundaries | Is mixed state controlled? |
| Traffic shutdown | Endpoints, DNS, jobs, queues, webhooks, and usage windows | Are zero needed callers left before shutdown? |
| Security/access | Credentials, IAM, certificates, network, and audit revocations | Is old access revoked on schedule? |
| Vendor/contract | Notices, exports, deletions, support, and billing closure | Are vendor obligations finished? |
| Monitoring/incident | Legacy/target alerts, routing, and owners | Who handles incidents during transition? |
| Archive/recovery | Retrieval tests, keys, retention, backups, and owners | Can historical data still be retrieved when required? |
| Decommission | Resource inventories, deletions/disposals, and verification | Were exact resources deleted without breaking peers? |
| Handover/residual risk | Receiving sign-off, archive owners, open obligations | Who owns what remains? |
| Final approval | Evidence index, sign-offs, and decision log | Is there enough evidence for final decommission? |

### Review questions before stopping a service

- Did the business owner approve retirement scope and timing?
- Does the consumer/dependency inventory cover batches, webhooks, vendors, and DR?
- Did owners of critical consumers confirm?
- Did the receiving service pass readiness and accept ownership?
- Are data disposition, retention, and legal holds approved?
- Did migration/reconciliation check business invariants?
- Are sources of truth and rollback boundaries clear after each phase?
- Does the observation window span periodic workloads?
- Are endpoints, DNS, queues, schedulers, and webhooks handled?
- Were credentials, shared identities, certificates, and vendor access analyzed prior to revocation?
- Do monitoring and incident coverage hold during coexistence?
- Do contracts/licenses/subscriptions have unfulfilled notice or exit obligations?
- Do archives have owners, keys, access controls, retrieval tests, and deletion dates?
- Did resource deletions verify exact accounts/regions/IDs and dependencies?
- Did receiving owners, data owners, security, legal, and operations sign off in scope?
- Do residual obligations have owners, expiry/review dates, and guardrails?

## 37. Readiness Checklist for Retiring or Migrating a Service

1. Are business rationale, scope, target state, and retirement authority clear?
2. Are services/components/environments/regions/tenants identified precisely?
3. Do consumer and dependency inventories include discovery sources, owners, and confidence?
4. Were batches, periodic jobs, webhooks, vendors, reporting, and DR dependencies checked?
5. Does the receiving service have capability, capacity, SLI/SLO, security, support, and recovery evidence?
6. Did the receiving owner accept responsibilities and open risks?
7. Does the data inventory include classification, purpose, retention, legal holds, and owners?
8. Does every dataset have a clear migrate/archive/retain/delete decision?
9. Does migration include checkpoints, schema mappings, integrity tests, and business reconciliation?
10. Does coexistence define sources of truth, write paths, conflicts, and duplicate handling?
11. Do rollback boundaries account for new writes, external side effects, and credential/resource revocation?
12. Were traffic, DNS, APIs, schedulers, queues, webhooks, and consumers migrated/stopped in phases?
13. Does the observation window span infrequent usage cycles and business calendars?
14. Do monitoring/alerts/incident routing work across both source and target during transition?
15. Is there a verified revocation plan for credentials, roles, certificates, network rules, and vendor access?
16. Were contract, license, subscription, data export, and deletion obligations addressed?
17. Do archives have owners, encryption keys, access controls, retrieval tests, retention, and deletion workflows?
18. Were backup/DR runbooks and recovery dependencies updated?
19. Do resource/asset deletions have approvals, exact IDs, and post-checks?
20. Were communications, support guides, and customer migration guides published?
21. Do runbooks define preconditions, stop conditions, contingencies, and evidence?
22. Are sign-offs complete across business, data, security, legal, operations, vendor, and receiving owners?
23. Do residual risks/obligations have owners, guardrails, and review/expiry dates?
24. Does the final decommission decision have an evidence index and audit trail?

Managing operational readiness during service retirement or migration lets organizations close a lifecycle while keeping control over data, users, dependencies, and support duties. When consumers are identified, replacement systems accepted, data given valid dispositions, traffic and access shifted through gates, transition monitoring maintained, and lingering obligations owned, teams can decommission based on evidence rather than merely seeing compute shut down.
