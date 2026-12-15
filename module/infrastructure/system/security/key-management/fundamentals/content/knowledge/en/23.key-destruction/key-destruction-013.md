# Data Deletion and Key Destruction

In the **Key destruction** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains the relationship between data deletion and cryptographic key destruction. Deleting a record or file from an application UI does not necessarily eliminate all copies of the data. Destroying a key also does not necessarily render data inaccessible if plaintext, key copies, or an alternative decryption path remain. A complete deletion workflow must identify the data to delete, its copies and dependencies, appropriate deletion methods, and verification evidence.

## 1. What Is Data Deletion?

**Data deletion** is the process of removing data from storage and processing scope per policy, business requirements, or legal obligations. Scope may include primary data copies, replicas, metadata, caches, search indexes, logs containing data, exports, backups, and data held by subprocessors.

The goal of data deletion depends on requirements:

- Remove data from query results or application interfaces.
- Prevent applications from continuing to read, update, or share the data.
- Eliminate data copies from storage and processing systems.
- Render encrypted data undecryptable by destroying all required keys.
- Sanitize or destroy storage media when assurance requires data to be unrecoverable from the device.

These goals may require different operations. Deleting a record from a database is often only logical deletion. Data may persist in transaction logs, snapshots, replicas, backups, indexes, or storage devices until cleanup mechanisms complete.

## 2. What Is Key Destruction?

**Key destruction** is the process of eliminating key material and any recoverable copies of it, rendering the key incapable of being used for its original cryptographic purpose. Keys can be destroyed via KMS deletion mechanisms, object deletion or zeroization in an HSM, removing exports and backups, or destroying storage media per appropriate procedures.

Key destruction is a vital measure in managing encrypted data. If ciphertext persists while no key required to decrypt it remains, the data can become inaccessible through the designed cryptographic mechanisms. However, this holds only when no plaintext copies, key copies, derived keys, or alternative decryption paths remain.

A key can exist in many places: KMS/HSM, application memory, exports, backups, replicas, escrow, caches, or other systems. Destroying a key object in one place does not prove all copies have been eliminated.

## 3. Distinguishing Deletion Concepts

The terms below frequently appear in data deletion workflows but offer different levels of assurance:

| Concept | Description | Outcome to verify |
|---|---|---|
| Logical deletion | Marks a record or object as deleted, hiding it from applications or excluding it from normal queries | Applications no longer display or access it via normal flows; physical storage copies may persist |
| Physical deletion | Removes data from specific storage regions per system capabilities | Data is removed from locations and copies within the operation's scope |
| Media sanitization | Processes storage media so data on it cannot be recovered at the chosen assurance level | Sanitization result matches device type and applicable standard/policy |
| Cryptographic erasure | Destroys the key required to decrypt encrypted data | No key or path remains capable of decrypting data within the defined scope |
| Key destruction | Eliminates key material and recoverable copies of the key | The key cannot be recovered or reused within the managed scope |

Logical deletion may be the first step to block immediate access, but it is rarely sufficient for full deletion requirements. Physical deletion and media sanitization depend on storage technology. Crypto-erasure leverages key management to render encrypted data undecryptable, but is effective only when the encryption architecture and copy management meet necessary conditions.

## 4. Relationship Between Data Deletion and Key Destruction

Data deletion and key destruction are related processes with different scopes. Data deletion addresses data and its copies; key destruction addresses the secrets enabling access to or decryption of data.

| Scenario | Data deletion | Key destruction | Outcome |
|---|---|---|---|
| Deleting a plaintext record | Must delete the record and its copies | Irrelevant if data is not protected by a dedicated key | Record may persist in logs, backups, or other systems |
| Deleting ciphertext, keeping key | Remove ciphertext and copies per policy | Key may be retained as it is used for other data | Deleted data may be gone from primary store, but key remains active |
| Retaining ciphertext, destroying sole key | Ciphertext still exists | Destroy key and all recovery paths | Can achieve crypto-erasure if no plaintext or other decryption paths remain |
| Deleting ciphertext and destroying key | Handle both data and key | Destroy all recoverable key copies | Provides higher assurance if copies and dependencies are addressed |
| Destroying a shared KEK | Ciphertext may remain | Destroying one KEK can affect many DEKs | May cause loss of access outside the intended deletion scope |

