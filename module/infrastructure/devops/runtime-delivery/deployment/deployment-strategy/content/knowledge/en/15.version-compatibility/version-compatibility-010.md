# Identifying Changes That Cannot Be Rolled Back Simply by Swapping Artifacts

Application rollback is commonly understood as reverting an image, package, or binary to a previous version. That restores only the running code. If the new release altered schemas, transformed data in a lossy way, emitted messages, collected payments, sent notifications, or deleted shared resources, reverting the artifact to an old version does not undo those effects.

This lesson belongs to the **Version Compatibility** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. It helps learners identify changes that cannot be reversed simply by changing the application version, evaluate post-release state compatibility, choose among code rollback, roll-forward, compensating migrations, or data restoration, and prepare runbooks before releasing on Kubernetes or cloud platforms.

## 1. Artifact Rollback and State Rollback Are Two Different Things

An **Artifact** is the deployable software unit, such as a container image, package, or binary. **State** is everything the system has created or modified while running: database data, files/objects, messages, caches, sessions, keys, infrastructure configuration, and state in external systems.

When rolling back an artifact, the orchestrator can start the old image again. Yet state may have moved forward and may no longer fit the old code.

```text
Before release
  Artifact v1  +  Schema/Data S1
       |
       v
Deploy v2 and run migrations / new transactions
       |
       v
  Artifact v2  +  Schema/Data S2 + Side effects
       |
       v
Roll back image to v1
       |
       v
  Artifact v1  +  Schema/Data S2 + Existing side effects
       |
       v
  v1 may fail to read S2 or cannot undo side effects
```

For example, `checkout-api:v2` changes the `amount` column from VND (đồng) to minor units (cents) and writes data in the new format. Simply rolling back to `v1` causes old code to misread amounts even though the image returned to the exact prior digest. Similarly, if `v2` already sent a charge request to a payment provider, running `v1` again does not cancel that transaction.

Therefore, every release must evaluate at least two separate questions:

1. Can the running code be reverted to the previous artifact?
2. Once old code starts back up, are the data and connected systems still in a state that old code can understand and handle safely?

If the second answer is no, artifact rollback alone is not a complete recovery plan.

## 2. Categories of Changes Not Reversible by Artifact Rollback

| Change Category | Examples | Why Swapping Images Is Not Enough | Recovery Approaches to Consider |
| --- | --- | --- | --- |
| Destructive database schema | Drop/rename columns, narrow types, drop tables | Old code references structures that no longer exist | Expand–migrate–contract, retain old structures, restore, or roll-forward |
| Lossy data transformation | Rounding numbers, merging records, normalizing away source values | Original values cannot be reconstructed from new data | Keep original data, mapping/reversal logs, backups, or compensating migrations |
| External side effects | Charging cards, sending emails, creating shipments, webhooks | External systems already executed the action | Idempotency, reconciliation, and compensating actions |
| Emitted messages/events | New events processed by consumers, jobs already run | Queue and consumer state advanced; effects may already exist | Event versioning, controlled replay, compensation, or roll-forward |
| Key/credential changes | Revoking old keys, changing token formats, rotating certificates | Old artifacts may fail to verify or decrypt current data | Overlap windows, retaining old keys for reads, re-encrypt/rotation procedures |
| Files/objects/storage | Deleting objects, changing file formats, altering encryption metadata | Old artifacts cannot recover deleted objects or read new formats | Versioning, snapshots, immutable backups, and reversible migrations |
| Shared infrastructure | Deleting volumes, changing DNS, firewalls, or IAM policies | Cloud/cluster state changed outside the image | IaC rollback, snapshot/restore, and convergence plans |
| Long-lived business state | Confirmed orders, refunds, advanced workflow steps | Business workflow already progressed to a new state | Sagas/compensation, manual handling, or roll-forward |

A single change can span multiple categories. For example, a migration updates a schema and emits an event to an accounting system; restoring the database does not retract the event already processed by consumers.

## 3. Destructive Database Schema Changes

Schema migrations are a common reason code rollbacks turn dangerous. Certain DDL operations remove structures or destroy the ability to read data in the old format.

High-risk examples:

- `DROP COLUMN` or `DROP TABLE` while old application versions still use them.
- Renaming a column directly instead of adding a new column and migrating consumers gradually.
- Narrowing data types or precision so current values no longer fit.
- Changing nullable to `NOT NULL` while old rows contain nulls or old code omits the field.
- Altering enum/check constraints so values still written by old versions are rejected.
- Dropping indexes, partitions, or constraints relied upon by active queries/transactions.
- Changing primary keys or relationships so old mappings break.

Illustrative destructive migration:

```sql
-- Risk: old application version still reads shipping_address
ALTER TABLE orders
  DROP COLUMN shipping_address;

-- Risk: data may exceed new precision or be rounded
ALTER TABLE orders
  ALTER COLUMN total_amount TYPE INTEGER;
```

These statements are illustrative; exact behavior depends on the database engine and data types. Some DDLs lock tables or rewrite rows; check engine documentation, table sizes, transaction semantics, and online migration capabilities.

### Use Expand–Migrate–Contract

Instead of changing structures all at once, split into three stages so old and new versions coexist during the transition window.

**Expand:** add new structures compatibly. For example, add `delivery_address` while keeping `shipping_address`; deploy applications able to read both or write per a defined rule.

```sql
ALTER TABLE orders
  ADD COLUMN delivery_address TEXT;
```

**Migrate:** backfill data and move applications and consumers to the new structure. Temporary dual-writing may be used, provided there is a canonical source of truth, a rule for reconciling divergent values, and progress metrics. Validate data in batches and avoid prolonged table locks.

**Contract:** drop old structures only after all application versions, workers, reports, jobs, integrations, and support workflows stop using them. Contract should be a separate release after an appropriate rollback window.

```text
Release A: EXPAND
  add new column, keep old column
       |
       v
Release B: MIGRATE
  backfill + compatible read/write + migrate consumers
       |
       v
Observe and verify zero remaining use of old structure
       |
       v
Release C: CONTRACT
  drop old column after rollback window closes
```

Core rule: as long as code rollback might be needed, the schema must retain enough structure for the old version to work, or a rehearsed state-recovery plan must exist. Never run a contract migration at the same time as initial promotion before proving every consumer has migrated.

## 4. Lossy Data Transformations

A migration can keep the same row count while still losing information. Examples include:

- Rounding monetary amounts from higher precision to lower precision.
- Merging multiple records into one and discarding source relationships.
- Normalizing addresses or names in ways that lose the original string.
- Converting timezones without preserving source offsets or timezones.
- Re-encrypting data and destroying the old key before verification.
- Mapping business states in a many-to-one transformation.
- Overwriting old data with newly computed results without keeping prior values.

For instance, values `12.345`, `12.346`, and `12.349` all become `12.35` when rounded to two decimals. From `12.35`, you cannot tell which original value produced it. If rollback requires exact restoration, preserve the original data or change history before transforming.

Before a data migration, determine:

1. Which fields will be modified or removed?
2. Is the transformation one-to-one, or can multiple source values map to one target value?
3. Are raw values, source snapshots, or reverse mappings preserved?
4. Can the migration be re-run safely and idempotently?
5. If the migration stops mid-way, can it resume from a checkpoint?
6. How will row counts, totals, and business invariants be reconciled?

Having a "down migration script" does not automatically mean reversible. A down script is safe only if the source information needed to restore remains intact and no new writes broke the mapping between source and target data.

## 5. External Side Effects Do Not Vanish on Rollback

Applications may call external systems to execute actions that cannot be undone by running an old image:

- Payment providers already charged or refunded a card.
- Emails/SMS/push notifications were sent.
- Shipping carriers created shipments or printed labels.
- Webhooks were delivered to partners and already processed.
- Accounting systems recorded transactions.
- Users received permissions, coupons, or promotions.
- External services provisioned resources or triggered workflows.

These actions must be treated as distributed transactions. Some can be offset by inverse actions, such as issuing a refund for a charge; yet compensation does not erase the fact that the charge occurred, and may incur fees or customer notifications. A sent email cannot be "recalled" from the recipient's inbox.

### Designing to Reduce Risk

