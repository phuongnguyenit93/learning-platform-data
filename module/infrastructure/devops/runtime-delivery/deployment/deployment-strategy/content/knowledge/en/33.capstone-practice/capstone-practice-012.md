# Finalizing Deployment Reports, Cleaning Up Legacy Versions, and Handing Over Operations

## 1. Objectives of the Release Closure Phase

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or the cloud.

A deployment is not finished when the deploy command returns success or when 100% of traffic shifts to the new version. Teams must prove the new version runs stably, archive evidence, verify business and data conditions, close the rollback window per policy, safely clean up legacy resources, and hand over operations to the service's owning team.

This phase delivers four outcomes:

1. **Deployment report:** documents versions, scope, timing, traffic, metrics, incidents, decisions, and outcomes.
2. **Release acceptance:** confirms health, SLO, business outcome, data integrity, and security gates passed.
3. **Controlled cleanup:** reclaims temporary resources and legacy versions once rollback dependencies end.
4. **Operations handover:** equips the next on-call shift with dashboards, alerts, runbooks, owners, access permissions, and required context.

Cleaning up old versions too early destroys rollback capability. Keeping all legacy resources indefinitely inflates cost, attack surface, and operational complexity. Learners must determine exactly what to keep, what to reclaim, and which conditions authorize each action.

After this lesson, learners can:

- Consolidate evidence across pipelines, Kubernetes/cloud, monitoring, and business systems.
- Write a deployment report with clear metrics, timelines, and decisions.
- Distinguish release deployed, release accepted, and rollback window closed.
- Verify rollback readiness before deleting legacy resources.
- Clean up ReplicaSets, images, VMs, function versions, routes, flags, and credentials per policy.
- Retain artifacts, audits, and data needed for investigation.
- Hand over service ownership, on-call, dashboards, alerts, and runbooks.
- Verify access permissions and escalation paths.
- Close change/release records and update inventories per process.
- Perform reproducible, verifiable lab cleanup.

## 2. Distinguishing Completion Milestones

Never use a single status to represent every stage.

| Status | Meaning | Remaining Work Possible |
|---|---|---|
| Deployed | New artifact deployed to target environment | Health checks, traffic validation, business checks |
| Traffic shifted | Traffic moved as planned | Observation, metric comparison, error handling |
| Technically healthy | Pods/VMs/functions and dependencies pass health gates | Business/data/security verification |
| Release accepted | Owner confirms acceptance gates pass | Maintain rollback window per policy |
| Rollback window closed | Fast rollback to legacy version no longer required | Legacy resource cleanup may begin |
| Cleanup complete | Temporary resources reclaimed and verified | Handover and evidence archival |
| Operations handed over | Operations team holds permissions, info, and responsibility | Routine operational monitoring |

A release can be deployed without being accepted. A release can be accepted while the rollback window remains open. Cleanup begins only once per-resource preconditions are checked, not merely because release status switched to accepted.

### 2.1. Deployment Complete Does Not Mean Service Healthy

A rollout command can finish while:

- p99 latency breaches SLO.
- Specific tenants or regions experience errors.
- Queue backlog grows.
- Background jobs remain incomplete.
- Data reconciliation still shows mismatches.
- Alert routing is unconfigured.
- The system lacks capacity for peak traffic.

Always combine control-plane status with data-plane and business-workflow metrics.

### 2.2. Release Accepted Does Not Mean Rollback Is Unnecessary

A release may run smoothly for 30 minutes yet still not have traversed hourly batch jobs, payment settlements, reconciliation cycles, or longer business intervals. The rollback window must reflect RTO, traffic patterns, business cycles, event delays, and data compatibility.

### 2.3. Cleanup Complete Does Not Mean Erasing All Traces

Artifact digests, release manifests, deployment histories, audit logs, incident evidence, and reports may require retention under policy. Cleanup targets no-longer-needed operational resources, not removing audit or investigation evidence.

## 3. Gathering Post-Deployment Evidence

### 3.1. Evidence Sources

A report may pull from:

- CI/CD pipeline: build ID, artifact digest, approvals, stage results.
- Deployment controller: revisions, ReplicaSets, rollout conditions.
- Kubernetes/cloud control plane: Pods, VMs, functions, routes, health states.
- Gateway/load balancer/service mesh: traffic share, upstream errors, connection resets.
- Metrics/traces/logs: latency, errors, saturation, dependency health.
- Business systems: order completion, payment success, reconciliation.
- Database: schema version, migration status, replication lag, data validation.
- Security systems: access decisions, secret rotations, policy changes.
- Incident/change management: alerts, approvals, incident timelines, owners.

Every metric needs a source, timeframe, and definition. Never mix metrics from different windows as if comparing identical measurements.

### 3.2. Release Identity

Bind all evidence to one consistent release identity:

- Release ID.
- Service name.
- Environment and region.
- Source commit.
- Build ID.
- Artifact/image digest.
- Deployment revision.
- Config version.
- Feature flag state.
- Database migration version.
- Start/end timestamps in UTC.
- Change/approval reference.

Never record only an image tag like `v2.4.0` if tags can be overwritten. Use immutable digests or artifact IDs to pinpoint exactly what ran.

### 3.3. Timeline

The timeline should include:

1. Change approved.
2. Artifact build and scan completed.
3. Deployment started.
4. New Pods/VMs/functions started.
5. Health checks passed.
6. Traffic shift started and each step completed.
7. Business validation completed.
8. Release accepted.
9. Rollback window opened/closed.
10. Cleanup approved and executed.
11. Handover confirmed.

If pauses, rollbacks, or incidents occurred, record timestamps, decision makers, reasons, and outcomes.

### 3.4. Do Not Use Dashboard Screenshots as Sole Evidence

Dashboard screenshots help, yet must be paired with:

- Metric queries or time-bounded dashboard links.
- Sample counts.
- Label/version filters.
- Alert history.
- Pipeline/deployment events.
- Log/trace references.
- Business reconciliation results.

If dashboards later change or retention expires, the release record still needs key numeric values and retrievable source references.

## 4. What Must a Deployment Report Answer?

A complete report helps reviewers or on-call engineers answer:

- What was deployed, where, and for whom?
- Which versions ran before and after?
- Which rollout strategy was used?
- Along what timeline did traffic shift?
- How did SLOs and business metrics change?
- Were there any errors, pauses, retries, rollbacks, or exceptions?
- Did databases, events, sessions, and caches remain compatible?
- Did security/access policies change?
- Was rollback rehearsed or verified?
- Which legacy resources remain retained and why?
- What conditions authorize cleanup?
- Who owns operations after handover?

### 4.1. Summary Information

- Service and release ID.
- Environment/region.
- Release owner and operator.
- Artifact digest.
- Strategy: Recreate, Rolling Update, Blue-Green, or Canary.
- Planned/actual start and finish.
- Outcome: accepted, accepted with follow-up, paused, rolled back, or rejected.

### 4.2. Scope of Change

Explicitly document:

- Application code.
- Runtime/base image.
- Configuration.
- Infrastructure/resources.
- Database schema/data migrations.
- Event/API contracts.
- Feature flags.
- Network/security policies.
- Secret/certificate references.
- Dependencies or external integrations.

If a release changes only code without touching schemas, explicitly note that schema changes were confirmed absent or unnecessary. Never leave fields blank forcing readers to guess.

### 4.3. Metrics and Outcomes

Compare baseline, rollout peak, and post-rollout:

| Metric | Baseline | Rollout Peak | Post-Rollout | SLO/Guardrail | Conclusion |
|---|---:|---:|---:|---:|---|
| Request rate |  |  |  |  |  |
| 5xx ratio |  |  |  |  |  |
| Timeout ratio |  |  |  |  |  |
| p95 latency |  |  |  |  |  |
| p99 latency |  |  |  |  |  |
| CPU/memory |  |  |  |  |  |
| Available capacity |  |  |  |  |  |
| DB connections |  |  |  |  |  |
| Queue age/lag |  |  |  |  |  |
| Business success |  |  |  |  |  |
| Data mismatch |  |  |  |  |  |

Values must come from the same service/version/environment in consistent units. Mark unavailable or inapplicable metrics explicitly instead of filling in `0`.

### 4.4. Exceptions and Follow-Ups

Each issue needs:

- Description.
- Severity/impact.
- Start/end times.
- Affected versions/regions/tenants.
- Root cause if identified.
- Mitigation.
- Owner.
- Follow-up ticket and deadline.
- Whether acceptance is impacted.

Never mark an issue resolved simply because an alert auto-cleared. Confirm symptoms stopped and follow-up actions have assigned owners.

## 5. Acceptance Gates Before Closing a Release

### 5.1. Infrastructure Gate

- Deployment/VMs/functions at desired state.
- Readiness and target health pass.
- Replica/instance capacity sufficient.
- No abnormal restarts or crashes.
- CPU, memory, network, and storage retain headroom.
- Dependency connections stable.
- Autoscalers and quotas operate properly.
- Routes/endpoints point to the right version.
- No unexpected probe flapping or pending resources.

### 5.2. Reliability and Performance Gate

- Error rate within SLO.
- p95/p99 latency passes.
- Timeouts and connection resets show no abnormal spike.
- Throughput meets demand.
- Queue age/consumer lag within SLA.
- Zero open critical alerts.
- Traffic across regions/tenants/routes shows no significant regression.
- Sufficient samples and observation window completed.

### 5.3. Business Gate

- Critical business flows run successfully.
- Completion/conversion rates meet baseline or targets.
- Zero duplicate or missing transactions.
- Payments, orders, notifications, or workflows reconciled.
- Feature flags/variants in expected states.
- Support team reports zero unexplained symptoms.

### 5.4. Data Gate

- Migrations completed or in an accepted state.
- Backfills checkpointed with zero stray workers.
- Counts/aggregates/checksums or business reconciliation pass.
- Replicas/CDC/search indexes caught up.
- Schemas/APIs/events/sessions compatible with the rollback plan.
- Zero unapproved destructive migrations.
- Backup/PITR evidence ready if changes carry data risk.

### 5.5. Security Gate

- Authentication/authorization functioning properly.
- Zero unintended public routes.
- Secrets/certificates scoped properly.
- Temporary permissions revoked or expiring.
- Image/artifact scans and provenance meet policy.
- Audit logs captured promotions and policy changes.
- Zero unresolved critical security findings.

### 5.6. Failed Gates or Missing Evidence

