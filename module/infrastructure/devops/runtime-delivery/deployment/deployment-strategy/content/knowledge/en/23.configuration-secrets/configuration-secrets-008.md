# Controlled Configuration Rollback Without Restoring Revoked Secrets

> **Chapter: Configuration and Secrets.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or cloud platforms. This lesson focuses on a critical security boundary: **you can revert to an old configuration revision, but you must never accidentally reactivate a revoked or suspected compromised credential**.

## 1. Why can a configuration rollback create a security incident?

A release often changes the artifact, runtime configuration, and secret references at the same time. When the new version fails, operations may want to restore the previous configuration to return the service to a stable state. However, secrets have their own lifecycle: credentials may have been rotated, expired, revoked, or disabled due to suspected exposure.

Example:

1. Configuration revision 41 references database credential version 18.
2. The security team detects credential version 18 may have leaked and revokes it.
3. The deployment team creates configuration revision 42, using credential version 19 and changing a timeout.
4. The new release has a timeout bug, so the operator rolls configuration back to revision 41.
5. If the rollback restores secret reference version 18 as-is, the application may try to reuse a revoked credential.

The result can be an outage due to authentication failures. Worse, if the old credential has not yet been disabled across every target system, the rollback could reopen an access path that the security team intentionally closed.

Therefore, manage separately:

- **Configuration revision:** version of operational parameters.
- **Secret reference/version:** reference to a credential managed by the secret manager.
- **Secret lifecycle state:** active, rotation pending, revoked, expired, or compromised.
- **Release compatibility:** which artifact/config/secret combinations are permitted to run.

Configuration rollback may restore only values still valid under current policy. An old revision is historical reference, not automatic authorization to reactivate every credential ever used.

## 2. Distinguishing config rollback and secret rollback

| Concept | Scope | Can you revert to a previous revision? |
| --- | --- | --- |
| Config rollback | Timeouts, log levels, endpoints, concurrency, non-sensitive policies | Usually yes, after validating against current artifact/schema |
| Secret rotation | Replacing credential/key/certificate with a new version | Follows rotation workflow; must verify old credential is still permitted |
| Secret revocation | Disabling a credential or key | Must never be undone by config rollback |
| Secret recovery | Issuing a new credential after an incident or revocation | Create a new credential and update consumers |
| Release rollback | Shifting artifact/config/traffic back to a prior combination | Only when that combination remains safe and compatible |

Some organizations call reusing a prior credential a "secret rollback." That phrasing is misleading. If the old credential is still valid and unrevoked, you can temporarily switch back under a controlled procedure. If the credential is revoked/compromised, it must not be restored; a new credential must be issued and config references updated.

## 3. Invariant rule: revocation state overrides configuration history

The secret lifecycle is the authority on whether a credential is allowed to be used. An old config revision must never override a revocation decision.

Rules:

1. Config may reference a secret name or version.
2. The secret manager is the source verifying whether the version is active and the workload has read permissions.
3. Revocation/compromise is a security state effective independently of releases.
4. When restoring config, the system must check secret references against current state.
5. If a reference points to a revoked/expired/compromised version, rollback must fail closed or replace the reference with an approved new credential.
6. Never automatically fall back to an old secret merely because the new secret fails to load.

Think of the precedence order as:

~~~text
Current security policy / revocation state
                 |
                 v
       Secret manager validation
                 |
                 v
       Config revision validation
                 |
                 v
       Artifact + config + secret
       compatibility validation
                 |
                 v
          Deploy / rollback
~~~

The release controller must reject any combination if any secret reference has been revoked, even if that combination previously worked well.

## 4. Storing configuration history without storing secrets

A config revision needs enough information to reconstruct behavior without containing secret values.

Store:

- Configuration key names.
- Approved non-sensitive values.
- Secret logical name/reference.
- Secret version ID or rotation generation.
- Config revision, checksum, and change timestamp.
- Human/automation author and reason.
- Environment, region, service, and workload identity.

Do not store:

- Plaintext passwords or API tokens.
- Private keys, refresh tokens, or signing secrets.
- Certificate file contents containing private keys.
- Secret values in annotations, labels, logs, or metrics.

