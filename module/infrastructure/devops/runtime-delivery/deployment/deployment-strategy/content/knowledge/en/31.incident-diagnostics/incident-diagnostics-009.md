# Handling Failed Rollbacks Due to Incompatible Schema, Configuration, or Secrets

> **Chapter: Incident and Diagnostics.** In module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practice traffic shifting, health checks, release observation, ensuring data compatibility, and rolling back on Kubernetes or cloud. This article guides recovery when a decision is made to revert to a previous release yet the old version can no longer run safely because database schemas, runtime configuration, or secrets/credentials have changed.

## 1. Why Can a Rollback Fail?

Rollback is often understood as reverting an application to its prior image or function version. However, a release alters multiple states simultaneously:

- Binary/image/function version.
- Database schema, data, and migration state.
- Runtime configuration, feature flags, and endpoints.
- Secret versions, credential rotations, and revocation states.
- IAM/RBAC permissions, certificates, and trust policies.
- Queue/event schemas, checkpoints, and side effects.

Reverting the image alone does not restore these states. An old application binary may fail to read new columns, fail to parse new enums, lack new config keys, call retired endpoints, or fail authentication with revoked old credentials.

Example:

1. Release v3.2 adds column `payment_state_v2` and begins writing the new state.
2. Old database secret credentials are revoked following rotation.
3. Old config points to an endpoint that has been decommissioned.
4. Release v3.2 exhibits a business bug; the operator routes traffic back to v3.1.
5. v3.1 starts up yet cannot parse new data, cannot authenticate to the database, or calls the wrong endpoint.

This is no longer a simple image swap. You must determine which states changed, which are reversible, and how to restore service without losing or duplicating data.

## 2. Distinguishing Four Types of Rollback

| Type | What Is Reverted | Example | Limitations |
| --- | --- | --- | --- |
| Application rollback | Binary/image/function version | v3.2 → v3.1 | Does not automatically restore schema, config, or secrets |
| Configuration rollback | Config revision/feature flags | config-42 → config-41 | Old revision may reference invalid endpoints/secrets |
| Traffic rollback | Routes/Service selectors/aliases | Green → Blue | Changes only where new requests go; does not undo side effects |
| Data/schema recovery | Schema/data state | Snapshot restore, forward migration, or repair | May lose recent data; requires consistency and downtime control |

Secret rollback is a distinct lifecycle case. Old secret values may be expired, rotated, or revoked for security reasons. Never reinstate a revoked credential merely to make an old application run again. Instead, issue a valid new credential, update references/config, and verify runtime identity.

A recovery effort may combine multiple actions, but you must keep clear which layer each action modifies.

## 3. Classifying the Cause Before Making Changes

When rollback fails, capture exact errors and classify:

### 3.1. Incompatible Schema or Data

- `column/table/type does not exist`.
- New enum/state unrecognized by old binary.
- New constraint or index breaks old queries.
- Old binary misinterprets semantics of modified fields.
- Migration dropped/renamed old fields.
- Event or message backlog carries the new schema.
- On-disk data format unsupported by old version.

### 3.2. Incompatible Configuration

- Missing new required keys.
- Keys renamed or changed types.
- Endpoints, hostnames, ports, or TLS modes changed.
- Feature flags enabled behavior writing new data.
- Old config points to retired services/regions.
- Runtime fails to reload config as expected.
- Config revision rolled back while its secret reference is no longer active.

### 3.3. Incompatible Secrets/Credentials

- Old passwords/tokens rotated or revoked.
- Certificates expired or trust chains changed.
- KMS keys/policies deny decryption.
- Workload identity/role trust policies changed.
- Old secret versions disabled or deleted.
- Old application uses deprecated authentication methods.
- Connection pools retain old credentials post-rotation.

### 3.4. Other Errors Mistaken for Rollback Incompatibility

- Routes have not converged or old connections have not drained.
- Old Pods are not Ready or fail image pulls.
- DNS/CDN caches still hold old state.
- Missing IAM permissions from policy rollouts.
- Independent downstream outages.

Do not alter database schemas or rotate secrets again without evidence showing they are the blocker. Record exact error messages, release IDs, config revisions, secret reference/version metadata, request/trace IDs, and error start times.

## 4. Handling Principles: Stabilize Service First, Preserve Data and Credentials