| Situation | Appropriate Status | Action |
|---|---|---|
| Hard SLO/security/data gate fails | Reject/Pause/Rollback | Stop promotion and remediate |
| Stale metrics or missing samples | WAIT | Extend observation, restore telemetry |
| Business cycle incomplete | ACCEPTED-PENDING or WAIT per policy | Maintain rollback window |
| Non-critical follow-up has owner | Accepted with follow-up | Record deadline and responsible person |
| All mandatory gates pass | Accepted | Transition to rollback-window policy |

Never flip status to accepted when metrics or evidence are missing.

## 6. Defining the Rollback Window and Closure Criteria

### 6.1. What Is the Rollback Window?

The rollback window is the duration during which the previous version and rapid-recovery prerequisites remain maintained after traffic shifts to the new release.

During this window, you may need to retain:

- Old ReplicaSet/image or VM launch template.
- Old Blue pool or function version.
- Routes/aliases switchable back.
- Old configs and secret references remaining valid.
- Compatible database schema.
- Event/session/cache formats readable by old code.
- Warm capacity or scale-up capability within RTO.
- Runbooks and authorized rollback operators.

Old artifacts merely existing does not guarantee fast rollback. If images fell out of node caches, nodes lack capacity, or old secrets were revoked, account for rebuild/re-provisioning time.

### 6.2. Choosing Window Length

Base duration on:

- RTO and RPO.
- Peak traffic and business cycles.
- Background job schedules.
- Queue/event delays.
- Payment settlement or reconciliation cycles.
- Scale-up/warm-up times.
- Database migration/compatibility.
- SLOs and service criticality.
- Support/on-call response availability.

Never apply one fixed duration across every service. A high-traffic API may collect sufficient samples in minutes; a batch workflow may require observation across a full run cycle.

### 6.3. Rollback Window Closure Checklist

- Candidate passed reliability, performance, and business gates.
- Stability window completed.
- Background jobs and queues show zero undetermined states.
- Data reconciliation passed.
- Schema/event/session compatibility verified.
- Zero open release-related incidents.
- Old version no longer serves requests/sessions/jobs.
- Post-scale-down RTO determined.
- Needed artifacts/configs remain recoverable per policy.
- Owner approves closing the rollback window.
- Release record archives evidence and timestamps.

### 6.4. Fast Rollback vs. Rebuild

| Retention Level | Recovery Method | Relative RTO |
|---|---|---|
| Old pool warm, healthy, full capacity | Switch route/alias | Shortest |
| Old pool exists but under-scaled | Scale up, then switch route | Longer |
| Only artifacts/configs retained | Re-provision, bootstrap, health check | Infrastructure-dependent |
| Artifacts gone, source remains | Rebuild and deploy | Long; requires pipeline |
| Data incompatible with old code | Forward-fix or data recovery | Potentially long and complex |

Never call a route switch a complete rollback until the old backend actually has capacity to serve.

## 7. Cleanup by Resource Type

Cleanup follows an inventory and dependency graph. For each resource, record owner, creation reason, environment, release ID, retention, dependencies, and deletion conditions.

### 7.1. Legacy Kubernetes ReplicaSets and Pods

After Rolling Update:

- Confirm all serving Pods run the new image digest.
- Confirm zero requests or jobs still need old Pods.
- Inspect ReplicaSet history and revision retention.
- Keep enough revisions per rollback policy.
- Never manually delete old ReplicaSets merely to tidy lists.
- Check HPA, PDB, Service selectors, and autoscaling.
- Let the Deployment controller manage Pod/ReplicaSet lifecycles wherever possible.

Example inspection:

~~~bash
kubectl rollout status deployment/orders-api -n production
kubectl rollout history deployment/orders-api -n production
kubectl get rs -n production -l app=orders-api
kubectl get pods -n production -l app=orders-api -o wide
~~~

`revisionHistoryLimit` controls how many historical ReplicaSets a Deployment retains. Lowering it reduces native rollback revisions. Never reduce retention before the rollback window closes and artifact retention policies are verified.

### 7.2. Container Images and Artifacts

- Retain the current release's digest.
- Retain old artifacts throughout the rollback/retention window.
- Confirm images are not referenced by other workloads.
- Retain SBOMs, signatures, provenance, and scan results per policy.
- Delete tags/digests only once retention and dependency checks pass.
- Never delete registry images simply because current Pods already pulled them; new nodes or scale-outs may need to pull again.
- Check image usage across Jobs, CronJobs, workers, and DR environments.

Registry retention policies should reflect release age, environment, compliance, and rollback needs. Avoid overly broad tag-pattern deletions.

### 7.3. ConfigMaps and Configuration Versions

Before deleting legacy configs:

- Confirm zero Deployments/Jobs/CronJobs reference them.
- Check init containers and background workers.
- Check whether rollback manifests still need old configs.
- Retain reproducible config versions per policy.
- Never delete a config solely because its name references an old release if other workloads use it.

### 7.4. Secrets and Credentials

Legacy secrets require two-sided handling:

- Retain credentials needed for rollback during the permitted window.
- Revoke temporary, exposed, or no-longer-authorized credentials.

Before revoking:

- Identify which workloads still use them.
- Check rotation overlap.
- Update consumers and secret references.
- Verify new credentials work.
- Revoke legacy credentials per policy.
- Log audit entry and revocation timestamp.

Never keep legacy secrets indefinitely simply because old artifacts remain in the registry. If rollback requires legacy credentials, design scoped, time-bounded rollback credentials.

