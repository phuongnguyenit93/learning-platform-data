# Rehearsing Recovery and Explicitly Recording Time and Data Loss Limits

## 1. Why Are Recovery Drills Needed?

A backup only proves the system created a copy at a point in time. It does not prove the organization can recover the service, read the data, route users to the recovery environment, or complete the work within a business-acceptable timeframe.

A trustworthy recovery plan must be validated through drills. Drills help the team answer concrete questions:

- How quickly can an incident be detected and the decision made to switch to recovery?
- Is the latest backup complete, consistent, and accessible?
- Can dependent infrastructure be stood up in another region or account?
- How many minutes or hours of data are missing compared to the incident timestamp?
- Can the application boot, authenticate, read, and write data?
- Are DNS, certificates, secrets, IAM, and network connectivity ready?
- Who has authority to declare failover, who verifies data, and who communicates results?
- When can service fail back to the primary environment?

In the Terraform module, drills also verify the ability to recreate infrastructure from HCL, modules, provider lock files, and managed dependencies. Terraform can rebuild resources, but it does not automatically restore database contents, files, or transaction logs. Both parts must be coordinated within one runbook.

## 2. Two Critical Limits: RTO and RPO

**RTO (Recovery Time Objective)** is the target maximum time to restore a service to an agreed operational level after an incident.

**RPO (Recovery Point Objective)** is the maximum time span of data loss acceptable to the business, measured backward from the incident timestamp to the latest recoverable data point.

| Metric | Question to answer | Common units |
|---|---|---|
| RTO | How long is the service permitted to be disrupted at most? | Minutes or hours |
| RPO | How much time worth of data can be lost at most? | Seconds, minutes, or hours |
| MTPD/MAO | How long can the service be down at most before consequences become unacceptable? | Hours or days |
| WRT | After the service is running again, how long is needed to verify and clear backlogged work? | Minutes or hours |

MTPD (Maximum Tolerable Period of Disruption), sometimes called MAO (Maximum Acceptable Outage), is the maximum business disruption limit that can be endured. RTO must be smaller than this limit to leave time for verification and clearing backlogs.

WRT (Work Recovery Time) is the time to finish tasks needed after technical systems are operational, such as reconciling transactions or manually re-entering interim data. Measuring only until the server boots risks declaring recovery successful prematurely.

## 3. RTO Must Include the Entire Recovery Chain

RTO is not just the time to provision a VM or restore a volume. A realistic RTO benchmark must count every phase from incident detection until the service meets business criteria.

It can be broken down into:

1. Detecting and confirming the incident.
2. Activating the incident/DR plan.
3. Deciding on recovery or failover.
4. Granting permissions and preparing the recovery environment.
5. Standing up networking, compute, storage, and identity.
6. Restoring data and running recovery procedures.
7. Starting applications and dependencies.
8. Checking data, security, and health.
9. Shifting traffic or opening access.
10. Confirming the service meets acceptable levels.

For example, the target RTO is 90 minutes. If detection and decision take 20 minutes, building infrastructure takes 25 minutes, restoring data takes 30 minutes, and testing/cutover takes 25 minutes, the total is already 100 minutes. Each step may look close to target, yet overall RTO is missed.

~~~mermaid
flowchart LR
    A["Incident starts"] --> B["Detect and decide"]
    B --> C["Prepare recovery environment"]
    C --> D["Build infrastructure"]
    D --> E["Restore data"]
    E --> F["Start and validate"]
    F --> G["Cutover / open service"]
    G --> H["Confirm RTO"]
~~~

Record timestamps for each step during drills. If steps run in parallel, record start/end timestamps and the total duration calculation method so time is neither double-counted nor omitted.

## 4. Determining RPO from the Recoverable Data Point

RPO must be based on the latest data point the system can actually recover, not the configured backup schedule.

Example:

- Incident occurs at 10:37.
- Latest completed snapshot was at 10:00.
- No newer transaction logs or replication points exist.
- Data after 10:00 cannot be recovered.

Actual RPO in this drill is 37 minutes. If the database has transaction logs enabling recovery up to 10:34, actual RPO drops to 3 minutes, even though the latest snapshot remains 10:00.

Specify the recovery point type:

- Block storage snapshot.
- Database full/incremental backup.
- Transaction log or write-ahead log.
- Replication checkpoint.
- Object version or point-in-time recovery marker.
- Verified copy of application data.

Do not use backup start time as the recovery point if the backup is only usable after completion. Verify whether the backup is consistent, complete, and restorable.

## 5. Distinguishing Target RPO and Measured RPO

Target RPO is a business requirement. Measured (actual) RPO is the real outcome of an incident or drill.

| Term | Meaning |
|---|---|
| Target RPO | Maximum acceptable data loss |
| Actual RPO | Time interval between simulated incident and latest recoverable data point |
| Backup interval | Scheduled spacing between backup runs |
| Backup completion time | Timestamp when the backup finishes |
| Recovery point timestamp | Point in time that the data inside the backup represents |
| Replication lag | Data delay between source and replica |

A 15-minute backup interval does not guarantee actual RPO is always under 15 minutes. Backups can fail, be delayed, lack transaction logs, or fail to restore due to keys/credentials. Measure actual recovery points during drills.

## 6. Defining RTO/RPO by Criticality Tier

Not all workloads need the same recovery level. Classify by business impact and dependencies.

Illustrative example:

| Service tier | Target RTO | Target RPO | Reference strategy |
|---|---:|---:|---|
| Recreatable cache | 4 hours | 24 hours or none required | Rebuild from primary source |
| Internal application | 4 hours | 1 hour | Periodic backups and IaC |
| Transactional API | 1 hour | 5 minutes | Database PITR/replication and warm environment |
| Critical payment system | 15 minutes | 1 minute or lower | Dedicated HA/DR architecture, replication, and rehearsed failover |
| Archive | 24 hours | 24 hours | Long-term backup, restore on demand |

Values are illustrative only to show tiering. Business owners must confirm targets, budget, and acceptable data loss. A low RTO/RPO may require active-active architecture, synchronous replication, or standby capacity, and cannot be achieved solely by increasing snapshot frequency.

## 7. Choosing an Appropriate Recovery Strategy

Common strategies differ in cost and recovery time:

| Strategy | Description | Relative RTO | Relative cost |
|---|---|---|---|
| Backup and restore | Stand up infrastructure and restore data when an incident occurs | Higher | Lower |
| Pilot light | Maintain minimal core components, scale up when needed | Medium | Medium |
| Warm standby | Standby environment constantly running at reduced capacity | Lower | Higher |
| Multi-site/active-active | Multiple sites serving together or ready to take load | Potentially very low | Highest and most complex |

A strategy's name does not guarantee RTO. A warm standby can still take hours if database restore is slow or DNS/identity are unready. Measure the entire workflow.

Terraform is well-suited to describe networks, compute, storage, IAM, load balancers, and dependencies. Maintaining standby capacity, synchronizing data, and shifting traffic require corresponding services or operational procedures.

## 8. Distinguishing Drill Types

Not every drill needs to disrupt production. Choose the level based on risk and validation goals.

| Drill type | Execution method | What is validated |
|---|---|---|
| Tabletop | Team walks through simulated scenario and decisions | Roles, communication, decisions, and runbooks |
| Technical walkthrough | Executes steps in a test environment | Commands, permissions, dependencies, and instructions |
| Backup restore test | Restores backup into an isolated environment | Readability and data integrity |
| Component recovery | Recovers one component such as a database or volume | Duration and correctness of one layer |
| Functional DR test | Builds standby stack and runs smoke/integration tests | Application behavior post-recovery |
| Full failover exercise | Shifts traffic per approved plan | End-to-end RTO/RPO and operability |
| Failback exercise | Moves service back to primary environment | Reverse synchronization and ownership restoration |

