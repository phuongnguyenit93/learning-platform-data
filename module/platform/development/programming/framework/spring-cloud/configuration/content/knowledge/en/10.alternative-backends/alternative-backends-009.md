# Evaluating Data Durability, Access Permissions, and Backups for Each Backend

Spring Cloud Config Server can read configuration from many types of storage sources. Git is the common choice when teams need commit history, reviews, and version management. However, some systems fit better with a filesystem, a relational database, or a secret management platform such as Vault and CredHub. Config Server can also combine multiple repositories to retrieve different groups of configuration.

Choosing a backend is not just choosing where to place YAML files. You must evaluate whether data is stored durably, who can read or modify it, how backups and recovery work, auditability, behavior when the backend loses connectivity, and how to verify configuration after restoration. This lesson compares common Spring Cloud Config backends against those criteria.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify commonly used Spring Cloud Config backends: Git, SVN, Native filesystem, JDBC, Vault, and CredHub.
- Distinguish data durability, availability, version history, and post-incident recoverability.
- Evaluate read/write permissions, authentication, authorization, and auditing for each backend.
- Design a backup/restore strategy suited to the storage characteristics of each backend.
- Understand the risks of combining multiple `EnvironmentRepository` instances and what happens when one backend fails.
- Select a backend based on data types, operational requirements, and platform capabilities.

## 2. Four Questions Before Choosing a Backend

### How Long Must the Data Persist?

Determine whether configuration is critical data that must be restored accurately after losing a machine, Pod, or storage volume. A Git clone on container disk can be deleted and recreated from the remote; a database or Vault storage requires its own backup procedure. Do not confuse a local cache with the authoritative data source.

### Who Can Read and Who Can Modify?

Config Server typically needs read access to configuration in order to distribute it to clients. Write access should be restricted to the team or pipeline managing configuration. For secret data, scope permissions by application identity and individual secret/path, rather than granting read access to the entire store.

### Are History and Reproducibility Required?

Git/SVN have commit history and branches/tags. JDBC can store labels or version codes, though workflows to create and protect versions must be designed explicitly. Vault KV v2 and CredHub have versioning mechanisms for their respective data, depending on configuration and platform. A plain filesystem does not inherently provide review history.

### What RPO and RTO Must Recovery Achieve?

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, usually expressed in time.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore the service or the ability to retrieve configuration.

For example, if approved configuration must not be lost after an incident, backups and a way to verify commits/versions are required. If Config Server must be back online within minutes, measure the time required to re-clone repositories, reconnect databases, or unseal/unlock Vault access in the recovery environment.

## 3. Overview of Backends

| Backend | Where Data Is Stored | Strengths | What Must Be Self-Managed |
| --- | --- | --- | --- |
| Git | Remote Git repository and local clones | Commit history, branches/tags, reviews, and clear rollback | Securing remote, credentials, repository backups, and clone synchronization |
| SVN | Subversion repository | Centralized revision history, permissions by repository/path | SVN backups, authentication, permissions, and repository operations |
| Native | Filesystem readable by Config Server | Simple, suitable for static config or mounts from another system | Volume durability, file permissions, change history, and backups |
| JDBC | Tables in a relational database | Transactions, DB access controls, DB-platform backups and recovery | Schema, versioning workflow, auditing, and change governance |
| Vault | HashiCorp Vault secret engine | Well suited for sensitive data, path-based policies, and auditing | Vault operations, seal/unseal, storage, snapshots, and replication |
| CredHub | CredHub service in a Cloud Foundry platform | Centralized credential management, ACLs, and platform integration | CredHub service operations/backups and OAuth/UAA permissions |
| Composite | Multiple repositories combined | Separates data groups by backend and reuses existing sources | Precedence order, availability, and backups of each individual source |

Composite is a way of coordinating multiple repositories, not an independent storage system. Git, SVN, Native, JDBC, Vault, and CredHub each have their own storage and backup characteristics.

## 4. Git: Strong Choice for Versioned Configuration

### Durability and History

Git stores configuration content as commits in a repository. Branches and tags help select versions; commit history identifies what changed, who changed it, and when. When Config Server uses the Git backend, it creates a local clone to read data, while the remote repository is typically the authoritative source to protect.

If the local clone is lost, Config Server can recreate it from the remote. Therefore, the most important backup protects the remote repository and the metadata needed to reproduce versions, including commits, branches, tags, and used refs. Do not rely on the clone directory inside a container as your only backup.