- **Idempotency keys:** retrying an operation never creates duplicate transactions. Keys must be business-stable and supported by the provider.
- **Transactional outbox:** write business state and outgoing events in the same transaction; a publisher dispatches events with controlled retries.
- **Inbox/deduplication:** consumers track processed events to avoid applying side effects multiple times.
- **Saga/compensation:** define compensating actions for each step and document cases that cannot be fully compensated.
- **Feature flags / kill switches:** stop generating new side effects when bugs appear; do not mistake this for undoing past side effects.
- **Reconciliation:** reconcile internal state with payment, shipping, accounting, or partner systems after an incident.

Never automatically trigger refunds or order cancellations solely because a release rolled back. Compensation must follow actual state, business rules, and required approvals; improper compensation creates another severe side effect.

## 6. Already-Processed Messages, Events, and Background Jobs

Rolling back a producer service does not retract published messages. Rolling back a consumer does not undo work already completed by the new consumer version.

Example:

1. `orders-service:v2` emits `OrderConfirmedV2`.
2. New consumers receive the event, update inventory, and send notifications.
3. The release rolls back to `orders-service:v1`.
4. Processed events and their inventory/notification impacts still persist.

Key design practices:

- Version event schemas and keep consumers compatible with old and new events.
- Use a schema registry or contract validation where appropriate.
- Implement idempotency/deduplication in consumers.
- Define retries, dead-letter queues, replays, and event ordering.
- Support pausing consumers or routing malformed payloads to quarantine.
- Record correlation IDs, event IDs, producer releases, and consumer releases for investigation.
- For long-running jobs, support checkpoints, safe retries, or compensation.

Do not purge messages from queues as a rollback shortcut without evaluating business data loss. Event replays can repeat side effects; verify consumers are idempotent and test replays in isolated environments first.

## 7. Key, Certificate, and Encryption Format Changes

Key rotation and credential changes can prevent old artifacts from reading data or authenticating with dependencies.

Risky examples:

- Encrypting data with a new key and deleting the old key before all data is re-encrypted.
- Revoking a signing key while valid tokens issued by the old version still need verification.
- Changing certificates or CA bundles before some old clients trust the new chain.
- Rotating database passwords/credentials and restarting only a subset of replicas, leaving inconsistent connectivity.
- Changing token/session formats so old versions fail to parse them.

Safe procedures typically use an overlap phase:

1. Release consumers capable of reading/verifying both old and new keys or formats.
2. Add the new key to the key ring / trust store while retaining the old key.
3. Gradually switch writers/signers to the new key.
4. Re-encrypt data or let old tokens expire as planned.
5. Measure whether any data/tokens still require the old key.
6. Revoke the old key only after confirming zero dependent consumers and ensuring a recovery plan exists.

Never store secrets or private keys in manifests, logs, or release reports. Back up keys through dedicated key management procedures; application/database backups do not substitute for recovering lost encryption keys.

## 8. Files, Object Storage, and Stateful Infrastructure

Changes outside container images can also be irreversible:

- Deleting objects or buckets without versioning or retention locks.
- Overwriting files with a new format without retaining originals.
- Deleting PersistentVolumeClaims or data volumes.
- Changing encryption metadata or lifecycle policies so objects become inaccessible.
- Changing DNS, firewalls, IAM, or routing so old clients lose connectivity.
- Deleting cloud resources shared with other services.

Before applying IaC or cleaning up resources, verify owners, dependencies, data retention, and destroy operations. For storage, verify snapshots, object versioning, backup consistency, and the ability to restore to an isolated location. In Kubernetes, understand the `reclaimPolicy` of StorageClasses/PVs; deleting a PVC can delete the underlying volume depending on configuration.

Never treat `kubectl rollout undo` as a recovery mechanism for PVCs, databases, shared ConfigMaps, secret rotations, or deleted cloud resources. Those components have separate lifecycles and recovery workflows.

## 9. Classifying Reversibility Before Release

Before releasing, list every change and classify its recoverability.

