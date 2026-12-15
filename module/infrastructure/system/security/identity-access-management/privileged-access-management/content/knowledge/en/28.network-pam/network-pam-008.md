# Configuration backup access

Configuration backup access is the privilege to create, read, download, decrypt, share, or restore copies of network device configurations. In Network PAM, this is more than permission to view a file: a backup can contain information enabling network access, credentials, or the entire administrative setup.

Someone who cannot log into a firewall may still learn topology, policies, and authentication data if backup read access is too broad. Someone permitted to restore a backup can also change many settings at once, including accounts, management paths, policies, and audit.

This lesson focuses on backup inventory, task-based separation of privileges, protecting secrets and keys, time-bound access, monitoring, and recovery testing. Manifest, policy, and event examples are proposed models, not native formats for direct use with any vendor.

## 1. Learning objectives

After this lesson, you will be able to:

- Identify sensitive data that can appear in configuration backups.
- Distinguish recovery backups, secret-masked copies, snapshots, and partial exports.
- Separate export, download, decryption, restore, and deletion privileges.
- Design access privileges by device, backup version, and purpose.
- Manage credentials and keys so backups stay both protected and recoverable.
- Verify provenance, integrity, and recoverability.
- Handle backup exposure without confusing privilege revocation with revoking downloaded copies.
- Prevent restores from reintroducing old credentials, privileges, and policies.

## 2. Why are configuration backups privileged assets?

### 2.1. Backups can hold more than a rule list

Depending on the product, export scope, and deployment, a backup may contain:

- Addresses and network topology.
- Policies, NAT, routes, and objects.
- VPN settings.
- Local accounts and corresponding authentication data.
- Shared secrets used with other systems.
- SNMP or monitoring configuration.
- Certificate references or materials.
- AAA settings.
- Audit destinations.
- HA and management system information.
- Scripts or automation.
- Device metadata and software versions.

Do not claim every backup holds all private keys or all secrets. Conversely, do not assume they were stripped without inspecting the exact export method.

### 2.2. Read privilege can create new access capabilities

A single file can help a reader:

- Learn management endpoints.
- Understand which zones trust which zones.
- Identify reachable services.
- Discover account names and authentication mechanisms.
- Find improperly stored credentials.
- Prepare a recovery environment with identical identities.

Therefore, read-only access to a backup store does not mean low risk. Reading backups across many devices can expose a large portion of the infrastructure.

### 2.3. Restore privilege is bulk modification privilege

A restore can alter:

- Admins and roles.
- Passwords or authentication mechanisms.
- Management addresses.
- Policies and routes.
- VPNs.
- Certificates.
- Log destinations.
- HA settings.
- Other protection conditions.

Someone permitted only to view one policy should not automatically hold permission to push a full configuration onto a device.

### 2.4. Backups have a different lifetime than current credentials

A credential already rotated on a device may still appear in some form inside an older copy. Removing repository read access does not make already-downloaded copies disappear.

Manage both historical data and current privilege lifecycles rather than checking only active account status.

## 3. Classifying copy types accurately

### 3.1. Not every configuration file is recoverable

| Type | Purpose | What to know |
|---|---|---|
| Recovery backup | Re-establish configuration within confirmed scope | May need secrets, keys, and extra components |
| Secret-masked copy | Support, review, or restricted sharing | May lack data required for recovery |
| Partial export | View a single table or config group | Does not represent the whole device |
| Running copy | Captures active configuration per product model | Must record timestamp and scope |
| Candidate copy | Stores work in progress | May contain unapplied changes |
| Startup or persistent copy | Used at boot per platform | May differ from running state |
| Rescue or baseline | Return to a known state | Not necessarily the latest version |
| Platform snapshot | Captures resources by underlying technology | Does not default to replacing dedicated config backups |

Filenames like `backup-final` or `latest` prove neither provenance nor completeness.

### 3.2. Running and candidate example