### Access Permissions

- Config Server should use credentials with read-only access to the required repositories.
- Only designated teams should have permission to push or merge configuration changes.
- Enable branch protection, mandatory reviews, and secret scanning checks if the Git platform supports them.
- Use TLS or SSH with verified host keys; do not embed tokens or private keys in URLs or repositories.
- Restrict repository read access because configuration can expose internal addresses, service names, or system architecture.

### Backup and Recovery

- Use the Git platform's backup/mirror mechanism or separately managed repository copies.
- Ensure copies retain all required commits and refs; check both tags and branches used for releases.
- For self-hosted Git servers, back up repository data and metadata according to the Git platform's guidelines.
- Test cloning a backup copy into a recovery environment and call Config Server endpoints with known applications, profiles, and labels.
- Document the procedure for revoking/rotating credentials if a token or SSH key is compromised.

Git fits ordinary technical configuration that needs reviews and version control. Do not store plaintext passwords, tokens, or private keys in Git simply because the repository has restricted access.

## 5. SVN: Centralized Version Control

Spring Cloud Config can use Subversion as a backend. SVN provides revision history and repository/path permission controls. This can be a reasonable choice when an organization has standardized on SVN or has change-control workflows built around it.

### Durability and History

Authoritative data resides in the SVN repository. Config Server accesses the repository to read the appropriate revision; local working copies may be created or updated by the backend. Revision history supports investigation and reverting to earlier states.

### Access Permissions

- Config Server's account should have read-only access to paths containing required configuration.
- Commit permissions should be restricted to responsible teams.
- Protect credentials, enforce TLS, and control access by repository/path.
- Review access logs and credential storage policies on the SVN platform.

### Backup and Recovery

Back up the SVN repository using the tools and procedures of your SVN system. Verify that backups can restore into a working repository preserving revision history and proper permissions. After restoration, test that Config Server can read the expected revisions or labels.

SVN can provide version control similar to Git in terms of history management, but branch/tag workflows, reviews, and CI/CD integration depend on how your team structures SVN. Do not assume Git workflows can be applied verbatim to SVN.

## 6. Native Filesystem: Simple but Requires Filesystem Governance

The Native backend reads configuration files from a filesystem accessible to Config Server. This is often convenient for test environments, small configurations, or systems that already have a secure file distribution pipeline.

Example server configuration:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo
```

Here, `native` is the Spring profile that activates the backend on Config Server. It is distinct from the profile requested by Config Clients, such as `dev` or `prod`. Files are read from `/etc/config-repo` according to the lookup rules of `NativeEnvironmentRepository`.

### Durability

Durability depends on the filesystem backing that path:

- If the directory lives in the container's writable layer, data can be lost when the container is recreated.
- If the directory is mounted from a volume, durability depends on the volume type, retention policy, and volume lifecycle.
- If files are synced from Git or another configuration management system, the authoritative source and history live in that synchronization system.

The Native backend does not automatically generate commit or review history. If version reproducibility is required, manage the source directory with Git or a file release system with clear history.

### Access Permissions

- The user running Config Server needs file read permissions and traversal permissions on parent directories.
- If Config Server only reads files, prefer read-only mounts to reduce the risk of out-of-band configuration edits.
- Deployment teams or file-sync processes need write permissions under a separate policy.
- Control read permissions on hosts and volumes; configuration files may contain internal information or secrets.

### Backup and Recovery

Back up the source directory, metadata, and directory layout. If using volumes, configure snapshots/backups via the storage platform. If using pipeline-generated files, retain the artifacts and the source versions that produced them. During recovery, verify ownership, file modes, YAML contents, mount paths, and Config Server endpoints.

The Native backend fits when simple file reading is needed and the team already manages distribution, backups, and versioning externally. It does not by itself replace Git or a secret management system.

## 7. JDBC: Storing Configuration in a Relational Database

The JDBC backend reads properties from database tables. This is an option when an organization wants to manage configuration within existing database infrastructure or needs to manipulate data using internal workflows.

Example server configuration using the JDBC backend:

```yaml
spring:
  profiles:
    active: jdbc
  datasource:
    url: jdbc:postgresql://config-db.internal:5432/configuration
    username: ${CONFIG_DB_USERNAME}
    password: ${CONFIG_DB_PASSWORD}
  cloud:
    config:
      server:
        jdbc:
          sql: SELECT KEY, VALUE FROM PROPERTIES WHERE APPLICATION=? AND PROFILE=? AND LABEL=?