### 7.5. Services, Ingress, Gateways, and Routes

After Blue-Green/Canary:

- Confirm traffic routes to the primary endpoint.
- Confirm zero out-of-scope preview/debug routes remain.
- Inspect listeners, target groups, backend pools, and DNS records.
- Retain rollback routes while the window remains open.
- Delete temporary routes after owner confirmation.
- Check IPv4/IPv6 and internal routes.
- Verify health checks and certificates are not inadvertently shared.

Never delete Blue target groups or old backends before the rollback window closes and capacity policies are satisfied.

### 7.6. VMs and Autoscaling Groups

When using VM fleets or instance refreshes:

- Confirm the new fleet is healthy with sufficient capacity.
- Retain old launch templates/AMIs within the retention window.
- Verify old instances are not running crons/jobs or polling queues.
- Drain connections and deregister from target groups before terminating.
- Verify volume, snapshot, static IP, and DNS ownership.
- Terminate instances only once data/state is migrated or durably persisted.
- Retain rebuild capacity/quotas if policy requires.

Never terminate old instances merely because target groups stopped sending traffic. Instances may still run background tasks or hold local state needing transfer.

### 7.7. Serverless Versions, Aliases, and Provisioned Capacity

- Retain old function versions during the rollback window.
- Check aliases and weighted routing.
- Check event source mappings and scheduled triggers.
- Retain provisioned concurrency if RTO/cold-start objectives require it.
- Scale down provisioned capacity as planned after the rollback window closes.
- Confirm no clients or integrations invoke old version-qualified ARNs directly.
- Delete old versions per retention, compliance, and reference checks.

A published function version does not mean an alias still points to it. Conversely, old versions may still receive direct invocations even after aliases move.

### 7.8. Feature Flags

Flags come in multiple types:

- Release flags: typically removed once new behavior is accepted and old code paths are deleted.
- Experiment flags: closed when the experiment ends and results are archived.
- Operational kill switches: may stay longer; require owners and testing.
- Permission controls: never substitute feature flags for authorization systems.

Before deleting a flag:

- Locate all code paths and services evaluating it.
- Confirm default behavior.
- Remove old targeting rules.
- Remove dead code branches.
- Run tests after cleanup.
- Archive experiment/release outcomes.
- Record owner and removal date.

Never delete a flag while any live version still reads it.

### 7.9. Database Schemas and Migration Artifacts

Database cleanup can cause data loss or break rollback. Contract schemas only once:

- Zero legacy writers/readers remain.
- Old application versions no longer need the old schema.
- Data backfill and reconciliation passed.
- Queue/event consumers support the new schema.
- Backup/PITR and restore evidence are ready if needed.
- Rollback window has closed.
- Data owner approves.

Never drop columns/tables immediately after backfilling. Keep compatibility for a separate release before contracting.

### 7.10. Queues, Topics, Caches, and Background Workers

- Inspect backlogs and delayed messages.
- Inspect DLQs and poison messages.
- Verify consumer groups/versions.
- Check event schema compatibility.
- Drain or migrate workers safely.
- Never purge queues to clean up without business verification.
- Version cache keys when formats change.
- Clean up caches per policy, avoiding global invalidations that cause cache stampedes.
- Retain audit/replay data per retention rules.

### 7.11. Temporary Test Resources

Eligible for cleanup:

- Preview namespaces.
- Test tenants.
- Synthetic datasets.
- Temporary databases/schemas.
- Test queues/topics.
- Load generators.
- Temporary dashboards.
- Short-lived DNS/Ingress entries.
- Temporary CI credentials.

Before deleting, verify owners, retention, audits, dependencies, and confirmation that data need not be kept. Never delete snapshots or logs needed for incident investigations.

## 8. Cleanup by Deployment Strategy

| Strategy | Legacy Resources | Cleanup Conditions |
|---|---|---|
| Recreate | Old processes/instances/images/configs | New service healthy; data compatibility and restore paths verified |
| Rolling Update | Old Pods/ReplicaSets/images | Rollback window closed; revision/artifact retention met |
| Blue-Green | Old pool, target group, routes | New pool stable; old pool no longer needed for rollback |
| Canary | Candidate routing, cohort rules, temporary capacity | Promotion complete, experiment evidence archived, flag/route cleanup approved |

### 8.1. Recreate

Recreate normally stops the old version before the new version serves. Post-release, verify:

- Old processes stopped.
- Service managers are not restarting old binaries.
- Old packages/images retained or purged per retention.
- Old configs and credentials unreferenced.
- Local state migrated or persisted.
- Rollback/rebuild path documented.

### 8.2. Rolling Update

Old ReplicaSets may remain in history with zero Pods. That is useful rollback retention metadata; there is no need to delete history just to keep lists tidy.

To preserve fast rollback, ensure old images remain pullable and the cluster retains capacity. If relying on rebuild instead, retain source/build provenance and accept a longer RTO.

### 8.3. Blue-Green

After cutover, Green becomes primary and Blue serves as rollback. When the window closes:

- Confirm zero routes point to Blue.
- Confirm zero connections or jobs run on Blue.
- Tear down the Blue pool in stages.
- Clean up temporary target groups/listeners/health checks.
- Retain artifacts/AMIs/manifests per retention.
- Confirm DNS/certificates hold no stray references.

### 8.4. Canary

