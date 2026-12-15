# Local Storage Control

## 1. Data on an administrative machine can outlast access privileges

Local storage control is the control of data written, retained, read, copied, and removed on an administrative workstation. Scope includes not only files a user intentionally saves, but also browser profiles, token caches, command history, temporary files, logs, crash dumps, and copies created by applications or the operating system.

In PAM, a grant may expire after 20 minutes while downloaded configuration files, exported logs, or credentials written to disk persist. Therefore, time-limiting privileges does not automatically time-limit data lifecycle on the endpoint.

For example, an engineer only needs to read service status through a broker for diagnostics. If the tool automatically saves a full transcript containing secrets into a personally synced profile, a controlled access path has created an additional data store outside the original decision.

Three objectives must be distinguished:

| Objective | Question |
|---|---|
| Minimize local storage | Does this copy need to be created at all? |
| Protect permitted copies | Who or which process can read, modify, and move it? |
| Manage lifecycle | When does the copy's purpose end and how is disposal confirmed? |

This lesson belongs to the Admin workstation chapter, combining storage control with least privilege, JIT/JEA, vaults, rotation, session monitoring, and evidence. Here, “local storage” means endpoint storage broadly; the browser `localStorage` API is just one specific subset.

The policies and flows below are reference models. There is no single universal “no local storage” flag guaranteeing all applications and OS layers leave zero data behind.

## 2. Inventorying data by where it can appear

### 2.1. Credentials and evidence usable for access

| Data type | Examples | Risk |
|---|---|---|
| Target secrets | Admin passwords, API keys, password-bearing connection strings | Can be used outside the PAM path |
| Session evidence | Cookies, access tokens, tickets, refresh tokens | Can continue or create access per protocol |
| Private keys | SSH keys, app keys, device keys when stored that way | Can participate in proving identity |
| Recovery data | Recovery codes, authenticator exports, data-unlock keys | Can open recovery or decryption paths |
| Client configurations | Cloud profiles, SDK config files, terminal configs | Can contain or point to credentials |

Not every configuration file contains secrets. A file containing only resource references still must be classified by actual contents, not by file extension.

Similarly, one should not run a mass deletion across all user profiles or keys when only one artifact is affected. Good inventory enables targeting the exact object while preserving operability.

### 2.2. Business data and evidence

Workstations may hold application logs, database dumps, configuration files, screenshots, recordings, or audit reports. Such data might not grant sign-in yet still contain sensitive information.

An operational log can contain parameters, internal hostnames, or customer data. A recording can contain information displayed during the session. Do not treat them as “just metadata” without checking content and purpose.

### 2.3. Copies outside the working directory

Inventory places where extra copies can be generated:

- Downloads, Desktop, and tool temporary directories.
- Terminal/CLI history, transcripts, outputs, or debug logs.
- Browser caches, application data stores, and profiles.
- Editor autosave files, recovery files, and preview files.
- Crash dumps, page/swap, or hibernation per platform.
- Recycle bin, snapshots, backups, and profile containers.
- Sync folders, attachments, and support-tool exports.

There is no need to assert every application always creates all of the above. The goal is determining actual behavior of the toolset used for privileged duties.

## 3. Classify before setting storage rules

A classification model for PAWs could be:

| Category | Illustrative policy | Examples |
|---|---|---|
| Do not allow saving as arbitrary files | Use via managed mechanism or broker | Target passwords, usable tokens |
| Store only in approved credential mechanisms | Has dedicated access and lifecycle controls | Platform-managed credential cache or private keys |
| Allow conditional temporary storage | Has purpose, owner, location, and expiration | Scoped diagnostic log bundle |
| Allow longer retention in managed repository | Follows retention and access permissions | Evidence required for audit |
| Non-sensitive per assessment | Still subject to appropriate integrity management | Public guides, sample configs without secrets |

This is a design example, not a mandatory taxonomy for every organization. One data type may need different handling depending on content and impact.

### 3.1. Do not equate secrets with all private keys on the device

A private key held inside a platform-protection mechanism differs from a key file that can be exported and copied arbitrarily. Evaluate how the key is used, calling permissions, exportability, and management origin.

However, “non-exportable” does not automatically mean code running in a permitted context cannot request key usage. Endpoint protection and process permissions remain necessary.

### 3.2. Access rights differ from copy creation rights

A grant to read data on a target does not automatically grant permission to download all data to the PAW. Permission to open a session also does not automatically permit exporting recordings or reading credentials from the vault.

When a copy is needed, treat it as an action with its own purpose, scope, and conditions. Conditions may include minimal data, managed destination, viewing permissions, duration, and reconciliation method.