```

This example illustrates connection and query configuration. You need the JDBC dependency and matching database driver, plus a schema compatible with the query and parameters passed by Config Server. Check the default/custom schema for your Spring Cloud Config version before creating tables.

### Durability

Databases offer features such as transactions, replication, backups, point-in-time recovery, and consistency guarantees depending on product and configuration. However, those capabilities only work when properly configured and operated.

If the `LABEL` column is used to distinguish versions, the team must define how labels are created, how released versions are locked, and how unauthorized edits are prevented. Having a label column alone does not automatically provide commit or review history like Git.

### Access Permissions

- Use a dedicated database account for Config Server, preferably with `SELECT` privileges only on the required tables/views.
- Use a separate account or role for pipelines/admin applications that need write access.
- Enable TLS for network database connections and use a secret manager to supply credentials.
- Restrict schema permissions, audit changes, and protect backups.
- Avoid sharing database admin accounts with Config Server.

### Backup and Recovery

Back up the database according to DB platform policy: full backups, incremental/log backups, or point-in-time recovery if supported. Backups must include the schema, data, migrations, and metadata needed to read configuration again. Test restores in an isolated environment, verify record counts, and call Config Server to verify critical applications/profiles/labels.

JDBC fits when integration with relational data workflows is needed and the team has DB operational expertise. Additional review, versioning, and auditing mechanisms must be built so configuration edits remain traceable.

## 8. Vault: Managing Secrets and Sensitive Configuration

HashiCorp Vault provides a backend for Config Server to read data from a secret engine. Vault is especially well suited for passwords, tokens, keys, and values requiring access control by path or application identity. Depending on design, Vault can also store certain sensitive configuration properties.

Basic connection configuration example:

```yaml
spring:
  profiles:
    active: vault
  cloud:
    config:
      server:
        vault:
          host: vault.internal
          port: 8200
          scheme: https
          backend: secret
          default-key: application
```

This example omits the authentication method. In real environments, use a platform-appropriate authentication method such as Kubernetes auth, AppRole, or an organization-approved identity mechanism. Do not store broad-privilege Vault tokens in Git or container images.

### Durability

Durability depends on Vault's storage backend and operational setup. If using Integrated Storage (Raft), design snapshots, replication, quorum, and recovery procedures per Vault guidelines. If using another storage backend, apply the corresponding backup/restore procedures.

With KV v2, Vault supports storing secret versions and configuring how many versions are retained. Versioning does not replace full-system backups: snapshots or storage backups and recovery tests in an isolated environment are still required.

### Access Permissions

- Use policies restricting paths and required operations; an application should only read the secrets it needs.
- Prefer machine identities and short-lived or revocable tokens.
- Enable TLS, audit devices, and monitor for anomalous access.
- Separate secret read permissions from secret write/delete permissions.
- Protect unseal/recovery keys and Vault operational procedures.

### Backup and Recovery

With Vault Raft, schedule snapshots and store them in a separate, encrypted, access-restricted location. Regularly test restore and unseal procedures and confirm that required policies/secrets still work. If using KV v2, understand version retention limits and delete/undelete behavior under the engine's configuration.

Vault fits when secret security and fine-grained authorization are central requirements. Factor Vault into Config Server's dependency architecture: if Vault is unavailable or identity authentication fails, configuration retrieval may fail.

## 9. CredHub: Credential Management in Cloud Foundry

CredHub is a credential management service used in the Cloud Foundry ecosystem. Spring Cloud Config can use the CredHub backend to retrieve credential data by name and granted permissions.

Example CredHub endpoint declaration:

```yaml
spring:
  profiles:
    active: credhub
  cloud:
    config:
      server:
        credhub:
          url: https://credhub.example.internal
