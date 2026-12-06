# Impact of Secret, Permission, and Configuration Changes on Rollback Capability

## 1. Why Secrets, Permissions, and Configuration Determine Rollback Feasibility

Rollback is commonly understood as reverting an application to a previous artifact. However, an application version does not operate in isolation. It needs secrets to authenticate, permissions to access resources, and configurations to connect to the right dependencies. If these components changed after release, the old artifact may fail to start, fail to read data, or lack permissions to perform necessary operations.

For example, `orders-api` version 4.8 uses a new database credential and a new payment endpoint configuration. After release, the team revokes the old credential and deletes the IAM permissions version 4.7 previously used. When a bug is discovered in 4.8, swapping the image back to 4.7 is not enough: the old version no longer has a valid credential or permission to access object storage. Application rollback is blocked by state external to the artifact.

Rollback readiness therefore depends on the compatibility of an entire set of states:

- The artifact and runtime required by the previous version.
- Secrets, certificates, tokens, and encryption keys used by the previous version.
- IAM roles, service accounts, RBAC rules, network policies, and dependency access rights.
- Configuration revisions, schemas, endpoints, feature flags, and operational parameters.
- Database state, messages, files, caches, and already-written data.
- Credentials, policies, and resources of external systems.
- Operational permissions required to execute a rollback during an emergency.

Secret, permission, or configuration changes can be deployed independently of the application. They may also not be safely reversible in the same way as an artifact. A secret revoked due to suspected exposure must not be restored merely to let an old version run. An overly broad old permission policy should not be restored verbatim if doing so reopens a vulnerability. A configuration that has already changed data or contracts may not be reversible simply by restoring a config file.

This lesson aims to help teams sequence changes external to the artifact recoverably, define rollback conditions clearly, and prepare forward-fix paths when restoring old state is no longer safe.

## 2. Distinguishing Artifact Rollback from Full Release-State Rollback

A release can modify many types of objects. Determine precisely which parts can revert, which must remain, and which must move forward.

| Scope | Examples | Rollback Question |
|---|---|---|
| Application artifact | Container image, binary, package | Can the old version still run on the current runtime? |
| Application configuration | Endpoints, timeouts, feature settings | Is the old config still valid for current dependencies and schemas? |
| Secrets/credentials | Passwords, API keys, certificates, tokens | Are old values still valid, secure, and unrevoked? |
| Permissions/policies | IAM, RBAC, database grants | Which permissions does the old version need and are they still allowed? |
| Encryption keys | KMS keys, data encryption keys | Can current data be decrypted using keys accessible to the old version? |
| Database/data | Schemas, migrations, backfills | Can the old application read/write altered data? |
| Routing/service discovery | DNS, gateways, endpoints | Do old routes point to compatible, healthy backends? |
| External integrations | Payment providers, identity providers | Are partner credentials, API contracts, and allowlists compatible? |

Artifact rollback changes only the binary or image. Full release rollback may require restoring many related states. Not every state should return to its old version: a security patch, rotated compromised key, or narrowed permission may need to stay in place.

A sound rollback decision classifies each change as:

- **Reversible:** previous state can be restored via a tested operation.
- **Backward-compatible:** new state is kept while the old version still operates.
- **Forward-only:** cannot return to old state; must fix forward on the new version.
- **Irreversible/security-critical:** must not restore old state for security or correctness reasons.
- **Unknown:** no evidence of compatibility yet; stop and evaluate before acting.

Compile this inventory before release. Simply writing "image can be rolled back" means the runbook does not fully describe the release's recoverability.

## 3. Versioning Secrets and Credentials

Secrets are authentication or resource-protection data such as passwords, API keys, tokens, certificate private keys, signing keys, or database credentials. Secrets are typically stored in a secret manager and fetched by applications at startup or runtime.

A secret requires lifecycle management metadata:

- Stable secret identifier.
- Immutable version or revision.
- Owner and intended purpose.
- Permitted services, environments, and dependencies.
- Creation, activation, expiration, and revocation timestamps.
- Status: pending, active, retiring, revoked, or expired.
- Distribution and refresh mechanism.
- Application versions still depending on it.
- Rotation, recovery, and audit procedures.