## 4. Minimize data generated at the source

### 4.1. Do not create local secrets if the task does not need them

If a task only requires opening a session through a broker, the vault can supply credentials to the broker per integration without disclosing them to the user. This eliminates one path creating secret copies on the endpoint.

It does not guarantee the endpoint cannot see session data. Screens, clipboards, file transfers, or client tools still have behaviors requiring management.

If a credential must be disclosed, the decision must account for copying and out-of-path usage. Checkout duration does not automatically make a received password vanish or become invalid on the target.

### 4.2. Limit output and collection scope

Instead of downloading an entire database or many days of logs, select data sufficient for the operational question: time window, resource, event types, and required fields.

Redaction should have provenance and verifiability. Simply renaming a file or hiding a UI column does not prove an export removed sensitive data.

Do not dump entire outputs into tickets to avoid local storage and call it solved. A ticketing system is another repository with its own viewers, exports, and retention.

### 4.3. Prefer references when content is unnecessary

Requests, grants, and work reports often need only an access-controlled evidence reference or log reference rather than a full copy.

For instance, recording “reconciled evidence E-518 for machine A in session S-884” may suffice for coordination. Authorized reviewers later use separate permissions to read content inside the evidence store.

## 5. Protecting permitted local data

### 5.1. Disk encryption with a concrete purpose

BitLocker is an example of volume encryption reducing exposure risk if a device is lost, stolen, or improperly disposed of. [Microsoft — BitLocker](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/)

In PAW design, verify exact protected volumes, effective status, and recovery-key management. Pushing a policy down is insufficient to conclude encryption is active.

Encrypting data on disk does not replace access control in an open session. A process permitted to read files while the volume is unlocked can still retrieve contents under its permissions.

If file- or workspace-level encryption is added, manage keys separately and examine unlock flows. A key or password sitting next to ciphertext in an easily retrievable way does not create a meaningful protection boundary.

### 5.2. File and process permissions

Sensitive working directories should grant least privilege to necessary users and services. Consider inherited ACLs, group permissions, support rights, and read capability from other processes.

Do not rely solely on a folder named “secure”. A folder inside a user profile can still be accessed by applications running under the same context per the OS security model.

Local admin privileges or OS-level control capabilities can bypass many standard file boundaries. Thus, controlling local privileges and runnable software directly relates to local storage control.

### 5.3. Managed workspaces beat arbitrary folders

A managed temporary workspace can define:

- Which data types are accepted.
- Which actors and devices may open it.
- Specific storage folders or containers.
- Encryption mechanisms and status checks.
- Applications permitted to process contents.
- Retention limits, size caps, and evidence-transfer paths.
- Permitted sync, backup, or export paths.
- Remediation rules and cleanup verification.

Size caps curb accumulation and preserve availability, yet do not replace content restrictions. A tiny secret file can still carry huge impact.

### 5.4. Removable storage and remote shares

USBs, external drives, drive redirection, and shared folders are additional copy paths. Restrictions may be needed by device, data type, direction, and purpose.

Encrypting a USB drive does not automatically permit copying any data onto it. Export authorization still must be evaluated separately, along with recipient and retention.

There is no need to ban all peripherals mechanically if tasks or authentication methods require support. What matters is ensuring a loose storage policy does not inadvertently open every outbound path.

## 6. Browser storage and PAM sessions

### 6.1. Do not treat `localStorage` as a secret store

