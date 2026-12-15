# Realm Import in Automated Pipelines

Realm import can initialize a Keycloak environment from a controlled input. However, mounting a JSON file into a pod does not automatically make it a continuous configuration synchronization mechanism. Pipelines must know whether the realm already exists, whether the operation overwrites existing state, and how to prove the target state is accurate after import.

In Kubernetes, common choices are startup import, a Job running the import CLI, or an import resource provided by the Operator in compatible versions. Each choice has a distinct lifecycle, operational constraints, and conflict behavior.

This lesson in the **Kubernetes Deployment** chapter focuses on secure, verifiable realm bootstrapping and the boundary between initial import and updating an active realm. Content serves a general identity platform, independent of integrated application language or framework.

## 1. Clearly Choose Bootstrap vs. Update

**Bootstrap** creates initial state when a realm does not exist yet. **Update** modifies an active realm already holding users, clients, permissions, credentials, and active sessions.

| Need | Appropriate Approach to Evaluate |
|---|---|
| Create a new realm in a fresh environment | Startup import or supported import mechanism |
| Create a new realm via a dedicated pipeline | Job or import resource per version workflow |
| Edit redirect URIs or roles on an existing realm | Admin API or scope-controlled configuration tooling |
| Migrate a realm to another deployment | Export/import with data, credential, and issuer plan |
| Recover a corrupted database | Backup/restore; realm import does not replace this process |

Using one pipeline for every row by always overwriting the realm introduces severe risk. Choose the operation by goal rather than by whichever CLI command is easiest in CI.

## 2. What Does Startup Import Mean?

In Keycloak's supported model, the server can read realm files from an import directory at boot when launched with the corresponding flag, for example:

```text
start --optimized --import-realm
```

This example assumes the image is pre-built to run optimized. Files must follow the format and naming conventions required by your version, typically placed in the server's import directory.

Startup import is normally meant for creating realms that do not exist yet. When a realm already exists, skipping it does not mean existing data was reconciled against the new file.

### Three Important Consequences

1. Updating a ConfigMap and restarting does not prove the realm changed.
2. A Job/pod exiting cleanly or server readiness does not prove file contents were applied.
3. Deleting the import file after bootstrap does not delete the realm from the database.

Treat startup import as an initialization step with postconditions, not as an implicit reconciler.

## 3. Input Example Without Real Credentials

A ConfigMap can hold reviewed non-secret configuration. The minimal example below creates a realm and a public client using authorization code with PKCE per supported version features:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: learning-realm-bootstrap
  namespace: iam
data:
  learning-realm.json: |
    {
      "realm": "learning",
      "enabled": true,
      "registrationAllowed": false,
      "clients": [
        {
          "clientId": "practice-web",
          "enabled": true,
          "protocol": "openid-connect",
          "publicClient": true,
          "standardFlowEnabled": true,
          "implicitFlowEnabled": false,
          "directAccessGrantsEnabled": false,
          "serviceAccountsEnabled": false,
          "redirectUris": [
            "https://practice.example.com/oidc/callback"
          ],
          "webOrigins": [
            "https://practice.example.com"
          ],
          "attributes": {
            "pkce.code.challenge.method": "S256"
          }
        }
      ]
    }
```

This illustrates structure and bootstrap scope, not a complete production realm. MFA policies, session settings, registration/recovery, roles, mappers, and other configurations must be designed for the real system.

Public clients cannot hold a client secret by embedding it in a browser. Omitting secrets here does not mean every client should become public; confidential clients need proper authentication mechanisms and a separate credential provisioning workflow.

### Mounting Input for Startup Import

Illustrative workload configuration excerpt:

```yaml
args:
  - start
  - --optimized
  - --import-realm

volumeMounts:
  - name: realm-bootstrap
    mountPath: /opt/keycloak/data/import
    readOnly: true

volumes:
  - name: realm-bootstrap
    configMap:
      name: learning-realm-bootstrap
