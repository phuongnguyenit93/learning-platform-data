# Migrating State Stores and Credential Data

## Why Must Service Broker Migrations Be Tightly Controlled?

A service broker stores the state of service instances, bindings, operations, idempotency keys, and mappings to provider resources. At the same time, the broker manages multiple types of credentials: credentials consumer applications receive after binding, credentials the broker uses to call providers, and authentication credentials between the platform and the broker. When switching databases, changing secret managers, rotating KMS, or changing deployment environments, all of this data must stay aligned with real resources.

A migration that copies database rows while omitting secret references can leave a binding in `BOUND` state inside the broker while applications can no longer fetch the password. Conversely, if secrets are moved while the binding ledger is lost, the broker may no longer know which `binding_id` owns a secret for unbinding or rotation. Restoring a database to a point earlier than a provider side effect can cause the broker to create duplicate resources on retry.

For `SPRING_CLOUD_SERVICE_BROKER`, migration must preserve simultaneously:

- **Identity:** `instance_id`, `binding_id`, service/plan IDs, and consumer references.
- **Lifecycle state:** instance, binding, operation, and checkpoint states.
- **Provider mapping:** provider accounts, resource IDs, job IDs, and ownership markers.
- **Idempotency:** operation IDs, request fingerprints, and provider idempotency keys.
- **Credential access:** secret references, versions, encryption metadata, and read permissions.
- **Auditability:** migration history, actors, timestamps, watermarks, and verification results.

The goal is not merely moving data to a new store. After cutover, the broker must continue processing OSB API requests and in-flight operations without losing mappings, issuing wrong credentials, creating duplicate side effects, or exposing secrets.

## Classifying Data Before Migration

Before selecting tools, build an inventory and identify which data lives in the state store, which lives in the secret manager, and which belongs to the provider.

| Data group | Examples | Appropriate store | Migration requirement |
|---|---|---|---|
| Service instance metadata | `instance_id`, service ID, plan ID, state, context, provider resource reference. | Broker database. | Preserve identity and relationships. |
| Binding metadata | `binding_id`, `instance_id`, consumer reference, binding state. | Broker database. | Preserve exact mapping to instance and provider binding. |
| Operation ledger | Operation ID, operation type, state, step, retry count, provider job ID. | Broker database. | Never lose non-terminal operations or checkpoints. |
| Idempotency metadata | Idempotency key, request fingerprint, processed result. | Broker database or dedicated idempotency store. | Keep keys stable across retries and restarts. |
| Consumer credentials | Username/password, URI, certificate, token returned in bind response. | Secret manager or encrypted secret store. | Preserve secret reference/version and consumer read access. |
| Provider credentials | API token, client certificate, service account credential. | Secret manager/KMS. | Preserve exact scope, account, and permissions of the provider adapter. |
| Broker authentication | Credentials the broker uses to authenticate requests from the platform. | Secret manager/secure configuration. | Ensure platform and broker rotate in sync. |
| Encryption metadata | Key ID, algorithm, nonce, ciphertext version. | Database metadata and KMS. | Retain key recovery or perform controlled re-encryption. |
| Audit/outbox | Migration events, unpublished events, audit history. | Database or separate durable storage. | Preserve ordering, replay safety, and traceability. |

Do not lump different credential types into one table or secret path just because they are sensitive strings. Consumer credentials follow binding lifecycles; provider credentials follow account/adapter lifecycles; broker authentication follows platform registration lifecycles. Their access permissions and rotation policies differ.

## Storage Model: Metadata in the Database, Secrets in a Secret Manager

The broker database should store metadata and references to secrets. Secret values live in a secret manager or dedicated encrypted store. Example binding ledger:

```text
service_binding
---------------
binding_id
instance_id
consumer_reference
provider_binding_id
credential_secret_ref
credential_version
binding_state
created_at
updated_at
```

`credential_secret_ref` can be an immutable path or ID in the secret manager; `credential_version` identifies the secret version the binding currently uses. Never store plaintext passwords/tokens in this table.

