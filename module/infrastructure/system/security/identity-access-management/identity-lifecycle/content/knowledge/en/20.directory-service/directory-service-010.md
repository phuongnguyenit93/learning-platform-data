# Directory Backup in IAM: Backing Up, Restoring, and Verifying the Identity Lifecycle

**Directory backup** is the process of creating, protecting, retaining, and periodically testing recoverable copies of **directory service** data and configuration. Directories store identities, user attributes, groups, machine/service accounts, and information essential for **Identity Providers (IdPs)**, applications, and authorization systems to function accurately. Losing a directory or restoring it improperly can lock users out, re-grant rights to departed staff, break service accounts, or erase audit trails.

The **"Directory backup"** lesson belongs to the **Directory service** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module explores **Joiner–Mover–Leaver (JML)** identity lifecycle management: from identity proofing, account creation, and access provisioning to reviews, role transfers, and access revocation upon departure. Directory backup connects to **IdP/SSO, SCIM provisioning, RBAC/ABAC, service accounts, auditing**, and reducing **residual access** after incidents.

**Opening scenario:** On Friday afternoon, an administrator discovers that thousands of directory accounts were accidentally deleted by a sync connector. The organization has a backup from Thursday night. If data is restored without reconciling employees who left or changed roles on Friday, the backup could **restore accounts and permissions that ought to have been revoked**. Thus, directory backup is not merely "copy data and restore"; it is a process of **controlled recovery of identities and access permissions**.

## 1. What Does a Directory Service Contain and Why Back It Up?

A directory service organizes identity data into objects and relationships: users, groups, computers, organizational units, policies, service identities, attributes, and related objects. Depending on technology, data may live in Active Directory Domain Services (**AD DS**), an LDAP directory like OpenLDAP, a cloud identity platform, or a hybrid system.

| Data group | Examples | Impact if lost or restored improperly |
| --- | --- | --- |
| **User identities** | User objects, stable identifiers, account status. | Cannot log in, duplicate accounts, or mis-linked identities. |
| **Groups and relationships** | Group memberships, nested groups, OUs. | RBAC roles lost or old rights unintentionally restored. |
| **Machine/service info** | Computer accounts, service identities, related keys/attributes. | Workloads, domain joins, Kerberos, or integrations disrupted. |
| **Configuration and schema** | Schemas, LDAP overlays, replication settings, directory policies. | Data is restored yet no longer interpreted properly. |
| **Auxiliary policies and configs** | GPO/SYSVOL, AD-integrated DNS, trust configurations per platform. | Inconsistent logins or security policy enforcement. |
| **Credential-related data** | Password verifiers/hashes, key material, or key references per technology. | Backup leakage can lead to account takeover/impersonation. |
| **IAM linkage** | ObjectGUID/SID, external identifiers, account mappings. | SCIM/IGA fail to correlate the right accounts after recovery. |
| **Operational evidence** | Backup timestamp, manifest, version/configuration. | Cannot prove restored data is intact and from the right point in time. |

**Not all IAM-related data resides inside the directory.** HRIS, IGA approvals, IdP sessions, OAuth grants, refresh tokens, SIEM logs, local SaaS accounts, vault keys, or CA certificate databases may be managed separately. Recovery plans must inventory and cover dependent systems rather than assuming a single directory backup file restores all of IAM.

## 2. Backup vs. Replication, High Availability, and Export

| Mechanism | Primary objective | Protects against bugs/accidental deletion? | Limitations |
| --- | --- | --- | --- |
| **Replication** | Sync changes across directory replicas/domain controllers. | Aids availability, yet **bad deletions propagate to all replicas**. | Not an independent recovery history. |
| **High Availability / failover** | Sustain service if a node or region fails. | Reduces infrastructure downtime. | Does not preserve clean pre-incident data from logical failures. |
| **Point-in-time backup** | Preserve a data copy at a defined point in time. | Yes, if intact, isolated, and untampered. | Data loss after the backup point (RPO). |
| **Directory-aware backup** | Back up data and state via app-supported mechanisms. | Can restore services and objects per proper runbook. | Depends on platform, version, and supported scope. |
| **LDIF export** | Export a subset of LDAP objects/attributes to inspect or re-import. | Useful for partial recovery in some cases. | May omit credentials, ACLs, schemas, replication metadata, and system state. |
| **VM snapshot** | Capture VM state at snapshot time. | Useful in certain vendor-supported workflows. | Not automatically a consistent directory backup or safe DC restore method. |
| **Audit/event logs** | Reconstruct who changed what and when. | Helps diagnose root cause and replay post-backup changes. | Does not replace restorable data copies. |

**Replication does not replace backup.** If ransomware encrypts data, an admin deletes the wrong group, or a sync engine emits erroneous Leavers, the damage replicates across all healthy nodes. A recoverable backup requires **pre-incident versions, isolation from compromised systems, and tested restore procedures**.

### Physical Backup, Logical Export, and Configuration

- **Physical/application-consistent backups** must follow directory vendor-supported methods to keep databases and related metadata consistent.
- **Logical exports** such as LDIF can back up structure/objects, yet do not assume an entire system can be rebuilt intact solely from an export file.
- **Configuration backups** must cover schemas, policies, keys/certificates, connector settings, trusts, and dependencies. Certain secrets/keys require separate protection or backup mechanisms.

## 3. Identifying Source of Truth and Backup Boundaries

Before backing up, determine **whether the directory holds primary data or copies provisioned from other systems**.

~~~mermaid
flowchart TD
    HR["HRIS / Contractor Registry<br/>JML state source"] --> IGA["IGA / IAM<br/>Desired access + approvals"]
    IGA --> DIR["Directory: AD DS / LDAP<br/>Accounts + Groups"]
    DIR --> IDP["IdP / SSO"]
    IGA --> SCIM["SCIM / Connectors"]
    SCIM --> APP["SaaS / App accounts"]
    DIR --> LDAPAPP["LDAP-dependent Apps"]
    DIR --> BACKUP["Directory-aware backup"]
    BACKUP --> VAULT["Protected / immutable backup vault"]
    VAULT --> LAB["Recovery environment / verification"]
    HR --> RECON["Post-restore JML reconciliation"]
    IGA --> RECON
    LAB --> RECON
~~~

**Example division of responsibilities:**

| Attribute / object | Authoritative management source | How to handle during restore |
| --- | --- | --- |
| HR status, termination date | HRIS. | Re-apply JML changes occurring after the backup timestamp. |
| Role approvals and SoD policy | IGA/business owners. | Compare actual roles against approved desired access. |
| Account SID/ObjectGUID, group memberships | AD DS or respective directory within its scope. | Restore exact objects, then reconcile remaining valid grants. |
| App User.id and SCIM mappings | IAM connector/target app. | Avoid creating duplicates or wrongly removing users post-restore. |
| OAuth grants, sessions/tokens | AS/IdP or dedicated session system. | Check revocation mechanisms; never infer from restored directory. |
| SaaS accounts with local login | The SaaS app itself or an approved admin source. | Must verify independently, not rely solely on AD disable. |

