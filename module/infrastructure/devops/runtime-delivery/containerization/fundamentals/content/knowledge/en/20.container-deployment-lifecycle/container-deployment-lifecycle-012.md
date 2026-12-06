# Rolling Back Images, Configuration, and Rollback Limits When Data Has Changed

In the chapter **Safe Application Deployment and Update Lifecycle**, rollback is how you revert a workload to a known-stable version when a new deployment causes errors. For containerized applications, this typically involves restoring the image, configuration, and sometimes data state. These three components have distinct lifecycles and reversibility. Reverting an image can happen quickly, yet data written by the new version to databases, volumes, message queues, or external systems can render the old application incompatible.

With **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, images package runtimes and artifacts; configurations control runtime behavior; volumes and stateful services persist data across container lifecycles. Consequently, a rollback plan must track the exact image digest, config revision, executed migrations, written data formats, and emitted side effects. Once data has changed in ways the old version cannot read, rolling back the image alone can worsen outages or cause data loss. Operators must decide between rolling back the application, rolling forward with a compatible patch, or restoring data under a separate recovery plan.

## 1. What is rollback and which components does it restore?

Rollback is the process of returning a system to a previously defined deployment state, usually to restore service after a faulty release. With containers, deployment state is much more than an image tag.

A release normally encompasses:

- Image artifact and digest.
- Runtime configuration, environment variables, and config files.
- Secret references or secret versions.
- Database schemas and applied migrations.
- Data in volumes or object storage.
- Pending queue messages and event formats.
- Feature flags and toggle states.
- Networks, ports, mounts, resource limits, and security options.
- Deployment manifests, Compose files, or orchestrator specs.

Rollback can target individual parts or the entire release. Never assume every component can be reverted simultaneously with a single command.

### 1.1. Distinguishing image, configuration, and data rollbacks

| Scope | What is restored | Primary risk |
|---|---|---|
| Image rollback | Binary, runtime, and dependencies inside image | Old image may be incompatible with new schema or data |
| Config rollback | Environment variables, config files, feature flags, resource settings | Old values may mismatch current image or system state |
| Data rollback | Databases, volumes, objects, or event states | Can lose valid transactions written after backup/snapshot point |
| Infrastructure rollback | Networks, mounts, resource limits, policies | Can affect other workloads or re-expose weak settings |
| Release rollback | Combination of image, config, and deployment manifest | Does not automatically undo external side effects |

For example, API version 2.0 adds a new database column and begins writing to it. Later a request-handling bug surfaces and the team wants to revert to API 1.9. If API 1.9 only reads old columns and the schema still retains them, application rollback can be safe. If the migration dropped or renamed columns API 1.9 requires, the old image will fail to start or process data.

### 1.2. Application rollback does not equal data rollback

Images and configurations are managed as versioned artifacts, making old versions straightforward to redeploy. Data is accumulated state created by users and systems; turning data backward can erase legitimate transactions.

A crucial principle is separating two decisions:

1. Can the old image/config run cleanly against the current schema and data?
2. Must data be restored to a point prior to the incident?

Many incidents require only rolling back the image or configuration. Database restoration should only be considered when data is corrupted, lost, or unfixable moving forward. Restoring a database to an old snapshot discards valid transactions recorded after that snapshot.

## 2. Prerequisites before rolling back

Rollback is safe only when both current state and target state are known. Before executing, verify:

- The currently running version and target revert version.
- That the old image digest still exists in the registry or a trusted cache.
- That the old config revision is stored and retrievable.
- That old secret versions remain valid, unrevoked, and unexpired.
- Whether the current schema is compatible with the old binary.
- Which format new data was written in.
- Whether any destructive migration ran.
- Whether queues, events, caches, and external systems already received new data.
- Whether backups/snapshots exist and passed restore tests.
- Whether sufficient disk space, time, and permissions exist for fallback options.
- Success criteria, stop conditions, and a secondary rollback plan.

### 2.1. Identifying the target release

Never just say "go back to the previous version." Document explicitly:

~~~text
Current release:
- Application: catalog-api 2.8.1
- Image digest: sha256:<digest-current>
- Config revision: catalog-config-v42
- Database migration: 2026_12_add_display_name

Target release:
- Application: catalog-api 2.7.4
- Image digest: sha256:<digest-previous>
- Config revision: catalog-config-v39
- Schema compatibility: verified against current migrations
~~~

Digests and revisions in this example are placeholders. During a real incident, pull values from the registry, deployment records, and config management systems—never invent placeholder values.

### 2.2. Assessing impact scope

A bug might affect only one endpoint, replica, region, or the whole service. Before rolling back, determine:

- Can the rollout simply be paused while healthy old replicas remain?
- What percentage of traffic has the new version served?
- Are any requests or jobs mid-flight?
- Are consumers actively reading messages in the new schema?
- Did a batch job bulk-update records?
- Have external clients started sending new payloads?

If only a small slice of the workload is impacted, pausing the rollout or shifting traffic back to compatible old replicas may suffice—provided old replicas can read any data written by the new version.

### 2.3. Preserving current state and evidence

Before altering anything:

- Record image digests, config revisions, and deployment timestamps.
- Save container IDs, statuses, restart counts, exit codes, and logs.
- Record migration history and schema state.
- Save metrics, events, and error rates.
- Record queue offsets or watermarks if relevant.
- Save snapshot/backup metadata and creation timestamps.
- Identify any in-flight operations.

Do not delete old containers, volumes, or images before collecting essential evidence. Recreating containers erases parts of runtime state and per-instance counters.

## 3. Distinguishing rollback and roll-forward

Rollback moves one or more components back to an earlier version. Roll-forward fixes bugs using a newer version while keeping accumulated data intact.

| Approach | When suitable | Key considerations |
|---|---|---|
| Image rollback | New binary has bugs and old binary fits current schema/data | Verify image digest and schema compatibility |
| Config rollback | Bug caused by new config values or feature flags | Confirm old config fits the current image |
| Roll-forward | Schema/data advanced to a state the old binary cannot support | Requires a fast patch compatible with current data |
| Data restore | Data is corrupted or must revert to an earlier checkpoint | Risk losing transactions after restore point |
| Traffic switch | Old pool still running and compatible; quick traffic recovery needed | Must keep data and side effects consistent across pools |

### 3.1. When to roll back the image

Image rollback is appropriate when:

- The bug resides in the new release's binary or dependencies.
- The prior image was already verified stable.
- The schema retains all columns, indexes, and contracts the old binary expects.
- New data remains readable by the old version.
- New events or messages stay compatible with old consumers.
- The target config runs cleanly with the old image.

If any compatibility point is uncertain, test in staging or against a data copy before reintroducing the old image to production.

### 3.2. When to roll forward

Roll-forward is generally preferable when:

- A migration dropped or renamed fields needed by the old binary.
- New data exists exclusively in the new format.
- New messages were published that old consumers cannot parse.
- Irreversible side effects occurred in external systems.
- The new version wrote valid data that a restore would wipe out.
- A small patch resolves the bug without reversing data state.

Rolling forward does not mean leaving the broken release running. Ship a hotfix from a compatible branch, fix the broken behavior, and preserve the current schema and data.

### 3.3. When data restoration is needed

Data restoration should only happen with clear justification, such as:

- Mass corrupted writes.
- Migrations accidentally deleting or mangling data.
- Deletions unrecoverable via application logic.
- Need to return to a consistent point before corruption began.

Before restoring, confirm RPO (acceptable data loss) and RTO (target recovery time), when corruption started, backup sources, log replay capability, and how post-checkpoint transactions will be reconciled.

## 4. Compatibility between old images and new data

Rollback feasibility hinges on data contracts between applications and stateful systems. Evaluate not only database schemas, but also file formats, events, caches, and volume-shared data.

### 4.1. Backward and forward compatibility

- **Backward compatibility:** the new version can read data or schemas created by the old version.
- **Forward compatibility:** the old version can continue reading or safely ignoring data created under the new version's conventions.
- **Schema compatibility:** data structures and constraints permit coexisting application versions within expected bounds.
- **Protocol compatibility:** both communicating parties understand each other's request/response or message formats.

In rolling deployments, old and new versions coexist temporarily. Data changes must be designed so neither version breaks the other during transition.

### 4.2. Additive changes are usually easier to roll back

Additive updates generally preserve compatibility better:

- Adding nullable columns.
- Adding new tables not yet required by every version.
- Adding optional fields to APIs or events.
- Adding indexes without altering query semantics.
- Adding config keys with safe defaults.

However, additive is not automatically safe. Adding a NOT NULL column without a default can break old binary inserts. Adding new event fields can break old consumers if parsers fail on unknown fields.

### 4.3. Defer destructive changes

Operations that can break compatibility:

- Dropping columns or tables.
- Renaming columns without keeping compatible aliases or views.
- Irreversible data-type conversions.
- Tightening constraints so old data turns invalid.
- Changing unit meanings or encodings.
- Removing enum values still used by old binaries.
- Changing file formats on volumes.
- Changing message schemas in ways old consumers fail to parse.

Defer these operations until the rollback window closes and no old version still reads old data.

## 5. Expand-contract pattern for safe migrations

