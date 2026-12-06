# Cleaning Up Faulty Versions and Documenting Root Cause After Service Stabilization

When a release causes an incident, the first priority is restoring service and limiting user impact. Switching traffic back to a prior version, turning off a feature flag, or shipping a fix can get the system running again. However, once service stabilizes, important work remains: cleaning up leftover deployment state, handling temporary resources, preserving evidence, and documenting root causes to reduce recurrence.

Cleaning up too early can destroy artifacts, logs, configs, or data needed for investigation. Incomplete cleanup can leave routes pointing to the faulty version, old workers running, feature flags misconfigured, or temporary resources incurring cost and security risk. Shallow root-cause reports can turn an incident into a mere hotfix from which the organization learns nothing.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson connects rollback/roll-forward with post-release verification, artifact management, configuration, and operations. The goal is to start cleanup only after evidence proves stability, preserve forensic information, remove faulty resources in a safe order, and turn findings into owned corrective actions.

## 1. Distinguishing Service Recovery, Cleanup, and Post-Incident Review

These three activities are related but differ in purpose and timing:

- **Service recovery:** returning the system to a servable state with acceptable quality—e.g., artifact rollback, traffic switching, disabling feature flags, or shipping a fix.
- **Post-incident cleanup:** removing or disabling temporary states and unneeded resources after the serving path stabilizes—e.g., removing canary routes, stopping faulty workers, or releasing preview environments.
- **Post-incident review:** reconstructing the timeline, analyzing causes and contributing factors, recording impact, and creating preventive and early-detection action items.

Recovery usually happens urgently. Cleanup and review proceed under control once immediate risk is contained. Never treat a successful rollback as signaling that all incident work is complete.

## 2. When Is a Service Considered Stable?

A single passing health check or a few HTTP 200 responses do not confirm service stability. Define stability criteria based on SLOs, business journeys, and incident type.

Evidence may include:

- Error request rate returned within acceptable thresholds.
- p95/p99 latency stable across the defined observation window.
- Throughput and transaction success rates returned to expected levels.
- Serving replicas all Ready and running the selected revision.
- Queue lag dropping to controllable levels; oldest message age no longer rising.
- Critical dependencies free of abnormal timeouts or saturation.
- No new duplicate transactions, data loss, or business discrepancies occurring.
- Critical alerts resolved or assigned active monitoring owners.
- Traffic routed accurately to the serving version.
- Required background jobs and consumers operating normally.

The stability window must span relevant load cycles and behaviors. An API may recover quickly while queue workers need extra time to drain backlogs. A payment bug may surface only during transaction reconciliation. Define criteria before or during the incident and state clearly who confirms stability.

## 3. Preserving Evidence Before Cleanup

Before deleting or reusing resources, preserve evidence needed for investigation. Useful data typically includes:

- Release ID, commit SHA, artifact digest, and image tag.
- Deployment manifests, values, configs, and feature flags at failure time.
- Timeline of deploys, rollouts, traffic shifts, alerts, rollbacks, and recovery.
- Application logs, platform logs, Kubernetes events, and audit logs.
- Metrics and traces segmented by revision, region, endpoint, or tenant.
- State of replicas, routes, load balancers, queues, and dependencies.
- Smoke test, health check, and business reconciliation results.
- Relevant migrations, scripts, or pipelines.
- Operational decisions, executors, and timestamps.

Preserving evidence does not mean keeping all data forever. Apply retention and access controls per policy. Redact secrets, tokens, personal data, and sensitive fields before broad sharing. Never paste raw credentials into incident reports.

## 4. Identifying the Serving Version and Versions to Retain

After rollback or roll-forward, inspect actual state everywhere:

- Which artifact digest currently receives traffic?
- Which revisions remain running without traffic?
- Do old instances or faulty pods still exist?
- Which group do routes, service selectors, or load balancers target?
- Is canary weight set to 0 or completely removed?
- Which feature flags were disabled or altered?
- Which workers, cron jobs, and consumers are processing data?
- Which version is known-good for redeployment?

Never rely on `latest` or mutable tags to identify artifacts. Use immutable digests or release IDs. Record both the faulty version and recovered version in the release record so investigations and reproductions remain possible.