For data synced from HRIS, **restoring a directory to the past does not make past HRIS data the current truth**. Plans must define how to **replay valid changes** and prevent connectors from syncing stale data during recovery.

## 4. AD DS Backup Model: System State and Dependencies

For **Active Directory Domain Services**, a Microsoft-supported approach commonly uses **domain controller System State backups** or compatible directory-aware backup solutions. System State components on a DC may include the **AD DS database and related metadata, SYSVOL, registry, system files**, and OS/role-dependent components; verify the exact list against the Windows Server version and installed roles.

### Components Required in the Plan

1. **Domain controllers:** OS, patch level, AD DS role, backup timestamp, supported recovery methods.
2. **AD database and transaction logs:** never copy live database files via ordinary file copy and assume consistency.
3. **SYSVOL/GPO:** policies and scripts tied to the directory, which must be verified post-recovery.
4. **AD-integrated DNS:** DNS records/zones required for DC discovery, Kerberos, and domain access.
5. **Forest/domain topology:** domains/forests, trusts, sites, replication, FSMO roles, and Global Catalogs per design.
6. **Related keys/certificates:** AD CS/CA databases and private keys have a separate backup scope needing coordinated planning, as not all are fully captured in every System State backup.
7. **Backup age and eligibility:** must respect limits and supported AD DS recovery rules, including tombstone lifetime and replication effects.

**Never back up just a single DC and assume the entire forest can be restored.** Forest recovery plans require valid backups across needed domains/DCs and clarity on each backup's role in restoration. Exact steps depend on forest topology, DNS, SYSVOL, and Microsoft documentation for the running version.

### System State Backup Command Example (Illustrative)

~~~powershell
# ILLUSTRATIVE on a Windows Server Domain Controller; run only
# under an approved runbook with a proper backup destination.
wbadmin start systemstatebackup -backuptarget:E: -quiet
~~~

This example **is not a production copy-paste instruction**. Drive `E:` merely symbolizes a prepared and protected backup destination; actual syntax and destination support depend on version/configuration and tooling. Verify job completion, catalog, integrity, encryption, and **restorability**—a zero exit code never substitutes for a restore drill.

### VM Snapshots: Special Cautions for DCs

Reverting a DC to a VM snapshot is not a default backup strategy. On older or unsupported platforms, rollback can cause **USN rollback, replication inconsistency, and loss of directory integrity**. Windows Server/hypervisor platforms supporting **VM-Generation ID** mitigate some clone/rollback risks, yet **do not turn every snapshot into a complete disaster recovery method**. Use supported AD DS backup/restore procedures tested in appropriate environments.

## 5. AD DS Recovery Modes and When to Use Them

| Recovery type | When appropriate | Controls needed |
| --- | --- | --- |
| **Single-object recovery via AD Recycle Bin** | Accidental object deletion when enabled and still within retention. | Attributes/links restored per feature state/limits; verify permissions post-restore. |
| **Non-authoritative restore** | A DC needs restoration and will receive updates from healthy DCs. | Replication must be healthy; does not resurrect validly deleted and replicated objects. |
| **Authoritative restore** | Specific object/subtree must be restored and take precedence in replication per AD DS workflow. | Select exact targets, plan replication and ACL impact, avoid resurrecting wrong rights. |
| **Forest recovery** | Widespread outage, loss or compromise of multiple DCs or forest control. | Specialized plan: isolate, domain/DC order, DNS, SYSVOL, trusts, keys, security checks. |
| **Rebuild + reconcile** | Clean environment or untrusted data per approved strategy. | Does not automatically recreate SIDs, trusts, credentials, or app paths; careful mapping/cutover needed. |

Recovery **does not always mean picking the latest backup**. If logic corruption or ransomware entered before a backup ran, the newest backup may hold damaged data or backdoors. Identify the **last known good** point using audits, IOCs, timelines, and independent verification.

**Never reconnect a DC restored from an older backup to incompatible active replicas** before the runbook specifies how recovery proceeds. The risk is not just downtime, but broken replication or resurrected permissions.

## 6. LDAP/OpenLDAP Directory Backup: Data, Schema, and Configuration

LDAP-based directories differ in backend storage, schemas, ACLs, overlays, and replication depending on deployment. With **OpenLDAP**, a common logical export tool is **`slapcat`**; however, an LDIF file alone omits many operational recovery elements.

Categories needed in the plan:

- **Directory entries** per suffix/database; may hold users, groups, service identities, and sensitive attributes.
- **Configuration database** (e.g., `cn=config`), schemas, ACLs, overlays, indexes, module/backend settings.
- **Replication topology** and metadata; do not assume importing an LDIF restores replica sync cleanly.
- **TLS certificates/private keys**, replication bind account credentials, SASL/Kerberos integration, policies, and secrets from related vaults.
- **Filesystem permissions, service configs, software versions**, and post-restore data checks.

**Illustrative logical export** example (paths/methods vary by distribution):

~~~bash
# Execute only per an approved LDAP backup runbook.
# -n 0 typically represents the cn=config configuration database.
slapcat -F /etc/ldap/slapd.d -n 0 -l /secure/backups/slapd-config.ldif

# -n 1 is an example for database 1; verify backend/suffix.
slapcat -F /etc/ldap/slapd.d -n 1 -l /secure/backups/directory-data.ldif
~~~

**Do not assume all backends/versions share identical snapshot safety while writes occur.** Follow OpenLDAP/vendor operational docs to ensure consistency. For online exports, understand what is consistent as of which point; for offline backups, plan for service impact.

### Limitations of LDIF

An LDIF export may omit **secret files, certificate keys, runtime state, replication metadata, external storage, and off-directory resources**. Some sensitive attributes (especially password verifiers) may appear depending on permissions and export flags. Therefore:

- Protect LDIF files **like a sensitive credential store**; never commit to Git or attach to tickets.
- Verify schemas, ACLs, and version compatibility before importing.
- Perform restores in isolated environments; avoid injecting stale data into live serving clusters.
- Reconcile users/groups/attributes and test real access; a clean import does not prove authentication works.

## 7. Managed/Cloud Directories: Limits of "Backup"

Provider-managed directory services may not expose physical databases or System State like self-hosted DCs. Depending on the product, administrators may rely on **native recovery/soft-delete**, API exports, Infrastructure-as-Code configs, or vendor-supported backup solutions.

