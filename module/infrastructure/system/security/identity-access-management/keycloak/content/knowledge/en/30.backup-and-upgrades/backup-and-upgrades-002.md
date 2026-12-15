# Databases, Keys, Configurations, Themes, and Secret Material

A Keycloak backup is valuable when it enables rebuilding a properly functioning identity system: users can log in, applications can verify tokens, identity providers remain connected, and access rights are not altered unintentionally. A realm export file or a database dump alone does not prove this.

This lesson identifies the components that must be protected in a Keycloak recovery set, how to link them together, and how to verify completeness. The content applies to Keycloak as a centralized identity management platform, independent of the languages or frameworks of the applications using it.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish data in the database from deployment configuration, UI assets, and cryptographic material outside the database.
- Build a backup inventory for realms, clients, users, roles, groups, sessions, identity providers, and external dependencies.
- Explain why losing signing keys, keystore passwords, or secret manager access can render a database backup insufficient for recovery.
- Assemble the database, configuration, themes, providers, and software versions into a testable recovery set.
- Design a safe recovery testing procedure covering OIDC/SAML login, MFA, and identity integrations.

## 2. Data Model Requiring Recovery

The operational state of the system can be visualized as follows:

```mermaid
flowchart TD
    R[Keycloak Recovery Set] --> D[Database]
    R --> K[Keys and Cryptographic Material]
    R --> C[Deployment Configuration]
    R --> A[Themes, Providers, and Assets]
    R --> V[Software Version and Schema]
    R --> E[External Dependencies]
    D --> D1[Realms, clients, users, roles, groups]
    D --> D2[Authentication config and other durable data]
    K --> K1[Signing keys, TLS, truststore, HSM or KMS]
    C --> C1[Hostname, proxy, database, cache, features]
    E --> E1[LDAP, IdPs, secret manager, DNS, and ingress]
```

These branches are not independent. For example:

- The database stores a key provider's configuration, while the actual private key resides in a keystore or external key management system.
- Client configuration remains intact, while the corresponding secret used by an application was rotated after the backup timestamp.
- A realm points to a custom theme, while the recovery image only includes the default themes.
- The database was backed up after a schema upgrade, while the retained image is from the pre-upgrade version.
- LDAP configuration remains intact, while the trust certificate or LDAP bind credentials are no longer accessible.

Therefore, the unit of recovery should be an **identified recovery set**, consisting of compatible components and their verification evidence. Components do not need to be captured at the exact same millisecond; you need to establish that they can jointly recreate the desired state and have rules for handling timestamp skew.

## 3. Database: The Core, but Not the Whole Picture

### 3.1 Data Typically Requiring Protection

The database is Keycloak's primary source of durable data. Depending on the version, features, and storage model in use, the inventory scope typically includes:

| Group | Examples | Consequence if Missing or Incorrectly Restored |
|---|---|---|
| Realm | Token settings, session settings, password policies, authentication flows | Alters login behavior or validity lifetimes |
| Client | Redirect URIs, protocols, client scopes, client authentication config | Applications cannot log in or accept wrong redirect targets |
| Users | Profiles, attributes, identity links, account status | Lost accounts or restoration of stale states |
| Authorization | Realm roles, client roles, groups, role mappings | Missing grants or resurrection of revoked permissions |
| Credentials | Password hashes, MFA data, locally stored credentials | Users cannot authenticate or sensitive material exposed if backup is read |
| Integrations | Identity providers, user federation, mappers, authentication flows | External links or mapping rules become invalid |
| Keys stored in database | Data for key providers storing keys there | Unable to sign or verify according to target recovery state |
| Durable session data | Offline sessions and session types persisted per configuration | Inability to continue certain sessions or refresh tokens |
| Event data | Admin and login events if configured to persist in the database | Loss of audit evidence during the data loss window |

Do not assert that all online sessions, caches, or operational data live in the database. Session storage varies by version and deployment options. Document clearly which sessions are restored, which are lost, and which users must log in again.

Audit data may also be shipped to a separate logging platform. Keycloak's backup policy must reference that platform's retention policy; restoring the database does not recreate logs that were never stored in the database.