### Referencing Versions Rather Than Relying Only on Aliases

Secret managers often support referencing specific versions or aliases like `current`/`latest`. Alias references simplify rotation but can cause the same artifact to receive different values over time. That makes reproducing bugs harder and ties rollback to current alias state.

For reproducible releases, record the secret identifier and allowed version/revision in release metadata, while never recording plaintext secret values in manifests or logs. If dynamic aliases are used, document the resolution policy, read timestamps, and the actual version instances received.

Do not pin an expired or revoked secret version merely because a previous release used it. Version metadata supports traceability; deciding to reactivate requires checking security status.

### Never Put Secrets in Artifacts or Source Control

Do not embed secrets directly in images, binaries, source repositories, build arguments, or release bundles. Artifacts should be copyable across environments without carrying another environment's credentials. Secrets should be injected at runtime via workload identity and the environment-appropriate secret manager.

If a secret ever appeared in an image or log, rolling back to that old artifact could reinstate an exposed value. Handle such cases as credential exposure incidents: revoke, rotate, assess scope, and build a clean artifact.

## 4. Overlapping Rotations to Preserve Rollback Paths

Safe credential rotation typically uses an overlap period during which both old and new credentials remain valid throughout the transition. This lets the new version switch to the new credential while the old version can still operate during the rollback window.

A typical sequence:

1. Create the new credential with least-privilege permissions.
2. Configure the dependency to accept both old and new credentials if the platform supports it.
3. Provision the new credential to workloads or the secret manager.
4. Deploy the application version capable of using the new credential.
5. Verify real connectivity and operations using the new credential.
6. Transition all instances, workers, and jobs to the new credential.
7. Monitor to confirm no consumers still use the old credential.
8. Close the rollback window or reach defined safety criteria.
9. Revoke the old credential and verify no requests depend on it.

Overlap does not mean keeping two credentials valid indefinitely. The overlap window should cover rolling updates, periodic jobs, low-frequency workers, and rollback decisions while bounding how long the old credential remains usable.

### When Overlap Is Prohibited

If the old credential is exposed or shows signs of abuse, keeping it valid leaves an attack path open. In that case, prioritize emergency revocation and move to the new credential; rollback capability must shift toward forward-fix. Never restore a compromised credential just to bring back the old application.

### When Credentials Do Not Support Two Active Values Simultaneously

Some services allow only one active password or key at a time. You can create a second user/identity, use a dual-key mechanism, or route through a proxy/secret broker supporting multiple credentials. If no overlap is possible, plan a controlled cutover, test reconnect behavior, and determine which version will be used after the credential changes.

## 5. Certificates, Trust Stores, and Encryption Keys

Certificates and encryption keys follow different lifecycles than regular passwords. Changing a CA, certificate chain, or algorithm can prevent old versions from establishing TLS. Changing an encryption key can affect readability of already-written data.

### Certificate Rotation

When replacing server or client certificates:

- Install the new certificate and required chain before cutover.
- If changing CAs, distribute a trust bundle containing both old and new CAs during the overlap period when appropriate.
- Deploy clients able to trust all supported chains.
- Switch endpoints to the new certificate.
- Verify handshakes, hostnames, SANs, expiry, and mutual TLS identities.
- Monitor for old clients still using the old trust store.
- Remove the old CA or certificate only when no legitimate connections depend on it.

If an old CA is compromised, you cannot keep old trust intact throughout the rollback window by default. Assess risk, revoke, and move to the new certificate; forward-fixing clients may be necessary instead of rolling back.

### Encryption Key Rotation

Distinguish keys used to encrypt new data from keys needed to decrypt stored data. Many systems support key versioning or envelope encryption: data is encrypted with a data encryption key, which is protected by a key encryption key in KMS.

A rotation strategy can retain decryption capability via the old key while new data uses the new key. Removing the old key happens only after re-encryption or data migration finishes and verification confirms no data still requires the old key.

Application rollback should not automatically downgrade key versions. If new data was encrypted with the new key, the old version needs permission to decrypt with the new key or a compatibility layer. Never delete old keys before backups, snapshots, archives, and active data have been handled per retention policy.

### Signing Keys and Artifact Verification