Example revision:

~~~yaml
service: orders-api
environment: production
configRevision: "orders-prod-43"
settings:
  requestTimeoutMs: 3000
  logLevel: info
  workerConcurrency: 8
secretReferences:
  databaseCredential:
    name: orders-db
    version: "19"
  paymentApiCredential:
    name: payment-api
    version: "7"
~~~

This is illustrative metadata. This file contains only references/versions, not passwords or tokens. Permission to read secret values is granted separately to the workload identity.

### 4.1. A config snapshot is not an access permission snapshot

When snapshot revision 41 was created, the system recorded that it referenced credential version 18. That snapshot serves auditing and historical analysis. It does not mean version 18 is still permitted today.

During rollback:

- Restore valid settings from revision 41.
- Preserve the latest revocation state from the secret manager.
- Replace old secret references with active references if needed.
- Record a new recovery revision, such as revision 44, instead of rewriting revision 41 history.

This keeps history accurately reflecting both the initial change and the recovery action.

## 5. Version IDs, aliases, and secret referencing patterns

Secret managers typically support referencing a specific version or an alias such as `current`, `active`, `AWSCURRENT`, or similar labels depending on the platform.

| Referencing method | Advantages | Risks / things to note |
| --- | --- | --- |
| Pin version ID | Exact reproducibility of the secret version used by workloads | Old configs may point to a revoked version |
| Current alias | Easy transition to new active version without editing every config | Must audit which version the alias pointed to at deploy time |
| Unpinned logical secret name | Loosens coupling between config and version lifecycle | Must ensure resolver has clear selection rules and picks the right version |
| Direct value injection | Simple for basic applications | Hard to audit, secret exposure risks, and poor rotation management |

No single referencing style fits every system. If pinning versions for reproducibility, enforce a policy guard blocking revoked versions. If using aliases, record the actual resolved version in the release record for investigation.

### 5.1. Safe resolution rules

A resolver should:

1. Authenticate workload identity.
2. Check secret name and environment scope.
3. Resolve version per current policy.
4. Check active, expiry, and revocation status.
5. Enforce access permissions and audit logging.
6. Return the secret value over a protected channel.
7. Never log the value or put it in error messages.

If a version is revoked, the resolver must reject it. Never automatically fall back to a previous version unless security policy confirms that version remains active and permitted.

## 6. Rotation workflow with overlap

Rotation typically needs an overlap period so workloads transition from the old credential to the new one without downtime.

A common workflow:

1. Create the new credential in the target system.
2. Temporarily allow both old and new credentials to authenticate if security policy permits.
3. Create a new secret version in the secret manager.
4. Update workload/config references to the new version.
5. Reload/restart Pods per rollout strategy.
6. Verify all instances authenticate successfully with the new credential.
7. Verify no requests or new connections still use the old credential.
8. Revoke the old credential.
9. Record rotation completion and keep audit metadata.

Overlap must be time-bounded. Do not leave an old credential active indefinitely just for a rarely running worker or a forgotten old Pod.

### 6.1. When is overlap not allowed?

If the old credential is suspected exposed or shows signs of exploitation, prioritize containment:

- Revoke/disable the old credential per incident policy.
- Create a new credential from a trusted source.
- Update workloads with the new credential.
- Accept controlled disruption if needed to block unauthorized access.
- Inspect audit logs for suspicious activity.

Never keep a compromised credential active merely for rollout convenience. If the target system does not support two simultaneous credentials, establish a bounded cutover/maintenance plan in coordination with the dependency owner.

## 7. Config rollback after the old secret has been revoked

Suppose:

- Config revision 41: timeout 2 seconds, concurrency 6, database secret version 18.
- Secret version 18 has been revoked.
- Config revision 42: timeout 3 seconds, concurrency 8, database secret version 19.
- Release with revision 42 has timeout errors; revision 41's timeout/concurrency settings remain suitable.

A safe rollback does not restore all of revision 41 verbatim. Instead, create a new recovery revision:

~~~yaml
service: orders-api
environment: production
configRevision: "orders-prod-43"
recoveryOf: "orders-prod-42"
settings:
  requestTimeoutMs: 2000
  workerConcurrency: 6
secretReferences:
  databaseCredential:
    name: orders-db
    version: "19"
~~~

Revision 43 takes the non-sensitive settings from revision 41 while continuing to use active credential version 19. If version 19 is also invalid, create another new credential version and update the reference after verification.

### 7.1. Why create a new revision?

- Revision 41 history still accurately reflects the config and secret reference once used.
- The revocation event stays intact.
- Revision 43 explicitly captures the recovery decision.
- Auditors can trace who changed which setting and why.
- Checksums or GitOps history are not falsified.

Do not edit old revisions to hide that a credential was revoked.

## 8. Kubernetes: ConfigMap, Secret, and rollouts

Kubernetes ConfigMaps and Secrets are objects distributing configuration to Pods. When changing them, understand how applications consume values:

- Environment variables are loaded only at container start; updating a Secret/ConfigMap does not change environments of running processes.
- Volume mounts can update via eventual projected volume propagation; the application must re-read the file.
- `subPath` mounts do not receive projected volume updates in the standard way.
- Applications may cache secrets in memory or hold connection pools authenticated with the old credential.

Therefore, rotation requires a reload/restart plan, not merely updating the Secret object.

### 8.1. Versioned Secret reference example

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credential-v19
  namespace: production
type: Opaque
stringData:
  username: orders_app
  password: INJECT_FROM_SECRET_MANAGER
~~~

This example only illustrates naming/versioning. Never commit real secret values to Git. In production, use External Secrets Operator, a CSI driver, or a secure pipeline to sync from the secret manager; enable encryption at rest for etcd, enforce least-privilege RBAC, and protect backups.

A Deployment can reference the synced Secret:

~~~yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db-credential-v19
        key: username
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db-credential-v19
        key: password
~~~

When the Secret object changes, Pods using environment variables still need recreation to pick up the new values. When using volumes, verify the application reloads files and opens new connections.

### 8.2. Do not use `rollout undo` as a secret rollback

Kubernetes `rollout undo` restores the previous Pod template revision. If the old Pod template references revoked Secret version 18, newly created Pods may:

- Fail to start because the Secret cannot be resolved.
- Start but fail authentication.
- Continue using a disallowed credential if the old secret still exists elsewhere.

Before rolling back a Pod template, inspect Secret references in the target revision. If necessary, create a new Pod template revision combining selected old config with active secret references.

## 9. Policy guard to block revoked credentials

Guards can be enforced in the pipeline, admission policies, deployment controllers, or secret resolvers.

Logic example:

~~~typescript
type SecretMetadata = {
  name: string;
  version: string;
  status: "active" | "expired" | "revoked" | "compromised";
};

function validateSecretReference(secret: SecretMetadata) {
  if (secret.status !== "active") {
    throw new Error(
      "Secret reference rejected: " + secret.name +
      " version " + secret.version + " is not active"
    );
  }
}

function validateRollback(targetConfig, secretCatalog) {
  for (const reference of targetConfig.secretReferences) {
    const metadata = secretCatalog.resolve(reference);
    validateSecretReference(metadata);
  }
  return true;
}
~~~

This is pseudocode, not a standard API. In production:

- The catalog must fetch status from an authoritative source.
- Short caching may be needed, paired with an emergency invalidation mechanism.
- Never pass secret values into the validator.
- Error messages contain only identifiers/versions, never credentials.
- Fail closed when status cannot be verified for sensitive secrets.
- Any exception requires an owner, expiration, and audit; never permit bypassing revocation.

### 9.1. Revocation state must be monotonic per policy

A credential marked compromised must never become active again simply because an old config revision is deployed. If an organization has a process to re-enable a mistakenly disabled credential, that must be an independent security decision with verification and audit by the security owner; the rollback pipeline must never do it automatically.

## 10. Common recovery scenarios