### 3.2 Federated User Data Does Not Necessarily Live Entirely in Keycloak

With LDAP or Active Directory, Keycloak may store only federation configurations, mappings, links, and some imported or cached information. User passwords and authoritative account status may belong to the external system.

For example, restoring Keycloak to 02:00 does not turn LDAP back to 02:00. If an employee was disabled in LDAP at 03:00, you must ensure the post-recovery system still honors the current locked state. Never treat the Keycloak database as a full copy of the directory.

For each identity source, document:

1. Which system owns the authoritative user record and credentials.
2. Which data is imported, stored locally, or read directly from external sources.
3. Whether resynchronization or controlled cache clearing is needed after recovery.
4. Which security changes must be reapplied, such as account locks and permission revocations.

### 3.3 Mandatory Characteristics of a Database Backup

A backup must be consistent according to the database management system's mechanisms. Use logical backup tools, physical backups, or snapshots supported by the DBMS, and obey the requirements of the chosen method.

A disk snapshot does not automatically equal a consistent database backup. You must know which volumes the snapshot covers, how the DBMS performs crash recovery, and which transaction log files must accompany it. Copying active database files being written using ordinary file tools can produce an unusable dataset.

If using point-in-time recovery (PITR), protect the entire dependency chain:

```text
Valid base backup
        +
Complete transaction log chain from base backup to target time
        +
Keys or credentials needed to read and decrypt the data
        =
Ability to recover to the chosen point in time
```

Keeping a base backup without transaction logs fails the commitment to recover to an arbitrary point in time. A complete log chain whose decryption key has been deleted also fails that commitment.

### 3.4 What Role Does Realm Export Play?

Realm export/import is useful for configuration migration, environment provisioning, selective configuration exchange, or certain verified recovery workflows. By default, it is not a replacement for full backups of an operational system.

Export scope depends on the method, options, and version used. Do not assume an export contains all users, credentials, keys, sessions, events, and secrets with recoverability equivalent to the database. Nor should you assume an export taken while the system continues changing is a transactionally uniform snapshot of the entire system.

You can keep exports as a supporting layer for configuration inspection or environment reconstruction, but only declare it the primary recovery method after fully proving its data coverage and acceptable limits. Protect export files as sensitive data if they contain identifying info, secrets, or security-sensitive configurations.

## 4. Keys: Distinguishing Where Config Lives from Where Keys Live

### 4.1 Token and Assertion Signing Keys

Keycloak uses cryptographic keys configured per realm to sign tokens or protocol messages. In OIDC, applications can fetch public keys from JWKS to verify signatures. In SAML, certificates and associated keys participate in trust relationships with relying parties.

Distinguish between:

- **Private keys:** material enabling signing; must be protected and recoverable per policy.
- **Public keys or public certificates:** used for verification and trust distribution; cannot recreate private keys.
- **Key identifiers and metadata:** algorithm, `kid`, usage status, priority order, or provider configuration; these help issuers and verifiers select the right key.
- **Key storage location:** database, keystore file, or external system such as an HSM or KMS, depending on design and provider.

If a key provider stores private keys in the database, proper database backup is critical to retaining them. If the provider stores only a reference to an external file or service, database backup preserves only the reference. You must have a plan to restore or maintain access to the actual material.

Do not back up public JWKS and conclude that signing keys are backed up. JWKS helps with key reconciliation and verification, but public copies do not replace private keys.

### 4.2 Signing Keys Differ from TLS Keys

These two key groups serve different trust relationships:

| Group | Purpose | Possible Locations |
|---|---|---|
| Realm signing keys | Sign tokens, assertions, or protocol messages | Database, keystore, external provider |
| HTTPS keys and certificates | Protect network connections to endpoints | Keycloak, ingress, reverse proxy, load balancer |
| Truststore or trusted CAs | Verify certificates of connected systems | Image, mounted container files, secret store, system config |
| Infrastructure encryption keys | Protect backups, volumes, or databases | KMS, HSM, platform key vault |