## 5. Safe Cleanup Sequence

A general sequence:

1. Confirm the incident has exited the emergency phase and assign a cleanup owner.
2. Lock in the currently serving revision and artifact.
3. Preserve evidence, configs, and states needed for investigation.
4. Freeze or disable the faulty deployment path to prevent automated re-release.
5. Verify traffic no longer hits the faulty version.
6. Stop faulty workers, jobs, or consumers without losing in-flight messages.
7. Remove temporary routes, canary rules, preview endpoints, or unneeded temporary resources.
8. Clean up faulty replicas, pods, tasks, or VMs after verifying they play no recovery role.
9. Handle related feature flags, configs, and secrets.
10. Inspect databases, queues, caches, and data created by the faulty version.
11. Reconcile costs, quotas, resources, and alerts.
12. Document cleanup outcomes and transition to post-incident review.

Exact order depends on the platform. Never delete a resource solely because its name references the faulty version; check selectors, traffic, dependencies, and rollback roles first.

## 6. Cleaning Up Routing and Traffic Rules

After canary or blue-green deployments, multiple routing configs may remain:

- Canary weights or traffic splits.
- Load balancer target groups.
- Ingress, gateway, or service mesh routes.
- Temporary DNS records and endpoints.
- Sticky sessions or cookies pinned to revisions.
- Rules by header, tenant, or feature flag.
- Preview URLs or QA routes.

Verify live traffic rather than inspecting declarative configs alone. Stale rules may linger in gateway or DNS caches; clients may hold revision-pinning cookies; a service mesh may apply policies from another controller.

Once you confirm the faulty version receives zero traffic, remove temporary rules per change records. Re-test with revision-identifying requests or traces to confirm traffic lands properly. Retain before/after config snapshots for auditing.

## 7. Cleaning Up Replicas, Pods, Tasks, and Compute Resources

A failed rollout may leave behind old ReplicaSets, crash-looping pods, VMs, tasks, or temporarily provisioned nodes. These consume CPU, memory, IPs, storage, and quotas.

Before deleting:

- Check whether resources receive traffic or process messages.
- Confirm serving replicas are sufficient and on the right revision.
- Check for in-progress jobs or transactions.
- Preserve artifacts and metadata needed for investigation.
- Confirm resources are not needed as rollback targets or standbys.
- Check whether volumes hold data worth retaining.

In Kubernetes, inspect Deployments, ReplicaSets, Pods, Jobs, CronJobs, PVCs, and Events. Never delete PVCs or volumes merely because a pod failed; volumes may store persistent data. Do not delete ReplicaSets immediately if rollout history policies keep prior revisions for rollback or forensics.

Post-cleanup, verify actual replica counts, quotas, and scheduler state. Record deleted or retained resource IDs.

## 8. Handling Workers, Queues, and Background Jobs

A faulty version may have enqueued messages, partially processed transactions, or launched background jobs. Shifting HTTP traffic back to the old version does not halt these effects.

Check:

- Which consumers run the faulty revision?
- Were messages retried or sent to dead-letter queues?
- Were messages in flight when workers stopped?
- Could jobs run twice and trigger duplicate side effects?
- Were CronJobs or scheduled tasks triggered from the faulty revision?
- Did stopping workers cause backlogs to grow?
- Do emitted events need replay or reconciliation?

Stop workers via graceful shutdown whenever possible: stop accepting new work, finish or nack in-flight items, then exit. Verify idempotency before replaying messages. Never purge queues or DLQs to make dashboards look clean; inspect and handle messages per runbook.

## 9. Handling Feature Flags and Temporary Configs

Feature flags may have been enabled for canaries, tenant groups, or user percentages. Post-incident:

- Identify which flags changed.
- Record values before, during, and after the incident.
- Disable or reset flags per confirmed decisions.
- Check all regions and flag-service caches.
- Verify applications received the updated configuration.
- Remove expired experimental flags once no code or cohorts depend on them.
- Record owners and planned flag removal dates.

Do not delete a flag immediately upon disabling it. The flag may serve as a kill switch or be needed for a subsequent rollout. Delete only after confirming zero code paths, configs, or data depend on it. For temporary configs, distinguish recovery overrides from standard values so a later deploy does not reintroduce the bug.

