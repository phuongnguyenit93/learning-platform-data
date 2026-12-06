# Limitations of Reverting Commits When Data or Side Effects Have Changed

In the GitOps model, Git stores the desired state of the system, and a controller on the target platform continuously reconciles actual state against the declared state. When a commit modifies a manifest, configuration, or application version, the controller applies that change. If an error is detected, the team often creates a revert commit to return the declaration to its previous state.

This restores configuration history in Git and can prompt the controller to return some runtime resources to the older configuration. However, **a revert commit is not an undo operation for everything that happened in the system**. Databases may have already run migrations, messages may have been consumed, emails sent, payments captured, or external resources deleted. Those effects do not vanish automatically when manifests return to an older version.

To recover safely, distinguish declarative state, runtime state, persistent data, and external side effects. Deciding between revert and forward-fix must be based on actual state and component compatibility, then verified with technical and business checks.

## 1. How Does Git Revert Change Desired History?

`git revert` creates a new commit that reverses the changes of an earlier commit. History stays intact: the original commit remains, and the revert commit records the inverse change. This suits shared branches because it does not rewrite shared history.

Example:

~~~bash
git log --oneline
git switch -c recovery/revert-release
git revert <commit-sha>
git push -u origin recovery/revert-release
~~~

In GitOps, once the revert commit is merged into the tracked branch, the controller sees that desired state changed and starts reconciling. Depending on configuration, the controller may update Deployments, ConfigMaps, policies, or other resources to reflect the new content in Git.

Three actions must be distinguished:

- **Git revert:** creating a new commit to reverse changes in the repository.
- **Runtime rollback:** returning running workloads or resources to a prior revision via platform mechanisms.
- **Data recovery or compensation:** restoring data or executing compensating business actions for effects that already occurred.

These three actions can be coordinated, but they do not replace one another. A revert commit only changes desired state. It does not automatically roll back every migration, recall every published message, or restore deleted data.

## 2. GitOps Controllers Only Reconcile What Is Declared

A GitOps controller typically reads the repository, renders manifests or charts, and compares against resource state on the target platform. When differences exist, the controller applies changes per configured policy.

General flow:

~~~mermaid
flowchart TD
    A["Commit merged into Git"] --> B["GitOps controller detects revision"]
    B --> C["Render desired state"]
    C --> D["Compare with observed state"]
    D --> E["Apply changes to platform"]
    E --> F["Runtime and controllers converge"]
    F --> G["Health and application verification"]
    G --> H{"Meets requirements?"}
    H -- "No" --> I["Investigate: revert or forward-fix"]
    H -- "Yes" --> J["Monitor release"]
    I --> K["Commit recovery change"]
    K --> B
~~~

A controller can manage Deployments, Services, Ingresses, ConfigMaps, policies, Jobs, or cloud resources depending on the tool and provider. It does not automatically understand the business semantics of database data or actions already executed on external systems.

For example, Git declares a new image and a migration Job. The controller creates the Job, but if the Job updates millions of records before failing, reverting the manifest only changes the declarative state of the Job and application. It does not restore the updated records.

Similarly, if GitOps manages a resource that provisions a cloud load balancer, the controller can create or delete the resource per the manifest. Recreating the resource after a revert does not guarantee the IP address, connection state, data, or external configuration returns identically to what existed before.

## 3. Four Layers of State to Consider During Recovery

Before reverting, classify changes across four layers:

| Layer | Examples | What can a revert commit do? |
|---|---|---|
| Desired state | Manifests, Helm values, image references, policies | Restores declarations in Git to the previous state |
| Runtime state | Replicas, Pods, Services, routes, loaded config | Instructs the controller to converge toward the old configuration |
| Persistent data | Database rows, schemas, objects, volumes, queue offsets | Does not automatically reverse written data |
| External side effects | Payments, emails, webhooks, messages, API calls | Cannot recall actions already accepted by external systems |

The layers are related yet have distinct lifecycles. For example, reverting a Deployment image starts the old binary, which may be unable to read the new schema. Reverting a Job manifest may delete or stop the Job, but it does not roll back already committed batches.

