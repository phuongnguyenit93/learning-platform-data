# Assessing System Migrations to New Infrastructure or Providers

Migrating a system to new infrastructure or a new provider can improve cost, performance, scalability, reliability, or alignment with technology strategy. However, changing platforms can also alter network paths, identities, access controls, data residency, quotas, failure domains, backup mechanisms, monitoring, and support workflows. A workload running smoothly on legacy infrastructure is not guaranteed to perform equivalently on the target platform; a finished data copy does not prove the application can shift traffic and recover safely.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the goal is to evaluate operational readiness before production cutover—from ownership, SLIs/SLOs, and capacity to alerting, runbooks, and incident response. Migration assessments apply those same principles: define acceptance criteria, understand risks and dependencies, verify the target environment, prove data integrity and recovery, prepare cutover/rollback, and cleanly hand over to operations.

This lesson explains how to evaluate migrations to new infrastructure or providers from a readiness perspective. Coverage includes migration objectives and scope, system discovery, dependency analysis, migration strategy selection, target architecture assessment, security/networking/IAM, data migration, capacity, SLIs/SLOs, observability, vendor support, testing and rehearsals, cutover, rollback, go/no-go, hypercare, and Operational Readiness Review (ORR) evidence.

## 1. Objectives and Principles of Migration Readiness

Migration readiness is the process of proving a system can operate on the target platform, satisfy business and operational requirements, and control impact throughout the transition.

A migration decision must answer:

- Why migrate and what outcomes are expected?
- Which workloads, datasets, interfaces, and consumers are in scope?
- Does the target platform satisfy security, compliance, capacity, and resilience requirements?
- Which dependencies change or could be impacted?
- How is data synchronized, verified, and switched to new write authority?
- What downtime or consistency windows apply during cutover?
- What conditions permit proceeding, pausing, or rolling back?
- Who holds accountability during the migration window and post-handover?
- What evidence proves the migration succeeded?

### Principles

- **Business outcomes first:** define benefits and business requirements that must stay intact.
- **Inventory before moving:** never migrate a system without mapping workloads, data flows, and critical consumers.
- **Proven equivalence:** test the target against realistic workloads and failure modes.
- **Data integrity is a gate:** never trade data accuracy for cutover schedules.
- **Security end to end:** verify identity, secrets, encryption, network boundaries, and audits on the target.
- **Bounded rollback:** know when turning back stops being possible and how new target writes are handled.
- **Engage operations early:** the receiving team must train, gain access, and rehearse early.
- **Gate-driven decisions:** advance phases only when defined criteria and evidence pass.

### Migration Is More Than Copying Servers

Moving workloads can affect multiple layers:

- Compute, containers, orchestration, and runtimes.
- Storage, databases, backups, and replication.
- Networking, DNS, load balancers, firewalls, and private connectivity.
- IAM, workload identities, keys, secrets, and certificates.
- Observability agents, log pipelines, metrics, and traces.
- CI/CD, artifact registries, deployments, and rollbacks.
- Vendor APIs, managed services, quotas, and support.
- Data residency, retention, audits, and compliance.
- On-call, incident processes, maintenance, and cost ownership.

Treat migration as a cross-domain service change subject to readiness review.

## 2. Defining the Business Case, Scope, and Success Criteria

Before designing technical steps, clarify why the migration happens and what success looks like. This avoids completing an infrastructure move that fails business goals.

### Business Drivers

Common drivers:

- Legacy datacenter or platform nearing end of life.
- Need for greater capacity, regional coverage, or elasticity.
- Need to improve availability, disaster recovery, or latency.
- Lowering operational costs or optimizing billing models.
- Standardizing platforms, tooling, and processes.
- Meeting security, compliance, or data residency mandates.
- Switching vendors due to contract, support, or strategic shifts.
- Consolidating environments or reducing technology lock-in.

Account for both projected benefits and transition expenses: coexistence costs, egress, licensing, support, training, and parallel operations.

### Defining Scope

Explicitly list:

- Services, applications, components, and environments.
- Databases, object stores, filesystems, and message brokers.
- Batch jobs, schedulers, webhooks, and integrations.
- Regions, accounts, subscriptions, projects, or tenants.
- Internal consumers and external partners.
- Data classifications and retention rules.
- Tooling, pipelines, and operational procedures.
- Components explicitly excluded from this wave.

Out-of-scope items need rationale, owners, and dependency impact assessments. Never exclude a component still sitting on the critical path.

### Success Criteria

Convert goals into measurable acceptance criteria:

- Business transactions complete with consistent data.
- SLIs/SLOs hit targets within observation windows.
- Latency, throughput, and capacity satisfy expected workloads.
- Security controls and access boundaries meet requirements.
- Backup/restore and RTO/RPO are verified.
- Alerts, dashboards, runbooks, and on-call work properly.
- Consumers and integrations connect cleanly.
- Costs, quotas, and support models stay within approved limits.
- Ownership and documentation are handed over.

### Pre-Migration Baseline

Capture metrics on the current system:

- Traffic by hour, day, and season.
- Request rates, concurrency, and payload distributions.
- Latency percentiles, error rates, and business completion.
- CPU, memory, storage, network, and database utilization.
- Queue arrival/completion, backlogs, and processing ages.
- Availability, incident history, and maintenance windows.
- Backup success, restore durations, and recovery outcomes.
- Vendor quotas, licenses, egress, and support responsiveness.

