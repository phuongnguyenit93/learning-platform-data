# Preparing Old Artifacts, Compatible Configs, and Redeployability

> **Chapter:** Rollback and Roll-forward  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** preserving known-good release artifacts, manifest versions, and compatible configurations; verifying the ability to redeploy an older version on Kubernetes or cloud; choosing rollback vs. roll-forward based on code, schema, data, and reversibility of changes.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Identify all components that must be preserved to redeploy an older release.
2. Distinguish immutable artifacts from tags, runtime configs, and secrets injected at deployment time.
3. Link image digests, chart/manifest versions, config versions, and migration versions into a release record.
4. Design retention and replication so older artifacts remain accessible throughout the rollback window.
5. Verify whether an older application version is compatible with the current schema, events, APIs, and data.
6. Version configurations and secrets without embedding credentials into artifacts or Git.
7. Execute redeployments on Kubernetes, Helm, and GitOps against the authoritative state source.
8. Distinguish when rollback is safe vs. when roll-forward or data recovery is required.
9. Rehearse redeployability and measure actual recovery time.

## 2. Why prepare old releases before an incident happens?

Rollback is only feasible when the operations team can retrieve the exact known-good version and start it under current conditions. Keeping an old image tag line in a YAML file is not enough.

When a new release fails, the team may need to restore multiple components simultaneously:

- Binary/container image.
- Manifest, Helm chart, or deployment package.
- Runtime configuration and configuration schema.
- Still-valid secret/certificate references.
- Feature flags and routing policies.
- Migration version and database compatibility conditions.
- Sidecars, init containers, plugins, or runtime dependencies.
- Network policies, IAM/workload identities, and resource profiles.

If the old image was garbage-collected by the registry, the old chart was deleted, the secret version was revoked, or a new schema broke compatibility, the rollback command may run while the service still fails to recover.

**Redeployability** is the ability to retrieve the exact release bundle, reproduce the approved configuration, deploy it to the target environment, and verify the service works. It is a capability that must be verified periodically, rather than merely assuming the artifact is still around.

## 3. Distinguishing artifacts, configurations, and runtime state

These three groups are related, yet follow different lifecycles.

| Component | Contents | Management approach |
|---|---|---|
| Artifact | Packaged image, binary, package, chart, manifest | Immutable, identified by digest/version, stored in registry/repository |
| Configuration | Environment parameters, feature flags, routing, resource settings | Versioned, schema-validated, change history, compatibility rules |
| Secret/credential | Passwords, tokens, private keys, certificate private material | Secret manager, versioning/rotation, access control, audit |
| Runtime state | Databases, queues, caches, sessions, user data | Backups, replication, migrations, recovery policies |
| Deployment record | Artifact/config/secret references applied per environment | Release ledger/audit record |

An identical image digest does not guarantee two environments run identically if ConfigMaps, feature flags, secrets, service endpoints, or policies differ. Conversely, keeping old configs does not help if the old image no longer exists.

Never bundle secrets into an image or release bundle. A bundle should only reference secret names, secret versions/references, and required access permissions. Secret values are injected from a secret manager at deploy time.

## 4. Building a redeployable release bundle

A release should be described by a single manifest/record so it is clear exactly what components were released.

### 4.1. Minimum components

| Component | Information to store |
|---|---|
| Application image | Registry, repository, immutable digest, architecture |
| Source | Git commit, source repository, build ID |
| Build provenance | Builder, pipeline run, build parameters, signature if any |
| Software inventory | SBOM, dependency versions, vulnerability scan results |
| Deployment package | Helm chart version/digest or manifest package revision |
| Runtime config | Config bundle version, config schema version, checksum |
| Secret references | Secret manager path/version or certificate reference; never store values |
| Feature flags | Snapshot or version/targeting rules at release time |
| Database | Migration version, schema compatibility range |
| Event/API contract | OpenAPI/AsyncAPI/schema version and compatibility notes |
| Platform requirements | Kubernetes version, CRDs/controllers, runtime, and required policies |
| Rollback metadata | Previous version, commands/runbook, and data conditions |
| Validation | Smoke tests, health gates, and promotion results |

