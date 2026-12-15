# Destroy DEK

In the **Key destruction** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains how to destroy a Data Encryption Key (DEK) when the data key is no longer needed or must be eliminated for security reasons. A DEK is typically used to encrypt data in an envelope encryption model and is then wrapped with a Key Encryption Key (KEK) managed by a KMS or HSM. Therefore, destroying a DEK requires addressing the key material, wrapped DEK copies, copies in applications, and any mechanism capable of regenerating or recovering the key.

## 1. What Is a DEK and Why Must It Be Destroyed?

A **Data Encryption Key (DEK)** is a cryptographic key that directly performs encryption or decryption of data. In symmetric encryption, a DEK is typically scoped to a data object, a group of records, a file, or a unit of data according to system design. Narrowing usage scope helps limit impact if a DEK is exposed or needs destruction.

In envelope encryption, an application generates a DEK, uses it to encrypt plaintext into ciphertext, and then uses a KEK in KMS/HSM to wrap the DEK into a wrapped DEK. The application stores the ciphertext and wrapped DEK; when data needs to be read, the application asks KMS/HSM to unwrap the wrapped DEK, receives the plaintext DEK within a controlled scope, and decrypts the data.

```mermaid
flowchart TD
    A[Plaintext] -->|Encrypt with DEK| B[Ciphertext]
    C[Plaintext DEK] -->|Wrap with KEK| D[Wrapped DEK]
    B --> E[Data storage]
    D --> E
    F[KEK in KMS or HSM] -->|Unwrap when authorized| C
    G[DEK destruction request] --> H[Eliminate all recoverable DEK copies]
    H --> I[Ciphertext can no longer be decrypted with this DEK]
```

Destroying a DEK means eliminating the ability to reuse that key. When no plaintext DEK or valid recovery path remains, ciphertext encrypted under that DEK can no longer be decrypted with that key. This can form part of crypto-erasure, but it is effective only if no copies, derived keys, or other mechanisms can recover the DEK.

Common reasons to destroy a DEK include:

- Data has reached the end of its retention period and no decryption obligation remains.
- Data has been migrated to a new DEK, and all records depending on the old key have been addressed.
- A DEK used solely for a short-lived session or task has ended.
- The DEK is suspected of exposure, misuse, or involvement in a security incident.
- The organization must fulfill a data deletion request or retire a tenant, account, or application.

Destroying too early can permanently lose the ability to read data, restore backups, or provide evidence under lawful requirements. Before destroying, confirm the data owner, retention period, legal holds, investigation needs, and systems still depending on the DEK.

## 2. Distinguishing DEK Destruction from Related Operations

Not every operation that temporarily stops an application from using a DEK constitutes key destruction.

| Operation | Meaning | Can the DEK be reused or recovered? |
|---|---|---|
| Retire | Application stops selecting the DEK for new data but may retain the key to read old data | Yes, if the key and recovery path still exist |
| Disable | Prevents key usage operations via policy or management service | Usually yes; can be re-enabled if permitted |
| Revoke | Revokes trust or usage permission per policy, depending on system | Key material may persist; revocation status must be enforced consistently |
| Delete wrapped DEK | Removes the wrapped DEK from storage | May be insufficient if plaintext DEKs, other wrapped copies, or backups remain |
| Destroy DEK | Eliminates key material and all recovery paths within controlled scope | Old DEK cannot be reused if destruction succeeds |
| Re-encrypt | Decrypts data with old DEK and re-encrypts with new DEK | Old DEK is destroyed only after verifying new data and handling all dependent copies |

In many architectures, the DEK is not a key object stored directly in KMS. KMS only holds the KEK and returns a plaintext DEK alongside a wrapped DEK. In that case, destroying a DEK typically involves clearing plaintext DEKs in the application and deleting all unwrappable wrapped DEKs. If the DEK is stored as a key object inside an HSM or KMS, use the platform's corresponding destruction mechanism.