```

Database, hostname, runtime secrets, security context, and networking are configured separately. Check paths and file conventions against your exact version and ensure the mount does not unintentionally mask server artifacts or other runtime data.

## 4. ConfigMaps Are Not for Secret-Bearing Exports

A realm file can contain client secrets, user credentials, identity provider secrets, or key configurations depending on how it was generated. Never drop a raw production export into a ConfigMap or Git while merely swapping hostnames.

Separate data categories:

| Category | Management Approach to Evaluate |
|---|---|
| Non-secret configuration | Reviewed config repo with clear artifacts/versions |
| Client/provider secrets | Secret manager and targeted injection workflow |
| User credentials | Never use real accounts as sample data; handle via controlled migration goals |
| Signing keys | Manage via key providers/trust; avoid unintended copies |
| Test data | Synthetic data with an independent lifecycle |

Even a Kubernetes Secret requires read permissions, encryption at rest, and access policies. Switching resource type from ConfigMap to Secret does not by itself resolve all risks of a sensitive export.

### Template Rendering Can Produce Sensitive Artifacts

If a pipeline substitutes placeholders with secrets and writes JSON, the resulting file becomes sensitive data. Protect the workspace, logs, caches, and CI artifacts—not just the final object.

Do not assume every template syntax is automatically interpolated by Keycloak. Distinguish version-supported variable substitution from external rendering steps, then verify final values without printing secrets.

## 5. CLI Import Tool in a Job

A Job can orchestrate an import independently, yet it remains a process accessing and modifying Keycloak's database. Running inside a Kubernetes Job does not automatically make an operation safe against a live serving system.

Illustrative command expressing intent not to overwrite existing realms in versions with that option:

```text
/opt/keycloak/bin/kc.sh import
  --dir /work/realm-import
  --override=false
```

When translated into `args`, these lines are arguments to one command, not independent commands. Prepare database configuration, image, and startup prerequisites per version.

### Operational Conditions

- Verify offline import procedures and node shutdown/coordination requirements in version docs.
- Never run an overwriting Job directly against a live serving realm merely because database connectivity exists.
- Choose skip vs. override behavior explicitly rather than relying on defaults.
- Protect database credentials and input files inside the Job.
- Define permissions, timeouts, and output retention without exposing secrets.
- Never use an import Job to alter schemas manually or bypass migrations.

For small updates inside an active realm, the Admin API or configuration-as-code tooling is usually far more targeted than a full realm import.

## 6. Operator and Import Resources

A Keycloak Operator may provide a realm import resource depending on version and CRDs. When choosing this path, verify:

- Whether the Operator and CRD match the Keycloak version.
- How the resource references the exact target deployment.
- Whether it only creates missing realms or supports other updates.
- Which conditions `status` reports and how failures surface.
- How deleting or editing the import resource affects the created realm.
- How Secrets and placeholders are resolved.

Do not assume editing a field in an import resource will update an existing realm. Semantics depend on the real controller.

If the Operator manages child workloads/jobs, avoid hand-editing owned resources expecting changes to persist. Edit supported inputs and verify reconciliation.

## 7. Coordinating So Multiple Actors Do Not Import Concurrently

Multiple replicas can boot together, pipelines can rerun, and a GitOps controller can recreate Jobs. Establish clearly who is authorized to initialize a realm and when.

Do not assume "skip if realm exists" is enough to make concurrent importers safe in every scenario. Test your version's locking/coordination behavior and design proper orchestration.

Coordination patterns can include:

- Running a controlled bootstrap step before opening traffic per supported procedures.
- Designating one pipeline/controller with clear identity and ownership.
- Binding execution state to the target environment and input version.
- Preventing two releases from modifying one target concurrently outside design.

Never invent a local lockfile inside one Pod's filesystem and expect other Jobs to observe it.

### Job Retries Must Be Designed

A connection failure or Job timeout does not prove zero data was written. Never blindly retry in overwrite mode just to "make sure it applies."

Before retrying, check realm state and postconditions. Depending on the operation, verify transaction boundaries/import units and recovery steps rather than assuming the entire import is always one atomic transaction.

## 8. Desired-State-Driven Pipeline

```mermaid
flowchart TD
    INPUT[Reviewed input free of unintended secrets] --> VALIDATE[Validate structure, policy, and version]
    VALIDATE --> TARGET[Verify exact target environment and realm]
    TARGET --> EXISTS{Realm already exists?}
    EXISTS -->|No| IMPORT[Import via chosen mechanism]
    EXISTS -->|Yes| VERIFY[Read and verify current state]
    IMPORT --> VERIFY
    VERIFY --> MATCH{Postconditions met?}
    MATCH -->|Yes| DONE[Complete with evidence]
    MATCH -->|No| HOLD[Halt dependent changes; handle via explicit plan]