Not every system needs a single literal file; release records can reside in artifact metadata or a deployment ledger. What matters is having an immutable ID tying all of those components to the actual release.

### 4.2. Example release manifest

```yaml
apiVersion: delivery.example.com/v1
kind: ReleaseRecord
metadata:
  name: checkout-api-2026-11-30.4
spec:
  service: checkout-api
  releaseId: checkout-api-2026-11-30.4
  source:
    commit: 4c2f9a8
    buildId: ci-88421
  image:
    repository: registry.example.com/checkout-api
    digest: sha256:REPLACE_WITH_REAL_DIGEST
  deployment:
    chart: checkout-api
    chartVersion: 3.8.2
    manifestRevision: deploy-129
  config:
    bundleVersion: checkout-prod-v17
    schemaVersion: 4
    checksum: sha256:REPLACE_WITH_CONFIG_CHECKSUM
  secrets:
    - name: checkout-db
      version: "42"
    - name: payment-client
      version: "18"
  data:
    migrationVersion: 2026_11_29_02
    compatibleSchemaRange: "2026_11_20_01..2026_11_29_02"
  validation:
    smokeTest: passed
    promotionGate: passed
```

This is an illustrative structure, not a built-in Kubernetes API resource. Digests, commits, chart versions, and secret references must come from actual build/deploy runs. Never treat placeholder values as a valid release record.

### 4.3. Using digests instead of mutable tags

An image tag like `stable` or `v2` can be overwritten if registry policy allows re-pushing. The same tag name at two points in time can point to two different images.

Prefer referencing images by digest:

```yaml
containers:
  - name: checkout-api
    image: registry.example.com/checkout-api@sha256:ACTUAL_IMMUTABLE_DIGEST
```

Tags remain useful for human readability and lookup, but digests pinpoint exact image contents. Store digests in release records and deploy by digest when exact reproducibility is required.

### 4.4. Preserving provenance and integrity

For critical releases, also store:

- Artifact or image signatures.
- Build provenance/attestations.
- SBOM tied to the digest.
- Scan results at build time.
- Pipeline identity and publish permissions.
- Signature verification rules prior to deploy.

When redeploying, verify the artifact matches the expected digest and originates from a trusted publisher. Never bypass verification policies solely because you are handling an incident; use an approved break-glass procedure if required.

## 5. Retention: keeping artifacts long enough to roll back

Old artifacts must survive longer than the window in which a bug may be discovered and recovery needed. Overly short retention can delete the exact release needed during an incident.

### 5.1. Determining the retention window

Account for:

- Post-deploy observation time.
- Business cycles: daily, weekly, monthly, billing cycles.
- Bug detection latency.
- Incident handling and approval time.
- Committed rollback window.
- Retention regulations, audits, and security policies.
- Time needed to investigate or reproduce bugs.

A calculation bug that only surfaces during month-end closing may be discovered weeks later. If the previous release's image and config were purged after a few days, the team may be unable to redeploy the good version.

Never apply one fixed retention day count to every service. Set retention by criticality, business cycles, and organizational policy.

### 5.2. Protecting artifacts from unintended garbage collection

- Use dedicated repositories or retention rules for production releases.
- Prevent cleanup jobs from deleting images still referenced by the release ledger.
- Pin digests of releases inside the rollback window.
- Retain charts/packages/manifests for the same window as images.
- Ensure clusters and incident pipelines retain pull permissions.
- Monitor registry storage and alert before retention policies prune needed releases.

### 5.3. Replicating artifacts to recovery regions

For multi-region or DR setups:

- Replicate images to backup registries/regions.
- Replicate charts and deployment packages.
- Sync manifests and config bundles.
- Verify digests after replication.
- Test credentials/quotas and network paths to pull images from backup regions.
- Avoid depending entirely on a registry hosted inside the region currently experiencing an outage.

Having an artifact in the primary registry that cannot be pulled during a regional outage still fails redeployability.