Baselines enable before/after comparisons and catch regressions. If historical metrics are missing or unreliable, flag this as an evidence gap and instrument measurements before setting targets.

## 3. System Discovery and Inventory

Discovery determines exactly what is running, what it depends on, and who owns it. Incomplete inventories commonly leave behind forgotten jobs, credentials, consumers, or data flows.

### Workload Inventory

For each workload, record:

- Name, purpose, and service owner.
- Runtime, version, OS, and architecture.
- Compute, memory, storage, and network requirements.
- Scaling behavior and resource limits.
- Start/stop ordering and health checks.
- Deployment methods and artifact sources.
- Configuration, secret, and certificate dependencies.
- Criticality tier and support hours.

### Data Inventory

- Databases, schemas, tables, indexes, and extensions.
- Object/file storage, sizes, and object counts.
- Messages/topics/queues, retention, and ordering.
- Caches and regenerable data.
- Data classification, encryption, and residency.
- Data owners, sources of truth, and consumers.
- Growth rates, retention, deletion, and legal holds.
- RPO/RTO and backup scope.

### Integration Inventory

- APIs, events, webhooks, and file transfers.
- DNS names, IP allowlists, and certificates.
- Service accounts, workload identities, and OAuth clients.
- Vendor endpoints, quotas, and contracts.
- Batch schedules, crons, schedulers, and external triggers.
- Monitoring/exporters, log sinks, and notification channels.
- Identity providers, KMS/HSM, email/SMS, and payment integrations.

### Dependency Graph

Classify dependencies:

- Runtime dependencies: needed to start or serve requests.
- Data dependencies: databases, brokers, caches, storage.
- Identity/security dependencies: IdP, KMS, secrets managers, certificate authorities.
- Network dependencies: DNS, routing, firewalls, proxies, VPNs/private links.
- Operational dependencies: monitoring, logging, paging, backups, CI/CD.
- Business dependencies: consumers, partners, downstream workflows.
- Vendor dependencies: managed services, support, licenses, quotas.

For each dependency, document owner, criticality, direction, protocol, authentication, timeouts, retries, exchanged data, SLAs/SLOs, and failure behavior.

### Finding Hidden Dependencies

Do not rely only on old architecture diagrams. Combine:

- Runtime connection/flow telemetry.
- DNS query and network flow logs.
- IAM roles/policies and secret references.
- Scheduler/job inventories.
- Code/configuration scans.
- Database connections and replication topologies.
- Consumer registries and API gateway logs.
- Incidents/postmortems and operator interviews.

Dependencies appearing monthly, quarter-end, or during DR drills may not show up in a short observation window. Ask business owners about batches, reports, reconciliations, and manual processes.

### Checking Inventory Completeness

Every component needs owner confirmation. Record discovery date, sources, confidence, and gaps. Do not mark an inventory complete merely because VMs or containers were listed.

## 4. Evaluating Migration Strategies

Choose strategies based on change magnitude, risk, testability, downtime allowance, and team capability. No single strategy fits every workload.

### Common Strategies

| Strategy | Description | Assessment points |
|---|---|---|
| Rehost | Move workloads nearly as-is to new compute | OS/runtime compatibility, networking, storage, licensing, operational tooling |
| Replatform | Swap some platform components while keeping most app behavior | Managed service compatibility, config, failure behaviors |
| Refactor | Modify code/architecture to fit the new platform | Large scope, regressions, rollouts, ownership |
| Replace | Substitute another product or service | Data migration, process shifts, integrations, vendor exit |
| Repurchase/SaaS adoption | Move capability to SaaS | Identity, data residency, APIs, export/exit, support |
| Retain | Keep select workloads on legacy platforms | Connectivity, shared operations, lifecycle, residual dependencies |
| Retire | Decommission unneeded components | Consumer discovery, archiving, retention, decommission approval |

### Big Bang vs. Phased Migration

- Big bang moves everything in one window. Requires deep cutover rehearsals, tolerable downtime, feasible rollbacks, and synchronized dependencies.
- Phased migration splits by service, tenant, region, or capability. Requires managing coexistence, routing, data sync, and two-way compatibility.

### Parallel Runs

Running in parallel lets you compare outputs or retain fallback options, but requires controlling:

- Can side effects trigger twice?
- Which system is the source of truth?
- Do both sides accept writes?
- How is data divergence detected and reconciled?
- What are parallel run costs and capacity needs?
- What criteria end the parallel run?

Never let two systems write the same business data concurrently without verified consistency and conflict-resolution designs.

### Risk-Based Strategy Selection

Evaluate:

- Criticality and blast radius.
- Data volume and consistency needs.
- Downtime tolerance.
- Continuous synchronization feasibility.
- Old/new version compatibility.
- Reversibility after new writes occur.
- Vendor limitations and migration tooling.
- Team capacity and rehearsal time.

Record rationale, rejected options, and residual risks.

## 5. Evaluating Target Architecture and Landing Zones

The target environment must be ready before moving workloads. A landing zone establishes accounts, networking, identity, security, logging, policies, and guardrails for consistent deployment.

### Compute and Runtime

- Supported runtime/OS/container versions.
- Appropriate CPU, memory, GPUs, or accelerators.
- Resource requests/limits and scheduling policies.
- Autoscaling, placement, and availability zones.
- Health probes, restarts, and graceful shutdowns.
- Kernel, filesystem, and runtime dependencies.
- Licensing and support lifecycles.

### Storage and Databases