```

If the realm already exists yet diverges from expected configuration, the pipeline should not silently switch to overwrite. It requires an intentional change, such as targeted API updates with review and testing.

### Pre-Import Checks

- Valid JSON targeting the intended realm.
- No real credentials or out-of-scope personal data.
- Redirect URIs, origins, and endpoints point to the right environment.
- No out-of-policy grants or privileged roles enabled.
- Referenced providers, themes, and features exist in the image and are supported.
- No database or integration settings pointing at production when targeting test.
- Issuer and key migration plan if migrating an identity authority.

Structural validation does not prove security policy compliance. Valid JSON can still grant overly broad roles or contain unauthorized callbacks.

## 9. Postconditions Matter More Than Exit Codes

After import, query the target state through an authorized path and verify meaningful properties:

| Postcondition | Example Evidence |
|---|---|
| Correct realm | Target realm exists and is enabled as intended |
| Correct clients | Client IDs, client types, and flows enabled/disabled properly |
| Correct trust targets | Redirect URIs, origins, and logout URLs match approved set |
| Correct permissions | Roles, groups, scopes, and service accounts match design |
| Correct providers | Valid configs/references; not connected to wrong environment |
| Correct issuer | Discovery and new tokens reflect canonical address |
| Working flows | Representative login/token/MFA succeed and disallowed cases are rejected |

A version marker can aid traceability, but does not replace checking critical configuration. A marker can be edited independently or exist even when part of an operation failed.

Likewise, do not mechanically diff raw API responses against input JSON. The server generates IDs/defaults and masks sensitive fields. Choose postconditions that remain stable and verifiable across versions.

## 10. Updating Existing Realms with Scoped Changes

Once a realm is in use, modifying a callback or role affects active clients and users. Update mechanisms should address target resources and modify only the intended scope.

Examples:

- Adding a reviewed redirect URI.
- Revoking an unneeded role from a service account.
- Adjusting session policy or required actions per plan.
- Disabling an identity provider after resolving dependencies.

Never overwrite everything with an old realm JSON snapshot just because it contains one field to update. Doing so can wipe subsequent changes or restore revoked credentials and permissions.

### Checksum Annotations Do Not Turn Import into Update

A checksum annotation can trigger workload rollouts when a ConfigMap changes. Yet if the startup importer skips existing realms, the rollout simply runs the skip step again.

Helm hooks, newly named Jobs, or re-running controllers also do not alter the import tool's semantics. Choose an update mechanism genuinely suited to updates.

## 11. Pipeline Identity and Access Control

Automated import/configuration can alter trust boundaries. Execution identities must hold permissions matching the method:

- CLI/database Jobs need database credentials and privileges per supported procedures.
- Admin API automation needs scoped administrative roles, never blanket full admin by default.
- Operators/controllers need RBAC limited to resources they actually manage.

Do not share one personal admin account across every pipeline. Do not leave privileged bootstrap credentials mounted across all replicas if needed only for one phase.

Control who can modify JSON/templates, ConfigMaps, Jobs, and images. Anyone able to alter import inputs can add clients/roles or alter trust relationships without touching the Admin Console.

## 12. Separate Realm Bootstrap from Server Admin Bootstrap

Creating the server's initial admin account and importing an application realm are two separate tasks. Never embed a long-lived super-admin account into every sample realm file just to simplify pipeline login.

If your version provides a bootstrap admin mechanism, follow its supported lifecycle, protect the credential, and handle temporary access per plan once the system is initialized.

Application realms also must not carry guessable sample accounts or passwords in production deployments. Training/test data must stay isolated by environment.

## 13. Failure, Rollback, and Cleanup

### When Import Fails

Preserve investigative artifacts/evidence in a protected location. Check target environment, formatting errors, dependencies, permissions, version compatibility, and partially written state before retrying.

Never print full secret-bearing JSON in error logs. An import failure can dump sensitive data in stack traces or tool output unless properly handled.

### When Undoing Changes

Undoing a fresh unused realm differs from rolling back a realm with active users, sessions, and new data. Choose actions based on actual state rather than defaulting to deleting and recreating the realm.

Import/export does not replace full backups. For changes carrying data risk, have backup/restore and recovery capabilities covering security revocations that must remain enforced.

### Artifact and Resource Cleanup

Job logs, rendered files, and temporary volumes need explicit retention policies. Deleting a ConfigMap, Job, or import resource does not imply the realm was deleted from the database; conversely, GitOps pruning must not inadvertently trigger unintended data deletion.

Document clearly that Kubernetes resource lifecycles and realm data lifecycles are separate layers.

## 14. Automation Verification Matrix

| Scenario | Expected Result |
|---|---|
| Realm does not exist yet | Created and passes postconditions |
| Re-running same input | No duplicates; state verified |
| Input changes while realm exists | Does not report updated if importer only skips |
| Input includes out-of-policy callback | Pipeline blocks before applying |
| Invalid JSON or missing provider | Fails cleanly without proceeding with dependent steps as if successful |
| Two overlapping executions | No conflicts beyond designed coordination |
| Job timeout or connection loss | State inspected prior to retry; no blind overwrite |
| Missing secret | Controlled failure without printing sensitive values |
| Staging import | Does not hit production providers or databases unexpectedly |
| Pod restart after bootstrap | Realm remains intact without relying on re-import to retain config |
| Deleting import resource | Data behavior matches verified semantics |
| Image/Operator upgrade | Format, flags, and postconditions continue working |

Test both allowed and forbidden paths. Simply logging in as admin does not prove a public client enforces PKCE, redirect URIs, and roles correctly.

## 15. Diagnosing Common Failures

### File Exists in Pod, Realm Does Not Appear

Verify exact directory/filename, JSON syntax, startup flags, mounts, and targeted logs. Confirm effective image and `args` on the process after controller mutations.

### Edited JSON, Realm Unchanged

First check whether the realm already existed and the importer skipped it. If so, use an appropriate update workflow; never delete a realm just to force startup import to run again.

### Green Pipeline, Missing Client Config

Exit codes may reflect only process completion or skipping an existing realm. Add resource/flow postconditions and block dependent releases until met.

### Test Import Sends Emails or Calls Production IdP

Input still holds live addresses/credentials or networking lacks isolation. Block unnecessary paths before running, sanitize inputs, and re-verify dependencies.

### New Job Wiped Prior Realm Edits

Check override flags and the artifact used. An old export is not a valid desired-state source at all times.

### Operator Keeps Recreating Child Resources

Inspect ownership/reconcile model. Change supported inputs rather than hand-editing controller-managed Jobs or Deployments.

## 16. Learning Platform Pipeline Example

A platform needs to initialize realm `learning` across new environments. The team stores reviewed non-secret config and manages environment-specific secrets and providers separately.

The pipeline runs:

1. Validates JSON, grant types, callbacks, and origins.
2. Confirms exact target database and deployment.
3. Executes one coordinated bootstrap mechanism for the selected version.
4. Reads back realm/clients and runs representative token/login tests.
5. Records artifact version and evidence without storing tokens or secrets.

Months later, the team needs a new callback URI. They do not simply edit the ConfigMap and restart because the realm already exists. The change is applied via scoped API/configuration tooling and re-verified.

During a drill, a re-run encounters an existing realm with divergent config. The pipeline marks postconditions unmet instead of reporting success from the skip step, preventing an app release from shipping against an unregistered callback.

## 17. Completion Criteria

An automated realm import pipeline has sufficient operational basis when:

- Bootstrap, update, and migration goals are clearly distinguished.
- Tools and skip/override semantics are confirmed for the exact version.
- Inputs are versioned, reviewed, and free of unintended secrets or live data.
- Coordination prevents concurrent actors from modifying the same target outside design.
- Pipeline credentials and permissions follow least privilege for the task.
- Postconditions verify configuration and identity flows, not just exit codes or readiness.
- Retries and rollbacks do not blindly overwrite or delete data.
- Kubernetes resources and realm data have separately governed lifecycles.

Automated import excels at turning an approved initial state into a verifiable outcome. Pipeline reliability comes from knowing when to create, when to skip, and when to apply a dedicated, intentional configuration update.