Start with tabletops and restore tests before organizing a full failover. Increase scope only when boundaries, abort criteria, and decision authority are established.

## 9. Defining Goals and Pass Criteria Before a Drill

Every drill needs verifiable goals. Avoid vague goals such as "verify DR works".

Concrete goal examples:

- Restore database to a data point no older than 5 minutes before the simulated incident time.
- API passes health checks and completes a test transaction within 60 minutes.
- Restored data has matching record counts and checksums.
- Recovery environment uses the right account, region, and KMS key.
- No production traffic is mistakenly routed.
- Every step has timestamps, operator, and evidence.
- Ability to return to primary environment without losing new data generated during DR.

Pass criteria need quantitative thresholds, measurement sources, and designated verifiers. Checking only that a VM is in a running state is insufficient to conclude the application has recovered.

## 10. Scope and Safety Conditions

Before running a drill, specify:

- Relevant workloads, workspaces, and states.
- Permitted accounts, subscriptions, projects, and regions.
- Network segments and test endpoints.
- Whether real or anonymized data is used.
- Whether real resources will be created/deleted.
- Whether production traffic or DNS is affected.
- Backup vaults and KMS keys to use.
- Approver and person authorized to halt the drill.
- Cost and time limits.
- Cleanup plan and completion time.

Prefer restoring into an isolated account or project, separate subnets, and test hostnames. Never point production DNS or detach production volumes in routine restore drills.

If a full production failover is needed, there must be a change window, stakeholder approval, health criteria, abort conditions, and a plan to restore the initial state.

## 11. Assigning Roles in a Drill

A drill should have clear roles:

| Role | Responsibility |
|---|---|
| Incident/DR commander | Activates, coordinates, and decides phase transitions |
| Application owner | Confirms application functionality and business data |
| Infrastructure owner | Builds network, compute, storage, and Terraform |
| Database owner | Selects recovery point, restores, and verifies transactions |
| Security/IAM owner | Grants temporary access, verifies identity, and audits |
| Network/DNS owner | Routing, firewalls, private endpoints, and traffic cutover |
| Observer/scribe | Records timestamps, evidence, decisions, and issues |
| Business representative | Confirms acceptable service level |

Operators should not self-assess all results without an independent observer. This helps catch skipped steps or undercounted durations.

## 12. Preparing Recoverable Backups

Before starting a drill, verify backups:

- Backup job completed with no warnings.
- Recovery point timestamp is accurate.
- Backup belongs to the right workload and environment.
- Snapshot/database backup has appropriate consistency.
- Encryption key remains usable.
- Backup vault/account remains accessible.
- Retention has not expired.
- Cross-account/region copy is available if required by scenario.
- Restore role does not rely on credentials assumed compromised.
- Backup cannot be altered or deleted by the source workload's identity.

Do not check only the "Completed" status. Actually restore a copy into a test environment and read the data.

## 13. Protecting Backups from the Same Failure as the Source System

If workload and backups share the same account, administrative permissions, and keys, a compromise can affect both.

Consider:

- Separate backup account.
- Cross-region or cross-account copies.
- Immutable retention/vault lock if supported by the platform.
- Backup deletion permissions separated from application deployment permissions.
- MFA or approval for destructive backup operations.
- Independent auditing.
- Separate recovery credentials, avoiding credentials of the compromised workload.
- Verifying key access in a scenario where the source account is lost.

Ransomware or account-compromise drills must verify the ability to retrieve clean backups. Never restore unverified data into the production network, as doing so could reintroduce malware or corrupted data.

## 14. Identifying Dependencies and Recovery Order

An application typically depends on multiple layers:

- DNS and network routing.
- IAM, service identities, and secret managers.
- KMS keys and certificates.
- Databases and persistent storage.
- Message queues or caches.
- Compute, container platforms, and load balancers.
- Monitoring, logging, and alerting.

Recovery order should follow the dependency graph, not merely Terraform file order.

~~~mermaid
flowchart TD
    A["Recovery account / IAM / KMS"] --> B["Network, DNS, and private endpoints"]
    B --> C["Storage and database restore"]
    C --> D["Application compute / cluster"]
    D --> E["Secrets, certificates, and configuration"]
    E --> F["Health checks and integration tests"]
    F --> G["Traffic cutover"]
~~~

Some components can deploy in parallel if independent. Clearly document each step's start preconditions and exit criteria before advancing to the next step.

## 15. Rebuilding Infrastructure with Terraform

Terraform helps recreate infrastructure from version-controlled code. For repeatable drills, prepare:

- Approved repository and commit.
- Terraform CLI version.
- `.terraform.lock.hcl` and provider sources.
- Module versions or immutable Git references.
- Variable values for the recovery region/account.
- Backend and workspace/state strategy.
- Identity with permissions in the recovery environment.
- Network access to provider APIs and module registries.
- Dependencies outside Terraform such as quotas, keys, and DNS.

Do not rely on a mutable `main` branch as sole evidence of tested configuration. Record the commit SHA, lock file checksum, and module versions in the exercise record.

## 16. Terraform Does Not Restore Application Data

Terraform creates or manages resources such as volumes, database instances, buckets, networks, and compute. It does not automatically restore data contents unless a resource/provider integrates with snapshot/backup restore and is configured accordingly.

Division of responsibility:

| Layer | Recovery mechanism |
|---|---|
| Infrastructure | Terraform, images, modules, and providers |
| Block storage | Volume snapshots or backups |
| Database | Native backups, transaction logs, PITR, or replicas |
| Object storage | Versioning, replication, and retention |
| Application state | Application-logic backup/restore |
| Terraform state | Backend versioning/backups and state recovery workflow |
| DNS/traffic | DNS, load balancers, routing, and cutover procedures |

A successful `terraform apply` only proves Terraform completed resource operations via the provider. It does not prove data was restored accurately or users can access the service.

## 17. Choosing a State Strategy for Recovery

State is critical data telling Terraform which resource addresses map to which remote objects.

During drills, determine:

- Use current production state or a separate state for recovery?
- Is the recovery stack an independent copy or a replacement for the primary environment?
- Are any resources managed by two states?
- Who has read/write access to state?
- Is the backend available in the recovery region/account?
- Which state version is the accepted baseline?
- How do we avoid applying to production by mistake?

For a separate DR environment, a separate state or separate workspace with an explicit backend key is usually needed. Never share one state across two independent stacks if that creates two owners for the same remote resource.

If the goal is transferring management of existing resources, use a reviewed import/move/state operation workflow with a prior state backup. Never copy production state to a DR workspace and apply without evaluating mappings and remote identities.

## 18. Restoring Terraform State During Backend Incidents

State backends may have version history, object versioning, or separate snapshots. State recovery procedures must:

1. Identify the state key/workspace and time of corruption.
2. Retrieve the latest known valid state version.
3. Make a secure copy of current state before making changes.
4. Compare `lineage`, `serial`, and resource mappings.
5. Verify actual remote resources.
6. Restore the version or import resources per runbook.
7. Run `plan` in a controlled environment.
8. Review any unusual create/update/delete/replacement actions.
9. Apply only after approval.

Never blindly restore an old state if cloud resources changed after that timestamp. An older state can make Terraform think resources do not exist or have older attributes, causing duplicate creations or mistaken destruction.

Terraform state recovery is a separate problem from application data recovery. Record two separate RPOs if both are critical.

## 19. Phased Recovery

A recovery runbook can be divided into phases:

**Phase A — Declare**