- Storage classes, IOPS, throughput, and latency.
- Encryption at rest and key ownership.
- Snapshots, backups, retention, and restores.
- Database versions, extensions, collations, and feature parity.
- Replication, failover, and consistency.
- File permissions, path semantics, and shared storage behavior.
- Capacity growth and quotas.

### Networking and Connectivity

- IP plans, subnets, routes, and non-overlapping addresses.
- DNS resolution, TTLs, and record ownership.
- Firewalls/security groups/network policies.
- Load balancers, ingress/egress, and proxies.
- Private connectivity, VPNs, peering, or dedicated links.
- TLS, certificate chains, and mutual TLS.
- NAT, source IP allowlists, and outbound identities.
- Latency, bandwidth, packet loss, and MTU.
- Network segmentation and trust boundaries.

### Identity and Access

- Workforce and workload identities.
- Federation, SSO, and role mapping.
- Least privilege and separation of duties.
- Service accounts and machine credentials.
- Secrets managers, KMS/HSM, and key rotation.
- Break-glass, JIT access, and auditing.
- Access reviews and deprovisioning.

### Governance and Policy

- Account/subscription/project hierarchy.
- Resource naming and tagging.
- Policy as code and guardrails.
- Budgets, quotas, and cost allocation.
- Audit logs and retention.
- Region restrictions and data residency.
- Vulnerability/patch management.
- Backup policies and disaster recovery.

### Landing Zone Acceptance

Provisioning resources alone is insufficient. Test connectivity, identity, policy denials, logging, alerting, backups, and deployments. Evidence must identify target account/project, region, versions, and reviewers.

## 6. Assessing Application and Platform Compatibility

Applications can rely on quirks of legacy infrastructure. Verify compatibility before copying workloads.

### Runtime and Operating System

- OS family/version and package dependencies.
- Kernel features, syscalls, and filesystem semantics.
- Locale, timezone, and character encoding.
- Time synchronization and certificate trust stores.
- Process models, signal handling, and shutdown behavior.
- Runtime/library versions and native extensions.

### Containers/Orchestration

- Image architectures and base images.
- Container privileges, capabilities, and seccomp.
- Volume mounts, storage drivers, and permissions.
- Ingress/service discovery and DNS.
- Resource requests/limits, scheduling, and disruption budgets.
- Secret/config injection.
- Liveness/readiness/startup probes.
- Autoscaling signals and rollout behavior.

### Database Compatibility

- Engines/versions/extensions and SQL dialects.
- Collations, timezones, precision, and encodings.
- Transaction isolation and locking behavior.
- Indexes, query plans, and execution statistics.
- Stored procedures, triggers, and sequences.
- CDC/replication support.
- Backup formats and restore compatibility.

### Managed Service Differences

When moving to managed databases, queues, or object storage, verify:

- API/feature parity and unsupported features.
- Quotas, connection limits, and throttling.
- Maintenance windows and automatic upgrades.
- Failover behaviors and endpoint changes.
- Backup ownership, retention, and restore procedures.
- Encryption keys, access policies, and auditing.
- Support boundaries between provider and internal teams.

### Compatibility Matrix

Build a matrix mapping workloads, target services, tests, and outcomes. Every incompatibility needs an owner, mitigation, and decision: fix pre-migration, accept conditionally, redesign, or exclude from scope.

## 7. Security, Privacy, and Compliance During Migration

Moving data and workloads introduces extra copies, transit paths, and temporary privileges. Security must span from discovery through legacy decommission.

### Data Classification and Residency

- Data classifications and owners.
- Permitted storage regions/locations.
- Cross-border transfer rules.
- Encryption in transit and at rest.
- Key management and segregation.
- Retention, deletion, and legal holds.
- Data masking/synthetic data for tests.
- Audit trails and access to evidence.

### IAM and Credential Migration

- Map legacy principals/roles to target identities.
- Prune broad permissions or obsolete roles.
- Transition service accounts to workload identities where feasible.
- Rotate secrets, API keys, certificates, and tokens.
- Never copy legacy credentials to the target without review.
- Run positive and negative authorization tests.
- Verify break-glass and audit logging.
- Revoke temporary migration privileges upon completion.

### Networking and Security Boundaries

- Verify ingress/egress paths.
- Update allowlists and firewalls per least privilege.
- Check TLS/mTLS and certificate trust.
- Trace data paths between source and target.
- Verify private connectivity and routing.
- Ensure logs never leak secrets or sensitive payloads.

### Security Validation

Execute threat modeling/change impact reviews, vulnerability scans, configuration assessments, access reviews, and tests of key controls. Tie results to target versions and configs. Never use generic provider compliance certificates as proof that your tenant/account is securely configured.

### Security Gates

Wrong data residency, uncontrolled privileged access, exposed secrets, or missing audits on critical operations can be hard gates per policy. Predefine who can halt the migration and which gaps cannot be waived via routine risk acceptance.

## 8. Planning Data Migration

Data is typically the hardest migration element to reverse. Plans must guarantee completeness, consistency, integrity, confidentiality, and recoverability.

### Selecting a Method

- Offline export/import: simpler, requires sufficient downtime.
- Snapshot/restore: works when platforms and formats match.
- Bulk copy plus delta sync: bulk transfer first, followed by incremental changes.
- Continuous replication/CDC: minimizes downtime; requires managing lag and consistency.
- Application-level migration: moves via APIs or business logic.
- Dual-write: use only with proven idempotency, ordering, conflict resolution, and reconciliation designs.

