# Distinguishing Version Upgrades from Failover to a Standby Site

A system deployed across multiple sites can change along two independent dimensions. Release teams can upgrade the running application version; operations teams can also shift service from the primary site to a standby site when the current site can no longer serve. The two operations sometimes happen close together, yet they solve two different problems.

**Version deployment** changes the running software, configuration, or schema. **Site failover** changes where traffic is received or which site holds the primary serving role. Failover does not inherently upgrade software; deployment does not inherently shift service to another site. Confusing the two concepts can cause teams to accidentally alter both code and topology simultaneously during an incident, making root cause and blast radius difficult to determine.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, version state and site state must be managed separately. Each site must know which artifact is running, how far data is synchronized, which site is receiving traffic, and what conditions permit role transitions. When deployment and failover must be combined, the order of operations must be based on software compatibility, data state, capacity, and RTO/RPO targets.

## 1. Two distinct axes of change

Version deployment and site failover can be viewed as two independent axes:

- **Version axis:** which revision of the application, configuration, and schema is running?
- **Site axis:** which site or region is serving traffic and holds write authority?

A deployment can change the version at the current site without changing where service is hosted. A failover can shift traffic to a standby site running the same synchronized version. In some scenarios, failover may be followed by a deployment to fix a bug, yet those are two separate decisions and two separate changes.

| Aspect | Version deployment | Failover to standby site |
|---|---|---|
| Goal | Put new code/config/schema into operation | Maintain service when current site cannot serve |
| Primary change | Artifact, configuration, migrations, feature flags | Traffic routing, site role, write authority, and replication state |
| Trigger | Approved release | Site failure, disconnect, maintenance, or DR drill |
| Success when | New version passes health checks and SLOs | Target site serves properly and data meets requirements |
| Primary risks | Regressions, incompatibility, failed migrations | Data loss, split-brain, misrouting, insufficient capacity |
| Required evidence | Digest, revision, rollout status | Site role, replication lag, fencing, traffic, and data consistency |

Both require runbooks, observability, and recovery plans. However, pass/fail criteria must match each operation's specific goal.

## 2. Deployment is not failover

Deployment typically executes steps such as fetching artifacts, verifying provenance, applying configuration, running compatible migrations, creating new instances, checking readiness, and shifting traffic to the new revision.

Failover typically executes steps such as confirming the primary site is no longer safe or available, preventing the old site from continuing to write, verifying data state at the standby site, promoting serving authority at the target site, and shifting traffic.

A successful deployment at the primary site does not prove the standby site can serve. The standby site may lack secrets, configuration, capacity, certificates, up-to-date data, or required dependencies.

Similarly, a successful failover does not prove the software version was upgraded. The standby site may be running an older version, provided that version is compatible with the data and serving requirements at the time of cutover.

## 3. States that must be tracked separately

In a multi-site system, a release record recording only a version is insufficient to describe operational state. At a minimum, track:

- **Application revision:** code version or image digest.
- **Configuration revision:** configuration version applied at the site.
- **Schema/data level:** schema version and migration state.
- **Site role:** primary, active, standby, passive, or recovering.
- **Traffic state:** percentage of traffic received and routing destination.
- **Write authority:** which site is currently permitted to write data.
- **Replication state:** replication healthy, lagging, paused, or rebuilding.
- **Health state:** readiness, dependency health, and business health.
- **Release state:** planned, deploying, verified, paused, or rolled back.

These states must be recorded per site with timestamps. For instance, after failover, site B may be primary running application revision 42, while site A is fenced and in `recovering` state. Looking only at a global dashboard, an on-call engineer might miss that site A still has an old worker holding write permissions.

## 4. Active-active and active-passive

How sites are structured affects the failover procedure.

### Active-passive

One primary site serves traffic; a standby site synchronizes data and maintains capacity to take over when needed. The standby site may pre-run the application without receiving business traffic, or receive only test traffic.

Advantages:

- Data write roles are generally clearer.
- Transition procedures can focus on one target site.
- The standby site can be kept isolated to reduce concurrent-write risk.

Limitations:

- Standby capacity may be insufficient if not maintained.
- Some components require time to start or scale out.
- Replication lag can leave standby data older.
- Infrequent drills allow runbooks to go stale.

