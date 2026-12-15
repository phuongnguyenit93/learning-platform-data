# Configuration Import/Export Differs from Database Backup

A realm export file may suffice to rebuild part of a configuration, but must not be assumed to be a complete snapshot of a Keycloak system at a point in time. Conversely, a database backup can restore broad persisted data, yet does not automatically prepare images, providers, external secrets, or network paths needed for the service to operate.

The two toolsets serve different purposes: **import/export** works with a logical representation of selected data; **database backup/restore** restores state persisted in the database system within the scope and consistency guarantees of the backup method.

This lesson belongs to the **Data and Configuration** chapter and helps choose the right tool for environment migrations, configuration management, upgrades, or incident recovery. The content applies to Keycloak as a general identity platform, independent of the language or framework of integrated applications.

## 1. Start from the Objective to Achieve

Before picking an export command, clarify the practical question:

| Objective | Typically Suitable Toolset | What to Verify |
|---|---|---|
| Spin up a test realm with selected configuration | Sanitized export/import or intentionally managed config | No unintended production credentials/data included |
| Migrate a realm to another deployment | Export/import per version-supported workflow | Users, credentials, providers, keys, and dependency addresses |
| Recover after database corruption or loss | Backup/restore and dependency plan | RPO, RTO, consistency, versions, and out-of-database secrets |
| Restore state to a point in time | Database backup/PITR mechanism if designed | Base backup, transaction logs, timestamp, and recovery scope |
| Put configuration under change management | Desensitized representation and suitable apply mechanism | Do not treat raw exports as safe config to commit |
| Revert a specific client change | Admin API/config management tool or controlled action | Do not roll back the entire database just to fix one attribute |

No single file or command fits all of these objectives.

## 2. Import/Export Is a Scoped Logical Representation

Export converts selected data into a structure the import tool can understand, typically JSON. Scope depends on the interface/tool, options, version, and data types.

Different export methods should not be treated as equivalent:

- Export via command-line tool.
- Partial export via admin UI/API.
- A custom script reading selected resources via the Admin REST API.

They can differ in users, credentials, masked fields, object types, and dependency references. A file obtained via API is not automatically a complete copy merely because it is named `realm-export.json`.

### Configuration Can Also Be Secret

A realm contains more than client and role names. Depending on the export type, the artifact may contain or reference:

- Client secrets and client authentication configurations.
- Password hashes or user credentials.
- Key provider configurations and key material within export scope.
- SMTP, identity provider, or user federation secrets.
- Personal data, groups, roles, and organizational attributes.

One export form may mask/omit certain secrets, while another retains data needed for import. Verify based on actual contents and mechanism rather than assuming from asterisks displayed in the UI.

A human-readable JSON file is not automatically safe to push to Git or send over chat.

## 3. Database Backups Capture State at Another Layer

A consistent database backup restores data actually stored within that database's scope at the chosen recovery point. It can include state that realm exports are not intended to preserve.

However, database scope still has limits:

- Custom providers/themes live in images or artifacts outside the database.
- Runtime configuration and database access credentials may reside in a secret manager.
- Private keys may be managed outside the database.
- External LDAP or identity providers have their own data and lifecycles.
- DNS, TLS, reverse proxies, and network policies are not automatically restored by the database.

Therefore, "having a database backup" does not by itself guarantee service recovery. The plan must align data with the server version, configurations, and dependencies.

```mermaid
flowchart LR
    DB[(Database data)] --> DBB[Database backup / PITR]
    REALM[Selected realm config and data] --> EXP[Logical export]
    IMAGE[Image, providers, themes] --> ART[Artifact repository]
    SECRET[External secrets and keys] --> SEC[Dedicated management/recovery process]
    DBB --> REC[Tested recovery capability]
    ART --> REC
    SEC --> REC
    EXP --> MIG[Intentional migration or config bootstrapping]
```

## 4. Scope Comparison Table

