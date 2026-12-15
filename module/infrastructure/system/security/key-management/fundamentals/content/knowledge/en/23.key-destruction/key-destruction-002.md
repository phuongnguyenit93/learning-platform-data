# Zeroization

**Zeroization** is the process of bringing cryptographic key material to a state where it can no longer be used or recovered within the defined threat model and assurance requirements. For symmetric keys, private keys, derived keys, and intermediate secrets, the goal is to eliminate all copies that could continue to support decryption, signing, authentication, or unauthorized cryptographic operations.

Zeroization is part of the end-of-life phase of the key lifecycle. An expired, replaced, exposed, or no longer needed key must be handled according to an approved policy. Simply removing a key name from an application or deleting a record in a database does not prove the key material has disappeared.

## 1. Objectives and Scope

The material that needs zeroization is not just a key file. It may reside in process memory, cryptographic library buffers, HSM device memory, exported copies, derived keys, backups, or virtual machine snapshots. A deletion operation affecting only one location will not address remaining copies.

Zeroization typically aims to achieve the following goals:

- Prevent expired or revoked keys from continuing to be used for encryption, decryption, signing, or authentication.
- Reduce the likelihood of recovering keys from RAM, storage devices, temporary copies, and diagnostic data.
- Eliminate old keys after data has been migrated to a new key, or render data undecryptable when the organization intentionally destroys data.
- Limit incident impact by clearing session keys, derived keys, and temporary secrets immediately after work completes.
- Produce audit evidence showing key destruction was performed on the right target, with proper authority, and following the right procedure.

Scope must be defined by key type. Data encryption keys (DEKs), key encryption keys (KEKs), private signing keys, session keys, and authentication keys have different retention periods, criticality levels, and consequences upon destruction. Accidentally destroying a KEK can cause loss of access to many DEKs; accidentally destroying a signing key can affect verification capabilities or trust chain continuity.

## 2. Distinguishing Zeroization from Other Deletion Operations

The terms below are related but not interchangeable. Specific implementation depends on the device type, operating system, cryptographic library, and standards adopted by the organization.

| Operation | What actually happens | Limitations to understand |
|---|---|---|
| Logical deletion | Removes the key's reference, name, record, or index entry | Key data may still remain in memory, storage areas, copies, or backups |
| Overwrite | Writes other data over the old storage area | May not reach spare blocks, remapped areas, snapshots, or device-managed copies |
| Zeroization | Removes key material from memory regions or key stores using a mechanism designed for that purpose | Must identify all copies and verify the mechanism works on the exact memory type |
| Crypto-erasure | Destroys the key required to decrypt encrypted material, rendering remaining ciphertext copies unusable | Effective only if no copy of the decryption key, wrapping key, or equivalent recovery path remains |
| Physical destruction | Damages the storage medium or component storing the key using an appropriate procedure | Usually a last resort; must verify the right medium and maintain a confirmation record |

For example, deleting a row in a `keys` table may only delete metadata. If the key value still resides in a backup or in the memory of a running process, the key can still be used. Similarly, marking a key as `DISABLED` in a KMS typically only blocks new operations; that state alone does not prove the key material has been destroyed.

## 3. Where Key Material Can Persist

Before deletion, map the locations through which the key has passed. Commonly overlooked locations include:

| Area | Examples of copies or traces |
|---|---|
| Process memory | Heap, stack, CPU registers, library buffers, caches, and shared memory |
| Operating system memory | Swap/pagefile, hibernation images, core dumps, crash dumps, and diagnostic data |
| Application | Key objects, byte array copies, temporary variables, key caches, queues, and debug data |
| Virtualization platform | VM snapshots, memory snapshots, images, and test environment clones |
| Storage | Configuration files, databases, volumes, flash devices, spare regions, and backups |
| Distributed infrastructure | Replicas, standby nodes, other geographic regions, service caches, and DR copies |
| Cryptographic systems | Derived keys, wrapped keys, HSM/KMS exports, and copies on standby devices |

Not every location holds the key in plaintext. A DEK may only appear wrapped by a KEK. Even so, a wrapped copy remains recoverable if the KEK or an equivalent copy still exists. Therefore, the inventory must consider relationships among root keys, derived keys, and key-protecting keys.

## 4. How to Perform Zeroization

### 4.1. Clearing Key Material in Memory