### Active-active

Multiple sites serve traffic concurrently. Data can be partitioned by tenant, shard, or synchronized multi-directionally depending on architecture.

Advantages:

- Traffic is already distributed across multiple sites.
- One site can continue serving part of the user base when another site fails.
- Capacity across multiple locations can be utilized.

Limitations:

- Conflicts and consistency must be handled.
- Some transactions require cross-site coordination.
- Failover may involve shard or tenant ownership transfers.
- Not all workloads safely support multi-site writes.

Active-active does not mean every database can accept writes everywhere. Clearly define which data is written where, how conflicts are resolved, and conditions for transferring ownership.

## 5. Planned failover and unplanned failover

**Planned failover** is a prepared site transition, commonly used for maintenance, DR testing, or workload migration. Writes can be throttled or stopped, replication allowed to catch up, and write authority and routing transferred in order.

**Unplanned failover** occurs when the primary site fails or becomes unreliable. The old site may be unreachable, whether the last transaction committed may be unknown, and waiting for full synchronization may be impossible. This is harder because availability must be balanced against data consistency.

| Criterion | Planned failover | Unplanned failover |
|---|---|---|
| Preparation | Scheduled window and on-call staff | May happen unexpectedly |
| Old site | Can usually drain and stop writes cleanly | May be disconnected or running isolated |
| Replication | Can wait to sync up to target point | Lag or untransferred logs may exist |
| Fencing | Can execute prior to transition | Must prove old site cannot keep writing |
| Routing | Shifted on schedule and verified | Requires rapid yet controlled decision |
| Data risk | Usually lower with proper procedure | Transactions in replication window may be lost |

Do not call a simple traffic shift a complete failover if write authority, queues, scheduled jobs, and stateful dependencies have not been transferred or isolated.

## 6. Disaster recovery, high availability, and failover

These concepts are related but distinct:

- **High availability (HA):** designing a system to keep serving when a component or site fails, usually with low disruption.
- **Disaster recovery (DR):** capability to restore service and data after a major outage, potentially requiring restoring from backups or rebuilding infrastructure.
- **Failover:** the act of transferring the serving role from an active component/site to another component/site.
- **Failback:** returning service to the original site or a designated site after the incident is resolved.
- **Deployment:** introducing a new software or configuration version into an environment.

HA may use automated failover. DR usually requires broader runbooks covering data, identity, networking, DNS, artifacts, secrets, and operations. Deployments can happen inside an HA/DR environment, yet do not replace those mechanisms.

## 7. RTO and RPO govern failover decisions

Two key objectives:

- **RTO (Recovery Time Objective):** target maximum time to restore service to an acceptable level.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed as a time interval.

RTO drives how standby sites are prepared: pre-running standby, warm pools, automation, DNS/routing, and verification time. RPO drives replication mechanisms, log shipping, snapshots, and whether failing over to a partially synchronized copy is acceptable.

For example, if target RPO is 5 minutes while replication lag is 20 minutes, failover can violate the data objective. Authorized decision-makers must understand the transaction volume at risk and approve the decision per policy. Never describe RPO as a guarantee that data will never be lost.

RTO must also be measured in drills from incident detection/declaration until the service is verified serving, not merely the runtime of the promote command.

## 8. Replication and data freshness

A standby site can only serve data it has received or can recover. Replication can be:

- **Synchronous:** write acknowledgment depends on data being durably written across multiple locations per implementation mechanism. Can reduce data loss, yet increases latency and network dependence.
- **Asynchronous:** primary confirms writes before copies at other sites catch up. Reduces write latency, yet incurs replication lag and potential loss of recent changes upon primary failure.
- **Semi-synchronous or quorum-based:** combines confirmation conditions across a specific number of replicas or quorum.

Monitor replication lag, received/applied log positions, pending transactions, and consistency state. A lag metric in seconds alone may not suffice; you need to know whether transactions are in flight and whether the target site can replay logs to a safe point.

For data partitioned by site, inspect each shard or partition. A healthy aggregate replication metric can hide an important partition falling behind.

## 9. Fencing and preventing split-brain