| Scenario | Config handling | Secret handling |
| --- | --- | --- |
| Wrong config timeout, current credential valid | Restore old settings in a new revision | Keep the current active secret version |
| Old config revision references revoked secret | Restore non-sensitive settings, replace reference | Use a verified active version |
| New secret sync failed, old secret active and uncompromised | Can temporarily use old credential with approval | Check status, scope, and expiry before switching back |
| Old secret leaked/compromised | Do not restore old reference | Revoke, create a new credential, and investigate |
| New secret expired | Keep suitable config, issue new reference | Rotate/reissue; never use an expired version |
| Secret manager temporarily unreachable | Pause rollout or keep current workload if safe | Never blindly fall back to old credentials; use cache only when policy allows |
| Old artifact needs a different key/certificate format | Choose config compatible with artifact | Issue a new suitable credential/certificate; never re-enable a revoked key |

## 11. Config rollback when multiple versions are running

During Rolling Update, Blue-Green, and Canary, Pods may run different config revisions for a period of time. Track per Pod:

- Image digest.
- Config revision/checksum.
- Secret reference/version or rotation generation.
- Secret manager status at authentication time.
- Timestamp when the process loaded/reloaded the credential.
- Connection pool generation if tracked by the application.

Do not record secret values. You may log metadata like `credential_version=19` and `config_revision=43`.

### 11.1. Rolling Update

During a new config/secret rollout, old Pods can keep running with the previous credential while new Pods use the new credential. Revoke the old credential only once all Pods, workers, cronjobs, and long-running tasks have switched or stopped.

If the old credential is compromised, normal overlap cannot wait; contain immediately and accept controlled impact.

### 11.2. Blue-Green

Blue can use the old secret version while Green uses the new version. Before cutover, verify Green works with the new credential. After cutover, if rolling traffic back to Blue, Blue must still use an active credential; never leave a revoked secret in Blue just because an old pool is running.

If Blue holds a connection pool opened prior to revocation, revoking at the target system may not immediately close every connection depending on the engine. Verify connection termination, session invalidation, and auditing.

### 11.3. Canary

Canary can test new config on a cohort. Never use a Canary cohort to test a suspected compromised credential. Secret rotation is a workload/dependency-wide security change; enforce permission controls and verify every instance, not just Canary cohort metrics.

## 12. Handling a discovered revoked credential

### Phase A — Containment

1. Confirm secret name/version and revoked/compromised status.
2. Halt promotions or config rollbacks that might reference that version.
3. If the credential is still active on target systems, revoke/disable per incident policy.
4. Identify services, Pods, jobs, regions, and tenants that may be using it.
5. Preserve audit logs and access evidence.

### Phase B — Issue a replacement credential

1. Create a new credential from the target system or an approved PKI workflow.
2. Assign least-privilege permissions needed.
3. Store in the secret manager under a new version.
4. Verify scope, expiry, and policy.
5. Never copy a revoked credential under a different secret name.

### Phase C — Update workloads

1. Create a new config/release revision containing only the new reference.
2. Validate artifact/config/secret compatibility.
3. Roll out per Pod or group in a controlled manner.
4. Reload/restart processes and recycle connection pools.
5. Verify authentication succeeds with the new credential.
6. Confirm no instances remain using the old credential.

### Phase D — Restore functionality and close incident

1. Restore necessary non-sensitive settings from the prior config revision.
2. Create a new recovery config revision without editing history.
3. Monitor requests, dependency errors, and business outcomes.
4. Audit logs of the old credential for anomalous access.
5. Record rotation/revocation, owner, timestamp, and evidence.
6. Remove old secret material from distribution channels per retention and policy without deleting audit evidence.

## 13. Testing before permitting rollback

Every service should have tests for scenarios including:

- Rolling back an old config revision whose secret reference is revoked.
- Secret manager returning expired/compromised status.
- Secret manager unreachable.
- `current` alias shifting versions while a Pod restarts.
- Old Pods holding connection pools with the previous credential.
- Some Pods using the new secret while others have not switched.
- New config requiring keys unsupported by the old artifact.
- Rollback requested concurrently with rotation.

Expected outcomes:

- Revoked credentials never resolve as active through rollback.
- Config validator clearly reports invalid references without exposing secrets.
- Deployments do not proceed with forbidden combinations.
- A path exists to provision new credentials and create recovery config revisions.
- Audit records preserve history and actors.

