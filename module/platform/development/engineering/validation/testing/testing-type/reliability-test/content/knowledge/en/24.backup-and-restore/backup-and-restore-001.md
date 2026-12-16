# Identifying Data, Configuration, and Keys Required for Recovery

## Learning Objectives

After completing this lesson, learners will be able to:

- Build a complete inventory of data, configuration, metadata, and secrets required to recover a service.
- Distinguish reproducible data from data that must be backed up, as well as data copies from the information needed to decrypt and use those copies.
- Identify the encryption keys, certificates, credentials, and access permissions required during the recovery procedure.
- Sequence the recovery order across infrastructure, identity, keys, data, configuration, and applications.
- Design completeness checks for the recovery package and conduct restore drills against RTO/RPO.
- Protect backups and secrets throughout storage, transit, and recovery.

## 1. Successful Recovery Requires More Than a Data Copy

A backup may exist and be readable, yet still be insufficient to bring a service back into operation. The data may be encrypted with a key that is no longer accessible; the database may lack transaction logs to recover to the required point in time; the application may be missing endpoint configuration; or the recovery account may lack permissions to access storage, KMS, or the target infrastructure.

Therefore, recoverability must be treated as a set of interconnected dependencies. A service typically needs at least:

1. **Data:** databases, object/file storage, messages or events that must be retained, business data, and metadata.
2. **Configuration:** application version, schema, runtime parameters, network, DNS, policy, topology, and dependency configuration.
3. **Keys and identity:** decryption keys, KMS permissions, certificates, credentials, service accounts, and required access rights.
4. **Infrastructure and tooling:** compute, storage, network, images/packages, IaC, backup catalog, and compatible restore tools.
5. **Evidence and procedures:** manifests, backup timestamps, checksums, recovery order, owners, test results, and runbooks.

Missing a single component in the chain can halt the entire procedure. For example, a database backup may be intact yet impossible to decrypt because the key encryption key (KEK) was deleted; or the data may be restored while the application fails to start due to missing certificates and dependency connection configuration.

## 2. Starting from the Service's Recovery Requirements

Before building the inventory, identify the service to be recovered and the minimum required outcome. The scope is not merely "getting the server running again," but ensuring critical business flows can complete accurately.

Define the following:

- **Service boundary:** which components belong to the service and which are shared dependencies.
- **Critical user journeys:** which operations must work first and which can recover later.
- **RTO (Recovery Time Objective):** the target time to restore the service to the committed serving state.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as a time interval of data.
- **Recovery scope:** restoring a single table, a database, a region, a cluster, or the entire service.
- **Consistency requirement:** the level of consistency required across databases, object storage, brokers, and dependent systems.
- **Recovery authority:** who is permitted to trigger a restore, access keys, and approve operations that affect data.

RTO and RPO must be tied to a concrete measurement point. The RTO end marker should be when critical business flows operate correctly, not when a VM or pod has just started. RPO should be verified using timestamps and transactions/events acknowledged before the incident, then reconciled against the restored data.

## 3. Inventorying Data Required for Recovery

### 3.1 Core Business Data

List the data sources that make up the state users or dependent systems rely on:

| Data Group | Examples | Questions to Answer |
| --- | --- | --- |
| Transactional databases | Orders, payments, accounts, inventory, workflow state | At what level is it backed up? Is point-in-time recovery (PITR) required? |
| Object/file storage | User files, documents, images, exports, attachments | Are versioning, retention, and object inventory enabled? |
| Messages and events | Queues, topics, event logs, dead-letter queues | Can they be replayed from source? Which offsets/checkpoints must be saved? |
| Search/index | Search indexes, materialized views, distributed caches | Can they be rebuilt from primary sources or must they be backed up? |
| Metadata | Schemas, migration versions, sequences, ownership, mappings | Is metadata required to read data properly after restore? |
| Identity data | Users, roles, groups, service accounts, policies | Can it be resynced from the identity provider or must it be restored separately? |
| Operational data | Job schedules, checkpoints, cursors, watermarks | Up to what point must it be restored to avoid skips or duplicate processing? |