Provider credentials should also use references:

```text
provider_account
----------------
provider_id
account_ref
credential_secret_ref
credential_version
credential_status
updated_at
```

If the legacy system stored secrets directly in the database, classify sensitivity levels and plan a move to a secret manager or encrypted columns. Never assume copying a backup file alone is secure enough.

### Relationships That Must Be Preserved

| Relationship | Invariant |
|---|---|
| Instance → service/plan | Instance continues referencing the exact service ID and plan ID it was provisioned with. |
| Binding → instance | Every binding points to the right instance; never change `binding_id` during migration. |
| Binding → consumer | App/consumer context is never reassigned to another consumer. |
| Instance/binding → provider resource | Provider ID and account scope remain unchanged. |
| Operation → resource | In-flight operations still reference the right instance/binding. |
| Operation → idempotency key | Post-migration retries use the exact stored key. |
| Binding → secret reference/version | Consumer receives the exact verified credential version. |
| Outbox event → operation | Event replay does not create new operations or side effects. |

Never regenerate IDs just because the new database has a different sequence. IDs used by the platform and provider must be preserved; internal sequences should be adjusted after data copy to avoid collisions with new records.

## Choosing a Migration Strategy

There is no single approach suited for every scale. Choose a strategy based on data size, allowable downtime, replication capabilities, and secret store complexity.

| Strategy | Approach | Suitable when | Main risks |
|---|---|---|---|
| Offline backup/restore | Stop writes, back up, restore to new system, then cut over. | Small database or scheduled maintenance window. | Downtime; backup can fall out of sync with provider side effects if workers keep running. |
| Snapshot + change data capture (CDC) | Copy initial snapshot, then replay transaction log changes up to a watermark. | Large database requiring minimal downtime. | Requires managing ordering, schema compatibility, and lag. |
| Logical replication | Sync tables/transactions to new database prior to cutover. | Two compatible engines or same database engine. | DDL, sequences, extensions, and privileges may not replicate completely. |
| Application-level batch migration | Read/write in batches via repositories or migration jobs. | Schema transformations or secret reference moves are required. | Slower, easy to miss relationships, and requires checkpointing. |
| Re-encryption migration | Read old ciphertext, decrypt in memory, and encrypt with new key. | Changing KMS/key hierarchy or encryption format. | Old key must remain available; plaintext must never hit disk/logs. |

You can combine snapshot + CDC for the database with a separate pipeline for the secret manager. Never treat database CDC as proof that secret values were copied; secret managers maintain their own versions and ACLs.

## Preparing the Schema with Expand-Contract

If the migration also changes data structures, apply expand-contract so old and new application versions share a compatibility window.

1. **Expand:** add new tables/columns/indexes in a compatible state; do not drop old fields.
2. **Dual-read or backfill:** the new application reads old and new data under explicit rules; run checkpointed backfills.
3. **Switch writes:** switch the single writer to the new schema/secret references after data is verified.
4. **Verify:** compare record counts, foreign keys, state distributions, secret references, and operation watermarks.
5. **Contract:** drop old fields/tables only after no replicas or jobs use them and the rollback window has elapsed.

Example adding references before dropping legacy columns:

```sql
ALTER TABLE service_binding
    ADD COLUMN credential_secret_ref VARCHAR(512),
    ADD COLUMN credential_version VARCHAR(128);
```

After backfilling and switching code to references, you can mark the legacy credential column deprecated. Drop it only in a later release once verified that no readers/writers depend on it.

Flyway or Liquibase can manage schema versions in a Spring application. Migration scripts must be tested on a production-like data copy with execution duration and lock impact measured ahead of time. Avoid running destructive DDL at the same time as an application cutover unless a recovery plan exists.

## Migrating Credential Data Safely

### Never Export Secrets to CSV or Plaintext Dumps