- Confirm incident and scope.
- Activate incident commander.
- Select recovery region/site.
- Record RTO start timestamp.
- Identify required RPO and available recovery point.

**Phase B — Prepare**

- Verify permissions, account, and KMS.
- Prepare networking, DNS, quotas, and secrets.
- Check backup catalog and recovery point.
- Select commit/module/provider versions.

**Phase C — Build**

- Stand up foundational infrastructure with Terraform.
- Verify routes, firewalls, and private endpoints.
- Create storage/database targets.
- Prepare compute/platforms.

**Phase D — Restore**

- Restore database/volume/object data.
- Apply transaction logs or PITR.
- Check consistency and integrity.
- Start applications in dependency order.

**Phase E — Validate and Cutover**

- Run smoke/integration tests.
- Check security and observability.
- Confirm RTO/RPO.
- Shift traffic per approval.
- Monitor error rates and new data.

**Phase F — Stabilize**

- Reconcile data and transactions.
- Document backlogged work.
- Retain old environment for the rollback window.
- Plan failback or resynchronization.

## 20. Post-Restore Data Integrity Checks

Technical checks must go beyond checking that the database process is running.

Checks can include:

- Checksums or hashes of sample files.
- Record and partition counts.
- Database integrity checks.
- Transaction sequence/LSN or recovery timestamp.
- Foreign-key relationships and constraints.
- Reading/writing a test transaction.
- Reconciling monetary totals or business counts.
- Checking object metadata and versions.
- Checking access permissions and encryption.
- Comparing data against independent sources if available.

For large datasets, hashing everything within RTO is not always feasible. Sampling, manifests, per-partition checksums, and application logic checks can be used, but verification scope and residual risk must be explicitly recorded.

Do not mark recovery successful based solely on an open port or health endpoint returning 200 if business data has not been confirmed.

## 21. Verifying Service Readiness and Traffic

After data is restored, check:

- Application processes and dependencies are healthy.
- Authentication/authorization works.
- Secrets and certificates are valid.
- DNS resolves to the recovery endpoint.
- Load balancer health checks pass.
- Network policies and firewalls are accurate.
- Monitoring, logging, and alerting receive telemetry.
- Background workers are not double-processing jobs.
- Queue consumers neither drop nor duplicate messages.
- Clients can connect over real access paths.

When using DNS cutover, a low TTL before the drill does not guarantee every client switches endpoints immediately. Resolvers, browsers, connection pools, and client caches can retain old addresses. Measure actual propagation times and verify which site receives traffic.

## 22. Failover and Failback Are Two Different Problems

**Failover** shifts the service from the primary environment to the recovery environment.

**Failback** shifts the service from the recovery environment back to the primary environment or a newly designated primary.

Failback is usually more complex because new data has been generated at the recovery site since failover. Before switching back, you must:

- Identify the current authoritative data source.
- Synchronize new changes.
- Pause or control writes during the cutover window.
- Verify replication lag is 0 or within an acceptable threshold.
- Check identity, endpoints, and secrets.
- Prepare rollback if failback fails.
- Determine when to switch primary and open writes.

Never simply reattach volumes or flip DNS back to the old site. If both sites accept writes simultaneously, split-brain and conflicting data can result.

## 23. Example Drill: Losing a Region

Suppose an API and database run in region A. Database and volume backups are copied to region B; Terraform has modules creating network, security, compute, and load balancers in both regions.

Illustrative targets:

- RTO: 90 minutes.
- RPO: 10 minutes.
- Recovery environment: region B.
- Data: latest backup plus transaction logs.
- Cutover: DNS or global load balancer per change procedure.

Scenario:

1. Observer announces the simulated time region A loses connectivity.
2. Commander confirms DR activation.
3. Infrastructure owner uses an approved commit to stand up resources in region B.
4. Database owner restores backup and replays logs to the latest recovery point.
5. Application owner deploys the application and runs tests.
6. Network owner verifies health checks and shifts test traffic.
7. Business owner confirms sample transactions and data.
8. Observer records recovery time and recovery point.

