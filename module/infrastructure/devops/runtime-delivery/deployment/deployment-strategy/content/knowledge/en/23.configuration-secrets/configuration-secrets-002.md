# Binding Configuration Versions to Deployments and Maintaining Traceability

> **Chapter:** Configuration and Secrets  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practicing traffic shifting, health checks, release observability, ensuring data compatibility, and rollback on Kubernetes or cloud platforms.

The same container image can still run as two different systems if it receives different configuration, feature flags, certificates, or credentials. When an incident occurs, knowing only the image tag is not enough to reconstruct the release. Operations teams need to know the exact binary that ran along with which configuration version, which version a secret was referenced at, which environment received the change, who approved it, and which Pod used that configuration set.

The goal is to bind **a release identity** to the artifact, configuration, secret references, and related changes. Configuration can be versioned and tested like an artifact; secrets must be managed by a dedicated system with controlled access, and only metadata/version references should be stored in the release record. Do not put secret values into manifests, logs, annotations, metrics, or deployment history.

After this lesson, learners will be able to:

- Distinguish application artifacts, non-secret configuration, and secret material.
- Bind image digest, config revision, secret version ID, and release ID into a single release record.
- Create immutable configuration by revision and promote the right revision across environments.
- Manage ConfigMaps, Secrets, and external secret providers on Kubernetes.
- Choose a config and secret injection/reload approach suited to the process lifecycle.
- Rotate credentials/certificates while preserving recoverability and rollback capability.
- Detect config drift, out-of-band secret rotation, and non-reproducible deployments.
- Trace a Pod/request to its release, config revision, and secret version without exposing secret values.

## 1. Why bind configuration to a release?

A release is not just a new image. Actual application behavior depends on many components:

- **Artifact:** image digest, package/build ID, source commit, and provenance.
- **Configuration:** endpoints, timeouts, feature settings, resource limits, routing rules, cache policies, and non-secret parameters.
- **Secrets:** database credentials, API tokens, signing keys, private keys, certificates, and authentication data.
- **Feature flags:** enabled/disabled states or rollout percentages at release time.
- **Runtime/deployment settings:** environment, namespace, service account, resource requests/limits, and deployment strategy.
- **Data/schema dependency:** schema version, migration ID, and message contract version if the release depends on them.

If only `image: checkout:latest` is recorded, you cannot tell whether old and new Pods received the same config. If a secret points to a `current` alias that changes outside of a deploy, the same Pod template may run with a different credential the next day. Without storing release metadata, incident investigation has to guess from current state rather than evidence at the time of failure.

### 1.1. Three types of versions to separate

| Component | Identifier to store | Should not be used as a substitute |
|---|---|---|
| Application artifact | Immutable image digest or package checksum | Mutable tag such as `latest` or `stable` |
| Non-secret config | Config revision, immutable object name, and content digest | Overwritten generic filename |
| Secret | Provider version ID/secret revision or opaque reference | Secret value, Base64 value, or unsafe hash |

Kubernetes `resourceVersion` is metadata for API object concurrency, not a stable business version to identify a configuration set in a release. Similarly, object creation timestamps are not sufficient to prove identical content.

### 1.2. Release identity

A release identity links the components needed to reconstruct the runtime:

```text
release_id
  ├── artifact_digest
  ├── source_commit / build_provenance
  ├── config_revision + config_digest
  ├── secret_provider + secret_reference + secret_version_id
  ├── feature_flag_snapshot / flag revision
  ├── schema_migration / contract version
  ├── environment + deployment strategy
  ├── approval / change record
  └── rollout timestamps + runtime instances
```

The Release ID does not need to contain every value. It is the key joining metadata safely stored in the artifact registry, configuration repository, secret manager, deployment system, and audit log.

## 2. Separating configuration from secrets

### 2.1. Non-secret configuration

These are values that can be reviewed and versioned in source control according to policy:

- Ports, timeouts, retry counts, and circuit breaker thresholds.
- URLs/service endpoints without credentials.
- Log levels, cache TTLs, and non-sensitive feature settings.
- Resource requests/limits and concurrency limits.
- Queue/topic names and schema versions.
- Approved business limits.

Non-secret config can still be architecturally or operationally sensitive. For example, internal endpoints, tenant routing, or topology may not strictly be secrets, yet still require restricted read permissions. Classify by the impact of exposure, not solely by whether it is a password.

### 2.2. Secret material

Secrets are data that, if known by unauthorized parties, can enable unauthorized access, impersonation, or data decryption:

- Passwords, API keys, access tokens, and refresh tokens.
- Private keys, signing keys, encryption keys.
- Database credentials and broker credentials.
- TLS client certificates/private keys.
- Cloud credentials and service account keys if the system still uses long-lived keys.

Do not commit secrets to Git, embed them in images, pass them via command lines that can be logged, print them into CI logs, or write them into Pod annotations. Base64 in a Kubernetes Secret is only encoding; it does not encrypt the value itself.

### 2.3. Store only secret references in release metadata

A release record should store:

- Provider or secret manager name.
- Access-controlled secret path/reference.
- Version ID/revision issued by the provider.
- Kubernetes Secret name or workload identity reference if applicable.
- Time the version was issued/rotated and owner.

The release record does not contain secret values. Be careful with checksums as well: an unkeyed hash of a low-entropy secret can allow dictionary attacks. Prefer opaque version IDs issued by the provider; if an internal fingerprint is needed, use a separately managed keyed digest and assess the risk before storing.

## 3. Versioning non-secret configuration

### 3.1. Each revision is a reproducible snapshot

A config revision should represent the complete configuration set required for a release or a service scope. You can use:

- An immutable Git commit/tag.
- A versioned configuration bundle in an artifact registry.
- An immutable ConfigMap/Secret object name in Kubernetes.
- A config service revision ID with history and audit.

Do not overwrite a single `production.yaml` file referenced by multiple releases. Changes create a new revision; the release record points to the exact revision used.

### 3.2. Environment-specific configuration

Separate the shared base from environment overlays:

```text
config/
  base/
    application.yaml
    limits.yaml
  environments/
    dev.yaml
    staging.yaml
    production.yaml
```

The build process must define the merge order, which source is allowed to override, and how the final output is validated. Do not let merge order depend on accidental file ordering in a directory.

The binary artifact can be promoted identically between staging and production, while the config overlay varies by environment. The release record must store the revisions of the base config, overlay, and resolved config bundle to reconstruct the exact final result.

### 3.3. Immutable configuration

Prefer creating a new object for each revision rather than modifying an object currently used by Pods. Benefits:

- Old Pods continue referencing the old snapshot.
- New Pods reference the new snapshot.
- Rollback can point back to the old object if it still exists.
- Diffs between two revisions are clear.
- No race conditions from multiple controllers overwriting the same object.

Retain revisions under a retention policy long enough for rollback, incident investigation, and auditing. Do not delete objects still referenced by workloads or the rollback window.

### 3.4. Validating config before release

The pipeline should:

1. Parse and validate schema/config types.
2. Check required keys, enums, ranges, and cross-field invariants.
3. Validate endpoints, timeouts, and dependency policies.
4. Verify secret references exist and the workload has access permissions, without reading/printing secret values into logs.
5. Render the resolved config per environment and store its revision/digest.
6. Run smoke/contract tests with the exact resolved config.
7. Package metadata into the release record.

Syntactically valid config can still be semantically wrong for business logic. For example, `timeout=0` parses cleanly but may cause immediate request rejections; `maxConnections=100000` may exceed database limits.

## 4. Release manifest: linking artifact, config, and secret versions

### 4.1. The manifest is evidence of the deployment

A release manifest should be immutable once a campaign starts. If config or a secret version needs to change, create a new revision/release record or a change event clearly linked to the original release.

Example metadata structure:

```yaml
release:
  id: checkout-prod-2026-11-30-03
  service: checkout-api
  environment: production
  artifact:
    image: registry.example.test/checkout
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
    sourceCommit: REPLACE_WITH_COMMIT
    buildId: build-1842
  configuration:
    bundleRevision: checkout-config-r42
    resolvedDigest: sha256:REPLACE_WITH_CONFIG_DIGEST
    configMapName: checkout-config-r42
  secrets:
    - provider: vault
      reference: production/checkout/database
      versionId: "42"
      kubernetesSecretName: checkout-db-credentials-v42
    - provider: cloud-secret-manager
      reference: production/checkout/payment-client
      versionId: "17"
  featureFlags:
    snapshotRevision: checkout-flags-r18
  data:
    schemaVersion: 12
    migrationId: checkout-expand-012
  rollout:
    strategy: Canary
    steps: [5, 20, 50, 100]
  approval:
    changeId: CHG-1842
    approvedBy: release-approver
```

The digest, commit, path, version, and approval values above are illustrative placeholders only. The manifest contains no secret values. Store secret references only when access to that metadata is controlled.

### 4.2. Manifests must connect to runtime instances

Each Pod/instance should be traceable back to its release ID and config revision using labels/annotations or platform metadata. Startup logs should record the release ID, truncated artifact digest, config revision, and resolved secret version ID/opaque reference.

Do not log sensitive config values or dump the entire environment. If the application needs to report running config, diagnostics endpoints must return only permitted metadata and be protected.

### 4.3. Do not modify a manifest after release

If a secret is rotated mid-rollout, record a rotation event with old/new versions, timestamp, Pod scope, and reason. Do not silently update an old release manifest because it destroys the ability to determine which Pod ran which version at a given point in time.

## 5. Kubernetes ConfigMap and Secret

### 5.1. ConfigMap for non-secret config

ConfigMaps suit non-secret configuration data. You can create versioned ConfigMaps with `immutable: true` to prevent in-place content edits.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config-r42
  namespace: production
  labels:
    app: checkout-api
    config-revision: r42
immutable: true
data:
  LOG_LEVEL: "info"
  PAYMENT_TIMEOUT_MS: "700"
  CACHE_TTL_SECONDS: "60"
  ORDER_SCHEMA_VERSION: "12"
```

When changing config, create `checkout-config-r43` and update the Pod template to reference the new revision. Do not edit ConfigMap r42 while it is in use by a previous release.

### 5.2. Secret objects

A Kubernetes Secret is an API object for supplying sensitive data to workloads. Secret manifests must be managed via a pipeline/provider with appropriate permissions. Do not commit Base64-encoded secret values to public repositories, or to private repositories if policy forbids it.

If the organization manages versioned Secret objects, use versioned names like `checkout-db-credentials-v42` and mark them immutable when the rotation workflow creates new objects. Ensure namespace/Secret read permissions are granted only to the workloads and operators that need them.

### 5.3. Deployment referencing specific versions

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        release-id: checkout-prod-2026-11-30-03
      annotations:
        release.example.com/config-revision: checkout-config-r42
        release.example.com/secret-version-set: checkout-secrets-r17-r42
    spec:
      serviceAccountName: checkout-api
      containers:
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          envFrom:
            - configMapRef:
                name: checkout-config-r42
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credentials-v42
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: checkout-db-credentials-v42
                  key: password
```

The Secret name in the example is a versioned reference. The `secret-version-set` annotation is a composite ID containing no secret values; it must be generated from verified release metadata. Do not place secret values or unkeyed password hashes into annotations.

### 5.4. Config checksums and rollout triggers

Some pipelines attach a checksum of non-secret config to Pod template annotations to trigger a rollout when content changes. When using versioned immutable ConfigMaps, changing the ConfigMap name in the Pod template already changes the template and triggers a rollout.

If using checksums, compute them only from rendered non-secret content. Do not mechanically put `sha256(secret)` in annotations: low-entropy secrets can be guessed from the hash. For secrets, use a provider version ID or an opaque revision issued by the secret manager.