## 3. Inventorying All Forms of DEK Existence

Before destruction, list every place the DEK may exist. Deleting a single record in a database does not prove the key has been destroyed.

| Form of existence | Risk | Handling to consider |
|---|---|---|
| Plaintext DEK in application memory | Can be read from processes, dumps, or temporary memory | Limit lifetime, avoid copying, use secure memory clearing APIs if supported, and terminate processes when needed |
| Wrapped DEK in database or object metadata | Can be unwrapped using an active KEK | Delete or remove access to wrapped DEK records per policy; check copies and version history |
| Wrapped DEK in backups | Can be recovered after primary data is deleted | Apply backup deletion policies or destroy the DEK's recovery path in backups |
| Copies in caches or message queues | May persist outside the primary data store | Identify TTL, purge mechanisms, dead-letter queues, and copies in intermediary systems |
| Logs, traces, crash dumps, or core dumps | May accidentally contain key material or sensitive data | Check logging, dump, and telemetry configs; handle records per incident and retention policy |
| Exports or temporary files | May have been copied to other machines or stores | Inventory locations, access permissions, and copies; handle storage media per procedure |
| Replicas or standby regions | May retain old wrapped DEK after deletion in primary region | Verify sync status and retention policy in each region |
| Escrow or third-party copies | Can be recovered outside primary operations | Require custodian handling, confirmation, and evidence per agreement |
| Derived or reconstructible DEK | Can be regenerated even after the current copy is deleted | Identify root inputs, KDF, salt, context, and version; handle regenerability per policy |

Plaintext DEKs should generally exist only in the memory of the process performing encryption or decryption. Never record DEKs in source code, long-lived environment variables, configs, logs, monitoring systems, or operational tickets. Clearing a variable in a garbage-collected language does not guarantee physical memory was overwritten; use appropriate libraries and secret management mechanisms while minimizing copies created.

## 4. Defining the Data Scope Dependent on the DEK

A DEK may encrypt a file, storage object, partition, group of records, or multiple data blocks. Before destroying, know the exact scope of ciphertext depending on the key.

Metadata should support querying at least the following information:

- DEK ID or internal identifier that does not expose key material.
- Key version, algorithm, key length, and intended purpose.
- Object ID, tenant ID, or encrypted data group.
- KEK ID and KEK version used to wrap the DEK.
- Locations of the wrapped DEK, ciphertext, and related backups.
- Data state: active, long-term archived, migrated, or retention-expired.
- Creation time, last used time, and DEK lifecycle state.

Metadata must be protected from tampering and must not contain plaintext key material. If you cannot determine which data uses the DEK, do not proceed with destruction until the scope is clarified. Accidentally destroying a shared DEK can cause loss of access to unintended data objects.

## 5. Prerequisites Before Destroying a DEK

Before executing, confirm the following conditions:

1. **Owner confirmation:** the data owner and service owner agree on the destruction scope.
2. **No retention needs remain:** retention policies, legal holds, investigation requirements, and decryption obligations have been checked.
3. **Dependencies handled:** ciphertexts, wrapped DEKs, backups, and downstream systems have been inventoried.
4. **Migration plan if needed:** if data must still be used, a re-encryption or rewrap plan exists and has been tested.
5. **Recovery paths identified:** whether the DEK is backed up, replicated, escrowed, or regenerable from other inputs is known.
6. **Approved:** authorized personnel confirm the operation and consequences; apply dual control or M-of-N if policy requires.
7. **Verification plan:** what evidence proves the DEK and its copies have been eliminated is defined.

If the DEK is compromised, prioritize blocking unauthorized use by disabling access, isolating systems, and running incident response procedures. Retaining a copy for investigation must be separately controlled with explicit approval and duration. Do not restore a compromised DEK to active state simply for routine recovery needs.

## 6. DEK Destruction Workflow in Envelope Encryption