Signing keys used for artifacts or attestations must be managed separately from runtime credentials. If a signing key is rotated or revoked, verification policies may reject old artifacts upon redeployment. Define how far back trust policies support old keys, retain necessary public keys/certificates, and ensure previously signed artifacts remain verifiable.

If a key is compromised, do not relax verification just to redeploy an old artifact. Re-sign verified artifacts with a newly trusted key or issue a patched release through an approved workflow.

## 6. IAM, RBAC, and Service Identity Permissions

Permissions govern what a workload can do with resources. An IAM or RBAC change can make the new version work while breaking rollback for the old version, or conversely restore overly broad permissions upon rollback.

Commonly involved permission types:

- Cloud IAM roles and policies.
- Kubernetes ServiceAccounts, Roles, and RoleBindings.
- Database users, roles, and grants.
- Object storage bucket policies.
- Network policies, firewall rules, and security groups.
- Secret manager access policies.
- KMS key policies and grants.
- API scopes, OAuth client permissions, and identity provider roles.

### Workload-Based Identity

Prefer workload-bound identities such as service accounts, managed identities, or workload identity federation over shared static credentials. Each service/environment should have a distinct least-privilege identity. If a new release requires additional permissions, grant them in a controlled way before enabling the code path that uses them.

Do not use a single broad administrative role for both applications and pipelines. Runtime identities should only have permissions to serve requests; deployment identities should only modify needed deployment resources; break-glass identities must be protected and audited separately.

### Permission Compatibility Matrix

Before narrowing or changing permissions, build a matrix by version and operation:

| Version | Required Operation | Current Permission | Outcome |
|---|---|---|---|
| App N | Read `orders` table | `db:orders:read` | Supported |
| App N | Write `orders` table | `db:orders:write` | Supported |
| App N+1 | Read `orders_v2` table | `db:orders_v2:read` | Must grant before rollout |
| App N+1 | Write new object | `storage:object:create` | Policy must be verified |
| Rollback to N | Read legacy data | `db:orders:read` | Must stay valid during rollback window |

The matrix must cover startup, health checks, request paths, workers, scheduled jobs, migrations, and recovery. A permission used only nightly by a batch job might not show up in post-deploy smoke tests.

### Narrowing Permissions Does Not Mean Rolling Back Old Policies

If the new version needs new permissions, grant them first with narrow scope, then deploy. On rollback, you do not necessarily have to remove the new permissions immediately if they pose no risk, though they should be reviewed. If a change removed a dangerous permission, do not restore it merely to run old code. Instead, verify whether the old version can run under the revised least-privilege permissions or requires a forward-fix.

## 7. Database Grants and Migration Privileges

Database permissions typically involve at least two identity types: runtime identities and migration identities. The runtime app may only need `SELECT`/`INSERT`/`UPDATE` on business schemas, whereas migration jobs require higher DDL privileges.

Never grant broad DDL privileges to every application instance for deployment convenience. Separate the migration principal, limit its active time and scope, and audit schema changes.

When modifying grants:

- Identify queries and operations performed by versions N and N+1.
- Grant new permissions before deployment if new code requires them.
- Verify grants on the exact target database/schema/role.
- Retain old permissions long enough for workers and rollback if still safe.
- Avoid leaving superuser or broad owner rights on runtime identities.
- Revoke migration privileges after migration completes if policy requires.
- Check whether stored procedures, triggers, and jobs use separate identities.

If an app rollback needs to read an old column whose column was dropped or grant was revoked, the app may start yet fail when serving requests. Thus, permission reviews must accompany schema compatibility reviews.

## 8. Configuration Revisions and Release Reproducibility

Configuration governs endpoints, timeouts, feature flags, pool sizes, routing, behavior, and how the application uses dependencies. An old artifact may not understand new configs; an old config may point to removed endpoints or credentials.

Every release should carry a configuration revision or snapshot reference so you know the exact configuration applied. Copying every config value into the release record is unnecessary; immutable revisions and safe references can be stored instead. Secret values must always reside in the secret manager, never in plain snapshots.

### Immutable Configuration Revisions

Instead of editing a shared config object in place, create a new identified revision. Deployments declare which revision to use; rollbacks can reference the prior revision if it remains valid and compatible with current dependency states.

Record:

- Config ID and revision.
- Service/environment/region.
- Schema version.
- Creation timestamp and author.
- Diff from previous revision.
- Application compatibility range.
- Secret references by identifier/version, without secret values.
- Validation results and release/change ID.

Immutable config revisions aid traceability and reduce the risk of instances reading mixed fields while configs are edited. However, referencing an old revision is safe only when endpoints, secrets, policies, and schemas remain compatible.

### Config Drift

Config drift occurs when actual state differs from the reviewed configuration or release record. Drift can come from manual edits, controllers, consoles, secret aliases, or changed environment variables. When investigating rollback, compare desired config against effective config on instances and verify which revision was actually loaded.

Do not assume all replicas read the same config revision. Some SDKs refresh configurations asynchronously; track revision and application timestamps per instance.

## 9. Config Changes That Can Break Compatibility

A seemingly small config change can break an old version:

- Renaming or deleting keys.
- Changing data types, e.g., number to string.
- Changing units, e.g., timeout milliseconds to seconds.
- Changing defaults or value semantics.
- Changing endpoints, DNS names, or TLS trust.
- Reducing timeouts so old requests cannot finish.
- Altering pool sizes or concurrency, overloading databases.
- Enabling a feature flag that requires a new schema or API.
- Changing log formats or protocols unsupported by old agents.
- Changing file paths, mounts, or volume permissions.

### Expand-and-Contract Rule for Configs

A safe transition approach:

1. Add the new key with a compatible default while keeping the old key.
2. Deploy a version that reads both keys.
3. Switch config to the new key and verify effective values.
4. Monitor all instances, workers, and jobs.
5. Wait for the rollback window to close and confirm no old consumers remain.
6. Remove the old key in a later release.

If the old version only reads the old key, deleting it during a rolling update breaks old instances. Likewise, if the new key is switched on before new code is deployed, the old application may misparse types or ignore required configs.

### Validation and Defaults

Config schemas need pre-deploy validation: types, required fields, ranges, enums, and cross-field constraints. Defaults must be explicitly defined in code or config schemas; never let an instance infer a different value when a key is missing.

If config is invalid, the application should fail with a clear message or enter a defined safe mode. Never silently apply an incompatible default and report healthy.

## 10. Feature Flags, Rollouts, and Rollbacks

Feature flags decouple code deployment from feature activation. However, flags may control data write paths, new APIs, or new permissions, so disabling a flag does not automatically undo all side effects.

Before enabling a flag:

- Verify all traffic-serving versions understand the flag state.
- Verify required schemas and permissions are ready.
- Check defaults when the flag service fails or configs are stale.
- Track config revisions and propagation to instances.
- Maintain a kill switch with authorized owners.
- Identify which operations produce irreversible data.

When rolling back:

- A flag can be disabled to stop a feature branch if old code still exists.
- Check that in-flight requests or jobs can continue using previously read flag states.
- Verify data written by the new branch is readable by the old version.
- Do not re-enable a flag merely to restore behavior already found unsafe.
- If a flag controls permissions or secret paths, verify those rights and credentials remain valid.

A flag can be toggled to false while applications still hold stale caches or SDKs have not pulled the new revision. Verify propagation and actual behavior across the fleet rather than relying only on the control plane display.

## 11. External Dependencies, Allowlists, and Endpoints

Applications routinely connect to databases, payment gateways, identity providers, object storage, message brokers, or partner APIs. A release may change endpoints, credentials, TLS policies, IP allowlists, or API scopes.

These changes require compatibility planning:

- New endpoints can be configured and verified before shifting traffic.
- DNS TTLs and caches can cause some instances to continue hitting old addresses.
- Firewalls/allowlists should permit both old and new sources during transition if appropriate.
- New credentials must be accepted by dependencies before applications use them.
- New API versions should preserve contracts with old consumers during the rollback window.
- Certificate trust must support both sides during transitions.
- Quotas and rate limits must accommodate both versions running together.
- Circuit breakers and retry policies must not amplify load if the new endpoint fails.

If a partner has already decommissioned the old endpoint, rolling back the application to the prior version may no longer be viable. Use an adapter, proxy, or forward-fix so a supported version continues communicating with the new dependency.

### DNS and Routing