```

Authentication and OAuth/UAA details must be configured according to your CredHub deployment and Cloud Foundry platform. An endpoint URL does not replace authentication; Config Server must have an appropriate identity and scopes.

### Durability

CredHub is typically operated as a platform service. Durability, replication, and backups depend on how the provider or platform team deploys its backing store. Consuming teams need to know who owns backups, retention periods, RPO/RTO, and how to request a restore.

CredHub manages credentials by name and can retain multiple versions depending on service capabilities. Verify version retention policies and recovery capabilities for the CredHub version in use; do not assume all deployments share the same policy.

### Access Permissions

- Use OAuth/UAA or a platform-supported authentication mechanism.
- Grant read access to the exact credentials for Config Server's or the application's identity depending on the chosen architecture.
- Separate credential creation/update permissions from read permissions.
- Control scopes, ACLs, and auditing per Cloud Foundry policy.
- Do not copy credentials into Git or operational documentation.

### Backup and Recovery

Clearly identify which platform team or service provider is responsible for CredHub backups. Request backup verification, retention policies, encryption details, restore testing, and recovery procedures during service outages. After restoration, verify that Config Server can authenticate and read the required credentials.

CredHub fits when a system already runs on Cloud Foundry and has a well-operated CredHub service. On other platforms, Vault or a platform-provided secret manager may be a better fit.

## 10. Composite: Combining Multiple Configuration Sources

Composite Environment Repository allows Config Server to read configuration from multiple backends. For example, general technical configuration can reside in Git while secrets come from Vault. Each backend is responsible for the data group best suited to it.

A composite configuration can be created by activating multiple backend profiles or declaring a composite repository list, depending on configuration style and Spring Cloud Config version. Example illustrating the idea:

```yaml
spring:
  profiles:
    active: git, vault
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
        vault:
          host: vault.internal
          port: 8200
          scheme: https
          backend: secret