| Classification | Characteristics | Example | Required Plan |
| --- | --- | --- | --- |
| **Reversible** | Can revert to prior state via deterministic action without data loss | Shifting routes back to old backend while data remains compatible | Rollback commands, convergence checks, and confirmation metrics |
| **Conditionally reversible** | Reversible if conditions/backups/mappings remain intact | Schema change keeping old columns; conversion with mapping table | Reversal conditions, deadlines, approvers, and tests |
| **Compensatable** | Past events cannot be erased, yet counter-actions exist | Refunds, shipment cancellations, adjustment events | Compensation rules, idempotency, and reconciliation |
| **Irreversible** | Original information or impact cannot be accurately restored | Sent emails, lost unique keys, unbacked deletions | Risk acceptance, blast-radius reduction, deferral, or redesign |

Do not mark a change "reversible" merely because a down migration or backup exists. Verify backups are complete, consistent, accessible, and restorable within RTO; verify down migrations can handle data written afterward; verify partners support compensation.

### Decision Questions

Before approving a release, answer:

1. Can the old version run against the post-migration schema and data?
2. Which data will be deleted, merged, rounded, or re-encrypted?
3. Will external side effects or messages be emitted and processed?
4. If reverting is needed, must you revert routes, schemas, data, keys, or external systems?
5. Is compensation possible, or is roll-forward the only option?
6. Do backup/restore capabilities meet RPO and RTO, and when was restore last tested?
7. Who is authorized to decide rollback, restore, or compensation?

Without clear answers and evidence for all applicable items, the release lacks an adequate recovery plan.

## 10. Choosing Rollback, Roll-Forward, Compensation, or Restore

Not every incident calls for rolling back data. Pick a strategy based on change type, newly generated data, and compatibility.

| Strategy | When Appropriate | Limitations |
| --- | --- | --- |
| **Artifact rollback** | New code is buggy and state remains compatible with old version | Does not revert migrations, messages, or side effects |
| **Route rollback** | Candidate fails while old backend runs and state is compatible | Existing connections may linger; already-written data persists |
| **Roll-forward fix** | State has moved forward and old version cannot read it safely | Requires shipping a compatible fix; may not restore instantly |
| **Reverse migration** | Transformation is lossless and invertible without losing source data | May lock tables or be unsafe once new writes occur |
| **Compensating transaction** | Side effect has a valid inverse business action | Does not erase history; may incur fees or require approval |
| **Point-in-time restore** | Data is corrupted and must return to an earlier timestamp | Loses valid writes after the restore point; requires reconciliation and controlled cutover |
| **Backup restore** | Widespread data corruption or resource recovery | RTO can be long; backups may omit some dependencies/secrets |

### Decision Examples

- Release changes only display logic without writing new data: artifact rollback usually suffices.
- Release adds a new column while retaining the old column and both versions are compatible: code rollback can be safe.
- Release dropped the old column and wrote new data to the new column: roll-forward or data restore/migration may be needed; swapping images is insufficient.
- Release sent duplicate emails: emails cannot be recalled; stop further sends and handle customer impact per business rules.
- Release charged wrong amounts: halt new side effects, reconcile with provider, issue refunds/adjustments per business process; do not only roll back the image.

## 11. Backups, Point-in-Time Recovery, and Restore Verification

Backups are a valid recovery option only when data and dependencies can be restored accurately within acceptable time. An untested backup does not prove recoverability.

Before a risky migration release, verify:

- Do backups/snapshots cover required databases, objects, configs, and metadata?
- Are backups transactionally consistent across connected systems?
- Is point-in-time recovery (PITR) available to a timestamp prior to the migration?
- Do restore and verification times meet RTO?
- Does potential data loss stay within RPO?
- Are keys, certificates, secrets, and access rights available for decryption/restoration?
- Does an isolated environment exist to restore and reconcile before switching traffic?
- Who chooses the recovery timestamp and handles valid transactions created after that timestamp?

### PITR Is Not a Lossless Undo Button

If you restore a database to 10:00 to undo a broken migration at 10:15, valid transactions between 10:00 and 10:15 disappear from the restored database. You must extract, replay, or reconcile those transactions from logs, events, or other sources before bringing the restored database back into service.

Restores should generally occur in a separate environment: restore to the chosen point, check consistency, reconcile transactions, verify application compatibility, and only then switch traffic. Avoid reflexively overwriting production before knowing which valid data will be lost.

