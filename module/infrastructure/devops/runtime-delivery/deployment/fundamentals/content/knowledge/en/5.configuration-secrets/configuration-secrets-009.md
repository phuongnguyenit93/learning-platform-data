# Tracing Configuration Versions Without Logging Sensitive Values

When an application fails after a deployment, the question is rarely just which source code version is running. Operations teams also need to know which configuration the application received, which secret version it references, when those changes were applied, and who executed them. Recording only an environment name or dumping all environment variables into logs often fails to provide enough detail to reproduce an incident—while logging sensitive configuration values can expose passwords, tokens, and access keys.

A reliable deployment process must **identify configuration and secret versions using safe metadata**, then link those identifiers to the artifact, release, and running workload. You should be able to trace provenance, revisions, timestamps, actor identities, and application outcomes without recording secret values.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this ties configuration and secret management together with artifacts, target environments, CI/CD automation, post-release verification, and recovery. The goal is to answer accurately: *"Which configuration and secret versions did this release run with?"* while keeping sensitive data protected.

## 1. Distinguishing Configuration and Secrets

**Configuration** describes how an application behaves in an environment. Examples include:

- Dependent service addresses, queue names, or bucket names.
- Timeouts, retry limits, worker counts, and processing thresholds.
- Feature flags, operational modes, and routing policies.
- Log levels, listening ports, and non-secret connection parameters.

**Secrets** are information that must be protected because anyone possessing them can authenticate, decrypt, or access resources. Examples include:

- Database passwords and API access tokens.
- Private keys, certificates with private keys, and signing keys.
- Service account credentials.
- Encryption keys or credentials used to access data management systems.

The boundary depends on usage. A connection URL may embed a username and password; in that case, the entire URL string must be handled as a secret. Similarly, an endpoint name may be non-sensitive in one environment yet reveal sensitive internal topology in another. Classification policies should be driven by exposure impact.

| Attribute | Regular Configuration | Secret |
|---|---|---|
| Purpose | Control application behavior and connectivity | Grant permissions, authenticate, decrypt, or sign |
| Examples | Timeouts, queue names, feature flags | Passwords, tokens, private keys |
| Where managed | Controlled Git, config repositories, or config management systems | Secret manager, vault, or dedicated secret mechanism |
| Identification | Commit, revision, version, or bundle digest | Secret identifier and system-issued version ID |
| Logged in plaintext? | Only when classified safe and genuinely needed | Never |
| Traceability | Revision, source, timestamp, and non-sensitive fingerprint | Reference, version ID, access events, and rotation history |

Never place secrets inside a regular configuration file and then treat the whole file as safe to log. Separating data by sensitivity enables appropriate access control, storage, and auditing.

## 2. Why Trace Configuration Versions?

A release may deploy the exact same image with different configurations. For instance, staging connects to a test database while production connects to the live database cluster. Changing a timeout, endpoint, feature flag, or service permission can also alter application behavior without rebuilding the artifact.

Configuration tracing helps:

- **Reproduce incidents:** know exactly which revision was active when errors began.
- **Compare environments:** verify intentional differences between staging and production while spotting unintended divergence.
- **Audit changes:** know who changed configuration, who approved it, which pipeline applied it, and when.
- **Verify releases:** compare desired configuration against what the workload actually loaded.
- **Recover cleanly:** locate the prior configuration revision and assess compatibility before reapplying it.
- **Manage secret rotation:** know whether workloads moved to the new secret version or remain on an older version.

Without identifiers, operators may only know *"production is running the latest configuration."* The label *"latest"* is far too ambiguous when configuration changes repeatedly, instances update asynchronously, or a rollout partially fails.

## 3. Identifying Configuration Versions

A configuration version needs a stable identifier tied to its contents and provenance. Implementation depends on the system.

### Git Revisions

If regular configuration is managed in Git, the commit SHA pinpoints the exact approved revision. The release record should capture repository, configuration path, commit, and target environment.