| Component | How it can be backed up or versioned | What not to claim |
| --- | --- | --- |
| Users/groups and some attributes | Authorized API/exports, native features, or supported partners. | JSON/CSV exports restore full credentials and internal identifiers. |
| App registrations/service principals | Config exports/IaC, permission/owner inventories, rebuild procedures. | All private keys and secrets can be read back from APIs. |
| Conditional access/identity policies | Versioned configurations, APIs, or platform tools. | Backing up the user list alone suffices to restore policies. |
| Identity governance | Workflow/config backups, approval records in source systems. | Approvals can be reconstructed solely from directory copies. |
| Audit/sign-in logs | Periodic exports per capability and retention policy. | Provider retains all logs indefinitely on customer terms. |
| Sessions/tokens | Managed via supported revoke/logout/rotation APIs. | Restoring a user object restores or invalidates all sessions properly. |

**Example with Microsoft Entra ID or similar cloud directories:** soft-delete/object restore, configuration export, and third-party backups have **varying limits and support across object types, retention windows, and services**. Build a matrix of **"what can be restored, how, what is lost, and how long it takes"** rather than calling every export a full backup.

Notably, **one-time-view secrets** generated by a platform cannot be re-exported via API. Recovering a workload requires generating new credentials, updating trusts, and deploying securely—never promising to "restore the original private key" without a protected copy.

## 8. Threat Model: Compromised Directory Backups Are IAM Incidents

Directory backups can hold information enabling attackers to **impersonate users or escalate privileges**. In AD DS, identity database backups may include password hashes and sensitive cryptographic material; in LDAP, LDIFs may contain credential/secret attributes or policies. Thus, backup is never solely an availability concern.

| Threat | Example | Control |
| --- | --- | --- |
| **Ransomware** | Attacker deletes or encrypts backups alongside production. | Immutable/offline backups, isolation, separate backup credentials, restore drills. |
| **Credential theft** | AD/LDAP backup copied off-site. | Encryption, RBAC, key management, anomalous export detection. |
| **Backup deletion** | Compromised admin or account alters retention/versions. | WORM/immutability, separation of duties, MFA, alerts. |
| **Poisoned backup** | Latest copy already includes backdoor accounts or bad group grants. | Multiple restore points, integrity/IOC checks, last known good selection. |
| **Wrong-scope restore** | Restoring a test domain into production or vice versa. | Environment separation, backup ID validation, approvals, recovery plans. |
| **Over-privileged restore** | Resurrecting Leaver accounts or revoked admin groups. | JML reconciliation from HRIS/IGA before reopening access. |
| **Lost backup keys** | Data survives, yet cannot be decrypted post-disaster. | Separate backup/recovery key procedures, controlled escrow, key access tests. |
| **Inconsistent backup** | Copying a live database mid-write produces unusable files. | Directory-aware backups, consistency checks, restore testing. |
| **Privacy exposure** | LDIF exposes emails, phone numbers, HR attributes. | Data minimization, access logs, retention, legal storage compliance. |

### 3-2-1-1-0 as an Operational Target

A commonly cited strategy is **3-2-1-1-0**: at least three copies of data, on two media/storage tiers, one off-site, one immutable or offline, and **zero undetected errors during backup/restore verification**. This is a **design principle**, not a certification that backups are safe merely by meeting counts.

When directories hold credential data, consider **whether an attacker could reuse the same privileged account to access both production and backups**. Backup administrators should sit behind separate trust boundaries, constrained actions, and dedicated approvals for restores or retention changes.

## 9. RPO, RTO, and Choosing a Backup Schedule

Two core recovery strategy metrics:

- **Recovery Point Objective (RPO):** maximum acceptable data/change loss, measured by the time gap between lost state and recovery point.
- **Recovery Time Objective (RTO):** target time to return a service/recovery scope to acceptable operational status.

For example, a directory with a 4-hour RPO target and 2-hour RTO target **does not guarantee a 4-hourly backup meets them**. Account for job runtime, backup failures, restore-point validation, DC/replica rebuild time, DNS/Kerberos dependencies, and **JML permission reconciliation time**.

### Service Prioritization and Scenarios

| Item | Design question |
| --- | --- |
| Workforce login | Without the directory, which SSO, VPN, workstations, and apps stop? |
| Directory change rate | How many Joiners, Movers, Leavers, password resets, and group updates occur per hour? |
| Replication topology | Are there DCs/LDAP replicas in other regions? Do bad changes replicate immediately? |
| Ransomware risk | Are backups independent of production domain admin rights and compromised networks? |
| Restore scope | How does single-object recovery differ from forest-wide disaster recovery? |
| Compliance/retention | What are data retention deadlines, storage locations, and expiration purge requirements? |
| Post-restore assurance | How quickly can you verify no stale accounts retain access? |

**Backup schedules must be driven by change rates, business impact, and drill results**, not a generic template number applied to every organization. When JML events occur continuously, preserve **event history or intact authoritative sources** to reapply post-backup changes.

## 10. Designing Verifiable Backup Jobs

A "successful" job requires more than a file existing on disk.

~~~mermaid
flowchart TD
    A["Schedule per RPO, policy, and target"] --> B["Verify backup permissions and source health"]
    B --> C["Run directory-aware backup / supported export"]
    C --> D["Validate manifest, components, size, checksum, catalog"]
    D --> E["Encrypt + transfer to isolated/immutable vault"]
    E --> F["Verify integrity and retention"]
    F --> G["Periodic test restores in isolated lab"]
    G --> H["Check directory, auth, and JML reconciliation"]
    H --> I{"Meets RPO/RTO and tests?"}
    I -->|Yes| J["Store evidence + monitoring"]
    I -->|No| K["Alert, investigate, fix runbook or schedule"]
~~~

A backup record might contain:

~~~yaml
backupJobId: directory-backup-prod-20261123-01
environment: production
directoryType: AD_DS
scope:
  forestRef: corp.example
  domainRef: corp.example
  domainControllerRef: dc1.corp.example
backupType: SYSTEM_STATE_SUPPORTED
startedAt: "2026-11-23T01:00:00Z"
completedAt: "2026-11-23T01:18:00Z"
status: BACKUP_COMPLETED
artifact:
  immutableStorageRef: backup-vault-immutable/entry-842
  manifestRef: manifest-842
  integrityCheck: PASSED
recoveryTest:
  lastVerifiedAt: "2026-11-20T05:00:00Z"
  result: PASSED
retentionPolicyRef: identity-critical-v3
~~~

**This is illustrative YAML**, not a schema from Windows Server Backup, OpenLDAP, or any backup product. It separates the **backup job** from the **latest restore test**. Dates and values are purely instructional.

### Information That Must Never Enter Manifests

Never store **admin passwords, decryption private keys, backup vault access tokens, or directory secrets** in logs/manifests. Record only **safe references, verification statuses, IDs, and required metadata** per data retention policy.

## 11. Protecting, Encrypting, and Controlling Access to Backup Vaults

Directory backups should be treated as **high-sensitivity assets**. Anyone permitted to download a backup could access cryptographic material and identity data inaccessible to ordinary accounts.

Layers of protection:

1. **Encrypt in transit:** protect streams from DCs/LDAP to backup proxies, vaults, and off-site locations.
2. **Encrypt at rest:** encrypt backups with keys managed outside backup data; separate decryption rights from file-listing rights.
3. **Key recovery:** maintain disaster key-recovery procedures, escrowed/protected and periodically tested.
4. **Least privilege:** backup operators get scoped read/backup rights only; delete/restore actions need separate controls.
5. **Separation of duties:** whoever edits retention or immutability locks cannot unilaterally approve deleting critical evidence.
6. **MFA/phishing-resistant authentication** for backup management consoles and elevated actions where supported.
7. **Offline/immutable copies:** backups resist deletion or encryption even if the domain is compromised.
8. **Immutable auditing:** log creates, reads, downloads, restores, deletes, policy edits, auth failures, and anomalous access.
9. **Data retention and residency:** satisfy privacy, legal timelines, and regional storage rules.
10. **Clean temporary artifacts:** after restore drills, securely purge test environments containing credentials per policy; never leave snapshots or LDIFs on shared folders.

**Backups must never depend solely on a production Domain Admin account.** In a full AD compromise, recovery access needs an independent boundary and emergency break-glass path that attackers cannot lock or delete.

## 12. Recovery Runbook: Define the Goal Before Restoring

Directory incidents vary widely: a deleted group, a failed DC, an encrypted forest, or compromised directory admin credentials. **Never use one generic restore command for every incident.**

### Step 1 — Classify the Incident

| Scenario | Recovery objective | Approaches to consider |
| --- | --- | --- |
| Single user/group deleted by mistake | Restore the specific object/relationships. | Native undelete/Recycle Bin or object-level restore where appropriate. |
| Single directory node failed | Restore availability without breaking replication. | Replace node, restore per vendor docs; use healthy replicas where suitable. |
| Replication propagated bad changes | Return data to business-authorized state. | Halt faulty sync stream, scope impact, appropriate object-level or authoritative recovery. |
| Ransomware/compromise across multiple DCs | Restore a **trustworthy environment**, not just databases. | Forest recovery plan, isolated rebuild, clean backup selection, rotate affected credentials/trusts. |
| Cloud directory deleted/misconfigured | Recover via native features or APIs within supported scope. | Determine recoverable objects, backups/exports, rebuild configs, check IAM. |
| Data corrupted by SCIM/IGA | Halt erroneous sync and return rights to desired state. | Pause risky connectors, identify events/revisions, restore, and reconcile. |

### Step 2 — Scope Impact and Timeline

Record **incident ID**, affected accounts/groups, first anomaly timestamp, **last known good**, clean backup point, RPO/RTO, and dependent systems. If compromise is suspected, correlate backups against logs/IOCs; copies taken **after attacker takeover** may contain altered objects/ACLs/secrets.

### Step 3 — Isolate and Preserve Evidence

In security incidents, prioritize isolating affected components per incident response plans: prevent old replicas/connectors from replaying bad edits, shield backups from further deletion, and preserve logs. Isolation can disrupt logins, so coordinate with **Incident Response, IAM, infrastructure, app owners, and business owners**.

### Step 4 — Choose a Vendor-Supported Restore Method

For AD DS, distinguish object restore, non-authoritative, authoritative, or forest recovery. For OpenLDAP, verify supported backend/export/import methods and service stop/start rules. For cloud directories, use evaluated native/API mechanisms. Never assume recovery finishes via **raw file copies** or importing a user CSV.

### Step 5 — Restore Inside a Controlled Environment

Test in an **isolated or recovery staging environment** whenever possible. Ensure DNS, time sync, PKI/trusts, networking, service dependencies, and recovery privileges are tightly governed. Never let freshly restored accounts reach the Internet or production APIs prematurely before access review completes.

### Step 6 — Verify and Re-Synchronize IAM State

After technical restoration, IAM must reconcile accounts, groups, and roles against **current HRIS/IGA**. Changes occurring after the backup timestamp must be analyzed and safely re-applied; Leaver accounts and revoked permissions **must never automatically reopen**.

### Step 7 — Re-Enable Services Gradually

Reopen traffic or federation/SCIM links only after evidence confirms: directory structure is sound, authentication works, sensitive privileges are reviewed, connectors cause no drift, and backup/credential protections hold intact.

## 13. AD DS Recovery: Ordering and Control Points

**AD DS restore** must follow runbooks tailored to the Windows Server version, forest/domain layout, replication model, and incident cause. For widespread outages, follow vendor **forest recovery** guidance; never run ad-hoc commands directly on production DCs.

### Before Restore

1. Validate the **System State** or directory-aware backup: timestamp, completeness, components, catalog, and decryption.
2. Verify source **domain/forest/DC**, version, backup age, and supported restore prerequisites.
3. Know which domains have healthy replicas, which are compromised, and how to isolate to avoid bad sync.
4. Prepare recovery credentials/keys and **Directory Services Restore Mode (DSRM)** procedures when required; never leave DSRM passwords in public docs.
5. Check **DNS, SYSVOL/GPO, SYSVOL replication, FSMO roles, trusts, and certificate services**.
6. If compromise is suspected, assess rotating **`krbtgt`**, privileged passwords, service account credentials, and trust secrets under specialized IR procedures.

### During and After Restore

| Check area | Objective |
| --- | --- |
| **AD database integrity** | Restored directory data is uncorrupted and services start cleanly. |
| **DNS/DC discovery** | Clients and services locate the right DCs with valid key records. |
| **Replication health** | DCs hold consistent state with no rollbacks or lingering replication errors. |
| **SYSVOL/GPO** | Policies and scripts match desired versions without replaying malicious configs. |
| **Kerberos/authentication** | Test logins pass for allowed accounts; disabled accounts are rejected. |
| **SID/object links** | Group memberships, ACLs, and app mappings still resolve to the right subjects. |
| **High privilege** | Domain Admins, Enterprise Admins, delegated ACLs, and service accounts are reviewed. |
| **Time/PKI/trusts** | Clocks, certificates, and trusts are valid for secure operation. |

**Never treat one successful admin login as complete recovery.** Test normal users, allowed service principals, disabled accounts, and critical deny policies. If applications require session/token refreshes, handle them explicitly rather than trusting AD recovery to auto-sync every SP.

### Restoring a Single Object

Restoring a group does not necessarily restore **current memberships, ACLs, or business state**. For example, a backup holds a Sales group with a member who later moved to Finance; post-restore, recalculate membership from **desired state** rather than blindly "keeping backup data."

If using AD Recycle Bin, verify it was enabled beforehand and check retention/attribute limits. If using authoritative restore, control replication and verify linked relationships accurately after DCs converge.

## 14. LDAP/OpenLDAP Recovery: Data Consistency and Topology

Restoring LDAP from LDIF or backend snapshots must address:

- **Schema:** matching objectClasses and attributeTypes available before import.
- **Config/ACLs:** read/write permissions, password policies, overlays, modules, indexes, and TLS.
- **Backend storage:** database format, filesystem permissions, directory ownership, and supported restore tools.
- **Replication:** provider/consumer, `contextCSN`, `serverID`, or equivalent model state; never blindly reconnect an old replica to the network unchecked.
- **Credentials/keys:** bind account secrets, certificate private keys, external keys/peppers omitted from LDIF must be restored separately.
- **Application mapping:** DN/suffix, `memberOf`/`member` attributes, and app-linking IDs must align.

### Sample Flow

~~~mermaid
flowchart TD
    I["Detect LDAP failure"] --> S["Isolate providers/consumers and faulty connectors"]
    S --> B["Select clean backup/LDIF + matching config/schema"]
    B --> R["Restore via supported backend procedure"]
    R --> C["Check schema, ACLs, TLS, suffix, indexes"]
    C --> P["Test LDAP bind/search, auth, and memberships"]
    P --> J["Compare desired JML against restored data"]
    J --> D{"Criteria met?"}
    D -->|No| F["Remediate drift and re-verify"]
    F --> J
    D -->|Yes| A["Restore replication and apps step-by-step"]
~~~

**Illustrative post-restore logical verification:**

~~~text
Expected:
  baseDN = dc=company,dc=example
  employeeAccount(person-4821) = ACTIVE
  employeeAccount(person-3182) = DISABLED (Leaver)
  group(finance-invoice-readers) = desiredMembersFromIGA
  bindAccount(directory-sync) = limitedServiceAccount

Verify:
  LDAP bind with approved test identity
  LDAP search by stable identifier
  Group membership readback and nesting
  Denied bind for disabled identity
  TLS certificate and server identity
  ACL/tenant restrictions on sensitive attributes
~~~

This is an **illustrative test checklist**, not real output. Separate **LDAP bind success** from **application API permissions**: many apps cache users/groups at login, so post-recovery checks must include sessions, caches, and application authorization.

## 15. Recovering Cloud Directories and Federated Configurations

For cloud directories, recovery relies on **native object restore, soft-delete, management APIs, partner backups, or versioned configuration**. AD DS System State runbooks cannot be applied across all SaaS services.

A cloud identity recovery plan should specify:

1. **Recoverability per object type**: users, groups, app registrations, service principals, role assignments, policies, devices, and conditional access.
2. **Native recovery retention and restore points**; permanently purged objects may be unrecoverable.
3. **Configs to rebuild** from tested IaC or backups/exports.
4. **One-time secrets/keys** needing regeneration and target app updates when original secrets cannot be restored.
5. **Admin emergency access** if standard admin identities are locked out; keep strictly controlled and audited.
6. **Federation trusts**: SAML metadata/signing keys, OIDC client registrations, redirect URIs, workload trusts, and certificates verified post-recovery.
7. **SCIM connectors**: controlled pause/resume, preventing duplicates and double-provisioning.
8. **Lifecycle reconciliation**: HRIS and IGA approvals determine current valid account/grant states.

**Warning on object identifiers:** A user recreated manually after losing the original record may get a **new ID**. Target apps referencing the old ID can lose mappings; worse, matching by email without source verification can mis-assign data to the wrong subject. Design approved **identity linking**, preserve old/new references, and verify rights before opening access.

## 16. Post-Restore JML Reconciliation: Preventing Resurrection of Old Access

This step belongs uniquely to IAM and cannot be skipped when a backup holds **past directory state**.

Suppose:

- 00:00: Backup taken.
- 09:00: Ngoc transfers from Sales to Finance (**Mover**).
- 13:00: Hung leaves the company (**Leaver**).
- 15:00: A connector accidentally deletes an OU.
- 16:00: Directory is restored from the 00:00 backup.

In the restored copy, Ngoc may still belong to Sales and Hung remains **ACTIVE**. Reopening SSO immediately risks restoring permissions that are no longer valid.

### How to Reconcile

| Action | Authoritative source | Required outcome |
| --- | --- | --- |
| Fetch current workforce status | HRIS/contract registry. | Hung remains Leaver; Ngoc belongs to Finance. |
| Fetch approvals/desired entitlements | IGA/RBAC/ABAC policies. | Only approved roles survive. |
| Inspect restored directory actual state | Restored DC/LDAP/cloud directory. | Detect wrongly ACTIVE accounts, old groups, excess ACLs. |
| Compute differences | Desired vs. actual. | Classify **REVOKE / KEEP / GRANT / INVESTIGATE**. |
| Risk-prioritized revocation | IdP, directory, SCIM/apps, credential managers. | Immediately block Leaver accounts and invalid privileges. |
| Grant needed rights post-error containment | IGA/connectors. | Mover gets right new access without SoD overlap. |
| Handle sessions/tokens | IdP, OAuth AS, SPs/RSs. | Old sessions and tokens carrying revoked rights unusable past SLA. |
| End-of-path verification | Resource Servers and target apps. | Effective access matches current day. |

Conceptually:

\[
\text{RevokeCandidates} = \text{ActualAfterRestore} \setminus \text{DesiredNow}
\]

\[
\text{GrantCandidates} = \text{DesiredNow} \setminus \text{ActualAfterRestore}
\]

Actual permissions can come from **multiple grant sources** (RBAC groups, direct ACLs, nested groups, ABAC), so set difference is a conceptual framework. Actions must rest on **effective permissions** and authoritative sources, rather than blindly deleting every account in an OU.

### Never Replay Events Arbitrarily

If an old Mover event arrives after a newer Leaver event, consumers could re-grant permissions. Therefore, workflows need:

- **Event IDs and revisions** to prevent duplicates/out-of-order application.
- **`EffectiveAt`** with clearly defined timezones.
- **Current state from HRIS**, not merely message arrival order.
- **Idempotent provisioning/deprovisioning** and accurate target account mappings.
- **Pause/resume connector controls** until desired state is reviewed.
- Audits of re-applied changes and post-recovery verification timestamps.

**Never re-enable all SCIM connections and dynamic group rules right after loading a backup** before knowing which direction they will sync. A faulty connector could immediately delete or recreate accounts/roles en masse.

## 17. Sessions, SSO, and Tokens After Directory Recovery

Restoring accurate directory data does not automatically resolve **login sessions created before or during the incident**.

| Component | Post-restore risk | Verification action |
| --- | --- | --- |
| **IdP sessions** | A Leaver user holds an old SSO session. | Revoke sessions/disable account per IdP capability; verify new logins fail. |
| **SP local sessions** | SaaS already issued a local cookie beforehand. | SLO/session termination if supported; verify APIs at SP. |
| **OAuth refresh tokens** | Client keeps minting new tokens despite changed user status. | Revoke grants/refresh tokens; confirm token endpoint refuses policy-violating minting. |
| **JWT access tokens** | Unexpired self-contained tokens trusted by APIs due to valid signature/exp. | Live permission checks, denylist/version/introspection, or TTL per requirements. |
| **Client credentials** | Workload holds long-lived secret/key exposed in backup. | Evaluate rotate/revoke and inspect active clients/grants. |
| **Kerberos tickets** | Pre-recovery tickets may stay valid per lifetime and policy. | Combine account/credential response, resource checks, and compromise runbooks. |
| **Cached application roles** | SP holds old groups/roles in session or cache. | Purge caches, force authorization re-evaluation, verify effective access. |