## 12. Kubernetes Rollback Does Not Undo Databases or External Systems

Kubernetes Deployments store Pod template revisions. `kubectl rollout undo` reverts the Pod template to an earlier revision if rollout history is retained. It does not undo migrations, messages, payments, files, or cloud resources created by the application.

Example:

```bash
# View Deployment rollout history
kubectl rollout history deployment/checkout-api -n checkout

# Revert Pod template to the previous revision
kubectl rollout undo deployment/checkout-api -n checkout

# Monitor rollout progress
kubectl rollout status deployment/checkout-api -n checkout
```

These commands illustrate workload rollback only. Before running them in production, confirm target revision, image digest, config, readiness, and compatibility with current state. Under GitOps, direct cluster changes may be overwritten by the reconciler; update desired state in the Git repository per workflow.

A full recovery may require multiple coordinated actions:

1. Stop expanding traffic and halt creation of new side effects.
2. Shift routes back to a stable backend if that backend is compatible.
3. Roll back images/configs if data permits.
4. Pause or quarantine workers/consumers processing bad messages.
5. Reconcile data and external systems.
6. Run compensating migrations or roll-forward if state is incompatible with old code.
7. Restore the database only with an RPO/RTO decision and transaction reconciliation plan.
8. Verify SLOs, data, and workflows post-recovery.

## 13. Designing Migrations for Easier Recovery

Good migrations run safely within the rollout window without requiring every service to upgrade simultaneously.

Useful practices:

- Separate schema migrations from large data migrations.
- Favor additive DDL and online migrations where supported by the engine.
- Backfill in rate-limited, checkpointed, resumable batches.
- Make migrations idempotent or clearly track completed batches.
- Retain source data when transformations may lose information.
- Record mappings/versions for migrated data.
- Measure progress and divergence rather than trusting script exit codes alone.
- Run contract migrations only after no old consumers remain and the rollback window closes.
- Test against data copies matching production scale and distribution.

### Use Dual-Write Carefully

Writing simultaneously to old and new columns/tables can ease transitions, yet risks divergence if one write fails mid-way. When dual-writing:

- Identify the canonical source of truth.
- Perform both writes inside one transaction when in the same database and atomicity can be guaranteed.
- Across two systems, use outbox/saga or reconciliation rather than assuming two writes always succeed together.
- Instrument metrics detecting mismatches and provide repair procedures.
- Define when old writes stop and criteria to remove old structures.

## 14. Preparing a Rollback Plan Before Deploying

Write the rollback plan before starting the release, especially when migrations, side effects, or infrastructure changes are involved. A minimum plan should record:

| Section | Details to Specify |
| --- | --- |
| Release identity | Image digest, commit, chart/manifest, and config version |
| State changes | Schemas, data, events, files, keys, cloud resources, and side effects |
| Compatibility | Can the old artifact read/write new state; which consumers stay on old versions? |
| Triggers | Metrics or business conditions requiring halt/rollback |
| Strategy | Artifact rollback, route rollback, roll-forward, compensation, or restore |
| Execution order | Who stops traffic, who stops workers, who handles DB and dependencies |
| Backup/recovery | Backup point, PITR, keys, RPO/RTO, and last restore test |
| Verification | Smoke tests, data reconciliation, SLOs, and traffic checks |
| Ownership | Incident commander, database owner, service owner, and approver |
| Limitations | Irreversible data/side effects and required business decisions |

Never write "rollback: deploy old image" when a release modifies databases or triggers side effects. Document exactly what state will remain afterward and who owns handling it.

## 15. Decision Workflow When a Release Failure Is Detected

An actionable handling sequence:

1. **Contain:** halt promotion, shift/reduce traffic away from the candidate, and stop new side effects.
2. **Classify:** determine whether the fault is confined to the artifact or already impacted schemas, data, events, keys, or external systems.
3. **Preserve evidence:** record release ID, logs, traces, event IDs, timestamps, and state before cleanup.
4. **Check compatibility:** confirm whether the old artifact can run against current state.
5. **Choose recovery:** code rollback, roll-forward, compensation, or restore per runbook.
6. **Execute in order:** coordinate routes, workloads, workers, data, and dependencies in sequence.
7. **Reconcile:** verify transactions, events, files, and external side effects.
8. **Verify:** run smoke tests and confirm SLOs/data correctness before restoring traffic.
9. **Record:** document irreversible impacts, recovered data, and remaining follow-up work.