A deployment terminating TLS at an ingress might not store TLS keys inside the Keycloak container. When inventorying, trace to the actual TLS termination point. Do not stop at Keycloak's directory.

Certificates must also remain valid and match hostnames when used for recovery. Keeping an old certificate file does not guarantee it is still valid on drill day or incident day.

### 4.3 Key Rotation Creates History Requirements

Signing key rotation produces multiple key generations. Previously issued tokens may still require old generation public keys for verification during their remaining validity window.

Backups must retain key generations per policy, along with sufficient metadata to distinguish active signing keys from keys retained for verification. Do not keep only a file named `current-key` and overwrite it on each rotation.

When restoring an older backup, two issues can arise:

1. Newer keys created after the backup timestamp are missing from the recovery set. Tokens carrying a newer `kid` may fail verification against restored metadata.
2. Keys retired or revoked after the backup timestamp reappear in the old state.

If an incident was caused by key compromise, do not restore the compromised key and return the system to normal service. The plan must combine data recovery with incident response: rotate keys, update trust relationships, handle still-valid tokens, and refresh key caches in connected systems per their design.

### 4.4 HSMs and Key Management Services

For non-exportable keys, do not attempt to extract private keys into a standard backup file. The approach must match the key-holding system's mechanisms, such as hardware-supported secure backup, replication, key versioning, or ensuring key availability in the recovery region.

Non-private recovery metadata must be retained, such as key identifiers, endpoints, trust certificates, authentication mechanisms, required permissions, and administrators authorized to grant access. A key that still exists in an HSM—when the recovery service account lacks permission to use it—is still a recovery failure.

## 5. Configuration: Preserving Values, Sources, and Precedence

### 5.1 Configuration Exists Across Multiple Layers

No single configuration file covers every deployment. Sources commonly requiring inventory include:

- Keycloak configuration files and referenced files.
- Environment variables, startup arguments, and parameters used when preparing or building images.
- Deployment platform manifests, Helm charts, or infrastructure-as-code definitions if used.
- DNS, ingress, reverse proxy, TLS, database connection, and network configurations.
- Cluster, cache, node discovery, and session-related options.
- Feature flags, observability, logging, metrics, and health endpoints.
- Secret manager policies, KMS access permissions, and service accounts.

Realm settings and client settings are largely application data in the database. Hostnames, proxies, and many startup options belong to the deployment layer. Preserving one layer does not replace the other.

### 5.2 Effective Configuration Must Be Recoverable

A configuration file may contain the right values yet be overridden by environment variables or startup arguments. Therefore, an inventory should not simply state "backed up config file"; it must show which source wins on conflict in the actual version and launch method.

For instance, hostname settings affect issuers, redirects, and metadata trusted by applications. A successful database restore where the system starts with an internal hostname can cause applications to reject tokens due to issuer mismatch or break login redirects.

Saving a secret-redacted snapshot of effective configuration helps with reconciliation. This description aids verification; it does not replace deployable configuration sources or separately protected raw secrets.

### 5.3 Reproducible from Source or Directly Backed Up?

Configurations and assets can be divided into two categories:

| Category | Appropriate Protection | What Must Be Proven |
|---|---|---|
| Reproducible from source | Version control, retained dependencies, build pipeline | Builds still produce compatible artifacts; dependency sources remain reachable |
| Generated at runtime or kept outside code | Backups or snapshots native to the owning system | Data and access permissions can be restored in the target environment |

A Git repository is not automatically a complete backup. Registries may prune old images; dependencies may change or vanish; recovery accounts may lack read permissions to repositories. To shorten recovery time, you generally must keep pinned deployment artifacts alongside source provenance.

## 6. Themes, Providers, and Custom Assets

### 6.1 Themes Affect System Usability

Themes can include login UIs, account pages, emails, localized messages, and static assets. Losing a theme can cause broken pages, missing MFA instructions, or malformed account recovery emails.

For custom themes, retain:

- Source code or released asset bundles.
- Exact version and artifact checksum.
- How it is packaged into images or mounted at runtime.
- Realm configurations selecting which theme is used.
- External assets the theme depends on, such as fonts, images, or asset-serving domains.