PAN-OS distinguishes the committed and active running configuration from the candidate configuration holding unactivated changes. Backups of each type can be saved for later use. [Managing Configuration Backups in PAN-OS](https://docs.paloaltonetworks.com/ngfw/administration/firewall-administration/manage-configuration-backups).

In inventory, state clearly which copy was captured. A candidate file must not be reported as reliable evidence of the policy actively processing traffic at that time.

### 3.3. A secret-masked copy is not an equivalent recovery backup

FortiOS 7.6.4 supports password masking for backups, replacing secrets with masked values. Documentation warns that restoring a masked copy can load the literal mask strings into configuration, so it must not be treated as a full recovery backup. [FortiOS Configuration Backups and Reset](https://docs.fortinet.com/document/fortigate/7.6.4/administration-guide/702257/configuration-backups-and-reset).

This yields two separate data artifacts:

~~~text
Source configuration
     |
     +--> Tightly protected recovery backup
     |
     +--> Sanitized copy for sharing
~~~

Each artifact needs its own label, permissions, and verification criteria.

### 3.4. Rescue configurations require lifecycle management

Junos provides a rescue configuration to hold a known-good state for recovery. Reloading and activating it remains an administrative action, not merely opening a file. [Junos Rescue Configuration](https://www.juniper.net/documentation/us/en/software/junos/cli/topics/topic-map/junos-rescue-configuration.html).

A baseline that worked previously may still lack policy patches, new accounts, or current trust updates. Review it before using it in a new incident.

## 4. Encryption, hashing, and secret masking are different things

### 4.1. Encrypting the entire artifact

Backup encryption aims to protect contents from anyone lacking decryption capability under the chosen mechanism.

Distinguish:

- Transport encryption.
- Encryption at the storage layer.
- Export file encryption.
- Per-field encryption inside configuration.
- Permission to use keys.

Disk encryption on a storage server does not prevent someone authorized to read objects through the application from receiving plaintext. Transport encryption also does not protect a file once downloaded.

### 4.2. Credential hashes do not make a file public data

Files may contain password hashes or secrets formatted specifically for the engine. They remain sensitive data.

Some credential storage formats can be weak or reversible. Cisco explicitly notes that Type 7 is not a strong protection mechanism for secrets in configuration. Do not infer "no plaintext visible" means "safe to share." [Cisco Protecting Secrets](https://www.cisco.com/c/en/us/about/trust-center/resilient-infrastructure/protecting-secrets.html).

You do not need to crack or test passwords to classify a backup as sensitive.

### 4.3. Field encryption does not mean whole-file encryption

Even when some secrets are protected, the file can still expose topology, addresses, policies, accounts, and internal endpoints.

Conversely, a fully encrypted file still requires appropriate metadata and read controls: device names, change timestamps, or repository structure can also carry internal information.

### 4.4. Redaction must be tested

Password masking must examine multiple locations:

- Primary credential fields.
- Shared secrets.
- URLs with embedded credentials.
- Scripts.
- Comments.
- Certificate materials.
- Custom fields.
- Logs or error messages bundled with exports.

Do not search only for the word `password` in field names. Products and plugins store data differently.

If a copy may be shared only after sanitization passes, have a method to verify it and handle unrecognized fields.

## 5. Separating privileges across the backup lifecycle

### 5.1. Capability matrix

| Capability | Meaning | Primary risk |
|---|---|---|
| Create backup | Request device to export config | Can extract out-of-scope data |
| Write artifact | Place copy into repository | Can overwrite or inject forged copy |
| List metadata | View catalog and status | Exposes inventory and history |
| Download ciphertext | Retrieve encrypted artifact | Can be copied and distributed |
| Decrypt or view content | Access recovery config | Exposes secrets and topology |
| Generate masked copy | Sanitize content for sharing | Can leak inside intermediate pipeline |
| Share | Grant others access or download links | Increases uncontrolled copies |
| Restore | Apply config to target | Bulk changes to privileges and policies |
| Manage retention | Set keeping duration | Loses recoverability or over-retains |
| Delete | Remove artifacts | Destroys evidence or recovery |
| Key administration | Allow or block decryption | Affects all dependent copies |
| Connector administration | Alter backup collection and use paths | Can bypass many other boundaries |

These privileges are not necessarily separated by a single toggle in a product. Design appropriate compensating layers when separation is required.

### 5.2. Backup operators do not by default need plaintext read access

A job can collect configuration through a controlled path, encrypt it, and deliver it to storage while the job operator has no permission to download or decrypt arbitrarily.

Feasibility depends on technology and integration. If a connector must handle plaintext in practice, protect the connector environment itself and document it as holding sensitive data.

Do not claim "nobody sees secrets" when secrets remain in worker logs or temporary files.

### 5.3. Download privilege does not imply restore privilege

Restoring requires a separate decision covering:

- Which artifact.
- Target device.
- Purpose.
- Compatibility.
- Impact.
- Executor.
- Maintenance window.
- Post-recovery tests.

Read access to a backup store should not automatically grant write access to every network device.

### 5.4. Deletion and key admin privileges must be controlled

Someone who cannot edit an artifact yet can delete the decryption key can still destroy recovery capability.

Similarly, someone able to alter retention, lifecycle, or access policies can eliminate data without invoking a `delete` operation.

Evaluate both direct permissions and administrative permissions over surrounding mechanisms.

## 6. Backup inventory and governance scope

### 6.1. Locations to inventory

Backups may reside on:

- Devices.
- Centralized management systems.
- File servers.
- Object storage.
- Vaults or artifact stores.
- Repositories.
- Administrator workstations.
- Pipeline runners.
- Ticket attachments.
- Support tools.
- Removable media.
- Recovery copies or standby stores.

A well-protected primary backup folder does not address copies users previously downloaded to laptops.

### 6.2. Minimum metadata

An artifact should record:

- Device ID and owner.
- Appropriate vendor, model, or family.
- Software version.
- Domain or tenant.
- Environment.
- Origin: running, candidate, or other type.
- Full or partial scope.
- Capture timestamp and timezone.
- Source revision or state if available.
- Principal or job that exported it.
- Protection method.
- Key reference per design.
- Integrity status.
- Recovery test status.
- Retention and exceptions.
- Relationship to change or incident.

Do not put passwords or decryption keys into metadata readable by broad groups.

### 6.3. Illustrative manifest

~~~yaml
backupId: NET-BACKUP-20261126-019
source:
  deviceId: fw-billing-01
  administrativeDomain: billing-production
  configurationOrigin: running
  sourceRevision: revision-042
  softwareFamily: example-network-os
  softwareVersion: lab-version
capture:
  jobId: backup-job-044
  capturedAt: "2026-11-26T07:00:00Z"
  scope: device-configuration
artifact:
  classification: restricted
  protection: encrypted
  locationReference: backup-store/artifact-019
  digestReference: integrity-record-019
key:
  keyReference: recovery-key-version-003
recovery:
  status: not-yet-tested
retention:
  policyReference: network-backup-policy-01
~~~

This is a custom design schema. A `status` or `protection` field in a manifest does not prove the underlying mechanism ran; verification results and trusted sources are required.

### 6.4. Do not keep only one `latest` name

Separate versions and protect history as required. If every run overwrites the same file without versioning, a broken configuration or faulty export can replace the only good copy.

History also must not grow indefinitely without an owner. Retention must balance recoverability, data sensitivity, and verified requirements.

## 7. Backup architecture with privilege separation

### 7.1. Reference flow

~~~text
Device / manager
        |
        v
Scoped export connector
        |
        v
Protect artifact and verify outcome
        |
        v
Controlled recovery backup store
        |
        +------------------------------+
        |                              |
        v                              v
Decryption / restore flow       Masked-copy flow
with separate grant             for review or support
        |                              |
        v                              v
Approved target environment     Scoped sharing
~~~

Track intermediate steps as well. An encrypted copy in the final store does not protect plaintext leftovers on a runner.

### 7.2. Connector privileges on the device

Determine the true minimum privilege for the backup method. Some products do not allow full export under the same privilege as viewing a few settings.

If the connector needs higher privileges:

- Restrict target devices.
- Restrict calling paths.
- Protect credentials.
- Restrict who can edit the connector.
- Track each export.
- Do not share credentials with other jobs.
- Document privilege-separation limits explicitly.

Do not fix a permission error by granting full rights across all devices without assessment.

### 7.3. Repository write permissions

Collectors typically need to write new backups within an exact scope. Do not automatically grant read and delete rights over all backups simply because it creates copies.

If technology cannot separate them completely, document the risk and safeguards. What matters is that the permission model reflects the real system, not just the desired diagram.

### 7.4. Masked-copy generation flow

A sanitization service may need read access to sensitive content. Treat it as a privileged component:

- Process only assigned artifacts.
- Do not write contents to logs.
- Control temporary files.
- Validate outputs.
- Do not auto-share.
- Track rule versions.
- Protect execution environment.
- Assign an owner for unrecognized fields.

A secret-masked copy can still expose topology. Sharing scope must consider all remaining data.

## 8. Encryption keys and recoverability

### 8.1. An existing file is not enough

Recovery may require:

- Artifact.
- Corresponding password or key.
- Compatible tool version.
- Compatible device or environment.
- Certificates or secrets stored outside the artifact.
- Repository access privileges.
- Recovery management path.
- Runbook.

Missing any one component can render backups unusable right when needed.

### 8.2. Separate keys and artifacts across appropriate boundaries

Do not store the decryption password in the same folder with identical permissions for everyone who reads backups.

A design can store artifacts in the repository while a vault or KMS holds decryption capability. Control permission to use the key, not just permission to see the key name.

Separation is meaningful only if the same principal cannot easily grant themselves both privileges via another admin path.

### 8.3. Device key dependencies and portability to new hardware

Encrypting secrets inside a configuration may depend on a master key or device context. Cisco describes that migrating configurations with Type 6 credentials requires appropriate key handling or re-provisioning secrets through managed mechanisms. [Cisco Secrets Management and Config Portability](https://www.cisco.com/c/en/us/about/trust-center/resilient-infrastructure/protecting-secrets.html).

Do not infer "restores on the old device" means "recovers onto replacement hardware."

Runbooks must confirm product-specific dependencies rather than applying one rule across all secret types.

### 8.4. Key rotation differs from credential rotation

Distinguish:

- Keys protecting artifacts.
- Keys used inside devices.
- Login credentials.
- VPN or shared secrets.
- Manifest signing keys if used.

Changing an admin password does not rotate the key of old backups. Rotating encryption keys also does not update credentials inside old copies to match current systems.

### 8.5. Preserve historical readability after rotation

If retention requires reading an older copy, the system must retain decryption capability for the matching version per policy.

Do not delete all old keys immediately after creating a new key without assessing dependent artifacts. Conversely, do not retain keys indefinitely without owners.

Test recovery after rotation, not only creating new backups.

## 9. JIT for backup access

### 9.1. Grants by artifact and purpose

A request should specify:

- Person or workload.
- Purpose.
- Device.
- Backup ID or permitted version set.
- Whether metadata, masked copy, ciphertext, or plaintext is needed.
- Whether external export is needed.
- Recipient destination.
- Duration.
- Approval proportional to sensitivity.
- Evidence and cleanup conditions.

Do not grant full repository read access just to let a user hunt for one copy of one device.

### 9.2. Grant example

~~~yaml
grantId: NET-BACKUP-GRANT-2841
requester: engineer-017
purpose: Inspect policy change after incident
backupScope:
  deviceId: fw-billing-01
  backupIds:
    - NET-BACKUP-20261126-019
capabilities:
  - view-sanitized-configuration
  - compare-approved-revisions
download:
  allowed: false
validity:
  startsAt: "2026-11-26T14:00:00+07:00"
  endsAt: "2026-11-26T14:30:00+07:00"
approvalReference: INC-2841
~~~

This is business intent, not a technical guarantee. If the client receives full plaintext, disabling download in the UI does not prevent all forms of copying.

Accurately describe actual mechanisms and protection levels.

### 9.3. Access expiration does not revoke already-viewed data

Grant expiration can block further reading or decryption as designed. It does not automatically:

- Delete downloaded files.
- Revoke screenshots.
- Erase copied text.
- Recall copies sent to third parties.
- Invalidate exposed secrets.

Therefore, minimizing how often plaintext leaves controlled boundaries upfront has high value.

### 9.4. Download links are also an access path

If using time-bound links or similar mechanisms:

- Generate only for the exact artifact.
- Limit duration to need.
- Do not expose in logs or chats outside scope.
- Define who can use the link if possessed.
- Track downloads when platform supports it.
- Understand true revocation capability of the mechanism.

Link expiration does not render an already-downloaded copy unreadable.

## 10. Sharing with support and third parties

### 10.1. Select minimal data answering the question

An issue about one policy may need only:

- Relevant configuration snippet.
- Version and model.
- Sanitized error message.
- Redacted diagram.
- Appropriate diff.

Do not default to sending a full recovery backup.

### 10.2. Sanitization is more than password masking

Review:

- IPs and topology.
- System names.
- Usernames.
- Customer or tenant names.
- Partner endpoints.
- Certificates or identifying data.
- Comments.
- Incident metadata.

Vendor masking is an assistive tool; it does not replace evaluating what scope may be shared.

### 10.3. Sharing workflow

1. Identify recipient and question to resolve.
2. Select artifact or data subset.
3. Produce classified sharing copy.
4. Inspect for secrets and unneeded info.
5. Approve per policy.
6. Deliver via appropriate channel.
7. Log artifact, recipient, and timestamp.
8. Follow up on copy disposal per agreement and verification capability.

Do not use an untraceable shared account allowing everyone to download production recovery copies.

### 10.4. Avoid leaks via intermediate tools

Check:

- Ticket attachments.
- Runner logs.
- Debug output.
- Clipboards.
- Command history.
- Diff viewers.
- Automated analysis tools.
- Admin workstation caches and backups.

A sanitized copy at the final step does not undo an unsanitized copy already sent earlier to another system.

## 11. Provenance and integrity

### 11.1. What do hashes help with?

An artifact hash verifies whether contents match a reference value.

It does not by itself prove:

- It came from the right device.
- The source was not tampered with before export.
- The copy was approved.
- The artifact contains all components.
- Secrets remain valid.
- The copy can be restored.

Bind hashes to source, timestamp, and processing chain.

### 11.2. Manifests and provenance evidence

Correlate:

~~~text
Device and revision
        |
        v
Authenticated export job
        |
        v
Artifact and metadata
        |
        v
Integrity check
        |
        v
Recovery test outcome
~~~

If using manifest signatures or equivalent mechanisms, protect signing privileges and permissions to modify the manifest-generating system.

A compromised pipeline can generate a bad copy and sign it validly. Signatures support provenance within trust boundaries; they do not guarantee all content is safe.

### 11.3. Protecting against overwrite and deletion

Depending on requirements, use versioning, retention locks, or privilege separation to reduce risk of losing good copies.

Know:

- Who can modify retention policies.
- Who can delete versions.
- Where replicas reside.
- Whether recovery works if the primary repository fails.
- Whether keys remain usable.
- Whether a malicious artifact can overwrite the baseline.

Do not check only that regular users lack a delete button while overlooking repository or key admins.

### 11.4. The latest copy is not necessarily the best copy

If configuration is tampered with and automated backup runs afterward, the latest copy may capture the unwanted state.

Maintain confirmed baselines, change history, and provenance-based selection. Do not automatically restore `latest` while an incident remains uninvestigated.

## 12. Recovery testing

### 12.1. Verification tiers

| Tier | What is proved | What is not automatically proved |
|---|---|---|
| Export succeeded | Job produced output | File is complete and from right source |
| Artifact readable | Store returned data | Content decrypts and parses properly |
| Integrity matched | Matches reference copy | Configuration is operationally safe |
| Decryption succeeded | Appropriate key exists | Can be loaded onto target device |
| Parse or validate PASS | Valid per that check | Services operate correctly |
| Restored in lab | Loadable on test target | All production boundaries are right |
| Functional and security testing | Passed tested criteria | Free of all untested error modes |

Reports must use the exact tier achieved. Do not turn `export-success` into `recovery-verified`.

### 12.2. Test environments must be appropriately isolated

Production backups can carry:

- Real addresses.
- VPN peers.
- Routes.
- Admins.
- Credentials.
- Log destinations.
- Outbound auto-connecting services.

A lab restore must not join the production network before evaluating these values. An isolated zone and plan to substitute identities, addresses, or endpoints may be needed.

Isolation must also protect data inside the lab. Do not treat test hardware as justification to widen backup read permissions.

### 12.3. Compatibility and out-of-file components

Verify:

- Vendor and model.
- Software version.
- Operating mode.
- Virtual domains or tenants.
- Licensing or required features.
- Replacement hardware.
- Keys or certificates.
- Data outside the export.
- How the manager re-establishes device relationship.

Knowing "we have a `.conf` file" is insufficient for hardware replacement plans.

### 12.4. Test criteria

A drill can test:

- Accessing repository when primary systems are down.
- Retrieving exact key version.
- Identifying target.
- Reading and validating artifact.
- Loading in an isolated zone.
- Verifying administration.
- Verifying policy and lab traffic.
- Verifying audit.
- Handling old secrets.
- Measuring time against objectives.
- Documenting exceptions.

No unauthorized traffic or impact is needed to demonstrate recovery.

## 13. Restores must not reintroduce old privileges

### 13.1. Risks of historical copies

An older copy may contain:

- Departed admins.
- Overly broad groups.
- Old passwords or keys.
- Uncleaned temporary rules.
- Decommissioned AAA endpoints.
- Old log destinations.
- Expired or revoked certificates.
- No-longer-accepted trust anchors.
- Weaker authentication policies than current standards.

Technical restore success does not mean current security posture is re-established.

### 13.2. Control workflow before reconnecting

~~~text
Select copy per incident
        |
        v
Verify provenance and compatibility
        |
        v
Restore inside controlled boundary
        |
        v
Reconcile admins, credentials, trust, policy, and audit
        |
        v
Update to currently permitted state
        |
        v
Test and authorize connection to target environment
~~~

If the product does not allow partial editing before activation, the runbook must include appropriate risk-mitigation measures. Do not promise a sequence the platform does not support.

### 13.3. Restore privileges and approval

A restore grant must specify:

- Backup ID.
- Target device.
- Reason.
- Overwrite scope.
- Existing configuration.
- User impact.
- Fallback restore point if wrong.
- Executor.
- Verification criteria.
- Change closure conditions.

Approvers must know which artifact is actually applied, not merely a final filename.

### 13.4. Reconciling with management systems

If the device is managed by a manager, know post-restore:

- Will the manager auto-push another policy?
- Do device and manager states diverge?
- Will HA resynchronize unintended data?
- Which principals does the manager recreate or rebind?
- How will the new configuration be backed up?

Do not close the incident merely because the device booted while the management system remains inconsistent.

## 14. When a backup is exposed

### 14.1. Blocking further access differs from recalling content

You may need to revoke links, repository access, or decryption sessions. However, those actions do not retrieve already-downloaded copies.

Assessment must determine:

- Which artifacts.
- Who may have accessed them.
- Which encryption layers applied.
- Whether keys or passwords were exposed alongside.
- Which secret types sit inside.
- Which secrets remain active or reused.
- Scope of exposed topology and information.
- Copies in intermediate tools.

Do not conclude safety merely because a filename ends in `.enc`.

### 14.2. Handling credentials by dependency

If rotation is required:

- Identify every system using each credential.
- Sequence changes.
- Coordinate related VPN or AAA peers.
- Verify old sessions or connections.
- Ensure the sole recovery path is not lost.
- Verify new backups and keys.
- Record how far old values have been purged from use.

Changing an admin password on one device does not address all other shared secrets inside the artifact.

### 14.3. Do not blindly delete keys to "invalidate backups"

Disabling decryption can break all dependent recoveries. If plaintext was already extracted, deleting the key also fails to recover the plaintext.

Key actions must rely on exposure scope and recovery requirements. Assign an owner and assess impact.

### 14.4. Preserve appropriate evidence

Store:

- Detection source.
- Artifacts and metadata.
- Access logs.
- Decryption sessions.
- Sharing events.
- Revocation timestamps.
- Rotation and verification.
- Unknowns remaining.

Do not forward the entire exposed backup to multiple new channels during investigation if only metadata or scoped excerpts are needed.

## 15. Audit for backup access

### 15.1. Events to observe

- Export requested and completed.
- Artifact created.
- Integrity check.
- Decryption.
- View or download.
- Masked copy creation.
- Sharing.
- Restore requested and executed.
- Retention change.
- Deletion or permission change.
- Key change.
- Connector or sanitization rule change.
- Errors and exceptions.

Not every platform logs every event automatically. Identify sources and test each capability within governed scope.

### 15.2. Illustrative normalized event

~~~json
{
  "event": "configuration_backup_access",
  "requester": "engineer-017",
  "grantId": "NET-BACKUP-GRANT-2841",
  "backupId": "NET-BACKUP-20261126-019",
  "sourceDeviceId": "fw-billing-01",
  "action": "view_sanitized",
  "decision": "allow",
  "artifactVariant": "sanitized-019-v2",
  "sanitizationPolicy": "network-config-share-v4",
  "purposeReference": "INC-2841",
  "result": "completed",
  "correlationId": "backup-access-044"
}
~~~

This is a proposed business schema, not a product's native log. Do not place secrets or full configuration content into this event.

### 15.3. Anomaly monitoring

Useful signals:

- Downloading many devices outside task scope.
- Decrypting very old copies without reason.
- Generating sharing links outside workflows.
- Exporting to new destinations.
- Connectors pulling broader scope than standard configuration.
- Backups lacking required encryption.
- Missing new copies after critical changes.
- Unusual retention or key modifications.
- Restores outside windows.
- Sanitization errors or bypasses.
- Log destinations failing to receive events.

A signal does not by itself prove malicious behavior. Reconcile task, principal, and system state.

## 16. Avoiding circular dependencies in recovery

### 16.1. Circular dependency example

~~~text
To get backup -> need vault access
To reach vault -> need VPN
For VPN to work -> need to restore firewall config
To restore -> need backup and keys
~~~

Every component may be individually protected yet recovery still fails due to circular dependency.

### 16.2. Controlled emergency plan

Define:

- How to retrieve artifacts when primary network paths fail.
- How to use keys when primary identity services are unavailable.
- Accountable owners.
- Temporary privilege scope.
- How to preserve evidence.
- How to close exceptions.
- Which copy was most recently verified.

Do not solve this by placing plaintext backups and passwords in an unmonitored shared folder.

### 16.3. Drills using realistic scenarios

Test in appropriate environments:

- Loss of manager.
- Loss of primary repository.
- Loss of primary network path.
- Hardware replacement required.
- Keys already rotated.
- Loss of an AAA component.
- Recovery needed from an older copy.
- An artifact becomes unusable.

The goal is knowing what is proven to work and where dependencies remain, not merely ticking a paper checklist.

## 17. Hands-on exercise: separating recovery backups from support copies

### 17.1. Context

The network team stores backups of multiple firewalls in a shared folder. Engineers have permission to download everything to open support tickets.

Current state:

- Some copies have password masking, others do not.
- Filenames do not indicate running vs. candidate origin.
- Decryption passwords sit in the same folder.
- Pipelines have rights to overwrite and delete any copy.
- Never restored onto replacement hardware.
- Unknown whether old backups contain revoked accounts.

### 17.2. Deliverables

1. Classification of artifacts and storage locations.
2. Inventory of secrets and key dependencies by scope.
3. Permission matrix for create, download, decrypt, share, restore, and delete.
4. Metadata or manifest schema.
5. Workflow to create masked copies.
6. Task-based access grants.
7. Recovery runbook inside an isolated zone.
8. Post-restore reconciliation of privileges and credentials.
9. Audit and pipeline error-detection plan.
10. Exposed backup incident scenario.
11. Emergency plan free of circular dependencies.
12. Tests on historical copies and appropriate replacement hardware.

### 17.3. Mandatory questions

- Does someone filing a support ticket actually need the plaintext recovery backup?
- Who can simultaneously download artifacts and use keys?
- Does the collector need permission to delete history?
- If the latest file is a broken candidate, how is a recovery copy selected?
- If password masking replaced secrets, where is the real recovery copy?
- If an old key version is gone, which artifacts are impacted?
- If a restore reintroduces old admins, which component catches it before production connection?
- If a backup is downloaded externally, what does expiring a link actually guarantee?

A solution passes when both access control and recoverability are demonstrated, rather than sacrificing one to simplify the other.

## 18. Acceptance test matrix

| Test | What must be proved |
|---|---|
| Export job for exact device | Artifact and metadata match authorized source |
| Request outside admin domain | Restricted per permission model |
| Collector attempts to delete history | Restricted per design |
| User with metadata-only access tries downloading content | Cannot escalate privileges |
| User downloading ciphertext tries decrypting without grant | Cannot use controlled decryption path |
| Sharing copy contains synthetic secrets in multiple locations | Sanitization handles them or reports failure |
| Masked copy selected for recovery | Artifact type flagged insufficient for requirement |
| Decrypting old copy after rotation | Recoverable across retention scope |
| Restore on lab replacement target | Verifies keys, version, and out-of-file components |
| Restore config holding old admin in lab | Reconciled before target environment connection |
| Manifest or artifact modified | Integrity mechanism detects within scope |
| Pipeline creates empty or partial file | Not reported `backup verified` |
| Primary repository or vault lost in drill | Emergency workflow operates within boundaries |
| Grant or link expires | Blocks subsequent access as designed, does not claim downloaded copies recalled |
| Anomalous access and export | Audit source and review workflow exist |
| Retention or key modified | Controlled with dependent artifact assessment |
| Manager or HA auto-syncs post-restore | Verified not to overwrite state unintentionally |

Tests use authorized environments and data. Do not leak real secrets merely to test detection.

## 19. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| Config backups are just operational text | May contain secrets and access-enabling details |
| Seeing ENC or unreadable strings means shareable | Must understand protection mechanism and remaining exposure |
| Password hashes are non-sensitive | Still require protection per threat model |
| Masked password copy is a full recovery backup | May lack or overwrite required values |
| Readable file means restorable | Requires keys, compatibility, and testing |
| Latest backup must be the best copy | It may capture faulty or unauthorized state |
| Backup operator needs read and delete over all copies | Separate privileges by real tasks |
| Download rights imply restore rights | Restore is a separate config-writing decision |
| Link expiration invalidates downloaded copies | Does not revoke already-copied data |
| Changing admin password solves an entire exposed backup | Many other secrets and systems may remain involved |
| Deleting keys is a simple fix | Can break recovery without recalling leaked plaintext |
| Successful restore means safe | Must reconcile current privileges, credentials, trust, and policies |

## 20. Control maintenance metrics

Useful metrics:

- Percentage of devices with backups of accurate scope and owner.
- Percentage of artifacts distinguishing origin and type.
- Percentage of backups meeting confirmed protection mechanisms.
- Percentage of historical copies still decryptable and recoverable.
- Time from critical change to verified backup.
- Number of principals holding both plaintext read and repository admin rights.
- Number of out-of-workflow sharing paths.
- Percentage of support copies processed through sanitization.
- Number of unresolved cleanup or retention exceptions.
- Replacement-hardware drill outcomes.
- Percentage of restores with identity and secret reconciliation.
- Artifact retrieval time under primary-system outage scenarios.
- Count of secrets discovered in logs, runners, or tickets.

Do not use backup file count as the sole metric. Many copies lacking keys, of the wrong type, or never tested for restore may fail operational objectives.

## 21. Self-check questions

**Why is backup read access considered a privileged permission?**

Because it can reveal valuable topology, policies, and authentication data even when the reader never logs directly into the device.

**Can a secret-masked copy replace a recovery backup?**

Only if confirmed to meet the exact goal with a way to supply missing pieces. Never assume equivalence by default.

**Does repository encryption stop anyone with read rights from getting plaintext?**

Not automatically. You must know which layer decrypts and who is allowed to use it.

**Does an artifact hash prove a copy is safe to restore?**

No. It helps check content consistency; provenance, correctness, and recoverability require other checks.

**Why retain key versions across the backup lifecycle?**

Because older copies may depend on older keys. Losing the key renders keeping the file insufficient for recovery.

**Does access expiration delete already-downloaded copies?**

Not automatically. That is why minimizing plaintext leaving controlled boundaries matters.

**Why does restore require reconciling accounts and audit?**

Because historical copies can reintroduce privileges, credentials, or monitoring settings that are no longer appropriate.

**Does backup success equal recovery success?**

No. Verify tiers from artifact, keys, and compatibility through functional restoration within tested scope.

Configuration backup access must be governed as access to both sensitive information and privileged recovery capability. Accurate artifact classification, privilege separation, key and secret protection, and reconciled recovery testing enable Network PAM to preserve both security and operability during incidents.