Not every data deletion request requires destroying a shared key. If a KEK protects thousands of DEKs, destroying the KEK to delete one record can destroy access to other records. Key architecture must align key scope with the data scope to be deleted.

## 5. How Does Cryptographic Erasure Work?

**Cryptographic erasure (crypto-erasure)** renders encrypted data inaccessible by eliminating the key required to decrypt it. This approach is particularly useful when data is replicated across many devices or storage locations where physically deleting each copy can be difficult or time-consuming.

In envelope encryption, an application generates a DEK to encrypt data. A KEK in KMS/HSM wraps the DEK into a wrapped DEK. Data is stored as ciphertext alongside the wrapped DEK and metadata referencing the KEK.

```mermaid
flowchart TD
    A[Plaintext] -->|DEK encrypts| B[Ciphertext]
    C[DEK] -->|KEK wraps| D[Wrapped DEK]
    B --> E[Data stores and backups]
    D --> E
    F[KEK in KMS/HSM] -->|Unwraps| C
    G[Crypto-erasure request] --> H[Destroy DEK or DEK recoverability]
    H --> I[No path remains to unwrap wrapped DEK]
    E --> J[Ciphertext may still persist]
    I --> K[Data cannot be decrypted with destroyed DEK]
    J --> K
```

After destroying the DEK and all recoverable copies, ciphertext may remain in backups or replicas, but cannot be decrypted with that DEK. To conclude crypto-erasure succeeded, ensure:

- No plaintext DEKs remain in memory, caches, logs, dumps, or exports.
- No wrapped DEKs remain unwrappable by an active KEK.
- No backups, replicas, or escrow contain recoverable DEKs.
- No derived keys or root inputs can regenerate the same DEK.
- No plaintext copies or decrypted data copies remain in downstream systems.
- No alternative keys or other decryption paths can access the same data.

Crypto-erasure does not physically erase ciphertext. If requirements mandate removing ciphertext, metadata, and data copies as well, combine it with data deletion workflows across storage layers.

## 6. Encryption Models and Deletion Scope

The effectiveness of crypto-erasure depends on how keys and data are structured.

### Single System-Wide Shared Key

If multiple customers or objects share the same key, destroying the key can render all dependent data undecryptable. This model is operationally simple but poorly supports selective deletion per customer or object.

### Dedicated DEK per Object

Each file or record has its own DEK, while a KEK may be shared to wrap DEKs. When an object needs deletion, the system can destroy its corresponding DEK and recoverable copies without destroying the KEK protecting other objects.

### Dedicated KEK per Tenant

Each tenant has its own KEK wrapping that tenant's DEKs. At the end of a tenant's lifecycle, the KEK can be destroyed to render the corresponding wrapped DEKs unopenable. This model supports tenant-level crypto-erasure if no plaintext DEKs, KEK copies, or alternative decryption paths remain.

### Multi-Layer Key Hierarchy

A system may have root keys, tenant KEKs, object DEKs, and separate backup wrapping keys. Destroying an upper-tier key can affect many keys beneath it. Build a dependency graph to know which key protects which data and which tier's destruction yields the right blast radius.

| Model | Convenient destruction scope | Main risks |
|---|---|---|
| Shared key | Entire system or large data group | Hard to selectively delete; accidental destruction causes wide data loss |
| Per-object DEK | Individual files or record groups | Managing large volumes of keys and metadata |
| Per-tenant KEK | All data of one tenant | Must ensure KEK protects no data outside the tenant and no copies remain |
| Multi-layer hierarchy | Flexible by data tier | Complex dependencies; requires version and destruction order management |