## 10. Quarantine Faulty Artifacts Rather Than Deleting Immediately

Faulty artifacts or container images should be clearly marked to block re-promotion or redeployment. However, deleting the artifact immediately can destroy crucial forensic evidence.

A sound workflow:

1. Record digest, source revision, builder, and pipeline run.
2. Apply quarantine/blocked status or metadata in the registry or release catalog.
3. Block pipeline promotion and deployment for that digest.
4. Retain the artifact per retention rules for investigation, audit, or reproduction.
5. Check whether other environments run the same digest.
6. Delete per policy only after investigation and retention periods expire.

Do not quarantine by tag alone, as tags can move or point to different digests. Enforce policies against immutable digests and release identities. If an artifact contains exposed secrets or malware, isolate storage and restrict access.

## 11. Temporary Secrets, Credentials, and Emergency Permissions

During incident response, teams may issue temporary credentials, roles, or emergency permissions. Once service stabilizes, check:

- Have short-lived tokens expired?
- Have revocable sessions or credentials been revoked?
- Have temporary roles been removed or narrowed?
- Is there any risk secrets leaked into logs or artifacts?
- Do signing keys, deploy keys, or database passwords require rotation?
- Was break-glass access audited and closed?
- Have potentially compromised runners or hosts been isolated?

Never revoke credentials actively needed by the recovered system before checking dependencies. If a secret was exposed, prioritize revoking or rotating per incident runbooks while updating consumers and verifying the new credential works. Never leave emergency privileges standing indefinitely.

## 12. Database Migrations and Data Created by the Faulty Version

Cleaning up code or pods does not fix already-written data. Classify data changes:

- Did the schema expand or contract?
- Which migration step completed?
- Can the current version read the new data?
- Are there wrong, missing, duplicate, or inconsistent records?
- Did valid transactions occur after the backup point?
- Which events did consumers or background jobs emit?
- Did external side effects occur (payments or notifications)?

Never run down migrations automatically just because code rolled back. Reverse migrations can erase new data or fail to reconstruct transformed info. Prefer compatibility checks, forward-fixes, or selective recovery. If restore/PITR is needed, identify valid transactions that will be lost and plan reconstruction/reconciliation.

After repairing data, record row counts, checksums, or reconciliation query outputs along with confirming owners. Keep sensitive data out of postmortem reports.

## 13. Caches, CDNs, and Client-Side State

After switching versions or configs, caches may retain outputs from the faulty revision:

- Application caches or distributed caches.
- CDN and reverse proxy caches.
- DNS caches.
- Browser caches and service workers.
- Sessions or sticky routing state.
- Feature flag caches.
- Cached schemas or serialized objects.

Never clear entire caches indiscriminately. Broad cache flushes can spark cache stampedes and overload databases. Identify affected keyspaces, TTLs, versioning, and scope before invalidating.

If clients hold sessions or cookies pointing to the faulty revision, verify routing and compatibility. For cached schemas or serialized payloads, ensure the recovered version can read remaining entries or convert them.

## 14. Cleaning Up Preview Environments and Test Resources

Incidents can spawn temporary environments to reproduce or verify bugs. When no longer needed, clean up under control:

- Preview namespaces or ephemeral environments.
- Temporary test databases and snapshots.
- Load balancer targets, DNS records, and ingresses.
- Temporary secrets, service accounts, and roles.
- Object storage buckets or dump files.
- Runners, VMs, and network rules.
- Investigation log bundles or artifacts per retention rules.
- Allocated quotas, IPs, and volumes.

Before deleting, verify the environment is neither the sole recovery copy nor sole evidence source. If kept for forensics, attach an owner, reason, expiry date, and access controls. Every temporary resource should carry a TTL or cleanup ticket so nothing is forgotten.

## 15. Post-Cleanup Verification

After cleanup, run another verification pass:

1. Check routes and traffic hit only approved revisions.
2. Check serving replicas, tasks, and workers.
3. Confirm no faulty pods or unwanted jobs remain.
4. Check queue backlogs, retries, and DLQs.
5. Verify feature flags and configs across all relevant environments/regions.
6. Confirm temporary credentials and roles expired or were revoked.
7. Run technical and business smoke tests.
8. Compare latency, error rate, throughput, and saturation against SLOs.
9. Reconcile transactions, data, and side effects if applicable.
10. Inspect costs, quotas, and remaining resources.
11. Record cleanup results and any open exceptions.