Results must be measured, not assumed met because steps finished. If restore takes 55 minutes and building infrastructure takes 35 minutes while running in parallel, total RTO depends on the critical path plus validation/cutover time. Record actual durations on a timeline.

## 24. Example Drill: Accidental Deletion or Corruption

This scenario tests the ability to pick a recovery point prior to data corruption.

Example:

- An operator accidentally drops a table at 14:20.
- Latest backup snapshot was at 14:00.
- Transaction logs allow PITR up to 14:18.
- Goal is to recover clean data without overwriting valid transactions occurring afterward.

Procedure:

1. Isolate the faulty data source if needed.
2. Identify corruption timestamp and impact scope.
3. Pick a recovery point immediately preceding the incident.
4. Restore into an isolated database/volume.
5. Inspect data and extract the portion needing recovery.
6. Determine how to merge valid data post-recovery point.
7. Cutover only after business owner confirmation.

Do not always restore the entire database back to before the error. For logical errors, point-in-time restore to a new instance followed by extracting affected tables/records may be necessary to avoid losing other valid transactions.

## 25. Drill for Lost Credentials or Account Compromise

A compromise scenario tests whether the organization can recover when workload credentials or the source account are no longer trustworthy.

Steps to test in a controlled environment:

- Revoke or disable the compromised identity.
- Use an independent recovery identity to access the backup vault.
- Verify backups have not been modified/deleted.
- Check KMS keys and decrypt permissions.
- Stand up the recovery environment via a protected pipeline.
- Issue new credentials following least privilege.
- Rotate potentially exposed secrets and certificates.
- Inspect audit trails and investigate blast radius.

Do not use credentials from the assumed-compromised account to prove backup account independence. The scenario is only valid if recovery permissions are genuinely separated.

## 26. Rehearsing Terraform and State in DR Scenarios

For Terraform-managed infrastructure, verify:

- Repository and commits remain accessible.
- Provider lock files and module versions are reproducible.
- Backend/state has backups or version history.
- Recovery workspace does not accidentally target production state.
- Variables and secrets are securely re-supplied.
- Provider aliases target the right account/region.
- Quotas and service availability exist in the recovery region.
- Plans contain no unexpected destroys.
- Imported or adopted resources have clear ownership.

One check is standing up a recovery stack from a separate state in a test account, then comparing the plan against expected inventory. Never run `terraform destroy` or destructive applies on production to simulate losing a region.

If a new recovery stack is created, its state must reflect actual resources at the recovery site. Never force production state to manage two independent stacks simultaneously.

## 27. Measuring Time and Recording Evidence

Each step should record:

- Step ID and task name.
- Operator.
- Start/end timestamps.
- System or tool.
- Result and errors.
- Recovery point ID/timestamp.
- Evidence link or log reference.
- Decisions and approver.

Example timeline table:

| Milestone | Timestamp | Duration | Evidence |
|---|---|---:|---|
| Simulated incident | 09:00 | — | Exercise event |
| DR activated | 09:08 | 8 minutes | Incident record |
| Infrastructure ready | 09:32 | 24 minutes after decision | Terraform run |
| Database restore done | 09:51 | 43 minutes after incident | Backup job/DB log |
| Smoke test passed | 10:02 | 53 minutes after incident | Test report |
| Test traffic shifted | 10:10 | 61 minutes after incident | DNS/LB evidence |
| Owner confirmed | 10:15 | 66 minutes after incident | Approval record |

In this example, RTO is measured up to 10:15 if success criteria require owner confirmation. Do not take 09:51 as recovery completion merely because the database finished restoring.

## 28. Template for Recording Drill Results

The following structure can be used for each exercise:

~~~yaml
exercise:
  id: dr-region-a-2026-01
  service: payments-api
  scenario: primary-region-unavailable
  environment: recovery-test
  owner: platform-team

