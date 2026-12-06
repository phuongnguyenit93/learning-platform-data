# Distinguishing Configuration Rollback, Roll-Forward, and Data Restore

When an Infrastructure as Code (IaC) deployment causes an error, operations teams often must choose between reverting to a previous configuration, fixing forward on the current state, or restoring data from backups. These three approaches may coexist within a single incident, yet they solve different problems. Picking the wrong approach can prolong outages, overwrite new data, create drift between code and infrastructure, or leave Terraform state out of sync with real resources.

**Configuration rollback** returns code or infrastructure configuration to an earlier version. **Roll-forward** keeps the current state and deploys a subsequent fix. **Data restore** recovers data from a snapshot, backup, or point-in-time recovery (PITR) to a chosen timestamp. Restoring Terraform state is yet another operation: it recovers management metadata and does not automatically restore resources or application data.

Recovery decisions should start by identifying what broke and what state must be preserved. Source code, infrastructure configuration, Terraform state, and application data have different lifecycles. An application may need a binary rollback while retaining a migrated database; a database may require PITR while keeping new infrastructure; or an IAM issue may simply require rolling forward a policy without restoring data.

## Distinguish the Four Recovery Targets

In an IaC incident, separate four layers:

| Target | Contents | Common recovery approaches |
| --- | --- | --- |
| Code and declarative configuration | Git commits, Terraform modules, provider constraints, variables, and policies | Revert commit, select previous release, or create a forward-fix commit |
| Actual infrastructure | VMs, networks, database instances, IAM, storage, load balancers, and cloud config | Apply previous config, roll-forward, shift traffic, or controlled resource updates |
| Terraform state | Bindings between resource addresses and remote objects, provider metadata, and management state | Use backend versioning/backups and verified state recovery procedures |
| Application data | Database rows, objects, files, queues, events, and transactions | PITR, snapshot restore, backup restore, replication, or logical recovery |

An action in one layer does not automatically fix the other layers. Reverting Git does not return infrastructure to the old state without running plan/apply. Restoring state does not revert a VM or database to its prior configuration. Restoring a database does not roll back Terraform resources. Explicitly document which layer is failing and which layer serves as the authoritative source of truth.

## Three Recovery Strategies

### Configuration Rollback

Configuration rollback returns code or desired state to a known-good version. With IaC, the team can revert the offending commit or check out an earlier release, then generate a new plan and review the actions Terraform proposes.

Rollback is suitable when:

- The failure stems from a recent configuration change.
- The prior configuration remains compatible with current data state.
- Previous operations can be safely reversed.
- Infrastructure has not undergone incompatible changes or data loss.
- The rollback plan does not propose unexpected destroy/replace actions.

Rollback may be unsuitable when data migrations altered schemas, resources were replaced, APIs or providers do not support downgrades, or other systems already rely on the new state. Reverting a commit only changes source code; it does not guarantee a reverse apply is safe.

### Roll-Forward

Roll-forward keeps the current state and deploys a new change to fix the defect. For instance, if new configuration created a database parameter group and the application already started using a new feature, the team can fix a parameter or release a compatible commit instead of rolling back the entire stack.

Roll-forward is suitable when:

- Other components already depend on the current state.
- Prior changes are hard to reverse or rolling back introduces greater risk.
- Database schemas or data have moved forward.
- The defect can be fixed with a small, testable, narrowly scoped change.
- Infrastructure remains healthy enough to deploy the fix.

Roll-forward does not mean blindly pushing changes despite risk. If a bug is causing data loss or privilege escalation, perform containment first: stop jobs, isolate resources, block traffic, or revoke dangerous permissions. Only then deploy the evaluated fix.

### Data Restore

Data restore returns data to a backup or chosen point in time. Common methods include snapshot restore, full/incremental backups, transaction log replay, PITR, object version restore, and queue replay.

Restore is appropriate when data was deleted, overwritten, corrupted, or transformed in ways that cannot be repaired with a reverse migration. Before restoring, determine the affected data scope, the last known-good timestamp, RPO, cross-system dependencies, and how to handle valid data created after the backup timestamp.

Restoring can lose valid transactions recorded after the recovery point. For production databases, it is often safer to restore into a new instance, verify data, and cut the application over to the new endpoint rather than overwriting the live database in place.

## Quick Comparison to Choose a Recovery Direction