During incidents causing business loss or data corruption, prioritize stopping ongoing impact and preserving evidence. Never run down migrations or restores impulsively before knowing which valid data will be impacted.

## 16. Practice Exercise: Releasing an Order-Fee Change with Data Risk

**Context:** `checkout-api:v1` stores `total_amount` in VND (đồng) and `shipping_address` as plain text. `v2` wants to move to `amount_minor_units`, add structured `delivery_address`, and emit `OrderPricedV2`. The system has legacy mobile clients, order-processing workers, a shared database, and an external payment provider.

### Part A — Classify Changes

1. List affected schemas, data, events, payment calls, notifications, caches, and clients.
2. Mark each change as reversible, conditionally reversible, compensatable, or irreversible.
3. Determine whether `v1` can read data written by `v2`.
4. Determine whether old event consumers understand `OrderPricedV2`.
5. Identify which side effects need idempotency or compensation.

### Part B — Design a Compatible Migration

1. Expand the schema by adding `amount_minor_units` and `delivery_address` while retaining old fields.
2. Release code able to read both old and new formats, keeping new behavior behind a flag OFF.
3. Backfill in batches while preserving mappings/source values needed.
4. Verify dual-writes, mismatches, precision, and totals by currency.
5. Upgrade consumers to understand the new event before producers emit broadly.

### Part C — Prepare Recovery

1. Define halt triggers: wrong order totals, payment errors, event mismatches, or SLO breaches.
2. Document how to stop creating new payments/events.
3. Verify idempotency keys and reconciliation/refund procedures.
4. Verify backup/PITR, keys, and restore into an isolated environment.
5. Rehearse artifact rollback while schemas remain compatible, and rehearse roll-forward once incompatible.

### Part D — Incident Simulation

In a practice environment, inject a controlled bug: `v2` miscalculates currency units, writes several test orders, and emits events into a test queue. Cut traffic from the failing branch, inspect what data was written, which events were processed, and which sandbox payments were called. Decide whether artifact rollback works or a compensating migration/roll-forward is needed. Reconcile orders, totals, and events after recovery.

### Results Record Sheet

| Item | Evidence to Retain |
| --- | --- |
| Artifact | Before/after image digests and rolled-back revision |
| Schema | DDL, expand/migrate/contract order, and dependent consumers |
| Data migration | Batches/checkpoints, raw values/mappings, and reconciliation results |
| Side effects | Emitted payments/events/emails/webhooks/jobs and actual states |
| Compatibility | Ability of `v1` to read new state; non-rollback conditions |
| Recovery choice | Artifact rollback, roll-forward, compensation, or restore; rationale |
| Backup | Backup/PITR timestamp, RPO/RTO, and restore test results |
| Verification | Smoke tests, transaction totals, queue lag, errors, and SLOs |
| Remaining risk | Irreversible data/impacts, owners, and follow-up actions |

## 17. Exercise Completion Criteria

Learners complete the lesson when they can:

1. Distinguish artifact rollback from state rollback.
2. Identify schema/data migrations, side effects, events, keys, and infrastructure that may be irreversible.
3. Classify changes as reversible, conditionally reversible, compensatable, or irreversible.
4. Apply expand–migrate–contract and determine when Contract is safe.
5. Explain why down migrations or `kubectl rollout undo` do not guarantee data recovery.
6. Choose among rollback, roll-forward, compensation, and PITR/backup restore.
7. Design idempotency, outbox, deduplication, and reconciliation for side effects/events.
8. Prepare a rollback plan with triggers, execution order, RPO/RTO, and owners.
9. Rehearse incidents, reconcile data, and verify the system post-recovery.

A release has a trustworthy rollback plan only when the team knows precisely which code, data, and external effects changed. Swapping artifacts is just one action in recovery; the right choice depends on state compatibility, whether data can be restored, and which business actions must be compensated or carried forward.
