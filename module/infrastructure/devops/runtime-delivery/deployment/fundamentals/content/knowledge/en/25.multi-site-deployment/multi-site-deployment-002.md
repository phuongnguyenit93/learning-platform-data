# Phased Rollouts to Limit Blast Radius

An application running across multiple sites can serve users through multiple regions, sites, clusters, data centers, or cells. When releasing a new version simultaneously to all sites, a defect in the artifact, configuration, migration, or dependency can have a widespread impact. Phased rollouts reduce risk by introducing changes to a small scope first, observing the results, and only then expanding across defined groups.

Phased rollout is not merely splitting a machine list into batches. The team must understand topology, traffic flows, data, dependencies, and the degree of independence between sites. One site may share a database or control plane with other sites; therefore, limiting the number of upgraded instances does not necessarily limit the blast radius. Rollout order must consider both fault isolation and recoverability.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this topic connects rollout strategy with multi-site architecture, traffic steering, health checks, and rollback. The goal is controlled delivery: verifying each group before expanding, preserving sufficient capacity during transitions, and automatically halting when indicators exceed guardrails.

## 1. Why use phased rollouts?

If every site receives the same version at once, a common bug can spread across the entire system before operators detect it. Phased rollouts create observation and decision checkpoints between steps.

Key benefits:

- Limit the number of sites, regions, or users affected when an error occurs.
- Detect configuration, dependency, data, or performance issues on a small scope.
- Verify the artifact and deployment process under real conditions.
- Gain time to evaluate technical and business metrics before expanding.
- Keep un-upgraded groups as a source of capacity or a recovery option.
- Stop the rollout at a defined group boundary instead of remediating the entire fleet.

Phased rollouts do not eliminate risk. If all sites share a single database schema, control plane, or authentication service, a change to a shared component can still affect everyone. Map dependencies and determine the actual blast radius before choosing groups.

## 2. Distinguishing site, region, cell, and rollout group

Terminology may be used differently across organizations. Define them clearly in architecture documentation:

- **Site:** a deployment or operational location, such as a data center, branch, or infrastructure cluster at one location.
- **Region:** a geographic or cloud region with distinct infrastructure and operational boundaries.
- **Cell:** a relatively independent partition containing the compute, data, and dependencies needed to serve a set of users or tenants.
- **Rollout group:** a set of sites, regions, cells, or instances upgraded together in one batch according to the release plan.

A rollout group may consist of one site, one cell, or a subset of replicas across multiple sites. Grouping must align with failure boundaries. If sites depend on the same database writer, splitting them into separate groups still may not isolate data write failures.

## 3. Designing groups based on blast radius

Blast radius is the scope of users, data, and components that can be affected by a defect. When dividing groups, consider:

- Number of users or tenants served.
- Share of traffic and transactions in the group.
- Criticality of functionality at the site.
- Degree of independence of compute, storage, network, and control plane.
- Dependencies shared with other groups.
- Ability to shift traffic to another location.
- Ability to recover data and handle backlogs.
- Time required to detect faults and stop the rollout.

The first group should be small enough to limit impact yet representative enough to detect defects. Choosing only an internal site with low traffic and simple data may yield results that do not reflect high-load sites or special configurations.

Sites can be categorized by risk level: test sites, internal sites, medium-traffic sites, high-traffic sites, and critical sites. Do not assume the smallest site is always the best canary; select a site with representative telemetry, workloads, and dependencies.

## 4. Common grouping dimensions

There are several ways to divide rollout groups:

| Grouping dimension | Example | When useful |
|---|---|---|
| Geography | Region A then Region B | Differences in networking, regulations, or latency |
| Infrastructure | Cluster or data center | Each cluster has its own failure domain |
| Cell | Cell 1, Cell 2, Cell 3 | Workloads and data are independently partitioned |
| Tenant | An internal customer group then a broader group | Wanting to limit impact by customer |
| Traffic share | 1%, 5%, 20%, 50%, 100% | Adjusting request volume reaching the new revision |
| Criticality | Internal, standard, critical | Different control criteria per tier |
| Dependency version | Sites with upgraded dependencies first | Needing to respect compatibility ordering |

