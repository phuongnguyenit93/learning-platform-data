# Backup access control

## 1. Why are backups an access path that requires separate protection?

An account recovery service may store hashed passwords, MFA metadata, server-side passkey credentials, identity verification evidence, support requests, and decision histories. If that data appears in backups, someone authorized to read or restore backups can access far more information than a typical support agent.

**Backup access control** is the authorization and control system governing actions on backups: creating, listing, reading, copying, decrypting, exporting data, restoring, and managing lifecycles. It must protect both the backup storage location and the path bringing data back from a backup into a usable environment.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this control has two closely linked goals:

1. Backups must not become a bypass to read data or take over accounts outside verification workflows.
2. Restoration must not revive sessions, tokens, authentication factors, or privileges that lost validity after the backup was created.

Permission to "assist users with account recovery" does not inherently include permission to download a copy of the entire database. Permission to manage storage infrastructure should also not automatically imply permission to read decrypted data.

### Opening example

A user loses their MFA phone. A support agent requests downloading the latest backup to retrieve account info and restore the relevant rows. If the system only checks whether the employee has a support role, this workflow might allow them to read other accounts' data, restore used backup codes, or bring an old MFA configuration back into service.

The proper flow must specify the exact action, data scope, target environment, authority, and safety conditions. The existence of a backup copy is not evidence that the caller is permitted to use it.

## 2. Distinguish account recovery from backup restoration

Account recovery is the process of re-establishing a principal's access after losing an authentication method. Backup restoration is the operation of loading data from a copy into a target environment. The two processes can intersect but do not replace each other.

| Scenario | Basis to verify | What must not be inferred |
| --- | --- | --- |
| User forgot password | Conditions of the password reset flow | The user is allowed to read backups |
| User lost MFA or passkey | Appropriate identity verification and recovery authority | All old credentials may be restored |
| Data accidentally deleted | Request authority, data scope, and restore plan | The requester owns all data in the copy |
| System outage | Operational authority, backup source, and target environment | All privileges from the backup timestamp can be reopened |
| Account takeover investigation | Investigation authority and approved retrieval scope | The investigator needs full admin control of the backup store |

A password reset token is not a backup administration credential. Conversely, backup restore permission does not prove a principal requesting login is the legitimate account owner.

## 3. Separate permission groups instead of using one omnipotent role

Actions on backups carry different risks. They can be separated as follows:

| Permission group | Typical actions | Risks to control |
| --- | --- | --- |
| View metadata | View timestamp, status, and backup scope | Leaking system structure or tenant information |
| Create backup | Run backup jobs from defined sources | Over-reading sources or writing copies to unauthorized locations |
| Manage store | Manage objects and storage configuration | Copying, deleting, or altering access paths |
| Read encrypted content | Download backup objects | Creating uncontrolled copies; combining with other permissions to decrypt |
| Decrypt | Use keys or decryption services | Accessing sensitive data in plaintext |
| Restore to isolated zone | Stand up data for inspection or controlled extraction | Creating another environment holding real data |
| Restore to live environment | Write data into the serving system | Altering privileges, sessions, credentials, and user data |
| Lifecycle management | Delete, change retention, or alter copy protection | Losing recoverability or retaining data too long |

The separation above is a design model, not permission names from a specific product. Implementations must map it to actual APIs and permissions.

A backup creation service needs to read source data within its task scope. Restricting it from reading or decrypting old copies only reduces one access path and does not eliminate the risk of source read permissions. Both sides must be evaluated.

Similarly, separating backup read permission from decryption permission is only useful if one person cannot grant themselves both, modify key policies, or impersonate a service with sufficient privileges unchecked.

## 4. Define the resource and scope of an access grant

A restore grant should be bound to explicit attributes:

```text
operationId
requesterIdentity
approvedOperatorIdentity
backupId
backupObjectVersions
sourceEnvironment
sourceTenantScope
requestedDataset
destinationEnvironment
destinationTenantScope
allowedActions
approvedAt
expiresAt
approvalReferences
```

For example, an approval to "restore profile data for account A from backup X into isolated zone R" must not be used to restore the entire tenant to test environment T or download backup X to a personal laptop.