| Situation | Priority direction to evaluate | Rationale and conditions |
| --- | --- | --- |
| Wrong config value, no data changes yet | Config rollback or small roll-forward | Pick the option with a safer plan and shorter recovery time |
| New app code fails while schema remains backward-compatible | Roll back application release | Keep infrastructure and data if both remain valid |
| Migration expanded schema, old app still compatible | Roll back application, keep new schema | No need to reverse migration if new schema stays compatible |
| Migration deleted/transformed data irreversibly | Roll-forward or selective data restore | Rolling back code will not recover lost data |
| Database deleted or corrupted | Data restore/PITR | Must restore data contents and verify consistency |
| Narrowed IAM policy stripped service permissions | Roll-forward policy fix or controlled policy rollback | Verify needed permissions and avoid over-privileging |
| Terraform state corrupted while resources remain intact | State recovery or import/reconciliation | Do not restore the database or destroy resources to fix metadata |
| Resource replaced unexpectedly | Evaluate config, data, and traffic switching | May require data restore or roll-forward onto the new resource |
| Secret exposed | Rotate/revoke credentials and fix config source | Restoring an old secret may reuse compromised credentials |

This is an initial evaluation guide, not an automated rule. Every decision must rest on evidence of actual state, user impact, and reversibility.

## Evaluate Before Deciding

### Determine Impact and Scope

Before selecting rollback, roll-forward, or restore, answer:

- Which services are impacted and what errors are users experiencing?
- After which commit, plan, apply, or migration did the incident start?
- Which resources actually changed versus only appearing in a plan?
- Are any operations still running or pipelines still retrying?
- Was data lost, overwritten, or transformed?
- Were any stateful resources replaced or destroyed?
- Are dependent systems still writing data during recovery?
- Can impact be isolated without recovering the entire stack?

Record timestamps in UTC and correlate commit SHAs, deployment IDs, plan hashes, pipeline runs, cloud audit events, resource IDs, and database operation IDs if available. Avoid assuming causality merely because two events happened close together.

### Determine RTO and RPO

**Recovery Time Objective (RTO)** is the target duration for restoring the service to an acceptable level. **Recovery Point Objective (RPO)** is the maximum acceptable data loss, usually expressed as a time window of data.

For example:

- 30-minute RTO: the service must return to operation within this window.
- 5-minute RPO: the organization accepts losing at most roughly 5 minutes of data, provided backup policies and systems actually support it.

Config rollback may be fast yet fail RPO if data is corrupted. PITR may meet RPO yet take longer than RTO if the database is huge or requires validation. Choose a strategy meeting both service and data recovery targets, or explicitly record when targets cannot be met.

### Assess Reversibility

Evaluate each change with these questions:

- Can attributes be returned to prior values via the API/provider?
- Was the resource replaced or assigned a new ID?
- Was data written under a new schema or format?
- Are old credentials still valid and safe to use?
- Do DNS, endpoints, certificates, or clients cache old values?
- Did out-of-band changes occur after deployment?
- Would rolling back drop security patches or reopen vulnerabilities?

A config change can look reversible while carrying irreversible side effects. For example, shortening log retention may already have purged old logs; rotating an encryption key may render old backups unreadable if the key is gone; downgrading a database engine may not support newer data formats.

## Safe IaC Configuration Rollback

### Reverting Code Does Not Equal Infrastructure Rollback

In Git, `git revert` creates a new commit inverting an earlier commit's changes. It does not erase history and does not automatically execute changes on the cloud.

```bash
git revert <commit-sha>
git push origin <recovery-branch>
```

After creating a rollback commit, run checks, generate a new Terraform plan, and review it. The new plan may propose update, replace, or destroy depending on the provider, resource, and actual state. Never apply merely because the commit was reverted.

Do not use `git reset --hard` to erase shared history or wipe out incident trails. In collaborative environments, `revert` preserves an audit trail and is easier to review.

### Review the Rollback Plan

Before applying, check:

- Are account/project, region, backend, state key, and workspace right?
- Does the plan destroy or replace stateful resources?
- Were any resources created after the faulty commit that the application already uses?
- Do IAM, network, DNS, or encryption changes affect recovery?
- Do changes outside the incident scope appear in the plan?
- Do provider/module versions and input variables match the old configuration?
- Was the plan generated from the latest state and is it still valid?

