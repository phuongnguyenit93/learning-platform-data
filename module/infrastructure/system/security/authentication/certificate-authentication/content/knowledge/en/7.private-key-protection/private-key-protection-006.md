# Protecting File Permissions and Process Accounts When Keys Are Stored on Disk

A private key used in certificate authentication is a sensitive asset. If the key is copied, read without authorization, or replaced, an attacker can impersonate the subject, forge signatures, or establish communication sessions under the hijacked identity. When a key is stored on disk, cryptographic protection of the file itself is insufficient. The system must also control who can read, write, replace, back up, and delete the file; which processes are permitted to use the key; and what copies may appear during operations.

File permissions and process accounts are two tightly coupled control layers. File permissions determine which subjects can access a storage object. Process identity determines the privileges a service actually carries when opening or using the file. If a process runs with overly broad privileges, well-configured file permissions can be bypassed by that very process. Conversely, a restricted service account can still expose a key if the file grants read access to too many users.

This lesson presents key protection principles at the operating system and operational levels, independent of specific programming languages or platforms.

## 1. Risk Model When Private Keys Reside on Disk

A private key file can be exposed through multiple paths:

- Unauthorized users or processes reading the file directly.
- A hijacked service account using the service's privileges to copy the key.
- Placing the file in a directory where many users have access or can replace contents.
- Copies appearing in temporary directories, backups, snapshots, machine images, or removable media.
- The key entering logs, error reports, support bundles, or file synchronization systems.
- A process with overly broad administrative privileges being exploited and accessing keys outside its scope.
- Replacing the key with an attacker-controlled key, leaving the system operational while altering its cryptographic identity.

Consequences depend on the key's purpose. A CA certificate signing key can compromise an entire trust domain; a server key can allow impersonating a service; a device key can allow spoofing that device. Therefore, keys must be classified by impact, assigned an owner, and protected with commensurate access controls.

## 2. File and Directory Access Permissions

Operating systems generally provide ownership and permission models for files, directories, or similar storage objects. Models may include owner, group, Access Control Lists (ACLs), inherited permissions, and additional privileges.

Common permissions to distinguish:

| Permission | Implication for Private Keys |
| --- | --- |
| Read | Can retrieve key contents; highest risk to confidentiality. |
| Write | Can modify or overwrite key contents; can corrupt the key or substitute attacker material. |
| Execute or use as program | Usually unnecessary for private key data files; exact semantics depend on object type and OS. |
| List directory | Can discover filenames and storage layout. |
| Create or delete entries in directory | Can replace, delete, or inject fake files at the key's path. |
| Change permissions or ownership | Can expand access to other subjects. |

Read and write permissions must be evaluated separately. A process that only needs to sign data may need to read the key without needing permission to modify the key file. Granting write permission to that process increases the chance of key substitution if the process is compromised.

### 2.1. Restricting Who Can Read the Key

The default rule is that only the subject or service group that genuinely needs the key may read the file. Regular user accounts, unrelated services, and shared groups should not hold read access merely for operational convenience.

Do not grant broad read permissions to all local users or members of a large group. If an operations group requires emergency access, that access should be granted through a controlled, time-bound, logged, and post-use reviewed procedure.

### 2.2. Protecting the Containing Directory

Restricting read permissions on the file alone is not enough. Someone with write access to the containing directory may be able to delete, rename, or replace entries in that directory depending on the OS permission model. An attacker might not be able to read the current key yet still swap it with another file, causing the process to use a forged key on its next restart.

Therefore, control all of the following:

- The containing directory and every parent directory along the path.
- Create, delete, rename, and replace permissions on files.
- Permissions to modify ACLs, ownership, or security attributes.
- Permission inheritance mechanisms from parent directories.
- Links or indirect paths that could redirect elsewhere.

Parent directories should not allow untrusted users to alter the path structure. A strictly permissioned file placed in a directory where others can swap entries remains vulnerable.

### 2.3. Inherited Permissions and ACLs

ACLs enable granular permissions per user or group. Some systems also support inheriting permissions from parent directories. While convenient for administration, inheritance can cause new key files to receive broader permissions than intended.

When auditing ACLs, verify:

- Who is the actual owner of the file and directory?
- Which accounts or groups hold read, write, delete, or permission-change rights?
- Are permissions inherited from parent directories?
- Are there indirect permissions via nested groups or administrative privileges?
- Do stale permission entries remain after personnel or services were decommissioned?

Do not judge a file as protected by looking at a single displayed permission line. Effective permissions may be the combined result of ACLs, groups, inheritance, and account privileges.