| Attribute | Realm Import/Export | Database Backup/Restore |
|---|---|---|
| Unit of operation | Realm and objects represented per tool/options | Database, schema, or unit supported by backup technology |
| Data form | Logical at Keycloak level | Logical/physical database backup format per method |
| Completeness | Must be verified per export type | Covers data within backup scope; does not cover external dependencies automatically |
| Consistency while system changes | Not guaranteed to be a single-point transactional snapshot of the whole system | Achievable via database-supported consistent backup mechanisms |
| Users/credentials | Depends on tool, options, and providers | Includes everything actually stored within database scope |
| Sessions/events/runtime state | Should not be assumed preserved across all such states | Depends on persisted state types and backup scope/point |
| Selecting a single realm | Can serve this goal | Cannot by default restore one realm independently from a shared schema |
| PITR capability | Not a feature of realm export | Possible if database and backup strategy support it |
| Version migration | Only along verified/supported import paths | Requires database/schema compatibility and upgrade plan |
| Sensitivity level | Can be very high | Can be very high |

Do not use this table to infer every database backup is consistent. Arbitrarily copying files of a running database is not equivalent to a supported backup method.

## 5. Import Modes Behave Differently

### 5.1. Import via Command-Line Tool

The standalone import tool may support options to overwrite or skip existing realms depending on version/options. This can be a major mutating operation, not merely adding missing attributes.

Do not rely on defaults. Explicitly choose target realm behavior and verify in a test environment.

Illustrative example for versions with corresponding options:

```bash
# Offline example: export a realm into a protected directory.
# Database config is supplied via an appropriate channel, keeping secrets off the command line.
/opt/keycloak/bin/kc.sh export \
  --realm learning \
  --dir /work/realm-export

# Import example: explicitly express intent not to overwrite an existing realm.
/opt/keycloak/bin/kc.sh import \
  --dir /work/realm-export \
  --override=false
```

Paths above are illustrative. Options and file naming conventions must be confirmed on the version in use. An import reporting that an existing realm was skipped does not prove the realm's configuration was updated.

### 5.2. Import at Startup

Startup import mechanisms, such as booting with `--import-realm` and placing files in a supported import directory, typically serve to initialize non-existent realms.

Do not treat it as a tool to continuously synchronize configuration edits into an existing realm. Modifying JSON in an image and restarting does not ensure existing realms update to match the new file.

Startup import also does not replace database restore. It does not turn a data-less container into a full recovery merely because a login screen appears.

### 5.3. Partial Import via Administration

Partial import works on a subset of objects and has its own conflict-handling behavior. Understand the skip, overwrite, or error options offered by the UI/API.

An "overwrite" behavior in partial import is not necessarily identical to replacing an entire realm via CLI. Identify the unit of conflict and side effects for each resource group.

## 6. Consistency During Export/Import

A realm can change mid-export: users are created, credentials updated, roles/groups altered, or clients edited. Do not assume a set of sequentially written files represents a transactional snapshot of the entire realm at a single instant.

For offline CLI workflows, prepare according to version guidance and stop nodes that could write to the same data within the required scope. Stopping only the process running export does not stop other cluster nodes from modifying the database.

Similarly, overwrite imports while nodes still serve from cache can yield inconsistent state or unexpected effects. Choose timing and stop/start order per supported procedures.

### Closing the Admin UI Does Not Close All Write Sources

Even when administrator edits pause, logins, session updates, jobs, and applications still generate writes. A promise that "no one will edit configs during the export hour" does not create consistency across all data.

If the objective is backing up a live system, use a database backup mechanism designed for that goal rather than attributing snapshot semantics to realm exports.

## 7. User and Credential Exports Require Separate Evaluation

Export tools may allow selecting user scope or splitting users across multiple files. When choosing a mode, check both re-importability and whether the data truly fits the goal.

Key questions:

- Which users are stored locally and which are externally managed?
- Which credentials are actually included in the exported data?
- Do password hashes require corresponding providers/algorithms when re-authenticating?
- Are OTP or WebAuthn bound to specific configurations, domains, or other contexts?
- Are attributes, groups, roles, and identity links covered?
- How are ID references preserved, and do applications depend on `sub` or legacy identifiers?

Do not promise every account will log in simply because post-import user counts match pre-export counts. Matching counts is a useful check, yet insufficient regarding credentials, permissions, and links.

An imported user federation provider does not bring along the LDAP database. If it only holds the address and bind credentials, the target environment still depends on the corresponding external system.