For each source, record the owner, location, size, rate of change, backup policy, frequency, retention, encryption, dependencies, and post-restore verification method.

### 3.2 Distinguishing Source Data from Reproducible Data

Not all data needs to be backed up in the same way. A search index can be rebuilt from a database, whereas a transaction ledger or user files may have no alternative source. Classification helps choose the right strategy:

- **Authoritative data:** the authoritative source of truth; must be protected and recovered according to RPO.
- **Derived data:** data that can be regenerated from primary sources; requires recording the logic version, checkpoints, and regeneration procedure.
- **Ephemeral data:** caches or temporary data that can be recreated; requires assessing the impact of loss and warm-up time.
- **Operational state:** offsets, cursors, checkpoints, job state; may not be user data, but affects correctness when resuming processing.

Do not assume a data type is reproducible merely because it is labeled a cache or index. Verify the regeneration source, rebuild time, consistency, and whether that source remains intact after the same incident.

### 3.3 Transaction Logs and Recovery Points

A full backup usually serves as a baseline point. To recover to a more recent point in time, a database may require transaction logs, write-ahead logs (WAL), binlogs, or archive logs starting from that baseline. If a log segment is missing or metadata linking the proper order is absent, PITR may not be possible.

The backup inventory must record:

- Backup ID, backup type, and start/end timestamps.
- Database/system ID, schema version, and source identifier.
- Backup consistency point or checkpoint.
- WAL/binlog/archive log range required for recovery.
- Log application order and the permitted PITR end timestamp.
- Checksum, size, upload status, and storage location.

If a service writes concurrently to multiple systems, such as a database and object storage, define how to establish a consistent recovery point across them. Independent snapshots at two different timestamps may create references to non-existent objects or objects no longer referenced by the database.

### 3.4 Data Whose Relationships Must Be Preserved

Record relationships such as:

- Database rows referencing object keys or file versions.
- Orders/payments/events sharing the same transaction ID or correlation ID.
- Message offsets corresponding to checkpoints in the database.
- User/tenant IDs bound to policies and encryption contexts.
- Schema versions compatible with application versions capable of reading the data.

After a restore, do not validate each source solely in isolation. Reconcile cross-source relationships and verify business invariants—for instance, ensuring no order references a missing file, no event was processed without updating its checkpoint, and no transaction was duplicated.

## 4. Inventorying Configuration and Software Required for Recovery

Data can only be used by the application if the target environment has a compatible configuration. Critical configuration must be version-controlled, retrievable, and have a reproducible procedure.

| Configuration Group | Content to Store or Regenerate | Risk If Missing |
| --- | --- | --- |
| Application release | Image digest, package version, source revision, runtime version | Newer version cannot read older schemas or data. |
| Database | Engine/version, extensions, parameter groups, schema migrations, collation, timezone | Incompatible restore or queries returning different results. |
| Network | VPC/VNet, subnets, routes, firewall/security groups, private endpoints | Application cannot connect to storage, databases, or KMS. |
| DNS and service discovery | Zones, records, resolvers, endpoints, TTL, and failover methods | Clients continue hitting old addresses or fail to locate dependencies. |
| Compute/container | Clusters, namespaces, deployments, resource requests/limits, autoscaling | Workloads fail to start or lack capacity. |
| Storage | Buckets, volumes, mounts, lifecycle, versioning, replication | Data unavailable or improperly overwritten. |
| IAM/policy | Roles, permissions, trust relationships, service identities | Restore process lacks permission to read backups or use keys. |
| Observability | Log routing, metrics, alerts, dashboards, trace exporters | Unable to verify the service after recovery. |
| Scheduler/integration | Crons, webhooks, queue subscriptions, endpoints, and feature flags | Jobs run twice, are missed, or call the wrong system. |