Example:

~~~text
repository: platform-config
path: environments/production/orders-api
revision: 8f31a2c...
environment: production
~~~

Never record only a branch name like **`main`** or **`release`**. Branches are mutable pointers that advance to newer commits. Specific commit SHAs preserve the exact historical content that was applied.

### Config Bundle Versions

Some systems package multiple configuration files into a bundle. A bundle can have a system-assigned version ID or a digest computed over canonicalized contents. Record:

- Bundle name and environment.
- Revision or version ID.
- Generating source and pipeline run.
- Creation and application timestamps.
- Configuration schema version.

If a bundle combines regular configuration and secrets, never compute a fingerprint by hashing the entire content and placing that hash into logs or public metadata. Instead, separate secrets into references and compute fingerprints strictly over configuration already classified as non-sensitive.

### Fingerprints for Non-Sensitive Configuration

A fingerprint is an identifier derived from configuration content. It helps compare two configuration sets without storing the full configuration inside release records. Generating a fingerprint should follow these steps:

1. Classify and strip secrets, tokens, passwords, private keys, and other sensitive data.
2. Canonicalize structure so key ordering, whitespace, or formatting variations do not alter the digest unintentionally.
3. Compute a digest over the canonicalized non-sensitive data.
4. Store the algorithm, data scope, and digest alongside the revision.

A fingerprint does not replace revision or provenance tracking. Two configurations sharing a fingerprint are not guaranteed to match on stripped fields, nor does a fingerprint prove who approved them.

**Never hash secret values directly to create public fingerprints.** Low-entropy secrets let anyone viewing the hash test common values or run dictionary attacks. Even a public salt does not eliminate offline guessing risks. Normally, rely on the secret manager's version ID rather than trying to prove secret values via logged hashes.

## 4. Identifying Secret Versions Without Storing Values

Secret managers typically assign a stable logical name and one or more version IDs. The logical name states which credential the application needs; the version ID identifies the specific managed secret revision.

Example metadata to store:

~~~yaml
secretReferences:
  - name: orders-db-credential
    provider: secret-manager
    reference: production/orders-api/database
    versionId: "42"
    rotationStatus: active
~~~

This metadata contains no password. It records only the secret provider, logical reference, and version ID. In some systems, version IDs are opaque strings; do not attempt to parse internal meaning from them unless documented by the provider.

### Logical Names and Aliases

Secret managers often support aliases like **`current`**, **`latest`**, **`active`**, or similar labels pointing to the active version. Aliases are convenient when applications always want the live secret, yet aliases shift to new versions after rotation.

To investigate a past release, you need the concrete version ID issued to the workload at that time. Recording only the alias **`current`** cannot tell you which specific secret version ran once the alias moves.

### Version IDs and Rotation Events

When a secret rotates, the system should generate a new version and record the change event. Metadata can include:

- Controlled logical name or reference of the secret.
- Old and new version IDs, if policy allows recording both identifiers.
- Creation and activation timestamps for the new version.
- Identity or automated process executing the rotation.
- Scope of applications or workloads permitted to use it.
- Post-rotation verification outcome.

Never record old or new secret values, tokens, passwords, private keys, or secret-bearing response payloads in audit events.

## 5. Release Records Linking Artifacts, Configuration, and Secrets

To trace a release, maintain an immutable release record or one with an explicit audit trail. The record ties together the artifact, configuration revision, secret versions, environment, pipeline, and verification result.

Abbreviated example record:

~~~yaml
release:
  id: orders-api-prod-2026-12-02-015
  service: orders-api
  environment: production
  artifact:
    image: registry.example.com/orders-api
    digest: sha256:4d3f...full-digest
    sourceCommit: a91c72e...commit
  configuration:
    repository: platform-config
    path: environments/production/orders-api
    revision: 8f31a2c...commit
    schemaVersion: "3"
    nonSensitiveFingerprint:
      algorithm: sha256
      value: 2ab7...fingerprint
  secretReferences:
    - name: orders-db-credential
      provider: secret-manager
      reference: production/orders-api/database
      versionId: "42"
    - name: payment-api-token
      provider: secret-manager
      reference: production/orders-api/payment
      versionId: "17"
  deployment:
    pipelineRun: deploy-5821
    workloadRevision: orders-api-86f7d9
    startedAt: "2026-12-02T08:15:00Z"
    verifiedAt: "2026-12-02T08:19:30Z"
    result: verified
~~~

Truncated digests, commits, and version IDs above are illustrative only. Actual records should store full values returned by registries, Git, and secret managers. Never put secret values into release records, even if the record store is private.

Release records should reside where access is restricted, change history is preserved, and retention aligns with policy. Even without secrets, metadata can reveal internal topology, service names, or environment paths; classify and protect metadata according to organizational policy.

## 6. Traceability Workflow in CI/CD

A pipeline can manage configuration and secrets through this sequence:

1. **Select source revisions:** pinpoint the approved application commit and configuration commit for the environment.
2. **Build artifact:** produce the image or package, push it to the registry, and record its digest.
3. **Validate configuration:** check schema, data types, required fields, value bounds, and environment rules.
4. **Validate secret references:** verify the workload has permission to fetch required secrets and that referenced versions exist or aliases resolve properly.
5. **Create release record:** log artifact digest, config revision, non-sensitive fingerprint, and secret version IDs.
6. **Deploy:** deliver configuration and secret references through a protected runtime mechanism.
7. **Verify at runtime:** confirm the workload loaded the intended configuration revision and uses the expected secret versions.
8. **Record outcome:** store timestamp, workload revision, pipeline identity, rollout status, and smoke test results.

The diagram below illustrates the relationships between steps:

~~~mermaid
flowchart TD
    A["Source code and config revision"] --> B["Build artifact"]
    B --> C["Artifact digest"]
    A --> D["Validate configuration"]
    D --> E["Config revision and safe fingerprint"]
    F["Secret manager"] --> G["Secret version ID"]
    C --> H["Release record"]
    E --> H
    G --> H
    H --> I["Deploy workload"]
    I --> J["Runtime verification"]
    J --> K["Audit and release evidence"]
~~~

Pipelines should pass identifiers and references between stages. Avoid dumping full environments or rendering files containing secrets and archiving them as debug artifacts. If rendered configuration must be saved, strip secrets first and verify no sensitive fields remain encoded or nested inside other strings.

## 7. Managing Configuration in Kubernetes

Kubernetes provides **ConfigMap** for non-secret configuration data and **Secret** for sensitive data. Both resource types can be referenced by Pods or containers, though their limitations and update semantics must be understood.

### ConfigMap

ConfigMaps store non-secret settings such as queue names or timeouts. They can be exposed as environment variables or mounted as files.

ConfigMap metadata includes fields like `UID` and `resourceVersion`. **`resourceVersion`** is an API-server concurrency/version token used for change-watching and synchronization. It should not be treated as a durable semantic release version across clusters or environments. Add explicit release-managed revision metadata, such as a configuration commit or release ID.

### Secret

Kubernetes Secrets supply sensitive data to workloads. Values in YAML representation are typically Base64-encoded; Base64 is merely an encoding format, **not security encryption**. Configure encryption at rest for Secret data in etcd, enforce least-privilege RBAC, enable appropriate auditing, and consider integrating an external secret manager.

Avoid overwriting a fixed-named Secret in place with no version trail. Use release- or version-scoped names, or use an external secret controller that syncs a specific version from a secret manager. Ensure resource names and annotations never embed secret values.

### Do Configuration Updates Immediately Update Running Processes?

Behavior depends on how the application consumes configuration:

- Environment variables injected at container startup normally do not update inside running processes. New Pods or workload restarts are required to load new values.
- ConfigMaps or Secrets mounted as volumes are updated by kubelet after a propagation delay, but the application must re-read files or support reloading.
- Mounting via `subPath` does not receive automatic updates like standard volume mounts.
- Applications may cache configuration in memory; a file changing on disk does not mean the application uses the new value yet.

Therefore, after modifying a ConfigMap or Secret, verify both the resource state and the application state. Controlled rollouts or explicit reload mechanisms ensure all replicas run the intended revision.

## 8. Runtime Tracing Without Exposing Secrets

At startup, an application can log safe metadata to correlate logs with release records. Example:

~~~json
{
  "event": "application_started",
  "service": "orders-api",
  "environment": "production",
  "release_id": "orders-api-prod-2026-12-02-015",
  "artifact_digest": "sha256:4d3f...full-digest",
  "config_revision": "8f31a2c...commit",
  "config_schema_version": "3",
  "secret_versions": {
    "orders-db-credential": "42",
    "payment-api-token": "17"
  }
}
~~~

This example records only version IDs, never secret values. In practice, log references or version IDs only when permitted by security policy; if secret names or versions reveal sensitive context, use controlled internal identifiers instead.

Startup logs aid investigation, but avoid placing high-cardinality revision metadata onto metric labels, as that drives cardinality explosion. For metrics, stick to stable labels such as service, environment, and release channel; detailed revision metadata belongs in logs, traces, or release records.

### Fields That Must Never Be Logged

- Environment variable values containing passwords, tokens, or keys.
- Contents of Secret files, private keys, credential JSONs, or connection strings with passwords.
- Authentication headers, session cookies, or request bodies carrying secrets.
- SDK or client debug dumps that may expose request/response credentials.
- Entire configuration objects before sensitive fields have been classified and stripped.

When diagnosing authentication errors, log error category, error code, target service name, and correlation ID. Never log tokens or passwords for *"easier debugging."* Apply redaction filters across the application, logging agents, and log ingestion pipelines because secrets can enter at multiple layers.

## 9. Change Auditing and Access Control

A useful audit trail answers who did what, when, where, and with what outcome. Audit events for configuration or secret changes may include:

- Identity of the user, service account, or pipeline performing the action.
- Controlled resource name or reference.
- Action: create version, update alias, approve, read, or revoke.
- Old and new version IDs if allowed by policy.
- Timestamp, environment, request ID, and request origin.
- Success/failure outcome and non-sensitive reason code.

Separate permissions by role:

- Configuration authors do not automatically get read access to production secrets.
- Deployment pipelines fetch only secrets required for the target workload and environment.
- Workloads read only their own secrets and cannot list the entire secret store.
- Operators inspect metadata and audit trails per role without viewing raw secret values.
- Write, delete, or alias-mutation permissions on secrets must be tightly restricted and monitored.

Audit logs require integrity protection, synchronized timestamps, and proper retention policies. Avoid writing secret-bearing request payloads into audit trails. When an investigation requires reading a secret value, grant access only via a controlled, separately audited process.

## 10. Rotation, Rollback, and Recovery

Secret rotation replaces a credential with a new version. This runtime change can impact the application even when the image and config revision remain unchanged.

A safe rotation sequence generally includes:

1. Creating a new secret version in the secret manager.
2. Configuring the target system to accept the new credential; for two-sided credentials, coordinate updates across issuer and consumer.
3. Updating the reference or version ID for the workload.
4. Restarting or reloading the application via the designed mechanism.
5. Verifying connectivity and business transactions with the new credential.
6. Revoking the old version once confirmed no legitimate workloads still use it.
7. Recording the release record and audit events for the rotation.

Do not revoke the old secret prematurely while replicas still run the old version. Conversely, keeping the old secret alive indefinitely widens the risk surface. Track workload migration progress and schedule revocation deliberately.

Configuration rollbacks also require compatibility checks. An older revision may point to a decommissioned endpoint, re-enable a dangerous feature flag, or require a secret that was already revoked. Once a secret has rotated, reverting to an older version is safe only if that version remains valid and permitted by policy. Otherwise, roll forward with updated configuration or code.