Priority order when rollback hits incompatibility:

1. Prevent impact expansion: halt promotion, pause rollout, or reduce candidate traffic.
2. Identify in-flight requests/jobs and what data may have been written.
3. Preserve logs, audit records, database transactions, and queues/checkpoints needed for investigation.
4. Determine whether the old version can run against current schema/config/secrets.
5. Select a supported recovery path: forward-fix, compatibility adapter, config repair, credential reissue, or controlled data restore.
6. Route traffic back to the old version only when all mandatory dependencies are compatible.
7. Reconcile data, side effects, and backlogs once service recovers.

Never route back blindly just because the old image exists. Never delete new data or reinstate revoked credentials just to make state look identical to pre-release.

## 5. Decision Tree: Choosing a Recovery Path

~~~text
Rollback to old release failed
              |
              v
    Is service currently impacted?
        /              \
      Yes               No
       |                 |
  Pause/contain      Keep safe state,
  candidate traffic  collect evidence
       |
       v
  Identify primary blocker
       |
   +---+------------------+-------------------+
   |                      |                   |
 Schema/data           Config            Secret/identity
   |                      |                   |
   v                      v                   v
 Can old read         Old revision        Old credential
 current state?       still valid?        still active?
   |                      |                   |
  +--+--+              +--+--+             +--+--+
  |     |              |     |             |     |
 Yes    No            Yes    No           Yes    No
  |      |             |      |            |      |
Route  Forward-fix/  Restore config     Reissue/rotate
back   adapter/repair + validate         credential
        or restore                           |
  |                                           |
  +--------------------+----------------------+
                       |
                       v
         Compatibility + health + business gate
                       |
                       v
              Controlled route/promote
                       |
                       v
             Reconcile data and audit
~~~

This decision tree is a triage framework. If multiple blockers exist simultaneously, resolve all of them; passing one branch does not offset another failing branch.

## 6. Changed Schema: Determining Reversibility

Not all database migrations can be rolled back by running a down migration.

### 6.1. Additive Changes

Examples:

- Adding nullable columns.
- Adding new tables.
- Adding indexes that do not break old queries.
- Adding optional fields to events.

If the old binary ignores new fields and the old schema remains intact, application rollback may be safe. Still check constraints, triggers, defaults, index locks, and query planners; an "additive-only" change can still disrupt old writes/queries.

### 6.2. Destructive Changes

Examples:

- Dropping or renaming columns still used by the old binary.
- Changing data types irreversibly.
- Modifying enums and writing new values.
- Merging or splitting tables and dropping old structures.
- Changing encodings/on-disk formats.
- Deleting data or altering semantics.

Once destructive changes are applied or new data is written, rolling back the old binary may be unsafe. You may need roll-forward, compatibility views/adapters, backfills, or controlled restores.

### 6.3. Distinguishing Schema Rollback from Data Rollback

Schema rollback alters database structure; data rollback alters data contents. They are distinct.

- You can re-add a dropped column, yet cannot recover deleted values.
- You can restore an old snapshot, yet lose valid transactions committed after that snapshot.
- You can shift traffic back to the old binary, yet that binary still reads the new state.
- You can reverse a structural migration, yet cannot reverse external side effects.

Never run a down migration solely because a deployment rolled back. First establish whether the migration is reversible, what data was written, and what could be lost.

## 7. Using Expand-Migrate-Contract to Preserve Rollback Paths

One way to lower risk is splitting schema changes across multiple releases:

1. **Expand:** add new structures additively while retaining old structures.
2. **Compatible application:** release code that reads/writes under transition rules.
3. **Migrate:** backfill data in batches, with checkpoints and reconciliation.
4. **Switch:** flip read/write paths or feature flags once data is ready.
5. **Observe:** retain old structures across the rollback window.
6. **Contract:** drop old structures only once no binaries/consumers depend on them and the rollback window has closed.

### 7.1. Column Rename Example

Suppose `orders.customer_name` needs renaming to `orders.customer_display_name`.

Avoid:

1. Renaming the column immediately.
2. Deploying new code.
3. On error, rolling back old code and discovering `customer_name` no longer exists.

Safer workflow:

1. Add `customer_display_name`, keeping `customer_name`.
2. Deploy compatible code reading the new column if present and falling back to the old column.
3. Dual-write during transition if needed, ensuring transactional consistency.
4. Backfill old data into the new column and reconcile.
5. Switch all read paths to the new column.
6. Keep the old column through the rollback window.
7. After confirming zero old code remains, stop dual-writing and drop the old column in a separate release.

### 7.2. Do Not Dual-Write Arbitrarily

Dual-writes can cause data divergence if one write succeeds on the new column yet fails on the old column. Use transactions when supported in the same database, or outbox/reconciliation across multiple systems. Document the authoritative source of truth and conflict resolution rules.

## 8. Rollback Failing Due to New Enums or States

Suppose the new version writes `order_status = READY_FOR_PICKUP`, while the old version recognizes only:

`PENDING, PAID, PACKING, SHIPPED, CANCELLED`.

If traffic routes back to the old binary, code may:

- Throw exceptions parsing the enum.
- Map the new value to null or an incorrect default.
- Skip orders.
- Corrupt state transitions on updates.
- Break reports or downstream events.

Recovery options:

- Roll forward a compatible build understanding both old and new enums.
- Use an adapter/view mapping new states to old representations if semantics are preserved.
- Block writing the new state during transition if business rules permit.
- Perform controlled data repair after verifying the state machine and audit trail.

Never automatically map `READY_FOR_PICKUP` to `SHIPPED` just to keep old code running; those two states can carry distinct business meanings.

## 9. Configuration Rollback: Is the Old Revision Still Valid?

Configs frequently change alongside releases yet follow independent lifecycles. Before restoring config:

- Check schema/type/range of every key.
- Verify endpoints/hostnames still exist.
- Check TLS modes, CA bundles, and certificates.
- Verify regions, tenants, and namespaces.
- Check feature flags and rollout cohorts.
- Verify config reload/restart semantics.
- Check secret references/versions pointed to by the config.

### 9.1. Config Revisions Are Not Full-System Snapshots

An old config revision may contain:

- Database endpoint URLs that changed.
- Feature flags that were deleted.
- Secret references that were revoked.
- Certificate paths no longer mounted.
- Queues/topics that were migrated.
- Old schema versions no longer supported by consumers.

Restoring an old revision merely writes to the config store. Validate dependencies and runtime behavior before applying.

### 9.2. Creating a Recovery Config Revision

If old config references a revoked secret, create a new revision combining:

- Verified application settings from the old config.
- Valid endpoint/feature settings.
- Secret references pointing to newly active credentials.
- Config schema compatible with the chosen binary.

Do not edit history or reactivate revoked secrets. The new recovery revision needs its own owner, rationale, and audit record.

## 10. Secret Rotation and Revocation: Never Reinstate Revoked Credentials

Secrets follow their own lifecycle:

- **Active:** permitted for use.
- **Rotating:** new credential issued; both credentials may be valid during an overlap window if policy allows.
- **Expired:** past validity timeframe.
- **Revoked:** withdrawn; must not be reused.
- **Disabled/Deleted:** no longer served per secret manager state.

A rollback cannot turn a revoked credential valid again. If a credential was revoked due to suspected compromise, reinstating it reopens unauthorized access.

### 10.1. Distinguishing Rotation from Compromise

**Routine rotation:**

1. Issue new credential.
2. Allow short overlap if policy supports it.
3. Update secret reference or version.
4. Reload/restart workloads safely.
5. Verify new connections use the new credential.
6. Revoke old credential once zero consumers use it.

**Compromised credential:**

1. Revoke affected credential per incident policy.
2. Issue new credential from a trusted source.
3. Update secret manager and workload identity.
4. Verify all replicas/regions use the new credential.
5. Close connection pools or sessions holding the old credential.
6. Audit access logs for signs of unauthorized use.

Never maintain overlap with a compromised credential merely to avoid disruption. Security containment may override rolling back the old application.

### 10.2. Connection Pools Can Hold Old Credentials

Applications may read the new secret while connection pools keep open connections established with the old credential. Conversely, un-reloaded Pods still attempt opening connections with the old credential.

Check:

- Actual mounted/resolved secret version.
- Whether environment variables require Pod restarts to pick up new values.
- Projected volume refresh semantics.
- SDK/secret cache TTLs.
- Connection pool max lifetimes and reconnect behavior.
- Database audit logs for connecting identities/credentials.