Never embed credentials in themes or browser-executed code. Assets sent to browsers must be treated as user-readable. If secrets are found inside a theme, handle it as a secret exposure—not merely by encrypting the backup file.

### 6.2 Providers Can Control Authentication Logic

Custom providers can participate in authentication, event processing, user federation, or key handling. A database referencing a provider missing from the recovery image can break an authentication flow.

Retain provider artifacts, version metadata, required dependencies, and test evidence against the target Keycloak version. Never assume a provider works on a new version merely because its file copies cleanly into the new image.

When building custom images, image digests uniquely identify the exact artifact that ran. Mutable tags like `latest` are insufficient to identify a recovery set, because tags can point to different contents over time.

### 6.3 Temporary Data and Caches

You do not need to back up every file inside a container. Caches, temp files, and certain generated data can be regenerated or have separate policies. Copying an entire runtime directory can even carry stale state that should not enter a recovered cluster.

Exclusion decisions must be based on each dataset's role in the actual deployment. In particular, do not infer that all session data is disposable cache, or that everything in a data directory is mandatory production data. An embedded development database in a test environment behaves differently from an external production database.

## 7. Secret Material and Access Permissions for Recovery

### 7.1 Secret Inventory

Groups that typically need evaluation include:

| Secret or Sensitive Material | Why Needed on Recovery | Notes |
|---|---|---|
| Database credentials | Connect to the restored database | New credentials may be issued if procedures and privileges allow |
| Client secrets | Confidential client authentication | Must match the state used by applications and Keycloak |
| Identity provider secrets | Connect to external IdPs | Depends on both Keycloak and external IdP sides |
| Directory bind accounts | Read or sync LDAP/AD | Check account lockouts, network policies, and TLS |
| SMTP credentials | Send verification, password reset, and notification emails | Test in a safe channel before enabling live delivery |
| Private keys, keystores, and store passwords | Signing or decryption per design | Require both material and permission to open/use |
| KMS/HSM/secret manager credentials | Fetch secrets or use keys | Avoid circular dependency on the broken Keycloak itself |
| User credential data | Restore local authentication and MFA | Sensitive even when not plaintext passwords |
| Emergency admin accounts | Perform controlled recovery operations | Managed separately, audited, and strictly access-limited |

Depending on the secret type and provider, actual data may live in the database, runtime-mounted files, or an external secret store. Never guess storage locations solely from configuration parameter names.

Password hashes are not plaintext passwords, yet they remain vulnerable to offline password guessing if stolen. OTP seeds or MFA-related credentials must also be treated as high-security data. For WebAuthn, authenticator private keys reside on the user's device or platform per its mechanism; Keycloak backups do not back up physical authenticators.

### 7.2 Back Up Secrets or Preserve Retrievability?

Two common design patterns exist:

1. **Secrets included in an encrypted backup bundle.** Requires managing decryption keys, authorized openers, access logs, and copy lifecycles.
2. **Backups store only secret references and versions.** Requires ensuring the secret manager retains corresponding versions, has independent recoverability, and grants read permission to the recovery account.

Both patterns can be combined. What matters is testing the actual recovery operation. A secret path existing in a manifest does not prove the old value still exists or remains accessible.

Never write plaintext secrets into aggregate manifests, drill reports, tickets, or CI logs. When reconciliation is needed, use version identifiers and safe metadata. Do not paste hashes of short passwords into reports in place of secrets, as they can still aid value guessing.

### 7.3 Avoid Circular Dependencies

Example of a deadlocked circular dependency:

```text
Need to recover Keycloak
    -> must fetch database password from secret manager
    -> logging into secret manager requires Keycloak to be up
    -> cannot recover Keycloak
```

You need a tested, independent recovery access path with least-privilege permissions and auditing. Likewise, do not store the only backup and the only decryption key in the same failure zone without independent recoverability.

### 7.4 Restoring Old Secrets Can Resurrect Old Risks

Restoring the database to a point before a client secret rotation can revert Keycloak's state to the old secret while applications already use the new one. Restoring a secret manager independently to a different timestamp can cause the same mismatch.