targets:
  rto: 90m
  rpo: 10m
  mtpd: 4h

observed:
  incident_start: "2026-01-15T09:00:00Z"
  service_available: "2026-01-15T10:15:00Z"
  recovery_point: "2026-01-15T08:54:00Z"
  actual_rto: 75m
  actual_rpo: 6m

result:
  service_validation: passed
  data_validation: passed
  traffic_cutover: passed
  target_rto_met: true
  target_rpo_met: true

evidence:
  terraform_run: "run-reference"
  backup_job: "backup-reference"
  test_report: "report-reference"

follow_up:
  - action: "Shorten time to grant recovery permissions"
    owner: "platform-team"
    due: "2026-02-15"
~~~

This is an illustrative template, not a mandatory schema of Terraform or HCP Terraform. In real records, use timestamps with consistent timezones, traceable IDs, and omit credentials or secrets from evidence.

## 29. Calculating RTO/RPO from Measurements

Agree on the calculation method before the drill:

- `incident_start`: timestamp when the scenario incident starts.
- `service_available`: timestamp when all service criteria are met.
- `recovery_point`: latest timestamp of restored and verified data.

Then:

- Actual RTO = `service_available` - `incident_start`.
- Actual RPO = `incident_start` - `recovery_point`.

If a service has multiple functions, define what minimum level counts as "available": read-only, read/write, partial traffic, or full business functionality. If recovery only achieves read-only, do not report full-service RTO as met unless requirements permit read-only mode.

If the recovery point falls after the incident timestamp due to clock skew or replication timestamp semantics, investigate instead of recording a negative RPO. Synchronizing time and timezones is a prerequisite for measurement.

## 30. Commonly Overlooked Limitations

A DR plan can fail even when both backups and Terraform code remain intact:

- Recovery region lacks quota or instance types are unavailable.
- KMS key not copied or decrypt permissions missing.
- Secret manager located in the affected region/account.
- DNS zone or registrar inaccessible.
- Certificates unavailable in the recovery environment.
- Identity provider or federation dependency down.
- Private registry/module sources unreachable.
- Provider API rate limits hit.
- Network routes to external dependencies not built.
- Backup retention expired or snapshot incomplete.
- Restore throughput lower than expected.
- Data has consistency issues.
- Designated approver unavailable.
- Runbook contains outdated commands or endpoints.

Drills must document these dependencies. A system is recoverable only when its minimal operational dependencies are also recoverable.

## 31. Stop and Rollback Conditions During Drills

Before running, define stop conditions:

- Production traffic detected impacted out of scope.
- Backup or recovery point cannot be verified.
- Risk of overwriting source data.
- Credentials or permissions exceed approved scope.
- Costs or duration exceed limits.
- Restored data is inconsistent.
- Rollback cannot be guaranteed.
- Commander calls a halt.

Identify who has authority to halt immediately without waiting for a meeting. If a drill is impacting production, prioritize protecting real data and availability.

After halting, record which resources were created, what data was restored, where traffic points, and which cleanup steps are safe. Never delete the recovery environment before saving evidence and confirming no needed data remains.

## 32. Drill Cadence and Triggers

Cadence depends on criticality and rate of architectural change. A reference schedule:

| Activity | Reference cadence |
|---|---|
| Check backup jobs and alerts | Daily or continuous |
| Single-component restore test | Monthly |
| Scenario tabletop | Quarterly |
| Functional DR test | Every 6 months |
| Full failover/failback | Annually or per business requirement |
| Post-major-change check | After changing backend, KMS, network, database, or identity |

Outside the schedule, re-rehearse when:

- Changing region or cloud account.
- Migrating database engine or storage class.
- Changing backup policies or encryption keys.
- Changing networking, DNS, identity, or secret managers.
- Major Terraform module/provider updates.
- Real incidents or backup failures occur.
- Business RTO/RPO changes.