Expand-contract breaks incompatible migrations into small phases so old and new versions function together through transition.

Suppose a database has a full_name column. The new version wants display_name.

### 5.1. Expand phase

Add the new field while keeping the old field:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

During this phase:

- The old column remains.
- The new column does not break old inserts.
- Old app versions continue reading/writing full_name.
- New app versions can fall back to reading full_name.

Verify whether the DDL locks tables or impacts performance based on database engine and table size. Even additive statements can lock or add load.

### 5.2. Dual-write or data sync phase

The new app can write both columns during transition:

~~~sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
~~~

Then the app syncs full_name and display_name within the same transaction if semantics allow. Define the source of truth, conflict handling, and retry logic so the two columns never drift.

Dual-writing introduces risk if one write succeeds and another fails, or with multiple writers. Use single-database transactions when supported; when syncing via events or jobs, enforce idempotency and monitor backlogs.

### 5.3. Switch reads phase

Once data is backfilled and verified, the new version switches reads to display_name. Keep full_name intact so the old binary can still roll back while allowed.

During this phase, monitor:

- Rows where display_name remains NULL.
- Rows where the two columns disagree.
- Which writers still update full_name.
- Which consumers/reports still read the old column.
- Query performance and needed indexes.

### 5.4. Contract phase

Only after every old instance is gone, the rollback window has closed, and no dependent consumers remain, stop writes and drop full_name:

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

This destroys compatibility with the old binary. Afterward, reverting to the old image may no longer be safe.

### 5.5. Transition diagram

~~~mermaid
flowchart TD
    A["Old schema: full_name"] --> B["Expand: add display_name"]
    B --> C["Backfill and dual-write"]
    C --> D["Switch reads to display_name"]
    D --> E["Monitor, close rollback window"]
    E --> F["Contract: deprecate and drop full_name"]
    D --> G["App rollback feasible while full_name exists"]
    F --> H["Rollback to old binary may no longer be viable"]
~~~

The decision boundary is not how long the new release has been running, but whether data and schema have crossed the compatibility boundary.

## 6. Classifying migrations by reversibility

Not all migrations carry equal risk.

| Change type | Example | Rollback viability |
|---|---|---|
| Additive, optional | Add nullable column | Usually safe to roll back app while keeping schema |
| Additive, with defaults/constraints | Add NOT NULL column or new constraint | Check old version inserts/reads |
| Backfill | Copy data to new column | Hard to reverse if old values were overwritten |
| Dual-write | Write two representations | Must define source of truth and reconcile drift |
| Rename | Rename column or file | Unsafe without compatibility aliases |
| Drop | Drop column, table, or field | Usually cannot roll back app if old binary needs that data |
| Transform | Change units, encoding, or semantics | Information loss risk on reverse transform |
| External side effect | Charge payment, send email, fire webhook | Cannot "undo" via database restore alone |

Before migrating, document change type, affected data, verification method, and recovery path. A migration can succeed cleanly yet still destroy backward compatibility with the old version.

## 7. Volume data and file formats

Containers often write to named volumes or bind mounts. Image rollback does not automatically restore volume contents.

Example:

~~~text
Image 2.0:
- reads index file format v2
- writes checkpoint format v2

Volume:
- /var/lib/app/index.db
- /var/lib/app/checkpoints/
~~~

Once app 2.0 upgrades the index file to format v2, app 1.9 may understand only format v1. Reverting the image to 1.9 against the existing volume can fail when opening data files.

### 7.1. Recording data format versions

Stateful applications should identify their data format versions:

- Schema version in the database.
- Metadata version in files.
- Manifest or marker inside volumes.
- Index, checkpoint, or WAL versions.
- Event schema versions in messages.
- Object metadata versions.

At startup, apps should validate the version and fail fast with a clear error if data is incompatible—far better than silently overwriting or corrupting files.

### 7.2. Never mount new volumes onto old data unchecked

Creating a new volume does not erase old data, yet pointing an app at a new volume starts it with empty or missing data. Conversely, attaching a volume upgraded by a new version to an old image can cause format errors.

Before swapping mounts:

- Verify volume source and destination.
- Record filesystem and ownership.
- Check data format version.
- Confirm whether the old app can read the data.
- Verify backups or snapshots.
- Test against a volume clone if needed.

### 7.3. Never edit data files manually to force a rollback

Never hex-edit files, delete markers, or spoof version metadata just to make an old binary start. If formats changed, use a semantically aware reverse migration, official app tools, or backup restoration.

Changing a version marker does not transform new-format data back into old-format data.

## 8. Message queues, events, and external data

Databases are not the only state stores. Apps publish messages, call webhooks, write object storage, update search indexes, and invoke payment gateways.