Do not log secret values to prove versions. Record version ID metadata or safe fingerprints if supported by the platform.

## 11. Recovery When Schema, Config, and Secrets Change Together

In practice, multiple blockers can occur simultaneously. For instance:

- Old binary cannot read a new enum.
- Old config points to a decommissioned endpoint.
- Old secret is revoked.

A recovery plan should:

1. Keep candidate from taking more traffic or reduce exposure.
2. Identify data written by candidate and pending events.
3. Build a recovery config revision from compatible settings.
4. Issue valid new credentials and update secret references.
5. Select a binary able to read current schema/state: old version with adapter, hotfix, or forward-fix.
6. Test on a snapshot/clone or staging environment with matching schema.
7. Verify permissions, connections, health, and business flows.
8. Shift traffic incrementally and observe.
9. Reconcile data, side effects, and backlogs.

If no binary can run safely against current schema/state, execute a forward-fix or approved data restore. Never force an old binary onto state it cannot comprehend.

## 12. When to Forward-Fix Instead of Rolling Back?

| Condition | Preferred Approach |
| --- | --- |
| New binary fails while schema/config/secrets remain old-compatible | Application rollback may fit |
| Additive schema, old code ignores additions | Rollback viable after testing |
| Destructive schema or new data unreadable by old code | Forward-fix/adapter/data repair |
| New config requires new key missing from old config | Recovery config revision or compatible hotfix |
| Old secret revoked/compromised | Issue new credential; never restore old secret |
| Old endpoint decommissioned | Use valid endpoint or forward-fix |
| Queue holds new-schema events | Compatible consumer, controlled transform/replay, or roll-forward |
| External side effects already emitted | Reconciliation/compensation, not image swap alone |
| Unclear how far data writes progressed | Pause, preserve evidence, and reconcile before changing state |

Forward-fix is generally favored when data state has moved forward and cannot be safely reversed. A small hotfix preserves current schema/config, restores correct behavior, and lowers risk compared to reverting the binary.

## 13. Data Restore: Use Only When Loss and Consistency Are Understood

Restoring backups reverts data to a pre-release point, yet also deletes valid transactions committed after that point.

Before restoring:

- Determine recovery point and RPO.
- Determine recovery duration and RTO.
- Identify all data committed after the backup.
- Identify external side effects: payments, emails, messages, webhooks.
- Isolate writers so nothing modifies state during restore.
- Verify snapshot/backup consistency.
- Plan replay of valid transactions if needed.
- Reconcile counts and invariants post-restore.

Do not restore a single table or node if transactional/replication boundaries forbid it. For distributed databases or consensus stores, follow official restore procedures and ensure old members cannot write concurrently.

### 13.1. Restore and Replay

If restoring to `T0` while valid transactions occurred between `T0` and `T1`, determine:

- Which transactions committed.
- Which transactions emitted events.
- Which events remain in queues/streams.
- Which side effects completed in external systems.
- How to replay without creating duplicates.

Use idempotency keys, ledgers, and reconciliation to separate transactions needing replay from already completed ones.

## 14. Kubernetes: Controlled Inspection and Recovery

### 14.1. Identifying Workloads, Images, and Configs

~~~bash
kubectl get deployment orders-api -n production -o yaml
kubectl rollout history deployment/orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe deployment orders-api -n production
~~~

Verify image digests, Pod templates, release labels, config references, and ServiceAccounts. Do not rely solely on revision numbers; revision history does not capture all external state outside the Deployment.

### 14.2. Checking Secret References Without Printing Secret Values

~~~bash
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.containers[*].env[*].valueFrom.secretKeyRef.name}'
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.volumes[*].secret.secretName}'
kubectl describe pod <pod-name> -n production
~~~

These commands display Secret reference names and events without reading values. Never use `kubectl get secret -o yaml` to copy credentials into terminal logs or incident tickets.

Kubernetes Secret objects do not automatically show full credential lifecycles in external secret managers. When using External Secrets, CSI drivers, or workload identity, inspect state/version via the corresponding management system.

### 14.3. Creating a Recovery Revision Instead of Restoring Old Secrets

Conceptual workflow:

1. Issue a new credential in the secret manager.
2. Update the `ExternalSecret`/Secret reference via managed workflow.
3. Create a new config revision pointing to the new secret reference.
4. Roll out the workload in a controlled manner so all Pods receive valid config/credentials.
5. Verify new connections and database audit identities.
6. Only then route traffic to the verified workload.