### If the Incident Involves Credential Compromise

Do not simply restore data and resume traffic. In incidents affecting **directory secrets, administrator credentials, or signing keys**, response teams must analyze which keys must rotate or be revoked. In AD DS, **`krbtgt`** is especially sensitive for Kerberos; safe post-compromise resets must follow vendor guidance while checking replication/ticket impact. Never rotate critical keys ad-hoc.

For OAuth/OIDC or SAML, compromised **client secrets, signing keys, federation trusts/certificates**, and issued sessions may all require rotation and revocation. Rotating keys on only one side fails if partners still trust old keys or old tokens remain unblocked.

## 18. Verifying Restoration: Data, Authentication, and Authorization

A passing **restore drill** must prove three layers:

1. **Data integrity:** directory objects, schemas, relationships, configs, and required data restore consistently.
2. **Authentication functionality:** valid users/services authenticate; disabled accounts or revoked credentials are denied.
3. **Authorization correctness:** groups, ACLs, roles, ABAC, and API decisions match **current** desired state, not merely backup-time state.

| Test type | Example | Expected outcome |
| --- | --- | --- |
| Backup catalog/manifest | Right backup point and expected components exist. | Intact metadata, complete sources, decryptable. |
| Directory schema/objects | Check OUs, users, groups, identifiers. | Accurate mappings, zero duplicates created. |
| Search and bind | LDAP bind/search with test principals. | Valid account works; disabled account rejected. |
| AD replication/DNS | Check DC sync, SRV records, SYSVOL. | No replication/lookup errors breaking logins. |
| Group memberships | Compare sensitive groups with desired IGA state. | No Leaver/Mover members outside approved exceptions. |
| Privileged access | Test admin/PAM/vault policies. | Revoked privileges do not resurrect. |
| IdP/SSO | OIDC/SAML login with test accounts. | Proper auth/assurance; valid token issuer/audience. |
| Accumulated OAuth tokens | Approved test flow using pre-existing tokens. | Revoked rights blocked by RS within SLA. |
| SCIM/provisioning | Controlled test user/group sync. | No duplicates; valid objects not deleted. |
| Secrets/service identities | Check allowed workloads and active secrets/trusts. | Valid services run; at-risk credentials handled. |
| Audit trail | Link HRIS events, restore, deprovisioning. | Timestamped evidence with policy versions. |

### Negative Tests Need Positive Controls

If an LDAP query fails because DNS or the server is down, that **does not prove** the account was revoked per policy. Include a **positive control** proving the service/endpoint works for a valid test principal, then test the denied action. Never misinterpret HTTP 503 or network errors as authorization denials.

**Testing must be authorized, safe, and non-destructive.** Never use a real departed employee's account to try reading sensitive HR data; use test principals/resources or reliable policy simulators instead.

## 19. Java Pseudocode: Post-Recovery Directory Reconciliation

This is **process-explanatory code**, not a runnable AD DS/LDAP recovery tool or Java API. Physical restore steps must be executed using vendor-supported runbooks and tools.

~~~java
// Pseudocode: runs AFTER technical directory restore finishes,
// and BEFORE reopening sensitive access paths per policy.
RecoveryVerificationReport reconcileAfterDirectoryRestore(
        TrustedRecoveryContext recovery) {

    recoveryPolicy.requireApprovedIncident(recovery.incidentId());
    recoveryPolicy.requireTrustedBackupManifest(recovery.backupRef());

    // Current HRIS/IGA state never comes from the stale directory backup.
    WorkforceSnapshot workforce = hrRepository.currentTrustedSnapshot();
    DesiredEntitlements desired = igaPolicy.calculateDesiredState(workforce);

    DirectorySnapshot actual = directoryReader.readRestoredState();
    RecoveryVerificationReport report =
        new RecoveryVerificationReport(recovery.incidentId());

    // Block high-risk permissions and Leaver accounts first.
    for (RevocationAction action : accessDiff.revocations(actual, desired)) {
        if (action.isHighRiskOrLeaver()) {
            connector(action.target()).revokeIdempotently(action);
            report.recordReadback(
                action,
                authorizationVerifier.verifyNoUnapprovedAccess(action)
            );
        }
    }

    // Grant new rights only after approval/SoD and effective time checks.
    for (GrantAction action : accessDiff.grants(actual, desired)) {
        approvalPolicy.assertCurrentlyAllowed(action);
        sodPolicy.assertNoProhibitedOverlap(action);
        connector(action.target()).grantIdempotently(action);
    }

    // Cover SP accounts, sessions, tokens, and out-of-directory permissions.
    report.merge(connectedAppsReconciler.verifyTargets(desired));
    report.merge(sessionAndTokenVerifier.verifyLifecycleRestrictions(workforce));
    report.merge(serviceIdentityVerifier.verifyOwnersAndTrust(workforce));

    if (report.allRequiredTargetsVerified()
            && report.hasNoUnapprovedResidualAccess()) {
        report.markReadyForControlledCutover();
    } else {
        incidentWorkflow.escalateUnverifiedTargets(report);
    }
    audit.persistMetadataWithoutSecrets(report);
    return report;
}
~~~

Conditions for real deployment:

- **Never read the restored copy as HR truth** when evaluating active employees.
- **Never grant new permissions before removing conflicting ones** under Separation of Duties.
- **Idempotency and revisions** ensure retries neither duplicate users/groups nor resurrect old access.
- **Target readback** proves removals/restores took effect; HTTP 200 is only an intermediate step.
- **Coverage gaps are never `PASS`**: SPs lacking readback APIs need alternate proof mechanisms and assigned owners.
- **Logs contain zero credentials/secrets**, even when backups are processed in recovery environments.

## 20. Practical Scenario: Accidental OU Deletion and Recovery

### Context

A company runs AD DS for workstation sign-ins and IAM groups, an IdP for SSO, and a SCIM connector syncing users/groups to a CRM app. On Monday morning, a misconfigured connector deletes objects inside an OU. Sunday night had a complete System State backup and a recently tested immutable copy.

Between backup and incident:

- **Linh (Joiner)** had their account validly activated.
- **An (Mover)** moved from Sales to Finance and must no longer export CRM data.
- **Binh (Leaver)** departed and was disabled before the OU deletion.

### Step 1 — Contain

IAM isolates the faulty connector per plan, gathers event IDs, and identifies mistakenly deleted objects. The AD team checks object recovery from **AD Recycle Bin** if enabled and suitable; only escalating to broader restore if needed. The goal is **avoiding a full forest rollback** when a lower-risk object-level recovery suffices.

### Step 2 — Select Backup and Restore Method