### Data Migration Plan

Document:

- Datasets, sources/targets, and owners.
- Volumes, row/object counts, and growth.
- Schema mappings and transformations.
- Encryption and transfer paths.
- Copy ordering and dependencies.
- Throughput estimates and durations.
- Replication/CDC lag thresholds.
- Validation queries and checksums.
- Cutover freezes/write fencing.
- Reconciliation and exception handling.
- Retention/deletion of temporary copies.

### Verifying Integrity

Never compare total byte sizes alone. Depending on data type, check:

- Record/object counts.
- Partition or object checksums/hashes.
- Primary keys and uniqueness.
- Referential integrity.
- Aggregates along business dimensions.
- Sample records and boundary cases.
- Transaction states and sequences.
- Event ordering, duplicates, and missing messages.
- Timestamps/timezones and precision.

### Consistency and Replication Lag

Set acceptable lag thresholds, measurement methods, and stop conditions. Before cutover, prove deltas applied up to the target watermark and old write paths are controlled.

### Data Rollback

Once the target receives writes, reverting to the legacy source risks losing new data or causing split-brain. Define:

- When the legacy source is fenced.
- How post-cutover writes sync back.
- Which system is authoritative in each phase.
- How rollbacks reconcile data.
- The exact point when rollback is no longer safe.

Never claim data rollback is possible without a proven method to preserve or reverse new writes.

## 9. Network, DNS, and Traffic Transition

Traffic cutover requires coordinating apps, networking, identity, and consumers. A standalone DNS change does not guarantee instant client switchover or timely closure of existing connections.

### Network Preparation

- Verify source-to-target routes.
- Test bandwidth, latency, packet loss, and MTU.
- Check firewalls, allowlists, and security groups.
- Test DNS resolvers and caching behavior.
- Verify load balancer health and connection draining.
- Check TLS certificates and trust chains.
- Estimate egress costs and connection caps.

### DNS and Endpoint Changes

Before switching:

- Identify record owners and TTLs.
- Lower TTLs early enough if permitted.
- Check whether clients cache DNS locally.
- Account for connection pools and long-lived connections.
- Prepare old/new endpoints and traffic visibility.
- Plan DNS rollback and propagation windows.

DNS rollbacks do not instantly move all clients back. Open connections, caches, and sticky resolvers may linger on prior addresses.

### Traffic Shifting

Mechanisms include:

- Load balancer weights.
- API gateway routing.
- Weighted DNS records.
- Service mesh traffic policies.
- Tenant/capability routing.
- Feature flags or app configuration.

Pick methods backed by telemetry showing where traffic actually lands. Record percentages and promotion criteria for each step.

### Consumers and External Integrations

Notify and verify consumers:

- API clients and partners.
- Webhook destinations.
- Scheduled/batch jobs.
- Message producers/consumers.
- Reporting/exports.
- Monitoring probes and support integrations.

Never shut down the legacy system while consumers still send traffic or scheduled jobs remain unmigrated.

## 10. Assessing Target Capacity, Performance, and Cost

A new platform may have faster CPUs yet higher storage latency, different networking, or tighter quotas. Measure end to end under representative workloads.

### Capacity Assessment

- Peak/burst requests and concurrency.
- CPU/memory/storage/network headroom.
- Database IOPS, connections, and storage growth.
- Queue throughput and consumer concurrency.
- Autoscaling lag, quotas, and max limits.
- Capacity upon losing a node/zone/region.
- Shared resource contention and noisy neighbors.
- Vendor rate limits and connection caps.

### Performance Validation

Execute:

- Baseline tests comparing source vs. target.
- Load tests matching average/peak profiles.
- Stress tests locating saturation points.
- Burst tests checking scaling responsiveness.
- Soak tests uncovering leaks or long-term degradation.
- Dependency latency/failure tests.
- Batch window and data processing tests.

Keep workloads, data shapes, and measurement methods consistent when comparing. Where target topologies differ, document differences and interpret results carefully.

### Cost and Operational Economics

Evaluate:

- Compute, storage, network egress, and managed service fees.
- Licenses, support tiers, and premium features.
- Backup, replication, and DR costs.
- Observability ingestion/retention.
- Data transfer and migration tooling.
- Coexistence/parallel run expenses.
- Minimum commitments, reservations, and exit fees.
- Cost scaling with traffic or data growth.

Assign owners, tagging, budget alerts, and cost review cadences. Never evaluate cost solely by compute unit pricing.

### Capacity Gate

Target capacity must leave headroom for peaks, failovers, and growth per risk appetite. If capacity passes only under zero-fault or zero-burst assumptions, state limits and bound scope accordingly.

## 11. SLIs/SLOs and Observability on New Infrastructure

Never assume legacy dashboards and alerts automatically work post-migration. Agents, exporters, labels, log pipelines, trace contexts, and alert destinations can all change.

### SLI/SLO Continuity

Ensure definitions still capture business journeys:

- Availability per relevant transaction or request.
- Latency per operation and dependency.
- Error rates and timeouts.
- Freshness/completion for async processing.
- Data correctness and reconciliation.
- Measurement windows, denominators, and exclusions.

If instrumentation changes, run in parallel or cross-compare metrics before/after to spot measurement drift.

### Monitoring Coverage

- Host/container/platform health.
- Application and business metrics.
- Databases, brokers, storage, and networking.
- Vendor statuses/quotas/throttling.
- Backups/replication/restores.
- IAM, certificate, and secret expirations.
- Deployments, config drift, and audit events.
- Telemetry pipeline health.