If a secret was rotated due to suspected compromise, reverting to the old value is unacceptable. Runbooks must distinguish:

- Technical recovery to make data readable.
- Reconciliation of current security state.
- Issuing or rotating new secrets when required.
- Updating relying parties and re-verifying connections.

## 8. Assembling a Recovery Set

### 8.1 Minimum Matrix

Before scheduling backups, build a table per component:

| Component | Owner | Authoritative Data Source | Protection Mechanism | Recovery Evidence |
|---|---|---|---|---|
| Keycloak database | Data or platform team | Production database | Backups and transaction logs per policy | Successful restore, data read, and schema verification |
| Realm keys | IAM and key management team | Database or key provider | Backup or external key preservation mechanism | Signing and verification using expected keys |
| Deployment config | Platform team | Repositories and deployment system | Version control, manifests, artifacts | Startup with accurate effective configuration |
| Themes and providers | IAM engineering team | Released artifacts | Retained artifacts, source, and checksums | Pages render properly; custom flows execute |
| Integration secrets | Integration owners | Secret manager or actual store | Retained versions or reissuance procedure | Successful connections with integrated parties |
| TLS and trust | Network or security team | Ingress, PKI, keystores | Renewal, reissuance, or backup per policy | Successful HTTPS and certificate verification |
| External identity sources | Directory or IdP team | Corresponding LDAP, AD, IdPs | Each system's own policies | Successful login and attribute/state mapping |

In multi-tenant setups, document which tenant uses which realm and which shared resources they depend on. Multiple realms inside one database share a physical backup unit. Full database recoverability does not inherently provide per-tenant recovery without affecting other tenants.

### 8.2 Recovery Manifest

A manifest can accompany a backup set to link components together. The example below is an **illustrative custom schema**, not a configuration file automatically read by Keycloak:

```yaml
recovery_set_id: iam-prod-2026-11-30-0200
captured_at_utc: "2026-11-30T02:00:00Z"
environment: production

runtime:
  keycloak_version: "<exact-version>"
  image_digest: "sha256:<image-digest>"
  deployment_revision: "<deployment-revision>"
  provider_bundle: "<provider-bundle-version>"
  theme_bundle: "<theme-bundle-version>"

database:
  engine_version: "<database-engine-version>"
  backup_id: "<database-backup-id>"
  recovery_target_utc: "2026-11-30T02:00:00Z"
  transaction_log_chain: "<log-chain-reference>"

configuration:
  repository_revision: "<configuration-commit>"
  secret_references:
    - logical_name: database-credential
      version_reference: "<secret-version-reference>"
    - logical_name: realm-key-access
      version_reference: "<key-access-reference>"

integrity:
  artifact_checksums: "<checksum-manifest-reference>"
  backup_encryption_key_reference: "<encryption-key-reference>"

verification:
  last_restore_test: "<restore-test-reference>"
  owner: "<responsible-team>"
```

The manifest itself must sit under appropriate access control. Even without plaintext secrets, it can reveal infrastructure layout, system names, backup locations, and critical resource identifiers.

Placeholders must be replaced with real values in the operations management system. Checksums detect altered or corrupted artifacts; checksums do not prove data is recoverable, nor do they authenticate origin if an attacker can alter both artifacts and the checksum list. Protect manifest integrity and use platform-appropriate origin authentication.

### 8.3 Cross-Timestamp Consistency

Suppose:

```text
01:00  Save deployment configuration revision A
01:30  Rotate a client's secret
02:00  Database backup
02:15  Release a new theme
```

You cannot simply write "backed up at 02:00" and ignore the other three components. The 02:00 database requires the post-01:30 secret. The new 02:15 theme may not be needed for the 02:00 state, but the old theme artifact must still exist. Configuration A may still be valid or may lack a required change; deployment history evidence is needed.

Controlled change windows or tying backups to releases reduce ambiguity. If the system writes continuously, use the database's consistency and PITR capabilities while versioning external assets via history. You do not need to stop all services for every backup method, but never label a component set consistent without basis.