Credential data must never be migrated by exporting tables to CSV, writing temporary files, or placing values into shell environment variables. Those locations can persist on disk, in terminal history, CI artifacts, process listings, or logs.

A secure pipeline should:

1. Authenticate read permissions at the source and write permissions at the target using a dedicated migration service identity.
2. Transmit data over TLS using official secret manager APIs/SDKs.
3. Decrypt in memory when changing encryption formats; never write plaintext to disk.
4. Encrypt immediately at the target using the new environment's KMS/key.
5. Write reference/version metadata and migration status to a ledger, never the secret value.
6. Verify using versions, metadata, or securely managed HMACs; never log plaintext for comparison.
7. Scope migration identity permissions tightly and revoke temporary permissions once complete.

If the secret manager supports replication or native migration, prefer that mechanism after verifying semantics, version history, and ACLs. Copying a secret value while ignoring versions, leases, expiry, or policies can break credentials.

### Re-Encryption When Changing KMS or Encryption Keys

If the legacy database stores ciphertext, each record may require metadata such as:

```text
encrypted_secret
----------------
secret_id
ciphertext
key_id
algorithm
nonce_or_iv
format_version
created_at
```

When rotating to a new key, an envelope encryption workflow typically runs as:

1. Read ciphertext along with `key_id` and required metadata.
2. Call KMS to decrypt the data encryption key (DEK) or decrypt the payload per current design.
3. Decrypt in memory.
4. Generate a new DEK/nonce per target policy.
5. Encrypt plaintext with the new key/DEK and store ciphertext with new metadata.
6. Verify decryption works with the target key and secret references stay accurate.
7. Retire the old key only when no ciphertexts or backups still need it.

Do not delete the old key immediately after re-encrypting the live table. Old backups, lagging replicas, or retained snapshots may still require the old key to restore. Key retirement policies must account for backup retention and disaster recovery.

### Credential Rotation vs. Credential Migration

Migration changes storage location or format, whereas rotation changes the credential accepted by the provider. The two can be coordinated, but should not be merged into an indistinguishable operation.

- **Migration:** keeps the credential value/version unchanged if safe, changing only the secret reference or encryption key.
- **Rotation:** creates a new credential on the provider, updates the secret, switches consumers, and then revokes the old credential.
- **Revocation:** invalidates an exposed or no-longer-used credential.

If rotation happens alongside migration, track per-binding state so you know which consumers have moved to the new version. Never revoke the old credential before apps have received and verified the new credential, unless a security incident requires emergency revocation.

## Preparing the State Store Migration

Before copying, build an inventory of schemas and data:

- List of tables, views, sequences, indexes, constraints, and triggers.
- Instance counts by state (`PROVISIONING`, `READY`, `DEPROVISIONING`, `FAILED`, or corresponding internal states).
- Binding counts by state.
- Count of non-terminal operations and age of the oldest operation.
- Unprocessed outbox/inbox items and dead-letter counts.
- Idempotency keys and request fingerprints still within retention.
- Provider resource mappings and account references.
- Secret references/versions along with existence/expiry status.
- Audit records and schema migration versions.

Capture a baseline before migrating to compare after copying. Do not compare only total row counts; compare counts by state, FK relationships, unique keys, and active operation sets.

Example inventory queries (illustrative table/column names):

```sql
SELECT state, COUNT(*)
FROM service_instance
GROUP BY state;

SELECT binding_state, COUNT(*)
FROM service_binding
GROUP BY binding_state;

SELECT state, COUNT(*)
FROM broker_operation
GROUP BY state;

SELECT COUNT(*) AS pending_outbox
FROM broker_outbox
WHERE published_at IS NULL;
```

Adapt queries to the application's actual schema. Never read or print secret-holding columns for inventory checks.

## Controlled Cutover

Cutover is the moment write authority moves from the old state store to the new state store. For a broker with provider side effects, coordinate API requests, workers, and schedulers together.

### Pre-Cutover Phase

