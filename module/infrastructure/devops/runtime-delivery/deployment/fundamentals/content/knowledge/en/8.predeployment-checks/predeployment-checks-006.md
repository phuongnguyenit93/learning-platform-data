# Identifying Destructive, Replacement, or Hard-to-Reverse Steps

A deployment can comprise multiple operations: updating an image, changing configuration, replacing instances, running database migrations, shifting traffic, deleting old resources, or revoking credentials. Some operations can be reversed simply by redeploying the previous version. Other operations destroy data, alter contracts, or produce external side effects that cannot be undone by a single rollback command.

Before releasing, the team must identify steps that are **destructive**, **replacement-based**, or **hard to reverse**, determine their blast radius, and prepare an appropriate recovery path. The goal is to spot risk before the pipeline executes the step, while there is still time to split changes, test, back up, or adjust deployment order.

## 1. Distinguishing Reversible Operations from Hard-to-Recover Operations

Not every change carries the same risk profile. Deployment operations can be classified by how the system can return to its prior state:

- **Reversible:** the previous state can be restored by changing configuration, shifting traffic, or redeploying the old artifact without losing new data. Example: routing traffic back to the prior service version before the new version accepts writes.
- **Recoverable, not automatically reversible:** requires a backup, restore, replay, compensating action, or dedicated operational procedure. Example: restoring a table from a snapshot, recovering deleted objects, or reprocessing messages.
- **Hard to reverse or irreversible:** sensitive data has been exposed, data was deleted with no copy remaining, external transactions have finalized, or an incompatible change has already been consumed by multiple parties. Damage can be mitigated or a new state established, but the exact original state cannot be restored.

Rollback capability depends on the actual state of the system, not merely on keeping the old image around. If the new application version has already written data in a new schema, the old version may fail to read it. If emails or payments have already been dispatched, reverting to the old image cannot recall effects that already occurred.

When evaluating an operation, ask: which resources does the change affect, can information be lost, who has already observed or consumed the result, and is there a verified recovery procedure?

## 2. Identifying High-Risk Operation Categories

Destructive or hard-to-reverse operations appear across many layers of a system, not only in database migrations.

| Category | Example operations | Primary risks |
|---|---|---|
| Database/schema | `DROP TABLE`/`COLUMN`, lossy data type changes, dropping an active index | Data loss, incompatibility with old app versions, locking or downtime |
| Business data | Deleting records, bulk overwrites, value normalization or transformation | Loss of history, broken relationships, inability to reconstruct original values |
| Storage/files | Deleting buckets, objects, volumes, snapshots, or changing retention | Loss of files and backups, access interruption |
| Infrastructure | Replacing VMs, clusters, subnets, load balancers, persistent volumes, or stateful resources | Loss of addresses, connections, state, or resource-bound data |
| Identity and secrets | Revoking keys, rotating certificates, deleting service accounts, changing permissions | Un-updated workloads or consumers may lose access |
| Network and traffic | Changing DNS, firewalls, routes, ingresses, or endpoints | Misrouted traffic, stale DNS caches, connection interruptions |
| External integrations | Sending email/SMS, processing payments, webhooks, issuing notifications | Effects already occurred in external systems and cannot be fully retracted |
| Messages and jobs | Deleting queues, purging dead-letter queues, resetting checkpoints, or rerunning batches | Lost work, duplicate processing, or skipped data |

An operation that looks simple can carry major contextual impact. For example, changing a DNS record can be reverted at the DNS provider, yet clients and resolvers may hold stale caches. Deleting a service account can be worked around by creating a new account, yet prior tokens, bindings, and audit identity will not automatically return.

## 3. Mapping Blast Radius and Dependencies

Before executing a high-risk operation, know which components it affects and which components depend on it. A dependency map should cover applications, databases, queues, storage, secrets, networking, external services, and impacted users.

Questions to answer:

- **Target objects:** which resources, tables, columns, keys, endpoints, or instance groups will be touched?
- **Scope:** a single instance, one tenant, one region, an entire cluster, or all customers?
- **Consumers:** which old app versions, workers, reports, scheduled jobs, or external systems still use that object?
- **Data:** does the operation delete, overwrite, cast types, change identifiers, or alter processing order?
- **Duration of impact:** will there be downtime, a read-only window, backlog buildup, or mixed-version execution?
- **Cascading effects:** if the operation fails halfway through, can subsequent steps proceed on an inconsistent state?