The destination environment is part of the authorization decision. A well-protected copy in production storage can still be leaked if restored into an environment with shared accounts, verbose logging, or improper internet access.

Backup identifiers must point to the exact approved object version or set of objects. If an alias like `latest` changes after approval, the operation must not silently switch to a different copy with a different scope or timestamp.

## 5. Identify indirect access paths

Controlling only the file download API is not enough. Data can be reached through many other paths:

- Creating clones, exports, or cross-region copies from a backup.
- Restoring a snapshot into a new database and reading from that database.
- Generating temporary download links or sharing a backup with another account.
- Attaching a restore volume to a machine administered by the caller.
- Using a service account that has both decryption and store read permissions.
- Modifying storage policies, key policies, or service-impersonation permissions.
- Accessing copies created by a support tool or operational job.

Each path requires controls matching the same data boundaries. Do not view `restore` permission as harmless just because someone lacks `download` permission; the restore outcome can expose the exact same data.

Even permission to list backups requires scrutiny. Object names containing emails, phone numbers, or tenant identifiers can leak information even when contents are encrypted. Appropriate identifiers should be used and only necessary metadata exposed.

## 6. Least privilege and separation of duties

A design can separate the following roles:

```text
Restore requester
    → states purpose and scope

Approver
    → confirms authority, data, and destination environment

Execution service
    → receives temporary permission for the approved operation

Result reviewer
    → confirms actual scope and conditions for opening access
```

Depending on risk level, some roles may be combined, but permission conflicts must be identified intentionally. Actions restoring into production or exporting sensitive data may require multiple independent approvals.

Operational accounts should have individual identities, rather than a shared account making every action appear as "backup-admin." Automated services also need distinct identities and task-scoped permissions.

Sensitive operations may require step-up authentication and just-in-time permissions valid for a short window. That expiration limits permission usage, not a guarantee that work is allowed to continue indefinitely just because it started before expiration.

Revoking permission at the source must be paired with mechanisms preventing subsequent commands or existing access per system design. If a dedicated restore URL or environment was created, those are also objects requiring lifecycle management.

## 7. Encryption and key management in the authorization model

Encryption at rest and in transit helps protect backups against corresponding risks. However, someone who can invoke decryption or access a decrypted environment can still read the contents. Thus, encryption does not replace authorization.

Consider separately:

1. Who is allowed to read backup objects?
2. Who is allowed to use keys to decrypt?
3. Who is allowed to modify key policies or grant key-usage permissions?
4. Does the decryption service verify the operation, scope, and destination environment?
5. Where is plaintext temporarily written and who can read it?

Do not place decryption keys where the same read permission can obtain both the backup and the key. Key references may reside in the manifest for proper restoration, while key secrets must be managed through appropriate mechanisms.

Recoverability also depends on being able to use valid keys during an incident. Procedures must protect keys while ensuring authorized personnel can execute planned recoveries. Never resolve permission errors by exporting keys to files or disabling controls to make a job run faster.

Key rotation or destruction must also consider backups still needing retention. Do not assume rotating the active key automatically addresses all old copies, or that deleting a key is always equivalent to deleting all associated data.

## 8. Controlled restore authorization workflow

### Step 1: Define the business request

Clearly state the reason, affected account or tenant, data type to restore, and desired outcome. Distinguish restoring user data from restoring an entire service.

If the request comes from someone who lost an authentication method, complete the corresponding verification steps before granting permission to act on their data. Do not use the disputed account itself as the sole basis for backup administrative privileges.

### Step 2: Plan from permitted metadata

Select the backup, version, dataset, and destination environment. Determine whether a narrow-scope restore is possible or an isolated environment holding broader data must be used for extraction.

A full-database backup typically contains many accounts. It cannot be turned into a single-user copy merely by tagging the request with that user. If broader data must be read for extraction, the environment and executor must have corresponding authority, and outputs must be restricted.

### Step 3: Approve the exact plan

Approvers verify source, scope, destination environment, risk, and completion criteria. Decisions bind to a plan version so they do not apply to a request modified after approval.

### Step 4: Grant temporary permissions to the execution service

Grant only the necessary actions on the exact backup set and target resources. Avoid placing long-lived administrative credentials into support tickets, logged command lines, or job payloads.

### Step 5: Enforce checks at execution time