1. Rehearse the migration on a data copy and measure timings.
2. Verify backup/restore for both the database and secret manager.
3. Deploy an application version compatible with the new schema if using expand-contract.
4. Confirm provider adapters, KMS, network policies, and secret access in the target environment.
5. Sync the initial snapshot and CDC/replication to near-zero lag.
6. Identify operations that can continue, operations to drain, and operations to hold.
7. Announce the maintenance window and designate cutover/rollback approvers.

### Cutover Phase

1. Enable maintenance/admission mode to block new mutating requests or throttle them per plan.
2. Stop schedulers from creating new jobs and stop old workers from claiming new messages.
3. Allow in-flight operations to finish within a timeout; unfinished operations must checkpoint and retain their idempotency keys.
4. Wait for database transactions and CDC to reach the chosen watermark.
5. Fence old writers; confirm no process can still write to the old store.
6. Sync final deltas and required sequences/constraints.
7. Switch DataSource config and secret manager endpoints to the target.
8. Start a canary writer/worker, check health, and run read-only queries.
9. Scale up workers in small batches; verify operation redelivery creates no duplicate side effects.
10. Re-open API admission by operation group after smoke tests pass.

Never allow old and new deployments to write simultaneously to two independent databases. Dual-writes without distributed transactions easily produce two divergent states. If dual-writing is necessary during transition, enforce a single primary writer, outbox/CDC, or ordered synchronization with explicit reconciliation.

### Post-Cutover

- Monitor error rates, operation latency, queue age, provider 429/5xx, and DB pools.
- Test the catalog, test provision, test bind, unbind, and deprovision in a test space.
- Verify new Secrets can be read by authorized workloads.
- Compare instance/binding/operation counts and state distributions.
- Reconcile provider resource mappings for operations around the cutover window.
- Keep the old state store read-only during the rollback window per policy.
- Delete old data only after retention expires and approval is granted.

## Handling In-Flight Operations During Migration

`IN_PROGRESS` operations carry the highest risk. Copying the database while workers are still writing checkpoints can leave the target snapshot missing the final step or receiving events out of order.

Classify before cutover:

| Operation type | Handling approach |
|---|---|
| Not started, `PENDING` state | Keep operation and outbox; replay after cutover with the same operation ID. |
| Provider job running | Preserve provider job ID; new workers continue polling the existing job. |
| Provider side effect done, broker not persisted yet | Look up by idempotency key/resource marker and persist the result; do not create anew. |
| Operation compensating | Preserve checkpoints of each compensation step; resume from unfinished step. |
| Terminal operation | Never rerun side effects on queue redelivery; only acknowledge duplicates. |
| Unknown outcome | Keep `RECONCILIATION_REQUIRED`; do not auto-retry with a new key. |

If you cannot drain all operations inside the maintenance window, capture a consistent snapshot and ensure new workers can resume from checkpoints. Never mark operations failed just to empty queues before cutover.

## Spring Configuration After Switching DataSources

Spring Boot applications typically configure DataSources via environment/configuration management. Example:

```yaml
spring:
  datasource:
    url: ${BROKER_DB_URL}
    username: ${BROKER_DB_USERNAME}
    password: ${BROKER_DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000
```

Sensitive values should be injected from a secret manager or workload identity; never commit them to `application.yml`. At cutover, update endpoints/credentials through controlled configuration sources and verify every replica receives the same config. If multiple DataSources exist (state store, audit, or outbox), list and switch each source according to dependencies.

Flyway/Liquibase schema migrations must run before a new application version depends on new columns/tables. With multiple replicas, avoid letting every Pod execute DDL simultaneously unless the migration tool/deployment is explicitly designed for it; typically run a single migration job or a controlled leader.

After the DataSource switches, verify:

- Connection pools point to the right database/cluster.
- Database TLS and certificates are valid.
- New DB user has required privileges without excessive permissions.
- Transaction isolation, timezone, collation, and extensions have not shifted unexpectedly.
- Database sequences/identities do not produce duplicate IDs.
- Query/index plans still meet latency targets.