If cleanup modified routing or resources, monitor metrics afterward to catch side effects. Never close an incident merely because the resource list looks clean; service and data must still satisfy operational criteria.

## 16. Distinguishing Root Cause from Contributing Factors

Root cause analysis (RCA) examines how the incident occurred and why defenses failed to prevent or detect it early enough. Incidents rarely have a single simple cause.

For example, an error-spiking deploy may involve multiple factors:

- New code handled a payload type left untested.
- Contract tests lacked fixtures from old consumers.
- Canary ran for too short a window.
- Alerts watched only HTTP 5xx, missing business errors.
- Deployment pipeline allowed rollout to proceed despite degrading guardrails.
- Runbook omitted how to stop consumers.

Distinguish:

- **Trigger:** immediate event starting the incident, such as deploying a new revision.
- **Root cause / causal mechanism:** technical or process mechanism by which the trigger produced the impact.
- **Contributing factors:** conditions making the incident likelier or widening its blast radius.
- **Detection gap:** why the system failed to detect or alert early enough.
- **Recovery gap:** factors that slowed or complicated recovery.

Documenting every layer directs corrective actions toward systemic controls rather than patching only the nearest line of code.

## 17. Building an Evidence-Based Timeline

A timeline anchors incident analysis. Record timestamps in a uniform timezone or standardized UTC:

- Change created, reviewed, and merged.
- Pipeline started and finished building.
- Artifact signed, stored, and promoted.
- Deployment started.
- New version began receiving traffic.
- First metric deviated from baseline.
- Alert fired and responder engaged.
- Incident declared and blast radius identified.
- Rollout paused, traffic shifted, or flag disabled.
- Rollback/roll-forward completed.
- Health checks and business verification passed.
- Cleanup started and ended.

Distinguish event timestamps from log ingestion timestamps. Machine clocks can drift; use standardized timestamps and cite sources. If an exact timestamp is uncertain, mark it as estimated rather than presenting it as established fact.

## 18. Assessing Impact and Blast Radius

Post-incident reviews must explicitly capture affected users and systems:

- Start and end times.
- Affected services, regions, tenants, or user segments.
- Error request/transaction rate.
- Count of affected records or messages.
- Impact on revenue, fulfillment, or workflows.
- Whether data was lost, duplicated, or corrupted.
- Whether external side effects require compensation.
- Whether SLOs or error budgets were breached.
- Affected downstream systems.

Never present estimates as exact figures. State calculation methods, sources, and bounds. If reconciliation is ongoing, mark numbers as preliminary and assign an owner to update them.

## 19. Blameless Analysis

A blameless postmortem focuses on system conditions and decisions rather than blaming individuals. Responders generally acted rationally given the information, tools, time, and pressure available at that moment.

Instead of writing "operator forgot to check," ask:

- Did the procedure explicitly list the check step?
- Did dashboards display the needed signal?
- Could on-call discern the right state?
- Was there time pressure or missing context?
- Did the pipeline permit bypassing guardrails?
- Was the runbook updated and rehearsed?
- Were permissions and responsibilities clear?

Blameless does not mean abandoning accountability. Owners must be assigned for improvement items, aiming to upgrade processes, tooling, controls, and design to make similar failures less likely.

## 20. Using 5 Whys and Bounded Cause Diagrams

5 Whys helps drill from symptoms down to system conditions. Example:

1. Why did payment requests time out? Because the database connection pool exhausted.
2. Why did the pool exhaust? Because the new version opened extra connections per retry.
3. Why did retries spawn extra connections? Because backoff and concurrency limits were unconfigured.
4. Why didn't tests catch it? Because load tests didn't simulate dependency faults and retry bursts.
5. Why didn't the rollout stop? Because guardrails checked HTTP errors, not connection saturation.

Analysis should not stop at a single linear answer. Cause diagrams can group factors across code, data, infrastructure, process, observability, and human factors. Validate every hypothesis using logs, metrics, traces, configs, or participant interviews.