Do not judge risk by line count or resource count alone. A one-line change can revoke access for an entire service; a long migration might only add a nullable column with zero impact on the old version. Assess real impact and compatibility.

## 4. Database Migrations and Data Changes

Databases are a frequent source of hard-to-reverse operations because schemas and data are shared across multiple application versions. Changes requiring close scrutiny include dropping tables/columns, altering data types, changing primary keys, altering encoding, merging records, purging old data, or tightening constraints.

For example, if version `2.4` still reads the `customer_name` column, dropping that column in the same `2.5` rollout can break the old version on rollback or while an old replica still serves traffic. A safer approach is the expand-and-contract pattern:

1. **Expand:** add the new column or structure in a way compatible with the running application.
2. **Dual compatibility:** deploy application code able to read/write both old and new structures during transition.
3. **Backfill:** migrate data in checkpointed, rate-limited batches, verifying row counts and results.
4. **Switch:** move application reads/writes to the new structure after verifying the data.
5. **Observe:** monitor queries, errors, and any consumers still touching the old structure.
6. **Contract:** drop the old structure only after confirming zero remaining dependent consumers and after the required rollback window has passed.

Example sequence:

```mermaid
flowchart TD
    A[Old schema and old app] --> B[Expand: add new column]
    B --> C[Deploy app compatible with both schemas]
    C --> D[Backfill and validate data]
    D --> E[Switch reads/writes to new column]
    E --> F[Monitor consumers and rollback window]
    F --> G[Contract: drop old column]
```

Data migrations must define resumability, checkpoints, batch size, lock duration, temporary storage needs, and error-record handling. For lossy transformations, preserve source data or a recoverable snapshot before overwriting. A migration script exiting cleanly is not enough; verify business invariants, row counts, and cross-table consistency.

Do not assume every migration can be rolled back via a reverse migration. A down-migration cannot restore values that were rounded, truncated, merged, or deleted. In such cases, recovery may require restoring from backup, replaying events, or deploying a controlled forward fix (roll-forward).

## 5. Deleting or Replacing Infrastructure Resources

Infrastructure as Code tools plan resource creation, updates, and deletions. Replacement changes must be identified upfront because the tool may destroy the old resource and create a new one when an attribute cannot be updated in place.

Before applying a plan, inspect:

- Which resources are created, updated in place, or destroyed/recreated?
- Do resources hold state or persistent data, such as persistent volumes, database instances, object buckets, or encryption keys?
- Will IP addresses, DNS names, endpoints, certificates, or identities change?
- Will the new resource be ready before the old resource is destroyed?
- Can two versions of the resource coexist during transition?
- Are there implicit dependencies not captured in the IaC plan?

For stateful resources, verify backups and restore capability before replacement. For stateless resources, follow a create-new, verify, shift-traffic, then destroy-old pattern. Never approve a plan based solely on total changed resource counts; inspect every destroy/replace action and why it happens.

If the IaC tool produces a saved plan or preview, save the reviewed plan and apply that exact plan within the deployment window. If state or inputs change after review, generate and review a new plan before applying.

## 6. Rotating Keys, Certificates, and Access Permissions

Keys and certificates may be replaced, rotated, or revoked during deployment. While essential for security, this can disrupt services if consumers have not yet picked up the new values.

A safe rotation workflow typically includes:

1. Generate the new key/certificate and store it in the secret manager or PKI system.
2. Distribute the new value to required workloads and consumers.
3. Allow a transition overlap where both old and new values are accepted if supported by the protocol.
4. Confirm all consumers have moved to the new key and zero requests still require the old key.
5. Revoke the old key, inspect authentication logs, and stay ready to remediate any missed consumer.

If a key is suspected compromised, prioritize containment and revocation per incident response procedures; compatibility windows may need to be handled differently from routine rotation. Even then, document affected consumers and how to restore legitimate access.

Deleting identities or changing roles also requires auditing workloads, pipelines, scheduled jobs, and operational tools using that identity. Creating a new identity does not automatically update bindings, policies, token caches, or consumer configuration.

## 7. DNS, Networking, and Traffic Shifting