Applications should keep keys in memory for as short a time as possible, limit the number of copies, and clear buffers immediately after the cryptographic operation finishes. Use secure erasure APIs provided by the platform or cryptographic library. A standard write of zeros may be optimized away by the compiler or runtime if the memory region is deemed no longer used; therefore, choose a primitive designed not to be eliminated and check the platform's guarantees.

Key implementation principles:

- Avoid converting keys to text strings or including keys in logs, exceptions, tracing, telemetry, or error messages.
- Do not copy keys unnecessarily; if copying is unavoidable, track where copies are created and when they are cleared.
- Clear both key data and derived keys or temporary secrets when they are no longer needed.
- Restrict process memory read permissions; control permissions to generate heap dumps, core dumps, and snapshots.
- Consider memory page locking or anti-swap configurations when supported by the platform and required by security policy. These mechanisms only reduce certain leakage paths and do not replace zeroization.

**Note on Java:** Java manages memory using a garbage collector, so applications do not control the exact moment an object is reclaimed. For application-managed byte arrays, you can clear the buffer in a `finally` block to reduce the lifetime of that copy:

```java
import java.util.Arrays;

byte[] encodedKey = keyProvider.loadKeyMaterial();
try {
    // Use encodedKey only within the necessary scope.
    performCryptographicOperation(encodedKey);
} finally {
    Arrays.fill(encodedKey, (byte) 0);
}
```

This snippet only clears the `encodedKey` array held by the application. It does not prove that the provider, library, JVM, or OS did not create other copies. Some key classes may copy input data; `getEncoded()` may also return a new copy. Do not store keys in a `String` because strings are immutable and the application cannot actively overwrite their contents. When using `Destroyable`, rely on `destroy()` only if the actual implementation supports it and provider documentation confirms its behavior; handle cases where destruction fails. For critical keys, prefer operating via KMS/HSM handles so the application never has to export key material onto the heap.

### 4.2. Zeroization in KMS and HSM

A KMS typically manages state, usage permissions, and relationships between key versions. An HSM can hold key material inside hardware protection boundaries and provide commands to delete keys or zeroize the device. Read the semantics of each operation carefully:

- `Disable` or `Deactivate` may only prevent key usage while the material is still retained.
- `Schedule deletion` may start a waiting period or recovery window before actual destruction.
- `Destroy` or `Zeroize` may destroy a single key object, a security domain, or all key material on the device; scope depends on the product.

Before executing, accurately identify the target object and impact scope, check backup copies, approval requirements, and recovery mechanisms. A device-wide zeroize command can erase many unrelated keys, so only authorized personnel following dual-control procedures may execute it. After the operation, check device status, command output, and audit logs according to vendor documentation.

### 4.3. Handling Keys Stored on Devices and Backups

Overwriting a key file may be suitable for some media, but you should not assume a single overwrite removes all copies on SSDs or flash devices. Wear leveling, over-provisioning, remapping, snapshots, replication, and backups can retain data outside what the OS sees.

For data encrypted from the start, crypto-erasure may be appropriate: destroy the decryption key or wrapping key needed to render remaining ciphertext undecryptable. This approach is reliable only when the organization has inventoried and handled all copies of the relevant key, including exports, backups, replicas, standby keys, and copies in DR environments. If that condition cannot be met, use media sanitization or destruction procedures appropriate to the device type and applicable policy.

## 5. Controlled Zeroization Workflow

A sound operational workflow combines business decisions, technical execution, and audit evidence.

1. **Identify the target:** look up key identifier, version, key type, owner, intended use, storage locations, and dependent keys or data. Do not include raw key values in request tickets or logs.
2. **Assess impact:** determine which systems still need the key to decrypt historical data, verify signatures, restore backups, or process transactions. Check retention requirements, legal holds, and recovery timeframes.
3. **Revoke new usage permissions:** block workloads from creating additional copies or invoking the key. If the key is exposed, execute the corresponding incident response and emergency revocation procedure.
4. **Migrate when needed:** generate or select a replacement key, re-encrypt data, or rewrap DEKs per design. Verify new data can be read and dependent systems have migrated before destroying the old key.
5. **Execute zeroization:** erase material in KMS/HSM, application memory, buffers, and identified copies. Handle backups, replicas, snapshots, and storage media per policy.
6. **Verify:** check results from each system, key state, copy scope, and key reusability. Record exceptions or unprocessed copies along with deadlines and responsible owners.
7. **Close the record:** update the key inventory, lifecycle state, destruction reason, approver, executor, timestamp, results, and evidence references.