## 9. Protecting Backups Themselves

Backups concentrate high-value data: authorization configs, user data, credentials, and potentially signing keys. A stolen full backup can trigger a severe identity incident.

Controls must tie directly to actual storage systems:

- Encrypt in transit and at rest; manage decryption keys with lifecycles covering backup retention periods.
- Separate permissions for creating backups, reading contents, deleting backups, and using keys where operations allow.
- Keep copies in another failure domain, with immutability or deletion protection matching recovery requirements.
- Log access and policy changes; alert on backup failures or broken log chains.
- Limit retention per recovery needs and personal data requirements; manage drill copies and temporary export files as well.
- Test backup retrieval and decryption under conditions where production accounts, clusters, or regions are unavailable.

Never store the backup decryption key exclusively inside the database being backed up. Nor should old encryption keys be deleted while backups encrypted under them still require retention. Data retention and decryption capability retention must be designed together.

## 10. Testing Completeness Through a Restore Drill

### 10.1 Isolate the Test Environment

A restored database may contain production endpoints, client secrets, SMTP settings, webhooks, IdP links, and real data. Before starting the system, put network guardrails and configuration-adjustment plans in place for the drill environment.

For instance, block outbound emails, restrict access to third-party endpoints, use dedicated test clients and users, and prevent the drill instance from being accessed as production. Do not merely swap a logo and assume the environment is safe.

When testing production key recovery, execute within an appropriately controlled environment. For routine development or staging environments, never copy raw production signing keys, secrets, and personal data simply as a convenient way to seed test data.

### 10.2 Recommended Verification Sequence

1. **Retrieve the recovery set:** drill operators access backups, manifests, and decryption resources via approved procedures.
2. **Verify artifacts:** check checksums, runtime version, configurations, themes, and providers.
3. **Restore the database:** follow DBMS procedures, verifying target timestamp and data chain completeness.
4. **Prepare a compatible runtime:** pair the schema with the matching Keycloak version; do not casually start a newer image to open the data.
5. **Restore key and secret access:** verify references, versions, access rights, and certificate validity.
6. **Start with controlled connectivity:** inspect error logs, health, and migration state before functional testing.
7. **Execute identity flows:** login, token verification, MFA, federation, and necessary administrative workflows.
8. **Reconcile post-recovery-point security changes:** account lockouts, revoked permissions, rotated secrets, changed keys, and compromised configs.
9. **Record results and clean up test data:** document step durations, encountered errors, remaining limitations, and destruction of sensitive copies.

Schema upgrade is a separate change that must be actively controlled. Under some deployment mechanisms, running a new version can trigger database changes; an uncontrolled test can leave the drill dataset no longer reflecting pre-upgrade state. Keep recovery source backups immutable so you can restart cleanly.

### 10.3 Testing by User and Application Behavior

| Check | What It Proves | Caveats to Remember |
|---|---|---|
| OIDC login with test client | Realm, user, client, auth flow, and redirects work together | Does not prove every client works |
| Acquire and verify tokens | Issuer, metadata, `kid`, public key, and signatures are consistent | Valid signature alone does not prove token permissions are right |
| SAML login if used | Corresponding metadata and trust relationships work | Requires coordinating endpoints and certificates with relying parties |
| Role and group checks | Mappings and effective permissions for sample accounts are right | Must test both allowed and denied cases |
| MFA login | Required credentials and auth flows still work | WebAuthn also depends on physical devices or authenticators |
| Login via LDAP or IdP | Connectivity, trust, and identity mapping operate | External systems must be reachable and in appropriate states |
| Session checks per design | Identifies which refresh or offline tokens continue working | Do not assume all sessions survive recovery |
| Theme and sample email rendering | User-facing assets and messaging are complete | Real emails must be blocked or routed to test sinks |
| Emergency admin operations | Control path exists when external integrations fail | Does not replace access control and auditing |

For tokens issued before the incident, do not check only new logins. You need a clear policy: which token types remain accepted, which require re-login, and which must be revoked. Some applications verify access tokens locally; restoring or logging out in Keycloak does not automatically guarantee all old access tokens are immediately rejected by every application.