## 7. Data Deletion Workflow Coordinated with Key Destruction

A complete workflow should start with the deletion request and end with verifying copies and recovery paths.

### Step 1: Intake and Authenticate Request

Identify the requester, data owner, object, tenant, reason, and deletion scope. Check request authorization, retention policies, legal holds, legal obligations, and exceptions.

### Step 2: Inventory Data and Dependencies

Locate primary data copies, ciphertexts, plaintexts, metadata, indexes, caches, queues, logs, exports, backups, replicas, and downstream systems. Identify relevant DEKs, KEKs, key IDs, versions, and wrapping dependencies.

### Step 3: Select Deletion Method

Choose logical deletion, physical deletion, media sanitization, crypto-erasure, or a combination. Decide based on data type, assurance requirements, storage architecture, policy, and KMS/HSM capabilities.

### Step 4: Block New Access

Hide or mark data as deleted in applications, block new processing flows, and revoke unnecessary access permissions. In case of a security incident, isolate data and keys per response procedures.

### Step 5: Preserve Valid Retained Data

If legal holds or retention obligations exist, segregate data requiring retention into a controlled scope with defined permissions and duration. Do not destroy keys before the owner confirms data no longer requires decryption.

### Step 6: Migrate Data If Needed

If part of the data must remain usable, re-encrypt with a new DEK or rewrap DEKs with a new KEK. Verify new data decrypts and maintains integrity before retiring the old key.

### Step 7: Delete Data and Destroy Keys

Delete data copies across each storage layer. Destroy DEKs or KEKs within approved scope; process backups, replicas, escrow, exports, and regeneration paths. For KMS services with deletion waiting periods, wait until completion status per service documentation.

### Step 8: Verify and Record Evidence

Check results across systems, reconcile the copy list, confirm no authorized decryption paths remain, and store audit evidence. Clearly document exceptions or unprocessed copies along with completion deadlines.

```mermaid
flowchart TD
    A[Intake deletion request] --> B[Authenticate and check retention/legal hold]
    B --> C[Inventory data, copies, and keys]
    C --> D[Select deletion method]
    D --> E[Block access and handle retained data]
    E --> F[Migrate data if needed]
    F --> G[Delete data and destroy keys per scope]
    G --> H[Check backups, replicas, escrow, and downstream]
    H --> I{Copies or decryption paths remain?}
    I -->|Yes| J[Handle exceptions and continue checks]
    J --> H
    I -->|No| K[Store evidence and close request]
```

## 8. Handling Backups, Replicas, and Snapshots

Backups and replicas are a common source of difficulty for deletion requests. Data deleted in the primary system may persist in snapshots or backups retained for months.

### Fixed-Retention Backups

If a system does not support selective deletion inside backups, the organization may retain backups until their published retention period expires, with restricted access and procedures preventing deleted data from being restored into active systems. After backups expire, copies must be deleted or sanitized per policy.

If applying crypto-erasure, confirm backups no longer have a DEK/KEK recovery path. Simply deleting keys in production while a backup wrapping key can still open old copies does not meet the objective.

### Replicas and Deletion Synchronization

Replicas can receive delete commands from the primary system, but lag or sync failures can leave copies behind. Track deletion state across regions, handle offline replicas, and check copies created before the event propagated.

### Immutable Snapshots

Immutable backups may prohibit modification or early deletion. When a deletion request arrives, apply appropriate retention policies and obligations, restrict access, and prevent restoring deleted data into active systems. Crypto-erasure can be used only if the key architecture and all backups fully meet technical and governance conditions.

### Disaster Recovery

Restore runbooks must include steps to replay tombstones, deletion lists, or destruction events newer than the snapshot. If only old data and metadata are restored, deleted data may reappear. Key revocation, deletion, and compromise states must also be replayed or reconciled so eliminated decryption paths are not reactivated.