### 5.4. Retaining artifacts does not mean keeping vulnerabilities

Older releases may contain dependencies with CVEs or configurations that no longer comply with security policies. Retaining artifacts for rollback must be paired with:

- Rescanning against current vulnerability feeds when redeployment is needed.
- Recording formal exceptions if temporary reuse is necessary.
- Bounding exposure duration and scope.
- Preferring roll-forward if the old release carries severe security risks.
- Never automatically redeploying an old artifact simply because it ran fine in the past.

## 6. Managing configurations compatible with older versions

Configurations often evolve independently from application images. If release v1 requires the `PAYMENT_MODE` environment variable while config v2 removed it, rolling the image back to v1 may cause startup failure.

### 6.1. Versioning config bundles

Each release should reference an explicit config version. Store:

- Config bundle ID.
- Schema/version.
- Checksum.
- Environment/region.
- Effective date.
- Author and approval.
- Compatible application versions.

Do not store only the current config. You must know which config ran alongside which release and whether it can be reapplied.

### 6.2. Designing config changes for compatibility

When changing configuration:

- Add new fields with safe defaults before new code depends on them.
- Keep old fields during the mixed-version window.
- Avoid renaming/removing keys in the same release if an older version may still run.
- When changing data types, support both old and new types across a transition phase.
- Validate configurations before rollout.
- Separate required configs from optional ones and declare defaults explicitly.
- Never let production defaults silently alter business logic.

For instance, replacing `PAYMENT_MODE=legacy` with `PAYMENT_PROVIDER=stripe` requires a phase where code reads both keys or uses an adapter. Do not remove `PAYMENT_MODE` until no older instances depend on it.

### 6.3. ConfigMaps/Secrets in Kubernetes

Kubernetes ConfigMaps and Secrets can be referenced by name in Pod specs. Overwriting an existing object in place may cause new Pods to receive new config while running Pods keep previously mounted data or environment variables. Update behavior depends on mount method and application reload logic.

A more controllable approach is using versioned bundle names, for example:

```yaml
envFrom:
  - configMapRef:
      name: checkout-config-v17
  - secretRef:
      name: checkout-secret-ref-v42
```

An illustrative Secret name does not mean secret values belong in Git. In real environments, use External Secrets Operator, CSI Secret Store, or workload identity to fetch secrets from a secret manager. Check how the chosen mechanism handles rotation and refresh.

When rolling back, update the Pod template to reference the compatible config/secret version. Do not modify in-place a shared ConfigMap/Secret used across releases if reproducibility is required.

### 6.4. Feature flags and routing policies

Feature flags can make the exact same image execute two different logic paths. Release records should capture flag versions or snapshots of critical rules:

- Flag name and variants.
- Default value.
- Targeting rules by tenant/region/cohort.
- Enable/disable timestamps.
- Owner and approval.
- Data/side-effect impact.

When rolling back, you may need to disable a feature flag before or alongside reverting the image. Never assume an old image will undo data or side effects created by a new flag.

## 7. Secrets and certificates: versioned references, not embedded values

Secrets have their own lifecycles and rotation policies. An older release can fail to start if credentials were revoked or certificates expired.

### 7.1. Record references rather than secrets

A release record can store:

- Secret manager path.
- Secret version ID.
- Certificate serial/reference.
- Identity/role requiring read access.
- Expiration and rotation rules.

Never store passwords, API tokens, private keys, or secret contents in images, charts, manifest version control, or release records.

### 7.2. Compatibility during credential rotation

When rotating database credentials or API keys:

1. Provision the new credential and allow both old/new credentials to work during an overlap period if supported.
2. Update applications to use the new credential.
3. Verify all instances and workers have switched over.
4. Wait out the rollback window or confirm no old release still requires the old credential.
5. Revoke the old credential per policy.

If the old credential is revoked immediately when deploying v2, rolling back to v1 may fail even if its image and config remain intact. For compromised credentials requiring emergency revocation, security takes precedence; prepare compatible configs/adapters for older versions or roll forward instead.