Never store real credentials in Git manifests, patch commands, or lessons/runbooks.

### 14.4. `rollout undo` Does Not Restore Dependency State

`kubectl rollout undo deployment/orders-api` only restores the Pod template revision from Deployment history. It does not:

- Reverse database migrations.
- Restore modified ConfigMaps/Secrets.
- Revoke new credentials or reactivate old credentials.
- Restore queue messages/checkpoints.
- Undo external side effects.
- Update Gateway/Ingress routes if managed separately.

Only use `rollout undo` when the target revision remains compatible with current schemas, configs, secrets, IAM, and event contracts. Otherwise, deploy a hotfix/recovery revision with verified references.

## 15. Blue-Green and Canary When Rollback Is No Longer Compatible

### 15.1. Blue-Green

Retaining Blue does not guarantee Blue remains a valid rollback target. While Green runs:

- Green may write a new schema.
- Shared configs may change.
- Blue's secrets may be revoked.
- Green workers may process queues or side effects.

Before routing back, verify Blue can read new data and use current credentials/configs. If not, retain Blue as evidence or conditional fallback while using forward-fix/adapters to restore traffic.

### 15.2. Canary

Canary catches regressions early while only part of traffic hits the candidate. Yet even 5% traffic can write new data or publish new event schemas.

On abort:

- Stop raising weight.
- Determine what state the candidate wrote.
- Verify whether stable can read that state.
- Reconcile events and side effects.
- Route back to stable only when compatibility gates pass.

Never assume small exposure means zero data mutation.

## 16. Investigation and Remediation Runbook

### Phase A — Containment

1. Stop promotion/traffic increases.
2. Pause or reduce candidate traffic per policy.
3. Retain workloads and logs required for investigation.
4. Do not delete queues, database records, Secret metadata, or release history.
5. Record incident ID, timestamp, release ID, and coordinator.

### Phase B — Diagnostics

1. Identify whether the failure is schema/data, config, secret/IAM, or routing.
2. Record exact errors and request/trace IDs.
3. Determine what data or side effects the new release wrote.
4. Check migration history and current schema.
5. Check config revisions, key/types, and endpoints.
6. Check secret references/versions/statuses without exposing values.
7. Determine whether the old binary can run against current state.

### Phase C — Selecting a Recovery Path

1. If binary-only defect and all dependencies are compatible: application/traffic rollback.
2. If wrong config: create a validated recovery config revision.
3. If old credential revoked: reissue/rotate and update identity/references.
4. If additive schema: old build may work after compatibility tests.
5. If incompatible schema/data: forward-fix, adapter, or data repair.
6. If restore is required: define RPO/RTO, writer isolation, and replay plan.

### Phase D — Verify and Resume

1. Test on staging/clone with matching schema and config.
2. Verify identity/permissions and dependency connections.
3. Run smoke tests and safe business transactions.
4. Reconcile data and side effects.
5. Shift traffic incrementally.
6. Monitor errors, latency, queue age, retries, and business outcomes.
7. Record recovery revision and audit trail.

## 17. Decision Examples Across Three Blockers

| Blocker | Evidence | Recovery Action | What Not to Do |
| --- | --- | --- | --- |
| Schema | Old binary fails on enum `READY_FOR_PICKUP` | Forward-fix parser or adapter; preserve compatible schema | Force-map enum to another status |
| Config | Old revision points to decommissioned endpoint | Create recovery config revision with active endpoint | Restore old config verbatim |
| Secret | Old credential revoked | Issue new credential, update reference, reload connection pools | Re-enable revoked credential |
| Schema + config | New column and old endpoint gone | Compatibility hotfix + recovery config | Only run Deployment `rollout undo` |
| Config + secret | Old config points to revoked secret version | Keep valid settings, create new reference | Put secret values in YAML |
| All three | Old binary cannot read state, wrong config, and revoked credential | Contain, forward-fix/adapter, recovery config, and new credential | Blind route-back or restore without replay plan |

## 18. Practice Exercise: Rollback After Database Migration

### Context

Release `orders-api` v3.2:

- Added enum `READY_FOR_PICKUP`.
- Began writing the new value on some orders.
- Changed config from `ORDERS_DB_URL` to `ORDERS_PRIMARY_URL`.
- Rotated database credentials; the old credential was revoked.