```

This is a configuration skeleton illustrating multiple participating backends. Cross-check dependencies, authentication properties, and composite rules against the documentation for your running version.

### Durability and Availability

Composite does not replicate data from one backend into another, nor does it create a unified backup transaction. Git still needs Git backups; Vault still needs Vault snapshots/restores. If one backend is unavailable, composite requests may fail depending on error-handling configuration. Explicitly define which backends are mandatory and which may be skipped in each flow.

### Access Permissions

Each backend has its own credentials and policies. Config Server needs least-privilege read access on each source. Do not use a single broad administrative credential to access all backends. Auditing should link configuration retrieval requests to each involved data source.

### Precedence Order and Duplicate Keys

If the same key appears in multiple repositories, repository and property source ordering determines the effective value. Document which backend is the authoritative source for each group of keys and avoid unintentional duplicate keys. Do not rely on unverified default ordering in your running version.

### Backup and Recovery

Plan backups/restores independently for each backend and test scenarios where one backend is restored ahead of another. After restoration, call the Config Server API to confirm property sources merge properly without producing a half-old, half-new state.

Composite is useful when data boundaries are clear—for example, Git managing general configuration and Vault managing secrets. It increases the number of dependencies, so monitor each backend and test what happens when one source loses connectivity.

## 11. Comparing Durability, Permissions, and Backups

The following table is a starting point for design, not a default product guarantee. Actual durability depends on deployment, configuration, and operational agreements.

| Backend | Primary Basis of Durability | Recommended Access Permissions | Backups/Restores to Verify |
| --- | --- | --- | --- |
| Git | Git remote and repository hosting service | Read-only for Config Server; branch protection for writers | Mirror/backup repositories, refs, tags; test cloning and reading labels |
| SVN | Subversion repository | Read-only for Config Server; commit rights by path | Repository backups via SVN tools; test restoring revisions |
| Native | Volume/filesystem or file release system | Read-only mount for Config Server where possible | Snapshot/backup file trees and metadata; test remounting and reading YAML |
| JDBC | Database storage, transactions, and DB backups | Read-only DB role for Config Server; separate write role | Full/incremental/log backups, schemas, and point-in-time restores |
| Vault | Storage backend, Raft snapshots/replication, or equivalent storage | Path-based policies, machine identities, auditing | Encrypted snapshots/backups; test restoring, unsealing, and reading secrets |
| CredHub | CredHub service backing store and operations | OAuth/UAA scopes and per-credential ACLs | Confirm platform backup ownership; test restoring credentials and permissions |
| Composite | Each component backend individually | Separate credentials and minimal permissions per source | Back up each source and verify merged results after restore |

## 12. Do Not Confuse Replication with Backups

Replication keeps data or services running when a node fails. Backups restore a previous state when data is deleted, corrupted, or modified erroneously. Synchronous real-time replication will faithfully replicate accidental deletions or data encrypted by a security incident.

For every backend, verify:

- Where backups are stored and whether they are isolated from the source system.
- Who has permission to delete or modify backups.
- How data is encrypted in transit and at rest.
- Backup schedules and retention periods.
- Whether required metadata, schemas, policies, ACLs, and connection settings are backed up.
- Whether restoration is tested periodically.
- After restoration, how to verify Config Server returns the right application/profile/label.

A backup that has never been test-restored only proves that a backup file exists, not that the system can recover.

## 13. Enforcing Least-Privilege Permissions

Config Server usually only needs to read data to return configuration to clients. Permission grants should be separated into groups:

1. **Runtime read permissions:** Config Server's identity can read only the required repositories, database views, Vault paths, or CredHub credentials.
2. **Modification permissions:** teams or pipelines authorized to update configuration sources. These permissions need separate review and controls.
3. **Administrative permissions:** personnel managing backups, policies, credentials, storage, and service configuration. Never grant these administrative permissions to the Config Server process.
4. **Recovery permissions:** personnel authorized to access backups and execute restores, potentially requiring dual approval for sensitive data.

Beyond backend permissions, protect the Config Server API itself. If clients can request any application/profile/label, authenticate clients and restrict network/endpoint access according to your security model. Do not leave diagnostic or management endpoints unintentionally public.

## 14. Backend Selection Scenarios

### Multiple Spring Boot Services Needing Reviews and Rollbacks

Git is typically the right choice for regular configuration. Config Server uses a read-only account; changes go through pull requests, testing, and release tags/commits. Secrets are fetched from a secret manager.

### Small Systems with Static Configuration Deployed Alongside Infrastructure

The Native filesystem may suffice if files are mounted read-only, release sources are controlled, and volumes are backed up. If history or reviews are needed, manage the source files under Git or a versioned release pipeline.

### Organizations with Centralized Database Operations

JDBC can fit when teams need to store configuration in a database and already have backups, permissions, auditing, and migration workflows. Add review/versioning processes to prevent untraceable direct record edits.

### Many Secrets Requiring Per-Application Authorization

Vault fits when granular policies, auditing, secret lifecycle management, and machine identity issuance are needed. Ensure an operations team can run Vault and test snapshots/restores.

### Cloud Foundry Platforms with CredHub

CredHub can be a natural choice if the organization already operates Cloud Foundry and has credential management, ACLs, backups, and recovery processes for that service.

### Needing to Combine Regular Configuration and Secrets

Composite can combine Git with Vault or CredHub. Define key boundaries, precedence order, and handling when one source is unavailable.

## 15. Backend Evaluation Process Before Going to Production

1. **Classify data:** separate technical configuration, business data, and secrets. Choose storage sources accordingly.
2. **Identify the authoritative source:** document where data can be modified and what is merely a cache or local clone.
3. **Set RPO/RTO requirements:** agree on acceptable data loss and recovery time.
4. **Design permissions:** create a dedicated identity for Config Server with read-only, scoped policies.
5. **Design backups:** document schedules, storage locations, encryption, owners, and retention periods.
6. **Test recovery:** restore into an isolated environment and verify contents, history, permissions, and schemas/policies.
7. **Test the API:** call Config Server with critical applications, profiles, and labels; compare property sources and effective values.
8. **Test failures:** disconnect the backend, expire credentials, or wipe clones/caches to observe behavior and logs.
9. **Monitor:** track latency, authentication failures, configuration read errors, storage capacity, and backup status.
10. **Document:** record backend owners, permission provisioning, backup/restore steps, change procedures, and fallback plans.

## 16. Durability and Recoverability Verification Checklist

- [ ] Identified the backend and authoritative data source.
- [ ] Distinguished durable data from caches/local clones.
- [ ] Defined RPO and RTO for Config Server and the backend.
- [ ] Config Server uses a dedicated identity with minimal read permissions.
- [ ] Write and administrative permissions are restricted to the appropriate teams.
- [ ] Credentials and secrets are stored, issued, and rotated securely.
- [ ] Backups include both data and the metadata required to read configuration again.
- [ ] Backups are stored separately, encrypted, and access-restricted.
- [ ] Executed test restores rather than merely checking that backup files exist.
- [ ] Verified Config Server endpoints after restoration.
- [ ] For Composite, tested each backend and the merged result when one source fails.
- [ ] Assigned owners and operational documentation for each backend.

## 17. References

- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Cloud Config — Native Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/native-backend.html)
- [Spring Cloud Config — JDBC Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/jdbc-backend.html)
- [Spring Cloud Config — Vault Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/vault-backend.html)
- [Spring Cloud Config — CredHub Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/credhub-backend.html)
- [Spring Cloud Config — Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