## Moving Secret References and Access Permissions

If the target secret manager uses a different path/namespace, migrate in two phases:

1. **Copy:** copy secrets/versions to the target, preserving binding/provider metadata, and verify readability with the migration identity.
2. **Switch references:** update `credential_secret_ref` and version in the database in batches, then verify applications/workers can read them.

Never switch references before the target secret exists and workload read policies are granted. To avoid downtime, readers can temporarily understand both old and new references in a compatible release; writers emit only new references after cutover. Once all consumers/workers have transitioned, revoke old ACLs and delete old secrets per retention.

Check permissions per identity:

| Identity | Required permissions |
|---|---|
| Broker runtime | Read the exact provider credentials and binding secrets it manages. |
| Operation worker | Read secrets for the claimed operation; avoid granting read access to all tenants' secrets where scope can be narrowed. |
| Migration job | Read source and write target during migration; temporary permissions. |
| Application consumer | Read only binding secrets belonging to its own workload/namespace. |
| Operator/auditor | View metadata and audit logs; no default permission to read secret values. |

After migration, revoke temporary identities and policies. Inspect secret manager access logs to catch out-of-scope reads.

## Rollback and Roll-Forward

Rollback is not always restoring an old backup. After cutover, the broker may have processed new requests and created new provider resources. Rolling the database back to an old snapshot without carrying over new operations will lose mappings.

| Situation | Strategy |
|---|---|
| Writes not yet opened on new database | Can revert config to old store if old store is intact and watermarks align. |
| New writes occurred, no provider side effects yet | Reverse-sync or replay journal back to old store before rolling back. |
| New provider side effects occurred | Prefer roll-forward or reverse-replicating full state/operations; do not simply restore an old snapshot. |
| Secrets were re-encrypted | Retain both old and new keys through the rollback window; ensure old readers can still access needed data. |
| Credentials were rotated/revoked | Cannot simply roll back references if old credentials were revoked; requires reverse rotation or roll-forward. |
| Schema already contracted/columns dropped | Direct rollback may be impossible; requires verified reverse migration or roll-forward. |

Before migrating, define a clear point of no return. Beyond that point, prefer roll-forward via fix migrations, continued CDC, or reconciliation rather than restoring an old database and losing operations.

## Post-Migration Data Verification

Do not rely solely on a migration tool reporting success. Verify across multiple layers:

### Database Verification

- Row counts per table and state.
- Primary/unique keys, foreign keys, and constraints.
- Sequence/identity values higher than current IDs to be issued.
- Non-terminal operations, unpublished outbox items, and dead-letters.
- Timestamps, timezones, precision, and JSON payloads.
- Schema migration versions and existing indexes.

### Secret Verification

- Every reference points to an existing secret.
- Versions/expiries/leases remain valid.
- Broker runtime and worker identities can read required secrets.
- KMS decrypt/encrypt succeeds with the right keys.
- No secret values appear in logs, artifacts, unencrypted backups, or terminal history.
- Target ACLs are no broader than approved policy.

### Provider Mapping Verification

- Provider resource IDs exist in the right accounts/projects.
- Instances and bindings map to the right resources/credentials.
- In-flight operations reference the right provider job IDs.
- No duplicate resources were created from retries during cutover.
- Orphaned resources or unknown mappings are routed to the reconciliation queue.

Example reference completeness checks (illustrative SQL):

```sql
SELECT COUNT(*) AS bindings_without_secret_reference
FROM service_binding
WHERE binding_state = 'BOUND'
  AND credential_secret_ref IS NULL;

SELECT COUNT(*) AS operations_without_resource
FROM broker_operation
WHERE state IN ('IN_PROGRESS', 'RECONCILIATION_REQUIRED')
  AND resource_id IS NULL;
```

Adapt queries to the actual schema. A non-zero result does not automatically mean corrupt data; distinguish binding/operation types that do not require references and verify true domain invariants.