Changing DNS, firewalls, routes, load balancers, or ingresses can steer traffic to new endpoints or block it. While some changes can be reverted in the control plane, caches and long-lived connections prevent recovery from being instantaneous.

Before making changes:

- Identify the exact records, routes, ports, sources/destinations, and policies affected.
- Check TTLs and resolver/client caching behavior; lower TTLs beforehand if planned with enough lead time for old records to expire.
- Confirm the new endpoint is ready, holds valid certificates, and can handle projected load.
- Prepare a fallback path and verify access on both old and new endpoints during transition.
- Monitor connection errors, timeouts, latency, per-endpoint request rates, and health check status.

For traffic shifting, start with a small percentage or limited user segment, then ramp up as criteria pass. If reverting, account for sessions, caches, persistent connections, and in-flight requests. Never assume changing DNS or routes causes all clients to switch targets immediately.

## 8. External Side Effects and Non-Retractable Operations

Some operations cause side effects outside the deployment system: sending emails/SMS, firing webhooks, charging payments, issuing refunds, provisioning vendor accounts, publishing data, or notifying users. Once those effects occur, software rollback cannot make them un-happen.

Before enabling such flows in production, determine:

- Can a sandbox, dry-run, or check-only mode be used for verification?
- Are idempotency keys or deduplication mechanisms enforced?
- Are volume, transaction value, tenant, or recipient limits enforced in the initial wave?
- Is there a manual confirmation step or release gate before high-impact actions?
- If the operation completes partially, how do you identify processed items versus remaining items?
- Are compensating procedures ready, such as refunds, order cancellations, correction notices, or access revocation?

For example, an invoicing job might send half of its customer invoices before failing. Blindly rerunning the entire job would send duplicates. The job needs an execution ID, idempotency keys, checkpoints, and per-item status to resume only unprocessed items or run compensation.

For non-retractable operations, assign a clear owner, explicit activation criteria, and pre/post-execution verification evidence. If real effects cannot be tested safely beforehand, restrict initial scope and monitor results immediately upon execution.

## 9. Backups, Restores, and Recovery Plans Must Be Tested

A backup is useful only if it can be restored within the required time and scope. Before a deletion or data-transformation step, identify which backup covers the data, when it was taken, its consistency, storage location, access permissions, and retention period.

Verify:

- The backup completed and is readable; checksums or integrity checks pass.
- It can be restored into an isolated environment without overwriting production.
- Restored data satisfies invariants and can be read by the application.
- Restore duration fits RTO and the recovery point fits RPO.
- Credentials, endpoints, and permissions post-restore are sanitized so they do not emit real external effects or connect to the wrong environment.
- Operators know how to pause, verify, and resume the recovery procedure.

For some operations, a point-in-time snapshot is insufficient if writes continue afterward. Account for write freezes, transaction logs, replication lag, or change-data capture to ensure recovery to the exact intended point.

Never treat the mere existence of a backup file as proof of recoverability. For high-impact changes, conduct a restore drill or verify a recent restore test and record the results before release.

## 10. Dry-Runs, Plan Reviews, and Pre-Execution Checks

Dry-run or preview modes let you inspect projected impact without mutating live state when supported by tooling. This is particularly valuable for IaC, migrations, bulk deletions, and data administration commands.

A review process may follow these steps:

1. Generate the plan from the exact commit, artifact, config revision, and expected state.
2. List all create, update, replace, and delete operations.
3. Flag destructive or incompatible steps.
4. Estimate the count of affected objects and records.
5. Run against a test environment or appropriate copy.
6. Verify backup/restore readiness, stop conditions, and recovery procedures.
7. Have owners of impacted data or services review when risk warrants it.
8. Apply the exact reviewed plan; if inputs or state change, re-review.

Dry-runs do not always simulate full impact. They may miss race conditions, third-party behavior, caching, live traffic, or changes occurring after the preview. Keep blast radius bounded, monitor during execution, and keep stop criteria ready.

## 11. Choosing a Rollout Strategy Matched to Reversibility

Your rollout strategy should limit risk scope and create observation points before expanding. For reversible changes, rolling updates or blue-green deployments help shift traffic between instance groups. For data migrations or external side effects, additional compatibility steps and business controls are required.

