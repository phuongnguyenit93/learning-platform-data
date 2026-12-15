# Data to Back Up Beyond Realm Export

## Objectives and Scope

A realm export file may contain many identity configurations, but it is not a complete recovery copy of a Keycloak system. If the database is lost, the registry no longer holds the old image, the secret store is inaccessible, or the TLS private key is gone, having a JSON file does not guarantee that the login service can resume operating correctly and securely.

This opening lesson of the **Backup and Upgrades** chapter helps you:

- Distinguish between a realm export, a database backup, and a system recovery asset set.
- Inventory data, keys, secrets, configurations, and artifacts outside the export.
- Build a versioned backup set with consistent dependencies.
- Protect backups as high-value security assets.
- Define conditions for a successful restore and test critical flows.
- Address the risk of resurrecting revoked permissions, sessions, or credentials.

Examples use Keycloak as a centralized identity platform for multiple OIDC/SAML applications, with LDAP, SMTP, and external IdPs. The content applies to general security infrastructure, independent of application languages/frameworks. Specific backup methods must follow the release, database, and topology chosen by the organization.

## 1. What Does a Realm Export Cover?

### 1.1. An Export Is a Data Representation Under a Specific Mechanism

Keycloak provides export/import via the CLI and certain capabilities through the Admin Console. Their scope, sensitive data handling, and consistency conditions differ. Not every file downloaded from the UI should be called a "full realm backup."