A recovery plan must state how each layer will be handled. Having only a plan to return Git to a prior commit is insufficient to conclude the system has recovered.

## 4. Why Don't Database Migrations Reverse Automatically with Git?

Migrations typically produce durable changes, such as:

- Adding columns or tables.
- Backfilling data.
- Changing data types or normalizing values.
- Adding constraints.
- Dropping columns or tables.
- Migrating data to a new structure.
- Writing new state or ledger entries.

Git may store migration files, yet a database that already ran migrations maintains its own history. Reverting a migration commit in the repository does not make the database automatically run a down-migration. Migration frameworks typically record applied versions in a schema history table or ledger.

Never assume deleting a migration file from Git changes migration history in the database. If a migration has already run in staging or production, deleting or editing the applied file can also make checksums or histories inconsistent across environments.

Some DDL statements can be rolled back inside a transaction if the database supports it and the transaction has not committed. However, many DDL operations carry their own semantics; backfills, external calls, or data written by the application after migration usually cannot be reversed by the initial transaction alone.

Therefore, migrations require a dedicated plan: backward compatibility, checkpoints, data checks, forward migration options, and rehearsed backup/restore when needed.

## 5. Expand-and-Contract Reduces the Need for Schema Rollback

When changing schemas, the expand-and-contract strategy creates a compatibility window between old and new versions:

1. **Expand:** add new structures while existing code continues working.
2. **Deploy compatibility code:** the application understands both old and new structures.
3. **Backfill:** migrate data in batches with checkpoints and reconciliation.
4. **Switch:** move read/write paths to the new structure.
5. **Verify:** confirm all services, workers, and jobs have switched.
6. **Contract:** remove old structures in a later change.

If a release fails during the expand phase, code or configuration can be reverted while keeping the expanded schema because that schema remains compatible. Once contracted and old columns are dropped, rolling the application back to an older version may no longer be safe.

Do not run a breaking migration in the exact same commit that switches all application traffic without maintaining compatibility. Splitting migrations into phases yields clearer recovery options.

## 6. Backfills and Transformed Data

A backfill may update part or all of the data before a release fails. A revert commit does not return transformed values back to their old form.

For instance, a migration converts a price column from integers representing VND to a scaled decimal structure. If the Job processes 70% of records and then fails, the database holds a mix of old and new records. Reverting the Job manifest only stops or changes Job configuration; it does not identify which records were converted or which need restoration.

Backfills should include:

- Checkpoints or partition progress.
- Idempotent update rules.
- Versions or markers for migrated records.
- Batch sizing and throttling.
- Crash resumption support.
- Pre/post counts and value reconciliation.
- A plan for records modified concurrently by the application.

If a backfill can re-run safely, incomplete batches can be resumed or re-executed. If data must be reversed, reverse migration logic or a pre-conversion copy is required. Never infer old values from new values if the transformation is lossy.

## 7. External Side Effects Outside the Database Cannot Be Undone by a Commit

An application can perform external actions while the new version is running:

| Side effect | What happened | Handling that may be needed |
|---|---|---|
| Payment captured | Provider processed the transaction | Look up transaction, void/refund per workflow |
| Email/SMS sent | Provider delivered the message | Identify recipients and send a correction if needed |
| Webhook dispatched | Receiver may have executed actions | Send compensating event or coordinate with receiver |
| Message published | Consumers may have processed it | Deduplicate, emit correction event, or reconcile |
| Account/permission changed | Identity system applied the state | Restore policy and audit activity during the impact window |
| Object deleted | Storage removed data or version | Restore from versioning/backup if available |
| Cloud resource created | Provider provisioned the resource | Decide which resources to keep, update, or destroy |

Reverting code or manifests only prevents future executions if the older code path no longer invokes that action. It does not issue refunds, recall emails, or ask webhook receivers to forget executed actions.

For every side effect, distinguish requested, accepted, completed, and reconciled states. If a request to a provider times out, the outcome may be indeterminate; query by transaction reference before retrying or compensating.