After promotion:

- Move candidate weight to its final state.
- Close cohorts or experiment assignments.
- Remove temporary routes.
- Scale down temporary capacity per policy.
- Archive samples, metrics, and experiment results.
- Remove release flags once code cleanup completes.
- Retain rollback artifacts and stable capacity until the window closes.

## 9. Never Clean Up While Hidden Dependencies Remain

Some dependencies do not show up on the Deployment object:

- CronJobs calling version-specific endpoints.
- Legacy queue consumers.
- Mobile clients still using legacy API contracts.
- Workers finishing long-running transactions.
- Webhook retries targeting old routes.
- Scheduled reports reading legacy schemas.
- Data export jobs using legacy configs.
- DNS caches or client connection pools holding old endpoints.
- Disaster recovery environments needing old artifacts.

Before cleanup, audit the dependency graph and inventory:

| Dependency | Owner | Version in Use | Safe to Clean Up? | Evidence |
|---|---|---|---|---|
| API clients |  |  |  |  |
| Background workers |  |  |  |  |
| CronJobs/schedulers |  |  |  |  |
| Queue consumers |  |  |  |  |
| Database schemas |  |  |  |  |
| Cache/sessions |  |  |  |  |
| Webhooks/external integrations |  |  |  |  |
| DR/restore pipelines |  |  |  |  |

If owner or consumer status is unknown, do not delete resources that could impact the service. Assign an owner and investigate first.

## 10. Post-Handover Observability and Alerts

### 10.1. Minimum Operations Dashboard

Dashboards must show on-call engineers:

- Availability and request success.
- Request rate.
- Error rate by status/route/version.
- p50/p95/p99 latency.
- CPU/memory/network/storage.
- Pod/instance health and restarts.
- Database connections, query latency, and replication lag.
- Queue age, consumer lag, and DLQ.
- Business success/completion.
- Feature flag states if applicable.
- Release ID and deployment revision.

Dashboards should link directly to runbooks and service owners.

### 10.2. Actionable Alerts

Every alert requires:

- Trigger condition.
- Severity.
- Impact.
- Owner/route.
- Runbook.
- Acknowledge/resolve criteria.
- Escalation path.
- Response SLA per policy.

Avoid vague alerts like "CPU high" that omit service, region, impact level, or initial triage steps.

### 10.3. Verifying Alert Delivery

Before handover:

- Confirm alerts reach the right channel/on-call rotation.
- Test severity-based routing.
- Verify escalation when unacknowledged.
- Check silence/maintenance windows.
- Confirm alerts do not remain tied to deleted Pods/versions.
- Verify alerts are accessible after hours.

Never send test pages to real human rotations without authorization. Use test routes or scheduled drill windows.

### 10.4. Runbooks Must Match the Current System

Update:

- Service endpoints.
- Deployment names/namespaces.
- Dashboard links.
- Log/trace queries.
- Dependency lists.
- Rollback commands/procedures.
- Escalation contacts/roles.
- Known failure modes.
- Data recovery steps.
- Feature flags/kill switches.
- Quotas and capacity limits.

Never leave obsolete cleanup commands or previous-release namespaces inside runbooks.

## 11. Handing Over Service Ownership

### 11.1. RACI and Responsibilities

Clarify who:

- Owns the service and SLOs.
- Owns the deployment pipeline.
- Owns databases/schemas.
- Owns infrastructure/networking.
- Owns security/access policies.
- Receives alerts and handles incidents.
- Approves rollback-window closure.
- Approves destructive cleanup.
- Manages vendors/external dependencies.

One person may wear multiple hats, yet accountability must be explicit with backups.

### 11.2. Handover Package

The handover package should include:

1. Deployment report and release ID.
2. Architecture/service dependency map.
3. Current version and artifact digest.
4. Deployment strategy and traffic state.
5. SLOs, dashboards, and alerts.
6. Runbooks and rollback plans.
7. Database/schema/migration status.
8. Known issues and follow-up tickets.
9. Capacity/cost baseline.
10. Access/role ownership.
11. Security findings or exceptions.
12. Cleanup/retention records.
13. On-call/escalation paths.
14. Contacts for service, platform, and data owners.

### 11.3. Handover Meeting

A proper handover confirms:

- Recipients can access dashboards.
- Recipients understand service dependencies.
- Recipients hold required permissions.
- Recipients know how to pause/roll back.
- Recipients know the hard guardrails.
- Known issues have owners and deadlines.
- Alert routes are tested.
- Data recovery paths are understood.
- Cleanup and retention are documented.
- Both handing-over and receiving parties confirm accountability.

Never hand over merely by dropping a documentation link without verifying access and operational readiness.

### 11.4. Access Permissions

- Grant access via groups/roles; never share accounts.
- Enforce least privilege.
- Audit and time-bound break-glass access.
- Revoke temporary deployer permissions once no longer needed.
- Maintain on-call and service owner permissions.
- Separate read access for logs/metrics from deploy/rollback permissions.
- Never grant `cluster-admin` to someone who only needs dashboard visibility.

## 12. Post-Release Cost and Resources

### 12.1. Overlap Costs

During rollout, stable and candidate may coexist. Once the rollback window closes, scale down:

- Old VM/Pod/function capacity.
- Unneeded provisioned concurrency.
- Duplicate load balancers/target groups.
- Preview databases or temporary storage.
- Temporary log/trace ingestion volume.
- Test namespaces and test runners.
- Unused IPs, volumes, and snapshots per retention.