DNS or service discovery changes propagate asynchronously. Some instances cache old addresses while others resolve new ones. Before rolling back, verify both endpoints remain active and certificates/credentials match. Never assume reverting DNS instantly moves all connections back to the old state.

## 12. Break-Glass Access and Permissions to Execute Rollback

During an incident, teams need the ability to execute a rollback even if permission systems or pipelines are degraded. However, overly broad or uncontrolled emergency access can become an attack vector.

Break-glass access is a bounded emergency access mechanism used when normal operational paths are unavailable. Design it with:

- Dedicated identities, never shared personal accounts.
- MFA or strong authentication.
- Least-privilege rights sufficient for recovery operations.
- Time-bounded just-in-time access if supported by the platform.
- Full auditing of requester, approver, timestamp, and actions.
- Alerts whenever break-glass is activated.
- Protected credentials tested periodically.
- Post-incident review, revocation of temporary privileges, and rotation if needed.

### Checking the Rollback Principal Before Release

A pipeline may deploy successfully using a broad-privilege service account, while the rollback pipeline or operator uses a different identity lacking sufficient rights. Before release, verify the rollback principal can:

- Read release/deployment metadata.
- Select approved artifacts.
- Update workloads and routing within permitted scope.
- Read config revisions and valid secret references.
- Observe rollout and health status.
- Execute runbook-specified recovery steps.

Not every on-call engineer needs cluster-wide admin rights. Create dedicated recovery roles scoped to namespaces/services and require audits/approvals for sensitive operations.

### When the Identity System Fails

If the identity provider or secret manager is unreachable, pipelines may fail to fetch rollback credentials. Define approved fallback mechanisms, operational scope, and validity periods. Never store emergency passwords in unprotected scripts or docs. Periodically test break-glass access to ensure it works without leaving overly broad standing permissions.

## 13. Defining the Rollback Compatibility Matrix

Before each release, build a compatibility matrix for the current version, new version, and states external to the artifact.

Example:

| Component | Before Release | After Release | Rollback to N |
|---|---|---|---|
| App artifact | N | N+1 | N remains in registry and runtime-supported |
| Database credential | Secret v12 | v12 and v13 both valid | N can use v12 during overlap window |
| IAM permission | Policy P7 | P7 + new permission P8 | P7 stays valid; do not restore prohibited permissions |
| Application config | Config r31 | Config r32, compatible schema | N reads r32 or references r31 if endpoints remain active |
| TLS trust | CA-A | CA-A + CA-B | N still trusts CA-B if endpoints switched certificates |
| Database schema | S20 | S21 expanded | N can read/write S21 |
| External API | API v1 | API v1 and v2 | N continues using v1 during support window |

Each cell needs an explicit status: supported, conditional, unsupported, or unknown. State conditions such as "only while credential v12 is unrevoked," "only while schema retains old columns," or "only while endpoint v1 remains partner-supported."

### Checking Both Operations and Timing

The matrix must capture not just versions, but operations and timeframes: startup, requests, workers, migrations, backup/restore, rollback. A credential might work at deploy time yet expire before the rollback window closes.

Check scheduled jobs and low-frequency consumers. If a job running every 24 hours still uses an old secret, seeing no requests for 30 minutes does not prove it is safe to revoke that credential.

## 14. Safe Sequenced Change Workflow

Changes to secrets, permissions, and configs should be sequenced so both old and new versions operate during transition.

Reference workflow:

1. **Inventory:** identify dependencies, identities, secrets, policies, and configs used by each version.
2. **Compatibility review:** build N/N+1 matrix; classify backward-compatible vs. forward-only changes.
3. **Prepare:** create new secrets or permissions; expand endpoints/schemas/configs compatibly.
4. **Validate:** check permissions, secret retrieval, config schemas, and connectivity before shifting workloads.
5. **Deploy compatible artifact:** deploy a version understanding both old and new states.
6. **Switch gradually:** migrate instances, workers, traffic, or configs in batches.
7. **Observe:** monitor auth failures, permission denied errors, dependency latency, error rates, and config revisions.
8. **Rollback checkpoint:** confirm version N still runs against current external state.
9. **Retire old state:** revoke old secrets/permissions/endpoints only after the rollback window ends and zero consumers remain.
10. **Record:** store revisions, owners, evidence, and final state.