Split-brain happens when two sites both believe they are primary and accept writes for a dataset requiring a single write authority. This can cause conflicts, lost updates, or hard-to-merge data branches.

Fencing prevents the old site from continuing write-authorized operations after the role has transferred. Depending on architecture, use:

- Time-bounded leases or distributed locks with epoch verification.
- Quorum or consensus to determine the valid primary.
- Revoking credentials or write permissions of the old site.
- Cutting network paths to databases or storage.
- Stopping workloads or isolating old nodes.
- Storage-level fencing or generation tokens.

Changing DNS or load balancers alone is not fencing. The old site can still receive requests from old clients, workers, queue consumers, or internal connections and continue writing. Before promoting the standby site, have evidence that the old site cannot write concurrently, or have an explicitly designed conflict resolution mechanism.

## 10. Routing and DNS do not dictate data state

Traffic routing controls only where requests go. It does not automatically sync databases, transfer write authority, migrate queues, or stop background jobs at the old site.

Routing mechanisms can include:

- DNS failover or geo routing.
- Global load balancers.
- Anycast or edge routing.
- API gateways and service meshes.
- Tenant/shard routing.
- Static routes or client configuration.

When switching sites, account for DNS TTL, resolver caches, connection pooling, sticky sessions, client retries, and internal routes. Traffic may keep hitting the old site for some time after DNS updates.

Verify with telemetry at both source and target: request counts, active connections, routing decisions, site identities, and release/site markers. Do not conclude failover is finished simply because a public hostname health check passes.

## 11. Version deployments at the standby site

The standby site needs to run a version compatible with current data state and clients. Three common setups:

1. **Keep the same version:** both primary and standby run the same artifact digest and compatible configuration. This is the easiest to reason about during failover, yet requires release synchronization procedures.
2. **Standby runs a compatible older version:** usable during upgrade windows if backward compatibility is guaranteed and tested.
3. **Standby is upgraded first:** upgrade the standby site, verify, then upgrade the primary or shift traffic as planned. This must ensure failing over to the newer standby creates no incompatibility with the old primary or shared schemas.

Do not allow the standby site's version to drift for too long. A site that has never been upgraded may lack dependencies, certificates, or schemas compatible with current state. Document supported version skew and maximum allowed duration.

## 12. Version skew in multi-site environments

Version skew is the state where sites or components run different versions over the same period. It can occur during phased rollouts, failovers, or failback.

Check compatibility between:

- Application revisions and API contracts.
- Event producers and consumers.
- Database schemas and running code.
- Inter-service protocols.
- Cache formats and serialized objects.
- Control plane and data plane.
- Client versions and server versions.

If site A runs a new version while site B runs an old version, traffic may move back and forth between the two sites. If sessions or data written by the new version cannot be read by the old version, failover will surface errors even though site B has healthy infrastructure.

Prefer expand-and-contract and contract compatibility. Keep schemas, events, and APIs compatible throughout the mixed-version window. Remove old fields, endpoints, or formats only after all sites, workers, and consumers have transitioned and the rollback window has closed.

## 13. Separating traffic shifting from write-authority transfer

A failover can involve multiple distinct permissions and roles:

- Receiving read traffic.
- Receiving write traffic.
- Acting as primary database.
- Publishing events to brokers.
- Running scheduled jobs.
- Executing batches or settlements.
- Granting worker leases.
- Serving files/objects or caches.

Not all roles need to transfer at the same instant. One site may take read traffic before receiving write authority, or serve APIs while scheduled jobs still run only on a designated primary.

Maintain an ownership matrix by site and workload type. When transferring roles, verify each function has exactly one owner if it does not support parallel execution. This prevents two schedulers from sending duplicate notifications or two workers from performing the same side effect.

## 14. Planned failover: controlled site transition procedure

A typical planned failover procedure:

1. Approve the change and announce the transition window.
2. Verify the target site is healthy, has sufficient capacity, and holds appropriate artifacts/configs.
3. Check replication lag, transaction logs, and data state.
4. Throttle or pause new writes per maintenance plan if needed.
5. Wait for in-flight transactions to complete or handle per rules.
6. Synchronize data to the defined cutover point.
7. Fence or revoke write authority at the old site.
8. Promote the target site and verify write authority.
9. Transfer routing, queue ownership, and scheduled jobs in order.
10. Run technical smoke tests and business transactions.
11. Monitor SLOs, replication, error rates, and data consistency.
12. Record the new site role and keep the old site in standby/recovery state.