The backend verifies that permission is still active, the plan has not changed, source and destination match, the operation is still authorized, and no revocation conditions exist. Checking only in the approval UI is insufficient because the job may run later or be re-dispatched.

### Step 6: Verify post-restore state before opening access

Verify actual data scope, apply current security constraints, and confirm the target environment has appropriate controls. Completing storage restoration does not mean it is ready to serve logins.

### Step 7: Close the operation and reclaim temporary resources

Record the outcome, revoke temporary permissions, and dispose of intermediate environments or files per policy. Never let a restored database become an unmanaged copy of real data outside inventory.

## 9. Isolated environments and post-decryption plaintext

An isolated restore environment can reduce production disruption risk and allow controlled extraction. However, it still holds sensitive data and must be treated as a protected data zone.

Controls to consider include:

- Specific human and service identities allowed access, along with access expiration.
- Network connection and data egress restrictions matching the operation's purpose.
- Disabling or blocking tasks that might automatically send emails, webhooks, notifications, or execute jobs from restored data.
- Logging configuration that does not expose authentication data or evidence documents.
- Protecting temporary disks, caches, export files, and credentials created during restoration.
- Tracking the environment's lifecycle until disposed of per plan.

If an old database is copied and the application is run as-is, workers may continue processing jobs that already completed in production. Isolation must prevent side effects before allowing applications or users access, not after discovering duplicate notifications were sent.

Outputs of an extraction operation also require authorization. Do not guard backups tightly only to upload the result file to a public link or attach it to a ticket visible to many people.

## 10. Do not mechanically restore old security privileges

Suppose a backup was created at 01:00. Afterward, a session was revoked at 02:00 and a recovery code was used at 03:00. Restoring data at 04:00 must not make that session and recovery code work again just because the backup recorded them as valid.

States to review include:

| State in backup | Risk if reused as-is |
| --- | --- |
| Unrevoked session or refresh token | Old access path can reopen |
| Unused recovery token | Can allow replaying an already consumed privilege |
| Unconsumed recovery code | Single-use code can be reused |
| Old MFA or passkey not yet disabled | Untrusted factor can be accepted |
| Admin role at backup time | Someone who lost privileges can regain them |
| Unexpired recovery approval in snapshot | Old decision can be misinterpreted as still valid |

The restore plan must reconcile against current authoritative security state or apply an appropriate invalidation and re-verification procedure. Never use administrative roles inside the backup as the basis to authorize the caller to run that very restore operation.

If using a security epoch to invalidate sessions, never downgrade the version to the old value from the backup. If newer revocation states cannot be reconstructed, do not assume all privileges in the snapshot are safe; maintain access restrictions and potentially require re-issuing sessions or factors through a new flow per the incident plan.

A backup containing server-side passkey credentials does not mean the system can restore private keys on user devices. Missing devices or passkeys must still be handled through an appropriate verification and registration flow.

## 11. Prevent tenant, source, and destination confusion

Mistakenly selecting the wrong backup or target environment can leak data even when the operator holds valid permissions in another scope. The backend must verify bindings among request, backup, dataset, and destination before reading or writing.

An illustrative policy expression:

```text
allowRestore(actor, operation, now) =
    actor is authenticated for the required assurance level
    AND actor may execute operation.allowedActions
    AND operation has the required independent approvals
    AND operation.planVersion matches the approved version
    AND operation.backupId identifies the approved source
    AND source scope is permitted for this operation
    AND destination scope and environment are approved
    AND operation is active and not revoked
    AND now < operation.expiresAt
```

This is a conceptual description, not syntax for an IAM tool. Values such as source and destination must be verified by the backend against authoritative metadata, not merely trusting client-declared labels.

If an authorized cross-tenant data transfer workflow exists, it must be an explicitly approved scope, not a side effect of an operator being able to read both tenants. In normal recovery flows, never invent cross-tenant exceptions just to resolve a request quickly.

## 12. Emergency access still requires constraints

During a major incident, the system may need an emergency access mechanism. This mechanism should be prepared in advance with clear purpose and scope, rather than creating an untracked shared administrative account.

Attributes to define include eligible users, appropriate independent authentication methods, activation conditions, permitted target resources, duration, and post-action review responsibility.