Prefer storing configuration as versioned code or artifacts, such as Infrastructure as Code, deployment manifests, and migration scripts. Record provider/module versions and the order of application. For configuration that cannot be fully regenerated from code, explicitly document the backup copy location and owner.

Do not place secrets directly into repositories or backup manifests. Manifests should contain the reference name, version, or resource identifier of the secret, along with instructions to retrieve it from the secret manager once the recovery identity is ready.

## 5. Identifying Required Keys, Certificates, and Secrets

### 5.1 Why Keys Are Part of Recoverability

An encrypted backup is useful only as long as the organization retains the ability to decrypt it. Keys may be managed by a KMS/HSM, secret manager, or a dedicated key management system. If the KMS resides in the same failure domain as the backup data, a regional or account outage may render both the backup and the keys inaccessible.

The key inventory must specify the key type, purpose, owner, management location, key ID/version, status, rotation policy, usage permissions, and recovery procedure. Do not record plaintext secret key values in documentation, logs, or manifest files.

### 5.2 Commonly Required Keys and Secrets

| Type | Purpose | What to Prepare for Restore |
| --- | --- | --- |
| Data encryption key (DEK) | Encrypts specific data or backups | Identify which KEK wraps the DEK and what metadata/context is needed for decryption. |
| Key encryption key (KEK) / KMS key | Encrypts or decrypts DEKs | Key ID, version, region/account, policy, key state, and required decrypt permissions. |
| Database credential | Allows applications or restore tools to connect to databases | Secret reference, rotation/version, and authorized identities. |
| Storage credential | Reads/writes backups, snapshots, or objects | Role/policy, bucket/container, endpoint, and required permissions. |
| TLS certificate/private key | Authenticates and encrypts connections | Certificate chain, private key reference, trust store, and expiration date. |
| Signing key | Signs tokens, artifacts, or messages | Key version, corresponding public key, and compatibility handling for old tokens/data. |
| API key/service token | Connects to external services | Secret reference, scope, expiry, rotation, and re-issuance procedure. |
| Recovery/break-glass credential | Recovers when the identity provider or secret manager fails | Emergency access procedure, dual control, auditing, and independent secure storage. |

Some systems use envelope encryption: data is encrypted with a DEK, and the DEK is encrypted with a KEK in KMS. During restore, the ciphertext, encrypted DEK, key identifier, encryption context, and permission to call the decrypt operation are all needed. Having only the data file and KMS key name is insufficient if the key is disabled, scheduled for deletion, or its policy denies access to the recovery principal.

### 5.3 Restoring Key Access

Check the following scenarios:

- Is the KMS or HSM still accessible from the recovery region/account?
- Is the key replicated or covered by an officially supported disaster recovery plan?
- Are older key versions still active to decrypt backups created prior to rotation?
- Does the restore principal have decrypt permission for the exact key and encryption context?
- If the primary identity provider fails, can the break-glass identity obtain the minimum required permissions?
- Do two independent people or roles approve sensitive operations according to policy?
- Are alerts and audit logs enabled for key usage during the restore process?

Do not arbitrarily export or copy private keys/KMS key material as a "spare." Use backup, replication, escrow, or recovery mechanisms supported by the provider and security policy. If offline key copies exist, enforce access controls, encryption, separation of duties, and accessibility testing per approved procedures.

### 5.4 Certificates and Trust Chains

Expired certificates or missing CA chains can prevent a restored service from connecting to dependencies. Record the certificate reference, issuer/CA, subject/SAN, validity period, trust store location, and re-issuance procedure. Private keys must be protected as high-value secrets; manifests should only store identifiers or versions.

It is not always necessary to restore the exact old certificate if a new certificate can be issued following standard procedures. What must be ensured is that applications, clients, proxies, and dependencies trust the new chain, DNS/SAN matches the endpoint, and integrations can mutually authenticate.

## 6. Recovery Manifest: An Auditable Bill of Materials