Common approaches:

- **Canary:** apply to a small percentage of traffic or a small instance group first; observe metrics and business outcomes before expanding.
- **Blue-green:** stand up a parallel new environment, verify it, then switch traffic; keep the old environment alive through the rollback window if data and dependencies remain compatible.
- **Rolling update:** replace instances in batches, verifying readiness and capping unavailable instances.
- **Phased data migration:** migrate data in checkpointed batches, measuring load and verifying after each stage.
- **Feature flags:** deploy code first, then enable functionality only after configuration, data, and observability are ready.
- **Roll-forward:** when data or external effects cannot be safely reversed, deploy a controlled forward fix instead of attempting to restore old state.

No strategy guarantees safety on its own. Blue-green can still fail if both environments write to an incompatible shared schema; canary can still execute real external transactions for a small group; rolling updates can still corrupt data if a migration breaks compatibility.

## 12. Example: Changing Schema and Removing Old Resources

Suppose `orders-api:3.0` switches from a `full_name` column to `first_name` and `last_name`, and the team also wants to drop an old database index. This change carries risk because the prior version may still run during rollout or be needed for rollback.

A safer plan looks like this:

1. Audit consumers, queries, reports, and jobs still reading `full_name`.
2. Back up the database and verify restore capability.
3. Add the two new columns without dropping the old column.
4. Deploy a compatible version that writes new data synchronously according to sync rules.
5. Backfill historical rows in batches and verify counts, nulls, lengths, and relationships.
6. Switch the read path to the two new columns and monitor queries/errors.
7. Wait out the rollback window and confirm zero remaining old consumers.
8. Drop the old column and index in a separate reviewed change.

If backfill fails, pause and resume from the checkpoint or fix source data. Once the drop step has run, reverting to the old version may no longer be safe; recovery would require data restoration or a forward migration. Separating the destructive drop from the application rollout reduces concurrent hard-to-reverse changes.

## 13. Checklist Before Running Hard-to-Reverse Operations

Before executing, confirm the items relevant to your change type:

- [ ] All create, update, replace, and delete operations are listed.
- [ ] Destructive, data-loss, or externally impactful steps are flagged.
- [ ] Impacted scope, owners, consumers, and dependencies are identified.
- [ ] Compatibility between current app version, new version, and schema/data is verified.
- [ ] Dry-run/plan or representative environment testing completed where possible.
- [ ] Backups, restores, and RPO/RTO targets are verified.
- [ ] Checkpoints, idempotency, and mid-run resumption procedures are defined.
- [ ] Stop criteria, blast-radius limits, and decision-makers are established.
- [ ] Appropriate rollback, restore, compensation, or roll-forward path is chosen; rollback is not assumed always possible.
- [ ] Metrics, logs, audits, and data checks are ready for post-operation verification.
- [ ] Notifications and operational handoffs are arranged when changes impact services.
- [ ] Plans, review results, and related release/change identifiers are recorded.

## 14. Common Mistakes

- **Assuming every change can be rolled back:** an old image cannot restore deleted data or retract sent transactions.
- **Bundling destructive migrations with app deployments:** code rollback becomes incompatible with the new schema.
- **Checking only total resource counts in IaC plans:** misses a single stateful resource scheduled for destroy/recreate.
- **Trusting untested backups:** without a restore test, actual restore duration and integrity remain unknown.
- **Rerunning jobs after timeouts without idempotency:** creates duplicate transactions, messages, or notifications.
- **Revoking old keys before consumers switch over:** breaks authentication for un-updated workloads or partners.
- **Changing DNS and assuming traffic switched immediately:** resolvers, clients, and connection pools may retain old targets.
- **Treating dry-runs as absolute guarantees:** previews cannot simulate every runtime state or third-party effect.
- **Deleting old resources immediately after cutover:** removes fallback options when late bugs or unexecuted scheduled jobs surface.
- **Failing to record partial state:** leaves operators guessing which data or instances were updated.

Before releasing, inspect every step that deletes, replaces, transforms, or triggers external side effects. Document scope, dependencies, test evidence, stop conditions, and verified recovery paths. When returning to the prior state is impossible, design a forward-fix or business compensation procedure upfront. This grounds rollout decisions in real-world impact and preserves control if a deployment step fails.