The recovery team verifies manifests and copy trustworthiness. They align backup time, replication health, required objects, and vendor-supported methods. If an older backup is needed, they catalog all post-backup JML events to re-apply.

### Step 3 — Restore in a Controlled Environment

The directory team executes the proper workflow, verifying data and replicas before reopening sync streams. The risky connector stays paused to avoid a second deletion. Logs and backup evidence are protected from tampering or loss.

### Step 4 — Reconcile JML Events

| Person | State in Sunday night backup | Current state | Mandatory action |
| --- | --- | --- | --- |
| Linh | Missing or inactive. | **Approved Joiner.** | Create/link account with exact ID; grant baseline rights when eligible. |
| An | Still in Sales. | **Mover to Finance.** | Remove Sales rights, grant approved Finance rights; handle CRM sessions/roles. |
| Binh | Possibly still active. | **Leaver.** | Disable, revoke sessions/tokens, deprovision apps, check all access paths. |

**Restoring directory data without applying these three adjustments leaves the system unsafe to reopen business access.**

### Step 5 — End-of-Path Verification

Valid test accounts succeed at SSO login; the Leaver account is denied; An cannot export CRM data; Linh holds exact approved groups. IAM inspects admin groups, direct ACLs, app-local permissions, SCIM mappings, service accounts, and unexpired tokens per recovery plan scope.

### Step 6 — Close Incident and Improve

Archive before/after maps, restore timestamps, readback results, actual RPO/RTO, and connector root causes. Fix connector configuration and deploy tests/canaries/approvals to prevent future bulk deletions. Close the ticket only when **all mandatory targets are `VERIFIED`** or have approved exceptions with owners and deadlines.

## 21. Directory Backup and Recovery Test Matrix

| ID | Test scenario | Expected outcome |
| --- | --- | --- |
| D01 | Back up directory under normal write traffic. | Backup finishes using supported consistency method with complete manifest. |
| D02 | Replicas are healthy, yet an admin deletes the wrong group. | Replication is not treated as backup; clean restore point or undelete exists. |
| D03 | Backup file exists, yet decryption key is lost. | Restore drill FAILS; triggers key recovery procedure. |
| D04 | Backup contains sensitive credentials; ordinary user accesses vault. | Denied; only approved actors have read/decryption rights. |
| D05 | Compromised Domain Admin tries to delete immutable backup. | Blocked by designed boundaries and policies; triggers alert. |
| D06 | Restore DC from an unsupported snapshot. | Runbook rejects methods not guaranteeing consistency/replication safety. |
| D07 | AD backup lacks required dependent SYSVOL/GPO. | Do not mark restore scope complete; fix backup plan. |
| D08 | OpenLDAP LDIF has data yet lacks schema/config. | Report missing dependencies; do not declare full recovery. |
| D09 | Cloud export has Users yet lacks app registrations or secrets. | Record coverage gap and vendor-supported rebuild plan. |
| D10 | Restore finishes, yet a Leaver user in the backup stays ACTIVE. | Flag unsafe, disable/revoke per current HRIS. |
| D11 | Mover retains old groups from backup timestamp. | Revoke old rights, verify SoD and effective access. |
| D12 | Valid Joiner appeared after backup. | Create/link via authoritative source; never merge by email alone. |
| D13 | SCIM connector replays old events post-recovery. | Block stale/duplicate events using revisions and desired state. |
| D14 | IdP disable PASSED, yet old CRM session still calls APIs. | Deprovisioning not `VERIFIED`; handle sessions/RS within SLA. |
| D15 | OAuth JWT remains unexpired carrying old roles. | RS rejects revoked permissions per designed architecture. |
| D16 | Service account still runs while owner is a Leaver. | Transfer owner, strip personal access, evaluate secret rotation. |
| D17 | Test login fails because DNS is down. | Do not conclude authorization deny; fix DNS and re-test with positive control. |
| D18 | An AD replica holds bad changes and hasn't been isolated. | Never rejoin/re-enable replication arbitrarily before verifying. |
| D19 | Recovery test leaks LDIF onto a shared folder. | Test fails; treat as data exposure and clean test environment. |
| D20 | RTO measured only to database restore, skipping SCIM/JML reconciliation. | Report incomplete metric; measure until services and access operate safely. |
| D21 | Latest backup shows signs attacker added privileged accounts. | Do not select by default; evaluate last known good and investigate. |
| D22 | Legacy app lacks permission readback API. | Record blocker/coverage gap; require owner alternate verification. |
| D23 | Restore succeeded in lab, yet not tested recently on current version. | Never assume production readiness; schedule compatibility drill. |
| D24 | Valid retention expires on backup holding sensitive identity data. | Purge via approved policy/mechanism while retaining required evidence. |

### Proving "Recoverable" Through Real Outcomes

Every test case must record **backup ID, timestamp, version, target, evidence, and actor**. Never count a completed backup job as a successful restore test. To measure real recoverability, conduct periodic **tabletop exercises**, **lab restore drills**, and, where appropriate, organization-approved cutover tests.

## 22. Auditing, Operations, and Tracking Metrics

A useful audit record for directory backups connects **backup configuration → backup copy → restore drill → JML reconciliation outcome**.

| Evidence group | Metadata to retain | Audit question |
| --- | --- | --- |
| Backup policy | Policy version, owner, targets, RPO/RTO, retention. | Who is accountable and what are the targets? |
| Backup execution | Job ID, timestamp, components, backup point, status, manifest. | When was the copy taken and from which source? |
| Storage security | Vault ref, encryption/key ref, immutability, access logs. | Who can read/delete/restore backups? |
| Restore rehearsal | Lab environment, software versions, method, duration, test cases. | Can this backup actually restore? |
| Incident recovery | Incident ID, approvals, last known good, timeline, actual RPO/RTO. | Why were that backup and method chosen? |
| Data integrity | Directory objects, schema, replication, GPO/DNS checks. | Are data and operating conditions sound? |
| JML reconciliation | HRIS revision, before/after groups/roles, readback, exceptions. | Were Leaver accounts or Mover privileges resurrected? |
| Session/token checks | IdP/SP session refs, outcomes, API access tests. | Can old permissions still be used post-restore? |
| Change management | Certificate rotations, connector restarts, trusted edits. | When was the system authorized to reconnect to production? |

KPIs:

- **Backup success rate:** percentage of jobs producing policy-compliant artifacts.
- **Restore verification success rate:** percentage of copies passing practical recovery checks.
- **RPO/RTO achieved:** targets vs. measured outcomes per incident category.
- **Age of last verified restore:** time elapsed since last successful drill.
- **Immutable/offsite coverage:** proportion of directory data/scope with independently protected copies.
- **Backup credential exposure:** anomalous backup access/decryption/download events.
- **Post-restore entitlement drift:** count of permissions diverging from desired state after recovery.
- **Residual access after recovery:** count of policy-violating accounts/roles/sessions still usable.
- **JML reconciliation latency:** time to bring all valid JML updates back to accurate state post-restore.
- **Coverage gaps:** systems/attributes/certificates unrecoverable or unverifiable with current tooling.