If the plan contains unexpected actions, stop and analyze before applying. Editing HCL to reflect current state may be required instead of forcing the entire environment back to an old snapshot.

### Do Not Mechanically Re-apply Old Saved Plans

A saved plan is generated from a specific state and infrastructure snapshot. After changes or an incident, that plan can become stale. Generate a fresh plan from the chosen configuration and current state, then review and re-approve it. Never bypass stale errors just to finish a rollback quickly.

### Narrow-Scope Rollback

If only one module or resource caused the failure, consider rolling back just that portion instead of reverting the whole release. However, inspect the dependency graph and outputs consumed by other modules. A network module can affect multiple workloads; a shared IAM change can affect the entire service.

Narrow scope shrinks blast radius, yet is safe only when ownership and dependency boundaries are clear. Never split a plan by skipping related resources simply to shorten the diff.

## Controlled Roll-Forward

### When Is Fixing Forward Safer Than Rolling Back?

Roll-forward is often the better option when the system has moved into a new state and reverting would create riskier transitions. For example:

- A database added new columns and new data is already being written.
- A new resource already receives traffic or is referenced by other workloads.
- A provider updated its API or schema, making old configuration incompatible.
- A security fix was applied and must not reopen a vulnerability.
- Changes have propagated across multiple environments or dependent systems.

### Designing a Small, Verifiable Fix

A good roll-forward should:

1. Identify the root cause or error trigger.
2. Restrict changes to the parts needing repair.
3. Preserve operating data and resources wherever possible.
4. Test in an equivalent or canary environment.
5. Run plan/policy/tests and review impact.
6. Roll out in phases while monitoring health metrics.
7. Define stop criteria if errors or impact rise.
8. Record the new desired state and update runbooks.

Do not use roll-forward to mask ignorance of current state. If you do not yet know which resources changed or whether data was corrupted, investigate before writing further.

### Example: Fixing an IAM Policy

Suppose a commit tightened an IAM policy, preventing a workload from reading a required object prefix. There are two options:

- Roll back the policy to the prior version, if that version still satisfies security requirements and does not over-privilege.
- Roll forward by adding the exact missing action/resource while keeping other security restrictions intact.

Pick the approach based on access denied logs, policy evaluation, and actual permissions needed. Do not restore a `*` wildcard just to bring the service up if narrower permissions work.

## Point-in-Time Data Restore

### Choose the Right Backup Type

| Method | Characteristics | Appropriate situations |
| --- | --- | --- |
| Full backup | Complete copy at one point in time | Full recovery when backup window and capacity allow |
| Incremental/differential backup | Stores changes since a previous backup per product mechanics | Saves storage and time; requires a consistent backup chain for restore |
| Snapshot | Point-in-time volume/database/storage image per service mechanics | Fast resource recovery or creating clones for verification |
| Point-in-time recovery | Restores to a timestamp using backups and transaction logs | Recovering to right before a corrupting action if supported by the service |
| Object versioning | Retains multiple object versions | Recovering overwritten/deleted objects |
| Replication/failover | Switching to a replica in another region/system | Restoring availability; verify whether errors were replicated |
| Logical export/import | Selective recovery of schemas, tables, or records | Narrow-scoped fixes requiring granular data control |

Replication is not an independent backup. If an accidental delete or bad encryption replicates immediately, the replica carries the fault too. Maintain backups with independent retention and restore capability.

### Select the Recovery Point

Pick the last time data was healthy, not merely the most recent backup. Consider:

- When the incident started and when it was detected.
- When data was miswritten or deleted.
- How far transaction logs extend.
- Valid transactions occurring after the recovery point.
- Downstream systems that already received or emitted related data.
- Encryption keys and access permissions needed to read backups.

If an error began at 10:00 yet was discovered at 14:00, a 12:00 backup already holds corrupted data. Find a point prior to corruption and assess the window of lost data.

### Restore to a Separate Environment Before Cutover

For critical data, the safer path is typically restoring to a separate instance or namespace:

1. Create a recovery target isolated from current production.
2. Restore the backup/PITR to the selected recovery point.
3. Verify schemas, row counts, constraints, and integrity.
4. Run business queries and inspect sample data.
5. Determine whether valid data created after the recovery point needs replaying.
6. Freeze or shift writes per the cutover plan.
7. Switch the application to the recovery target after approval.
8. Monitor errors, latency, and new data after cutover.