### 7.3. Certificates and trust bundles

Keep trust chains/configurations compatible with older runtime versions during their support window. Certificate private keys stay inside the secret manager. When redeploying, check hostnames, SANs, CA trust, expiration, and certificate access permissions.

## 8. Database and data compatibility during the rollback window

Keeping the old image is insufficient if the database changed in a way the older version can no longer read or write.

### 8.1. Expand-migrate-contract

A safe migration workflow typically consists of:

1. **Expand:** add new columns/tables/indexes while retaining old structures.
2. **Deploy compatible code:** old and new versions both operate during the transition phase.
3. **Backfill:** migrate data in checkpointed batches.
4. **Switch reads/writes:** move the application to the new structure.
5. **Observe:** reconcile data and maintain the rollback window.
6. **Contract:** drop old structures only in a subsequent release once no consumer needs them.

Do not bundle expand and destructive contract into a single deploy if code rollback capability is needed.

### 8.2. Compatibility matrix

Before releasing, build a table mapping application versions against schemas:

| Application | Old schema | Expanded schema | Contracted schema |
|---|---|---|---|
| v1 | Supported | Supported if changes are additive | Potentially unsupported |
| v2 | May support during transition | Supported | Supported |
| v3 | Do not assume | Per migration contract | Supported |

This matrix is illustrative; populate it based on actual migrations. Never mark "compatible" just because the app boots. Verify queries, write paths, constraints, indexes, enums, stored procedures, and data formats.

### 8.3. New data can make rollback unsafe

Once v2 runs, data may have been written under new semantics. For example:

- v2 writes a new enum value that v1 does not recognize.
- v2 writes a JSON field with a different type.
- v2 converts money into minor units.
- v2 emits new events that v1 consumers cannot parse.
- v2 triggers irreversible payments/refunds/emails.

Rolling back the image does not undo these side effects. Determine which data is compatible, whether an adapter/translation is needed, or whether roll-forward is required. If data was irreversibly altered, restoring from backup may lose valid transactions created after that backup; proceed only under an approved data recovery plan and RPO.

### 8.4. Checking backward and forward compatibility

- **Backward compatibility:** new code can read old data/schemas.
- **Forward compatibility:** old code can read/continue operating with new data within defined bounds.
- **Mixed-version compatibility:** both versions run concurrently during a Rolling Update.
- **Event compatibility:** old and new producers/consumers handle message schemas across the transition window.

Rollback specifically depends on compatibility in the exact direction of the revert. Document clearly which version can read and write which data formats, rather than relying on vague claims of "compatibility."

## 9. Preparing artifacts and configs by deployment strategy

### 9.1. Recreate

Recreate stops the old version before running the new one. If the new version fails, the old artifact/config must be restored and restarted. Because no old replicas remain serving, image pull time, Pod creation, startup, and smoke tests directly impact downtime.

Prepare:

- Old release's image digest and manifest/chart.
- Compatible config/secret references.
- Image availability in the deployment region's registry.
- Measured readiness/startup budgets.
- Old redeploy runbook and post-recovery business checks.

### 9.2. Rolling Update

During a Rolling Update, v1 and v2 can run simultaneously. Therefore artifacts/configs/schemas must support mixed versions:

- Keep old config keys while v1 Pods exist.
- Do not contract schemas while v1 may still need them.
- Ensure event/API contracts remain compatible.
- Retain old revisions and check `revisionHistoryLimit`.
- Maintain capacity for v1 to resume serving traffic if rolled back.

Kubernetes Deployments store Pod template history, but Deployment history is no substitute for image registry retention, config history, or data compatibility.

### 9.3. Blue-Green

Blue and Green coexist, so store separate bundles per environment and ensure shared data compatibility:

- Blue bundle remains deployable/scalable.
- Green bundle has explicit digest and config version.
- Global routing can switch back to Blue.
- The two versions do not conflict on shared databases or background workers.
- Do not delete Blue before the rollback window closes and side effects are reconciled.