### 12.2. Never Scale Capacity Below Operational Needs

After cleanup, the service still needs headroom for:

- Peak traffic.
- Autoscaling lag.
- Node/zone failures.
- Batch jobs.
- Database connections.
- Queue bursts.
- Maintenance and subsequent deployments.

Cleaning up legacy capacity does not mean trimming production down to average demand. Re-calculate desired/minimum capacity from SLOs and failure scenarios.

### 12.3. Recording Before/After Cost

| Category | Before Cleanup | After Cleanup | Delta | Explanation |
|---|---:|---:|---:|---|
| Compute |  |  |  |  |
| Storage |  |  |  |  |
| Network/load balancers |  |  |  |  |
| Provisioned capacity |  |  |  |  |
| Logging/monitoring |  |  |  |  |
| Temporary environments |  |  |  |  |

Never optimize costs by deleting logs, snapshots, or artifacts required by retention/compliance policies.

## 13. Auditing, Retention, and Release Records

### 13.1. Required Contents

- Release ID and artifact digest.
- Source commit/build provenance.
- Approvals and operators.
- Deployment timeline.
- Metric snapshots/query references.
- Rollout/promotion/rollback decisions.
- Migration status and reconciliation results.
- Security scans and access policy changes.
- Cleanup actions and resource IDs.
- Handover acceptance.
- Follow-up issues.

### 13.2. Retention Policy

Retention depends on:

- Compliance and legal requirements.
- Incident investigation needs.
- Release rollback windows.
- Artifact rebuildability.
- Audit policies.
- Data classification.
- Storage costs.

Never apply one blanket retention period across every data type. Secrets, logs, images, backups, and release reports carry distinct policies.

### 13.3. Cleanup Evidence

Every cleanup action requires:

- Resource ID/name.
- Environment/region.
- Owner.
- Reason for removal.
- Dependency check.
- Approval/reference if required.
- Timestamp.
- Result.
- Recovery method if deleted in error and recoverable.

Never run bulk deletions via broad wildcard patterns without an inventory and dry-run review.

## 14. Safe Cleanup Sequence

Suggested workflow:

1. Freeze release scope and confirm final candidate version.
2. Verify acceptance gates.
3. Close traffic shifts/experiments per policy.
4. Confirm rollback window closure and owner approval.
5. Check legacy consumers, background jobs, and data compatibility.
6. Build an inventory of reclaimable resources.
7. Clean up in small batches.
8. After each batch, verify service health and alerts.
9. Revoke credentials/routes/flags in approved order.
10. Verify registry/artifact retention.
11. Update inventories and cost records.
12. Finalize handover package.
13. Recipients verify access, dashboards, and runbooks.
14. Close release/change records.

### 14.1. Checkpointed Cleanup

Never delete all legacy resources in one massive operational sweep. Checkpoint steps so you can stop if a dependency surfaces:

- Route/traffic cleanup.
- Compute cleanup.
- Artifact/config cleanup.
- Secret/access cleanup.
- Data/schema cleanup.
- Temporary test environment cleanup.

Data/schema cleanup carries higher risk and typically warrants a separate workflow.

### 14.2. Dry Run and Review

Before deleting:

- List exact resource identifiers.
- Identify owners and dependencies.
- Check release labels/annotations.
- Check whether other workloads reference the resource.
- Run dry-run if supported by tooling.
- Review the list with the owner.
- Confirm backups/restores if needed.

Never run wildcard deletes across a shared namespace or account just to clean up one release.

## 15. Deployment Completion Report Template

Use the following structure in the release record:

~~~markdown
# Deployment Completion Report

## Release identity
- Service:
- Release ID:
- Environment / Region:
- Strategy:
- Source commit:
- Artifact digest:
- Deployment revision:
- Operator / Owner:
- Start / End (UTC):

## Scope
- Application changes:
- Runtime / infrastructure changes:
- Configuration changes:
- Database / migration changes:
- API / event contract changes:
- Feature flags:
- Security / access changes:

## Rollout timeline
| Time (UTC) | Event | Version / Scope | Decision / Owner |
|---|---|---|---|
| | | | |

## Results
| Metric | Baseline | Rollout peak | Post-release | SLO |
|---|---:|---:|---:|---:|
| Error ratio | | | | |
| p95 / p99 latency | | | | |
| Throughput | | | | |
| Available capacity | | | | |
| DB connections | | | | |
| Queue age | | | | |
| Business success | | | | |

## Validation
- Infrastructure:
- Reliability / performance:
- Business:
- Data integrity:
- Security:
- Rollback readiness:

## Exceptions and follow-ups
| Issue | Impact | Owner | Due date | Status |
|---|---|---|---|---|

## Rollback window
- Start:
- Planned end:
- Closure evidence:
- RTO after cleanup:
- Approver:

## Cleanup
| Resource | Action | Evidence | Owner | Time |
|---|---|---|---|---|

## Operations handover
- Service owner:
- On-call route:
- Dashboard:
- Alerts:
- Runbooks:
- Dependencies:
- Known issues:
- Access verified:
- Handover accepted by:
- Acceptance time:

## Final disposition
- [ ] Accepted
- [ ] Accepted with follow-up
- [ ] Paused
- [ ] Rolled back
- [ ] Cleanup complete
- [ ] Operations handover complete
~~~

