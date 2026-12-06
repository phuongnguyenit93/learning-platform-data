# Distinguishing Rollout History, Application Rollback, and Data Recovery

**Chapter: Kubernetes Deployment**

This lesson belongs to service `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, helping learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

When a release fails, three questions are often conflated into one: which version was deployed, can the application be reverted to the previous version, and can modified data be rolled back safely? Kubernetes stores workload rollout history, yet that history is not a snapshot of the entire system. An undo command can restore an old Pod template; it does not automatically undo database migrations, transactions, emitted events, written files, Secret Manager versions, or side effects in external services.

Three scopes must be distinguished:

- **Rollout history:** records workload revisions and Pod template changes.
- **Application rollback:** restores code/config/routing to a known release.
- **Data rollback/recovery:** brings data back to a consistent state or repairs data divergence via reverse migration, restore, point-in-time recovery, compensation, or roll-forward.

An application can only be rolled back safely when the old version is compatible with the current schema and data. If data has already been transformed in a way old code cannot understand, the appropriate option may be rolling forward or performing controlled data recovery.

## 1. Three Types of History Are Not One

In a Kubernetes system, history typically lives in multiple places:

| History | Records | Does not guarantee |
|---|---|---|
| Kubernetes Deployment rollout history | Revisions and Pod templates stored via ReplicaSets | Git commits, all external configs outside the Pod template, database state |
| Helm release history | Chart/values release revisions and release status | Undoing database data or side effects outside Helm |
| Git/GitOps history | Commits, desired manifests, and reviewed changes | Actual converged state inside the cluster |
| Database migration history | Migrations applied per migration tool | Ability to run down-migrations without losing data |
| Artifact registry | Images/packages and digests | Runtime config, secrets, or live data |

A release might correspond to Helm revision 12, Deployment revision 8, Git commit `abc123`, and database migration 47. These revision numbers belong to different systems and have no one-to-one mapping.

When investigating an incident, record the release ID, Git commit, image digest, Deployment revision, Helm revision, config revision, and database schema version separately.

## 2. When Is a Kubernetes Deployment Revision Created?

The Deployment controller creates a new revision when the Pod template changes. The Pod template resides in `spec.template` of the Deployment, including image, command, environment references, volumes, Pod labels/annotations, probes, resource requests/limits, and other Pod attributes.

Example image change:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
~~~

When the Pod template changes, the Deployment controller creates a new ReplicaSet and increments the revision. Changing Deployment-level fields without altering the Pod template generally does not create a new revision.

Key points to remember:

- One revision corresponds to one Pod template version managed by the Deployment controller.
- A ReplicaSet is the object storing that revision's Pod template.
- Deployment history is not a complete audit log of every cluster operation.
- Revisions can be deleted according to `revisionHistoryLimit`.
- Revisions do not store database snapshots or full contents of externally referenced Secrets/ConfigMaps.
- An image tag can be overwritten in a registry; keeping the same tag does not guarantee the same image bytes.

For reproducible releases, use immutable image digests and versioned config/secret references. Do not rely solely on mutable tags like `latest` or re-pushed tags.

## 3. Viewing Rollout History and Revision Details

Common commands:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=7
kubectl get rs -n production -l app=catalog-api
kubectl describe deployment/catalog-api -n production
~~~

`history` shows revisions still retained by Kubernetes and can display `change-cause` if that metadata was recorded. Revision details show the Pod template at the time the revision was created.

You can record `change-cause` to aid investigation:

~~~bash
kubectl annotate deployment/catalog-api -n production \
  kubernetes.io/change-cause="release 4.8.2; commit abc123; incident CHG-1042"
~~~

Apply the annotation before changing the Pod template so `change-cause` attaches to the new revision; after rollout, verify the text in `rollout history`. Establish conventions in pipelines to record release ID, commit, and ticket. Annotations are descriptive metadata written by the deployment process; they do not prove the change was reviewed or deployed successfully.

### 3.1. Revision History Is Bounded

Deployment provides `revisionHistoryLimit` to cap how many old ReplicaSets are retained after rollouts. The default is typically 10 revisions; it can be set lower or higher depending on resources and retention policy.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  revisionHistoryLimit: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
~~~

If an old revision has been garbage-collected, `kubectl rollout undo` cannot restore it from Deployment history. Keep artifacts and manifests in registries/Git/Helm or a release store with its own retention policy.

Setting `revisionHistoryLimit` to 0 may cause old ReplicaSets to be cleaned up after rollout completes, removing all ReplicaSet history for undo. Do not lower the limit just to save trivial resources without evaluating investigation and rollback needs.

## 4. Recording Release Metadata for Traceability

A useful rollout history should link revisions to immutable identifiers:

- Release ID and service name.
- Git commit SHA.
- Image digest, not just tag.
- Chart version and Helm revision if using Helm.
- ConfigMap/Secret reference version.
- Feature flag/routing policy revision.
- Database schema/migration version.
- Person or pipeline initiating the release.
- Start/end timestamps and incident/change ID.

Never write Secret values into annotations, `change-cause`, events, or labels. Only record secret references/versions when traceability is needed.

## 5. Application Rollback with `kubectl rollout undo`

For a Deployment, inspect history and revert to a previous revision:

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production
~~~

Or target a specific revision:

~~~bash
kubectl rollout undo deployment/catalog-api -n production --to-revision=7
~~~

`undo` updates the Deployment's Pod template to the template stored in the chosen revision. The Deployment controller then performs a new rollout following the current strategy.

Important point: rollback creates a new revision for the restored Pod template state. Revision numbers do not decrement backward; history moves forward. For example, if revision 9 fails, undoing to revision 7's template can create revision 10 containing revision 7's template.

`undo` does not restore:

- Database schemas or data.
- ConfigMap/Secret objects modified in place.
- Helm values or Git desired state.
- Feature flags and routing rules in external systems.
- Already acked/committed messages or emitted events.
- Files/objects written to storage.
- Side effects at payment providers, email services, or webhooks.
- PVC data or volume snapshots.

After running `undo`, verify image digest, Pod template, traffic, health, and business behavior.

## 6. When to Use `rollout undo` vs. Re-applying Manifests

`kubectl rollout undo` is convenient for direct rollback inside Kubernetes when the right Deployment revision is retained and no other controller overwrites desired state.

Use manifest/Git revert when:

- The system uses GitOps and Git is the source of desired state.
- Changes must be reviewed/audited before applying.
- Multiple resources must be restored together.
- ConfigMap/Service/Ingress/HPA or policies must all return to a known revision.
- The environment must be reproduced from stored artifacts.

Do not let a GitOps controller and manual `kubectl` operations fight for control. If you patch the cluster with `kubectl rollout undo` while Git still declares the Candidate, Argo CD/Flux or a similar controller may re-apply the Candidate. Under GitOps, revert the commit or update desired state via the approved process, then monitor reconciliation.

## 7. ConfigMaps and Secrets Can Make Rollback Incomplete

A Deployment revision stores the Pod template, not a snapshot of every object referenced by the Pod.

For example, the Pod template references a fixed ConfigMap named `catalog-config`. If the ConfigMap contents are modified in place without changing the Pod template, the Deployment may not create a new revision. With volume mounts, kubelet may update projected volume contents per Kubernetes behavior; with environment variables, running processes do not automatically pick up new values. A Deployment rollback might still reference that already-modified ConfigMap.

Controls:

- Use versioned or content-hashed ConfigMap/Secret names.
- Attach a checksum annotation to the Pod template so config changes create a new revision.
- Manage configs in versioned Git/secret managers.
- Never write plaintext Secrets into annotations or checksum inputs that could leak values.
- Retain old config versions throughout the rollback window.
- Verify how the application reloads configuration.

Example checksum annotation for non-sensitive ConfigMaps:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256:config-content-hash"
~~~

When config content changes, the pipeline updates the checksum in the Pod template to trigger a rollout. For Secrets, use only safely designed hashes/references; avoid creating easily brute-forced hashes from low-entropy secrets.

## 8. Rollout History Differs from Helm Release History

Helm maintains its own release history:

~~~bash
helm history catalog-api -n production
helm status catalog-api -n production
helm rollback catalog-api 12 -n production
~~~

`helm rollback` re-applies the manifests of a Helm revision using Helm's mechanism. It does not automatically undo database data, external APIs, or hook side effects. The Kubernetes Deployment may then create a new revision based on the applied Pod template.

A single Helm rollback can update multiple resources, so inspect hooks, CRDs, externally managed resources, and manual drifts. Both Helm history and Deployment history must be recorded separately in the incident timeline.

Never pass plaintext Secrets into Helm values or `--set`. If a Helm release stores a secret reference, only the reference/version may appear in history and logs.

## 9. Application Rollback Is Not Database Rollback

Applications and databases have different lifecycles:

- Code can usually be swapped back to a prior image.
- Schemas may have been expanded, contracted, or altered in type.
- Data may have been written under new semantics.
- Events may have already been emitted to other consumers.
- External transactions may have completed irreversibly.
- Backups may exclude side effects in other systems.

For instance, a new release adds column `order_status_v2`, backfills data, and begins writing only to the new column. If old code only reads the old `order_status`, rolling back the image may serve stale or wrong data. If a migration dropped the old column, old code may crash.

Before rolling back the application, determine schema/data compatibility for the target release.

## 10. Designing Migrations with Expand-Contract

Expand-Contract reduces the need for database rollback by preserving compatibility between old and new code during the rollout window.

~~~mermaid
flowchart TD
    A["Old schema + App v1"] --> B["Expand: add compatible new schema"]
    B --> C["Deploy App v2 supporting old and new schema"]
    C --> D["Backfill and verify data"]
    D --> E["Switch read/write to new schema"]
    E --> F["Retire App v1 and pass rollback window"]
    F --> G["Contract: drop old schema in separate release"]
~~~

Process:

1. **Expand:** add new tables/columns/indexes so old code still works.
2. **Compatible application:** deploy code able to read/write compatibly with both schemas.
3. **Backfill:** migrate data in checkpointed, throttled, resumable batches.
4. **Switch:** move read paths or write paths to the new structure; verify invariants.
5. **Retire old code:** ensure no Pods, workers, or consumers still require the old schema.
6. **Contract:** drop old columns/tables only after the rollback window ends and no old readers/writers remain.

Do not combine expand and contract into a single deployment if you still need the ability to roll back to old code. Destructive migrations should be separate steps with dedicated review and recovery plans.

## 11. Are Down-Migrations Truly Reversible?

Having a down-migration file or reverse script does not mean data can return to its exact prior state.

| Change | Reversibility |
|---|---|
| Adding an unused nullable column | Usually droppable if no needed data exists |
| Adding an index | Index can be dropped if nothing depends on it |
| Renaming a column | Can rename back if no new writers skewed semantics |
| Moving data from column A to B | May require dual-write or mapping to reverse |
| Dropping a column containing data | Cannot be restored via down-migration alone |
| Lossy hashing/encryption/normalization | Cannot be reversed unless originals were preserved |
| Merging records or deduplicating | May lose information needed to split records back |
| Business state transitions | Requires business compensation, not just SQL updates |

Before running a down-migration, ask:

- Has new data been written to the new schema?
- Are any new-version writers still active?
- Do events or consumers depend on the new schema?
- Is the reverse mapping lossy?
- Is there a sufficiently recent backup/checkpoint?
- Will the migration lock tables or cause downtime?
- Could rollback cause duplicates or lost updates?

If answers are unclear, do not run a down-migration during an incident merely because the script exists.

## 12. Three Data Recovery Options

### 12.1. Down-Migration or Reverse Migration

Suitable when the change is genuinely reversible and no new data exists that cannot map back to the old schema.

Test on a clone/staging first; check lock duration, transaction size, constraints, and post-reverse data. Down-migrations must have preconditions; if data has moved beyond safe reversal, stop and switch approaches.

### 12.2. Backup Restore or Point-in-Time Recovery

Backup restore/PITR fits when data is widely corrupted or deleted and the database must return to a timestamp before the incident.

Know:

- RPO: maximum acceptable data loss per recovery objectives.
- RTO: target time to restore service operation.
- Backup consistency and snapshot timestamps.
- WAL/binlog/transaction log retention.
- Encryption keys and backup access permissions.
- How to validate a restore prior to cutover.
- How to reconcile valid transactions that occurred after the restore point.

PITR to a pre-incident timestamp discards changes after that point in the restored database. This can lose valid transactions committed after the restore point. Restore into an isolated environment, inspect data, and plan replay/reconciliation before switching traffic.

### 12.3. Roll-Forward or Compensating Actions

Roll-forward is often appropriate when schemas have changed or new data cannot be safely reversed. Release a code/migration fix that restores correct data invariants without erasing valid transactions.

Compensation applies when side effects already occurred externally: refunds, booking cancellations, compensating events, ledger adjustments, or corrective notifications. Compensation is a new business action with an audit trail; never pretend a prior transaction never happened.

## 13. Backups Are Not Instant Rollbacks

Backups enable data recovery, yet restores can take a long time, impacting RTO. Snapshots are not always consistent if databases or storage were not quiesced/flushed as required.

Before relying on backups, verify:

- Backups succeeded and are readable.
- Restore tests ran recently.
- PITR logs are continuous.
- Encryption keys are available and authorized personnel can use them.
- RPO/RTO are actually measured.
- Databases, object stores, and message/event stores have a consistency plan.
- Restore will not unexpectedly overwrite newer valid data.

Never conclude "we have backups" is sufficient. Proof lies in restore tests and demonstrated RPO/RTO compliance.

## 14. Coordinating Rollback with Rolling Update, Blue-Green, and Canary

| Strategy | Application recovery | Data risks to verify |
|---|---|---|
| Recreate | Recreate workload from old image/config; may incur downtime | In-flight requests/jobs, incomplete transactions, lost sessions |
| Rolling Update | Roll back to old Pod template or apply old manifest | Old code must be compatible with schema and data written by Candidate |
| Blue-Green | Switch routes back to Blue if Blue remains available | Green may have written data/schemas/events that Blue cannot parse |
| Canary | Set Candidate weight to 0 or safe level, then restore stable | Candidate processed partial traffic; check ownership, duplicates, and side effects |

Traffic rollback is not data rollback. Once a Candidate has served production traffic, it may have written data or emitted events before being pulled. Evaluate all writes during the Candidate exposure window.

For background workers, stop accepting new jobs, finish or handle in-flight jobs, and inspect offsets/acks/leases. Do not merely flip HTTP routes back to stable and assume the whole release is rolled back.

## 15. Example Safe Deployment with Immutable Image and Config Revisions

Use immutable image digests and versioned config references:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 4
  revisionHistoryLimit: 10
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
      annotations:
        release.example.com/id: "catalog-4.8.2"
        config.example.com/revision: "catalog-config-184"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef
          envFrom:
            - configMapRef:
                name: catalog-api-config-184
~~~

This example uses a shortened digest for illustration; production manifests must use full digests. Versioned ConfigMaps ensure a Pod template rollback references the matching config revision. For Secrets, reference only appropriate objects/versions and never place secret values in annotations.

When releasing a new revision, archive the rendered manifest, image digest, config revision, and schema version in the release record. Those—not merely a Deployment revision number—are what enable reproducible releases.

## 16. Application and Data Rollback Decision Sequence

A decision flow you can follow:

~~~mermaid
flowchart TD
    A["Faulty release detected"] --> B["Halt traffic expansion"]
    B --> C["Identify target app/config revision"]
    C --> D["Check schema and data compatibility"]
    D --> E{"Old code compatible with current data?"}
    E -->|Yes| F["Roll back app/routing"]
    E -->|No| G{"Safe reverse migration possible?"}
    G -->|Yes, verified| H["Controlled reverse migration"]
    G -->|No| I{"Roll-forward/compensation possible?"}
    I -->|Yes| J["Deploy fix or compensation"]
    I -->|No| K["Restore/PITR in isolated environment and reconcile"]
    F --> L["Verify traffic, business, and data invariants"]
    H --> L
    J --> L
    K --> L
    L --> M["Recovery window and sign-off"]
~~~

First halt increasing exposure. Next identify target code/config and assess how far data has been affected. Only roll back the app immediately when the old target is compatible; otherwise choose reverse migration, roll-forward/compensation, or restore/PITR based on evidence.

## 17. Runbook: Inspecting History and Rolling Back a Deployment

**Step 1 – Gather release identity**

- Record incident/change ID, release ID, Git commit, and image digest.
- Record Deployment revision, Helm revision, and config revision.
- Record schema/migration version and timestamp when Candidate began receiving traffic.

**Step 2 – Inspect rollout history**

~~~bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=7
kubectl get rs -n production -l app=catalog-api -o wide
~~~

- Verify the target revision still exists.
- Inspect image digest, command, env references, volumes, and probes.
- Confirm the revision does not point to a mutable tag or an in-place modified config object.

**Step 3 – Verify data compatibility**

- Identify executed migrations.
- Check added, altered, or dropped columns/tables/indexes.
- Identify what data the Candidate wrote.
- Check consumers, events, and external side effects.
- Choose rollback, roll-forward, reverse migration, or restore.

**Step 4 – Update the source of desired state**

- With GitOps, revert/update commits per review policy.
- With Helm, choose the proper revision and preview rendered manifests first.
- With direct deploys, confirm revision and target image/config.
- Prevent another controller from overwriting the decision.

**Step 5 – Execute application rollback when compatible**

~~~bash
kubectl rollout undo deployment/catalog-api -n production --to-revision=7
kubectl rollout status deployment/catalog-api -n production
~~~

- Watch new Pods, readiness, and events.
- Verify a new revision was created from the target Pod template.
- Check routes and live traffic.

**Step 6 – Recover data if needed**

- Run reverse migration only when proven safe.
- Or roll forward / compensate.
- Or restore PITR into an isolated environment and reconcile.
- Document RPO, RTO, and data loss window.

**Step 7 – Verify and close the incident**

- Run synthetic transactions.
- Check SLIs/SLOs and business invariants.
- Check queues, events, duplicates, and missing records.
- Confirm all regions have converged.
- Save the recovery report and sign-off.

## 18. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Thinking `rollout undo` reverts the database | Old code hits incompatible schema/data or breaks business rules | Check migration compatibility separately |
| Treating Deployment revision as a complete release record | Missing Git, image digest, config, and schema identity | Archive immutable release manifests/metadata |
| Using mutable image tags | Rolling back to the same tag resolves to different image bytes | Pin image digests |
| Modifying ConfigMaps in place | Old revisions still reference new config contents | Version configs and checksum Pod templates |
| Setting `revisionHistoryLimit` too low | No ReplicaSet left to undo | Retain adequate history and store artifacts independently |
| Manual `undo` under GitOps | Controller pushes Candidate right back | Update Git desired state |
| Running down-migrations blindly | Data loss or corruption of new writes | Evaluate reversibility and preconditions |
| Restoring backups directly onto production | Overwrites valid transactions after the restore point | Restore in isolation and reconcile before cutover |
| Only dropping Canary weight to 0 | Old workers/connections still cause side effects | Check traffic, ownership, and in-flight work |
| Closing incident once Pods are Ready | Business flows or data integrity have not recovered | Enforce recovery gates and recovery window |

## 19. Lab: Rolling Back Code While Keeping Data Valid

Execute in lab/staging with a test database, two image versions, and synthetic data. Never run destructive migrations on production.

**Step 1 – Create baseline**

- Deploy app v1 with schema v1.
- Create sample test records.
- Record Deployment revision, image digest, and schema version.
- Run synthetic transactions and save results.

**Step 2 – Execute expand migration**

- Add a new nullable column or new table.
- Keep the old schema intact so v1 continues working.
- Verify queries and constraints.
- Confirm the migration does not disrupt live requests.

**Step 3 – Deploy app v2**

- Deploy image digest v2.
- Have app v2 read/write using compatibility logic.
- Record the new Deployment revision and config revision.
- Create additional records via v2.

**Step 4 – Simulate a faulty release**

- Trigger a controlled application fault.
- Halt traffic expansion.
- Identify which records v2 created/updated.
- Verify v1 can read current data.

**Step 5 – Roll back the application**

- Inspect rollout history.
- Roll back to the v1 Pod template.
- Verify the Deployment creates a new revision.
- Run synthetic transactions using v1.
- Verify records written by v2 remain readable and intact.

**Step 6 – Practice data recovery in a separate test database**

- Make a reversible change and check preconditions.
- Make a non-reversible change; do not attempt a down-migration.
- Simulate a PITR restore on a clone and quantify post-restore transactions needing reconciliation.
- Record a roll-forward/compensation decision.

**Step 7 – Verify completion**

- Check image digest/config/schema version.
- Check data invariants and duplicates.
- Check queue/event side effects.
- Record recovery report, RPO/RTO, and simulated data loss window.

### Record Sheet

| Item | Result to record |
|---|---|
| Release identity | Release ID, Git commit, image digest |
| Kubernetes history | Deployment revision, ReplicaSet, and `change-cause` |
| Config | ConfigMap/Secret reference version |
| Helm/GitOps | Helm revision and Git desired-state commit |
| Schema | Current migration/schema version |
| Compatibility | Can old code read/write current data? |
| Application rollback | Target revision and rollout result |
| Data recovery | Down-migration / roll-forward / PITR / compensation |
| RPO/RTO | Targets and measured results |
| Data integrity | Missing records, duplicates, and business invariants |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 20. Completion Criteria

Operations teams properly distinguish rollout history, application rollback, and data rollback when they can demonstrate:

- Deployment revisions tie to Pod templates and ReplicaSets, not to be confused with Git/Helm/database revisions.
- Rollout history retains sufficient revisions and image digests are reproducible.
- `rollout undo` is understood as restoring a Pod template by creating a new rollout revision.
- ConfigMap/Secret references and GitOps desired state are controlled during rollback.
- Release identity links code, image, config, schema, and routing.
- Target release schema/data compatibility is verified before application rollback.
- Expand-Contract maintains compatibility within the rollback window.
- Down-migrations run only when genuinely reversible and verified.
- Backups/PITR have restore tests, RPO/RTO metrics, and plans to reconcile post-restore-point transactions.
- Roll-forward/compensation is chosen when reversing data is unsafe.
- Side effects, events, queues, workers, and external systems are inspected.
- Recovery is verified via business transactions, data invariants, and a recovery window.

Kubernetes rollout history answers which Pod template a workload used; application rollback returns code/config/routing to a known state; data recovery handles changes already persisted in databases and external systems. All three must be coordinated together, each with its own verification evidence. Compatible migrations and immutable release metadata accelerate application rollback, while backup, PITR, roll-forward, and compensation plans protect data when old code cannot safely return.