### 8.1. Already-published event schemas

If the new version published events with new fields or semantics, old consumers may choke on them. Before rolling back producers or consumers, check:

- How long have new messages sat in the queue?
- Do old consumers ignore unknown fields?
- Is there versioning or a schema registry?
- Can a consumer supporting both schemas run?
- Should new messages route to a new consumer?

Never purge a queue to clear errors unless a plan covers handling those messages and corresponding data.

### 8.2. Irreversible side effects

A settled payment, sent email, or delivered webhook to an external system cannot be recalled by restoring a database. Rolling back internal data without handling external side effects leaves systems out of sync.

Use idempotency keys, transactional outboxes, reconciliation, and compensating actions per business design. A compensating action is a new business operation offsetting an earlier action—not erasing historical trails.

### 8.3. Caches and search indexes

Caches may hold new representations; search indexes may have reindexed under new schemas. Before rolling back, confirm whether caches/indexes can be cleared and rebuilt from authoritative sources.

Do not flush caches indiscriminately in every scenario. Cache invalidation can trigger massive load spikes or stampedes. Plan warm-up and load throttling post-recovery.

## 9. Backups, snapshots, and point-in-time recovery

A backup is a data copy stored for recovery when live data is lost or corrupted. A snapshot captures state at a point in time via storage/database mechanisms. Point-in-time recovery (PITR) combines backups with transaction or change logs to restore to a specific timestamp if supported by the platform.

### 9.1. Snapshots are not always application-consistent

Block volume snapshots may guarantee only crash-consistent state depending on the storage system. Active databases may require WAL, transaction logs, or quiescing for consistent recovery.

Distinguish:

- **Crash-consistent:** akin to state after sudden power loss; the app/database may require recovery replay.
- **Application-consistent:** data captured while the app coordinates and flushes cleanly via supported mechanisms.
- **Database-native backup:** backup produced via database tools with dedicated metadata and restore workflows.

Never assume raw volume snapshots automatically substitute for database backups.

### 9.2. Test backups before you need them

A backup holds operational value only when restorable. Periodically verify:

- Backups complete with valid checksums/metadata.
- Backups live outside the primary failure domain.
- Retention policies and access controls exist.
- Required encryption keys are accessible.
- Restore procedures and tool versions are documented.
- Restore tests pass in an isolated environment.
- Restore duration fits RTO.
- Recovered data meets RPO.

Never treat a "backup succeeded" alert as sole proof data can be restored.

### 9.3. Choosing a PITR target

If corruption began at 14:32, you may need to restore to immediately before that timestamp. Any legitimate transactions committed after that timestamp will be missing from the restored database.

Record:

- When corruption began.
- When it was detected.
- The last verified-clean timestamp.
- The PITR target.
- Which transactions will be lost.
- How legitimate post-target transactions will be replayed or reconciled.
- Business sign-off regarding affected data.

PITR is not "reverting an image"; it alters data state and may require database or endpoint cutovers.

## 10. RPO, RTO, and the rollback window

Two metrics quantify recovery capability:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically expressed as a time span.
- **RTO (Recovery Time Objective):** target maximum duration to restore service.

Example:

~~~text
Target RPO: 5 minutes
Target RTO: 30 minutes
Backups: daily full, transaction logs every minute
Latest restore test: 22 minutes
~~~

Values are illustrative. RPO/RTO must match business requirements and actual system capabilities.

### 10.1. Rollback window

The rollback window is the duration during which an old release can still be restored safely. It depends on:

- When breaking migrations run.
- Dual-write or dual-read windows.
- How long queues hold old/new event schemas.
- How long old clients submit old payloads.
- Backup and snapshot retention.
- Availability of old images/configs/secrets.
- Time needed to verify new-release stability.

Once a contract migration executes—dropping old fields or irreversibly changing formats—the rollback window may close even if the new release only ran briefly.

### 10.2. Define conditions for closing the rollback window

For example:

- All old replicas are gone.
- No consumers or clients still depend on the old schema.
- New data is backfilled and verified.
- The new release cleared its observation window.
- Pre-contract backups passed restore verification.
- Accountable owners confirm old binary rollback is no longer needed.

Never close the rollback window solely because a deployment turned healthy.

## 11. Image and configuration rollback procedure

When schemas/data remain compatible with the old version, roll back apps and configs through a controlled sequence.

### 11.1. Stop the rollout

- Stop deploying more replicas of the new release.
- Preserve logs, events, metrics, and deployment metadata.
- Identify which versions currently receive traffic.
- Check whether jobs or migrations are still running.
- Prevent two versions from writing incompatible data semantics.