### Checks Before Deleting or Revoking

Before revoking a credential or deleting a permission, check:

- No running instances still use it.
- No low-frequency workers, jobs, crons, or integrations still rely on it.
- No long-lived sessions/connections still hold the old credential.
- No backup/restore paths need the old key or certificate.
- The rollback window has closed or a forward-fix path exists.
- Owners and security policy permit revocation.
- Decisions rely on audit/telemetry evidence rather than guesswork.

## 15. When Rollback Is Unsafe: Forward-Fix and Compensation

Some situations prohibit restoring old state:

- Old credentials were exposed or revoked under incident response.
- Old certificates or CAs were compromised.
- Old permissions granted access exceeding current policy.
- Old endpoints or APIs were retired by providers.
- Old configs contain disallowed secrets, endpoints, or algorithms.
- Data was written in a new format unreadable by the old version.
- Old encryption keys are unavailable per policy or revoked.

In these cases, options include:

- **Forward-fix:** deploy a new bug-fix version that continues using current secrets, permissions, and configs.
- **Compatibility adapter:** add a translation layer so a supported version communicates with new dependencies.
- **Compensation:** execute business compensating operations for occurred side effects.
- **Traffic isolation:** shed or shift traffic to still-compatible components.
- **Feature disable:** turn off the faulty branch if safe to do so.
- **Controlled recovery:** pause operations and restore dependencies or data per runbook.

Do not label an action a rollback if it merely restores an image while leaving dependencies in an incompatible state. Release records must distinguish artifact rollback, config rollback, and forward-fix.

## 16. Handling Common Scenarios

| Situation | Rollback Risk | Handling Approach |
|---|---|---|
| New secret issued, old secret still valid | Version N can keep using old secret | Maintain bounded overlap, verify consumers, then revoke |
| Old secret exposed and revoked | N cannot authenticate with old credential | Do not restore secret; issue new credential and forward-fix if N lacks support |
| New IAM policy narrowed permissions | N may need a removed permission | Verify actual operations; keep minimum needed rights or fix code |
| New broad permissions granted | Rollback may leave excess permissions | Narrow permissions independently if N unaffected; audit and verify |
| Config key deleted | N cannot read new config | Restore compatible key or run app supporting both |
| Old endpoint retired | N cannot reach dependency | Use adapter or forward-fix to new endpoint |
| Old CA revoked | N fails to trust new cert or authenticate | Update trust bundle; never restore a compromised CA |
| KMS key version changed | N cannot decrypt new data | Keep safe decrypt path or upgrade app; never delete keys while data depends on them |
| Rollback principal lost permissions | Pipeline cannot update workload | Verify recovery roles and break-glass before release |
| Secret manager outage | App cannot fetch secrets on startup | Use cache/last-known-good per policy, recover control plane, or use approved recovery path |

### Secret Manager Unavailable

If running apps hold loaded secrets in memory, a secret manager outage may not break active requests right away. However, instance restarts or autoscaling may fail to start. Monitor both request paths and new instance startup capability.

Last-known-good caching is only appropriate when allowed by policy and secrets have not expired or been revoked. Never use caches to preserve compromised credentials. Distinguish secret manager outages from secret revocation.

### Permission Denied After Rollback

If an old app gets 403s or database permission denied errors, check the actual identity, policy revision, resource scope, and audit logs. Do not resolve it by immediately granting wildcards or admin roles. Grant least-privilege rights for the needed operation or release a fix compatible with current policy.

## 17. Testing Rollback of Secrets, Permissions, and Configs

Rollback readiness must be tested before an incident. A test plan should cover both normal states and control-plane failures.

Tests to consider:

- Deploy N+1 with a new secret while the old secret stays valid; verify N works during overlap.
- Revoke the old credential in a test environment; verify forward-fix workflows do not depend on it.
- Narrow IAM/RBAC; verify N and N+1 use only approved permissions.
- Restore an old config revision; verify endpoints, schemas, and secret references remain valid.
- Update trust bundles; test handshakes for old and new clients/servers.
- Rotate KMS keys; verify reading old/new data and restoring backups.
- Test rollback while the secret manager is temporarily unreachable.
- Execute recovery using the exact rollback principal and break-glass policy.
- Test scheduled jobs, workers, and low-frequency consumers.
- Reconcile audit logs after rollback or forward-fix.