### Alert Readiness

- Alert rules migrated and tested.
- Severities, owners, and routing accurate.
- Primary/secondary on-call receive pages.
- Runbook links point to target environments.
- Thresholds calibrated to target metrics.
- Missing telemetry and silent failures detected.
- Noise and false negatives reviewed.

### Source-vs.-Target Comparison Dashboards

During coexistence, dashboards should display:

- Traffic split across platforms.
- Errors/latencies by source and target.
- Data replication lag.
- Business transaction completion.
- Capacity/quotas and costs.
- Incidents/alerts by environment.

Avoid mixing metrics from both sides if formulas or labels differ.

## 12. Backup, Restore, Disaster Recovery, and Resilience

A new provider may offer managed backups, yet configuration, retention, encryption keys, restores, and verification often remain the customer's responsibility.

### Clarifying Shared Responsibility

Document what the provider owns vs. what the customer owns:

- Physical infrastructure and underlying availability.
- Managed control planes.
- Application/data backups.
- Encryption keys and access.
- Configuration backups.
- Restore execution and data validation.
- Regional failover and business continuity.
- Auditing and incident notifications.

Never assume backup/DR is ready simply because the target service has a snapshot button.

### Recovery Acceptance

Verify:

- Backup coverage and schedules.
- Retention/immutability.
- Restore permissions and key availability.
- Restore duration and data integrity.
- RTO/RPO against approved targets.
- Replication lag and failover behavior.
- Failback and reconciliation.
- Recovery runbooks, owners, and escalation.

### Failure-Domain Reviews

Map shared dependencies across compute, storage, identity, DNS, KMS, control planes, and networking. Two regions may still rely on one identity provider or key service, creating common-mode failures.

### Exercises

Run restore/failover rehearsals in suitable environments with approvals and blast-radius controls. Record durations, statuses, data validations, errors, and action items. Provider SLAs do not replace workload-specific exercises.

## 13. Assessing Vendors and Support Models

Switching providers changes both contracts and support workflows. Operations must know when to engage the provider, what details to supply, and where support boundaries end.

### Vendor Due Diligence

- Service availability and SLAs.
- Support tiers, coverage hours, and response targets.
- Severity definitions and escalation paths.
- Maintenance notices and deprecation policies.
- Quotas, rate limits, and capacity requests.
- Data residency, processing, and subprocessors.
- Security certifications and audit reports.
- Incident notifications and communications.
- Backup/DR commitments and limits.
- Contract terms, renewals, exit clauses, and data export.

### Support Readiness

- Provision support accounts and verify permissions.
- Designate authorized contacts.
- Test opening cases and severity escalations.
- Verify provider status pages and notifications.
- Prepare standard incident evidence bundles.
- Clarify handoffs among service teams, platform teams, and vendors.

### Exit Strategy

Even while onboarding a new provider, understand how to leave it later:

- Data export formats and throughput.
- Proprietary API/feature dependencies.
- Contract lock-in and exit fees.
- Key ownership and data deletion guarantees.
- Migration tooling and portability.
- Support during exit transitions.

Do not declare a migration successful if the organization loses the ability to access or export essential data.

## 14. Testing and Pre-Cutover Rehearsals

Rehearsals validate plans in a repeatable sequence and measure real timings. Reviewing a runbook on paper does not prove operators can execute it inside a cutover window.

### Test Strategy

- Component compatibility tests.
- Integration/contract tests.
- Data migration and reconciliation tests.
- Performance/capacity tests.
- Security/access tests.
- Network/DNS/connectivity tests.
- Backup/restore/failover tests.
- Monitoring/alert/paging tests.
- Cutover and rollback rehearsals.
- Business acceptance/UAT.

### Controlled Rehearsals

Prepare:

- Representative environment and dataset.
- Target-matched versions/configs.
- Executors, reviewers, and decision authorities.
- Start/stop conditions.
- Timings and dependencies.
- Evidence capture.
- Cleanup and reset steps.

Measure step durations, manual steps, missing permissions, script errors, data drift, and post-cutover verification time.

### Failure Rehearsals

Depending on risk, test:

- Interrupted data transfers.
- Replication lag exceeding thresholds.
- Insufficient target capacity.
- Incomplete DNS propagation.
- Credential/certificate failures.
- Vendor throttling or service degradation.
- Failed data validation.
- Incomplete rollbacks.

Never run fault injection against production or shared systems without explicit approval and blast-radius controls.

### Cutover Entry Criteria

- Inventories and dependencies confirmed.
- Target environment and security gates passed.
- Data migration rehearsal succeeded.
- Business journeys and integration tests passed.
- Capacity/performance met targets.
- Monitoring, alerts, and on-call verified active.
- Restore/rollback plans reviewed and suitably rehearsed.
- Vendors/support and owners ready.
- Open risks remediated or formally accepted.

## 15. Building the Cutover Plan

The cutover plan sequences shifting traffic, data authority, and operational ownership from source to target. It requires a commander, checkpoints, stop conditions, and per-step evidence.

### Cutover Roles

- Migration lead: overall coordination and timeline.
- Service owner: accountable for business outcomes.
- Technical leads: application, database, network, platform, and security.
- Data lead: replication, freezes, final sync, and validation.
- Operations/SRE: monitoring, incidents, and rollbacks.
- Business validator: confirms transactions and business operations.
- Vendor contact: coordinates provider support if needed.
- Decision authority: decides continue, hold, or roll back.