Post-release, API error rate rises. The team wants to revert to v3.1.

### Tasks

1. Explain why `kubectl rollout undo` may fail to restore service.
2. Identify which data makes v3.1 incompatible.
3. How should old config and old secrets be handled?
4. Choose between forward-fix and data restore.
5. List gates required before routing traffic to the recovered backend.

### Solution Hints

`rollout undo` only reverts the Pod template to image v3.1. v3.1 may fail to parse `READY_FOR_PICKUP`, old config uses an obsolete key/endpoint, and the old credential is revoked. Do not re-enable the old credential. First pause candidate traffic and determine how many orders carry the new state.

Prefer a forward-fix or adapter enabling the app to handle the new enum with a new config revision pointing to active credentials. Only consider route-back if you can prove no new state was written or v3.1 includes a compatibility adapter. Data restore is used only upon deciding to accept/reconcile transactions after the recovery point with a replay plan. Prior to cutover, verify DB connections, reads/writes, state transitions, idempotency, queue backlogs, business transactions, and auditing.

## 19. Practice Exercise: Compromised Credential During Rollback

### Context

A new release switches authentication to credential version 12. During the incident, the security team determines credential version 11 was leaked and revokes it. An operator wants to restore the pre-release config revision, which references version 11.

### Tasks

1. Is it permissible to re-enable version 11 to roll back?
2. How do you restore the old application while preserving the revocation?
3. How should connection pools and un-reloaded replicas be handled?
4. What evidence proves the new credential is in effect?

### Solution Hints

Do not re-enable version 11. Keep the revocation and treat it as a security incident. Issue a new credential from the secret manager, create a recovery config revision preserving old app settings while referencing the newly active credential. Roll out/reload all replicas, close old connection pools gracefully, and verify database audit logs confirm the new identity/credential is used. Check all regions/workers/cronjobs and revoke old sessions. Only then shift traffic back to the old binary if schema and event state are also compatible.

## 20. Checklist Before Confirming Rollback Success

### Application and Schema

- [ ] Target binary can read current schema/state.
- [ ] Enums, fields, constraints, and event contracts are compatible.
- [ ] Migrations are reversible or forward-fix/adapter is in place.
- [ ] No unplanned data loss occurred.
- [ ] Queue/stream backlogs and checkpoints are handled.

### Configuration

- [ ] Config revision verified key by key.
- [ ] Endpoints, regions, TLS, and feature flags remain valid.
- [ ] Config schema is compatible with target binary.
- [ ] Recovery config revision is saved and audited.

### Secrets and Identity

- [ ] No revoked/compromised credentials reinstated.
- [ ] Secret references point to active versions.
- [ ] Runtime identity holds proper permissions.
- [ ] All replicas/workers/regions reloaded credentials.
- [ ] Old connection pools/sessions handled.
- [ ] Secret values do not appear in logs, manifests, or tickets.

### Traffic and Business

- [ ] Routes/selectors/aliases point to verified backends.
- [ ] Readiness, dependency health, and smoke tests pass.
- [ ] Business transactions and state transitions are accurate.
- [ ] Idempotency/reconciliation prevents duplicate side effects.
- [ ] Queue age/retries/DLQ and data integrity pass.
- [ ] Rollback window and monitoring owner are assigned.

### Audit and Recovery

- [ ] Save release ID, image digest, schema version, and config revision.
- [ ] Record secret reference/version metadata without recording secret values.
- [ ] Record rationale for choosing rollback/forward-fix/restore.
- [ ] Backup/PITR and replay plans have evidence.
- [ ] Incident timeline and decisions are stored.

## Key Takeaways

Rolling back an application does not mean rolling back the entire system. An old binary runs safely only when schemas/data, configs, secrets, IAM, event contracts, and downstream systems remain compatible. When rollback fails, halt promotion, preserve data and evidence, classify blockers, and choose forward-fix, adapters, recovery configs, credential reissuance, or controlled data restores.

Never reinstate revoked or compromised credentials. Never run destructive down migrations or snapshot restores merely because an old image fails to boot. Inspect newly written data, event backlogs, side effects, and target version readability. Route traffic only after health, compatibility, and business gates pass; record recovery revisions, audits, and remaining rollback limits.