With canary or blue-green, shift traffic back to the old pool before replacing images across the fleet—provided the old pool can read current data state.

### 11.2. Verify the old artifact

Use the recorded image digest:

~~~text
registry.example.com/catalog/api@sha256:<previous-digest>
~~~

Digests pinpoint the exact released image content. If referencing tags like previous or stable, verify the tag still resolves to the intended artifact.

Never rebuild old source code and call it the same old image if the goal is reproducing the released artifact. Rebuilding can yield a different image due to updated base images, dependencies, or build environments.

### 11.3. Restore compatible config revision

Restore config files, environment references, and feature flags matching the target image. Check:

- Are all config keys supported by the old image?
- Do old values reference changed endpoints or secrets?
- Are old secret versions still valid?
- Are config mount paths and file permissions accurate?
- Do resource limits fit the old version?
- Did feature flags introduce new data side effects?

Never blindly revert rotated secrets if rotation occurred due to suspected compromise. Instead, ensure the old image works with the current secret version or release a compatible fix.

### 11.4. Deploy and verify

After deploying the old image/config:

- Confirm exact digest and config revision.
- Inspect container states.
- Check health and readiness.
- Run smoke tests.
- Check startup logs and error rates.
- Monitor latency, throughput, and resource metrics.
- Confirm database reads/writes remain compatible.
- Check queue consumers/producers.
- Confirm no restart loops or fresh data corruption occur.

A rollback is not complete merely because containers show Running. Business functionality and data must be verified.

## 12. Rollback example with Docker Compose

Separate a base Compose file from per-release override files to keep old configurations retrievable.

compose.yml:

~~~yaml
services:
  api:
    restart: unless-stopped
    ports:
      - "8080:8080"
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

compose.release-42.yml:

~~~yaml
services:
  api:
    image: registry.example.com/catalog/api@sha256:<digest-release-42>
    environment:
      APP_CONFIG_REVISION: "catalog-config-v42"
    volumes:
      - ./config/release-42.yml:/etc/catalog/config.yml:ro
~~~

compose.release-41.yml:

~~~yaml
services:
  api:
    image: registry.example.com/catalog/api@sha256:<digest-release-41>
    environment:
      APP_CONFIG_REVISION: "catalog-config-v41"
    volumes:
      - ./config/release-41.yml:/etc/catalog/config.yml:ro
~~~

Deploy release 42:

~~~bash
docker compose -f compose.yml -f compose.release-42.yml up -d api
~~~

If schema and data are verified compatible with release 41, roll back:

~~~bash
docker compose -f compose.yml -f compose.release-41.yml up -d api
~~~

Verify:

~~~bash
docker compose ps
docker compose logs --tail 200 api
docker inspect --format 'Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}}' <container-id>
~~~

In production, manage release files in version control or a controlled artifact store. Never overwrite old release files in place and lose retrieval history.

This example rolls back only the API service. It does not restore the database volume or reverse migrations. Always verify schema compatibility with release 41 first.

## 13. Rollback example in Kubernetes

For Kubernetes Deployments, inspect rollout history:

~~~bash
kubectl rollout history deployment/catalog-api
~~~

Roll back to the previous revision:

~~~bash
kubectl rollout undo deployment/catalog-api
~~~

Or target a specific revision:

~~~bash
kubectl rollout undo deployment/catalog-api --to-revision=12
~~~

Monitor:

~~~bash
kubectl rollout status deployment/catalog-api
kubectl get pods -l app=catalog-api
kubectl describe deployment catalog-api
~~~

Notes:

- rollout undo restores the Deployment's Pod template to the selected revision.
- It does not revert database schemas or volume data.
- Referenced ConfigMaps/Secrets may have changed or been deleted.
- Mutable image tags can point elsewhere; digests anchor exact artifacts.
- PVCs and stateful data follow independent lifecycles.
- Migration Jobs may have already completed and do not auto-reverse on Deployment rollback.

For StatefulSets, databases, or persistent-storage workloads, maintain dedicated procedures protecting data and startup ordering. Never treat rollout undo as a data restore tool.

## 14. Rolling back when data has changed

This scenario demands the utmost care. Suppose the new release wrote data under a new schema or triggered external side effects. Picking the wrong path can lose transactions or create inconsistency.

### 14.1. Classifying data change severity

| Data state | Options to consider |
|---|---|
| Added nullable column only, no new data written | Can roll back image while keeping schema |
| Dual-wrote both columns consistently | Can roll back app if old binary reads old column |
| Backfilled while keeping old column | Often safe to roll back app after verification |
| Stopped writing old column without dropping it | Must reverse-sync or re-enable dual-write before rollback |
| Dropped old column | Old binary likely fails; prefer roll-forward or planned schema/data recovery |
| Changed volume file format | Roll back only if old app reads new format or a reverse converter exists |
| Published new event schema | Check old consumers, replay, and compatibility |
| Executed external side effects | Use reconciliation/compensating actions; image rollback cannot undo side effects |