## 8. Keys, Secrets, and Out-of-File References

Distinguish three cases:

1. **Export contains real secret material:** protect the artifact like credentials and evaluate moving it to the target environment.
2. **Export contains references:** restore or grant access to external secret/key providers.
3. **Export masks/omits values:** issue new credentials or complete configuration per procedure; masked data cannot be reused directly.

Never replace a masked secret with asterisks and treat it as valid. Never auto-generate a new private key to "fix import" while ignoring the impact on parties trusting the old public key.

For staging/test targets, provision dedicated secrets and keys. For disaster recovery of the same authority, plan to preserve or transition trust properly, while verifying previously revoked keys are not re-trusted.

## 9. Migrating Configuration Does Not Preserve Issuing Identity

A realm imported under a different hostname typically produces a different public issuer per configuration. Applications and APIs may validate the old issuer, cache discovery metadata, or trust a specific key set.

Audit:

- Public hostname, scheme, port, path prefix, and realm name.
- Separate frontend URL configuration if present.
- Client redirect URIs, Web Origins, and logout URLs.
- Identity provider, SMTP, LDAP, and custom provider addresses.
- Signing keys and JWKS sources used by relying parties.
- User/service account identifiers and application references.

Never disable issuer validation just to make tokens from a newly imported environment accepted. If changing the issuer is necessary, execute an explicit trust-transition plan.

### Restored Clones Must Be Isolated

Importing or restoring into a test environment may retain production credentials and addresses. Block unnecessary network paths before startup, verify the target database, and swap external integrations per plan.

Never boot a clone carrying production private keys/issuers on a path where users or applications could accidentally trust it.

## 10. Using Export for Configuration Management Has Limits

Exports can aid observation or provide a starting point, yet raw exports are not an ideal minimal specification for every workflow.

They may contain:

- System-generated IDs and fields.
- Version-specific default values.
- Secrets or personal data.
- Settings valid only for the source environment.
- Object ordering or details that make diffs hard to read.

If putting configuration under change control, use a verified selection and sanitization process. The cleaned version must have a mechanism to re-supply necessary secrets/references at apply time.

### Do Not Use Startup Import as a Default Reconciler

A continuous configuration management tool needs to read current state, compute changes, handle conflicts, apply, and verify. Startup import does not provide all of that behavior for existing realms.

To change a single client, role, or policy, pick a suitably scoped tool/API. Avoid overwriting an entire realm just to update one redirect URI.

### Keep Secrets Out of Diffs

Reviewers need to see change intent and permission scope, not client secrets or password hashes. Do not solve this by placing secret-bearing exports into a "private" repo and calling it done; repo read access and commit history still multiply secret copies.

## 11. Verifiable Export/Import Workflow

### Step 1: Lock Goal and Scope

State whether this is migration, test initialization, or partial configuration transfer; specify realms, users, and data groups to retain. Never call a limited export a full backup in runbooks.

### Step 2: Select Tool and Conflict Behavior

Choose CLI, startup import, or partial import per objective. Clarify whether the target realm already exists, whether overwriting is allowed, and which flags express that intent.

### Step 3: Prepare Consistency and Protect Artifacts

Apply version-specific node stop/coordination requirements. Prepare restricted-access storage, encrypt as needed, and avoid unprotected temporary data.

### Step 4: Record Provenance and Version

Save secret-free metadata: timestamp, Keycloak version, export type, scope options, realm, executor, and suitable integrity traces.

Version identification is critical because import capabilities and data structures can change. Never treat JSON as an immutable format across all versions.

### Step 5: Import into an Isolated Test Environment

Supply required configuration and providers; verify the target before writing. Test skip/overwrite behavior deliberately rather than waiting for production to uncover it.

### Step 6: Verify Functionality

Cross-check configuration, permissions, and key flows. For user migrations, test representative credential types, links, and attributes—not just admin accounts.

### Step 7: Execute Against Real Target per Plan

Apply at the scheduled window, monitor errors, re-verify, and keep an appropriate recovery option ready. Manage export files and temporary data afterward per retention policy.

## 12. Backup/Restore Requires a Different Evidence Set

