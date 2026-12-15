# Realm Export, Import, and Limits of Exported Data

Realm export extracts configuration and a subset of identity data into JSON; import loads supported data into a Keycloak environment. Both operations are useful for setting up labs, transferring configurations, or planned migrations. However, a JSON file downloaded from the Admin Console is not a complete replica of an entire running system.

This lesson belongs to the **Realm Management** chapter, distinguishing export/import paths, user export options, and parts that must be handled outside exported files. The content applies to centralized identity platforms, independent of integrating application languages or frameworks.

## 1. Expected Outcomes

After this lesson, learners can:

- Choose Console, CLI, or startup import appropriately for the goal.
- Export a single exact realm instead of accidentally dumping the whole server.
- Understand with/without-user options and file-splitting strategies.
- Maintain file naming conventions for directory imports.
- Distinguish skip, fail, and overwrite across mechanisms.
- Handle secrets, credentials, external sources, and infrastructure dependencies.
- Explain export limitations compared to a backup/restore plan.
- Verify post-import state using both data inspection and login journeys.

Examples use the `acme-export-lab` realm, a source server, and an independent lab target server. Do not overwrite live realms serving real applications for experimentation.

## 2. Start from the Goal Rather Than the Export Button

| Goal | Path to Consider | What Must Be Clarified |
|---|---|---|
| Save a configuration template for reuse | Appropriate export then sanitize | Are real users or secrets needed? |
| Inspect partial config on a running server | Partial export | Which resources are selected and which values are masked? |
| Migrate realm with users in a planned move | CLI export/import per version constraints | Consistency, user data, and external sources |
| Initialize a nonexistent realm in lab setup | Startup import | Filenames and behavior if the realm already exists |
| Add resources to an existing realm | Appropriate partial import/API | Conflict rules and change scope |
| Full system recovery after an incident | Tested backup/restore plan | DB, secrets, key material, images, and non-export state |

An artifact suited to the first goal may fail the last goal. Do not label every file a "backup" while overlooking what data it actually contains.

### 2.1. Three Levels of Data

```text
Reusable configuration template
    ↓ optionally add selected data
Realm config/data transfer artifact
    ↓ requires additional system state and resources
Identity service recovery plan
```

This is a purpose-based classification. It does not mean an export automatically upgrades into a complete backup just by toggling one option.

## 3. Distinguishing the Mechanisms

### 3.1. Partial Export in the Admin Console

The Console provides partial configuration export for an active realm, selecting resources such as clients, roles, or groups. According to Keycloak documentation, this does not export users, and sensitive values like passwords/client secrets are masked.