Exact ordering depends on the database and platform. With consensus systems or managed databases, promotion may be executed by an orchestration service. Runbooks must state which actions the platform automates and what evidence confirms completion.

## 15. Unplanned failover: incident decision-making

During an incident, draining the old site or verifying its final state is not always possible. Before promoting the standby site, assess:

- Has the old site truly lost serving capability, or is connectivity lost only from one direction?
- Can the old site still write to the database or broker?
- Up to which transaction/log position does the target site hold data?
- Did replication stop before receiving sufficient logs?
- Can the old site be fenced from the control plane or storage?
- Does RPO permit the current potential data loss?
- Does the target site have capacity and dependencies to take traffic?
- Is there a risk of two sites operating independently?

If you cannot prove the old site is fenced, promoting the target site can create split-brain. Use pre-designed fencing procedures; do not rely on guesses that the old site "looks dead."

If the target site's data has not caught up, authorized decision-makers must decide based on RPO and business impact. Document the recovery point, potentially lost transactions, and reconciliation plan once the old site recovers.

## 16. Failback to the original site

Failback returns service from the standby site back to the original site or a chosen long-term primary. Do not perform it merely because the old site is back online.

Before failback:

- Confirm the root cause of the outage at the old site has been remediated.
- Rebuild or resync data in the correct direction.
- Confirm the old site has no divergent data needing merging.
- Ensure only a single write authority exists.
- Verify compatible versions and configurations.
- Test capacity and dependencies.
- Establish a cutover window and rollback criteria.
- Execute a reverse planned failover per runbook.

While the standby site acted as primary, new data may exist only at that site. Never bring the old site back with its old write permissions before synchronization and fencing complete. Failback is a controlled role transition, not a machine restart.

## 17. When to deploy first, fail over first, or keep them separate?

The decision depends on the incident type and objective:

| Scenario | Commonly considered approach | Reason |
|---|---|---|
| Primary site infrastructure outage, app version still good | Fail over first | Goal is to restore serving location |
| Buggy release across all sites, healthy infrastructure | Version rollback/forward-fix | Switching sites does not fix shared code bugs |
| Primary site requires planned maintenance | Planned failover, then maintenance | Separates role change from software change |
| Standby runs incompatible version | Verify/bring standby to compatible version before switching if time permits | Avoids failing over to code unable to read data |
| Data corruption replicated to standby | Halt writes, evaluate data recovery | Failover could carry corrupted data along |
| Shared control plane fails | Assess control plane and site scope | Failover may not help if both sites depend on the same control plane |
| Need to upgrade app across multiple regions | Phased deployment by group | Limits blast radius of software changes |

During severe incidents, restoring availability may take priority over upgrading versions. However, if the standby site runs an artifact known to be faulty or incompatible, weigh alternative recovery options and document the risks explicitly.

## 18. Do not combine two major changes unnecessarily

If you simultaneously change application version, schema, traffic routing, and primary site, when an error happens it becomes hard to tell where the cause came from. Multiple variables appear at once:

- New code has a bug.
- Target site has different configuration.
- Replication has not caught up.
- DNS/routing has not converged.
- Clients hold old sessions.
- Schema is incompatible.
- Capacity at target site is insufficient.

Whenever possible, separate deployment and failover into changes with distinct checkpoints. For example: verify the standby has a compatible version first; perform failover; observe stability; and only then release the new version per rollout plan. If business needs force combining them, require an integrated runbook with dependencies, guardrails, and per-step rollback.

## 19. Capacity and dependencies at the standby site

A standby can take traffic only if it has sufficient resources and required dependencies work. Check:

- CPU, memory, storage, and network throughput.
- Number of replicas or workers that can launch.
- Database connection budgets.
- Queue broker and consumer capacity.
- Cache size and warm-up.
- DNS, certificates, and network paths.
- Identity provider and secret manager.
- External service rate limits.
- Object storage and file access.
- Monitoring, logging, and tracing.