### 10.4 RPO and RTO Must Reflect the Whole Recovery Set

RPO expresses acceptable data loss in time; RTO expresses the time required to restore the service to its defined target. Both metrics must account for dependencies outside the database.

For example, a database backup satisfies a 15-minute RPO, yet a custom theme resided only on a failed host. If no source exists to rebuild the theme, UI recovery may fail every committed timeline. Similarly, a 20-minute database restore waiting 4 hours for KMS permission approval yields an actual RTO that includes those 4 hours.

Drill records should log retrieval, decryption, data restore, runtime provisioning, integration recovery, and business verification times separately. Measuring this way pinpoints bottlenecks rather than merely reporting "database restored."

## 11. Real-World Scenario

An organization operates three realms for employees, partners, and customers. The system uses an external database, a Keycloak image with custom themes, LDAP for employees, and an external IdP for a partner group. TLS terminates at the ingress, and several secrets come from a secret manager.

Initially, operations kept only daily database backups. During a drill, the database restored cleanly, yet the following failures occurred:

- The customer realm referenced a theme absent from the freshly built image.
- A partner client used a secret rotated after the secret manager snapshot.
- LDAP connectivity failed because the truststore was missing from the recovery environment.
- The operations account needed to fetch secrets had to authenticate through the very Keycloak being restored.
- The image pulled by mutable tag contained different bits than the image running at the backup timestamp.

Fixing the design means binding database backups to image digests and theme versions, retaining secret version history or a synchronized reissuance procedure, protecting truststores alongside configs, and establishing an audited independent emergency access path. Thereafter, drill all three realms and at least one flow from every identity source.

You do not need to bundle everything into a single archive file. Components may stay in dedicated systems, provided a manifest links versions, real access permissions exist, and recovery tests prove the components cooperate properly.

## 12. Common Mistakes

| Mistake | Why It Fails | Remedy |
|---|---|---|
| Exporting realm only and assuming it suffices | Data scope and consistency may fall short of full system recovery | Use proper database backups and inventory items outside the database |
| Keeping only public keys | Cannot sign using public keys | Protect private key storage or usage rights in external key services |
| Backing up only config files | Misses env vars, CLI args, secrets, and override sources | Version deployment config and document effective configuration |
| Using mutable image tags instead of immutable IDs | Unknown exact artifact launched at runtime | Pin image digests and provider/theme versions |
| Restoring DB and secrets from arbitrary timestamps | Secrets in Keycloak and relying parties fall out of sync | Maintain version linkage or synchronized rotation procedures |
| Opening production network immediately after restore | May send real notifications or resurrect old roles/secrets | Verify in an isolated environment and reconcile security state first |
| Checking checksums instead of restoring | Intact files can still lack dependencies or compatibility | Perform periodic restores and behavioral tests |
| Overlooking backup encryption keys | Backup exists but cannot be decrypted | Test key retrieval and align key lifecycles with backup retention |
| Rolling all tenants back to one point without impact analysis | Shared restore may undo changes for unaffected tenants | Design recovery units and clear data reconciliation procedures |

## 13. Applied Exercise

Select a real Keycloak deployment or a hypothetical model with two realms, one OIDC client, one SAML client, MFA, and one external identity source. Draft a design covering:

1. A table of data inside the database, external data, and the owning system for each type.
2. A list of private keys, certificates, truststores, secrets, and access permissions needed on recovery.
3. A manifest linking the backup point to runtime, configuration, themes, and providers.
4. Three changes occurring after the backup point: locking an account, rotating a client secret, and rotating a signing key. Describe how to ensure recovery does not inadvertently undo these security actions.
5. An isolated test scenario including both successful logins and rejections due to missing permissions.
6. How to measure RPO, RTO, and the criteria determining the system is ready to serve traffic again.

A satisfactory answer must explain where each dependency comes from, who has permission to fetch it, which version it pairs with, and which test proves it works. "Having a backup" is only the starting point; recoverability is proven by accurately recreating the data, trust relationships, and access behavior of the entire identity system.