## 14. Runbook example: restoring timeout without reusing an old password

### Context

`orders-api` runs image 3.2.0, config revision 43, database credential version 19. The release increases timeouts and some requests fail. Revision 41 had better timeouts, but referenced credential version 18, which was revoked due to suspected exposure.

### Handling sequence

1. Pause promotion and scope the failing requests.
2. Inspect revision 41: extract the needed timeout/concurrency values while ignoring secret reference version 18.
3. Verify version 19 is active and the workload identity is permitted to read it.
4. Create config revision 44 combining selected settings from revision 41 with reference version 19.
5. Validate image 3.2.0 is compatible with config 44; if code is also faulty, select a compatible artifact rollback target.
6. Roll out revision 44 using the appropriate strategy.
7. Verify new Pods loaded config 44, opened new connections, and authenticated cleanly.
8. Monitor latency, database errors, business completion, and instance counts by secret version.
9. Confirm no workloads remain on version 18.
10. Keep revision 41 as audit history; do not redeploy that exact revision as-is.

If version 19 also fails, create a new credential version and update the next config revision. Never re-enable version 18 for a quick fix.

## 15. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Rolling back an entire config snapshot verbatim | Restores references to revoked secrets | Validate secret lifecycle before deploying |
| Storing secret values in Git/config history | Credentials persist long-term across many copies | Store only references/versions; secret manager manages values |
| Using aliases without auditing resolved versions | Unknown which credential Pods actually used | Record resolved version IDs in release metadata |
| Revoking secrets before workloads switch | Authentication outage | Time-bounded rotation overlap when credential is uncompromised |
| Keeping a compromised credential for easy rollout | Extends unauthorized access window | Containment and issuing new credentials |
| Updating a Secret without restarting/reloading | Processes keep using old credentials | Verify runtime reload and connection pools |
| Running `rollout undo` without checking Pod template | New Pods reference old Secrets | Inspect target revision and enforce policy guards |
| Automatically falling back to previous version on secret manager error | Uses expired/revoked credentials | Fail closed or cache per approved policy |
| Editing old revisions to swap references | Loses audit trail | Create a new recovery revision |
| Checking only one Pod | Other workers/cronjobs still use the old secret | Inventory all consumers and verify per instance |

## 16. Safe config rollback checklist

### Before rollback

- [ ] Identify target config revision and settings to restore.
- [ ] List all secret references in that revision.
- [ ] Check active/expired/revoked/compromised status from an authoritative source.
- [ ] Verify the target artifact is compatible with current config and secrets.
- [ ] Identify Pods, workers, cronjobs, and regions using the credential.
- [ ] Check latest rotation/revocation events.
- [ ] Confirm no secret values appear in config snapshots or release records.

### During rollback

- [ ] Create a new recovery revision instead of editing history.
- [ ] Restore verified non-sensitive settings.
- [ ] Replace revoked references with new active credentials if needed.
- [ ] Policy guard blocks inactive secret versions.
- [ ] Roll out/reload connection pools per workload.
- [ ] Assign an owner and record the audit trail.

### After rollback

- [ ] All Pods/workers use the expected config revision.
- [ ] Active secret version is recorded without logging values.
- [ ] Authentication and business workflows operate normally.
- [ ] No instances remain using the revoked credential.
- [ ] Old credential is disabled on target systems.
- [ ] Audit logs and incident evidence are retained per policy.
- [ ] Alerts exist for secret expiry, rotation lag, and config drift.

## Key takeaways

A config revision records how an application was configured; it does not decide which credentials remain permitted. The secret manager and security policy are the authoritative sources for active, expiry, and revocation states.

During rollback, restore valid settings while preserving the latest revocation state. If an old config references a revoked secret, create a new recovery revision pointing to a verified active credential. Never alter history, never fall back blindly to old versions, and never run `rollout undo` ignoring Secret references. Rotation requires controlling overlap, reloads/restarts, and connection pools; after recovery, verify all Pods, workers, and jobs no longer use the revoked credential.