A standby site may be provisioned with lower capacity than the primary site to save costs. During failover, know whether it can serve full load, partial load, or only priority functions. If capacity is insufficient, implement load shedding, queueing, or traffic prioritization.

Rehearse failover at representative load to measure scale-up time and verify dependencies do not suffer connection storms. Do not test only a lightweight health endpoint.

## 20. Data, queues, and side effects when switching sites

Failover can impact many forms of state:

- Database transactions and logs.
- Message queues, consumer offsets, and dead-letter queues.
- Object storage and file metadata.
- Caches and sessions.
- Scheduled jobs and distributed locks.
- Search indexes and read models.
- Payment or notification providers.
- Event streams and replication checkpoints.

A message already processed by a consumer at the old site whose offset has not yet replicated may be reprocessed at the new site. Use idempotency keys, deduplication, and reconciliation. A payment request may have already been processed by a provider even though the old site never received the response; do not blindly resend.

After failover, reconcile business state and handle side effects through compensating procedures. Shifting traffic does not undo transactions already executed on external systems.

## 21. Observability must distinguish site and version

Global dashboards must show both site role and application revision simultaneously. Tag telemetry with:

- Site/region/cell.
- Application version and artifact digest.
- Configuration revision.
- Site role and write authority.
- Deployment ID or failover event ID.
- Traffic share and routing destination.
- Replication lag or log position.
- Dependencies and business transaction types.

On failover, emit an explicit event recording timestamp, source site, target site, reason, initiating person or automation, and data state. On deployment, emit a separate event with artifact digest and revision.

Alert when two sites both report primary, an unintended site receives writes, replication lag exceeds thresholds, traffic still hits a fenced site, or incompatible revisions appear in the same topology.

## 22. Non-incident multi-site deployment workflow

A normal upgrade plan can include:

1. Select artifact digest and verify provenance.
2. Check version compatibility across sites, consumers, and schemas.
3. Prepare schemas via expand-and-contract if needed.
4. Verify standby is healthy and replication is stable.
5. Deploy to a canary group by site or cell.
6. Check health, business metrics, and dependencies.
7. Expand by group, maintaining capacity and version compatibility.
8. Verify all sites run the desired revision.
9. Update release manifests and standby status.
10. Retain rollback targets for the policy window.

During this process, there is no need to fail over merely because one site was upgraded. Traffic can continue serving at the current primary while other sites update, provided coexisting versions are compatible.

## 23. Reference failover runbook

A runbook must be tailored to the database, orchestrator, network, and business process. Reference structure:

### Before promoting

- Identify primary site and target site.
- Check health and capacity of target site.
- Determine replication position and expected RPO.
- Stop or fence write authority at the old site.
- Verify no other writers are active.
- Identify queue, scheduler, and job ownership.

### During role transition

- Promote the database or data service using supported mechanisms.
- Grant write authority to the target site.
- Transfer queue consumers and scheduled jobs.
- Update routing and traffic weights.
- Verify DNS/routing convergence.
- Run smoke tests and controlled verification transactions.

### After transition

- Monitor latency, errors, capacity, and business outcomes.
- Reconcile transactions and messages.
- Record site role, version, configuration, and replication state.
- Keep the old site fenced in recovery state.
- Open incident follow-ups if RPO, RTO, or data consistency was violated.

Do not use a generic checklist in place of platform-specific commands and ordering. Each promote/fence action needs verification criteria and instructions if a command fails mid-way.

## 24. Example: failover does not mean version upgrade

Suppose site North is serving on application version 12. Site South is standby and also runs version 12. The database replicates asynchronously; replication lag is typically under one minute. A network outage cuts North off from most users, yet it may still reach the internal database.

The team must not immediately enable South and allow both sites to write. The procedure requires:

1. Confirm North has lost serving capability from users' perspective.
2. Check whether North still has a write path.
3. Fence North or verify the quorum mechanism revoked write authority.
4. Read the replication position at South and estimate potential data loss.
5. Decide on failover based on RPO and incident policy.
6. Promote South to primary.
7. Shift traffic and required workers/schedulers to South.
8. Run API and business transaction checks.
9. Monitor South on version 12 until the service stabilizes.
10. After North is fixed, resync data and prepare failback via the planned procedure.