5 Whys is not self-proving evidence. If a chain starts from a false assumption, it constructs a plausible-sounding yet wrong narrative. Cite supporting evidence and flag remaining uncertainties.

## 21. Structure of a Post-Incident Report

A report may contain:

1. **Summary:** brief description of what happened and current status.
2. **Severity and impact:** level, duration, services, and users affected.
3. **Detection:** how and how quickly the incident was detected.
4. **Timeline:** key technical milestones and decisions.
5. **Technical details:** revisions, artifact digests, configs, dependencies, and relevant logs/traces.
6. **Trigger and causes:** trigger, causal mechanisms, and contributing factors.
7. **Response:** containment, rollback/roll-forward, and recovery measures.
8. **Cleanup:** cleaned resources, quarantined artifacts, and open exceptions.
9. **What went well:** controls or actions that limited impact.
10. **What made it harder:** gaps in detection, investigation, or recovery.
11. **Action items:** actions, owners, priorities, due dates, and verification methods.
12. **Follow-up:** review checkpoints and completion evidence.

Reports should give non-participants enough detail to understand the event without pasting raw logs or sensitive data. Link to access-controlled evidence stores.

## 22. Turning Lessons into Corrective Actions

A good action item describes a verifiable change. Examples:

| Vague Action | Verifiable Action |
|---|---|
| Improve monitoring | Add per-service, per-environment connection pool saturation alerts; verify via load scenario |
| Be more careful deploying | Require canary guardrails on p95 latency and payment success before each traffic step |
| Rewrite runbook | Add steps to stop consumers, inspect DLQs, and check idempotency; rehearse in staging |
| Strengthen tests | Add legacy payload contract fixtures to CI and block merges when new consumers fail to parse |
| Control artifacts | Quarantine faulty digests and block promotion via registry policies |

Every action item should include:

- Accountable owner.
- Priority or risk level.
- Due date.
- Applicable scope.
- Definition of done.
- Verification evidence.
- Dependencies or blockers.

Avoid spawning dozens of tiny untracked tasks. Prioritize changes that lower recurrence probability, shrink blast radius, accelerate detection, or shorten recovery time.

## 23. Tracking Action Items and Verifying Effectiveness

An action item is not complete just because a ticket closed. Verify that the change shipped and genuinely reduced risk:

- Do the new tests actually run in CI?
- Do alerts fire in simulated scenarios?
- Has someone else rehearsed the updated runbook?
- Are production permissions restricted as designed?
- Are faulty artifacts blocked from promotion?
- Have detection or recovery times improved?
- Do SLOs or guardrails accurately reflect user impact?

Track action items in project trackers with owners, due dates, statuses, and postmortem links. High-risk items merit independent review. If an action cannot be executed, document why and record formal risk acceptance by an accountable owner rather than silently dropping it.

## 24. Updating Documentation, Automation, and Release Processes

Post-incident, update relevant operational sources:

- Deployment runbooks and rollback procedures.
- Migration playbooks and data recovery steps.
- Dashboards, alerts, and SLOs.
- Pipeline policies, branch protections, and approvals.
- Artifact registry policies and retention.
- Feature flag inventories and owners.
- Dependency maps and service ownership.
- Test suites, contract fixtures, and load tests.
- Backup/restore procedures if data was affected.

Tie documentation edits to specific action items and revisions. Never simply write "updated runbook"; specify what changed and verify on-call responders can execute it.

## 25. Closing the Incident and Archiving Records

Before closing an incident, confirm:

- Service meets stability criteria across the observation window.
- Serving version and traffic routing are confirmed.
- Data and transaction impacts are reconciled or assigned tracking owners.
- Faulty resources are stopped, quarantined, or cleaned up per plan.
- Evidence and related artifacts are retained per retention rules.
- Temporary credentials expired, were revoked, or replaced.
- Action items have owners and due dates.
- Post-incident review is scheduled or completed per process.
- Open residual risks are documented and accepted by authorized owners.

Closing an incident does not require finishing every long-term action item immediately. An incident can close once service and data are under control while long-term remediation proceeds under separate tracking. Clearly separate operational recovery status from remediation status.

## 26. Example: Cleanup After a Failed Canary Release