Therefore, files downloaded from the Console are useful for inspection or controlled configuration input, but must not be treated as a full transfer of accounts and credentials to another server. [Keycloak Import/Export Guide](https://www.keycloak.org/server/importExport).

### 3.2. CLI Export and Import

The CLI is a standalone tool invocation that connects to the DB to execute work and exit, not a request sent to a running Admin Console.

This has two implications:

- The tool must use the exact DB configuration, version, and required extensions.
- Running node states and data consistency must be addressed in the operations plan.

Do not spin up a new container with default DB settings and assume it is exporting the production cluster's DB just because the image matches.

### 3.3. Startup Import

Startup import initializes realms from files in the import directory when the server starts. It suits provisioning realms that do not yet exist, not syncing ongoing changes into existing realms.

### 3.4. Partial Import

Partial import adds supported resources into an existing realm, applying chosen conflict-handling rules. This scope differs from replacing an entire DB or restoring all historical state.

The Admin REST API exposes dedicated `partial-export` and `partialImport` endpoints; they are not equivalent to top-level realm `GET` or `PUT` representations. [Partial Export/Import API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

## 4. Preparing a Consistent, Properly Scoped Export

Document details before running:

```text
Source: actual hostname/environment and DB used
Realm: acme-export-lab
Source Keycloak version
Related extensions/themes
Goal: configuration only or including users
Artifact path and read permissions
Node status during export
Person responsible for handling the artifact
```

For CLI export, schedule a maintenance window and stop nodes per your version's guide so data does not change mid-export. For overwriting imports, stopping nodes is especially critical because the CLI tool does not join the cluster cache like a serving node.

Do not stop just one container while leaving other replicas running and modifying users or settings.

### 4.1. Tool Configuration Must Point to the Exact DB

DB host, DB/schema name, credentials, and runtime flags must match the respective source or target environment. Sensitive values should be supplied via controlled configuration mechanisms rather than literal commands in shell history or CI logs.

If using an optimized image, apply `--optimized` per version guidelines and keep build options consistent. Never mix arbitrary build/runtime options between the CLI tool and server.

### 4.2. Choose a Dedicated Artifact Directory

Use a fresh output directory for each export run. This prevents mixing old user files with new realms or picking up leftovers from a failed run.

Never export directly into a shared repository. Before sharing, check whether secrets, credentials, and personal data are present in the file set.

## 5. Example: CLI Export of a Single Realm

Commands here illustrate steps for a prepared environment; they are not commands to run blindly against an existing live server.

On a Windows distribution, from a Keycloak directory configured with the exact DB:

```powershell
.\bin\kc.bat export `
    --dir 'C:\KeycloakLabs\exports\acme-export-lab-run-a' `
    --realm acme-export-lab `
    --users different_files `
    --users-per-file 100
```

On shell-based operating systems, use `bin/kc.sh` with the equivalent flags.

Decisions in this example:

- `--realm` restricts which realm is exported.
- `--dir` places outputs in a dedicated directory.
- User strategy is specified explicitly rather than relying on memory of defaults.
- File size is chosen to aid processing and inspection.

Do not omit `--realm` when you only want one realm. The tool can export all realms if unscoped, increasing both volume and artifact sensitivity.

### 5.1. User Export Strategies

| `--users` Value | How Data Is Organized |
|---|---|
| `skip` | Do not export users |
| `different_files` | Split users across multiple files |
| `realm_file` | Include users inside the realm file |
| `same_file` | Place users in a single separate file for the realm's users |

Choose based on your goal. A classroom config template usually should not carry real users; an account migration requires verifying full data and compatibility.

For large user sets, splitting into directory/files avoids a massive single JSON and memory pressure. Benchmark resources and runtime on representative data rather than extrapolating from a few-user lab.

### 5.2. Exporting to a Single File

Example:

```powershell
.\bin\kc.bat export `
    --file 'C:\KeycloakLabs\exports\acme-export-lab-run-b.json' `
    --realm acme-export-lab
```

Choose a single file when size and workflow suit it. Do not assume adding all directory-mode flags to single-file mode works identically; check `export --help` and documentation for your version.

Do not conclude a file is "complete" just because its filename contains `full` or it is large. Contents and export method determine scope.

## 6. Inspecting Files After Export

A conventional export directory may contain:

```text
acme-export-lab-realm.json
acme-export-lab-users-0.json
acme-export-lab-users-1.json
acme-export-lab-federated-users-0.json   if this export method produces it
```

Do not manually create a federated file just to match the example. Produced files depend on actual data and export settings.

Verify:

1. The process exited cleanly, not just "a file appeared".
2. Files contain valid, untruncated JSON.
3. The realm inside matches the intended scope.
4. User files match the export output and selected options.
5. Outputs from multiple uncoordinated runs are not mixed together.
6. Directory read permissions reflect sensitivity.

Hashes/checksums can verify files were not altered in transit. Checksums do not prove files lack secrets or that data is consistent; those are separate checks.

### 6.1. Filenames Are a Contract for Directory Import

During directory import or startup import, naming conventions help the tool recognize the realm and associated user files. Arbitrary renaming can cause files to be skipped or misprocessed.

If renaming a realm within an artifact, update contents, filenames, and integration references consistently. Do not run a global search-and-replace across the directory and assume all URLs and identifiers are right.

### 6.2. Do Not Merely Count JSON Lines

Line counts vary with formatting. A minified one-line JSON can hold many objects; a pretty-printed multi-line file does not mean more users.

Inspect objects structurally and compare against source counts. For a lab realm, cross-check against the synthetic ID/username list created earlier.

## 7. Importing via CLI into a Lab Target Server

### 7.1. Check the Target Before Running

Confirm:

- Target server and target DB are an isolated lab, not the source DB.
- Target nodes have been handled per import plan.
- Whether the target realm name already exists.
- Required version and extensions are present.
- Input files and secrets needing provisioning have been checked.
- A suitable post-import administrative path exists.

Never reuse the same source DB environment variables for both export and import without verifying. That is an easy way to push data into the wrong place.

### 7.2. Specify Override Policy Explicitly

Example importing into a new environment without overwriting an existing realm:

```powershell
.\bin\kc.bat import `
    --dir 'C:\KeycloakLabs\imports\acme-export-lab-run-a' `
    --override false
```

A single file can use:

```powershell
.\bin\kc.bat import `
    --file 'C:\KeycloakLabs\imports\acme-export-lab-run-b.json' `
    --override false
```

Do not omit the flag assuming the default protects existing realms. Current CLI documentation specifies `override` defaults to `true`; always make the decision explicit in procedures. [Import Options and Override Rules](https://www.keycloak.org/server/importExport).

`override=false` also does not mean updates were synced into a matching existing realm. If an existing realm was skipped, read the logs and record that exact outcome.

### 7.3. Overwrite Is a Lifecycle Change, Not a Minor Merge

Overwriting a realm can alter broad identity scopes and configurations. Do not interpret it as a `PATCH` updating only one newly added JSON field.

When adjusting a few clients or attributes on a live system, use resource-appropriate management mechanisms and a change plan. Do not choose CLI overwrite simply because a JSON file is handy.

Because CLI import does not synchronize cluster caches like a serving node, do not overwrite while nodes are actively serving old state. Planning must cover DB state, caches, restarts, and verification.

## 8. Startup Import: For Initialization, Not Config Sync

Keycloak supports:

```text
bin/kc.sh start --import-realm
```

Or the corresponding `.bat` script. For development labs, startup mode must still be chosen intentionally per environment rather than copying production commands blindly.

In Keycloak containers, the standard import directory is:

```text
/opt/keycloak/data/import
```

Mount the directory containing properly named JSON files. Use a read-only mount when workflow permits to protect input artifacts from unexpected modification.

### 8.1. Existing Realms Are Skipped

A common scenario:

1. First run imports `acme-export-lab`.
2. Learner edits JSON to add a role.
3. Learner restarts with `--import-realm`.
4. The new role does not appear in the existing realm.

This matches startup import's behavior of skipping existing realms. Restarting does not turn it into a drift management tool or apply incremental changes.

Do not delete a realm just to force re-reading JSON without evaluating users, sessions, and integrations. Choose an appropriate update workflow or reset an isolated lab intentionally.

### 8.2. Startup Time and Data Volumes

Import happens during startup; the server is not fully ready until required steps finish. For large datasets, probes and timeouts must match measured timings.

A persistent volume already containing a realm causes subsequent startups to take the skip branch even if the container was recreated. Container lifecycle and DB lifecycle are not identical.

## 9. Partial Export/Import in Console and API

### 9.1. Using Partial Export for Its Intended Purpose

Select the realm, open the partial export action, and pick resource types. Inspect the resulting file before use.

Points to confirm:

- Users are not exported via Console partial export.
- Masked secrets are not usable secrets at the target.
- Default filenames are not guaranteed to fit another import mechanism's naming convention.
- Selected resources may reference roles, scopes, or components that were not selected.

A partial artifact can still contain internal names, URLs, groups, or configuration details. "Secrets masked" does not mean "safe to publish the entire file".

### 9.2. Partial Import Conflict Handling

When importing into an existing realm, choices like fail, skip, or overwrite must be understood per resource and supported mechanism:

| Choice | Intent | What to Verify |
|---|---|---|
| Fail | Reject conflicts per import mechanism | Returned status and final state |
| Skip | Keep existing conflicting resources | Which differences were not applied |
| Overwrite | Replace conflicting resources from input | Relationships, secrets, and post-change behavior |

Do not assume a partial import error guarantees zero changes occurred unless the contract guarantees atomicity. Check results and re-read affected resources.

Partial import can accept data from certain CLI files, including users when input fits supported formats. This differs from Console's ability to export users. Distinguish import capabilities from export capabilities for each path.

### 9.3. Do Not Replace Dedicated APIs with Arbitrary Imports

The Admin REST API provides dedicated operations for managing users, clients, roles, and settings. If the goal is updating one client, a scoped update API is usually easier to verify than a multi-resource partial import.

Meanwhile, `GET /admin/realms/{realm}` returns only the top-level representation, not a full export of all users and clients. The corresponding `PUT` is also not a mechanism to import all nested objects into a realm. [Admin REST API Contract](https://www.keycloak.org/docs-api/latest/rest-api/).

## 10. What Exports Do Not Prove or Carry Over

### 10.1. Operational State Is Not Fully in JSON

Keycloak documentation notes limitations such as not exporting user/admin events, persisted sessions, and certain other operational state. Specific datasets should be checked against your version, especially when using newer features. [Import/Export Data Limits](https://www.keycloak.org/server/importExport).

From this follow migration plan limits:

- Users may need to log in again; never promise to preserve all active sessions.
- JSON does not replace audit history in monitoring systems.
- Token revocation state or pending tasks may require separate recovery mechanisms.
- Import success does not prove all legacy credentials and access paths behave identically.

### 10.2. External Identity Sources

A realm may hold configurations for LDAP or external identity providers. Artifacts do not copy the entire LDAP directory, social accounts, or sessions at those IdPs.

Identify which data lives in Keycloak, which is read in real time, and which connection credentials must be provisioned at the target. Having a `federated-users` file does not prove you have a full backup of external identity systems.

### 10.3. Infrastructure and Filesystem Resources

A realm may reference themes, extensions, certificates, or external key material. JSON does not package every file, provider, or key-holding device the server depends on.

Likewise, reverse proxies, DNS, public TLS, NetworkPolicies, DBs, and deployment secrets have separate lifecycles. Importing a realm does not reconstruct those components.

### 10.4. Business Data and User Links

A learning platform may store progress, submissions, and user relationships in its own DB. Realm exports do not contain this business data.

During migration, define how application identifiers are preserved or mapped, such as `(issuer, subject)` for OIDC. Do not match solely on email and assign all old data to a new account sharing that email.

## 11. Secrets, Credentials, and Personal Data

### 11.1. Classifying Artifacts Before Storage

| Item Encountered | How to Treat It |
|---|---|
| URLs and client names | May disclose internal architecture |
| User profiles/attributes | Identifying data requiring restricted access |
| Password hashes and credential metadata if exported | Still sensitive data, not harmless |
| Client secrets or integration credentials if present | Must be protected and planned for re-issuance/rotation |
| Cryptographic material or key references | Identify actual custody and usage permissions |
| Masked values | Must not be treated as usable target credentials |

Do not expect to recover plaintext passwords from password hashes. If credential migration is supported, usability depends on format, algorithm, and compatibility that must be tested.

Never commit a full CLI export to Git just because you do not see plaintext passwords in the first few lines.

### 11.2. Clean Templates vs. Migration Artifacts Have Different Goals

A lab template may intentionally omit real users, drop secrets, and rewrite URLs by design. A migration artifact must preserve exact authorized data and pair with target secret provisioning.

Do not sanitize your only copy directly and assume it still fulfills the original recovery goal. Create working copies per workflow and label each artifact's purpose.

### 11.3. Environment Placeholders

Keycloak supports placeholders for environment-supplied values in realm configuration files on supported paths. Conceptual example:

```json
{
  "realm": "${LAB_REALM_NAME}",
  "enabled": true
}
```

Use files only from trusted sources with controlled variable sets. An artifact capable of referencing environment variables must not be treated as wholly passive data; prevent it from routing secrets into fields that may be displayed or exported.

Do not assume exporting after import preserves placeholders rather than resolved values. Inspect resulting artifacts before sharing.

## 12. Version Compatibility and Environment Promotion Plans

Record source/target versions and extensions. Do not assume JSON from any Keycloak version can be imported arbitrarily in either direction.

A sound workflow:

1. Select supported version pairs per relevant guides.
2. Test on representative data in an isolated environment.
3. Inspect logs for warnings, unrecognized fields, and reference errors.
4. Test configuration alongside application journeys.
5. Define rollback suitable for the DB and version.

Do not use export/import as a shortcut to skip an entire upgrade process. Schema migrations, feature changes, and integration contract changes may require separate work.

Rolling back an image after the DB has changed also does not automatically create a complete rollback. Backup/restore must be designed and tested for the actual system.

## 13. Post-Import Verification

An import reporting success must be paired with multi-layer evidence:

| Layer | Verification |
|---|---|
| Realm | Name, enabled status, top-level settings, and context are right |
| Resources | Clients, roles, groups, mappers, and key relationships |
| Users | Right scope, counts, and preserved identifiers |
| Credentials | Login methods and MFA work per policy |
| Protocols | Issuer, discovery, metadata, and callbacks |
| External integrations | IdPs, user sources, SMTP, and connectivity permissions |
| Applications | Claims/permissions and business data links |
| Operations | No unexpected re-imports or unplanned recreation |

Do not test with a single admin account and conclude every client/user works. Pick representative cases: local users, brokered users, MFA, and service accounts if used.

When target environments have new hostnames, issuers and action URLs may require controlled changes. Do not relax API issuer checks to mask an incomplete target configuration.

## 14. Hands-On Comparison of Three Artifacts

Use a lab realm with one client, one role, one group, and a few synthetic users:

1. Record source resources and verification goals.
2. Run Console partial export selecting resources to observe.
3. Inspect the Console file for users (present/absent) and masked values; do not expose sensitive data.
4. Prepare a CLI export window per guidelines, exporting the realm alone without users.
5. Export another separate bundle with users split across files.
6. Compare the structure of all three artifacts, not just filenames or sizes.
7. Import the chosen bundle into an independent lab target server with `override=false` explicitly set.
8. Start the target and run appropriate data/login verifications.
9. Retry startup import when the realm already exists to observe the skip branch; do not use a real realm.
10. Clean up artifacts, users, and secrets per exercise lifecycle.

Separately document what was not transferred, such as event history or active sessions. If the lab tested only a config template, do not record that full system recovery was achieved.

Report template:

```text
Source and target:
Versions and related extensions:
Realm and data scope:
Export/import mechanism:
User option and file-splitting strategy:
Node/DB state during operation:
Conflict/override policy:
Secrets provisioned separately:
Data not carried over:
Verification results:
Artifact storage location and cleanup status:
```

## 15. Common Errors

| Symptom | What to Check |
|---|---|
| Export has no users | Was Console partial export used or `skip` selected? |
| Target client fails authentication | Secret was masked, not provisioned properly, or changed unexpectedly |
| Restart ignores updated JSON | Startup import skips already-existing realms |
| User files are skipped | Filenames, directory, file set, and import conventions |
| Imported into wrong DB | Tool's actual DB config differed from intended target |
| Realm overwritten unintentionally | Override not set explicitly or target check missed |
| Some nodes still serve old settings | Overwriting import ran while cluster was active/caches unhandled |
| Target missing theme/provider | Artifact does not include referenced runtime components |
| Login succeeds but app sees different user | Issuer, subject, or linking rules changed |
| File parses cleanly yet behavior fails | Only syntax was checked; relationships and integrations were not verified |

Do not fix a failed import by wiping the entire DB or a shared realm. Preserve evidence first, identify what changed, and apply properly scoped recovery.

## 16. Self-Check Questions

1. How does Console partial export differ from a CLI export with users?
2. Why cannot `*` values in a Console file be used as secrets on a target server?
3. Why must `--realm` be specified when exporting only one realm?
4. How do file naming conventions affect directory import and startup import?
5. How do startup import and CLI import differ when a realm already exists?
6. Why should override be specified explicitly rather than relying on defaults?
7. Which operational states and resources cannot be restored by default from realm JSON alone?
8. Why must a file containing password hashes still be treated as sensitive data?
9. What evidence is still missing after a successful import before switching applications to the target?

The value of export/import lies in knowing precisely what data moves and what conditions must be reconstructed. An artifact becomes a reliable operational tool only when its scope, secret protection, and verification criteria are clearly defined.