This template is a reference structure. Fill in real values from release systems; leave no placeholders when closing the report.

## 16. Cleanup Inventory Template

| Resource | Release/Version | Owner | Dependency | Retention | Action | Evidence |
|---|---|---|---|---|---|---|
| Old ReplicaSet |  |  |  |  | Keep/expire |  |
| Old image digest |  |  |  |  | Keep/delete |  |
| Blue VM pool |  |  |  |  | Keep/terminate |  |
| Function version |  |  |  |  | Keep/delete |  |
| Preview route |  |  |  |  | Keep/remove |  |
| Feature flag |  |  |  |  | Keep/archive |  |
| Config/secret |  |  |  |  | Rotate/revoke |  |
| Old schema/column |  |  |  |  | Keep/contract |  |
| Test namespace |  |  |  |  | Keep/delete |  |
| Snapshot/log |  |  |  |  | Retain/expire |  |

Every row requires an explicit decision and evidence. If dependencies or owners are unclear, the status is `HOLD`, not `DELETE`.

## 17. Operations Handover Checklist Template

### Service and Ownership

- [ ] Service owner identified.
- [ ] Primary/backup on-call assigned.
- [ ] Escalation path working.
- [ ] Dependency owners and vendor contacts documented.

### Runtime and Infrastructure

- [ ] Current version/digest recorded.
- [ ] Desired replicas/capacity recorded.
- [ ] Autoscaling and quotas understood.
- [ ] Network routes and endpoints documented.
- [ ] Database/cache/queue dependencies listed.

### Observability

- [ ] Dashboards accessible.
- [ ] Alerts route to the right on-call.
- [ ] Runbook links work.
- [ ] Log/trace queries usable.
- [ ] SLOs and error budgets explained.

### Recovery

- [ ] Pause/rollback procedures understood.
- [ ] Rollback window and current status documented.
- [ ] Data recovery/forward-fix paths documented.
- [ ] Backup/restore evidence ready.
- [ ] Break-glass access and auditing defined.

### Security and Access

- [ ] Roles/groups provisioned properly.
- [ ] Temporary access revoked.
- [ ] Secret rotation state recorded.
- [ ] Unneeded preview/debug routes closed.
- [ ] Audit/retention policies understood.

### Follow-Up

- [ ] Known issues have owners and due dates.
- [ ] Technical debt/flag cleanup ticketed.
- [ ] Capacity/cost actions have owners.
- [ ] Handover signed off by receiving party.

## 18. Capstone Exercise: Finalizing the `orders-api` Release

### Objectives

After deploying `orders-api` V2 via Rolling Update or Blue-Green, learners build a Deployment Completion Report, verify acceptance gates, close the rollback window, clean up legacy resources, and hand over the service to operations.

### Preparation

- Assigned Kubernetes cluster or cloud lab.
- Stable V1 and candidate V2.
- Deployment/Service or two Blue-Green pools.
- Monitoring dashboards and alert routes.
- Test database with compatible schema.
- Release ID and artifact digests.
- Rollback runbook.
- Cleanup inventory.
- Simulated service owner and handover recipient.
- Synthetic data and load tests.

### Scenario A — Compiling the Report

1. Gather release ID, commit, and image digests.
2. Record strategy and deployment timeline.
3. Export baseline, rollout peak, and post-release metrics.
4. Record errors, latency, capacity, and business outcomes.
5. Verify data reconciliation.
6. List exceptions and follow-ups.
7. Attach evidence references.
8. Mark each acceptance gate Pass/Fail/Wait.
9. Write conclusion and approver sign-off.

### Scenario B — Rollback Window Decision

1. Record when the candidate reached full traffic.
2. Identify business cycles requiring observation.
3. Check queues, background jobs, and reconciliation.
4. Confirm old code remains compatible with schema/events/sessions.
5. Verify old artifacts and configs remain available.
6. Measure or estimate RTO if the old pool already scaled down.
7. Recommend keeping or closing the rollback window.
8. Record owner approval and timestamp.

### Scenario C — Cleanup Inventory

1. List legacy ReplicaSets/VMs/function versions.
2. List legacy image digests and configs.
3. List preview routes, target groups, and feature flags.
4. List temporary credentials and secret references.
5. List test namespaces/databases/queues.
6. Mark `KEEP`, `DELETE`, `ROTATE`, `ARCHIVE`, or `HOLD`.
7. Record owners, dependencies, retention, and evidence.
8. Review the list before executing cleanup.
9. Clean up in batches within the lab environment.
10. Verify service health after each checkpoint.

### Scenario D — Handover

1. Identify service owner and on-call.
2. Share dashboards, alerts, and runbooks.
3. Confirm recipient access permissions.
4. Walk through a simulated alert.
5. Walk through rollback or forward-fix paths.
6. Document known issues and follow-ups.
7. Confirm temporary access was revoked.
8. Recipient signs off handover acceptance.

### Scenario E — Post-Cleanup Verification

1. Confirm traffic still hits the primary version.
2. Confirm sufficient capacity and SLO compliance.
3. Confirm zero unintended preview routes remain.
4. Confirm temporary credentials are revoked.
5. Confirm retention-required artifacts still exist.
6. Confirm dashboards/alerts do not reference deleted resources.
7. Confirm databases, queues, and background workers have zero legacy consumers.
8. Update release records and inventories.
9. Close the change record per policy.