A new version of the order service enters 10% traffic. Within minutes, queue lag spikes, order completion drops, and new workers crash-loop. The team pauses the rollout, shifts traffic back to the prior revision, and disables the related feature flag. Metrics recover.

Steps once stabilized:

1. Record release ID, commit, digest, and canary configuration.
2. Save logs, traces, metrics, pod events, and queue state.
3. Verify traffic no longer hits the faulty revision.
4. Confirm old consumers process backlogs with no lost messages.
5. Stop faulty workers via graceful shutdown.
6. Retain the ReplicaSet and quarantine the faulty artifact for investigation.
7. Remove traffic splits and temporary routes.
8. Verify feature flags across every region.
9. Reconcile order events, duplicate orders, and incomplete orders.
10. Monitor SLOs and business metrics across the observation window.
11. Build the timeline and identify retry bursts plus connection pools as contributing factors.
12. Create action items for load tests with dependency faults, retry budgets, and queue-lag alerts.
13. Delete temporary resources only after preserving evidence and confirming the rollback target.

This example shows cleanup goes far beyond deleting faulty pods. It must address traffic, workers, queues, flags, artifacts, data, and incident records.

## 27. Common Mistakes After Service Recovers

**Immediately deleting faulty artifacts:** loses evidence, digests, and reproducibility. Quarantine first and follow retention rules.

**Removing rollback targets too soon:** strips recoverability if the active version subsequently fails.

**Deleting only pods:** routes, workers, scheduled jobs, or consumers may keep running the faulty version.

**Purging queues/DLQs to clean dashboards:** destroys messages needed for investigation or reprocessing.

**Running down migrations by reflex:** risks deleting valid data or breaking schema compatibility.

**Leaving emergency permissions active post-incident:** leaves unneeded broad access open.

**Flushing all caches:** risks triggering a cache stampede and secondary outage.

**Closing the incident right after smoke tests:** misses backlogs, skewed data, and delayed business indicators.

**Blameful RCAs:** misses systemic flaws in processes, tooling, and guardrails.

**Action items without owners or evidence:** lessons fail to translate into real changes.

## 28. Cleanup and Post-Incident Review Checklist

Before cleanup:

- [ ] Confirm service stability criteria and accountable owner.
- [ ] Record revisions, artifact digests, configs, and feature flags.
- [ ] Save logs, metrics, traces, events, and timeline.
- [ ] Confirm serving version and rollback target.
- [ ] Block automatic re-promotion/redeployment of faulty artifacts.

During cleanup:

- [ ] Verify traffic no longer hits the faulty revision.
- [ ] Remove temporary routes, canary weights, and endpoints.
- [ ] Safely stop faulty workers/jobs.
- [ ] Handle queues, retries, and DLQs per runbook.
- [ ] Quarantine faulty artifacts before eventual deletion.
- [ ] Inspect replicas, pods, VMs, volumes, and temporary resources.
- [ ] Verify feature flags, configs, and secrets.
- [ ] Assess schemas, migrations, and written data.
- [ ] Revoke unneeded emergency credentials or permissions.

After cleanup and review:

- [ ] Technical and business smoke tests pass.
- [ ] SLOs, queues, and business metrics steady.
- [ ] Data and side effects reconciled.
- [ ] Timeline includes clear sources and timezones.
- [ ] Triggers, root causes, contributing factors, and detection gaps documented.
- [ ] Review conducted blamelessly.
- [ ] Action items have owners, priorities, due dates, and completion criteria.
- [ ] Runbooks, pipelines, dashboards, and tests updated.
- [ ] Open residual risks formally accepted and tracked.

## Conclusion

After rollback or roll-forward, confirm service and data stability before cleaning up. Preserve release metadata, logs, metrics, traces, configs, and states needed for investigation; confirm traffic has left the faulty version; handle workers, queues, routes, flags, credentials, and temporary resources in a safe order. Quarantine faulty artifacts and retain them per policy before deletion.

Post-incident reviews must reconstruct timelines, assess impact, distinguish triggers from root causes and contributing factors, and identify detection and recovery gaps. Blameless analysis turns incidents into improvement items with owners, due dates, and verification evidence. Tracking cleanup and remediation separately lets teams restore controlled operations while reducing the likelihood of repeating the same incident.