### 9.4. Canary

Canary keeps both Stable and Candidate running during observation:

- Pin digests for both tracks.
- Isolate configs/feature flags per track or variant.
- Separate metrics by release.
- Be able to reduce weight/abort and route traffic back to Stable.
- Verify data written by Candidate is readable by Stable.
- Track side effects emitted during Canary exposure.

Canary reduces blast radius, yet does not confine data impacts solely to the Canary cohort when databases or dependencies are shared.

## 10. Pre-release rollback preparation workflow

### Step 1 — Package the release

- Build the image once and store it by digest.
- Store the chart/manifest package and deployment revision.
- Generate SBOM/provenance if required by the pipeline.
- Store config schema/version and secret references.
- Document migration/API/event compatibility.

### Step 2 — Verify artifact accessibility

- Verify the registry still holds the old digest.
- Verify clusters/regions have pull permissions.
- Verify the chart/package repository has the exact version.
- Verify retention rules will not delete artifacts inside the rollback window.
- Verify digests after replication across multiple regions.

### Step 3 — Verify configuration recoverability

- Old config bundle can be fetched.
- Secret manager still holds the matching version or credential overlap is active.
- Feature flags/routing policies can revert to a safe state.
- Config schema is supported by the old version.
- No required config key has been removed or renamed.

### Step 4 — Verify data compatibility

- Can old code read the current schema?
- Are there destructive migrations?
- Are there new queue/event payloads old workers cannot understand?
- Are there irreversible side effects?
- Are backup/restore/compensation plans and RPO/RTO appropriate?

### Step 5 — Rehearse redeployment

- Deploy the old bundle into staging or a rehearsal environment.
- Use production-equivalent config/secret references.
- Run smoke tests and representative business flows.
- Measure time from decision to service recovery.
- Test failure scenarios such as image pull or config fetch errors.
- Record findings and update the runbook.

### Step 6 — Approve the release

Only start a release when owners know:

- What the previous release is and where to retrieve it.
- Which configuration is compatible.
- Under what conditions rollback is permitted.
- Under what conditions roll-forward is mandatory.
- Who decides and who executes.
- Expected recovery duration and residual data risk.

## 11. Redeploying an old artifact on Kubernetes

### 11.1. Inspect current revisions and images

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl get deployment checkout-api -n production -o yaml
kubectl get pods -n production -l app=checkout-api -o wide
```

These commands inspect Pod templates and Deployment history. Always verify kube-context/namespace before acting. Not every config detail outside the Pod template is captured in Deployment revisions.

### 11.2. Redeploy by known image digest

You can update the Pod template back to the old image digest:

```bash
kubectl set image deployment/checkout-api \
  api=registry.example.com/checkout-api@sha256:KNOWN_GOOD_DIGEST \
  -n production

kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

This command only replaces the image of the container named `api`. If the old release also differed in commands, environment variables, volumes, probes, service accounts, sidecars, or resource settings, restore the entire corresponding Pod template/manifest. Never swap only the image and consider it a complete rollback.

### 11.3. Rollout undo by revision

```bash
kubectl rollout history deployment/checkout-api -n production
kubectl rollout undo deployment/checkout-api -n production --to-revision=KNOWN_GOOD_REVISION
kubectl rollout status deployment/checkout-api -n production --timeout=10m
```

`rollout undo` restores the Pod template of the revision stored in Deployment history. It does not restore overwritten ConfigMaps/Secrets, database schemas, feature flags, routing policies, or external dependencies. The revision must still exist in history; verify `revisionHistoryLimit` and ensure the image digest is still present.

### 11.4. GitOps

If GitOps is the authoritative source of state, direct changes via `kubectl` may be overwritten by controller reconciliation. The proper workflow is typically:

1. Create a revert commit or select the previously approved release manifest.
2. Restore image digests, charts, and config references to the target bundle.
3. Review the diff to ensure no incompatible config/secret is introduced.
4. Merge under incident/break-glass authority.
5. Let GitOps reconcile.
6. Verify live state and run smoke tests.