**Do not optimize KPIs merely by counting backups.** Having many copies you cannot decrypt, that fail to restore DNS/Kerberos, or that resurrect Leaver access is still a failed strategy.

## 23. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating multiple DCs/replicas as having backup. | Bad deletions or ransomware spread with no clean restore point. | Independent backups and periodic restore drills. |
| Copying raw live databases and assuming consistency. | Corrupt/broken restores. | Vendor-supported application-consistent methods. |
| Treating VM snapshots as a universal AD restore strategy. | Replication inconsistency/rollback risks. | AD-aware backups and supported runbooks. |
| Saving only user/group LDIFs, omitting schema/ACLs/TLS. | Restored directory fails or cannot rebuild. | Back up configs, keys, dependencies, and test restores. |
| Not separating backup admins from production privileges. | Attacker compromises domain and deletes backups too. | Separate boundaries, least privilege, immutability. |
| Encrypting backups without testing key recovery. | Unable to decrypt in disaster. | Approved key escrow and recovery tests. |
| Restoring an old snapshot and immediately opening SSO. | Resurrects departed accounts and old roles. | JML reconciliation and block risky rights before cutover. |
| Checking only user count to judge accuracy. | Groups/ACLs, IDs, policies, trusts remain broken. | Verify schemas, object mappings, effective permissions. |
| Recreating accounts by matching email. | Mis-linked identities or exposing data to wrong person. | Stable IDs/mappings and authoritative source verification. |
| Resuming SCIM connectors immediately after restore. | Re-syncs bad edits/mass deletions. | Pause, inspect event revisions, canary, controlled resume. |
| Forgetting circulating sessions/tokens. | Old access still accepted by APIs/SaaS. | Revoke/reauthorize at IdP, SPs, and RSs. |
| Exposing NTDS/LDIF backups in tickets/logs. | Exposes credentials and personal data. | Secret handling, encryption, access audits, incident response. |
| Only testing restores on a years-old version. | Runbooks incompatible with current infrastructure. | Rehearse periodically after upgrades/topology changes. |
| Measuring RTO only until database restore finishes. | RTO ignores DNS, logins, connectors, and IAM policies. | Measure service readiness and effective-access verification. |

## 24. Pre-Completion Checklist for Directory Recovery

1. **Trusted backup:** right source, right scope, still valid, no tampering indicators, decryptable.
2. **Supported method:** restore compatible with AD DS/LDAP/cloud directory, version, and topology.
3. **Complete data:** users, groups, schemas, ACLs, policies, and dependencies verified.
4. **Operational infrastructure:** DNS, replication, clocks, SYSVOL/GPO, TLS/PKI, and IdP dependencies healthy.
5. **Stable identities:** ObjectGUID/SID/subjectID/app ID mappings have zero mismatches or duplicates.
6. **Current JML sources:** HRIS, IGA approvals, and event revisions used to compute desired state.
7. **Leavers blocked:** accounts, sessions, and tokens no longer grant out-of-policy access.
8. **Movers stripped of old rights:** groups, direct grants, ACLs, and SoD verified.
9. **Joiners timely:** new users provisioned after approvals without premature activation.
10. **Workloads owned and secured:** service accounts/trusts/secrets reviewed, holding zero departed staff rights.
11. **Target apps reconciled:** SCIM/provisioning, SaaS, and APIs hold accurate rights post-cutover.
12. **Evidence and SLAs:** readback, tests, exceptions, RPO/RTO, and sign-off securely archived.

If any mandatory condition remains unmet, record status as **`IN_PROGRESS`**, **`BLOCKED`**, or **`EXCEPTION_APPROVED`** per policy; never mark **`VERIFIED`** solely because the directory service restarted.

## 25. Self-Check Questions

**Question 1.** Three domain controllers are replicating healthily. Can directory backups be skipped?

**Answer:** No. Replication improves availability yet also replicates bad edits, accidental deletions, or malicious configs. Protected, independent pre-incident restorable backups are required.

**Question 2.** Why might a successful LDIF export still fail to rebuild OpenLDAP?

**Answer:** LDIF may omit configuration, schemas, ACLs, TLS private keys, backend settings, replication state, and external dependencies. Verify scope and perform real test restores.

**Question 3.** In AD DS recovery, should you restore the whole forest by default if only one group was deleted?

**Answer:** No. Evaluate native object recovery/Recycle Bin or object-level restore first, choosing the lowest-risk supported option.

**Question 4.** What is the greatest danger of restoring yesterday's directory backup when employees left today?

**Answer:** The backup may hold departed accounts/roles as active, resurrecting revoked rights. Reconcile against current HRIS/IGA and block effective access before reopening systems.

**Question 5.** Why does rotating keys/blocking IdP login post-restore not prove all API access is revoked?

**Answer:** SP sessions, refresh tokens, unexpired JWT access tokens, and independent API keys may stay usable. Revocation/current-state checks and permission enforcement at Resource Servers are needed.

**Question 6.** Do encrypted directory backups still carry risk if Domain Admins can access the backup vault?

**Answer:** Yes. If the same compromised account or privilege can download/delete copies or retrieve decryption keys, backups lack independence. Separate admin boundaries, least privilege, immutability, and key protection.

**Question 7.** Should the RTO clock stop as soon as the LDAP service answers TCP requests?

**Answer:** Not necessarily. Business goals usually require logins, DNS, trusts, apps, groups/rights, and JML reconciliation operating acceptably. Define RTO by service readiness and required security assurance.

**Question 8.** A managed cloud directory exports a JSON list of users. Can that count as a full backup?

**Answer:** No. Exports may omit credentials, group/role relationships, policies, service principal keys, sessions, audits, and identifiers. Maintain a recoverability matrix per object type and vendor support.

**Question 9.** Post-restore, a Leaver account is disabled, yet still reads SaaS data via a local session. Can recovery close?

**Answer:** No. Handle local sessions, SaaS tokens/permissions, and verify access denial within the plan's scope/SLA.

**Question 10.** Why test both valid logins (positive control) and denied access (negative test)?

**Answer:** A connectivity/DNS/HTTP 503 failure can look like "access blocked" without proving proper authorization denial. A positive control confirms the enforcement point is operational before evaluating negative tests.

---

**Key takeaway:** **Directory backup is the capability to safely recover identities and access permissions, not merely copying data.** Replication never substitutes for restorable backups; AD DS, LDAP, and cloud directories require platform-specific methods. Post-recovery, IAM must **reconcile against current HRIS/IGA, re-disable Leavers, strip old Mover rights, inspect IdP/SSO and app sessions/tokens, audit service accounts, and record evidence**. Only when **data is consistent, authentication works, and effective access matches policy** should recovery be considered complete.