### Tests Must Not Leak Secrets

Test reports should record only secret identifiers/versions, authentication outcomes, and standardized error codes. Never print secret values, tokens, private keys, or `Authorization` headers to logs. Test data must be isolated and test credentials revoked post-test if policy requires.

### Pass Criteria

A rollback test only PASSES when:

- The old artifact starts cleanly with retained dependency states.
- Identities hold sufficient least-privilege rights for required operations.
- Secrets/certificates remain valid and scoped to the right environment.
- Configs load with accurate schemas and revisions.
- Critical request/worker flows succeed.
- Prohibited credentials or permissions are not restored.
- Evidence, timings, owners, and known limits are recorded.

If a test proves only that an image deploys without verifying authentication, authorization, and dependencies, it is a deployment test—not a rollback readiness test.

## 18. Release Manifests and Recovery Bundles

Every release should have a manifest describing states required to operate and recover. The manifest contains no secret values or sensitive data; it stores identifiers and references to governed systems.

Fields may include:

| Field | Content |
|---|---|
| Release ID | Unique identifier of the release |
| Artifact | Version, immutable digest, source revision |
| Runtime | Runtime/platform version and compatibility requirements |
| Config | Config ID, immutable revision, and schema version |
| Secret references | Secret identifiers and version policy, no values |
| Identity | Workload identity, role/policy revision |
| Dependencies | API/schema versions, endpoint classes, and trust bundle revisions |
| Data changes | Migration IDs, schema revisions, and rollback constraints |
| Feature flags | Flag keys, expected states, and compatibility requirements |
| Rollback plan | Target artifact, preconditions, owners, and stop conditions |
| Recovery permissions | Principals/roles authorized to perform recovery |
| Evidence | Verification, scan, approval, and rollback test references |

A recovery bundle may include runbooks, release manifests, artifact references, config revisions, dependency maps, verification evidence, and reviewed commands/automation. Actual secrets are still fetched from the secret manager under runtime permissions and policies.

### Do Not Turn Manifests Into Secret Copies

Never export passwords, private keys, access tokens, or connection strings containing credentials into release YAML. During recovery, manifests point only to verified secret identifiers and versions. Recovery systems must check that secrets remain active and unrevoked before use.

## 19. Ownership, Auditing, and Change Control

Production changes to secrets, permissions, and configs can impact entire services even without deploying binaries. They must be governed as production changes with owners and audits.

Each change should record:

- Change ID and related release.
- Actor, approver, and owner.
- Resource/secret/policy/config identifier.
- Before and after revisions.
- Purpose, scope, and effective duration.
- Compatibility impact and rollback constraints.
- Validation results.
- Overlap start/end timestamps.
- Revocation or deprecation criteria.
- Exceptions, expiry, and risk acceptance if any.

### Separation of Duties

The person creating a secret is not necessarily the one approving access rights. Pipelines may generate config revisions, while service owners verify semantics. Security teams may approve credential rotation exceptions; operators execute recovery under bounded permissions.

Never share accounts or reuse the same credentials across environments. Dev/staging/prod require distinct secrets and identities even when config structures match.

### Tracking Drift and Out-of-Band Changes

Console edits or manual interventions can modify policies outside release workflows. Use audit events and drift detection to spot them. When drift occurs inside the rollback window, pipelines must read actual state before restoring old configs; otherwise, they risk overwriting an emergency security change.

## 20. Example: Rolling Back orders-api After Credential Rotation and Policy Changes

A team prepares to release `orders-api` 4.8.0. The new version uses database user `orders_runtime_v2`, adds read permission on `order_projection_v2`, and uses config revision 42. Version 4.7.0 runs with database user `orders_runtime_v1` and config revision 41.

Preparation plan:

1. Create `orders_runtime_v2` with least privilege while keeping `orders_runtime_v1` active.
2. Add read grants on the new table and verify permissions in a test environment.
3. Create config revision 42 containing any required compatible endpoints/keys.
4. Deploy 4.8.0 as a canary; verify instances receive the right secret version and config revision.
5. Monitor authentication failures, permission denied errors, query latency, and business success.
6. Retain credential v1 during the rollback window unless security requires revocation.
7. Revoke v1 only after zero instances, workers, or jobs use it and the owner confirms.