## 8. Compensating Actions Differ from Undo

A compensating action is a new business action designed to correct or mitigate the impact of an earlier action. It does not erase history that already occurred.

Examples:

- An overcharged order may need a credit memo or fee adjustment.
- A captured payment may require a refund.
- Mistakenly granted access may require revocation and an audit review.
- A message that triggered downstream workflows may require a correction event.
- A created subscription may require cancellation via the provider's API.

Compensating actions need their own identifiers, links to the original operation, and idempotency so retries are safe. If a refund succeeds but the response is lost, a retry must not issue a second refund.

In multi-service workflows, sagas or workflow compensation can coordinate a chain of compensating actions. Not every side effect has perfect compensation: a read email cannot be recalled; a webhook may have triggered irreversible actions. In those cases, assess residual impact and handle via business processes or notifications.

## 9. Resource Pruning and Limits of Recreating Resources

A GitOps controller can be configured with prune enabled to delete resources no longer in desired state. If a commit removes a resource from manifests, the controller may delete it from the platform. Reverting the commit can make the controller recreate the resource, yet recreation does not necessarily restore its prior state.

Examples:

- Deleting a PVC can lose or detach volumes depending on reclaim policies and storage providers.
- Deleting and recreating a database instance can produce an empty database instead of the old data.
- Deleting a LoadBalancer can change its IP address or DNS target.
- Deleting a Secret and recreating it with different values can break client authentication.
- Deleting a resource with finalizers can trigger asynchronous cleanup workflows.

Before enabling prune or deleting stateful resources, understand owner references, finalizers, retention policies, reclaim policies, backups, and provider behavior. For critical data, verify backup/restore before permitting automatic deletion.

Reverting a manifest only requests that the resource exist again per the declaration. It does not guarantee the new resource matches the deleted instance, especially regarding provider-managed IDs, IPs, volumes, credentials, or data.

## 10. Git Revert Can Make the Old Version Incompatible with New Data

A hazardous situation arises when the new application wrote data using a new schema or semantics. Reverting the commit rolls the image back to the old binary, yet the data does not roll back.

For example, the new version writes a status field using a new enum value. The old version only understands previous values. After reverting, the old binary reads the new records and crashes or misinterprets them.

Before rolling back the application, check:

- Is the current schema still compatible with the old binary?
- Does written data contain new values or structures?
- Were new messages published and are they still in queues or event stores?
- Can old consumers process new messages?
- Do changed configs and secrets still work with the old binary?
- Do already-executed side effects require reconciliation?

If data has changed incompatibly, a forward-fix is often safer than a binary rollback. You can keep the new schema, fix the new code to behave correctly, or add compatibility adapters instead of forcing the system back to a version that cannot understand current data.

## 11. Choosing Revert, Runtime Rollback, or Forward-Fix

Not every incident should be handled by reverting commits. Choose actions based on change type and applied state.

| Scenario | Typically suitable approach | What to verify |
|---|---|---|
| Bad manifest, no side effects yet | Revert commit or fix manifest | What did the controller already apply? |
| Buggy new image, schema still compatible | Revert image reference or runtime rollback per workflow | Can the old binary read current data? |
| Bad new config, code compatible | Revert config commit | Secret/config revision and propagation |
| Additive migration completed | Can revert application code, keep expanded schema | Is the new schema compatible with old code? |
| Breaking migration already ran | Forward-fix or controlled compensating migration | Migrated data and running code |
| Data was deleted | Restore/point-in-time recovery if appropriate | RPO, post-backup transactions, and restore impact |
| Payment/email/webhook already occurred | Reconciliation and compensating action | Actual state at provider/receiver |
| Stateful resource was pruned | Restore or recreate per data plan | Volume, backup, identity, and retention |

A recovery decision should state clearly: which changes are reverted in Git, which runtime shifts are performed, which data is preserved, which side effects require compensation, and which criteria confirm the incident is contained.

## 12. Safe GitOps Recovery Workflow