Do not wait for the scheduled cadence if a critical dependency just changed.

## 33. Tracking Remediation Progress After Drills

Each finding needs:

- Issue description and evidence.
- Impact on RTO/RPO.
- Root cause or hypothesis to verify.
- Remediation action.
- Owner.
- Deadline.
- Priority level.
- Retest method and closure criteria.

For example: "Database restore took 52 minutes, exceeding the 35-minute budget" must lead to concrete actions such as checking throughput, backup format, parallel restore, pre-provisioned capacity, or replica strategy. After changes, re-rehearse to prove improvement.

Never close a finding merely because the runbook was updated. Evidence showing the step actually works is required.

## 34. Common Anti-Patterns

| Anti-pattern | Risk | Improvement |
|---|---|---|
| Checking only backup job success | Does not prove restorability | Actual restore tests |
| Measuring RTO up to VM running | Skips data, app, and traffic validation | Measure up to agreed service criteria |
| Treating backup interval as RPO | Backups may be delayed or unrestorable | Calculate from verified recovery point |
| Not recording timestamps | Cannot compute duration and data points | Record a unified timeline |
| Using production credentials in compromise scenarios | Does not test independence | Separate recovery identity |
| Sharing one state for primary and DR stacks | Two environments may manage one resource | Clear state/workspace and ownership |
| Running Terraform apply before verifying account | May deploy into wrong environment | Preflight identity/account/region |
| Running only tabletop drills | Unknown how long real restore takes | Combine with technical restore tests |
| Never testing failback | Unknown how to sync data back to primary | Dedicated failback drills |
| Deleting test environment too early | Loses evidence or investigative data | Clean up after sign-off |
| Reporting only pass/fail | Hides bottlenecks | Record per-step durations and follow-ups |

## 35. Before, During, and After Drill Checklists

**Before the drill**

- Have business owners confirmed RTO, RPO, and MTPD?
- Are scenario, scope, and pass criteria clear?
- Have backups/recovery points been verified?
- Are KMS, secrets, identity, DNS, and quotas available?
- Are Terraform commit, provider lock, and module versions pinned?
- Has the state/backend recovery strategy been defined?
- Have commander, observer, and stop-authority been assigned?
- Are change window, cost limit, and cleanup plan in place?

**During the drill**

- Were `incident_start` and all timestamps recorded?
- Are account, region, workspace, and provider aliases right?
- Is the recovery environment isolated from production as planned?
- Are backups restored from verified sources?
- Were data integrity and application health verified?
- Was DNS/traffic shifted only after approval?
- Were actual RTO/RPO and evidence recorded?
- Did the team halt if safety conditions were triggered?

**After the drill**

- Did actual RTO meet target?
- Did actual RPO meet target?
- Did RTO include validation/cutover?
- Did the owner confirm data and functionality?
- Were failback and cleanup controlled?
- Do findings have owners, deadlines, and retest criteria?
- Were runbooks, IaC, and backup policies updated?
- Is there a retest schedule for unmet targets?

## 36. Takeaways

Recovery drills must prove two things with numbers: how fast the service returns and how much data can be lost at most. RTO measures from the agreed incident milestone until the service meets operational criteria; RPO measures the gap from incident time to the latest restored and verified recovery point. Never use backup schedule intervals or VM boot times in place of these two measurements.

A thorough drill covers backup integrity, independent access permissions, building infrastructure with Terraform, restoring data, validating the application, traffic cutover, and failback capability. Record timestamps, recovery points, operators, evidence, and any encountered limitations. Terraform recreates resources but does not automatically recover business data; state recovery also differs from application data recovery.

Start with restore tests and tabletops, then progress to functional DR and full failover according to risk level. Every finding must have an owner, deadline, and retest. Declare success only when actual RTO/RPO, data integrity, and business criteria are all confirmed.