## 9. Deleting Data in Distributed Systems

A data object may be replicated across multiple services: databases, object storage, search indexes, caches, analytics warehouses, data lakes, queues, reporting systems, and data processors. Deletion requests must track scope end-to-end.

Common techniques include:

- **Tombstone:** records that an object has been deleted so replicas and sync processes know not to restore it.
- **Deletion event:** emits a deletion event with identifier, version, and scope; consumers process idempotently to avoid misses or faulty duplicate handling.
- **Propagation tracking:** tracks receipt and deletion completion status at each target system.
- **Retention-aware cleanup:** deletes data on schedule when backup, log, or snapshot retention expires.
- **Access blocking:** blocks access while copies await physical deletion or retention expiration.

For example, when deleting a customer profile, an application can delete the primary record immediately and emit a `DataDeleted` event. Search indexes, caches, and data warehouses consume the event to remove copies. Backups follow a separate retention schedule and are tracked until expiry. If crypto-erasure is used, the system must also handle DEKs/KEKs and all recoverable copies.

A deletion event should contain required identifiers and state, without plaintext or key material. Events must be authenticated and logged so target systems can be proven to have received and processed the request.

## 10. Data Deletion in KMS and HSM

KMS and HSMs provide different mechanisms for managing key lifecycles. You cannot assume every service shares identical deletion behavior.

| Component | Capabilities to verify | Points of attention |
|---|---|---|
| KMS key object | Disable, schedule deletion, delete, restore, or waiting period | Deletion-requested state may not be completed destruction state |
| Customer-managed key | Deletion rights and retention configured by customer within service limits | Check backups, replicas, key policies, and referencing apps |
| Provider-managed key | Deletion mechanism may be managed by the provider | Identify responsibilities, limits, and evidence from contracts/service docs |
| HSM object | Delete object, zeroize, or admin operations per security domain | Avoid zeroizing broader than needed; check clusters and backup domains |
| HSM backup | Backup/restore domain and compatible devices | Backups can restore keys after primary object deletion |

When using a KMS with a deletion waiting period, distinguish `Disabled`, `Pending deletion`, and the final deletion state. When using an HSM, determine whether deleting an object affects replicas or backups. Evidence from APIs or audit logs should be stored alongside the list of processed copies.

## 11. Managing Privacy and Retention Requirements

Data deletion requests may arise from internal policies, contracts, data subject requests, or legal regulations. Organizations must distinguish:

- Data permitted to be deleted immediately.
- Data required to be retained due to legal obligations or legal holds.
- Data retainable in anonymized or aggregated form if applicable criteria are met.
- Backup data not selectively deletable yet having a defined retention period.
- Audit evidence that must be retained to prove the request was processed.

Do not keep plaintext or key material solely to retain proof of deletion. Audit evidence should use IDs, timestamps, statuses, actors, scope, and log references. Minimize identifying information in evidence to what is necessary.

If providers or subprocessors hold data, workflows must define notification responsibilities, execution deadlines, confirmation methods, and exceptions. A request should be marked complete only when the status of relevant parties has been recorded per policy.

## 12. Verifying Data Deletion and Key Destruction

No single test proves all data copies have vanished. Verification must combine technical checks, system states, provider evidence, and process audits.

### Data Evidence

- Data ID, tenant/object scope, and relevant storage systems.
- Deletion status in databases, object storage, indexes, caches, and downstream systems.
- Status of backups, snapshots, replicas, and remaining retention periods.
- Sanitization results or media destruction certificates if applicable.
- Deletion event records and acknowledgments from consumers or subprocessors.

### Key Evidence

- Key ID, version, key type, and relationship to deleted data.
- Disable, revoke, schedule deletion, and completed destruction states.
- KMS or HSM API/audit log results.
- Confirmation of handling for wrapped DEKs, backup wrapping keys, replicas, and escrow.
- Confirmation that no plaintext copies, unwrap paths, or authorized regenerability remain.