A group can be defined across multiple dimensions at once. For example, rolling out first to one cell in one region serving only internal traffic. What matters is being able to precisely identify who and which resources belong to the group, avoiding uncontrolled dynamic selection.

## 5. Structuring rollout rings from small to broad

Rollout rings are release stages ordered by expansion scope and risk. An illustrative structure:

1. **Ring 0 — internal testing:** test environments or sites controlled by the development team.
2. **Ring 1 — canary:** one small but representative site/cell with limited traffic.
3. **Ring 2 — early group:** a few sites or regions with varied workloads.
4. **Ring 3 — majority of the system:** expand once guardrails stabilize.
5. **Ring 4 — entire fleet:** complete after verifying the final group.

Ring counts and traffic percentages must be based on architecture; there is no fixed number for all systems. A system with three independent regions might use one region as a canary; a system with hundreds of cells might deploy in smaller batches.

Each ring needs entry criteria, continuation criteria, stop conditions, an owner, and an observation window. Do not advance to the next ring merely because the deploy step finished; verify that the service actually behaves correctly.

## 6. Choosing rollout order

Site ordering affects detection capability and incident scope. You can prioritize:

- Internal or production-equivalent staging sites.
- Sites with strong observability and on-site/available owners.
- Sites with representative traffic but a small blast radius.
- Sites whose dependencies are compatible with the new version.
- Groups capable of easily shifting traffic or failing over.

Once the canary passes, expand to groups with different workloads or topologies to catch environment-specific issues. If all subsequent groups are identical to the first, the rollout may miss differences in networking, storage, locale, data, or load.

Avoid picking the first site simply because it is convenient if its configuration differs too much from production. A canary needs to be both safe and representative of the target environment.

## 7. Defining prerequisites before starting

Before starting a rollout, confirm:

- The artifact digest is verified and immutable.
- Per-site configuration is validated.
- Schemas and migrations are compatible with coexisting versions.
- Required dependencies and network paths are ready.
- Capacity is sufficient to deploy and sustain load when one group is taken out of service.
- Health checks, metrics, logs, and traces are working.
- Traffic routing is controllable and observable.
- Runbooks for pause, rollback, or roll-forward are ready.
- Backups or data recovery plans match the data changes.
- On-call responders and site owners are identified.

If an important prerequisite is not met, do not use a production rollout to compensate for missing tests. Document clearly which conditions are blockers and who has authority to accept risk exceptions.

## 8. Same artifact, controlled per-site configuration

A reliable release strategy typically builds an immutable artifact and promotes the exact same digest across groups. This ensures later groups receive the exact same content tested in earlier groups.

Configuration can vary by site, but must be managed under control:

- Dependency endpoints and regions.
- Resource limits and capacity profiles.
- Feature flags and rollout percentages.
- Certificates, trust bundles, and network policies.
- Location-specific locale, timezone, or policies.
- Storage classes or local endpoints.
- Secret references and workload identities.

Do not bake secrets into the artifact. Do not build a different binary per site if differences can be expressed via versioned and validated configuration. If distinct artifacts are unavoidable, record the digests, build sources, and relationship to the overall release.

## 9. Steering traffic across groups

Traffic can be steered in several ways:

- Load balancer weights.
- DNS routing or geo routing.
- API gateway rules.
- Service mesh traffic splits.
- Tenant routing or shard mapping.
- Feature flags by user cohort.
- Failover between sites or regions.

Distinguish code rollout from traffic rollout. A site can be upgraded without yet receiving traffic; a site can receive a portion of new traffic via routing without changing every instance at once.

Before increasing traffic share, verify actual routing, not just declared configuration. DNS caching, sticky sessions, connection reuse, or gateway policies can cause actual ratios to differ from desired ratios.

Every routing change should have a release marker and audit record. There must be a way to return traffic to its previous state and verify that it took effect.

## 10. Preserving capacity during rollout

While a group is upgrading, some capacity may be temporarily unavailable. If the system only has enough resources for normal load, the rollout can overload the remaining sites.

Calculate:

- Current serving capacity.
- Capacity removed from traffic in each batch.
- Surge capacity required for rolling updates.
- Load that may shift to other sites.
- Database connection, queue, and dependency limits.
- Startup and warm-up time of new instances.
- Reserve capacity if a site fails concurrently.