In the common model, KMS/HSM manages the KEK and the application manages ciphertext alongside wrapped DEKs. The destruction workflow must address dependency layers in the proper order.

### Step 1: Identify the DEK and Related Data

Query metadata by DEK ID, object ID, or tenant ID. List all ciphertexts, wrapped DEKs, versions, backups, and referencing applications. If a DEK encrypts multiple objects, the scope must include all of them.

### Step 2: Migrate Data If Retention Is Still Required

If the data still has active lifetime, generate a new DEK, re-encrypt the data, and save new metadata. If only the KEK needs changing, unwrap the old DEK and rewrap it with a new KEK without re-encrypting all ciphertext. Rewrapping changes the DEK protection layer, while re-encrypting changes the key directly protecting the data.

### Step 3: Verify Data After Migration

Check new ciphertext, new wrapped DEK, key ID, and version. Perform test decryption in a controlled environment and verify results per the application's integrity mechanism. Switch applications to the new version only after checks pass.

### Step 4: Stop Issuing and Using the Old DEK

Mark the old DEK as retired or disabled per the management mechanism. Prevent applications from creating new data referencing that DEK. If the key is compromised, apply emergency status per incident procedures.

### Step 5: Delete All Recoverable Copies

Delete wrapped DEKs from data stores, version histories, caches, queues, backups, and exports per policy. Clear plaintext DEKs from memory and related processes. If the DEK has copies in KMS/HSM, execute deletion or zeroization per supported mechanisms.

### Step 6: Handle Retained Backups

If data backups still contain old ciphertext and wrapped DEKs, determine the handling policy. You may selectively delete wrapped DEKs, recreate backups without old references, or apply crypto-erasure if the design guarantees no decryption path remains. Do not assume deleting records in production deletes historical backups.

### Step 7: Verify and Close Request

Cross-check the copy list against deletion results; confirm no plaintext DEKs, unwrappable wrapped DEKs, or regeneration mechanisms remain. Store evidence, approvers, and audit results.

```mermaid
flowchart TD
    A[DEK destruction request] --> B[Look up DEK ID and dependent data]
    B --> C{Does data still need to be kept?}
    C -->|Yes| D[Generate new DEK or rewrap as needed]
    D --> E[Re-encrypt or update protection layer]
    E --> F[Verify data and new references]
    F --> G[Stop using old DEK]
    C -->|No| G
    G --> H[Delete plaintext, wrapped DEK, and copies]
    H --> I[Check backups, replicas, and regenerability]
    I --> J{Recovery path remains?}
    J -->|Yes| H
    J -->|No| K[Record evidence and close request]
```

## 7. DEK, KEK, and Destruction Order

DEKs and KEKs serve different roles. A DEK directly encrypts data; a KEK wraps DEKs so key material need not be stored in plaintext long-term. Destroying an individual DEK does not require destroying a shared KEK.

| Component | Role | Action when destroying one DEK |
|---|---|---|
| Plaintext DEK | Encrypts/decrypts data | Eliminate from memory, processes, and controlled temporary storage |
| Wrapped DEK | DEK wrapped by a KEK | Delete or remove access across all stores and copies in scope |
| KEK | Wraps multiple DEKs | Usually retained if other DEKs still depend on it; do not destroy merely because one DEK expired |
| Wrapped DEK backup | Recovery copy of DEK | Handle per retention, backup policy, and destruction requirements |
| Ciphertext | Data encrypted with DEK | Retain or delete per data policy; once DEK is fully destroyed, ciphertext cannot be decrypted with that DEK |

For example, a tenant KEK may wrap thousands of DEKs. When a customer deletes one file, the system only needs to destroy that file's DEK and corresponding recoverable copies. Destroying the shared KEK would affect all other files of the tenant. If tenant-level crypto-erasure is needed, organizations can design a dedicated KEK per tenant and destroy it only after confirming no data remains to be kept.