In-place restore on production may fit certain managed services with dedicated PITR workflows, provided you know whether the action creates a new instance, overwrites in place, or changes endpoints. Never assume a Restore button changes only data without affecting infrastructure.

### Consistency Across Multiple Systems

An application may rely on a database, object storage, queues, and search indexes. Restoring the database alone can leave state inconsistent if corresponding objects or events remain at a newer timestamp.

Determine:

- Which data serves as the source of truth.
- Whether search indexes or caches can be rebuilt from the database.
- Whether queues can be safely purged or replayed.
- Whether object storage has versioning or timestamps to pick a matching recovery point.
- Whether transaction IDs or event IDs allow detecting already-processed data.
- Whether consumers/producers must pause during restore.

Do not restore each system to arbitrary timestamps if they share transactions or events. Define a coordinated recovery plan or post-restore reconciliation process.

## Database Migrations: Why Rolling Back Code Can Be Dangerous

### Expand-and-Contract

A safe migration is typically split into multiple stages:

1. **Expand:** add new columns/tables/indexes while the old application still runs.
2. **Compatible deploy:** the new application reads/writes compatibly with both old and new schemas.
3. **Migrate data:** backfill or transfer data in batches with checkpoints and checks.
4. **Switch:** shift all traffic and operations onto the new schema.
5. **Contract:** drop old columns/tables only after no application instances still use them.

With this approach, rolling back the application version stays safe during the expand phase because the new schema remains compatible with the old application. After the contract step, rolling back to the old application may no longer work.

### Destructive or Irreversible Migrations

Operations such as dropping columns, lossy data type conversions, irreversible normalizations, or deleting records may lack reliable down-migrations.

In those cases:

- Prefer roll-forward if data or code can be repaired without further data loss.
- If data was lost/corrupted, evaluate PITR or selective restore.
- Never run a down-migration simply because the new application failed.
- Take backups and verify restores before high-risk migrations.
- Explicitly note points of no return in change plans and approvals.

### Example

A new application version splits `full_name` into `given_name` and `family_name`. If the migration only added the two new columns, backfilled them, and kept `full_name`, the application can roll back while keeping the new schema. If the migration already dropped `full_name` and the old application requires it, rolling back code will fail. The team must roll forward an adapter or restore the appropriate schema/data.

## Terraform State: Recovering Management Metadata Separately

### State Backups Are Not Infrastructure Backups

Terraform state stores mappings and metadata required to manage resources. Backends with versioning or backups help recover state if the file is corrupted or overwritten erroneously. However, restoring state does not revert cloud resources to old values and does not restore database data.

Conversely, restoring a database snapshot does not fix Terraform state if state lost the binding or points to an old resource ID. Coordinate the right recovery layer.

### When Is State Recovery Needed?

- The state file was overwritten or corrupted.
- A state command unexpectedly dropped bindings.
- A backend migration failed and the new state is incomplete.
- Another apply or tool wrote incorrect metadata.
- State lineage/serial or version changed unexpectedly.

Before restoring, stop all state writers, confirm backend/key/workspace, save the current state copy for investigation, and identify the backup version to use. Check serial, lineage, and backup timestamp per backend/Terraform guidance.

### Controlled State Recovery Workflow

1. Stop pipelines and automation capable of writing state.
2. Confirm no apply is running and no active valid lock is held.
3. Back up current state and backend metadata.
4. Identify the latest state version prior to the incident.
5. Cross-check resource bindings in the backup against inventory and cloud APIs.
6. Restore per supported backend procedures while preserving locks and concurrency controls.
7. Run plan/refresh-only or appropriate checks to detect differences.
8. Review all create/update/replace/destroy actions before applying.
9. Re-enable pipelines only after confirming the new state is authoritative.

Never hand-edit state JSON or run `terraform state push` without understanding lineage, serial, and binding contents. Those actions can overwrite newer state or break resource mappings. Always keep backups first and follow backend runbooks.

### Do Not Restore Old State and Blindly Apply

Suppose a state backup omits a VM created after the backup timestamp, yet that VM still exists and serves traffic. Restoring the old state and running apply may cause Terraform to create another VM or propose incorrect changes. Import/reconcile the existing resource into state or pick an appropriate recovery path before applying.

State is an ownership ledger, not a direct substitute for current cloud state. After restoring, reconcile state against actual resources.

## Combining Rollback, Roll-Forward, and Data Restore