For example, if a region serves 40% of traffic and must be drained for an upgrade, the remaining regions must have enough capacity to absorb the redirected traffic. Otherwise, the rollout can cause a secondary outage even if the new version has no bugs.

Do not assume failover will succeed simply because it is configured. Test load-absorption capability, DNS/routing convergence, and dependency capacity.

## 11. Per-site readiness and health checks

One Ready instance does not mean the whole site is ready. Checks may be needed at multiple levels:

- **Process health:** the process is alive and not crashing.
- **Readiness:** the instance can accept requests.
- **Dependency readiness:** required databases, caches, brokers, or services are reachable.
- **Site health:** sufficient replicas, routing, and network paths within the site are working.
- **Regional health:** shared services in the region are stable.
- **Business health:** representative transactions complete correctly.

Readiness probes should reflect the ability to safely receive traffic, without necessarily waiting on every non-essential warm-up task. If probes are too strict, instances may never receive traffic; if too loose, requests will go to unready instances.

Check health by site and revision. Global aggregated metrics can hide a failing site while other sites run well.

## 12. Guardrails to continue, pause, or roll back

Guardrails are measurable conditions that decide whether a rollout may expand. They can include:

**Technical:**

- Error rate by site and revision.
- p95/p99 latency.
- CPU, memory, disk, and network saturation.
- Restarts, OOMs, and readiness failures.
- Queue lag, consumer errors, and database connections.
- Dependency timeouts and retry rates.

**Business:**

- Transaction completion rate.
- Payment success or order creation.
- Duplicate transactions.
- Fulfillment time.
- Count of users experiencing errors by site.
- Support ticket rate.

A guardrail needs thresholds, an observation window, minimum sample requirements, and actions upon breach. Severe errors like duplicate transactions or data loss may require stopping immediately without waiting for sample thresholds. For noisy metrics, require sustained duration or baseline comparisons.

## 13. Observation windows between groups

After a group completes deployment, observe long enough before expanding. Duration depends on:

- How quickly errors surface.
- Actual traffic volume at the site.
- Time to complete one business cycle.
- Time for queue backlogs to reveal issues.
- Frequency of batch jobs or scheduled tasks.
- Telemetry and business event latency.
- Rollback capability and severity.

A low-traffic site may require a longer window to collect sufficient requests. A system running hourly batches must wait through the relevant cycle. Do not apply the same short fixed observation time to every type of service.

If technical metrics are stable but business events lack sufficient samples, hold the rollout at the current group until adequate evidence is gathered. If a severe error occurs, stop immediately per guardrails.

## 14. Managing data and schemas when sites run different versions

During a phased rollout, site A may run the new version while site B still runs the old version. If sites share a database or event stream, both versions may read and write data concurrently.

Ensure that:

- The new schema is compatible with the old version during the rollout window.
- New producers do not emit payloads that old consumers cannot read.
- Migrations are decoupled from per-site deployments when needed.
- New fields have valid defaults or fallbacks.
- Old fields are not removed until all sites and consumers have migrated.
- Event replay and retention still support active versions.
- Rollback does not cause old code to misread new data.

Prefer expand-and-contract: expand the schema first, deploy compatible readers, switch writers, observe, and only remove old structures in a later release. For per-site data, define migration order and independent recovery capabilities.

## 15. Shared dependencies and control plane

A multi-site system often has shared components:

- Identity provider.
- Configuration service.
- Artifact registry.
- Database or global data store.
- Message broker.
- DNS and traffic manager.
- Deployment controller.
- Observability backend.
- Certificate authority or secret manager.

If a change is deployed to a shared control plane, it can impact every site at once. Identify which components are global, which are partitioned, and which can fail independently.

Separate rollouts for the control plane and data plane may be necessary. The control plane can be upgraded first with backward compatibility; then the data plane is upgraded by group. If versions are not compatible, design a clear upgrade order and rollback capability.

Do not assume sites are independent merely because they are in different regions. Inspect the dependency graph and failure domains before treating a group as a canary.

## 16. Handling failures in a group

If a site or group breaches a guardrail:

1. Pause the rollout so the new version is not pushed to the next group.
2. Identify the scope: site, region, tenant, revision, and request type.
3. Check actual traffic and shared dependencies.
4. Stop jobs or automation from continuing promotion.
5. Shift traffic away from the failing group if routing and capacity allow.
6. Roll back that group or apply a forward-fix per the runbook.
7. Inspect schemas, data, and side effects already incurred.
8. Verify remaining groups are not indirectly affected.
9. Collect logs, metrics, traces, and release metadata.
10. Resume rollout only once the root cause is understood and guardrails pass.

Do not automatically roll back all sites if the failure is isolated to one group and other sites are stable, unless there is evidence that a shared component or global data is affected. Conversely, do not treat a failure as isolated to one site if it actually stems from a shared control plane or database.

## 17. Per-group rollback and recoverability

Per-group rollback can limit impact when the new artifact has only deployed to part of the fleet. However, verify:

- Which sites can roll back independently.
- Whether the old artifact is still retained and deployable.
- Whether the old config is compatible with the current state.
- Whether traffic can shift to another site.
- Whether data has been written using a new schema.
- Whether workers or messages are currently in flight.
- Whether rollback creates a prolonged mixed-version state.

If sites share a database, rolling back code at one site must remain compatible with the new schema. If one site has written new data, old code must be able to read it. When safe rollback is impossible, pause the rollout and issue a compatible forward-fix.

Store a per-site release manifest: artifact digest, config version, schema level, deployment timestamp, and status. The manifest helps pinpoint exactly which groups need rollback or continuation.

## 18. Combining multi-site with blue-green and canary

Phased rollout organizes expansion order; canary and blue-green are version-switching techniques. They can be combined:

- Canary by site: one site receives the new revision first.
- Canary by traffic within a site: a subset of requests goes to the new revision.
- Blue-green within each region: prepare the green environment, test, then switch traffic.
- Rolling by cell: upgrade cells one after another.
- Hybrid: canary one site, then blue-green across the remaining regions.

Choose techniques based on capacity provisioning, traffic-splitting methods, data state, and transition times. Blue-green may temporarily require double compute; canary requires sufficiently granular per-revision metrics; rolling updates require surge and unavailable replica controls.

## 19. Controlled rollout automation

The pipeline can automate each stage:

1. Verify artifact digest and provenance.
2. Read the rollout group list from the approved release plan.
3. Check preconditions for the current group.
4. Deploy to the group.
5. Wait for readiness and smoke tests.
6. Observe guardrails over the configured window.
7. Evaluate continue, pause, or roll back.
8. Record the release state and advance to the next group.

Automation needs clear limits:

- Do not auto-expand when telemetry is missing or stale.
- Do not bypass approvals for critical environments.
- Enforce concurrency control to avoid two overlapping releases.
- Use bounded timeouts and retries.
- Retries must be idempotent.
- Provide manual pause and emergency stop controls.
- Record who or which workflow approved continuation.
- Do not treat missing metric data as passing metrics.

A good rollout controller can automatically halt when guardrails fail, while resuming after an incident should require review and approval per policy.

## 20. Deployment schedules, timezones, and site ownership

Multi-site rollouts can span multiple timezones and operational teams. The plan should specify:

- Deployment window per site.
- Standard timezone and local time.
- Site owner and on-call responder.
- Minimum observation duration.
- Maintenance windows or business blackouts.
- Site order and dependencies.
- Incident communication channels.
- Stop conditions and decision authorities.

Do not start a rollout at a site without an assigned owner or access to telemetry. If a deployment spans multiple shifts, provide a clear handoff covering group states, metrics, decisions, and next steps.

## 21. Example: phased rollout for a multi-region service

Suppose an API service runs in three regions: North, Central, and South. Each region has different cells, traffic, and dependencies. A new version changes connection pooling and request routing.

Illustrative plan:

| Stage | Group | Scope | Expansion criteria |
|---|---|---|---|
| 0 | Internal | One test cell | Smoke tests, readiness, and dependencies pass |
| 1 | Canary | One cell in North, small traffic | p95, error rate, DB connections, and transaction success within guardrails |
| 2 | Early sites | Remaining cells in North | No increase in queue/connection saturation |
| 3 | Region expansion | Central then South | Verify network and workload differences |
| 4 | Fleet completion | Remaining cells | All sites pass and no unplanned old revisions remain |

In each stage:

1. Verify artifact digest and config version.
2. Check remaining capacity in the region.
3. Deploy to the designated cell or batch.
4. Wait for Ready instances and run smoke tests.
5. Shift traffic per the approved ratio.
6. Monitor latency, errors, database connections, retries, and business transactions.
7. Record the continue or pause decision.
8. Advance to the next group only after the observation window passes.

If North experiences connection saturation, pause the rollout. Do not proceed to Central and South merely because those two regions have not deployed yet; check whether the database or dependencies are shared. If the defect belongs strictly to North's configuration, you can roll back the North group and keep other regions on the current version while investigating.

## 22. Measuring phased rollout effectiveness

Rollout process effectiveness can be evaluated using metrics:

- Time from start to completion per group.
- Time to detect defects after the first group receives traffic.
- Time from detection to pause.
- Number of sites or users impacted before halting.
- Percentage of rollouts requiring pause or rollback.
- Deploy success rate by site/region.
- Recovery time for failed groups.
- Number of manual interventions required.
- Number of errors caused by per-site configuration or dependency differences.
- Percentage of rollouts with complete telemetry and release metadata.

The goal is not to make every rollout as slow as possible. A good process limits blast radius while still achieving appropriate delivery speed. Batch sizes and observation windows can be tuned based on failure history, site independence, and criticality.

## 23. Common mistakes

**Grouping by machine count without considering dependencies:** groups can still share impacts from a common database or control plane.

**Unrepresentative canary:** the test site has traffic and configurations different from production, failing to catch real defects.

**Expanding based solely on deploy success:** containers start, yet transactions or business outcomes may be wrong.

**Not preserving capacity:** draining one region overloads the other regions.

**Aggregated metrics hiding site failures:** global dashboards look stable while one region fails severely.

**Incompatible schemas:** new sites write data that old sites cannot read.

**Unconverged routing:** traffic still hits the faulty version via caches, sticky sessions, or stale rules.

**Automation continuing when telemetry breaks:** missing metrics are misinterpreted as passing guardrails.

**Non-independent rollbacks:** rolling back one site alters a shared database or configuration.

**No site owner:** nobody is available locally to verify readiness, traffic, and impact.

## 24. Checklist before, during, and after rollout

Before rollout:

- [ ] Map of sites, regions, cells, and shared dependencies exists.
- [ ] Rollout groups reflect actual blast radius.
- [ ] Representative canary and expansion order are selected.
- [ ] Artifact digest and config versions are fixed.
- [ ] Schemas/data are compatible during the mixed-version period.
- [ ] Capacity is sufficient when a group drains or fails over.
- [ ] Health checks, metrics, logs, and traces can be segmented by site/revision.
- [ ] Guardrails, observation windows, and stop conditions are defined.
- [ ] Rollback/roll-forward runbooks and per-site owners are ready.

During rollout:

- [ ] Deploy to the right group with the right digest.
- [ ] Verify readiness at instance, site, and business levels.
- [ ] Verify actual traffic after every shift.
- [ ] Monitor latency, errors, saturation, and business metrics by site.
- [ ] Check shared dependencies and queue backlogs.
- [ ] Pause when telemetry is missing, stale, or guardrails are breached.
- [ ] Record decisions, timestamps, and release state per group.

After rollout:

- [ ] All groups run the approved revision and configuration.
- [ ] No unplanned traffic reaches old or faulty versions.
- [ ] Capacity and dependencies are stable across all regions.
- [ ] Queues, data, and transactions are reconciled.
- [ ] Temporary rollout resources are cleaned up under control.
- [ ] Release records and per-group results are archived.
- [ ] Open exceptions and residual risks have assigned owners.

## Conclusion

Phased rollouts limit blast radius by expanding changes across sites, regions, or cells in a defined order, with checkpoints between stages. Grouping must be based on topology, traffic, data, and shared dependencies; splitting by instance count alone does not guarantee fault isolation.

A safe phased rollout requires immutable artifacts, controlled per-site configuration, reserve capacity, verifiable routing, compatible schemas, and both technical and business guardrails. Pipelines advance only when the current group passes readiness and its observation window. When defects occur, pause first, determine the blast radius, and choose rollback or forward-fix based on data state. Per-group release records let operations teams know exactly which sites have upgraded, which are serving, and what action comes next.