### 5.5. ConfigMap/Secret updates do not mean the process reloaded

- Values injected via environment variables are read when the process/container starts; updating a ConfigMap/Secret does not modify the environment of running processes.
- Projected volume mounts can update content after a delay; the application still needs to re-read the file or support reloading.
- Mounting via `subPath` does not receive automatic updates in the way standard projected volumes do.
- Secret CSI rotation depends on the driver/provider and rotation settings; file changes do not guarantee the application reloads automatically.
- Some libraries read config once at startup, requiring a rollout/restart to apply a new revision.

The workflow must explicitly define whether a config change triggers a Pod rollout, the application hot-reloads, or a controller performs a restart. Do not assume all mount types update the runtime in the same way.

## 6. External secret managers and workload identity

### 6.1. Retrieving secrets from a dedicated system

Common options:

- Cloud provider's cloud secret manager.
- Vault or internal secret manager.
- External Secrets Operator syncing secrets into Kubernetes Secrets.
- Secrets Store CSI Driver mounting secrets from the provider into Pods.
- Workload identity/federated identity so workloads receive short-lived credentials without storing static cloud keys.

Choose a mechanism suited to the platform, threat model, and rotation requirements. Avoid creating multiple copies of a secret unnecessarily; each copy increases the attack surface and complicates revocation.

### 6.2. Pin versions instead of floating aliases

Secret managers typically support version IDs or aliases like `current`, `latest`, `AWSCURRENT` depending on the provider. Aliases are convenient for rotation but can change without a new release.

For releases requiring reproducibility and rollback, store the specific resolved version ID. If intentionally using dynamic aliases, document this as dynamic secret binding, track rotation events, and record the actual version each workload received.

Do not record `latest` as proof of a specific version. By the time of investigation, the alias may already point to another version.

### 6.3. Workload identity

Prefer identity bound to the workload (such as a Kubernetes service account linked to a cloud IAM role) to grant access to the exact secret path. Policies should restrict:

- Which namespace/service account may read which secrets.
- Which environment may access which provider/path.
- Separate read-only, rotation, and administrative permissions.
- Time-limited tokens issued automatically whenever possible.
- Audit logs recording identity and secret version access.

Do not use a single static cloud credential with permission to read all secrets across every Pod in the cluster.

### 6.4. External Secrets Operator and CSI

With External Secrets Operator, a controller can sync data from the provider into a Kubernetes Secret according to a refresh policy. With a CSI driver, secrets can be mounted directly into the Pod. Version pinning, refresh, and rotation behavior depend on the specific provider/controller/driver version and configuration.

Before using in production, verify:

- How a specific version ID is specified.
- How refresh works when an alias/version changes.
- Where secrets are stored and whether they are encrypted at rest.
- Whether Pods receive updates via file or require a restart.
- What happens when the provider is unavailable or permissions are revoked.
- How long old secret versions are retained and who can access them.

## 7. Binding config/secret revisions to deployment strategies

### 7.1. Recreate

Recreate stops old Pods before creating new Pods. Before starting:

- Verify the config revision and secret version exist.
- Check that the new credential is provisioned by the provider and readable by the workload identity.
- Validate config in the corresponding environment.
- Keep the old release manifest and versions during the rollback window.
- Determine whether falling back to the old config/secret is possible if new Pods fail to start.

Because downtime occurs, avoid discovering missing keys or wrong credentials only after all old replicas have stopped. You can preflight secret access and config validation with a separate check job/Pod with restricted permissions.

### 7.2. Rolling Update

Old and new Pods run concurrently during rollout. Ensure:

- Old Pods continue using the old config/secret revision.
- New Pods use the new revision accurately.
- Both credential sets are valid during the overlap period if they access the same dependency.
- Config changes do not cause old Pods to lose permissions before draining completes.
- Rollback retains old config/secrets long enough.

Do not mutate a shared Secret in place if old and new Pods need different versions. Creating separate objects/revisions makes it clear which Pod uses which credential set.

### 7.3. Blue-Green