Do not patch a live cluster and forget to update the GitOps source; desired state must reflect the rollback decision.

## 12. Helm and package releases

Helm stores release revisions and supports rolling back to a prior revision:

```bash
helm history checkout-api -n production
helm rollback checkout-api KNOWN_GOOD_REVISION -n production --wait --timeout 10m
helm status checkout-api -n production
```

Ensure both the chart revision and the referenced image digest still exist. `helm rollback` restores Kubernetes resources per the release revision; it does not automatically reverse database migrations or external side effects. Hooks may run during rollback and must be tested beforehand.

If an old chart references an image by a mutable tag, the old revision may not recreate the exact original image. Use digests or immutable tags and keep chart packages within the repository retention window.

## 13. Accompanying cloud and infrastructure configuration

A release may depend on cloud resources outside Kubernetes:

- Load balancer listeners/rules and target groups.
- API gateway routes/policies.
- IAM roles/service accounts.
- Security groups/network policies/firewalls.
- DNS records and certificates.
- Queues/topics/subscriptions.
- Secret manager references.
- Autoscaling policies and quotas.
- Database parameters or endpoints.

Store IaC/module versions and applied deployment plans. When rolling back infrastructure, inspect current state and dependencies; never apply an old plan blindly if resources changed or drifted. A roll-forward infrastructure change may be needed rather than reverting to old state.

When cloud resources vary in name or ID, release records must map actual environment/region resource references. Never assume configuration from region A works verbatim in region B.

## 14. Rollback or roll-forward?

Rollback returns the application/config to a previous state. Roll-forward fixes the issue with a newer release. The choice depends on failure type and reversibility.

| Scenario | Commonly considered approach | Condition |
|---|---|---|
| Logic regression, no incompatible data written | Rollback | Old artifact/config exist and schema supports it |
| Misconfiguration, old code compatible | Restore config or roll back | Old secrets/flags/references remain valid |
| Destructive schema migration already ran | Roll-forward or recovery migration | Old code cannot read the new schema |
| New data created under new semantics | Roll-forward/adapter/compensation | Side effects cannot be safely reversed |
| Security flaw in old artifact | Roll-forward/hotfix | Do not redeploy a release with critical vulnerabilities |
| Region/cluster failure while release is healthy | Failover/redeploy same release elsewhere | Data plane, capacity, and artifacts are ready |
| Both release and infra failing | Coordinate rollback/roll-forward and recovery | Establish dependency ordering |

### 14.1. When rollback fits

Rollback fits when:

- The root cause lies in the new release.
- The previous version is known good.
- Old artifacts and configs remain available.
- Schema/events/data stay compatible with the old version.
- Side effects can be handled or did not occur.
- Rollback is faster and lower risk than roll-forward.

### 14.2. When roll-forward is safer

Roll-forward is usually suitable when:

- The database has contracted or destructive migrations cannot be reversed.
- The new release wrote data the old code does not understand.
- The old artifact has vulnerabilities or prohibited dependencies.
- Rollback causes more downtime or loses valid new data.
- A small patch can restore service without reversing data.

Roll-forward does not mean blindly continuing promotion. Cap traffic, verify compatibility, deploy the fix, and validate results.

### 14.3. Rolling back code while keeping the new schema

This is common when schemas are designed to be backward-compatible. For example, v2 added a nullable column that v1 ignores. When v2 fails, the application can roll back to v1 while retaining the expanded schema.

Never run an automated down migration if it could drop data or break other applications. Schema rollback is a separate decision from application rollback.

## 15. Runbook: restoring an old release when Candidate fails

**Context:** `checkout-api` v3 was just rolled out via Rolling Update. After traffic increased, error ratio and p95 climbed. Release v2 is known good. The database received an additive column migration; v2 can still read and write this schema.

### Phase 1 — Contain blast radius

1. Stop promotion or Canary weight increases.
2. Record release ID, image digest, config version, and migration version.
3. Compare v3 metrics against Stable v2 by endpoint/region.
4. Confirm whether the fault belongs to the release or a shared dependency.
5. Preserve logs/traces and deployment events for investigation.