## 3. Process Account Identity

A service typically runs under a dedicated OS identity, called a service account or process account. This identity determines which resources the process can access during execution.

For example, a system can separate roles as follows:

| Process | Key Requirements |
| --- | --- |
| Authentication service | Uses the server key corresponding to its authentication role. |
| Document signing service | Uses only the signing key assigned to its signing task. |
| CA administration service | Holds permission to manage CA keys under specialized workflows and strict controls. |
| Logging service | Does not need to read private keys; receives only secret-free events. |
| Monitoring service | Needs status metadata only, never key contents. |

If all processes run under the same account with read access to all keys, application-level separation collapses if one process is compromised. Separating accounts by role limits blast radius and clarifies which entity is authorized to use each key.

### 3.1. Using Dedicated Service Accounts

Each service should have its own dedicated identity whenever risk and operational capability permit. A service account should not be used as an interactive login account. It needs only the minimal privileges to start, read required configuration, use its assigned key, and access related business resources.

Do not share one administrative account across multiple services. If one service is exploited, an overly privileged account allows the attacker to access keys and data of other services. Account separation reduces impact through isolation and least privilege.

### 3.2. Effective Privileges of a Process

A process may hold effective privileges different from the user that launched it, depending on how services are managed. Supplementary groups, special rights, elevated privileges, or delegation mechanisms can expand access capabilities.

Therefore, evaluate the privileges a process actually holds at runtime, not just the account listed in configuration. Verify whether the process can:

- Read another service's keys through shared groups or administrative privileges.
- Escalate privileges or spawn child processes with broader permissions.
- Alter file, directory, or security configuration permissions.
- Access key copies in storage, caches, or temporary directories.
- Write key contents to a location readable by other processes.

Special privileges should be granted only when clearly justified, strictly scoped, and monitored.

## 4. Principle of Least Privilege for Keys on Disk

The principle of least privilege requires every account, process, and group to possess only the permissions needed for its task. Applied to private keys, this principle entails:

1. Only the designated service account has read access to the key.
2. Only key lifecycle management processes have permission to replace or update the file when required.
3. Processes using the key to sign or authenticate should have only read or invocation permissions, without implicit write/delete access.
4. Unrelated services, regular users, and logging systems have no access to the key.
5. Emergency administrative access must be controlled, logged, and reviewed.
6. Stale permissions must be removed when services, accounts, or personnel change responsibilities.

No single numeric permission configuration fits all operating systems. Use the ACLs and permission mechanisms native to the deployment environment, then verify effective permissions from the perspective of each service account.

## 5. Separating Key Usage from Key Administration

A secure system typically separates people or processes that need to use a key from those permitted to manage the key lifecycle.

For example:

- An authentication process only needs to use the key to prove server identity.
- A provisioning or rotation process may need permission to generate new keys, update files, or swap certificates.
- Auditors only need to inspect metadata, fingerprints, expiration dates, and access events; they do not need to read key contents.
- Operations staff should not hold standing read access to keys if routine work does not require it.

Role separation prevents a flaw in a routine service from turning into permission to swap keys or erase tracks. During rotation, a controlled workflow can temporarily grant write permission to a dedicated component, perform the update, verify the outcome, and revoke write permission.

## 6. Storage Location and Path to Key Files

Private keys should reside in a dedicated storage area with explicit access permissions, never shared with public data or upload directories. Avoid placing keys in auto-synced personal folders, team shared folders, public web directories, or storage readable by multiple services.

The path to the key is also part of the security boundary. Evaluate:

- Can any parent directory be modified by untrusted users?
- Are there symbolic links, hard links, or path redirection mechanisms?
- Could the process be tricked into opening a different file at the expected path?
- Could the file be swapped between the time permissions are checked and the time it is used?
- Is the storage area network-shared or synchronized to other devices?

File open and usage logic should guarantee that the accessed object is the exact file validated, and that its containing directory cannot be altered by untrusted parties. Avoid checking a path at one moment and reopening a potentially replaceable path before use.

## 7. Storage Encryption Does Not Replace Access Control

Full-disk or volume encryption protects data when storage media is removed, lost, or accessed offline. However, once the OS unlocks the volume and a process has read permissions to the file, disk-layer encryption usually does not stop an authorized process or account from reading key contents.

Protection layers serve distinct roles:

| Control | Risk Mitigated | Limitation |
| --- | --- | --- |
| File permissions and ACLs | Unauthorized users or processes accessing the file. | Does not protect if the authorized account is hijacked or admin privileges bypass controls. |
| Disk or volume encryption | Direct reads from storage media while the volume is locked. | Does not prevent permitted processes from reading data once the volume is unlocked. |
| Per-key-file encryption | Reading file contents without the decryption secret. | Decryption secret must be protected; active processes may still need plaintext in memory in some designs. |
| Key store or security hardware | Restricting key export and controlling key usage operations. | Requires managing invocation rights, configuration, backup, and recoverability. |
| Access auditing | Detecting or investigating anomalous access activity. | Does not itself block key reading; logs must be protected. |

Encryption at rest should act as an additional layer. It does not replace dedicated service accounts, strict file permissions, decryption secret protection, and access monitoring.

## 8. Backups, Snapshots, and Temporary Copies

Private keys may exist in many locations beyond the active file used by the service. An unprotected backup can nullify strict permissions on the primary file.

Locations to inventory include:

- Scheduled backups and offline backups.
- Virtual machine, filesystem, or storage volume snapshots.
- Machine images or templates used to provision new instances.
- Temporary directories, data exchange areas, and support exports.
- Caches or copies created by administrative tools.
- Removable media and copies transferred across environments.
- Sync services or cloud storage configured to replicate directories.

Every copy must have an owner, purpose, retention period, access permissions, and secure deletion method. Backups containing private keys must be encrypted appropriately, with decryption permissions restricted independently from backup storage access. Never assume a backup is secure merely because the storage repository requires login.

If a key requires backup for recovery, decide whether regenerating the key is preferable to backing it up. For CA keys or long-lived high-value keys, recoverability may be a business requirement; in that case, protect backups, separate custodians, control recovery workflows, and log every use.

## 9. Logs, Error Reports, and Unintended Data

Processes can inadvertently expose keys via logs or diagnostics. For instance, a support tool may bundle configuration files and keys; an error trace may include sensitive payloads; a process may write a key copy to a temp directory for format conversion.

Control principles:

- Never write private key contents, passphrases, or decryption tokens into logs.
- Logs should record only audit-necessary information, such as key identifier, fingerprint, caller subject, timestamp, and operation outcome.
- Temporary files must be created in properly permissioned areas, never with predictable names in shared directories, and cleaned up procedurally.
- Support bundles, incident reports, and configuration exports must scrub secrets before sharing.
- Permission to read logs must never imply permission to read key directories.
- Account for swap memory, process core dumps, and diagnostic mechanisms that may capture sensitive data.

Deleting a temporary file does not always guarantee data disappears from all physical media blocks, snapshots, or backups. The safest design minimizes creating copies in the first place and applies media-appropriate retention and deletion policies.

## 10. Key Rotation and Safe File Replacement

When rotating a key, systems typically generate a new key, issue a new certificate, switch the service to the new key, and handle the old key. Write access must be granted only to the right component and only for the required window.

A replacement procedure should:

1. Verify the identity and authorization of the component performing rotation.
2. Generate the new key using an approved entropy source and mechanism.
3. Write the new key into the protected area with expected permissions before use.
4. Verify ownership, ACLs, path, and readability by the exact service account.
5. Issue or retrieve the matching certificate and verify the public key in the certificate matches the stored private key.
6. Switch the service to the new key via a controllable, reversible procedure.
7. Revoke or retire the old certificate per policy; securely dispose of the old key and its copies.
8. Revoke temporary write permissions and preserve the audit trail.

File replacement must avoid half-updated states, such as installing the new certificate before updating the private key or vice versa. Use atomic replacement mechanisms or a validated transition workflow so the service never accidentally uses a mismatched pair. Also ensure new files do not inherit overly broad permissions or originate in a temp directory.

## 11. When to Avoid Storing Private Keys Directly on Disk?

For high-impact keys, consider a key management service, secure element, or Hardware Security Module (HSM). These solutions keep keys inside a protected boundary and allow only authorized signing or decryption operations instead of exporting the private key as a copyable file.

Not every system requires dedicated hardware. Base the decision on:

- Value and blast radius of the key.
- Strength of existing account and storage system protections.
- Auditing, compliance, and separation-of-duties requirements.
- Availability, recovery, and operations if the key management service experiences an outage.
- Cost, latency, and integration compatibility with consumers.

Even when a key cannot be exported from an HSM, permission to invoke signing operations still requires protection. An attacker may not extract the key yet still abuse a process authorized to ask the HSM to sign data. Process identity controls, key usage policies, and monitoring remain essential.