### Cutover Timeline

Structure into phases:

1. Readiness confirmation and go/no-go.
2. Change freeze or restricted change window.
3. Pre-cutover health checks.
4. Backups/snapshots and recovery point confirmation.
5. Final delta sync and lag verification.
6. Write-path fencing or write-authority transfer.
7. Planned endpoint/traffic shifting.
8. Smoke tests and business validation.
9. Monitoring SLIs/SLOs and data consistency.
10. Decision to expand, hold, or roll back.
11. Handover and start of hypercare.

### Checkpoints

Each checkpoint specifies:

- Expected state.
- Evidence to capture.
- Confirming owner.
- Time budget.
- Continue criteria.
- Stop conditions.
- Decision authority.

### Communication

Notify customers, support, internal consumers, vendors, and on-call beforehand. Prepare status updates, incident channels, and spokespersons. State expected windows, impacts, required user actions, and support channels.

## 16. Designing Rollback and Contingencies

Rollback is a conditional technical and business procedure. Never write just "point DNS back to the old system."

### Rollback Triggers

- Business transaction failures exceed thresholds.
- Data integrity or reconciliation fails.
- SLIs/SLOs breach stop thresholds.
- Security/access controls malfunction.
- Target capacity or dependencies fall short.
- Critical alerts or telemetry fail.
- Cutover exceeds approved time budgets.
- A mandatory prerequisite fails to complete.

### Rollback Procedure

Record:

- Who holds authority to order rollback.
- Trigger timings and conditions.
- How writes/traffic are halted.
- How endpoints/routing revert.
- Handling of in-flight transactions.
- Synchronizing or reconciling newly written data.
- Restoring credentials/configs if altered.
- Verifying health and business journeys on source.
- Notifying stakeholders.
- Evidence confirming rollback completion.

### Rollback Boundary

Identify when safe rollback expires, for example:

- New schemas break legacy source compatibility.
- Target received writes that cannot reverse-replicate.
- Consumers triggered external side effects.
- Source was decommissioned or licenses expired.
- DNS/client caches or external integrations cannot revert quickly.

Once rollback is infeasible, alternate contingencies take over: forward-fixes, failovers, restores, reconciliations, or degraded modes. State clearly when responses shift from rollback to contingency.

### Rehearsing Rollback

Execute rollback steps and time them. Verify permissions, endpoints, scripts, data reconciliation, and decision authorities. Where full rehearsal is impossible, document limitations and residual risks.

## 17. Handover and Operations Team Readiness

Operations must understand the target platform and know how to support the workload post-migration before the migration team exits hypercare.

### Handover Package

- Updated service profiles and architecture/dependency maps.
- Source/target inventories and owners.
- Network, identity, access, and secret references.
- Deployment/configuration procedures.
- SLIs/SLOs, dashboards, and alert inventories.
- Runbooks, incident, rollback, and recovery guides.
- Backup/restore and DR responsibilities.
- Vendor contracts/support/escalation paths.
- Capacity/quota/cost models.
- Known issues, residual risks, and open actions.
- Change history and evidence repository.

### Access Readiness

- Primary/secondary on-call hold required permissions.
- Break-glass/JIT access tested.
- Vendor support accounts and entitlements active.
- Temporary migration privileges carry expirations.
- Legacy credentials scheduled for revocation.
- Audit logs accessible.

### Knowledge Transfer

Conduct:

- Architecture walkthroughs.
- Dashboard/alert walkthroughs.
- Incident tabletop scenarios.
- Runbook exercises.
- Restore/rollback walkthroughs.
- Shadow and reverse-shadow exercises as appropriate.

Receivers must perform key tasks hands-on to prove capability rather than merely attending presentations.

### Operations Acceptance

Record receivers, scope, effective dates, documents, access, known issues, and open conditions. If operations cannot assume ownership due to missing access or runbooks, log a finding and adjust the decision accordingly.

## 18. Go/No-Go and Migration Gates

Go/no-go decisions must rely on pre-agreed gates and evidence at decision time.

### Reference Gates

| Gate | Conditions to prove |
|---|---|
| Scope/discovery | Workload, consumer, data, and dependency inventories owner-confirmed |
| Target platform | Landing zone, networking, identity, policies, and resources ready |
| Security/compliance | Data residency, access, encryption, auditing, and mandatory controls pass |
| Data | Copy/replication, integrity, consistency, and recovery points pass |
| Application | Compatibility, integrations, and business journeys pass |
| Capacity/performance | Peak/burst, headroom, quotas, and latencies meet targets |
| Observability | Dashboards, alerts, paging, logs/traces, and telemetry health work |
| Recovery | Backup/restore, rollback/contingencies, and RTO/RPO have evidence |
| Operations/vendor | Owners, on-call, runbooks, support, and escalations ready |
| Change/cutover | Timelines, roles, communication, checkpoints, and decision authority clear |

### Go

Proceed only when:

- Mandatory gates pass.
- Data validation passes.
- No unresolved critical defects lack valid risk acceptance.
- Target has sufficient capacity and resilience.
- Monitoring and incident response operate properly.
- Cutover/rollback/contingencies reviewed and rehearsed.
- Operations and vendor support ready.
- Evidence is traceable and matches exact releases/configs.

### No-Go

Examples:

- Inventory missing critical dependencies.
- Security/data residency unconfirmed.
- Data mismatches or replication lag over limits.
- Business journeys or integrations failing.
- Target lacks sufficient capacity.
- Backup/restore or rollback infeasible.
- Missing on-call/owners or vendor escalation.
- Essential evidence missing or out of scope.

### Conditional Go

Use only if policy permits and risks can be bounded:

- Canary or limited tenant/region cohort.
- High-risk features/capabilities disabled.
- Enhanced monitoring and dedicated on-call.
- Traffic caps and quota guardrails.
- Measurable stop/rollback triggers.
- Actions with owners and deadlines.

Never use Conditional Go to bypass hard gates for security, data integrity, or mandatory obligations.

## 19. Hypercare and Post-Migration Stabilization

After cutover, enforce an elevated support period to catch regressions, resolve issues, and verify stable target operations.

### Hypercare Plan

Specify:

- Duration and scope.
- Migration team, service owner, and operations lead.
- Primary/secondary on-call and vendor contacts.
- Dashboards, alerts, and business validation.
- Review cadence and communication channels.
- Incident severities and escalations.
- Exit criteria and authority to extend.

### What to Monitor

- Business transaction success and data reconciliation.
- SLIs/SLOs, latency, errors, and availability.
- CPU/memory/storage/network and quotas.
- Queue backlogs and downstream freshness.
- Dependency/vendor health.
- Alert volume, acknowledgements, and false positives.
- Incidents, manual interventions, and toil.
- Backups, restores, replication, and recovery.
- Actual vs. estimated costs.

### Exit Criteria

- SLIs/SLOs stable across a representative observation window.
- Zero uncontrolled critical/high issues.
- Data reconciliation complete.
- Backup/restore and recovery verified.
- Alerts, runbooks, on-call, and vendor escalation functional.
- Owners formally accept accountability.
- Open actions have owners, due dates, and risk decisions.
- Documentation and sources of truth updated.

Never end hypercare simply because a calendar date arrived. For batch or seasonal workloads, observation windows must span relevant cycles.

## 20. Example: Migrating Order Service to a New Cloud Provider

Suppose Order Service currently runs on private cloud using a relational database, message broker, and payment provider. The organization wants to move compute, database, and broker to a new provider to expand regions and standardize platforms.

### Scope and Discovery

- API and order-processing workers.
- Transactional database and schemas.
- Inventory and notification message topics/consumers.
- Payment integrations and webhooks.
- DNS, certificates, secrets, and IAM.
- CI/CD, artifact registries, and monitoring.
- Backups, restores, and support workflows.

### Key Risks

| Risk | Impact | Verification |
|---|---|---|
| Database migration drops records | Wrong order or payment states | Counts, checksums, business reconciliation |
| Increased network latency | Higher p95 and timeouts | Cross-region end-to-end load tests |
| Broker ordering differences | Inventory processes out of order | Contract, ordering, and replay tests |
| Wrong IAM mappings | Service blocked or over-privileged | Positive/negative access tests |
| Low provider quotas | Peak throttling | Quota confirmation and burst tests |
| Rollback loses new writes | Post-cutover data loss | Reverse replication/reconciliation rehearsal |

### Approach

1. Provision landing zone, networking, identity, logging, and policies.
2. Deploy application and managed services on target.
3. Run integration, performance, security, and recovery tests.
4. Bulk-copy database, then enable CDC/delta sync.
5. Run parallel validation; avoid dual-write without conflict controls.
6. Rehearse freeze, final sync, write fencing, and traffic shift.
7. Shift canary traffic, verify transactions and telemetry.
8. Expand at checkpoints as gates pass.
9. Retain source during the approved rollback window.
10. Exit hypercare once operations accepts handover.

### Illustrative Decision

Suppose performance tests pass while data reconciliation shows discrepancies on a group of orders. That triggers the data integrity gate, resulting in a No-Go for write cutover. The team investigates, reconciles, and re-runs validation. Only once data passes, rollback paths work, and on-call exercises pass does the ORR revisit Go.

This example demonstrates good performance never compensates for bad data; every gate must pass per approved risk tolerances and criteria.

## 21. Sample Migration Readiness Record

The YAML below shows how to track scope, gates, owners, and evidence:

~~~yaml
migration_readiness:
  id: "MIG-ORDER-CLOUD-006"
  service: "order-service"
  source:
    platform: "private-cloud"
    region: "dc-primary"
  target:
    provider: "new-cloud-provider"
    region: "region-a"
  migration_strategy: "bulk-copy-plus-cdc"
  migration_lead: "platform-migration-owner"
  service_owner: "order-service-owner"
  scope:
    components:
      - "order-api"
      - "order-worker"
      - "order-database"
      - "message-broker"
    integrations:
      - "payment-provider"
      - "inventory-service"
gates:
  - id: "GATE-SECURITY"
    status: "pass"
    evidence_ref: "TARGET-SECURITY-REVIEW-006"
    owner: "security-owner"
  - id: "GATE-DATA"
    status: "blocked"
    evidence_ref: "ORDER-RECONCILIATION-006"
    owner: "database-owner"
    finding: "FINDING-DATA-MISMATCH-006"
  - id: "GATE-OPERATIONS"
    status: "in-progress"
    evidence_ref: null
    owner: "operations-lead"
cutover:
  window: "approved-maintenance-window"
  rollback_trigger: "business-data-validation-failed"
  rollback_authority: "migration-decision-owner"
decision:
  status: "no-go"
  authority: "release-go-no-go-authority"
  rationale: "Mandatory data gate is not yet satisfied"
  next_review_condition: "Reconciliation passes and evidence is reviewed"