### Results Recording Table

| Item | Evidence | Owner | Result | Follow-Up |
|---|---|---|---|---|
| Deployment report |  |  |  |  |
| Infrastructure gate |  |  |  |  |
| Business/data gate |  |  |  |  |
| Rollback window |  |  |  |  |
| Legacy runtime cleanup |  |  |  |  |
| Artifact/config retention |  |  |  |  |
| Route/flag/secret cleanup |  |  |  |  |
| Dashboards/alerts |  |  |  |  |
| Runbook/access |  |  |  |  |
| Handover acceptance |  |  |  |  |

### Analysis Questions

- Why is rollout completion insufficient to mark a release accepted?
- What evidence must appear in a deployment report?
- What determines the length of a rollback window?
- Why does a retained old ReplicaSet not mean old Pods are still serving?
- Why should image digests not be deleted right after traffic switches?
- Which hidden dependencies might still call an old version?
- When is it safe to revoke old secrets?
- Why must database contract steps be separated from code deployments?
- When should a Blue pool stay warm versus be terminated?
- Does retaining an old function version guarantee fast alias rollback?
- Who is responsible for approving cleanup?
- How do you verify a handover recipient can actually handle alerts and rollbacks?

### Completion Criteria

- Deployment report contains release identity, timeline, metrics, and exceptions.
- Acceptance gates have evidence and statuses.
- Rollback window specifies timing, owner, and closure criteria.
- Cleanup inventory identifies owners, dependencies, and retention.
- Zero resources still used by consumers or rollback paths are deleted.
- Cleanup uses checkpoints and post-action verification.
- Dashboards, alerts, and runbooks are operational.
- Service owner/on-call/escalation are assigned.
- Access permissions audited and temporary access revoked.
- Handover accepted by recipient.
- Release/change records closed per policy.

## 19. Capstone Evaluation Rubric

| Category | Max Points | Evidence |
|---|---:|---|
| Deployment report and release identity | 15 | IDs, digests, timeline, scope |
| Metrics and acceptance gates | 20 | Baseline, rollout, post-release, business/data |
| Rollback window decision | 15 | RTO, compatibility, owner approval |
| Cleanup inventory and execution | 20 | Dependencies, retention, evidence, verification |
| Observability and runbook | 10 | Dashboards, alerts, recovery procedures |
| Operations handover | 15 | Owners, access, escalation, acceptance |
| Audit and release closure | 5 | Records and retention |
| **Total** | **100** |  |

### 19.1. Mandatory Failing Conditions

Even with a high total score, the capstone fails if:

- Legacy artifacts/pools are deleted while the rollback window is open without an approved recovery plan.
- Data is deleted or contracted while legacy consumers remain active.
- No deployment report exists or release identity is missing.
- No on-call owner is assigned.
- Temporary credentials or public preview routes remain open out of policy.
- Service health is not verified after cleanup.
- Release is marked accepted when mandatory gates fail or lack evidence.

### 19.2. Evaluation Tiers

- 90–100: Capable of leading release closure and handover independently.
- 75–89: Pass, with minor non-critical follow-ups.
- 60–74: Needs additional evidence or stronger cleanup/handover rigor.
- Below 60: Fails to demonstrate safe release closure.

## 20. Release Closure Runbook

### Before Cleanup

1. Confirm release ID and current artifact.
2. Check deployment/traffic state.
3. Verify acceptance gates.
4. Confirm rollback window status.
5. Verify data/API/event/session compatibility.
6. Inventory resources and dependencies.
7. Confirm owners and retention.
8. Review cleanup plan.

### During Cleanup

1. Clean up resources individually per inventory.
2. Retain artifacts needed for rollback/retention.
3. Drain and terminate old compute in proper order.
4. Revoke routes, flags, and credentials per policy.
5. Contract schemas only after separate approval.
6. Verify service health after each checkpoint.
7. Record resource IDs, timestamps, and outcomes.

### During Handover

1. Transfer dashboards/alerts/runbooks.
2. Verify recipient access permissions.
3. Walk through incidents and rollback.
4. Document known issues and owners.
5. Revoke temporary release operator access when no longer needed.
6. Obtain sign-off from service owner/on-call.

### After Handover

1. Verify alert routing.
2. Monitor SLOs during the observation window.
3. Update service inventory and cost.
4. Archive reports/evidence per retention.
5. Close release/change records.
6. Track follow-ups to completion.

## 21. Self-Assessment

Learners complete this lesson when they can prove the new release was accepted with evidence, the rollback window closed per policy, legacy resources were cleaned up based on dependencies and retention, and operations received the information and access needed to take ownership.

**Pitfalls to avoid:** equating deploy success with release acceptance; deleting images, ReplicaSets, or Blue pools immediately upon traffic switch; revoking credentials before verifying consumers; dropping schemas right after backfills; purging queues or caches without understanding side effects; silencing alerts alongside cleanup; handing over dashboards recipients cannot access; and closing change records while follow-ups lack owners.

The final result is an auditable, operable release: the report explains what happened, acceptance gates hold evidence, the rollback window closes deliberately, cleanup preserves dependencies, and the service owner has functioning dashboards, alerts, runbooks, access, and escalation paths to carry operational responsibility forward.