Blue and Green can coexist with separate config/secret revisions:

- Blue references config r42/secret v42.
- Green references config r43/secret v43.
- Before cutover, verify both permission sets and dependency compatibility.
- After cutover, keep Blue with the old revision during the rollback window.
- If secret v42 was revoked due to a security incident, do not shift traffic back to Blue simply because Blue is the old version; use a safe new credential or roll forward.

### 7.4. Canary

Canary sends only a portion of traffic to the candidate, but candidate Pods can produce side effects or use broader-scoped secrets. You should:

- Attach separate release/config/secret revisions to the candidate.
- Limit IAM scope and blast radius.
- Monitor metrics by release ID/config revision.
- Check feature flag snapshots and config drift.
- When aborting, identify which secrets the candidate used and whether they need revocation/rotation.

### 7.5. Comparison table

| Strategy | How revisions are bound | Points to check |
|---|---|---|
| Recreate | One new release manifest for all Pods | New config/secret must be ready before stopping old Pods |
| Rolling Update | New Pod template references new config/secret revision | Old/new credentials must overlap; old Pods keep old revision |
| Blue-Green | Blue and Green have independent revision sets | Keep old set for rollback, but never use a compromised credential |
| Canary | Candidate has its own revision and small traffic share | Measure per candidate; restrict permissions and monitor secret access |

## 8. Safe secret rotation

Secret rotation is a runtime change that can affect availability just like a release. It requires coordinating the provider, application, connection pools, and deployment.

### 8.1. Rotation with overlap

For credentials supporting multiple simultaneous keys/credentials, the process typically includes:

1. Create the new credential without revoking the old credential yet.
2. Grant appropriately scoped permissions to the new credential.
3. Create a new secret version in the provider.
4. Deploy/reload workloads to use the new version.
5. Verify new connections/authentication succeed across all replicas.
6. Monitor authentication errors, connection pools, and access audits.
7. Confirm no workloads remain using the old credential.
8. Revoke the old credential and record the rotation event.

Overlap reduces risk in Rolling Update/Blue-Green because old Pods still need the old credential while new Pods start. If the provider does not support two simultaneous credentials, a maintenance plan or alternative switching mechanism is required.

### 8.2. Non-overlapping rotation

Some keys/certificates or providers allow only one active key. In that case:

- Define the exact cutover time and the clients using the key.
- Use dual-key verification or a key ring if supported by the application.
- Prepare a synchronized rollout/reload and run health checks immediately after the change.
- Keep an emergency rotation plan if the new key fails.
- For a compromised key, prioritize revocation/containment per security policy; do not extend overlap merely for rollback convenience.

### 8.3. Database credentials

For database users/passwords, you can create a new user with equivalent but scoped permissions, update workloads to use the new credential, verify connection pools have switched over, and then disable the old user. Do not delete the old user immediately after one new Pod connects successfully; confirm all replicas, workers, cron jobs, and migration runners have switched.

### 8.4. TLS certificates and signing keys

Certificate rotation must account for:

- Old and new trust bundles/CAs both trusted during the transition period if needed.
- Certificate chain, SAN, expiry, and clock skew.
- Client/server reload behavior.
- Whether existing connections must reconnect to use the new certificate.
- Signing key rotation must keep the old public key long enough to verify previously issued tokens.

Do not revoke the old public key before valid tokens issued with that key expire or a compatible verification mechanism is in place.

## 9. Are config and secret rollbacks safe?

Rolling back the application binary, config, and secret are three related decisions that do not necessarily have to be reversed simultaneously.

### 9.1. Config rollback

Old config may no longer fit the current schema or dependencies. Before pointing back to an old revision, check:

- Keys/enums are still supported by the running binary.
- Old endpoints/services still exist.
- Timeouts/concurrency will not cause overload.
- Feature flags can be turned off without losing state.
- Config does not require a removed schema or changed API.

### 9.2. Secret rollback

Old secret versions are not always permitted to be reused:

- The old credential may have been revoked or expired.
- The old key may have been compromised.
- The provider may have changed permissions or policies.
- The old certificate may no longer be trusted.
- The old secret version may have been deleted under retention policies.

If the old version is unsafe, do not restore it just to return the release to a prior state. You can roll back the binary/config while keeping the new secret, or roll forward the binary to be compatible with the new credential.

### 9.3. Compatibility matrix

| Binary | Config | Secret | Assessment |
|---|---|---|---|
| Old | Old | Old still valid | Can roll back if schema/data are compatible |
| Old | New | New | Use only if the old binary supports the new config and credential |
| New | Old | Old | Use only if the new code still supports the old revision and the secret is still safe |
| New | New | New | Intended release set; still requires health/functional gates |
| Old | Old | Old revoked/compromised | Do not roll back the entire version set; a safe new credential is required |
| Old | Old | New secret | Can be a binary rollback option keeping the new credential if compatibility is verified |

### 9.4. Rollback record

When rolling back, clearly record the actual artifact/config/secret versions after the action. For example, `binary=old`, `config=r42`, `secret=v43` is an intentional combination; do not label it generically as "old release" if the components do not belong to the same revision.

## 10. Runtime traceability and config drift

### 10.1. Metadata needed on each instance

At minimum, you should be able to identify:

- Service, environment, namespace, and workload identity.
- Pod UID/instance ID and node/region.
- Release ID and artifact digest.
- Config revision and resolved config bundle digest.
- Resolved secret provider/version ID or opaque reference.
- Feature flag snapshot/revision.
- Startup time, last reload/rotation time, and deployment campaign.

Do not turn all metadata into label selectors. Use labels for fields with bounded cardinality that need frequent querying; use annotations, logs, or a release inventory for detailed information.

### 10.2. Startup and reload logs

Example safe log:

```json
{
  "event": "runtime_configuration_loaded",
  "service": "checkout-api",
  "release_id": "checkout-prod-2026-11-30-03",
  "artifact_digest": "sha256:...",
  "config_revision": "checkout-config-r42",
  "secret_version_refs": ["vault:version-42", "cloud-sm:version-17"],
  "feature_flag_revision": "checkout-flags-r18"
}
```

Do not log usernames/passwords, tokens, private keys, certificate private material, or the entire environment. If secret references are also topology-sensitive, log opaque IDs instead of paths.

### 10.3. Detecting drift

Config drift occurs when the runtime differs from the revision declared by the release manifest, for example:

- An operator edits a ConfigMap directly.
- A secret manager alias switches to a new version outside a campaign.
- A feature flag is changed via a dashboard.
- Helm/GitOps desired state differs from live state.
- An old Pod remains running after a rollout is marked complete.
- A worker/cron job uses a different credential or config revision than the main API.

Detect drift by comparing desired revisions, live object metadata, and runtime-reported revisions. Do not read secret values to compare; use provider version IDs or safe metadata.

### 10.4. Audit trail

Record who changed config, secret versions, feature flags, or policies; when; from where; reason/change ID; approval; old/new revisions; affected workloads; and validation results. Audit logs need appropriate access controls and retention, avoiding sensitive payloads.

## 11. Protecting secrets in pipelines and clusters

### 11.1. CI/CD

- Use the CI runner's secret store/short-lived tokens.
- Do not pass secrets via command arguments or echo/debug output.
- Log masking is a secondary defense; it does not replace avoiding printing secrets.
- Do not cache artifacts containing rendered secrets.
- Separate permissions for building artifacts, deploying config, and reading production secrets.
- Use approvals/environment protection for actions accessing production secrets.
- Revoke runner tokens after the job or use time-limited identities.

### 11.2. Kubernetes

- Enable encryption at rest for Secrets in the datastore per platform requirements.
- Apply least-privilege RBAC; restrict `get/list/watch` on Secrets.
- Isolate namespaces and service accounts by workload/environment.
- Restrict shell/exec access into production Pods.
- Use NetworkPolicy/egress controls where appropriate to reduce exfiltration risk.
- Do not mount every Secret into every container; expose only necessary keys.
- Do not put Secrets into labels, annotations, event messages, or crash dumps.