A recovery manifest consolidates the information operators need to know what to retrieve, from where, which version, which keys it depends on, and how to verify it. The manifest contains no secret values.

Abbreviated example structure:

```yaml
recovery_manifest:
  service: order-service
  environment: production
  manifest_version: 3
  recovery_objectives:
    rto_minutes: 60
    rpo_minutes: 5
  application:
    image_digest: "sha256:<image-digest>"
    config_revision: "<config-revision>"
  data_sources:
    - name: orders-db
      type: database
      backup_id: "<backup-id>"
      consistency_point: "<timestamp-or-log-position>"
      transaction_logs: "<log-range-or-catalog-reference>"
      encryption_key_ref: "kms://<account>/<region>/<key-id>#<version>"
    - name: order-attachments
      type: object-storage
      backup_id: "<backup-id>"
      versioning: enabled
      encryption_key_ref: "kms://<account>/<region>/<key-id>#<version>"
  dependencies:
    - identity-provider
    - kms
    - private-dns
    - secrets-manager
  secret_references:
    - name: orders-db-restore-credential
      version: "<secret-version>"
    - name: service-tls-certificate
      version: "<certificate-version>"
  validation:
    checksum: required
    database_integrity_check: required
    business_reconciliation: required
```

The values in the example are illustrative only. Use your organization's actual schema and identifiers. Do not place plaintext passwords, tokens, private keys, or DEKs in the manifest. The manifest should also include the owner, creation timestamp, metadata source, and integrity verification method.

### 6.1 Checking Manifest Completeness

A manifest can be checked automatically or manually against these questions:

1. Does every critical data source have a backup ID and consistency point?
2. Are sufficient transaction logs or checkpoints available to meet RPO?
3. Does every encrypted backup reference a key/version that is still decryptable?
4. Do secret references have clear versions and owners?
5. Are compatible application images, schema migrations, and configurations available?
6. Are infrastructure, networking, DNS, IAM, and storage ready to provision the target environment?
7. Are a runbook, restore sequence, and validation criteria in place?
8. Are the manifest and backup catalog accessible when the primary system is down?

If any reference becomes invalid, flag a blocker and resolve it before real recovery is needed. Do not wait until an incident occurs to discover that a key version was deleted or that the backup catalog resides inside an unreachable system.

## 7. Recovery Order and Dependencies

Recovery generally requires a specific sequence so later components can use earlier ones. A reference flow:

```text
Recovery access and emergency permissions
              |
              v
       Network / DNS / IAM
              |
              v
       KMS / HSM / secrets
              |
              v
    Storage and backup catalog
              |
              v
  Database / object / event data
              |
              v
 Schema, migrations, and app configuration
              |
              v
      Deploy application / workers
              |
              v
  Business validation and open traffic
```

The actual sequence may vary depending on architecture. For example, the identity provider might be an external service that remains operational; some data might need restoration before full network policies are applied; or KMS might need access via an independent endpoint. Build a dependency graph for the specific service instead of mechanically applying a template diagram.

Key points to decide upfront:

- Must DNS or private endpoints be restored before reading backups?
- Does KMS reside in the same affected account or region?
- Can a recovery principal be created when the primary IAM is down?
- Which schemas, extensions, or parameter groups does the database restore require?
- Can the application start in read-only or maintenance mode during reconciliation?
- When are consumers allowed to process new messages to avoid reading data before the database is ready?
- How will traffic be switched and concurrent writes to both the old and recovered sources prevented?

## 8. Verifying Consistency and Usability After Restore

A backup with valid checksums may still fail to meet business requirements. Multiple verification layers are needed:

| Verification Layer | Examples | Evidence |
| --- | --- | --- |
| File/object integrity | Files are readable; size and checksums match. | Hashes, catalog, and restore log results. |
| Database integrity | Database opens, structure and indexes are valid, logs applied properly. | Integrity check, migration state, transaction/log position. |
| Configuration integrity | Endpoints, policies, schemas, and config versions are correct. | Config revision, IaC plan/apply record, smoke test. |
| Cryptographic access | Backup can be decrypted using the expected key version. | KMS audit events, decrypt test on test data. |
| Application behavior | Critical business flows complete accurately. | Synthetic transactions, API assertions, logs/traces. |
| Cross-system consistency | Databases, objects, events, and checkpoints reference each other properly. | Reconciliation report, duplicate/missing record counts. |