A complex incident may require multiple strategies in sequence. For example:

1. Roll back the application release to reduce user errors.
2. Keep the new database schema since the old application remains compatible.
3. Roll forward an IAM policy fixing a missing permission.
4. PITR a corrupted table into a separate instance.
5. Reconcile Terraform state if the database resource was recreated.

Dependency ordering is essential. Do not restore a database while the application continues writing uncontrollably. Do not roll back network infrastructure if a new database depends on that endpoint. Do not restore old state while pipelines keep applying.

### Compatibility Matrix

Before cutover, check application and schema versions:

| Application | Old schema | Expanded schema | Contracted schema |
| --- | --- | --- | --- |
| Old version | Usually compatible | Compatible only if expand migration was properly designed | May be incompatible |
| New version | May be incompatible if new fields are required | Typical transition stage | Compatible if release and migration align |

Real matrices should also include API versions, message formats, caches, workers, and consumers. Roll back the application only when dependencies remain compatible.

## Blue-Green, Canary, and Reducing Rollback Risk

### Blue-Green Deployment

Blue-green maintains two equivalent application environments. The new release deploys to green, gets tested, and traffic shifts from blue to green. If the new release fails, traffic can shift back to blue faster than redeploying all infrastructure.

Blue-green does not automatically solve data compatibility. If green wrote schemas or data that blue cannot understand, shifting traffic back to blue can cause errors. Use backward-compatible migrations, controlled dual-read/write, or appropriate data strategies.

### Canary Release

Canary routes a small slice of traffic to the new version while monitoring error rates, latency, saturation, and business metrics. If thresholds are breached, halt rollout or shift traffic back to the stable version.

Canary helps catch bugs before all traffic is impacted. However, if a canary alters shared infrastructure or a shared database schema, blast radius can exceed the canary traffic slice. Distinguish application scope from shared infrastructure scope.

### Feature Flags

Feature flags can disable new functionality without rolling back the entire application or infrastructure. Flags require owners, default states, expiration dates, and auditing. Never leave emergency flags in place indefinitely or substitute them for IaC controls over foundational configuration.

## Recovery Decision Runbook

### Step 1: Containment

- Stop pipelines or automation introducing further changes.
- Limit traffic, toggle off features, or isolate resources if needed.
- Protect data and stop ongoing deletes/overwrites.
- Never delete logs, plan artifacts, state backups, or audit evidence.

### Step 2: Determine Actual State

- Identify offending commits, plans, deployment IDs, and affected resources.
- Check Terraform state and backend locks.
- Cross-check cloud inventory, API state, and audit logs.
- Identify database schemas, data timestamps, and backup/PITR windows.
- Identify active dependent systems, writers, and consumers.

### Step 3: Choose Strategy

- Choose rollback if old configuration is compatible and the reverse plan is safe.
- Choose roll-forward if the new state is already in use or rollback is riskier.
- Choose data restore if data content is lost/corrupted and cannot be repaired safely via logic.
- Choose separate state recovery if only management metadata is corrupted.
- Combine multiple strategies when clear dependencies exist.

### Step 4: Approve and Execute

- Document the plan, scope, approver, and success criteria.
- Verify backups, recovery points, plan hashes, and targets.
- Execute in steps with checkpoints.
- Monitor health, errors, latency, data integrity, and side effects.
- Halt if actual state diverges from expectations.

### Step 5: Verify and Close Incident

- Test the application and critical business transactions.
- Check data, schemas, counts, constraints, and consistency.
- Check resources, Terraform state, drift, and post-recovery plans.
- Confirm IAM, networking, encryption, backups, and monitoring.
- Record recovery duration, actual RTO/RPO, and any data loss.
- Save root cause, rollback/roll-forward/restore decisions, and lessons learned.

## Scenario Example: Database Change Breaks Application

Suppose an IaC commit changes database configuration and an application release runs a migration concurrently. Post-deployment, the application throws errors querying a renamed column.

### Collect Evidence

- IaC commit and application release ID.
- Terraform plan/apply logs and resource changes.
- Database migration ID, schema version, and execution time.
- Error logs, traces, and failing queries.
- Backup/PITR availability and last known-good data timestamp.
- Current traffic status and active transactions.

### Evaluate Options