~~~

Provider names, regions, IDs, and statuses are illustrative. Real records must link to active test reports, change records, evidence repositories, and current owners.

## 22. Evidence Required for Operational Readiness Reviews

The ORR must confirm the migration satisfies not just technical completion, but business and operational needs on the target.

| Evidence | What to confirm |
|---|---|
| Business case and scope | Drivers, benefits, in-scope/out-of-scope components |
| Source inventory | Workloads, data, consumers, dependencies, and owners |
| Target architecture/landing zone | Compute, networking, identity, policies, and failure domains |
| Compatibility assessment | Runtimes, databases, brokers, storage, and vendor features |
| Security/privacy review | Data residency, encryption, IAM, secrets, audits, compliance |
| Data migration plan | Method, volume, lag, validation, freezes, reconciliation |
| Performance/capacity report | Peak/burst, headroom, quotas, and costs |
| SLIs/SLOs/observability | Metric continuity, dashboards, alerts, and paging |
| Backup/restore/DR evidence | RTO/RPO, restores, failovers, and failbacks |
| Rehearsal report | Cutover timing, operator steps, failures, and rollbacks |
| Vendor/support record | SLAs, entitlements, escalations, and exit terms |
| Cutover/rollback plan | Timelines, roles, checkpoints, triggers, and authority |
| Handover package | Runbooks, owners, access, support, and open risks |
| Go/no-go record | Gate statuses, residual risks, and decisions |
| Hypercare/exit review | Production evidence, actions, and operational acceptance |

### ORR Questions

- Does the inventory capture batches, consumers, vendors, and infrequent dependencies?
- Was the target landing zone validated through real tests?
- Does data migration have completeness, integrity, and consistency evidence?
- Is the rollback boundary known once target accepts writes?
- Have networking, DNS, IAM, and certificates been tested from the client perspective?
- Do capacity and quotas cover peaks, bursts, and failovers?
- Do SLIs/SLOs continue measuring critical business journeys post-switch?
- Have alerts, dashboards, runbooks, and paging been tested on target?
- Do restores and recovery hit RTO/RPO targets?
- Are vendor support and shared responsibilities clear?
- Have operations practiced and accepted ownership?
- Are gates, residual risks, and decision authorities clear?

## 23. Migration Readiness Assessment Checklist

Before presenting for go/no-go:

- [ ] Business drivers, scope, and success criteria approved.
- [ ] Source workloads, data, integrations, and consumer inventories confirmed.
- [ ] Dependency graph and owners updated.
- [ ] Migration strategy and coexistence model justified.
- [ ] Target landing zone, networking, and identity ready.
- [ ] Compatibility and unsupported features evaluated.
- [ ] Security, privacy, residency, and compliance gates passed.
- [ ] Data migration, replication, integrity, and reconciliation rehearsed.
- [ ] Write authority, freezes, and rollback boundaries defined.
- [ ] Capacity, performance, quotas, and costs assessed.
- [ ] SLIs/SLOs, dashboards, alerts, and telemetry pipelines working.
- [ ] Backup/restore, DR, and failover evidence meet targets.
- [ ] Vendor SLAs, support, escalation, and exit paths confirmed.
- [ ] Cutover timeline, checkpoints, communication, and decision authority clear.
- [ ] Rollback/contingencies rehearsed with stop triggers.
- [ ] Runbooks, access, on-call, and operations handover ready.
- [ ] Open risks have owners, mitigations, due dates, and approvals.
- [ ] Hypercare cadence and exit criteria defined.
- [ ] ORR evidence pack complete and traceable.

## 24. Common Mistakes

### Inventorying Only Compute While Missing Consumers

Batches, webhooks, reports, vendor callbacks, and scheduled jobs may not appear on core diagrams. Use telemetry and owner interviews to complete inventories.

### Treating Successful Data Copies as Successful Data Migrations

Copying bytes does not prove completeness, consistency, or business correctness. Run checksums, reconciliations, and business validations.

### Assuming Rollback Is Just Changing DNS

New writes, open connections, DNS caches, and side effects complicate rollbacks. Define rollback boundaries and data reconciliation.

### Relying Solely on Provider SLAs

SLAs do not prove your specific workload meets SLOs or your tenant is properly configured. Run synthetic, load, recovery, and operational exercises.

### Neglecting On-Call Access Checks

Migration teams may hold admin access while operations lacks basic permissions. Test with primary/secondary on-call identities and revoke temporary privileges post-cutover.

### Ending Migration Once Traffic Shifts

Handover, hypercare, data reconciliation, costs, and open risks still need closure. Completing cutover does not equate to stabilized readiness.

### Having No Viable Retreat Path

Where rollback becomes unsafe, prepare pre-defined forward-fix or recovery contingencies. Never discover the point of no return unexpectedly mid-cutover.

## Conclusion

Evaluating migrations to new infrastructure or providers starts with business outcomes and complete inventories, followed by verifying target architecture, security, data, networking, capacity, observability, recovery, and support models. Migration, cutover, and rollback strategies must align with criticality, downtime tolerance, data consistency, and reversibility.

A migration is ready only when gates have evidence, data is verified, operations holds access and competency, vendor/support paths are clear, and hypercare/exit criteria are in place. The ORR uses that evidence to decide Go, No-go, or Conditional Go within approved scope, enabling platform transitions while safeguarding service safety and resilience.