When an error is detected after a commit, follow this sequence:

1. **Stop expanding impact:** pause further promotion or rollout; use a kill switch if available and appropriate.
2. **Identify revision:** record commit SHA, artifact digest, config revision, sync timestamp, and modified resources.
3. **Read platform state:** inspect controller conditions, operations, Pods, Jobs, events, and live resources.
4. **Classify changes:** separate desired state, runtime, persistent data, and external side effects.
5. **Assess compatibility:** verify whether the old binary can read current schemas, messages, and configs.
6. **Choose recovery path:** revert commit, runtime rollback, forward-fix, data restore, or compensation.
7. **Execute through the authoritative source:** for GitOps-managed resources, update desired state through the repository and governed workflow.
8. **Monitor reconciliation:** confirm the controller processed the right revision and no unexpected drift remains.
9. **Reconcile data and side effects:** query transactions, messages, records, and external resources.
10. **Verify runtime:** readiness, smoke tests, business journeys, and metrics.
11. **Record outcomes:** document decisions, responders, evidence, and residual impact.

If emergency direct cluster edits are needed, remember the GitOps controller may overwrite manual edits on the next reconcile. Once impact is mitigated, bring desired state into Git or the authoritative mechanism to avoid prolonged drift.

## 13. Avoiding Reconcile Loops and Conflicts Between Manual Edits and Git

In GitOps, manual cluster edits may be flagged as drift and restored to desired state in Git. This can create conflicts when responders attempt recovery via direct commands.

For instance, a responder manually scales a Deployment down to reduce load while Git still declares higher replicas. The controller may scale it back up. Likewise, editing a ConfigMap directly can be overwritten by the next sync.

During incidents, establish rules for:

- Whether to temporarily suspend reconciliation for a resource or application.
- Who is authorized to perform an emergency override.
- Which direct edits are strictly temporary.
- When Git must be updated to record the recovered state.
- How to re-enable reconciliation and verify desired/observed state.
- Whether manual operation audits must be retained.

Do not suspend the entire GitOps controller if only one resource is affected and scoping mechanisms exist. Suspending reconciliation must have an owner, a time limit, and re-enabling criteria. If the controller keeps running, coordinate every emergency change with desired state to prevent unexpected reversals.

## 14. Backup and Point-in-Time Recovery Are Separate Processes

When data has been deleted or corrupted, restoring from backups or point-in-time recovery (PITR) may be required. This is a separate data operation, not an automatic part of Git revert.

Before restoring, evaluate:

- Do backups or transaction logs cover the target recovery point?
- How much data loss is acceptable under the RPO?
- How will valid transactions generated after the backup point be preserved, replayed, or reconciled?
- Does the restore affect the entire database or only one schema/table?
- Must the application stop writes during the restore?
- Do replicas, caches, search indexes, and data warehouses need resynchronization?
- Can restore be tested in an isolated environment first?

Restoring an entire database can wipe valid transactions created after the backup. One option is restoring into a temporary database, extracting the affected subset, and merging in a controlled manner. This approach depends on consistency, locking, and data relationships.

Backups are only trustworthy when restore and data verification have been rehearsed. Having snapshots alone does not prove recovery within required timeframes.

## 15. Example: Reverting a Release That Ran Migrations and Published Events

Suppose commit A updates Orders API, adds a new column, backfills some records, and emits `OrderRepriced` events. After canary expansion, a subset of orders shows incorrect fees.

**What has already occurred:**

- GitOps deployed the new image.
- The column-addition migration completed.
- Backfill updated part of the data.
- Some events were published.
- Inventory or Billing consumers may have processed events.
- Some orders were already paid by customers.

Simply reverting commit A lets the controller deploy the old image and old manifests. However, the new column remains, backfilled data stays modified, published events may still sit in queues, and captured payments are not automatically refunded.

Appropriate workflow:

1. Halt rollout expansion and disable the new pricing branch to stop generating further discrepancies.
2. Identify the commit, digest, migration version, and canary timeframe.
3. Reconcile orders, fees, payment providers, and event stores by identifier.
4. Check whether the old binary is compatible with the expanded schema.
5. If compatible, revert the image/config in Git while keeping the expanded schema.
6. Classify emitted events and processed consumers; emit correction events or run reconciliation if needed.
7. Refund/adjust confirmed incorrect transactions through business procedures.
8. Fix the logic, produce a new candidate, and test on representative data.
9. Re-open canary only after data and side effects are under control.

This example shows that a revert commit can restore runtime to older code, while full recovery requires addressing data and external systems separately.

## 16. Recording Decisions and Recovery Evidence

A recovery record should help others understand what happened, why the chosen action was taken, and what evidence confirms stability.

Record:

- Incident ID and release ID.
- Offending commit and revert or fix-forward commit.
- Before/after artifact digests and config revisions.
- GitOps application, sync status, and reconciliation result.
- Modified resources or workloads.
- Migration version, checksum, and transformed data.
- Backup/PITR reference if used.
- List of side effects and statuses at external systems.
- Compensating actions, idempotency references, and outcomes.
- Post-recovery smoke tests, business verification, and metrics.
- Decision makers, implementers, timestamps, and residual impact.

Never place secrets, tokens, or sensitive payloads in recovery records. Use reference IDs and links to access-controlled systems.

## 17. Common Pitfalls When Using Git Revert for Recovery

| Symptom | Possible cause | What to check |
|---|---|---|
| Git reverted, yet database remains on new schema | Migrations have independent history | Check migration ledger and actual schema |
| Old binary crashes after revert | Data was written in new format | Check data compatibility and pick forward-fix |
| Resource reappears, yet data is empty | Stateful resource was deleted/pruned and recreated | Check volumes, reclaim policy, and backups |
| Payments or emails still fire after disabling flag | Requests/jobs already passed the side-effect boundary | Check in-flight work and provider state |
| Controller keeps overwriting emergency fix | Desired state in Git was not updated | Sync recovery commit and reconciliation |
| Commit reverted, yet errors persist | Side effects or off-Git configs unhandled | Reconcile runtime, data, and external systems |
| Rollback triggers additional errors | Old version incompatible with new schemas/messages | Check version matrix and contracts |
| Re-running Job creates duplicate data | Job or migration is not idempotent | Check checkpoints, deduplication, and execution IDs |
| Cluster state diverges from Git long-term | Reconciliation is suspended or failing | Check sync status, controller events, and permissions |

Do not mark an incident resolved merely because a revert commit merged or GitOps reports `Synced`. Verify runtime state, data, and side effects across the incident's scope.

## 18. Checklist for Git Revert Limitations

Before reverting a GitOps commit, confirm:

- [ ] Commit, artifact digest, config revision, and affected resources are identified.
- [ ] Sync status and observed state on the target platform have been inspected.
- [ ] Changes are classified into desired state, runtime, persistent data, and external side effects.
- [ ] Migration ledger and actual schema have been checked.
- [ ] Old binary remains compatible with current data and messages.
- [ ] Backfills have checkpoints and a way to resume or recover.
- [ ] Payments, emails, webhooks, messages, and side effects have been reconciled.
- [ ] Resource prune/delete risks to volumes, identities, or data are evaluated.
- [ ] Revert, runtime rollback, forward-fix, restore, or compensation is explicitly chosen.
- [ ] Emergency overrides are coordinated with GitOps reconciliation.
- [ ] Backup/PITR is evaluated with a plan to preserve valid transactions.
- [ ] Recovery record captures commits, revisions, data, and compensating actions.
- [ ] Readiness, smoke tests, and business verification pass after recovery.

Git revert creates a new change in history to return declarations to an earlier state, and a GitOps controller can use that commit to reconcile runtime resources. However, committed data, executed migrations, deleted stateful resources, and side effects on external systems have independent lifecycles. Safe recovery requires inspecting each layer, choosing appropriately between revert and forward-fix, and executing restore or compensating actions when needed. Only once runtime, data, and business outcomes are all verified can the team conclude an incident is resolved.