### Phase 2 — Verify the old release

1. Look up the v2 release record.
2. Confirm the image digest and chart/manifest package still exist in the registry.
3. Confirm the v2 config bundle and secret references are still usable.
4. Check that certificates/credentials have not expired or been revoked.
5. Verify v2 is compatible with the current schema.
6. Confirm Stable capacity can handle the traffic.

### Phase 3 — Restore

1. Execute rollback via GitOps/Helm/Kubernetes per the authoritative state source.
2. Restore the exact image digest and Pod template.
3. Restore necessary configs/flags/routing.
4. Wait for Pod startup/readiness and rollout completion.
5. Run smoke tests through the Gateway.
6. Verify error ratio, latency, and business invariants.

### Phase 4 — Post-recovery verification

- Reconcile data written by v3 during rollout.
- Check queues/events emitted by v3 and processed by consumers.
- Identify completed, irreversible side effects.
- Retain v3 artifacts and release records for investigation.
- Remove or contract old components only after the rollback window closes and owners approve.

If schema checks show v2 cannot read new data, halt application rollback and choose roll-forward/adapter/data recovery per the runbook. Never force a rollback merely because the old image is still in the registry.

## 16. Rehearsing redeployability

A redeploy procedure is trustworthy only once tested under production-like conditions.

### 16.1. Minimum rehearsal drill

1. Select an older release within the rollback window.
2. Retrieve its release record and verify digests.
3. Pull images/charts/config bundles from repositories.
4. Fetch secrets by reference/version from the secret manager.
5. Deploy into staging or a rehearsal environment.
6. Verify schema/contract compatibility.
7. Run health checks and smoke tests.
8. Check metrics and business workflows.
9. Measure time from decision to service Ready and to confirmed business functionality.
10. Verify artifacts can also be pulled from backup regions if DR scenarios require it.
11. Log manual steps, permission errors, or missing dependencies.
12. Update runbooks and retention policies.

### 16.2. Measuring recovery milestones

Time can be broken down as:

```text
T_redeploy =
  T_decision
+ T_locate_artifact
+ T_restore_config
+ T_deploy
+ T_startup
+ T_smoke_test
+ T_traffic_restore
```

Measure both time to Pod Ready and time until business workflows actually succeed. Pod Ready is not recovery completion if the Gateway, authentication, or database is still failing.

### 16.3. Testing missing-artifact failure modes

Do not rehearse only the happy path. Test:

- Image digest missing.
- Primary region registry unreachable.
- Chart package deleted.
- Config version gone.
- Secret rotated/revoked.
- Certificate expired.
- Kubernetes CRD/controller incompatible.
- Schema already contracted.
- Old release blocked by a CVE policy.
- GitOps source unreachable.

Every failure mode needs pre-incident detection or a pre-approved fallback plan.

## 17. Lab exercise: building a rollback-ready release bundle

**Context:** `checkout-api` has three recent releases: v1, v2, and v3. v3 added a new field to the `order` table and changed payment provider configuration. During rollout, v3 causes timeouts on a subset of requests. The team needs to decide whether reverting to v2 is possible.

### Tasks

1. Create a release record for v2 including image digest, source commit, chart, manifest revision, and config version.
2. Identify secret references and certificate versions needed by v2.
3. Verify v2 can still be pulled from both the production registry and backup region registry.
4. Build a compatibility matrix for v2/v3 against pre- and post-migration schemas.
5. Determine whether the new field is nullable/has a default and whether v2 can ignore it.
6. Check whether v3 already emitted events or payment side effects under the new contract.
7. Choose code rollback, config rollback, keeping the expanded schema, or roll-forward.
8. Write the digest-based redeploy commands for v2 and the corresponding GitOps/Helm procedure.
9. Run smoke tests through the Gateway and confirm the exact version.
10. Measure recovery time from decision to successful business flow.
11. Simulate deleting the v2 image from the registry and propose retention/replication safeguards.
12. Document an exception if reusing an old artifact with a vulnerability or expired secret reference.