### 11.3. Do not confuse Base64 with encryption

A Secret manifest like:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: example
type: Opaque
data:
  password: BASE64_ENCODED_VALUE
```

`BASE64_ENCODED_VALUE` is only an illustrative placeholder. Base64 can be decoded directly. Protecting Secrets requires encryption at rest, RBAC, auditing, transport security, and read access controls.

### 11.4. Secret scanning and policy gates

Pipelines should scan source, manifests, artifacts, and generated outputs to detect accidentally committed secrets. When a real secret is found in a repository/log, removing it from history is not enough: the credential must be revoked/rotated because the value may already have been copied.

## 12. Example release workflow binding config and secret versions

Suppose `checkout-api` needs to increase the payment timeout and rotate the database password.

### 12.1. Preparation

1. Create config revision `checkout-config-r43`, containing only non-secret values.
2. Validate the new timeout and run integration tests with staging config.
3. Create the new DB credential `v43` in the secret manager; keep `v42` active during the overlap window.
4. Confirm staging/production service accounts have permission to read the exact references.
5. Build the image and pin the immutable digest.
6. Create the release manifest linking image digest, config r43, secret v43, schema version, and change approval.

### 12.2. Deploy

1. Canary the candidate with the pinned image digest and config/secret revisions.
2. Check that startup logs contain only safe metadata.
3. Confirm DB connectivity using credential v43 and monitor authentication error metrics.
4. Compare candidate/stable on latency, errors, DB pool, and business success.
5. Increase traffic in waves as quality gates pass.
6. Once all Pods/workers are using v43, check access logs to ensure no workload is still using v42.
7. Revoke v42 per the rotation policy and record the rotation event.

### 12.3. If the candidate fails

- Pause/roll back traffic per the release gate.
- If the old binary is compatible with credential v43, keep secret v43 and roll back only the necessary binary/config.
- If the old binary only supports v42 and v42 is still safe, roll back the entire revision set per the runbook.
- If v42 was compromised/revoked, do not reuse it; roll forward binary/config for v43 compatibility or issue another safe credential.
- Record the actual post-rollback state in the release record.

## 13. Cross-environment promotion process

### 13.1. Promote artifact, resolve environment config

Usually, the same artifact digest should be promoted across dev → staging → production to minimize binary differences. Each environment has its own config overlay and secret reference. Each environment's release manifest must record the specific resolved config revision and secret version ID.

Do not copy staging secrets to production. Do not rebuild a separate image for production just to embed config; doing so breaks the ability to prove the tested artifact is the deployed artifact.

### 13.2. Environment approval

Before promotion, verify:

- The artifact digest passed tests and scans.
- The config revision is reviewed, validated, and bound to the correct environment.
- Secret references/versions exist, access permissions are correct, and the rotation window is appropriate.
- Schema/migrations are compatible with the application version.
- Feature flag snapshots and routing policies are approved.
- Rollback manifests/revisions remain available.

### 13.3. Config promotion vs. config copying

Promote a verified config bundle or generate an environment-specific resolved revision from a controlled source. Do not blindly copy live config from staging to production because endpoints, limits, feature flags, and security policies may differ.

## 14. Runbook for tracing a Pod

When investigating an error on an instance:

1. Collect Pod UID, namespace, node, region, and timestamp.
2. Identify the release ID and actual image digest.
3. Read the config revision and resolved config digest from metadata.
4. Look up the secret provider/version ID resolved by the workload; do not read/put the value into the ticket.
5. Check the feature flag snapshot and config reload/rotation events.
6. Cross-check against the deployment campaign, approvals, and Git/config commits.
7. Compare with a stable Pod or a Pod in another region.
8. Check for drift between desired state and live/runtime state.
9. Record conclusions using IDs/revisions, not secret material.

If the secret manager does not retain version IDs or the workload only uses floating aliases without recording the resolved version, the conclusion about the secret at failure time may be indeterminable. Document the evidence gap and add version auditing for future releases.

## 15. Practical exercise: tracing and rolling back config/secret revisions

Perform in Kubernetes staging or a test cloud environment. Use mock credentials, never production secrets.

1. **Create config r1.** Define timeout, log level, and cache TTL; validate schema.
2. **Create secret v1.** Store a mock password in the secret manager or staging Kubernetes Secret; record the opaque version ID.
3. **Create release manifest.** Link image digest, config r1, secret v1, environment, and release ID.
4. **Deploy stable.** Attach release/config metadata to the Pod template; verify Pods report the right revision.
5. **Create config r2.** Change one non-secret value and create a new immutable ConfigMap.
6. **Rotate secret v2.** Create a new credential with overlap; create a new Secret object/reference version.
7. **Canary/rolling deploy.** Move a subset of Pods to the image/config r2/secret v2; verify stable still uses r1/v1.
8. **Observe.** Compare authentication errors, latency, connection pools, config revisions, and release IDs per Pod.
9. **Simulate drift.** Change a feature flag/config outside the campaign; verify the drift detector flags it and logs actor/revision.
10. **Practice rollback.** Roll back binary/config per compatibility; decide whether to keep v2 or return to v1 based on credential validity/security.
11. **Complete rotation.** Confirm no workloads remain on v1, then revoke the old mock credential.
12. **Trace.** From a log/Pod UID, find the artifact digest, config revision, secret version ID, and approval.

Result table:

| Field | Stable | Candidate/rollback |
|---|---|---|
| Release ID | … | … |
| Artifact digest | … | … |
| Source commit/build ID | … | … |
| Config revision/digest | … | … |
| Secret provider/version ID | … | … |
| Feature flag revision | … | … |
| Schema/migration version | … | … |
| Pod UID/region | … | … |
| Credential authentication result | … | … |
| Config drift detected | … | … |
| Rollback compatibility | … | … |
| Approval/change record | … | … |

**Completion criteria:** learners can trace a Pod back to its artifact, config revision, and secret version ID; prove old/new Pods used the correct revision sets during rollout; detect config drift; roll back binary/config without reusing a revoked or compromised secret; and keep audit records free of secret values.

## 16. Pre-release checklist

- [ ] Image/package is pinned by immutable digest or checksum.
- [ ] Non-secret config has revisions, schema validation, and an owner.
- [ ] Config snapshots are not overwritten in place during the rollback window.
- [ ] Environment-specific resolved config is stored and reproducible.
- [ ] Secrets live in an approved secret manager/provider or mechanism.
- [ ] Release records store only secret references/version IDs, never secret values.
- [ ] Base64, log masking, or unkeyed hashes are not relied upon as secret security controls.
- [ ] Workload identity/RBAC restricts read permissions to only the necessary secrets.
- [ ] Secret version/alias behavior and rotation policies have been verified.
- [ ] It is known whether config/secret changes require a restart or app hot-reload.
- [ ] ConfigMap/Secret mount behavior (`env`, volume, `subPath`, CSI) has been tested.
- [ ] Pod templates safely bind release ID/config revision and secret version references.
- [ ] Metrics/logs/traces can distinguish stable from candidate without exposing sensitive data.
- [ ] Rotation has an overlap or cutover plan and confirms no old consumers remain.
- [ ] The rollback matrix evaluates binary, config, secret, schema, and feature flags separately.
- [ ] Compromised secrets are revoked/rotated rather than rolled back to old versions.
- [ ] Drift detection and audit trails are enabled for out-of-band changes.
- [ ] Tracing a Pod and rolling back have been rehearsed in staging.

**Operational principle:** every deployment needs a release record linking artifact digest, config revision, secret version ID, and environment. Keep configuration reproducible, manage secrets in an audited provider, pin or record resolved versions, and trace runtime state with safe metadata. During rollback, evaluate each component individually so you never restore an expired, revoked, or exposed credential.