## Migration Testing Plan

A rehearsal should use a representative data snapshot containing `READY` instances, active bindings, in-flight operations, failed operations, and rotated secrets.

| Scenario | Expected outcome to confirm |
|---|---|
| Copy state store to new database | IDs, relationships, states, and timestamps are preserved. |
| Migrate secret references | Every active binding points to an existing secret and exact version. |
| Re-encryption with new KMS | New ciphertexts decrypt; old keys remain usable for retained backups. |
| Worker restart during cutover | Jobs resume from checkpoints; no duplicate side effects occur. |
| CDC lag or dropped event | Watermark detects the gap; cutover halts until converged. |
| Platform retries same request | Broker returns consistent results using stored idempotency records. |
| Concurrent credential rotation | Consumers switch to new secret version before old credential is revoked. |
| Rollback after provider side effect | New operations/mappings are not lost; roll-forward/replication maintains consistency. |
| Secret manager outage | Broker neither returns fake credentials nor marks bindings healthy wrongly. |
| Post-migration reconciliation | Resource/provider mappings converge; orphan candidates are classified. |

Post-cutover functional testing must include catalog, provision, bind, retrieve if advertised, unbind, update, and deprovision in a test environment. Do not check only API health or database connectivity.

## Observability During Migration

Track dedicated migration metrics:

- Total records copied, failed records, and batch checkpoints.
- CDC/replication lag and latest watermark.
- Instance/binding/operation counts by state before and after.
- Secret references migrated, failed references, and secret version mismatches.
- KMS decrypt/encrypt failures and key access denials.
- Operation queue depth, oldest message age, and worker retries.
- Provider 429/5xx responses, operation durations, and reconciliation backlogs.
- DB connection pool usage, transaction latency, and lock waits.
- OSB requests rejected while in maintenance/admission mode.

Migration logs should record batch IDs, non-sensitive record IDs, source/target references, watermarks, and error codes. Never log secret values, full ciphertexts unnecessarily, tokens, or connection strings containing passwords.

## Pre-, During-, and Post-Cutover Checklist

**Before migration**

1. Inventory all state stores, secret stores, KMS keys, and provider accounts.
2. Define RTO/RPO, downtime, rollback window, and point of no return.
3. Back up and rehearse restoring both the database and secret manager.
4. Check expand-contract and compatibility across application versions.
5. Define operation drain/freeze and worker fencing mechanisms.
6. Verify migration identity, TLS, ACLs, and KMS permissions.

**During migration**

7. Pause mutating admission as planned and drain/checkpoint operations.
8. Copy snapshot/CDC to a consistent watermark.
9. Move secrets through an encrypted pipeline without creating plaintext artifacts.
10. Preserve IDs, idempotency keys, provider mappings, and secret versions.
11. Fence old writers before enabling new writers.
12. Run canary and smoke tests before opening full traffic.

**After migration**

13. Check row counts, relationships, state distributions, outbox, and sequences.
14. Verify secrets exist, ACLs are accurate, and runtime can read them.
15. Reconcile provider resources and operations around cutover.
16. Monitor error rates, queues, provider quotas, and reconciliation.
17. Keep the old source read-only during the rollback window; do not delete prematurely.
18. Revoke migration credentials and retire old keys per backup retention.
19. Record audit logs, rehearsal outcomes, and post-migration review.

## Conclusion

Migrating a service broker's state store and credentials directly affects its ability to manage provisioned resources. Separate metadata from secret values, keep instance/binding/operation identities intact, preserve provider mappings and idempotency keys, and move secrets through a controlled encrypted pipeline. Use expand-contract, snapshot/CDC, or batch migrations appropriately; fence workers and switch writers at a consistent watermark; and after cutover verify the database, secret manager, and provider reality before restoring full traffic. With Spring Cloud Service Broker, backups can restore a database, yet only reconciliation confirms the broker still manages the actual resources accurately.