### 14.2. Never automatically restore the database alongside image rollback

If a new API release has a bug while the database remains consistent, restoring the database to an old snapshot wipes out valid records. Preserve the database and deploy a compatible app version whenever possible.

Restore only once data corruption is confirmed or returning to a consistent checkpoint is necessary—and plan how to handle transactions post-checkpoint.

### 14.3. Rolling forward once schemas are contracted

Once a schema has dropped old columns, shipping a hotfix compatible with the current schema is normally safer than forcing old binaries to run.

Example:

- Keep the new schema.
- Release image 2.0.1 fixing the startup bug.
- Maintain compatible config revisions.
- Ensure migrations do not rerun unintentionally.
- Verify data and side effects.

Never run down-migrations blindly just to match an old image without knowing whether data will be lost.

## 15. Data restoration: process and limitations

When deciding to restore data, follow an explicit procedure with clear data ownership.

### 15.1. Identify recovery sources

Sources may include:

- Database-native backups.
- Volume snapshots.
- Storage snapshots.
- PITR from transaction logs.
- Replicated data copies.
- Object storage backups.
- Replayable event or message logs.

Each source differs in consistency, retention, and restore duration. Match the source to the data type and recovery target.

### 15.2. Restore into an isolated environment first

Whenever feasible:

1. Provision a separate database or recovery volume.
2. Restore the backup/snapshot into it.
3. Run database recovery procedures.
4. Inspect schemas and integrity.
5. Verify row counts, checksums, or business invariants.
6. Run smoke tests with the target image/config.
7. Identify transactions missing after the restore checkpoint.
8. Plan replay/reconciliation.
9. Cut over only with explicit sign-off and clear criteria.

Never overwrite production data directly before validating backup sources and data-loss scope.

### 15.3. Snapshots can be inconsistent across multiple volumes

An app might split database data and transaction logs across separate volumes. Snapshotting volumes at slightly different instants produces an inconsistent dataset.

Use consistent snapshot groups or native app/database backups. When snapshotting multiple volumes, coordinate quiesce/freeze using supported tools and document limitations.

### 15.4. Accounting for data created after the restore point

Suppose a snapshot ran at 14:00, corruption occurred at 14:30, and detection happened at 15:00. Restoring to 14:00 loses legitimate transactions from 14:00 to 15:00.

Determine:

- Which transactions can replay from event logs or external sources?
- Which transactions require reconciliation with payment systems?
- Could non-idempotent replays cause duplicates?
- How will affected users be notified or supported?
- Who signs off on unrecoverable data loss?

Never promise "zero data loss" without proof from backups, logs, and replay capability.

## 16. Secrets and configuration may not roll back with images

Configuration and secrets typically follow lifecycles independent of images.

For instance, the old image still expects DB_HOST, while the new config updated endpoints, credentials, or certificates. Rolling back the image while keeping the new config can break connectivity. Reverting to the old config can be dangerous if credentials were rotated or revoked.

Before rolling back, verify:

- The config revision the old image previously ran safely with.
- Secret references/versions.
- Whether secrets are active or revoked.
- Certificates and trust chains.
- Endpoints, DNS names, and network aliases.
- Feature flags and default values.
- Config formats and parser compatibility.

### 16.1. Secret rotation

If a secret rotated due to suspected exposure, never restore the old secret merely for rollback convenience. Ensure the old image works with the new secret or ship a compatible patch.

Record versions/references—never write secret values into tickets or logs.

### 16.2. Config schema

A new config revision might add, rename, or alter keys. Old images might reject unknown keys or misread units.

Keep configurations versioned, test against target images, and avoid altering existing key semantics in the same release while rollback remains possible.

### 16.3. Feature flags

Feature flags can disable buggy features without swapping images. This serves as a fast mitigation when code stays compatible with current data.

However, toggling a flag does not undo already-written data, published messages, or external side effects. Know whether a flag gates pure logic or touches migrations and data formats.

## 17. Deployment strategies that simplify rollback

Safe rollbacks are built before release. Several strategies keep old versions available during verification.

### 17.1. Rolling update

Rolling updates replace instances in batches. Ensure old and new versions can read/write data concurrently during transition.

If the new version writes incompatible schemas as soon as the first instance launches, remaining old replicas break. Expand migrations therefore run prior to rolling out binaries relying on the new schema.

### 17.2. Blue-green deployment