- If the migration only added a new column and kept the old column, rolling back the application release can recover quickly.
- If the migration already dropped the old column while data remains intact, rolling forward an adapter or compatible migration may be safer.
- If the migration overwrote unrecoverable data, evaluate restore/PITR or selective recovery.
- If only Terraform state is broken, handle state separately without restoring the database.

### Post-Recovery Verification

Check critical queries, new transactions, sample data, replication lag, backups, connection pools, metrics, and alerts. Run a fresh Terraform plan to confirm the database instance matches desired state. Do not apply an old plan simply because the application rolled back.

## Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Assuming Git revert rolls back the cloud | Infrastructure remains in the new state | Generate a new plan, review, and apply under control |
| Rolling back code after a destructive migration | Old application is incompatible with schema | Use roll-forward or restore appropriate data/schema |
| Restoring a database without stopping writers | New data keeps writing into the recovering target | Plan a freeze/cutover and reconciliation |
| Using replication as backup | Erroneous deletes/writes replicate immediately | Maintain independent backups and PITR |
| Restoring Terraform state to restore a VM | State does not alter actual resources | Recover resources via cloud mechanisms, state via state mechanisms |
| Restoring old state and applying immediately | Can duplicate or replace active resources | Cross-check state with inventory and reconcile first |
| Applying an old saved plan | Plan may be stale or target changed | Generate a fresh plan and re-review |
| Picking the newest recovery point unchecked | Backup already contains corrupted data | Pinpoint corruption time and inspect data |
| Rolling back IAM/security fixes | Reopens vulnerabilities or over-privileges | Prefer rolling forward least-privilege fixes |
| Failing to test restores | Discovering unusable backups during an incident | Run regular restore drills and measure RTO/RPO |

## Recovery Metrics to Track

| Metric | Meaning | Usage |
| --- | --- | --- |
| Actual RTO | Time from outage onset until service recovery | Compare against target and find bottlenecks |
| Actual RPO | Window of lost or reconstructed data | Compare against data policy |
| Restore success rate | Percentage of restores completing and passing verification | Assess backup usability |
| Restore duration | Restore time by data size and type | Capacity and RTO planning |
| Rollback/roll-forward frequency | Rate of each recovery type | Evaluate release quality and migration design |
| State recovery incidents | Count of state recoveries or reconciliations | Evaluate backend management and writer permissions |
| Data integrity findings | Count of post-recovery consistency defects | Evaluate data verification workflows |
| Recovery drill coverage | Percentage of systems rehearsed | Spot services lacking tested runbooks |

Never judge success solely by a green pipeline or HTTP 200 responses. Verify data and business transactions, actual resources, state, permissions, and RTO/RPO targets.

## Checklist for Choosing a Recovery Strategy

- Is the incident in code, infrastructure config, Terraform state, data, or multiple layers?
- Have the offending commit, deployment, plan, resources, and timestamp been identified?
- Are any operations running or writers needing to be stopped?
- Is configuration rollback compatible with current schemas and data?
- Can roll-forward fix the bug with small, verifiable scope?
- Was data lost/corrupted; which recovery point is still clean?
- What are target RTO and RPO; does the strategy meet them?
- Can backups be restored and are encryption keys accessible?
- Is restoring to a separate environment needed prior to cutover?
- Does Terraform state match actual resources after recovery?
- Does the new plan contain unexpected destroy/replace actions?
- Are dependent systems, queues, objects, and consumers consistent?
- Does the plan have an owner, approval, checkpoints, and a fallback plan?
- Are post-recovery service and data verification criteria defined?

## Post-Recovery Checklist

- Has the service passed health checks and critical business transactions?
- Has data been verified for schema, constraints, counts, and consistency?
- Have actual RTO/RPO and any data loss windows been documented?
- Has a fresh backup been taken after recovery?
- Are Terraform state, backend locks, and resource mappings accurate?
- Does a fresh plan reflect desired state with no unintended changes?
- Are IAM, networking, encryption, secrets, and monitoring secure?
- Have pipelines and automation been re-enabled in order?
- Have root cause, decisions, and evidence been saved?
- Do runbooks, tests, backup policies, and migration strategies need updates?

Configuration rollback, roll-forward, and data restore are three options serving different objectives. The right decision depends on actual infrastructure state, application and schema compatibility, data integrity, and RTO/RPO. By separating code, resources, Terraform state, and data, verifying before every write, and validating post-recovery outcomes, teams can restore services without accidentally overwriting valid state or losing more data.