## 12. Example: Separating Permissions for an Authentication Service

An organization operates three components: a server authentication service, a certificate issuance service, and a logging system. Each component runs under a dedicated service account.

| Resource | Authentication Service | Issuance Service | Logging System |
| --- | --- | --- | --- |
| Server private key | Read/use | No access needed | No read access |
| CA private key | No read access | Use only via authorized workflow | No read access |
| Public certificate info | Read | Read/write per task | Receive required metadata |
| Operational logs | Write own events | Write issuance events | Read/collect per permissions |
| Security configuration | Read required config only | Read required config only | Read collection config only |

In this design, the authentication service cannot read the CA key. If the authentication service is exploited, the attacker does not automatically gain authority to sign new certificates. The logging system records key usage events without receiving key material. The issuance service holds broader privileges, constrained to its specialized role and workflows.

If all three components run under the same administrative account, this separation exists only on paper. Actual configuration must ensure process identities and access permissions reflect these responsibility boundaries.

## 13. Checking Effective Permissions and Monitoring

Permission reviews should not happen only once at installation. Permissions can drift when accounts are added to groups, directories are moved, services are upgraded, or deployment pipelines recreate files.

A review program should:

- Inventory keys stored on disk and their business owners.
- Identify which service account needs to use each key.
- Evaluate effective permissions of that account and all other accounts.
- Check permissions on every parent directory, inherited ACLs, and replace/delete rights.
- Locate backups, snapshots, and temporary copies.
- Detect unexpected changes in permissions, ownership, file size, or file fingerprints.
- Audit inactive service accounts and remove stale permissions.
- Test recovery capabilities without widening key read access to unnecessary groups.

Monitoring should detect anomalous access, such as a non-service account reading a key, a process writing or copying a key file, or an ACL change outside maintenance windows. Access logs must be protected and shipped where key-using processes cannot arbitrarily edit or delete traces.

## 14. Common Mistakes

| Mistake | Risk | Control |
| --- | --- | --- |
| Letting all users read the key | Key can be copied by unrelated accounts. | Restrict read permission to the designated service account. |
| Protecting only the file, ignoring parent directories | Others can swap or delete the entry holding the key. | Check permissions across the full path and directory management rights. |
| Sharing one account across multiple services | Compromising one service exposes another service's keys. | Separate accounts and permissions by role. |
| Granting admin rights to avoid access errors | Compromised process can control many resources. | Grant only required rights and verify effective permissions. |
| Giving the key-using process unnecessary write rights | Key can be replaced or destroyed. | Separate usage rights from key admin/rotation rights. |
| Assuming disk encryption is enough | Authorized processes can still read keys once the volume is unlocked. | Combine encryption with ACLs, dedicated accounts, and auditing. |
| Overlooking backups and temp files | Key can still leak from a less-protected copy. | Inventory, encrypt, restrict access, and enforce retention limits. |
| Writing keys into logs or support bundles | Secrets spread to broadly accessible systems. | Filter sensitive data and log only required metadata. |
| Failing to verify permissions post-deployment | Inherited permissions or new groups may widen access. | Conduct periodic audits and monitor permission changes. |

## 15. On-Disk Private Key Protection Checklist

Before placing a private key into service, confirm:

1. The key has a documented business owner, purpose, and sensitivity level.
2. The file resides in a dedicated, non-public storage area, never shared arbitrarily.
3. Only the designated service account or group has read permission for the key.
4. Write, delete, rename, ownership change, and ACL change permissions are separately restricted.
5. All parent directories and inherited permissions have been verified.
6. Processes using the key run under dedicated identities with least privilege.
7. Effective permissions, supplementary groups, and elevated privileges have been audited.
8. Paths and file objects cannot be swapped or redirected by untrusted subjects.
9. Storage encryption is used as an additional layer, with decryption secrets protected separately.
10. Backups, snapshots, temporary files, and support exports fall within controlled scope.
11. Logs do not contain key material or decryption secrets.
12. Rotation, recovery, revocation, and deletion procedures have separated authorization and auditing.
13. Access monitoring and periodic reviews run whenever accounts, services, or configurations change.
14. For high-impact keys, using a key store or security hardware instead of plain key files has been evaluated.

A private key stored on disk is properly protected only when file permissions, directory permissions, process accounts, and all copies are managed cohesively. Isolating service identities, limiting read/write permissions, securing paths, controlling backups, and logging access reduce the risk of key exposure or substitution. These measures form an essential operational defense alongside cryptography and certificate policies.