Blue-green maintains two environments/pools:

- Blue: serving version.
- Green: staged and tested new version.
- Traffic shifts to green upon passing criteria.
- Traffic can revert to blue if blue remains compatible with current data and side effects.

Blue-green speeds up traffic cutover, but does not resolve database compatibility by itself. Both pools usually share a database, so schema migrations must stay compatible.

### 17.3. Canary deployment

Canary shifts only a slice of traffic to the new version. Monitor error rates, latency, resource usage, and business metrics before ramping up.

If the canary fails, halt rollout and route traffic back to the old version. However, if the canary already wrote new data, check whether that data breaks the old version.

### 17.4. Retaining old artifacts and manifests

Every release should preserve:

- Image digest.
- Rendered Compose/Kubernetes manifests.
- Config revision.
- Secret references/versions.
- Migration identifier and outcome.
- SBOM/provenance if required by policy.
- Smoke test and release metadata.

Never delete old images immediately post-deploy. Maintain retention covering rollback windows, security policies, and registry capacity.

## 18. Rollback decision workflow

Use the following decision tree:

~~~mermaid
flowchart TD
    A["New release causes incident"] --> B["Pause rollout and preserve evidence"]
    B --> C["Old image/config identifiable?"]
    C -->|No| X["Recover artifacts/configs from archive"]
    C -->|Yes| D["Current schema and data compatible with old version?"]
    D -->|Yes| E["Controlled image/config rollback"]
    D -->|No| F["Can keep schema and fix via roll-forward?"]
    F -->|Yes| G["Ship hotfix compatible with current data"]
    F -->|No| H["Assess restore/PITR and data loss"]
    H --> I["Test restore, replay, and approve cutover"]
    E --> J["Smoke tests, metrics, and business verification"]
    G --> J
    I --> J
    J --> K["Record outcome and close/reopen rollback window"]
~~~

This decision tree guides investigation. Final data restore or cutover choices must reflect database mechanics, business requirements, and organizational approvals.

### 18.1. Pause the rollout first

Upon spotting errors, prioritize containing blast radius:

- Pause rollouts or halt further deploys.
- Limit traffic hitting the faulty version where possible.
- Keep healthy instances up.
- Do not run subsequent migrations.
- Save logs, metrics, image/config identities, and timelines.

### 18.2. Verify data compatibility

Ask concrete questions:

- Can the old image read the current schema?
- Have any old columns or indexes been dropped?
- Were volume data formats upgraded?
- Are new events sitting in queues?
- Have external side effects already executed?
- Are current configs and secrets compatible?

If any question goes unanswered, never roll back blindly. Spin up a copy or test environment to verify.

### 18.3. Select the path and define stop conditions

Record the chosen approach, owner, stop conditions, and fallback recovery path. For instance, if the old image starts failing against the new schema, halt the rollback rollout and pivot to a compatible hotfix instead of widening the outage.

## 19. Rollback plans must exist before release

A safe release documents its rollback plan prior to deployment.

Short template:

~~~text
Release:
- Service:
- Image digest:
- Config revision:
- Migration ID:
- Deployment strategy:

Rollback target:
- Previous image digest:
- Previous config revision:
- Compatible schema/data range:
- Secret reference/version:
- Required runtime settings:

Data assessment:
- Migration additive or destructive:
- Data format changed:
- New records written:
- Queue/event schema changed:
- External side effects:
- Backup/snapshot reference:
- Restore test result:

Rollback procedure:
1. Pause rollout.
2. Preserve evidence.
3. Verify schema/data compatibility.
4. Restore image/config or choose roll-forward.
5. Validate health and business operations.
6. Monitor and record outcome.

Stop conditions:
- Old binary cannot read current schema.
- Restore source is not verified.
- Data loss exceeds accepted RPO.
- Required secret/config is unavailable.

Owners:
- Application:
- Database:
- Platform:
- Incident/change approver:
~~~

### 19.1. Rollback rehearsals

Never wait for a production outage to test rollback. Rehearse in staging:

- Deploy release N.
- Run planned migrations.
- Generate representative data.
- Execute image/config rollback.
- Verify data remains intact and the old app works.
- Test a contract migration scenario to confirm rollback is blocked properly.
- Time operations and verify RTO.
- Note missing steps, missing permissions, and overlooked dependencies.

Rehearsals must use synthetic or anonymized copies. Never run destructive migrations in production merely to test rollback.

## 20. Common mistakes

**Just changing the image tag back.** Old images may fail against new schemas, events, or file formats. Check data before running.

**Using latest as a rollback target.** Tags may have moved. Record and use exact artifact digests.