Release records should capture artifact, config revision, and secret versions together for each release. Reverting only an image without reverting or verifying configuration and secrets may leave the system broken.

## 11. Example: Investigating a Post-Release Database Connection Error

An ordering service deployed at 08:15. Minutes later, several replicas reported database authentication failures. The image digest matched staging; operations initially suspected an application bug.

The release record showed:

| Component | Recorded Value |
|---|---|
| Artifact | Digest A |
| Config revision | Commit C |
| Non-sensitive config fingerprint | Fingerprint F |
| Database credential version | Version 42 |
| Payment token version | Version 17 |
| Workload revision | ReplicaSet R |

Secret manager audit logs revealed the database credential had just rotated from version 41 to 42. Several replicas still held version 41 because they had not yet been replaced, while the database had stopped accepting the old credential. This caused intermittent failures across replicas.

Operations can resolve the issue in order:

1. Correlate error timestamps with rotation and rollout events.
2. Verify which secret version each replica loaded using safe metadata or secret-controller telemetry.
3. Confirm the database accepts the new credential and verify workload permissions.
4. Complete the rollout or reload so all replicas adopt version 42.
5. Verify readiness, database connectivity, and ordering transactions.
6. Revoke version 41 once confirmed zero replicas still use it.
7. Document root cause, cutover timestamps, and outcome in the incident record.

No password ever needed to appear in logs to solve the outage. Version IDs, audit events, workload revisions, and connectivity checks gave all the clues needed to diagnose the mismatch.

## 12. Common Mistakes

**Dumping the full environment to investigate:** this risks exposing tokens, passwords, or connection strings. Log only variable names classified as safe and necessary revision metadata.

**Recording only branch names or the `latest` alias:** Git branches and secret aliases move. Record the exact commit SHA or concrete version ID that was applied.

**Using Kubernetes `resourceVersion` as the sole release version:** `resourceVersion` serves API synchronization and does not replace release IDs or cross-environment semantic revisions.

**Hashing secrets and logging the hashes:** low-entropy secrets can be guessed offline. Use secret manager version IDs and keep secret values inside dedicated stores.

**Assuming Kubernetes Secrets are secure because they use Base64:** Base64 is not encryption. Enforce encryption at rest, RBAC, auditing, and access controls.

**Checking only that the config file updated:** the application may still hold stale values in environment variables or in-memory caches. Verify live process state and critical transactions.

**Revoking the old secret immediately after rotation:** running replicas or jobs may not have switched versions yet. Track rollout completion before revoking.

## 13. Safe Traceability Checklist

- [ ] Each release has a unique release ID.
- [ ] Artifacts are recorded by digest and linked to source commits.
- [ ] Regular configuration carries a specific revision or version ID.
- [ ] Fingerprints are computed only from configuration stripped of sensitive fields.
- [ ] Secrets are referenced by logical name and version ID without storing values.
- [ ] Aliases like `current` or `latest` resolve to concrete version IDs at release time.
- [ ] Startup logs record release ID, config revision, and safe metadata.
- [ ] No secret values appear in logs, traces, metric labels, public manifests, or release records.
- [ ] Audits log actor identity, action, timestamp, and change outcome.
- [ ] Secret read permissions are restricted by workload and environment.
- [ ] Post-update verification confirms the application actually loaded the expected revisions and versions.
- [ ] Rotations and rollbacks check compatibility, transition windows, and revocation plans.

## Conclusion

Safe configuration traceability relies on revisions, version IDs, and release records rather than logging sensitive values. Regular configuration can be identified via commits, bundle versions, or non-sensitive fingerprints; secrets should be referenced by identifiers and version IDs issued by a secret management system. When pipelines link this metadata with artifact digests, workload revisions, audit events, and verification results, operations teams can reproduce and investigate releases accurately without exposing credentials.