Version 12 remains the running version. If the team wants to fix a software bug, that is a separate deployment after failover stabilizes and compatibility is confirmed.

## 25. Example: phased deployment with a standby

A service runs in two regions with North primary and South standby. The team wants to upgrade from version 20 to version 21.

A plan could be:

1. Verify version 21 is compatible with the current schema and version 20.
2. Check that South can take over while some sites run version 21.
3. Deploy version 21 to a canary cell in North.
4. Observe latency, errors, transaction success, and replication.
5. If passing, expand version 21 within North in batches.
6. Upgrade South using the same artifact digest, keeping it in standby role if policy allows.
7. Verify version skew is eliminated and failover drills pass.
8. Update release manifests for both sites.

If South cannot upgrade within that window, state explicitly whether the older version is supported for failover and the version skew deadline. Never declare DR ready if the standby site runs code incompatible with new schemas or data.

## 26. Common mistakes

**Treating a DNS change as a complete failover:** the old site may still write data or run workers.

**Treating failover as a deployment:** switching sites does not fix regressions inside the artifact.

**Upgrading versions and switching primaries simultaneously without checkpoints:** makes root cause hard to isolate when failures appear.

**Not fencing the old site:** creates split-brain and divergent writes.

**Not checking replication lag:** target site may miss recent transactions.

**Standby version drift:** when failover is needed, code or dependencies are incompatible.

**Checking only health endpoints:** misses transaction, queue, or side-effect failures.

**Not checking capacity:** standby site starts up yet collapses under load.

**Failing back too early:** old site has not resynced or resolved conflicts.

**Not transferring schedulers/consumers:** both sites run jobs or neither processes them.

**Dashboards showing only global state:** cannot tell which site is primary or which revision is running.

## 27. Pre-deployment and failover checklist

Before multi-site deployment:

- [ ] Artifact digest and provenance are verified.
- [ ] Version compatibility across sites, clients, consumers, and schemas is evaluated.
- [ ] Per-site configuration revisions are managed.
- [ ] Canary groups and guardrails are defined.
- [ ] Capacity is sufficient during rolling updates.
- [ ] Standby has been checked and runs a compatible version.
- [ ] Rollback targets and release manifests are stored.

Before failover:

- [ ] Source site and target site are identified.
- [ ] Failover triggers and decision authority are clear.
- [ ] Replication state, lag, and RPO are evaluated.
- [ ] Fencing mechanism and write-authority verification exist.
- [ ] Target site capacity, dependencies, and networking are sufficient.
- [ ] Routing, queue, scheduler, and worker ownership have a plan.
- [ ] Technical and business smoke tests are ready.
- [ ] RTO and on-call responders are identified.

After failover:

- [ ] Only the designated site holds write authority.
- [ ] Actual traffic reaches the target site.
- [ ] Data consistency and transactions are reconciled.
- [ ] Queues, consumers, and scheduled jobs operate properly.
- [ ] Old site is fenced and in recovery state.
- [ ] Site role, application version, and config revision are recorded.
- [ ] Resync and failback plans exist if needed.

After failback or release completion:

- [ ] No split-brain or replication divergence remains.
- [ ] Sites run approved versions and configurations.
- [ ] Capacity and SLOs are stable.
- [ ] Faulty artifacts and temporary states are managed per retention policy.
- [ ] Timelines, decisions, and drill results are archived.
- [ ] Remaining risks have assigned owners.

## Conclusion

Version deployment changes the running software or configuration; failover changes which site or component holds the serving role. The two operations can coordinate, yet do not replace each other. A standby site with healthy infrastructure can still be incompatible with the current version or schema; a successful deployment likewise does not prove DR capability.

Multi-site systems must manage application revision, configuration revision, site role, traffic state, write authority, and replication state separately. Planned failover requires synchronization and controlled role transfer; unplanned failover requires evaluating RPO, fencing, and split-brain risk. After switching sites, verify data, routing, workers, and business flows. When deploying alongside a failover, separate checkpoints and document the sequence explicitly to reduce concurrent variables and preserve investigative and recovery capability.