If a backup wrapping key wraps backups of multiple DEKs, do not destroy that key simply because a single DEK was deleted. Build a dependency graph to determine scope and destruction order.

## 8. Destroying DEKs in KMS and HSM

Not every architecture stores DEKs in KMS/HSM. Three common models exist:

| Model | How the DEK is managed | Destruction approach to consider |
|---|---|---|
| Application generates DEK, KMS wraps DEK | KMS returns or accepts wrapped DEKs; application uses plaintext DEK in memory | Delete wrapped DEKs in application stores and backups, clear all plaintext copies; KEK can continue serving other DEKs |
| DEK is a key object in KMS | KMS holds key material and provides encrypt/decrypt operations | Use KMS disable/delete/destroy APIs; verify waiting period, replicas, and recoverability |
| DEK resides in HSM | HSM holds key object and performs crypto inside device | Delete object or zeroize within supported scope; check HSM cluster, security domain, and backups |

A KMS may enforce a deletion waiting period. A deletion request state does not mean key material is destroyed. Wait for the service to confirm the final state and check documentation for the key type in use.

For HSMs, never zeroize the entire device or security domain if the request involves only one DEK. Use the narrowest object-deletion operation supported by the platform and check copies across clusters or backup domains.

## 9. Can the DEK Be Regenerated?

Deleting a stored DEK copy is insufficient if the system can recreate that same key. A DEK may be generated by a cryptographic random number generator, issued by a KMS, or derived from a root key.

### Random DEK

A DEK generated via a CSPRNG generally cannot be reconstructed from public data. However, plaintext copies, wrapped DEKs, or backups may still exist. Inventory all copies and recovery mechanisms.

### Derived DEK

Some systems derive keys using a KDF from a master secret, salt, context, or object identifier. If the root input and required parameters still exist, the DEK can be regenerated. When destruction means data must be unrecoverable, consider destroying or rotating the root input while assessing impact on other dependent DEKs.

Destroying the master secret is not always required. If one master secret generates many child keys, destroying it can affect all data in the domain. Designs should use clear context and derivation scoping so a child key can be eliminated without destroying independent keys.

### DEK Re-issued from a Service

If a key management service can re-issue or restore a DEK from backups, determine retention policies, access rights, and recovery conditions. A DEK marked deleted that can still be restored via privileged admin access cannot be considered fully destroyed.

## 10. Crypto-Erasure and Limits of DEK Destruction

Destroying a DEK can render ciphertext undecryptable, but that conclusion holds only to the extent all copies and decryption paths have been eliminated. Distinguish:

- **DEK destruction:** eliminating a specific key and its recoverable copies.
- **Crypto-erasure:** using key destruction to render encrypted data inaccessible.
- **Data deletion:** removing ciphertext, metadata, copies, and data representations per storage policy.

Crypto-erasure does not automatically delete ciphertext. Encrypted data may remain in backups, snapshots, or replicas, though undecryptable if no DEK or alternative path remains. If the goal is removing encrypted data itself from systems, apply a separate data deletion workflow.

Limitations to assess:

- Plaintext may have been exported, cached, or copied before DEK destruction.
- Another DEK copy may have encrypted the same data.
- An application may retain the DEK in memory or a process snapshot.
- Backups may hold wrapped DEKs still unwrappable with an existing KEK.
- A derived key setup may regenerate the DEK from root inputs.
- Data copies in downstream systems may be encrypted under another key or stored in plaintext.

Therefore, crypto-erasure must be designed from the start with clear key scoping, copy management, and consistent storage policies. You cannot assert all plaintext copies have disappeared merely because KMS reports successful deletion of a DEK.

## 11. Handling a Compromised DEK

If a DEK is exposed, treat it as a security incident. Attackers may decrypt ciphertext collected under that key, depending on algorithms and data. Destroying the DEK stops continued use of controlled key copies, but cannot restore confidentiality to ciphertext already decrypted.

Incident response typically includes:

1. Isolate the application, server, or process that may have exposed the DEK.
2. Determine the scope of ciphertext, backups, and timeframe during which the key may have been accessed.
3. Stop using the DEK; block unwrap or decryption operations per policy.
4. Generate a new DEK and re-encrypt data if security requirements and architecture permit.
5. Preserve necessary logs and evidence without continuing to leak key material.
6. Destroy compromised DEK copies after addressing approved investigation and retention requirements.
7. Review access rights, root cause, and other potentially affected DEKs.

If the DEK is exposed while the KEK is uncompromised, simply rotating the KEK does not make the old DEK safe again. An attacker with the plaintext DEK can continue decrypting old ciphertext. Generate a new DEK and re-encrypt the data needing protection under the new key.

## 12. Testing and Evidence of DEK Destruction

A destruction request should be closed only with evidence that recoverable DEK copies have been handled and no valid data or applications depend on that key.

Evidence may include:

- DEK ID, object/tenant scope, algorithm, and relevant version.
- List of ciphertexts, wrapped DEKs, backups, replicas, and caches checked.
- Requester, approver, executor, and timestamps.
- Deletion results for wrapped DEKs, KMS/HSM operations, or zeroization if applicable.
- Handling results for backups, escrow, queues, dumps, and exports.
- Confirmation that no authorized unwrap or regeneration paths remain.
- Verification results confirming applications no longer reference the destroyed DEK.
- Remaining exceptions, reasons, responsible owners, and remediation deadlines.

Testing must use test data or verification mechanisms that do not expose keys. Do not intentionally generate additional plaintext DEK copies or recover a destroyed key merely to prove the operation. For crypto-erasure, evidence must confirm backup recovery paths and inputs capable of regenerating the DEK.

## 13. Common Mistakes

- **Deleting wrapped DEKs only in the primary database:** backups or replicas may still contain unwrappable copies.
- **Clearing a DEK only from one variable:** processes, heap dumps, crash dumps, or in-memory copies may still exist.
- **Destroying a shared KEK to delete one DEK:** causes loss of ability to unwrap many DEKs outside the requested scope.
- **Destroying a DEK before re-encrypting retained data:** renders data inaccessible.
- **Rotating the KEK after a DEK exposure and assuming safety:** the old plaintext DEK still decrypts old ciphertext.
- **Overlooking DEK regenerability:** KDFs or recovery services can recreate the key after the current copy is deleted.
- **Equating crypto-erasure with deleting all data:** ciphertext, downstream plaintext, and metadata may still remain.
- **Failing to define DEK scope clearly:** a shared key may protect more objects than anticipated.
- **Failing to retain evidence:** makes it difficult to prove which copies were handled and who was accountable.

## 14. Checklist Before Destroying a DEK

- [ ] Identified DEK ID, version, algorithm, and encrypted data scope.
- [ ] Confirmed retention period, legal holds, and decryption needs.
- [ ] Enumerated ciphertexts, wrapped DEKs, backups, replicas, caches, and exports.
- [ ] Determined whether the DEK can be derived or re-issued from any source.
- [ ] Identified whether the KEK and backup wrapping keys protect other DEKs.
- [ ] Re-encrypted or rewrapped data needing continued use and verified results.
- [ ] Stopped issuing or referencing the old DEK.
- [ ] Cleared plaintext DEKs from memory and handled recoverable copies.
- [ ] Processed wrapped DEKs, backups, replicas, escrow, and exports per policy.
- [ ] Verified no unwrap or DEK regeneration path remains.
- [ ] Recorded audit evidence and updated lifecycle metadata.

Destroying a DEK is the process of eliminating the key directly protecting data along with all recovery paths capable of bringing it back into use. In envelope encryption, this requires coordinating applications, wrapped DEK stores, KMS/HSM, backups, and metadata. Executing in the proper order keeps data within its retention lifetime accessible while ensuring expired or compromised data can no longer be decrypted with the old DEK.