Reconciliation should check record counts, total amounts or logical checksums, ID/time ranges, foreign keys, object references, transaction statuses, and event offsets. Choose assertions based on business logic; comparing row counts alone can miss cases where counts match while contents differ.

If restoring into a new environment, keep the environment isolated until verification finishes. Prevent workers from sending emails, charging payments, calling real webhooks, or emitting events to production systems while validating the recovered instance. Use a sandbox or block side effects per the runbook.

## 9. Running Restore Drills to Prove Data and Configuration Completeness

A successful backup job only proves that the copying mechanism executed as configured. Only a restore drill proves the organization can use backups, keys, configuration, and tooling to recover.

A drill can follow these steps:

1. **Select a scenario:** loss of a database, loss of object storage, regional outage, or PITR to a specific timestamp.
2. **Select the recovery point:** obtain the corresponding backup ID, transaction log range, and recovery manifest.
3. **Verify permissions:** check recovery identity, KMS access, secret references, and auditing.
4. **Create an isolated environment:** provision networking, storage, databases, and compute using versioned configuration.
5. **Restore data:** apply full/incremental backups and logs in proper order; record duration and errors.
6. **Restore configuration and applications:** use compatible image/config revisions; run migrations as planned.
7. **Verify integrity:** checksums, database integrity, object references, events/checkpoints, and decryption keys.
8. **Run business tests:** execute critical flows in safe mode; verify results and side effects.
9. **Measure RTO/RPO:** define start/end markers based on serving conditions; reconcile transactions acknowledged before the incident against the restored data point.
10. **Record gaps and improve:** document missing components, missing permissions, inaccessible keys, target overruns, and remediation owners.

To avoid false optimism, rehearse under conditions close to the scenario being protected against: do not rely on cached data or credentials lingering in production, do not use an individual with special privileges absent from real procedures, and do not skip permission provisioning or decryption steps.

## 10. Example: Recovering an Order Service After a Regional Outage

Suppose an order service uses a KMS-encrypted database, object storage for attachments, a broker for events, and runs in Kubernetes. After a regional outage, it must be recovered in another region.

**Items to prepare:**

- Database backups, WAL/binlogs, and consistency points to meet RPO.
- Object storage backups/versions and mappings between object keys and database records.
- Event retention, offsets or checkpoints, and a safe replay method.
- Image digests, schema migrations, runtime configuration, and deployment manifests.
- Networking, private DNS, database/storage endpoints, and IAM roles for the new environment.
- KMS key references/versions along with decrypt permissions in the recovery region.
- Secret references for the database, broker, and TLS certificates; re-issuance procedures if old secrets are no longer valid.
- An independent recovery identity and runbook to access the backup catalog when the primary identity provider fails.

**Verification sequence:**

1. Use the recovery identity to access the target environment and backup catalog.
2. Provision the networking, IAM, and endpoints required to access KMS/storage.
3. Verify the key is available and the principal can decrypt a test artifact.
4. Restore the database and apply logs up to the selected point; restore objects at the corresponding version.
5. Restore broker/event checkpoints according to the defined replay strategy.
6. Deploy the application with the exact image/config revision; verify connections and certificates.
7. Keep workers or external side effects in safe mode; reconcile orders, payments, attachments, and events.
8. Run synthetic checkout/read flows, then open traffic as planned.

If the database restore succeeds but KMS is unreachable, RTO will be extended even though the backup is intact. If the database and object storage are restored to incompatible timestamps, records may reference missing files. If the broker replays from the wrong offset, events may be lost or processed twice. These cases must be tested as part of the drill rather than checking individual service status alone.