### Sample release readiness record

| Item | v2 | Check |
|---|---|---|
| Image digest | | Pull and verify digest |
| Source/build ID | | Provenance |
| Chart/manifest | | Package still exists |
| Config bundle/schema | | Compatibility and checksum |
| Secret references | | Version still valid |
| Feature flag | | Snapshot/rules captured |
| DB migration | | Schema compatibility |
| API/event contract | | Old/new consumers |
| Registry region | | Pull test |
| Smoke test | | PASS |
| Rollback owner/runbook | | Confirmed |

### Self-check questions

1. **Why is an old image tag insufficient to guarantee rollback?**  
   *Tags can be overwritten or deleted; immutable digests and release records are needed to pinpoint exact contents.*

2. **Should a release bundle include passwords and private keys?**  
   *No. Bundles only reference secret versions; secret values are fetched from the secret manager at deploy time.*

3. **Does Kubernetes `rollout undo` restore databases and overwritten ConfigMaps?**  
   *No. It restores the Deployment revision's Pod template; external configs and data require separate procedures.*

4. **When is code rollback still safe after a schema change?**  
   *When the schema change was compatible and the old version still reads/writes current data accurately.*

5. **Why do old credentials need overlap during rotation?**  
   *So older releases can keep running during the rollback window; revoking early can prevent an older release from starting.*

6. **When should you roll forward instead of rolling back?**  
   *When migrations or side effects cannot be safely reversed, the old artifact is prohibited, or old code is incompatible with current data.*

## 18. Checklist for preparing old artifacts and redeployability

**Artifacts and provenance**

- [ ] Images/packages are pinned by immutable digest/version.
- [ ] Source commits, build IDs, and provenance are stored.
- [ ] SBOMs/signatures/scan results are retrievable per artifact.
- [ ] Helm charts, manifests, and deployment packages are kept for the rollback window.
- [ ] Registry retention does not purge referenced artifacts.
- [ ] Artifacts are replicated to backup regions if required for DR.
- [ ] Pipelines/clusters have pull and verification permissions.

**Configuration and secrets**

- [ ] Config bundles have versions, schemas, and checksums.
- [ ] Old configs remain compatible with old applications.
- [ ] Feature flag/routing state can be restored.
- [ ] Secrets are referenced only, never embedded as values.
- [ ] Secret/certificate versions remain valid or have rotation overlap.
- [ ] IAM/workload identities and access permissions have been verified.

**Data compatibility**

- [ ] Migration versions and compatibility matrices are saved.
- [ ] Old/new schemas support mixed versions during rollout.
- [ ] No destructive contracts execute within the rollback window.
- [ ] Event/API payloads are compatible with supported consumers.
- [ ] Irreversible side effects have reconciliation/compensation plans.
- [ ] Backups/restores and RPO/RTO are defined.

**Redeploy and rollback**

- [ ] Release records exist for known-good versions.
- [ ] Runbooks for restoring images, charts, configs, and routing are clear.
- [ ] GitOps/Helm/Kubernetes authoritative operation source is defined.
- [ ] Post-redeploy smoke tests and business validations are defined.
- [ ] Stable capacity suffices to absorb traffic if needed.
- [ ] Retrieving artifacts, injecting configs/secrets, and redeploying have been rehearsed.
- [ ] Time to service Ready and business recovery has been measured.
- [ ] Criteria for choosing rollback, roll-forward, or data recovery are explicit.

**Conclusion:** Reliable rollback starts during release preparation, not when an incident strikes. Store immutable images and packages by digest, keep compatible manifests/configs/secret references, document schema and contract versions, and protect artifacts from retention cleanup and registry outages. Before every release, verify the old version remains deployable and current data stays compatible. When old code is no longer safe against new schemas or side effects, choose roll-forward or data recovery per runbook instead of forcing a rollback. Redeployability is proven only after rehearsing retrieving the exact bundle, redeploying it, and confirming business recovery.