```mermaid
flowchart TD
    A[Propose key destruction] --> B[Inventory key and all copies]
    B --> C[Assess dependencies and retention requirements]
    C --> D{Key still needed to access data?}
    D -- Yes --> E[Migrate or re-encrypt data]
    E --> F[Verify systems have migrated]
    D -- No --> G[Approve zeroization]
    F --> G
    G --> H[Erase key material and copies]
    H --> I[Verify results and record evidence]
    I --> J[Update inventory and close record]
```

Do not skip the impact assessment step. If you destroy the only key capable of decrypting retained data, the data may be permanently lost. That may be the goal when disposing of data that must be destroyed, but it must be an intentional, approved decision.

## 6. Zeroization in Envelope Encryption

In envelope encryption, data is encrypted with a DEK; the DEK is protected by a KEK managed by KMS/HSM. This model allows replacing the KEK or rewrapping DEKs without decrypting and re-encrypting all data.

Suppose a system needs to replace an old KEK while retaining the data:

1. Generate or select a new KEK in KMS.
2. Use a controlled workflow to rewrap each DEK with the new KEK.
3. Verify all required records, replicas, and backups can recover the DEK using the new KEK.
4. Switch workloads to the new wrapped version and clear related caches or temporary copies.
5. Only after full verification, zeroize the old KEK and its copies per policy.

If the goal is to render data undecryptable, the organization can destroy the corresponding DEK or KEK. However, destroying the KEK creates crypto-erasure only if no copy of the KEK, export, backup, or another key can unwrap the wrapped DEK. If the DEK was ever stored in plaintext or wrapped with another KEK, the ciphertext can still be decrypted. Therefore, examine the entire key tree and recovery paths before concluding data has been securely erased.

## 7. Verification and Audit Evidence

No single test proves with absolute certainty that a key cannot be recovered under all conditions. The level of assurance must tie to the device type, erasure mechanism, applicable standards, and threat model. Organizations must collect sufficient evidence for an independent auditor to confirm the operation acted on the right target.

Records should contain at a minimum:

- Key identifier and version; do not record raw key values or secrets usable to recover the key.
- Destruction reason, owner, requester, approver, and executor.
- Timestamp, executing system or device, scope of erased objects, and returned results.
- Status of backups, replicas, snapshots, exports, and related copies.
- Post-operation check results, remaining exceptions, and remediation actions.
- KMS/HSM logs, transaction IDs, sanitization certificates, or physical destruction records if applicable.

Practical checks may include confirming the key no longer appears in active catalogs, cryptographic operations using the old key identifier are rejected, the device reports a zeroized state per documentation, and standby copies have been handled. A `DISABLED` state, a successful API response, or failing to find a key name in an admin UI alone is not sufficient to conclude zeroization is complete.

## 8. Common Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Deleting only metadata or aliases | Key material still remains and can be accessed via other copies | Verify material destruction status and copies |
| Clearing only one byte array in the application | Copies in the provider, heap dump, cache, or other processes still exist | Minimize copying, use KMS/HSM handles, and control dump regions |
| Treating `DISABLED` as destroyed | Key can still be re-enabled or used through another administrative path | Clearly distinguish disable, revoke, and destroy in procedures |
| Forgetting backups and DR | Key can be recovered alongside data copies | Track the lifecycle of backups, replicas, and backup-protecting keys |
| Destroying KEK before migrating data | Data under retention becomes undecryptable | Rewrap or re-encrypt, then verify before destruction |
| Not verifying device output | Command may fail, partially delete, or have a different scope than expected | Check responses, states, logs, and independent evidence |
| Writing keys into logs or immutable strings | Secrets can persist long-term and spread into logging systems | Never log secrets; filter sensitive data and restrict access |

## 9. Operational Principles

Zeroization must be designed into key management workflows from the start. Each key type should have an owner, purpose, lifetime, storage locations, backup rules, destruction conditions, and authorized approvers. Systems must track copy creation and key dependencies so the full relevant scope can be located when destruction time arrives.

For short-lived session and derived keys, clear them immediately after completing work and limit writing them to disk. For long-lived keys in KMS/HSM, use a destruction workflow with approvals, a waiting period if required by policy, and dual control for high-impact operations. For keys protecting archival data or backups, assess recoverability before destruction and retain evidence per audit policy.

A reliable zeroization workflow answers four questions: **which key was destroyed, in which locations, by what mechanism, and based on what evidence for confirmation**. If any of these questions cannot be answered, the key destruction record does not have sufficient basis to close.