**Rolling back images while keeping new configs unchecked.** Config keys, secrets, endpoints, or semantics may clash. Restore matching config revisions and verify active secrets.

**Restoring the database to fix every release bug.** Risks wiping legitimate transactions. Restore only when data needs recovery and RPO/PITR are evaluated.

**Running down-migrations automatically.** Reverse migrations may fail to invert transforms or delete new data. Analyze impact and test on copies first.

**Dropping columns right after deploy.** Closes the rollback window and breaks old binaries. Defer contract until zero old consumers remain.

**Assuming volume snapshots are always consistent.** Databases may need native backups, WAL, or quiescing. Test restores and verify integrity.

**Ignoring queues and external side effects.** Published messages or processed payments do not vanish when databases restore. Plan reconciliation or compensating actions.

**Skipping data checks after rollback.** Running containers do not prove data accuracy. Check invariants and business flows.

**Failing to save pre-deploy image/config revisions.** Leaves teams guessing what state to restore. Save immutable manifests and metadata.

**Never rehearsing rollbacks.** Workflows often miss permissions, artifacts, or time budgets. Practice in staging and update runbooks.

## 21. Lab: rolling back an image while preserving data

This lab simulates two schema-compatible API versions sharing one volume to demonstrate image rollback without database restoration.

### 21.1. Prepare two image versions

Suppose two images exist:

~~~text
registry.example.com/lab/catalog-api:1.0
registry.example.com/lab/catalog-api:1.1
~~~

In real environments, record each image's digest. Never use mutable tags as sole artifact evidence.

### 21.2. Prepare persistent data

Create a lab volume:

~~~bash
docker volume create catalog-lab-data
~~~

Start the service with the volume:

~~~bash
docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.0
~~~

Write a test record via the API or app tool. Confirm data lives in the volume and survives container recreation.

### 21.3. Deploy the new image

After confirming release 1.1 is schema- and format-compatible, recreate the container with image 1.1 while keeping the volume:

~~~bash
docker rm -f catalog-lab

docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.1
~~~

In production, use version-controlled deployment manifests instead of manual commands. These commands illustrate image replacement in the lab.

### 21.4. Verify and roll back the image

If release 1.1 has a bug without altering data formats, revert to 1.0 while keeping the volume:

~~~bash
docker rm -f catalog-lab

docker run -d \
  --name catalog-lab \
  -v catalog-lab-data:/var/lib/catalog \
  registry.example.com/lab/catalog-api:1.0
~~~

Verify the test record stays readable and the old app works. If image 1.1 upgraded the data format, do not run this step until checking compatibility or preparing a reverse converter.

### 21.5. Clean up lab

~~~bash
docker rm -f catalog-lab
docker volume rm catalog-lab-data
~~~

Delete the lab volume only after confirming no data must be kept. Never use production volume names in lab exercises.

## 22. Image, config, and data rollback checklist

- [ ] Identified current release and target release.
- [ ] Recorded image digest, platform, and source revision.
- [ ] Saved config revision and secret references/versions.
- [ ] Paused rollout and preserved logs, events, and metrics.
- [ ] Identified executed migrations and schema state.
- [ ] Verified old image can read current schema.
- [ ] Checked volume data formats and metadata versions.
- [ ] Checked message queues, event schemas, and consumer compatibility.
- [ ] Identified external system side effects.
- [ ] Distinguished app/config rollback from data restoration.
- [ ] Determined RPO, RTO, and rollback window.
- [ ] Verified backup/snapshot source, timestamp, and restore test results.
- [ ] Accounted for valid transactions potentially lost under PITR/restore.
- [ ] Chose rollback or roll-forward with evidence-backed rationale.
- [ ] Defined success criteria, stop conditions, and secondary fallback.
- [ ] Verified health, logs, metrics, and business functions post-operation.
- [ ] Verified data and invariants post-recovery.
- [ ] Recorded outcome, accountable owner, and rollback window closure time.

## 23. Conclusion

Image and configuration rollbacks usually execute by redeploying stored artifacts and revisions, whereas data follows an independent lifecycle. Once a new release modifies schemas, file formats, events, or external system states, old binaries may lose compatibility. Therefore, determine the image digest, config revision, migration history, and written data before executing a rollback.

Using expand-contract migrations, preserving compatibility across the rollback window, keeping immutable artifacts, and rehearsing in staging reduce risk. When data has crossed compatibility boundaries, rolling forward with a suitable patch is usually safer than forcing old binaries to run. Restore data only when clearly necessary, using verified backups and explicit accounting for RPO, RTO, and lost transactions. A rollback finishes only when the application, configuration, and data are all verified consistent—not merely when containers start up cleanly.