Service recovery should not depend entirely on an account residing inside the broken system itself. At the same time, emergency administrative paths must not become a way to bypass account verification for everyday support tickets.

Emergency privileges must be recorded per person and per operation. If some normal steps are replaced by an approved incident procedure, that basis must be explicitly documented; never erase audit trails to make the operation look like a normal restore.

After the incident, revoke temporary privileges, review created resources, and handle credentials per applicable procedures. Do not let emergency access linger indefinitely just because no operational errors were reported.

## 13. Auditing actions and detecting anomalous access paths

Logs must link requester, approver, execution service, backup, destination environment, and operation. A service account writing data must not obscure who requested or approved the operation.

Illustrative events:

```text
BACKUP_METADATA_ACCESSED
BACKUP_READ_AUTHORIZED
BACKUP_DECRYPT_REQUESTED
BACKUP_RESTORE_APPROVED
BACKUP_RESTORE_STARTED
BACKUP_RESTORE_COMPLETED
BACKUP_ACCESS_DENIED
BACKUP_TEMPORARY_ACCESS_REVOKED
BACKUP_RESTORE_ENVIRONMENT_CLOSED
```

There is no need to log access tokens, decryption keys, or backup contents in events. Logging stable identifiers, scope, outcome, and reason codes is enough for explanation.

Distinguish authorization decisions from completed actions. A `RESTORE_APPROVED` log does not prove data was restored; a decryption request does not prove plaintext output was used.

Signals to monitor may include downloading many backups, restoring to unusual targets, repeated decryption requests, using emergency access outside incident context, or temporary environments persisting past expiration. These are signals for contextual review, not automatic conclusions of operator abuse.

Logs and access control configurations also need protection. If someone can grant themselves permissions, read backups, and delete the trail, having many normal log lines does not guarantee accountability.

## 14. Backup lifecycle and permission revocation

Permission to delete backups or modify retention affects recoverability and the scope of retained data. It should be separated and appropriately controlled rather than always bundled with read permission.

A mechanism protecting backups from modification or deletion can support recoverability, but does not by itself stop someone with read permission from making additional copies. Conversely, restricting reads does not address the risk of losing backups due to lifecycle misconfiguration or overly broad deletion permissions.

When personnel change roles, tasks conclude, or operations are canceled, review:

- Direct permissions on storage repositories and key management systems.
- Impersonation or role-assumption permissions of execution services.
- Remaining valid administrative URLs or sessions.
- Created restore environments, volumes, snapshots, and export files.
- Copies transferred to other managed locations.

Revoking permission does not make an already-downloaded copy disappear. Therefore, export controls, resource inventories, and disposal timelines for temporary resources must be designed upfront, rather than relying solely on removing roles afterward.

## 15. Design scenarios requiring clarification

The following scenarios describe desired behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
| --- | --- |
| Support agent has ticket-handling permissions but no backup permissions | Must not read or restore backups solely from the support role |
| Operator can read encrypted objects but lacks decryption permission | Must not self-grant decryption permission or impersonate services to bypass controls |
| Restore permission is only for an isolated environment | Reject writing to production under the same operation |
| Full-database backup serves a single-account request | Process within authorized scope, export only permitted data |
| Backup alias changes after approval | Do not automatically switch to a new source outside the plan version |
| Job waits past temporary permission expiration | Re-verify; do not treat job creation time as execution authority |
| Restored snapshot contains old sessions and tokens | Apply current security state before opening access |
| Restore environment contains old email-sending jobs | Prevent side effects before running the application |
| Operator has role revoked | Address indirect permissions, URLs, and created resources via system mechanisms |
| Source or tenant of backup cannot be identified | Do not restore by guesswork |
| Backup store is intact but key usage capability is lost | Follow the key recovery plan; do not arbitrarily export or share secrets |

Common mistakes include using an omnipotent admin role, assuming encryption solves all access control, protecting only backup files while neglecting the restore environment, and restoring outdated security privileges as-is.

Backup access control must follow the entire data path: from backup source, encrypted store, and decryption mechanism to the restore target and intermediate files. An operation should only be allowed for the right person, right scope, right environment, and while still valid; after restoration, authentication state and access privileges must still be evaluated under current constraints.