For database backups, verify:

- Backups are created using a supported consistent method.
- If using PITR, sufficient base backups/logs exist and valid recovery timestamps are known.
- Artifacts are encrypted, integrity-checked, and protected from unauthorized deletion/modification.
- Decryption keys and restore permissions are available when needed.
- Compatible images/providers/configurations exist.
- Restores are tested in an isolated environment, measuring actual RPO/RTO.
- Credential/permission revocations newer than the backup are re-applied before opening the service.

A successful realm import does not replace any of the backup/PITR evidence above. A successful database restore also does not prove login flows work if secret providers or hostnames remain wrong.

## 13. Post-Import or Post-Restore Verification Matrix

| Category | Check After Import | Check After Database Restore |
|---|---|---|
| Version | Tool and data compatible along chosen path | Server/schema/database match recovery plan |
| Realm/clients | Objects, flows, scopes, mappers, URIs, and permissions | State at recovery point and changes requiring re-application |
| Users | Counts, identifiers, attributes, groups/roles | Data loss within RPO and accuracy of permissions |
| Credentials | Migrated credential types work properly | Only authorized credentials remain valid |
| Federation | Connections and links point to right environment sources | Recoverability of out-of-database dependencies |
| Keys | Material/references valid and relying-party trust aligned | Revoked keys not re-trusted; signing functions work |
| Issuer/URL | Discovery and tokens point to right target | Restored serving path preserves expected identity |
| Sessions | Do not assume preserved from export | Check actual state per persistence mechanism and policy |
| Sensitive data | No leaks via files/logs/test environments | No leaks via artifacts, temporary plaintext, or restore logs |

For critical flows, force fresh actions such as logging in and requesting new tokens. An API returning success using a previously cached token does not prove the new environment works properly.

## 14. Common Misconceptions

### "We have a realm JSON file, so we have disaster recovery"

The file may lack users, credentials, sessions, dependencies, or out-of-scope data. Run a successful recovery drill meeting RPO/RTO rather than just verifying the file exists.

### "UI export and CLI export must be the same"

They differ in scope and secret masking. Inspect the exact tool/options used.

### "Import finished, so the realm is updated"

Existing realms may have been skipped or only partially processed. Cross-check target state and targeted logs.

### "Restoring an old database is a safe way to undo a config mistake"

Restores can erase other data and reinstate revoked permissions/credentials. Fixing the specific resource via appropriate admin tools usually has a much smaller blast radius.

### "Changing the hostname is enough to turn a production copy into a test environment"

Secrets, private keys, provider addresses, and user data may still be production's. Isolate and swap/sanitize data per plan.

### "Just back up the database; no need to record image versions"

Schemas, providers, and runtime have compatibility relationships. Matching artifacts/configurations are required to use restored data.

## 15. Example Tool Selection in the Learning Platform

A platform has three needs:

**First need: spin up a training environment.** The team selects a sanitized realm representation, creates synthetic users, and supplies dedicated test secrets/keys. They do not copy raw production exports just to save time.

**Second need: migrate a realm to a new cluster.** The team tests export/import on a controlled copy, defines user/credential scope, prepares providers, and plans issuer/URL handling. Results are verified via login flows and permissions, not just client counts.

**Third need: recover after database corruption.** The team uses the rehearsed database backup/PITR strategy alongside required images and secret/key providers. Before serving traffic, they re-apply security revocations that occurred after the backup point if absent from restored data.

Three needs use three workflows that may share some artifacts, yet must not all be lumped under "just run import."

## 16. Completion Criteria

An appropriate import/export or backup/restore decision must answer:

- Is the goal configuration migration/initialization or post-incident state recovery?
- Which data types does the tool cover and which does it omit?
- How is consistency achieved?
- Are existing realms skipped, partially updated, or overwritten by what intent?
- How are secrets, keys, providers, and out-of-database data handled?
- How were versions, issuers, permissions, and credentials tested?
- Is there recovery evidence and exit criteria matching the goal?

Import/export helps move or rebuild a chosen logical representation. Database backup restores stored state according to a backup strategy. Reliability comes from matching the right tool to the right scope and verifying actual behavior across the entire identity system.