### Process Evidence

- Requester, owner, approver, and executor.
- Deletion basis, intake timestamp, and processing deadline.
- Chosen deletion method and rationale fitting the scope.
- Exceptions, incomplete systems, responsible owners, and expected resolution date.
- Request closure time and references to audit evidence.

For crypto-erasure, prove no key or path remains capable of decrypting data within scope. Never attempt to recover a destroyed key from unauthorized copies just to test; use approved verification procedures and test environments.

## 13. Example: Deleting One Customer's Data

A document storage platform uses a separate DEK per document. DEKs are wrapped by a tenant-specific KEK in KMS. A customer requests account deletion after service termination.

The workflow can proceed as follows:

1. Authenticate the request and identify the tenant, documents, owner, and retention period.
2. Check legal holds, open investigations, and records requiring retention under valid obligations.
3. Inventory ciphertexts, wrapped DEKs, KEKs, backups, replicas, indexes, caches, and downstream copies.
4. Delete data no longer needing retention from applications and systems supporting selective deletion.
5. For data still requiring retention, move it into a separate storage scope with clear permissions and duration.
6. When no tenant data remains needing access, destroy the dedicated KEK and all recoverable copies via KMS workflows.
7. Track backups and snapshots until copies containing wrapped DEKs expire or are addressed via verified crypto-erasure.
8. Verify no decryption path remains, update deletion status, and store evidence.

If the tenant shares a KEK with other customers, do not destroy the shared KEK to fulfill one tenant's deletion request. Design or migrate to an appropriate dedicated key scope. If offline backups still contain the KEK or recoverable DEK copies, the request cannot yet be confirmed complete under crypto-erasure goals.

## 14. Common Mistakes

- **Equating logical deletion with complete deletion:** copies may persist in logs, backups, or replicas.
- **Assuming key destruction automatically erases plaintext:** decrypted data may remain in caches, exports, or downstream systems.
- **Destroying a shared KEK to delete one object:** destroys access to data outside the requested scope.
- **Overlooking wrapped DEKs in backups:** backups can still restore decryption paths.
- **Failing to address immutable snapshots:** deleted data can reappear after restore.
- **Not replaying tombstones or deletion events:** distributed systems may resurrect deleted records.
- **Failing to check derived keys:** existing root inputs can regenerate DEKs.
- **Treating pending deletion as completed destruction:** key material may still exist during the waiting period.
- **Not retaining exceptions and evidence:** unable to prove systems or subprocessors completed the request.

## 15. Checklist for Building Data Deletion and Key Destruction Workflows

- [ ] Authenticated request, owner, and data scope to delete.
- [ ] Checked retention policies, legal holds, and retention obligations.
- [ ] Inventoried plaintext, ciphertext, metadata, indexes, caches, logs, and downstream systems.
- [ ] Identified DEKs, KEKs, key IDs, versions, and all dependencies.
- [ ] Selected appropriate logical deletion, physical deletion, sanitization, or crypto-erasure methods.
- [ ] Assessed shared keys and risk of impacting out-of-scope data.
- [ ] Handled backups, replicas, snapshots, escrow, and subprocessors.
- [ ] Implemented tombstone/deletion event mechanisms to prevent data resurrection after restore.
- [ ] Verified no plaintext or decryption paths remain outside permitted scope.
- [ ] Verified final KMS/HSM destruction status where applicable.
- [ ] Recorded evidence, exceptions, responsible owners, and completion deadlines.

Data deletion handles data and all data copies; key destruction eliminates keys and recovery paths enabling access to encrypted data. Crypto-erasure can bridge these two workflows, but is reliable only when encryption architecture, key scope, backups, replicas, and downstream systems are thoroughly controlled. Designing properly from the outset allows organizations to delete data within the necessary scope while preserving data under retention obligations and leaving other objects unaffected.