OWASP recommends avoiding storing sensitive data and session identifiers in browser local storage, because JavaScript within the origin can access it and XSS can read or modify that data. Client-side storage also does not replace authorization checks. [OWASP — HTML5 Local Storage](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#local-storage)

For PAM portals, check whether tokens, displayed secrets, sensitive responses, and frontend configs are retained. Moving from `localStorage` to another client store does not automatically provide adequate protection.

Closing a tab, logging out, clearing cache, and invalidating a session are distinct actions. For instance, a token may have been copied earlier; clearing the local copy does not invalidate the other copy.

### 6.2. HTTP caches and app caching require separate inspection

A response marked uncacheable by policy could still be explicitly written by app code to a client store or file. Check frontend behavior, service workers, and integrated tools if present.

The goal is preventing unintended retention of sensitive responses. Do not inspect one header and declare all caches controlled.

A stale cached item also must not decide current permissions. Even if the frontend once saved “user is admin”, the API still must verify real privileges upon receiving actions.

### 6.3. Profiles, sync, and remember-sign-in features

Browser profiles can store cookies, site data, history, autofill info, and extension configs. Define which profiles are used for administration and whether they sync.

In this lesson's model, administrative profiles do not sync to personal accounts or devices. Password saving, downloads, and extensions are managed per duty.

Private browsing modes do not replace data policy: downloaded files, content moved to other apps, or OS-level artifacts may have separate lifecycles.

## 7. CLI, editors, logs, and temporary files

### 7.1. Do not put secrets onto arbitrary command lines

A command carrying a password or token in arguments can appear in history, transcripts, diagnostics, or platform observation points. Use tool-appropriate credential-supply mechanisms instead of embedding directly.

Do not treat disabling one type of history as sufficient across all channels. Tools can write separate logs, editors can autosave, and the OS can collect error data.

CLI/cloud configuration files must be inventoried. A config pointing to a provider for short-lived credentials differs from a file holding long-lived access keys, yet both require integrity management and control over who can modify them.

### 7.2. Diagnostic output can also be sensitive

OWASP notes that access tokens, passwords, encryption keys, and other sensitive data generally should not be written directly to logs. [OWASP — Logging: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

On PAWs, inspect debug levels, request/response logs, and support-tool outputs. A temporary debug mode must not become a long-term default configuration.

Masking secrets only at log display time may leave raw copies written to disk or forwarded elsewhere unhandled. Minimize data before writing where safely feasible, then manage any copies that may have been generated.

### 7.3. Temp files must have owners and handling paths

Applications can create intermediate files during extraction, preview, editing, or export. Know where files land, their permissions, and when they are cleaned.

Do not run indiscriminate profile-wide cleanup that fails to distinguish work data, evidence, and operational configs. Cleanup must identify exact scope managed by the tool or workflow.

If temp files remain locked by an open process or lost connectivity, status must reflect incomplete cleanup. Do not report “clean” merely because a cleanup job was scheduled.

### 7.4. Crash dumps, swap, and hibernation

In-memory data can interact with OS state-saving or diagnostic mechanisms. The baseline must assess creation capability, read permissions, encryption, destinations, and appropriate retention.

Do not disable all diagnostics arbitrarily and lose error-investigation capability. Collection scope, protection, and dedicated intake channels may need configuration.

Nor should one promise “kept only in RAM so no copy can exist on disk” without checking all applications and platform settings.

## 8. Sync, backups, snapshots, and virtual machines

### 8.1. One local save can create multiple copies

Data flow may look like:

```mermaid
flowchart LR
    A[Data from session or tool] --> B[Local workspace]
    B --> C[Autosave / temp files]
    B --> D[Configured sync or backup]
    C --> E[Snapshot / profile container]
    D --> F[Copy in another system]
    B --> G[Clean local copy]
    F --> H[Separate lifecycle of copy]
    E --> H
```

Cleaning B does not automatically clean C, D, E, or F. Therefore, retention must be applied across data flows and storage locations, not merely one initial path.

### 8.2. Permitted sync must have clear scope

Not all sync is forbidden. An organization may allow certain data classes in a managed sync store with proper permissions, retention, and audit.

However, secrets or sensitive evidence should not automatically sync to personal accounts. Encrypted filenames or different file extensions do not automatically make content eligible for sync.

When configuring exclusion of a workspace from sync, verify in practice. Copies may already exist from earlier, or the app may save a copy in another directory.

### 8.3. Backups and recovery capability are also data-reading capabilities

Whoever has permission to restore backups or open snapshots can access data no longer present in the live directory. Those permissions fall within sensitive storage administration.

Define what data is backed up, how it is encrypted, who may restore, and when copies lose purpose. If evidence preservation is required, do not delete backups merely to make cleanup metrics look better.

### 8.4. Non-persistent desktops do not mean zero persistent data

VMs destroyed after a session may still use profile containers, external storage, snapshots, or centralized logs. The hypervisor and management systems also have separate privileges.

Evaluate the host layer, storage, profiles, and recovery copies. Renaming a model “ephemeral” does not prove zero artifacts remain.

## 9. Retention, cleanup, and sanitization are distinct tasks

### 9.1. Retention by purpose

Each permitted stored artifact should have a purpose and endpoint: incident closure, transfer to an evidence store, or expiration of granted temporary period.

A timeframe such as “delete after confirmed evidence transfer” requires an actual confirmation event. Do not start cleanup merely because an upload was sent without verifying the central copy is intact and accessible.

If investigative preservation is needed, move to a controlled hold flow. Retention exceptions need an owner, scope, and reason; they should not become indefinite retention on laptops.

### 9.2. File deletion is not sanitization on its own

NIST describes media sanitization as a process rendering access to target data on media infeasible for a given level of effort. Execution must match media type and sensitivity. [NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final)

In daily operations, cleanup removes working copies and reduces casual access. Upon handover, repair, or device retirement, media-level sanitization procedures with separate verification and evidence may be needed.

Do not record “permanently deleted everywhere” solely from a file-deletion API result.

### 9.3. SSDs and cryptographic erase require understanding conditions

NIST notes limitations of standard-interface overwriting on wear-leveled flash; cryptographic erase also depends on encryption and key-management conditions. [NIST SP 800-88 Rev. 2 — Sanitization methods](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r2.pdf)

Do not apply a file-overwrite habit and assume it suffices for every SSD, snapshot, or virtual storage. Choose methods per device and evidence from supported mechanisms.

Deleting a key file does not prove all key copies were removed or data that once existed in plaintext was handled. Recovery keys, escrow copies, and backups can create relationships requiring separate handling.

This lesson does not ask operators to wipe drives or destroy data themselves. High-impact operations must belong to specific procedures and authority after accurately identifying targets and evidence that must be retained.

## 10. Example: retrieving a time-bound diagnostic log bundle

### 10.1. Need

An engineer needs to analyze a bounded log bundle from a payment application machine. The task does not need a database dump, passwords, or tokens. Part of analysis requires local tools, so the organization permits temporary storage on the PAW.

The export request is evaluated separately from session-opening permission. The log bundle has a reference, time range, and rules excluding unnecessary fields. The destination is a managed workspace, not default Downloads or personal sync folders.

### 10.2. Illustrative intent policy

```yaml
local_artifact_policy_ref: diagnostic-workspace-v3
purpose_ref: incident-731
subject_ref: principal-oncall-17
device_ref: privileged-workstation-17
artifact:
  source_ref: approved-log-export-731
  classification: restricted-diagnostic-data
  credential_material: excluded
  full_database_export: denied
storage:
  workspace_ref: managed-diagnostic-workspace-731
  encryption_state: verified_by_managed_source
  access_profile_ref: assigned-operator-only
  personal_sync: denied
  removable_media_export: denied
lifecycle:
  local_use_until: "2026-11-26T16:00:00+07:00"
  central_evidence_ref: incident-evidence-731
  cleanup_requires_upload_confirmation: true
  preservation_exception_requires_authorization: true
audit:
  link_actor_device_export_upload_cleanup: true
```

This is mock data describing requirements. The `credential_material: excluded` field does not automatically prove contents are clean; appropriate export generation/inspection mechanisms are needed. Similarly, `personal_sync: denied` must be enforced and checked at the endpoint.

### 10.3. Valid flow

1. Verify actor, grant, and export rights for the exact log bundle.
2. Generate or select the minimal dataset per permitted procedure.
3. Confirm PAW and workspace meet conditions.
4. Transfer the artifact via the chosen channel, storing reference and needed integrity details.
5. Allow only permitted tools to process the content.
6. Place results needing retention into the access-controlled evidence store.
7. Confirm the central copy was properly received before cleaning the working copy per policy.
8. Reconcile intermediate files, related sync/backup state, and pending items.
9. Record completion outcomes or reasons requiring extended retention.

A hash can aid content verification, yet does not encrypt files or prove who was permitted to view them. The evidence store still needs its own access permissions and integrity management.

### 10.4. Error branches

| Scenario | Required behavior |
|---|---|
| Log bundle contains unexpected tokens | Halt normal flow, restrict access, and handle per scope |
| Workspace encryption unconfirmed | Do not accept data under this policy |
| Central upload fails | Keep incomplete status, do not claim evidence saved |
| Expired yet authorized preservation hold exists | Move to hold mechanism with suitable owner, scope, and duration |
| Cleanup cannot delete open file | Record pending items and remediate |
| Copy found synced outside scope | Handle external copy and exposure risk, not just local deletion |
| Device lost while holding data | Assess device state, protection layers, and affected data |

## 11. Stored or exposed credentials require privilege-lifecycle handling

If a password or token is discovered in an unpermitted local file, deleting the file addresses only one data copy. The secret may have already been copied, synced, or read earlier.

A response flow may include:

1. Identify credential type, subject/target, and privilege scope.
2. Restrict the file or distribution path under proper authority.
3. Identify potentially related copies, sessions, and consumers.
4. Revoke tokens or handle target credentials per supported mechanisms.
5. Perform rotation if needed, weighing dependencies and impact.
6. Handle active sessions per policy.
7. Clean up in-scope copies after meeting preservation requirements.
8. Confirm each outcome, retaining unknowns for reconciliation.

Do not assume every secret shares the same revocation mechanism. An access token, database password, and private key have different lifecycles.

Nor should every credential across the environment be rotated because one local file was misclassified. Response scope must rest on evidence and actual impact.

If the user can still retrieve the same secret through an overly broad role, deleting the discovered copy does not fix the re-creation path. Review vault read permissions, profiles, and the tool that generated that copy.

## 12. Policy enforcement and monitoring

### 12.1. Do not rely solely on user guidance

Policy must translate into suitable controls: file permissions, application settings, browser policies, export restrictions, DLP where deployed, managed workspaces, and posture checks.

No single control covers every path on its own. DLP may have limits with encrypted content, specific tools, or protocols; disk encryption does not block copying when the user is authorized to read.

Document tested scope explicitly rather than claiming “local leakage is impossible”.

### 12.2. Measurement data must bind to exact device and time

A compliant state needs origin, device reference, and freshness. Do not trust client-sent `disk_encrypted=true` or `cleanup_complete=true` arbitrarily as sufficient evidence.

If policy requires a managed workspace before exporting, PAM or the data-transfer point must receive a suitable result from an authoritative source.

Not every operation must be blocked just because one signal is temporarily absent. Yet actions requiring that condition must not automatically skip checks on the normal path.

### 12.3. Evidence does not need to contain secret values

Audit should be able to link:

```text
Actor and device
    -> Purpose and export/checkout privilege
    -> Artifact or credential reference
    -> Workspace and applied policy
    -> Transfer, processing, or usage
    -> Central copy and required confirmation
    -> Cleanup, hold exceptions, and pending items
    -> Revocation/rotation if credential exposure occurred
```

Store necessary metadata without logging actual passwords or tokens to prove the system saw them. Filenames, paths, and resource references can also be sensitive, so log-viewing permissions must match.

Someone authorized to read artifacts does not inherently have permission to alter retention, remove sync restrictions, or delete evidence. Those administrative rights must also be inventoried.

## 13. Testing and maintaining across the lifecycle

### 13.1. Verify actual tool behavior

A new version can change cache directories, add sync features, enable transcripts, or generate crash dumps differently than before. Test core flows when changing tools, browsers, or baselines.

Do not search solely for filenames containing “password”. Credentials can sit in other structures; conversely, a suspiciously named file might be sample data. Detection must weigh context and avoid collecting sensitive content beyond necessary scope.

### 13.2. Device handover and retirement

When transferring a PAW to someone else, replacing drives, sending for repair, or decommissioning, identify held data, copies, keys, and related device identities.

Session cleanup, identity revocation, and media sanitization are distinct steps. Procedures must choose the right method for the situation, with an accountable owner and confirmed results.

Do not let a new recipient inherit tokens, profiles, artifacts, or keys of the prior user merely because the login username changed.

### 13.3. Measure meaningful outcomes

Metrics may include overdue temporary artifacts, unclosed retention exceptions, exports to wrong workspaces, cleanup failures, secret detections in logs, and time to confirm copy remediation.

Gigabytes cleaned does not prove local storage control is effective. One unhandled small token can matter far more than many deleted non-sensitive files.

## 14. Practice on mock data

Use a lab machine or environment and synthetic content with no real secrets. Simulate a diagnostic log bundle, a retainable artifact, and a mock marker string representing data that must not be saved.

Determine where the application saves files, where autosave/caches are created, which sync or backup paths exist, and who has read access. Do not run broad cleanup on real profiles for an exercise.

Test the scenarios:

| Scenario | Outcome to observe |
|---|---|
| Authorized export into suitable workspace | Accepted and assigned a reference |
| Export into out-of-policy directory | Blocked or handled per designed mechanism |
| Tool creates temporary files | Intermediate files fall within management scope |
| Browser/frontend attempts to retain sensitive data | Gaps identified and design adjusted |
| Local copy deleted yet snapshot remains | Does not report all copies vanished |
| Unconfirmed upload | Central evidence not treated as complete |
| Cleanup fails | Status recorded and next owner assigned |
| Valid preservation hold exists | Retained with scope and owner, not auto-deleted |
| Mock secret string appears in logs | Detection and handling flow tested without real credentials |

The output should be a reconcilable data and lifecycle map: what data is created, where it is stored, who may read it, which copies exist, and what condition confirms storage purpose has ended. When credentials are involved, demonstrate privilege-revocation outcomes separately rather than treating file deletion as ending access.