During canary, the team detects processing errors in 4.8.0 and decides to revert to 4.7.0. Before rolling back, they verify:

- `orders_runtime_v1` remains active and unrevoked.
- Current policies still grant v1 required read/write permissions.
- Config revision 41 remains compatible with current endpoints.
- New schema was only expanded without dropping old fields.
- Data written by 4.8.0 remains readable by 4.7.0.
- The rollback principal has permissions to update workloads and verify readiness.

If all checks pass, the pipeline deploys artifact 4.7.0, verifies traffic, and logs a rollback record. Credential v2 and the new grant may stay temporarily if harmless, but must be reviewed and cleaned up afterward.

If credential v1 was revoked due to suspected compromise, the team must not reactivate v1. In that case, 4.7.0 can only run if configured to use credential v2 and current policies; otherwise, forward-fix or release a compatible build. This state must be recorded as a forward-fix, not reported as a rollback success.

## 21. Checklist for Ensuring Secret, Permission, and Config Rollback Readiness

**Inventory and design:**

- [ ] List related secrets, certificates, KMS keys, IAM/RBAC, database grants, and configs.
- [ ] Record versions/revisions and owners for each item.
- [ ] Identify which application versions still depend on old state.
- [ ] Build compatibility matrix for N, N+1, workers, jobs, and recovery principals.
- [ ] Classify changes as reversible, backward-compatible, forward-only, or security-critical.
- [ ] Keep secret values out of source, images, manifests, and logs.

**Before changing:**

- [ ] Create new credentials/permissions/configs before workloads require them.
- [ ] Use time-bounded overlap when safe and supported by the platform.
- [ ] Verify secret retrieval, IAM/RBAC, endpoints, TLS, and config validation.
- [ ] Verify runtime identity and rollback identity separately.
- [ ] Check database schema and data compatibility with the previous version.
- [ ] Document rollback preconditions, stop conditions, and owners.
- [ ] Test break-glass access per procedure.

**During rollout and rollback window:**

- [ ] Monitor actual secret versions and config revisions on instances.
- [ ] Monitor authentication failures, permission denied errors, and dependency errors.
- [ ] Verify workers, cron jobs, queue consumers, and long-lived sessions.
- [ ] Retain old credentials/permissions only while needed and still safe.
- [ ] Reconcile effective policies/configs against release manifests.
- [ ] On rollback, confirm secrets are unrevoked and permissions remain valid.
- [ ] Never restore credentials, certificates, or permissions prohibited for security reasons.

**Before retiring old state:**

- [ ] Zero instances or consumers still use old secrets/permissions/configs.
- [ ] Rollback window closed or a tested forward-fix plan exists.
- [ ] Scheduled jobs and backup/restore paths checked.
- [ ] KMS data/key dependencies handled and verified.
- [ ] Owner/security approved revocation per policy.
- [ ] Audits, evidence, and release manifests updated.
- [ ] Any exceptions have owners, mitigations, and expiry dates.

## 22. Connecting Secrets, Permissions, and Configuration to Rollback Reliability

Rollback capability depends on the external states the old version needs to continue operating. Secrets can expire or be revoked; permissions can be narrowed; configs can change schemas or endpoints; certificates and encryption keys can break authentication or data decryption. Consequently, rollback must be evaluated across the entire release state, not just the artifact.

Good design starts with inventory and a compatibility matrix, then applies versioning, immutable config revisions, time-bounded credential overlap, least-privilege permissions, and controlled change ordering. Before retiring old state, verify no instances, workers, jobs, sessions, or backups still depend on it. Release manifests record revisions and references for recovery without copying secret values.

When old state is no longer safe or compatible, forward-fix and compensation are the right choices. A reliable process distinguishes artifact rollback, configuration rollback, and dependency recovery; verifies using the exact operational identities; records evidence and audits; and preserves controlled break-glass paths. This lets teams restore service without inadvertently reinstating exposed credentials, overly broad permissions, or obsolete configurations.