## 11. Protecting Backups, Keys, and Recovery Documentation

Backups often concentrate high-value data and must therefore be protected like production data. Keys and credentials can be even more sensitive than the backups themselves because they enable decryption or system access.

Key principles:

- Encrypt backups in transit and at rest; verify actual encryption mechanisms rather than relying solely on configuration labels.
- Separate permissions for creating backups, deleting backups, managing keys, and performing restores according to least privilege.
- Use retention locks, immutability, or isolated copies per policy to reduce risks of accidental deletion/modification or ransomware.
- Keep backups and key access in independent failure domains when required by DR needs.
- Monitor key rotation, disabling, and deletion schedules; do not delete old key versions while backups still depend on them.
- Audit backup reads, decryptions, restores, policy changes, and break-glass identity usage.
- Never put passwords, tokens, private keys, or secret contents into Markdown, tickets, logs, or manifests.
- Set retention limits and secure destruction procedures for temporary restore artifacts.

Recoverability does not mean every secret must remain unchanged forever. New credentials or certificates can be issued after an incident if replacement procedures are tested and all dependent components can update. What must be proven is that the recovery identity can execute the necessary steps within the target timeframe.

## 12. Common Omissions

| Omission | Consequence | Prevention |
| --- | --- | --- |
| Backing up only the database | Loss of related objects, events, config, or workflow state. | Maintain a dependency inventory and run cross-system reconciliation. |
| Not retaining required WAL/binlogs | Unable to perform PITR to the desired point or RPO exceeded. | Check retention, upload gaps, and the restore chain. |
| Encrypted backup missing key reference/version | Unable to decrypt the backup. | Store key metadata, test decrypt permissions, and drill with older versions. |
| KMS in the same failure domain | Loss of both data and decryption capability during a regional outage. | Design key access and DR mechanisms independently per policy. |
| No recovery identity | Unable to access backups when the primary identity provider fails. | Prepare controlled, audited, and rehearsed break-glass access. |
| Not saving image/config/schema versions | Application incompatible with restored data. | Version artifacts and check compatibility prior to restore. |
| Restoring individual systems to different timestamps | Inconsistent cross-references. | Select a consistency point and reconcile interconnected data. |
| Checking only that the backup job succeeded | Unknown whether restore actually works. | Run periodic restore drills, measure RTO/RPO, and log gaps. |
| Manifest contains plaintext secrets | Increases exposure risk for credentials and keys. | Store only secret references/versions; use a secret manager and least privilege. |

## 13. Recovery Package Validation Checklist

- [ ] Service boundary, critical business flows, RTO, and RPO are defined.
- [ ] Databases, objects, events, metadata, checkpoints, and identity data are inventoried.
- [ ] Authoritative, derived, ephemeral, and operational state are classified.
- [ ] Backups include consistency points, required transaction logs/checkpoints, and checksums.
- [ ] Image versions, schema migrations, runtime configuration, IaC, networking, and DNS are available.
- [ ] KMS/HSM key references/versions, encryption context, and required decrypt permissions are in place.
- [ ] Secret/certificate references, trust chains, and re-issuance procedures (when needed) are documented.
- [ ] Controlled recovery/break-glass identities exist and can access the backup catalog.
- [ ] Recovery sequence and dependency graph are documented in the runbook.
- [ ] File integrity, database integrity, cryptographic access, and business reconciliation checks exist.
- [ ] Restore drills have been executed in an isolated environment with actual RTO/RPO measured.
- [ ] No plaintext secret values are stored in manifests or documentation.

## Conclusion

Recovering a service requires coordinated preparation of data, transaction logs, metadata, configuration, application versions, infrastructure, identities, and decryption keys. A recovery manifest links each artifact to its recovery point, key version, secret reference, and verification steps. Restore drills must prove that backups can be accessed and decrypted, a compatible environment built, data restored consistently, and business flows completed within committed RTO/RPO targets.