Current documentation states that CLI export does not include user/admin events, persisted sessions, workflow state, and revoked tokens. Export consistency is not guaranteed if nodes continue modifying data; the documentation requires an appropriate shutdown procedure before running a CLI export. See [Keycloak: Importing and exporting realms](https://www.keycloak.org/server/importExport).

An export that optionally omits users is even less suitable as a complete identity backup. A partial export in the UI has a different scope and may mask sensitive values; masked strings are not credentials that can be restored.

### 1.2. Do Not Infer from Filename

To know what an artifact contains, record:

```text
Creation mechanism: CLI / Admin Console / other tool
Release and options
Selected realm/scope
Whether user data is included per procedure
Consistency conditions at creation time
Data not covered by the mechanism
Protection method and import test procedure
```

A large file or one named `full-backup.json` does not prove completeness. Nor should an export file be assumed safe to commit to Git just because some fields appear masked in the UI.

### 1.3. The Right Role for Exports

Exports can be useful for migration, configuration provisioning, or certain recovery scenarios within a verified scope. They should be placed alongside a backup/database/configuration strategy, not replace all of those parts.

If an organization selects an export/import procedure for a specific goal, it must accept and test the limitations of that goal rather than keeping the promise of preserving all sessions and history like a full restore.

## 2. A Recovery Set Requires Three Asset Groups

```mermaid
flowchart LR
    D[Durable data and required state] --> R[Recoverable system]
    A[Compatible artifacts and configuration] --> R
    K[Keys, secrets, and dependent access rights] --> R
    R --> V[Verify login, tokens, permissions, and integrations]
```

You need both the **values** and the **ability to access those values**. Having a Vault reference without read permissions is insufficient; having an encrypted backup without the decryption key is also insufficient.

Some assets can be regenerated from a managed source rather than copied as raw files. The condition is that the source exists, is accessible during an incident, and regeneration time has been measured within RTO.

## 3. Database: The Foundation of Durable State

### 3.1. Scope to Inventory

The database may contain users, clients, roles, groups, realms, configurations, provider-managed credentials/keys, session states, and other data depending on the version/features. Events exist in the corresponding store only if actually configured to persist; external listeners have their own storage.

Do not pick a few tables that look important and dump them separately as a supported backup. Schema relationships, migration metadata, and transaction consistency must be preserved using the chosen database's supported method.

The upgrade guide requires backing up the database according to the DBMS documentation; see [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

### 3.2. Consistent Database Backup Differs from Directory Copy

Use a backup/snapshot/PITR mechanism supported by the database or managed service. Determine:

- Is the backup transactionally consistent?
- Which points in time can be recovered?
- Which full backups, incrementals, or log chains are required?
- Which data/schemas, permissions, configurations, and encryption keys lie outside the artifact?
- Which engine version or compatibility conditions does restore require?

Do not directly copy live database files with ordinary file utilities and assume consistency. Do not treat a single volume snapshot as sufficient if the database method requires coordination or additional logs.

### 3.3. Do Not Apply CLI Export Rules to Every Backup Type

The requirement to stop nodes for a consistent CLI export does not mean every database backup requires shutting down Keycloak. Databases may have supported consistent online backup methods.

Choose according to engine/service documentation and test the restore. If a shutdown window is used to reach a consistent point for a specific plan, document the shutdown scope and restart procedure.

### 3.4. Replicas Do Not Replace Backups

Replicas support certain availability goals, but accidental deletions or logical corruption can be replicated. Backups/PITR address the ability to return to a known good state.

Database HA also does not replace backup deletion access controls. If the same credential can modify production and delete all backups, recovery capability can be lost in a single incident.

## 4. Sessions and State Not Covered by Export

### 4.1. Distinguish Durable State from Ephemeral State

Depending on the release and mode, user/client/offline sessions and other states may be stored in the database or a corresponding state mechanism. Data held only in memory is not automatically present in a database backup.

Document clearly:

| State | Recovery Question |
|---|---|
| Persisted SSO/user/client sessions | Does the backup cover them and do they align with post-restore policy? |
| Offline access | Do grants and client/external source data still match? |
| In-progress authentication flows | Is it acceptable for users to restart them? |
| Login failure/replay/revocation state | Where does it reside in this release/topology, and which states could a restore make stale? |
| Workflow/extension state | Is there an external data source or separate store? |

Do not promise "everyone stays logged in as before" based solely on user records remaining intact. Nor should you attempt to snapshot arbitrary caches as a general method if the architecture does not support restoring them that way.

### 4.2. Restoring Old State Has Security Implications

A backup taken before a permission revocation may still contain the old role or grant. A session terminated after the backup point may reappear in the restored state if that mechanism is covered by the backup.

Plan to reconcile security changes made after the restore point: compromised keys, rotated credentials, revoked permissions, disabled accounts, and processed privacy requests.

Logging out in Keycloak does not automatically cause every API that verifies JWTs locally to reject old tokens immediately. When emergency access revocation is needed after a restore, coordinate at the components that actually accept tokens by design, not just by changing database state.

## 5. Server Artifacts and Configuration Outside the Database

### 5.1. Keep Reproducible Versions

The recovery set must specify:

- Keycloak distribution and release.
- Approved image digest or artifact checksum.
- Build options and feature flags.
- Packaged custom components.
- Operator/CRD version if used.
- Underlying runtime environment and required compatibility conditions.

Do not store only a `latest` tag or an external download URL without a maintenance plan. If the original registry is unavailable during an incident, you must know where the artifact still resides and who has permission to retrieve it.

### 5.2. Effective Configuration Comes from Multiple Sources

The `keycloak.conf` file may not be the only source. CLI arguments, environment variables, secret sources, and platform-generated configurations can override it. See [Keycloak: Configuring Keycloak](https://www.keycloak.org/server/configuration).

Ensure these can be backed up or regenerated:

| Component | Examples |
|---|---|
| Managed files/configs | Database host, hostname, TLS paths, logging |
| Runtime arguments | Actual deployment parameters |
| Non-sensitive environment | Per-environment values and mappings |
| Secret references | Name/alias/version and resolution method |
| Build metadata | Engine/features and corresponding artifact |
| Operational policies | Supported queue, pool, cache, and topology settings |

Do not dump all environment variables containing secrets into a broadly readable "config backup" file. Separate secret values from backup set metadata.

### 5.3. Themes and Providers/Extensions

Themes, email templates, UI assets, and custom providers can affect login, MFA, and federation. A database restore does not automatically supply the files or images containing them.

Retain managed source/artifacts, checksums, dependencies, and corresponding build/deploy instructions. Having source code does not guarantee an immediate build if external dependencies disappear; depending on RTO, keep approved prebuilt artifacts.

Do not blindly copy an old provider onto a new release and assume compatible recovery. Follow the upgrade path and run real functional tests.

## 6. Keys, Certificates, and Secret Stores

### 6.1. Realm Signing Keys

Determine whether key material resides in the database, a file provider, an external store, or a key management device. Do not assume any export contains all private keys or every required reference.

If keys are stored externally, plan to restore **the ability to use the keys** via that source's mechanism. For non-exportable keys, do not attempt to extract them against policy; rely on provider-supported backup/HA/recovery and authorized permissions.

Restoring a realm while losing the appropriate keys can break verification/login, tokens/cookies, or established trusts. Replacing a key with a new pair is a trust rotation/recovery decision, not a zero-impact file swap.

### 6.2. Server TLS, Client TLS, and Trust Material

Must retain or be able to reissue:

- Certificates/private keys at the proxy or Keycloak listener.
- Client certificates/private keys for mTLS if applicable.
- CA/truststores matching the database, LDAP, IdPs, or peers.
- Hostname/SAN configuration and TLS termination point.
- Renewal mechanism, validity period, and CA/keystore access permissions.

Public certificates can be reissued in some designs, but that process must fit within RTO and be tested. Do not assume old private keys remain safe if an incident involves potential compromise.

### 6.3. Passwords and Client Secrets Outside Realm Export

Examples of credentials to inventory:

| Credential | Source to Reconcile on Restore |
|---|---|
| Database account | Database and current credential issuer/store |
| LDAP bind | Directory account and actual permissions |
| SMTP | Mail service / sending account |
| OIDC IdP client secret | Client registration at the external IdP |
| Extension secrets | Target system and corresponding provider |
| Registry/backup access | IAM and artifact/backup repositories |

A `${vault...}` reference in configuration is not a backup of the value. A Kubernetes Secret restored from last week may contain a credential that the source revoked yesterday.

Do not retain every secret version indefinitely just for convenient rollback. Define which versions to retain based on objectives, protect them, and never automatically resurrect compromised/revoked credentials.

### 6.4. Avoid Circular Dependencies During Recovery

If operators must log in through the broken Keycloak itself to retrieve backups or secrets, the procedure has a circular dependency. If the backup decryption key resides only inside the lost cluster, the backup cannot be decrypted.

Design appropriate independent emergency permissions, key sources, and access paths that are scoped and audited. Test them in drills instead of merely writing "contact admin."

## 7. Infrastructure and External Data Sources

### 7.1. What Must Be Reproducible

```text
DNS and public/private hostnames
Load balancer, ingress, proxy routes, and TLS mode
NetworkPolicy/firewall/egress and administrative paths
Namespaces, service accounts, RBAC, and secret distribution
Resources, replicas, placement, health checks, and drain behavior
Database endpoint, HA/failover, and backup policy
Monitoring, alert routing, and audit channels
```

If infrastructure is managed as code, retain revisions, backend state/locks, and source access permissions. Having the repository while losing deployment state or credentials can significantly increase recovery time.

With the Kubernetes Operator, retain CRs/CRDs/versions and external resources owned by the workflow. Do not assume having an Operator automatically means database backups exist or every Secret is backed up.

### 7.2. External LDAP/IdPs Do Not Live Wholly Inside Keycloak

Keycloak may hold configurations and local representations, but source accounts, source credentials, mappers, or states at an IdP/LDAP belong to another system.

Coordinate backups/recovery and recovery order according to each party's authority. Do not use the Keycloak database to overwrite an entire directory, and do not assume source accounts can be fully reconstructed from local copies.

### 7.3. Applications and Logs/SIEM

Portals/APIs may hold sessions, business profiles, client credentials, and claim copies. SIEMs/event listeners have their own data. Keycloak database backups do not cover them.

Determine how tightly synchronized recovery must be to avoid mismatched subject/tenant mappings or broken trust. Do not restore an old identity system and open traffic without evaluating applications that hold newer state.

## 8. Creating a Consistent Backup Set

### 8.1. Metadata Manifest Without Real Secrets

Example illustrating intent, not a specific backup tool schema:

```yaml
backupSetId: learning-identity-set-042
keycloak:
  release: "<pinned-release>"
  imageDigestRef: "<approved-artifact>"
  configurationRevision: "<configuration-revision>"
  realmExportRef: "<export-if-any>"
database:
  engineVersionRef: "<verified-version>"
  recoverablePointRef: "<recovery-point-or-log-chain>"
  backupArtifactRef: "<backup-artifact-reference>"
externalDependencies:
  secretVersionInventoryRef: "<protected-metadata>"
  keyProviderRecoveryRef: "<key-recovery-plan>"
  infrastructureRevision: "<infrastructure-revision>"
validation:
  lastRestoreDrillRef: "<drill-report>"
```

Store only safe references/metadata appropriate for read permissions. Backup locations, accounts, or topology details can also be sensitive and require restricted viewing.

### 8.2. Sources Do Not Need Identical Timestamps, but Relationships Must Be Explainable

Databases, configurations, and secrets can have different lifecycles. What must be proven is that the recovery set is compatible and sufficient to operate properly at the chosen recovery point.

Example:

1. A DB backup at 10:00 captures the IdP/client configuration at that point.
2. The external IdP rotates the client secret at 10:10 and revokes the old one.
3. System outage occurs at 10:20.

Restoring the 10:00 DB does not make the old credential valid again at the IdP. The procedure must supply the current/newly issued secret matching the registration and verify it, rather than blindly restoring all old files.

### 8.3. Recoverable Point Differs from Job Completion Time

A job finishing at 11:55 might produce an artifact representing data as of 11:30. RPO must be based on the effective recovery point and log chain continuity, not just the timestamp when a new file was written.

RTO must include acquiring permissions/keys, downloading artifacts, restoring, provisioning infrastructure, supplying secrets, testing, and opening traffic. Database restore time alone is not the time until the identity service functions properly again.

## 9. Protecting Backups as High-Privilege Access Sources

### 9.1. Secrets and Personal Data

Backups may contain authentication data, keys, roles, identity links, and personal information. Granting read access to backups can expose data far beyond a masked Admin Console screen.

Apply appropriate encryption, least privilege, auditing, retention, and disposal of temporary copies. Protect both metadata and decryption keys. Do not place the sole copy in the same failure domain as production and call it a disaster recovery plan.

### 9.2. Prevent Simultaneous Loss or Modification of All Copies

Evaluate separating backup write/delete permissions from routine operational permissions. Use immutability/append-only protections, independent copies, or equivalent controls per requirements; select and test according to the actual storage system.

Checksums detect tampering/transmission errors within their scope. A checksum stored alongside the artifact that anyone can modify does not prove a trustworthy source. Maintain metadata sources or artifact authentication suited to the threat model.

### 9.3. Backups in Drills Are Not Ordinary Staging Data

Restoring production into a broadly accessible environment can expose real credentials and data, even if cleaned up afterward. Drill environments require isolation, access control, and safeguards against unintended calls to real systems.

Disable/reroute test emails, restrict egress, and distinguish issuers/hostnames during drills. Never accidentally send password reset emails or write to production LDAP from a restore used for testing.

## 10. Restore Drill: Proving Functionality and Permissions

### 10.1. Before Opening the Service

1. Select the backup set and confirm integrity/decryption capability.
2. Provision a compatible environment/DB per the runbook.
3. Supply artifacts, configurations, and secret dependencies within scope.
4. Check schema/version and all related state sources.
5. Reconcile security/privacy decisions made after the backup point.
6. Test flows and permissions before shifting traffic per procedure.

Do not rely on process startup or green health checks as the sole criterion.

### 10.2. Verification Matrix

| Test | What Must Be Proven |
|---|---|
| Endpoint access | DNS/proxy/TLS/hostname are correct; no weak path used |
| Local login | Credentials and representative flows work |
| MFA/recovery if used | Required methods and data are properly restored |
| OIDC token/refresh | Client, secret, issuer, audience, and session policy match |
| SAML if used | Metadata, keys/trust, and protocol correlation are correct |
| Role/group/tenant | Permissions are accurate; cross-tenant access is denied |
| External LDAP/IdP | Mappings/links/credentials match the current source |
| SMTP | Sends only to test targets in drills; flows work |
| Session/offline access | Behavior matches accepted goals; no promises beyond scope |
| Logs/events | Planned sources are accessible per policy |
| New node/failover | Configuration and secrets do not depend on one old node |
| Revoked permissions / processed accounts | Not unintentionally resurrected after restore |

Use prepared test accounts, and do not record tokens/OTPs/private keys in reports. When real data is used in a drill, access procedures must be properly scoped and protected.

### 10.3. Measure and Improve the Runbook

Record duration per phase, manual intervention points, unavailable dependencies, and errors. Update RTO/RPO from observed results rather than keeping only target estimates.

Retest whenever the database, Keycloak release, providers, secret sources, or backup architecture change. An old restore drill does not automatically cover subsequent changes.

## 11. Pre-Upgrade Backups and Rollback Plans

### 11.1. Keep Both Installation and Database Compatible

The upgrade guide requires preserving installation/configuration/themes and backing up the database. Post-upgrade schemas may no longer be compatible with the old server; Keycloak does not provide a generic schema rollback where swapping the image back suffices. See [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

Therefore, a rollback plan must consider artifacts, configuration, data, and secrets together. Allow rolling updates only when the specific version path is supported.

### 11.2. Returning to an Old Point Can Lose New Changes

Pre-upgrade backups do not contain changes made afterward. These may include new users, changed passwords, revoked roles, or rotated external credentials.

When choosing to restore, assess data loss and security impacts, coordinate with external systems, and reconcile critical changes. Do not re-enter sensitive changes from unverified data.

### 11.3. Never Reopen Compromised Material

If an incident was caused by a leaked private key or credential, a backup containing that value does not make it safe again. Generate new material, revoke trust/credentials where needed, and update relying parties per plan.

If restoring due to an intrusion, selecting a clean point, clean artifacts, and clean access rights must be part of incident response. Do not merely bring the service back quickly while leaving the intrusion path open.

## 12. Applied Exercise

A team saves a daily realm JSON and a weekly database snapshot. When the cluster is lost, they discover:

- The JSON is a partial export from the Admin Console.
- The registry no longer has the image containing custom themes/providers.
- The realm uses Vault references, but secret-reading permissions were not rebuilt.
- The TLS private key was inside a lost cluster Secret.
- The database snapshot was taken before an admin account had its privileges revoked.
- An external IdP rotated its client secret after the snapshot.

**Task:** Identify the missing assets and the recovery plan additions needed.

**Analysis Guide:**

1. Determine the scope of the JSON and do not use a partial export instead of a full backup. The database snapshot must be checked for consistency/restorability.
2. Retain custom artifacts or source buildable within RTO, along with release/digest/build metadata.
3. Restore the secret source, workload identity/RBAC, and resolver/mappings—not just reference strings.
4. Restore or reissue TLS with the proper private key/hostname per policy, and test fresh handshakes.
5. Reconcile revoked permissions before opening access, along with affected sessions/tokens per architecture.
6. Supply current/newly generated IdP credentials matching registration; do not reuse a secret revoked by the source.
7. Drill login, MFA, tokens, tenant permissions, federation, and new nodes; measure total time until the service functions properly.

Minimum inventory template:

```text
Data or asset:
Owner and storage location:
Supported backup/regeneration mechanism:
Artifact/version/recovery point:
Dependent keys/permissions/secrets:
Consistency conditions and limitations:
Retention, encryption, and delete/read permissions:
Restore method and dependency order:
Functional/security verification criteria:
Last drill date, duration, and owner:
```

An adequate backup set must restore the **state**, **software/configuration**, and **trust relationships** of the identity system. A realm export is a useful artifact in that set; completeness is only proven when dependencies outside it also have recovery sources and a restore drill meets defined targets.